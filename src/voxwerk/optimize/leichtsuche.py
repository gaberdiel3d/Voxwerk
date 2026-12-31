# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""„So leicht wie möglich“: Welche Gewichtsreduktion rechnet die nächste Runde?

**Nutzerentscheidung 30.12.2026.** Statt einer Reduktion gibt der Nutzer an, was das Bauteil
einhalten muss (Festigkeit mit Sicherheitsfaktor, Verformungsgrenze); gesucht ist die größte
Reduktion, die das am fertigen Netz einhält. Jede Runde ist eine ganze Optimierung mit Nachweis
(`voxwerk/leichtsuche.py`); hier steht nur die Wahl der nächsten.

**Von leicht nach schwer.** Gemessen am 30.12.2026 (`docs/plan_marktluecken.md`): Weiterrechnen mit
mehr Material ist so gut wie ein frischer Lauf und spart bis 40 % Zeit; Weiterrechnen mit weniger
Material machte Halter1 29 % weicher und riss ein Lager ab. Weitergerechnet wird deshalb nur ab
einer leichteren Runde, sonst beginnt der Lauf frisch.

**Wie geschätzt wird.** Je Kennzahl (1 heißt: genau an der Grenze) gilt zwischen zwei gerechneten
Volumenanteilen ein Potenzgesetz, also eine Gerade in ln(Kennzahl) über ln(V). Der volle
Entwurfsraum ist immer ein Punkt davon. Die Schätzung wählt nur die Reihenfolge der Runden; ob ein
Bauteil hält, entscheidet immer die Prüfung.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from voxwerk.core.problem import REDUKTION_MAX_PROZENT, REDUKTION_MIN_PROZENT

RUNDEN_MAX = 4
"""So viele ganze Läufe rechnet die Suche höchstens [A]."""

AUFLOESUNG_PP = 2.0
"""Genauer wird die Reduktion nicht eingegrenzt (Prozentpunkte): Der Nachweis streut zwischen zwei
Vernetzungen um 3 bis 10 %."""

ZIEL_KENNZAHL = 0.95
"""Darauf zielt die Schätzung, etwas unter die Grenze: Eine Runde knapp darüber wäre verloren. Als
gehalten gilt alles bis 1. [A]"""

SCHRITT_MIN_PP = 5.0
"""Um so viel leichter wird mindestens versucht, wenn noch nichts gescheitert ist [A]."""

VOLUMEN_SCHRITT = 0.6
"""Auf einmal bleibt mindestens dieser Anteil des vorigen Volumens stehen [A]."""

ZERFALL_FAKTOR = 1.25
"""Zerfällt das Bauteil, gibt es keine Kennzahl; die nächste Runde bekommt so viel mehr Volumen
[A]."""


LETZTE_RUNDE_FAKTOR = 1.1
"""Hielt bis zur letzten Runde nichts, bekommt sie so viel mehr Volumen als geschätzt: Ein etwas
schwereres Ergebnis ist mehr wert als keines [A]."""


@dataclass(frozen=True)
class Rundenbefund:
    """Was eine Runde ergeben hat."""

    reduktion: int
    kennzahlen: Mapping[str, float]
    """Je Grenze der Wert geteilt durch das Erlaubte: „festigkeit“, „verformung“, „knicken“,
    „frequenz“."""

    maengel: tuple[str, ...] = ()
    """Was ohne Kennzahl gegen das Bauteil spricht: lose Teile, ein nicht erreichtes Lager, eine
    Prüfung, die nicht lief."""

    ungeprueft: bool = False
    """Der Nachweis lief nicht, und sonst spricht nichts gegen das Bauteil. Mehr Material hilft
    dagegen nicht."""

    ordner: Path | None = None
    strenge: float | None = None
    """Der Faktor auf alle Grenzen, mit dem ein weiterer Lauf rechnen soll
    (`nachrechnung.Verformungsempfehlung.strenge`)."""

    zu_duenn: bool = False
    """Ob das fertige Netz viel weicher ist als der Lauf, weil Streben zu dünn sind. Ab so einem
    Entwurf wird nicht weitergerechnet: Die Schwachstelle bliebe drin (Motorhalter: ab 70 % weiter
    hielten 45 % nicht, frisch hielten 55 %; 30.12.2026)."""

    def __post_init__(self) -> None:
        for name, wert in self.kennzahlen.items():
            if not math.isfinite(wert) or wert < 0.0:
                raise ValueError(f"Die Kennzahl '{name}' ist keine brauchbare Zahl: {wert}.")

    @property
    def haelt(self) -> bool:
        return not self.maengel and all(w <= 1.0 for w in self.kennzahlen.values())

    @property
    def volumen(self) -> float:
        return 1.0 - self.reduktion / 100.0


@dataclass(frozen=True)
class Runde:
    """Die nächste Runde."""

    reduktion: int
    weiter_ab: Path | None
    """Der Ordner der leichteren Runde, ab der gerechnet wird; None: frisch."""

    strenge: float | None = None


@dataclass(frozen=True)
class Ende:
    """Warum die Suche aufhört: `eingeschachtelt`, `runden`, `haengt_nicht_am_material`, `rand`
    (nichts mehr dazuzugeben), `obergrenze` (nichts mehr wegzunehmen) oder `ungeprueft` (der
    Nachweis lief nicht)."""

    art: str


def bestes_ergebnis(befunde: Sequence[Rundenbefund]) -> Rundenbefund | None:
    """Das leichteste Ergebnis, das gehalten hat, oder None."""
    return max((b for b in befunde if b.haelt), key=lambda b: b.reduktion, default=None)


def _steigung(v1: float, k1: float, v2: float, k2: float) -> float | None:
    """ln(Kennzahl) über ln(V); None, wenn die Punkte keine ergeben."""
    if k1 <= 0.0 or k2 <= 0.0 or math.isclose(v1, v2):
        return None
    return math.log(k1 / k2) / math.log(v1 / v2)


def _volumen_an_der_grenze(v: float, kennzahl: float, steigung: float | None) -> float | None:
    """Bei welchem Volumen die Kennzahl `ZIEL_KENNZAHL` erreicht; None, wenn sie nicht am Volumen
    hängt."""
    if steigung is None or steigung >= 0.0 or kennzahl <= 0.0:
        return None
    exponent = math.log(ZIEL_KENNZAHL / kennzahl) / steigung
    return v * math.exp(min(exponent, 50.0))


def _nach_reduktion(volumen: float) -> int:
    """Ganze Prozent, abgerundet (eher mehr Material), in den erlaubten Grenzen."""
    prozent = math.floor(100.0 * (1.0 - volumen) + 1e-9)
    return int(min(max(prozent, REDUKTION_MIN_PROZENT), REDUKTION_MAX_PROZENT))


def _verfehlt(b: Rundenbefund) -> list[str]:
    return [name for name, wert in b.kennzahlen.items() if wert > 1.0]


def _haengt_nicht_am_material(leicht: Rundenbefund, schwer: Rundenbefund) -> bool:
    """Ob eine Grenze auch mit fast vollem Entwurfsraum verfehlt bliebe.

    Fortgeschrieben aus zwei Runden. Der volle Entwurfsraum am Voxelmodell hilft hier nicht: Er
    hält bei Halter1 (0,81), das fertige Netz bei keiner Reduktion (1,27 bis 1,28).

    Verformung und Frequenz zählen hier nicht: Sie sind Bedingungen der Optimierung und stehen
    deshalb bei jeder Reduktion nahe an ihrer Grenze; dass der volle Entwurfsraum die Verformung
    einhält, prüft jeder Lauf vorab (`nachrechnung.pruefe_verformungsziel`).
    """
    v_ende = 1.0 - REDUKTION_MIN_PROZENT / 100.0
    for name in _verfehlt(schwer):
        if name in ("verformung", "frequenz") or name not in leicht.kennzahlen:
            continue
        wert = schwer.kennzahlen[name]
        steigung = _steigung(leicht.volumen, leicht.kennzahlen[name], schwer.volumen, wert)
        if steigung is not None and wert * (v_ende / schwer.volumen) ** steigung > 1.0:
            return True
    return False


def _mit_mehr_material(befunde: Sequence[Rundenbefund], voll: Mapping[str, float]) -> int:
    """Noch nichts hielt: Schätzung aus der schwersten Runde.

    Die Steigung kommt vom vollen Entwurfsraum und, wenn es sie gibt, von der nächstleichteren
    Runde; es gilt die flachere, die mehr Material verlangt. Der volle Raum allein (Voxelmodell,
    grobes Gitter) schätzte zu knapp, und vier Runden blieben ohne Ergebnis.
    """
    schwerste, *andere = sorted(befunde, key=lambda b: b.reduktion)
    v = schwerste.volumen
    bedarf = [ZERFALL_FAKTOR * v] if schwerste.maengel else []
    for name in _verfehlt(schwerste):
        wert = schwerste.kennzahlen[name]
        punkte = [(1.0, voll[name])] if name in voll else []
        punkte += [(b.volumen, b.kennzahlen[name]) for b in andere[:1] if name in b.kennzahlen]
        steigungen = [s for p in punkte if (s := _steigung(v, wert, *p)) is not None and s < 0.0]
        neu = _volumen_an_der_grenze(v, wert, max(steigungen, default=None))
        bedarf.append(ZERFALL_FAKTOR * v if neu is None else neu)
    # Über den Entwurfsraum hinaus geht nicht; dann die Mitte bis voll.
    neu = max(bedarf)
    if len(befunde) == RUNDEN_MAX - 1:
        neu *= LETZTE_RUNDE_FAKTOR
    if neu >= 1.0:
        neu = 0.5 * (1.0 + v)
    return min(_nach_reduktion(neu), schwerste.reduktion - int(AUFLOESUNG_PP))


def _mit_weniger_material(haelt: Rundenbefund, voll: Mapping[str, float]) -> int:
    """Alles hielt bisher: Schätzung aus der leichtesten Runde, mit begrenztem Schritt."""
    v = haelt.volumen
    bedarf = [VOLUMEN_SCHRITT * v]
    for name, wert in haelt.kennzahlen.items():
        steigung = _steigung(v, wert, 1.0, voll[name]) if name in voll else None
        neu = _volumen_an_der_grenze(v, wert, steigung)
        if neu is not None:
            bedarf.append(neu)
    return max(_nach_reduktion(max(bedarf)), haelt.reduktion + int(SCHRITT_MIN_PP))


def _dazwischen(haelt: Rundenbefund, leichter: Rundenbefund) -> int:
    """Zwischen einer Runde, die hielt, und einer leichteren, die nicht hielt.

    Geschätzt aus der verfehlten Kennzahl, aber immer in der mittleren Hälfte: So schrumpft die
    Lücke je Runde mindestens um ein Viertel, auch wenn die Schätzung danebenliegt.
    """
    luecke = leichter.reduktion - haelt.reduktion
    schaetzungen = []
    for name in _verfehlt(leichter):
        if name in haelt.kennzahlen:
            wert = haelt.kennzahlen[name]
            steigung = _steigung(haelt.volumen, wert, leichter.volumen, leichter.kennzahlen[name])
            v = _volumen_an_der_grenze(haelt.volumen, wert, steigung)
            if v is not None:
                schaetzungen.append(100.0 * (1.0 - v))
    ziel = haelt.reduktion + 0.5 * luecke
    if schaetzungen and not leichter.maengel:
        ziel = min(schaetzungen)
    ziel = min(max(ziel, haelt.reduktion + 0.25 * luecke), haelt.reduktion + 0.75 * luecke)
    return min(max(round(ziel), haelt.reduktion + 1), leichter.reduktion - 1)


def naechste_runde(befunde: Sequence[Rundenbefund], voll: Mapping[str, float]) -> Runde | Ende:
    """Die nächste Runde oder warum es keine gibt.

    Args:
        befunde: Die gerechneten Runden in ihrer Reihenfolge.
        voll: Die Kennzahlen des voll gefüllten Entwurfsraums, soweit bekannt.

    Raises:
        ValueError: ohne eine gerechnete Runde.
    """
    if not befunde:
        raise ValueError("Die Suche braucht mindestens eine Runde, bevor sie die nächste wählt.")
    if befunde[-1].ungeprueft:
        return Ende("ungeprueft")
    haelt = bestes_ergebnis(befunde)
    gescheitert = [
        b for b in befunde if not b.haelt and (haelt is None or b.reduktion > haelt.reduktion)
    ]
    leichter = min(gescheitert, key=lambda b: b.reduktion, default=None)

    if haelt is not None and leichter is not None:
        if leichter.reduktion - haelt.reduktion <= AUFLOESUNG_PP:
            return Ende("eingeschachtelt")
    if haelt is not None and leichter is None and haelt.reduktion >= REDUKTION_MAX_PROZENT:
        return Ende("obergrenze")
    if haelt is None and leichter is not None:
        if leichter.reduktion <= REDUKTION_MIN_PROZENT:
            return Ende("rand")
        darueber = sorted(gescheitert, key=lambda b: b.reduktion)
        if len(darueber) >= 2 and _haengt_nicht_am_material(darueber[1], darueber[0]):
            return Ende("haengt_nicht_am_material")
    if len(befunde) >= RUNDEN_MAX:
        return Ende("runden")

    if haelt is None:
        reduktion = _mit_mehr_material(gescheitert, voll)
    elif leichter is None:
        reduktion = _mit_weniger_material(haelt, voll)
    else:
        reduktion = _dazwischen(haelt, leichter)
    reduktion = int(min(max(reduktion, REDUKTION_MIN_PROZENT), REDUKTION_MAX_PROZENT))
    # Nur von leicht nach schwer, und nie ab einem Entwurf, der zerfallen oder zu dünn ist.
    quellen = [
        b
        for b in befunde
        if b.reduktion > reduktion and not (b.maengel or b.zu_duenn) and b.ordner is not None
    ]
    quelle = min(quellen, key=lambda b: b.reduktion, default=None)
    strengere = [b.strenge for b in befunde if b.strenge is not None]
    return Runde(
        reduktion,
        None if quelle is None else quelle.ordner,
        strengere[-1] if strengere else None,
    )


def startreduktion(
    punkte: Sequence[tuple[float, Mapping[str, float] | None]], voll: Mapping[str, float]
) -> int:
    """Die Reduktion der ersten Runde aus den Kurzläufen der Schnellanalyse.

    Args:
        punkte: (Reduktion in Prozent, Kennzahlen) je Kurzlauf; None: der Entwurf zerfiel.
        voll: Die Kennzahlen des voll gefüllten Entwurfsraums.

    Rückgabe: die Reduktion, bei der die erste Kennzahl ihre Grenze erreicht, höchstens die
    leichteste untersuchte, die nicht zerfiel.

    Raises:
        ValueError: ohne einen brauchbaren Kurzlauf.
    """
    gueltig = sorted(((r, k) for r, k in punkte if k is not None), key=lambda p: p[0])
    if not gueltig:
        raise ValueError("Für die erste Runde braucht es mindestens einen gültigen Kurzlauf.")
    start = float(gueltig[-1][0])
    for name in gueltig[0][1]:
        v_alt, k_alt = 1.0, voll.get(name)
        for reduktion, kennzahlen in gueltig:
            v, wert = 1.0 - reduktion / 100.0, kennzahlen[name]
            if wert > 1.0:
                steigung = None if k_alt is None else _steigung(v, wert, v_alt, k_alt)
                treffer = _volumen_an_der_grenze(v, wert, steigung)
                start = min(start, reduktion if treffer is None else 100.0 * (1.0 - treffer))
                break
            v_alt, k_alt = v, wert
    return _nach_reduktion(1.0 - start / 100.0)
