# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Haltegrenze aus der Kurve R(V): die reine Rechnung der Schnellanalyse.

## Größen (die einzige Stelle der Herleitung)

* **Auslastung** a: Spannung durch Festigkeit, höchster Wert über Elemente und Moden; 1 ist
  die Grenze. Die Auslastung des Programms enthält den Sicherheitsfaktor des Werkstoffprofils;
  der Ablauf (`analyse/ablauf.py`) liefert F **ohne** ihn, damit der Faktor des Nutzers allein gilt.
* **F**: Auslastung des vollen Entwurfsraums (Reduktion 0 %).
* **R(V)**: Auslastung des Ergebnisses eines Laufs **ohne Festigkeitsbedingung** bei dem
  Volumenanteil V = 1 - Reduktion / 100, geteilt durch F. Bei 0 % Reduktion ist R = 1 (der
  volle Raum selbst). Gemessen (18./19.11.2026): R steigt mit der Reduktion, hängt am Teil
  und ist über die Voxelkante deutlich stabiler als die Auslastung selbst.
* Das Teil hält bei der Reduktion, solange `R(V) * F * Sicherheit <= 1`.

## Kurve

Durch die gültigen Stützpunkte (ln V, ln R): zwei Punkte eine Gerade, drei und mehr eine
quadratische Anpassung (Methode der kleinsten Quadrate). Unterhalb des ersten Stützpunkts gilt eine
Gerade vom Anker (V = 1, R = 1) zum angepassten Wert am ersten Punkt. **Oberhalb des letzten
gültigen Stützpunkts wird nicht fortgeschrieben**: Wird die Grenze bis dahin nicht erreicht,
ist das Ergebnis "mindestens bis dort". Die Kurve wird auf einem Raster von 0,05
Prozentpunkten ausgewertet und monoton gemacht (laufendes Maximum), die Grenze ist die erste
Überschreitung.

## Spanne

Gemessen im Spike (19.11.2026, drei Teile, elf Fälle): Die so berechnete Haltegrenze lag zwischen
12 Prozentpunkten unter und 2 Prozentpunkten über der Referenz, in 9 von 11 Fällen zu optimistisch.
`SPANNE_UNTEN_PP` und `SPANNE_OBEN_PP` sind **vorläufige Programmkonstanten [A]**, bis weitere Teile
gemessen sind (Konzept und Bericht nennen sie).

## Sonderfälle

* `voll_zu_hoch`: `F * Sicherheit >= 1`, das Teil hält auch ohne Reduktion nicht.
* `flach`: R hängt über die Stützpunkte kaum ab (größter durch kleinsten Wert unter
  `FLACH_SCHWELLE`) und liegt über der Grenze: eine schlanke Stelle bestimmt die Festigkeit
  (Kopfhalter, R = 6,65 bei allen Reduktionen).
* `zerfall`: Ein Stützpunkt mit zerfallenem Entwurf (`r = None`) liegt über dem letzten gültigen,
  und die Grenze wird davor nicht erreicht: Die Machbarkeit endet am letzten gültigen Punkt.
* `mindestens`: Die Grenze wird im untersuchten Bereich nicht erreicht.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

SPANNE_UNTEN_PP: float = 12.0
"""Prozentpunkte unter der Vorhersage (größte gemessene Überschätzung, vorläufig [A])."""

SPANNE_OBEN_PP: float = 2.0
"""Prozentpunkte über der Vorhersage (größte gemessene Unterschätzung, vorläufig [A])."""

FLACH_SCHWELLE: float = 1.15
"""Größter durch kleinsten R-Wert, unter dem die Kurve als flach gilt [A]."""

RASTER_PP: float = 0.05
"""Schrittweite der Auswertung in Prozentpunkten der Reduktion."""

REDUKTION_MAX_SPANNE: float = 99.0
"""Obere Grenze der Spanne (keine 100 % Reduktion)."""

SICHERHEIT_ANZEIGE_MAX: float = 10.0
"""Größter Sicherheitsfaktor der Linie im Diagramm (darüber ist selten etwas zu entscheiden)."""


@dataclass(frozen=True)
class Stuetzpunkt:
    """Ein Kurzlauf: Reduktion in Prozent und R, oder `None`, wenn der Entwurf zerfallen ist."""

    reduktion_prozent: float
    r: float | None
    grenzanteil: float | None = None
    """Wie weit der Kurzlauf die engste Grenze für Verschiebung oder Verdrehung ausnutzt (1: ganz);
    nur auf Verlangen und nicht in der Datei der Analyse (`analyse/speicher.py`): Nur „So leicht wie
    möglich“ braucht das."""


@dataclass(frozen=True)
class Haltegrenze:
    """Das Ergebnis der Schnellanalyse.

    Attributes:
        urteil: `grenze`, `mindestens`, `zerfall`, `flach` oder `voll_zu_hoch` (siehe Modulkopf).
        reduktion_prozent: Die geschätzte Haltegrenze, bei `mindestens` und `zerfall` die höchste
            untersuchte gültige Reduktion, sonst `None`.
        spanne_prozent: (unten, oben) nur bei `grenze`, sonst `None`.
        text: Der Satz für Konsole und Bericht.
    """

    urteil: str
    reduktion_prozent: float | None
    spanne_prozent: tuple[float, float] | None
    text: str


def _pruefe(punkte: list[Stuetzpunkt], auslastung_voll: float, sicherheit: float) -> None:
    if not math.isfinite(sicherheit) or sicherheit < 1.0:
        raise ValueError(
            f"Der Sicherheitsfaktor muss mindestens 1 sein, angegeben ist {sicherheit}."
        )
    if not math.isfinite(auslastung_voll) or auslastung_voll <= 0.0:
        raise ValueError(
            "Die Auslastung des vollen Entwurfsraums muss positiv und endlich sein, "
            f"angegeben ist {auslastung_voll}."
        )
    gesehen: set[float] = set()
    for p in punkte:
        r = p.reduktion_prozent
        if not math.isfinite(r) or not 0.0 < r < 100.0:
            raise ValueError(
                f"Die Reduktion eines Stützpunkts muss zwischen 0 und 100 Prozent liegen "
                f"(ausschließlich), angegeben ist {r}."
            )
        if r in gesehen:
            raise ValueError(f"Die Reduktion {r} Prozent kommt doppelt vor.")
        gesehen.add(r)
        if p.r is not None and (not math.isfinite(p.r) or p.r <= 0.0):
            raise ValueError(
                f"R muss positiv und endlich sein (Reduktion {r} Prozent), angegeben ist {p.r}."
            )


def _kurve_r(gueltig: list[Stuetzpunkt]) -> Callable[[np.ndarray], np.ndarray]:
    """R als Funktion der Reduktion (Prozent), nach dem Modulkopf: die einzige Stelle der Kurve.

    `gueltig` ist nach Reduktion sortiert, mindestens zwei Punkte. Ohne Monotonisierung.
    """
    reduktionen = np.array([p.reduktion_prozent for p in gueltig], dtype=np.float64)
    rs = np.array([p.r for p in gueltig], dtype=np.float64)
    koef = np.polyfit(np.log(1.0 - reduktionen / 100.0), np.log(rs), 1 if len(gueltig) == 2 else 2)
    erste = float(reduktionen[0])
    x_erste = float(np.log(1.0 - erste / 100.0))
    y_erste = float(np.polyval(koef, x_erste))

    def kurve(reduktion: np.ndarray) -> np.ndarray:
        xg = np.log(1.0 - np.asarray(reduktion, dtype=np.float64) / 100.0)
        yg = np.polyval(koef, xg)
        unten = np.asarray(reduktion) <= erste
        yg[unten] = y_erste * (xg[unten] / x_erste)  # Gerade vom Anker (0, 0) zum ersten Punkt
        return np.exp(yg)

    return kurve


def vorhergesagtes_r(punkte: list[Stuetzpunkt], reduktion_prozent: float) -> float | None:
    """R bei einer Reduktion nach der Kurve (monoton wie bei der Haltegrenze), oder `None`.

    `None` heißt: Die Reduktion liegt über dem letzten gültigen Stützpunkt; dort wird nicht
    fortgeschrieben.

    Raises:
        ValueError: bei einer Reduktion außerhalb von 0 bis 100 Prozent (ausschließlich) oder wenn
            weniger als zwei gültige Stützpunkte da sind.
    """
    if not math.isfinite(reduktion_prozent) or not 0.0 < reduktion_prozent < 100.0:
        raise ValueError(
            f"Die Reduktion muss zwischen 0 und 100 Prozent liegen (ausschließlich), "
            f"angegeben ist {reduktion_prozent}."
        )
    gueltig = sorted((p for p in punkte if p.r is not None), key=lambda p: p.reduktion_prozent)
    if len(gueltig) < 2:
        raise ValueError(
            "Für die Kurve werden mindestens zwei gültige Stützpunkte gebraucht; es gibt "
            f"{len(gueltig)}."
        )
    if reduktion_prozent > gueltig[-1].reduktion_prozent:
        return None
    raster = np.arange(0.0, reduktion_prozent + RASTER_PP / 2.0, RASTER_PP)
    return float(np.maximum.accumulate(_kurve_r(gueltig)(raster))[-1])


def haltegrenze_voll_zu_hoch(auslastung_voll: float, sicherheit: float) -> Haltegrenze:
    """Das Urteil, wenn schon der volle Entwurfsraum die Grenze nicht einhält."""
    grenze = 1.0 / sicherheit
    return Haltegrenze(
        "voll_zu_hoch",
        None,
        None,
        f"Das Teil hält auch ohne Reduktion nicht: Die Auslastung des vollen Entwurfsraums "
        f"({auslastung_voll:.3f}) liegt über der Grenze {grenze:.3f}.",
    )


def bestimme_haltegrenze(
    punkte: list[Stuetzpunkt], auslastung_voll: float, *, sicherheit: float
) -> Haltegrenze:
    """Die Reduktion, bei der die Auslastung die Grenze 1 durch `sicherheit` erreicht.

    Args:
        punkte: Die Kurzläufe; ein Punkt mit `r = None` heißt: Der Entwurf ist zerfallen.
        auslastung_voll: F, die Auslastung des vollen Entwurfsraums.
        sicherheit: Sicherheitsfaktor des Nutzers (mindestens 1); **kein Standardwert**.

    Raises:
        ValueError: bei weniger als zwei gültigen Punkten, doppelten oder unsinnigen Reduktionen,
            nicht positivem R oder F oder einem Sicherheitsfaktor unter 1.
    """
    liste = list(punkte)
    _pruefe(liste, auslastung_voll, sicherheit)
    gueltig = sorted((p for p in liste if p.r is not None), key=lambda p: p.reduktion_prozent)
    if len(gueltig) < 2:
        raise ValueError(
            "Für die Kurve werden mindestens zwei gültige Stützpunkte gebraucht; es gibt "
            f"{len(gueltig)} (zerfallene Entwürfe zählen nicht)."
        )
    grenze = 1.0 / sicherheit
    if auslastung_voll >= grenze:
        return haltegrenze_voll_zu_hoch(auslastung_voll, sicherheit)

    rs = np.array([p.r for p in gueltig], dtype=np.float64)
    reduktionen = np.array([p.reduktion_prozent for p in gueltig], dtype=np.float64)
    letzte = float(reduktionen[-1])
    erste = float(reduktionen[0])
    zerfallen_darueber = any(p.r is None and p.reduktion_prozent > letzte for p in liste)

    if float(rs.max() / rs.min()) < FLACH_SCHWELLE:
        r_mittel = float(np.median(rs))
        if r_mittel * auslastung_voll * sicherheit > 1.0:
            return Haltegrenze(
                "flach",
                None,
                None,
                f"Schätzung: Eine schlanke Stelle bestimmt die Festigkeit. Die "
                f"Auslastung des Ergebnisses ist schon bei {erste:.0f} % Reduktion "
                f"{r_mittel:.1f}-mal so hoch wie im vollen Entwurfsraum und bleibt es bei allen "
                f"untersuchten "
                f"Reduktionen; weniger Reduktion hilft nicht. Das Teil braucht an dieser Stelle "
                f"mehr Material oder eine andere Geometrie.",
            )

    raster = np.arange(0.0, letzte + RASTER_PP / 2.0, RASTER_PP)
    r_kurve = np.maximum.accumulate(_kurve_r(gueltig)(raster))

    ueber = np.flatnonzero(r_kurve * auslastung_voll * sicherheit >= 1.0)
    if ueber.size == 0:
        if zerfallen_darueber:
            return Haltegrenze(
                "zerfall",
                letzte,
                None,
                f"Schätzung: Bis etwa {letzte:.0f} % Reduktion hält das Teil mindestens; darüber "
                f"zerfällt der Entwurf in lose Teile. Dort endet die Machbarkeit.",
            )
        return Haltegrenze(
            "mindestens",
            letzte,
            None,
            f"Schätzung: Bis {letzte:.0f} % Reduktion (höchste untersuchte) hält das Teil "
            f"mindestens; darüber ist nichts untersucht.",
        )
    vorhersage = float(raster[ueber[0]])
    unten_pp = max(0.0, vorhersage - SPANNE_UNTEN_PP)
    oben_pp = min(REDUKTION_MAX_SPANNE, vorhersage + SPANNE_OBEN_PP)
    return Haltegrenze(
        "grenze",
        vorhersage,
        (unten_pp, oben_pp),
        f"Schätzung: Das Teil hält bis etwa {vorhersage:.0f} % Gewichtsreduktion (Spanne "
        f"{unten_pp:.0f} bis {oben_pp:.0f} %). Grundlage sind Kurzläufe auf grobem Gitter ohne "
        f"Festigkeitsbedingung; die Festigkeitskennwerte sind angesetzt.",
    )


def sicherheitsraster(auslastung_voll: float, anzahl: int = 25) -> tuple[float, ...]:
    """Die Sicherheitsfaktoren der Linie: von 1 bis zur Grenze des vollen Raums, höchstens 10.

    Beim Faktor 1 / F hat schon der volle Entwurfsraum keine Reserve mehr; darüber gibt es keine
    Reduktion. Ist F >= 1, hält schon der volle Raum bei Faktor 1 nicht: nur der Punkt 1.

    Raises:
        ValueError: bei nicht positivem oder nicht endlichem F oder weniger als 2 Punkten.
    """
    if not math.isfinite(auslastung_voll) or auslastung_voll <= 0.0:
        raise ValueError(
            "Die Auslastung des vollen Entwurfsraums muss positiv und endlich sein, "
            f"angegeben ist {auslastung_voll}."
        )
    if anzahl < 2:
        raise ValueError(f"Das Raster braucht mindestens zwei Punkte, angegeben sind {anzahl}.")
    ende = min(1.0 / auslastung_voll, SICHERHEIT_ANZEIGE_MAX)
    if ende <= 1.0:
        return (1.0,)
    return tuple(float(s) for s in np.linspace(1.0, ende, anzahl))


def haltegrenzen_je_sicherheit(
    punkte: list[Stuetzpunkt], auslastung_voll: float, sicherheiten: tuple[float, ...]
) -> tuple[Haltegrenze, ...]:
    """Die Haltegrenze zu jedem Sicherheitsfaktor: die Linie des Diagramms.

    Die Kurve R(V) ist dieselbe; nur die Grenze `1 / Sicherheit` wandert. Je größer der Faktor,
    desto kleiner die Reduktion.
    """
    return tuple(bestimme_haltegrenze(punkte, auslastung_voll, sicherheit=s) for s in sicherheiten)


def ziel_warnung(haltegrenze: Haltegrenze, ziel_prozent: float, sicherheit: float) -> str | None:
    """Der Satz vor dem Generieren, wenn das Ziel jenseits der Schätzung liegt; sonst `None`.

    Warnt nur, wo die Analyse etwas **behauptet**: bei `grenze` über der Schätzung (milde im oberen
    Teil der Spanne, deutlich darüber), bei `zerfall` über der Machbarkeit, bei `voll_zu_hoch` und
    `flach` immer. Bei `mindestens` wird nie gewarnt: Darüber ist nichts untersucht.

    Raises:
        ValueError: bei einem Ziel außerhalb von 0 bis 100 Prozent (ausschließlich).
    """
    if not math.isfinite(ziel_prozent) or not 0.0 < ziel_prozent < 100.0:
        raise ValueError(
            f"Das Ziel muss zwischen 0 und 100 Prozent liegen (ausschließlich), "
            f"angegeben ist {ziel_prozent}."
        )
    kopf = f"Die Schnellanalyse (Sicherheitsfaktor {sicherheit:g}) sagt: "
    if haltegrenze.urteil in ("voll_zu_hoch", "flach"):
        return kopf + haltegrenze.text
    if haltegrenze.urteil == "zerfall" and haltegrenze.reduktion_prozent is not None:
        if ziel_prozent > haltegrenze.reduktion_prozent:
            return (
                kopf + f"Bis etwa {haltegrenze.reduktion_prozent:.0f} % Reduktion hält das Teil "
                f"mindestens; darüber zerfällt der Entwurf in lose Teile. Dein Ziel von "
                f"{ziel_prozent:.0f} % liegt darüber."
            )
        return None
    if haltegrenze.urteil != "grenze" or haltegrenze.reduktion_prozent is None:
        return None
    geschaetzt = haltegrenze.reduktion_prozent
    if ziel_prozent <= geschaetzt:
        return None
    unten, oben = haltegrenze.spanne_prozent or (geschaetzt, geschaetzt)
    beschreibung = (
        f"Das Teil hält bis etwa {geschaetzt:.0f} % Reduktion "
        f"(Spanne {unten:.0f} bis {oben:.0f} %). "
    )
    if ziel_prozent <= oben:
        return (
            kopf + beschreibung + f"Dein Ziel von {ziel_prozent:.0f} % liegt im oberen Teil der "
            "Spanne: Es kann halten, ist aber nicht sicher."
        )
    return kopf + beschreibung + f"Dein Ziel von {ziel_prozent:.0f} % liegt darüber."
