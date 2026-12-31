# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schnellanalyse: der Ablauf mit Kurzläufen auf grobem Gitter.

Entwurf: `docs/schnellanalyse_entwurf.md`; Kurve und Haltegrenze stehen in `analyse/schnell.py`.

Ablauf: Gitter wählen (nie feiner als die Kante des Nutzers), die Auslastung F des vollen
Entwurfsraums bestimmen, dann je Reduktion einen Kurzlauf **ohne Festigkeitsbedingung** und daraus
R = Auslastung des Ergebnisses / F. Die Bedingung bleibt aus, weil sie bei scharfem Entwurf keine
Wirkung mehr hat (Arbeitsstand 19.11.2026). Gemessen im Spike (`spikes/schnellanalyse/`): 60
Iterationen mit verkürzter Fortführung (p alle 4, beta alle 9) liefern R auf 0 bis 4 % genau gegen
150 Iterationen, im schlechtesten Fall 11 %; 30 bis 50 s je Kurzlauf bei 8.000 bis 20.000 Elementen.
**F wird am Gitter des Nutzers bestimmt**, nicht am groben (Spannungsspitzen wachsen mit feinerem
Gitter; R ist über die Kante stabil, F nicht). Anders als der Spike rechnet dieser Ablauf das
Netz **ohne** CAD-Boolean (nur für die Schwelle); das ist nicht gegen die Spike-Werte geprüft [A].
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime

from voxwerk.analyse.schnell import (
    Haltegrenze,
    Stuetzpunkt,
    bestimme_haltegrenze,
    haltegrenze_voll_zu_hoch,
    haltegrenzen_je_sicherheit,
    sicherheitsraster,
)

SICHERHEIT_STANDARD: float = 2.0
"""Voreinstellung des Sicherheitsfaktors (Nutzer, 19.11.2026): Das Teil soll die doppelte Last
aushalten. Frei änderbar, aber nicht unter 1."""

ZIEL_ELEMENTE: int = 30_000
"""Elementzahl des groben Gitters (Entwurf: 15.000 bis 40.000) [A]."""

REDUKTIONEN: tuple[float, ...] = (40.0, 70.0, 85.0)
"""Reduktionen der Kurzläufe in Prozent (Spike) [A]."""

ABBRUCH_FAKTOR: float = 1.2
"""Liegt ein Punkt bei Faktor 1 so weit über der Grenze, entfallen die höheren Reduktionen."""


@dataclass(frozen=True)
class Kurzlaufplan:
    """Wie ein Kurzlauf rechnet: Iterationen und die verkürzte Fortführung (Spike) [A]."""

    iterationen: int = 60
    strafexponent_alle: int = 4
    beta_alle: int = 9


@dataclass(frozen=True)
class Analyseergebnis:
    """Was die Schnellanalyse geliefert hat."""

    haltegrenze: Haltegrenze
    auslastung_voll: float
    stuetzpunkte: tuple[Stuetzpunkt, ...]
    voxelkante_mm: float
    elemente: int
    sicherheit: float
    sekunden: float
    auslastung_voll_gitter_mm: float = 0.0
    """Die Voxelkante, an der F bestimmt wurde: die des Nutzers, bei zu wenig Speicher die grobe."""
    sicherheiten: tuple[float, ...] = ()
    """Die Sicherheitsfaktoren der Linie im Diagramm (leer, wenn nichts gerechnet wurde)."""
    sicherheit_werkstoff: float = 1.0
    """Der Sicherheitsfaktor des Werkstoffprofils. `auslastung_voll` ist **ohne** ihn gerechnet."""
    schluessel: str = ""
    """Der Schlüssel der Aufgabe (`analyse_schluessel`), zu der das Ergebnis gehört."""
    erstellt: str = ""
    """Wann die Analyse gerechnet wurde (Datum und Uhrzeit als Text)."""
    grenzen: tuple[Haltegrenze, ...] = ()
    """Die Haltegrenze zu jedem Faktor in `sicherheiten`: die Linie des Diagramms."""
    grenzanteil_voll: float | None = None
    """Wie weit der volle Entwurfsraum am groben Gitter die engste Grenze für Verschiebung oder
    Verdrehung ausnutzt (1: ganz); nur mit `mit_grenzen` und nicht in der Datei der Analyse."""


def analyse_schluessel(konfiguration) -> str:
    """Ein Schlüssel für die Aufgabe ohne Ziel: Passt eine Analyse noch zur Aufgabe im Fenster?

    Alles außer der Zielreduktion zählt (Voxelkante, Lager, Lasten, Werkstoff, Druckvorgaben); das
    Ziel nicht, denn die Analyse kennt keines.
    """
    import hashlib
    import json
    from pathlib import Path

    from voxwerk.config.lesen import FELDER_BEWEGUNGSGRENZE, ohne_felder
    from voxwerk.config.schreiben import als_daten

    daten = dict(als_daten(konfiguration, Path(".")))
    daten.pop("ziel", None)
    for name in ("kraefte", "punktmassen"):
        if name in daten:
            daten[name] = ohne_felder(daten[name], *FELDER_BEWEGUNGSGRENZE)
    text = json.dumps(daten, sort_keys=True, default=str, ensure_ascii=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def waehle_voxelkante(volumen_mm3: float, h_nutzer_mm: float, ziel_elemente: int) -> float:
    """Die Kante des groben Gitters: Volumen durch Elementzahl, nie feiner als die des Nutzers.

    Raises:
        ValueError: bei nicht positivem Volumen, Elementzahl oder Voxelkante.
    """
    if not math.isfinite(volumen_mm3) or volumen_mm3 <= 0.0:
        raise ValueError(
            f"Das Volumen des Bauteils muss positiv sein, angegeben ist {volumen_mm3}."
        )
    if ziel_elemente < 1:
        raise ValueError(f"Die Elementzahl muss mindestens 1 sein, angegeben ist {ziel_elemente}.")
    if not math.isfinite(h_nutzer_mm) or h_nutzer_mm <= 0.0:
        raise ValueError(f"Die Voxelkante muss positiv sein, angegeben ist {h_nutzer_mm}.")
    return max(h_nutzer_mm, (volumen_mm3 / ziel_elemente) ** (1.0 / 3.0))


def feines_gitter_passt(volumen_mm3: float, h_mm: float) -> bool:
    """Ob eine Lösung am Gitter des Nutzers in den freien Speicher passt (aus dem Volumen)."""
    from voxwerk.optimize.speichergrenze import pruefe_speicher, verfuegbarer_speicher_gb

    geschaetzt = max(1, int(volumen_mm3 / h_mm**3))
    return not pruefe_speicher(geschaetzt, verfuegbarer_speicher_gb()).abbruch


def _grobe_aufgabe(konfiguration, lage: str | None, ziel_elemente: int, reduktion: float):
    """Die Aufgabe auf dem groben Gitter der Schnellanalyse, ohne Verformungsgrenze."""
    from voxwerk.config.lesen import ZielAngabe
    from voxwerk.geometry_in.aufbau import baue_aufgabe, lade_vorschau

    volumen = abs(float(lade_vorschau(konfiguration, lage).geometrie.netz.volume))
    h = waehle_voxelkante(volumen, konfiguration.voxelgroesse_mm, ziel_elemente)
    grob = replace(konfiguration, voxelgroesse_mm=h, ziel=ZielAngabe("prozent", reduktion))
    return baue_aufgabe(grob, bettflaeche=lage).aufgabe


def verformung_voll_mm(
    konfiguration, *, lage: str | None = None, ziel_elemente: int = ZIEL_ELEMENTE
) -> float:
    """Wie weit sich das voll gefüllte Bauteil an den Lastflächen verschiebt (mm), auf grobem
    Gitter.

    Die Hilfe neben der Verformungsgrenze: Ein leichteres Bauteil verformt sich fast immer mehr. Nur
    zur Orientierung; ob die Grenze erreichbar ist, prüft jeder Lauf am eigenen Gitter
    (`nachrechnung.pruefe_verformungsziel`).
    """
    from voxwerk.optimize.nachrechnung import verformung_vollstaendig_gefuellt

    return verformung_vollstaendig_gefuellt(
        _grobe_aufgabe(konfiguration, lage, ziel_elemente, REDUKTIONEN[0])
    )


def _grenzanteil_im_kurzlauf(aufgabe, grenzen, gemeinsam_mm: float | None, lauf) -> float:
    """Wie weit der (noch graue) Kurzlauf die engste Grenze ausnutzt."""
    import numpy as np

    from voxwerk.fem.operator import simp_skalierung
    from voxwerk.optimize.nachrechnung import groesster_grenzanteil

    skalierung = simp_skalierung(lauf.ergebnis.dichte, e_min=1e-9, strafexponent=3.0)
    kraefte = [np.asarray(fall.kraft_N, dtype=np.float64) for fall in aufgabe.lastfaelle]
    loesungen = lauf.funktionale.operator.loese_mehrere(skalierung, kraefte, "automatisch")
    return groesster_grenzanteil(aufgabe, grenzen, gemeinsam_mm, loesungen)


def _pruefe_reduktionen(reduktionen: tuple[float, ...]) -> tuple[float, ...]:
    if len(reduktionen) < 2:
        raise ValueError("Die Schnellanalyse braucht mindestens zwei Reduktionen für die Kurve.")
    for r in reduktionen:
        if not math.isfinite(r) or not 0.0 < r < 100.0:
            raise ValueError(
                f"Eine Reduktion muss zwischen 0 und 100 Prozent liegen (ausschließlich), "
                f"angegeben ist {r}."
            )
    if len(set(reduktionen)) != len(reduktionen):
        raise ValueError("Die Reduktionen der Kurzläufe dürfen sich nicht wiederholen.")
    return tuple(sorted(reduktionen))


def analysiere(
    konfiguration,
    *,
    sicherheit: float = SICHERHEIT_STANDARD,
    ziel_elemente: int = ZIEL_ELEMENTE,
    reduktionen: tuple[float, ...] = REDUKTIONEN,
    plan: Kurzlaufplan | None = None,
    lage: str | None = None,
    mit_grenzen: bool = False,
    melde: Callable[[str], None] = lambda _text: None,
) -> Analyseergebnis:
    """Schätzt, bis zu welcher Gewichtsreduktion das Teil hält.

    Args:
        konfiguration: Das Ergebnis von `lies_konfiguration`; Lager, Lasten, Werkstoff und
            Festigkeitskennwerte kommen von dort. Die Reduktion und die Voxelkante der Datei werden
            nicht benutzt (die Kante nur als Untergrenze).
        sicherheit: Sicherheitsfaktor des Nutzers, mindestens 1; Voreinstellung 2 (Nutzer).
        ziel_elemente: Elementzahl des groben Gitters.
        reduktionen: Die Reduktionen der Kurzläufe in Prozent, mindestens zwei.
        plan: Iterationen und Fortführung der Kurzläufe; ohne Angabe der aus dem Spike.
        lage: Name der Bauteillage; ohne Angabe gilt `richtung_wahl`.
        mit_grenzen: auch, wie weit die Grenzen für Verschiebung und Verdrehung ausgenutzt sind,
            je Kurzlauf und voll gefüllt (`Stuetzpunkt.grenzanteil`, `grenzanteil_voll`); je eine
            Lösung mehr.
        melde: Für Zwischenstände.

    Raises:
        ValueError: bei unbrauchbaren Eingaben oder wenn weniger als zwei Kurzläufe gültig sind.
    """
    from voxwerk.config.lesen import ZielAngabe
    from voxwerk.geometry_in.aufbau import baue_aufgabe, lade_vorschau
    from voxwerk.optimize import Konstanten
    from voxwerk.optimize.lauf import fuehre_lauf_aus
    from voxwerk.optimize.nachrechnung import (
        auslastung_vollstaendig_gefuellt,
        grenzanteil_vollstaendig_gefuellt,
    )
    from voxwerk.postprocess.fertigstellen import fertiges_netz
    from voxwerk.strength.pruefung import pruefe_festigkeit
    from voxwerk.strength.zusammenhang import LastknotenOhneMaterial

    beginn = time.perf_counter()
    schluessel = analyse_schluessel(konfiguration)
    erstellt = datetime.now().strftime("%d.%m.%Y %H:%M")
    if not math.isfinite(sicherheit) or sicherheit < 1.0:
        raise ValueError(
            f"Der Sicherheitsfaktor muss mindestens 1 sein, angegeben ist {sicherheit}."
        )
    reduktionen = _pruefe_reduktionen(tuple(float(r) for r in reduktionen))
    plan = plan if plan is not None else Kurzlaufplan()

    vorschau = lade_vorschau(konfiguration, lage)
    volumen = abs(float(vorschau.geometrie.netz.volume))
    h = waehle_voxelkante(volumen, konfiguration.voxelgroesse_mm, ziel_elemente)
    grob = replace(konfiguration, voxelgroesse_mm=h)

    def aufgabe_fuer(reduktion: float):
        # Ohne Frequenzbereiche: Sie kosten in jeder Iteration, und die Schätzung liest sie nicht.
        return baue_aufgabe(
            replace(grob, ziel=ZielAngabe("prozent", reduktion), frequenzbereiche=()),
            bettflaeche=lage,
        ).aufgabe

    # Die Kurzläufe rechnen ohne Bedingungen; die Grenzen werden nur ausgewertet.
    mit_ihnen = aufgabe_fuer(reduktionen[0])
    grenzen, gemeinsam = mit_ihnen.kraftgrenzen, konfiguration.ziel.verformung_mm
    erste = replace(mit_ihnen, kraftgrenzen=())
    elemente = erste.gitter.nel
    melde(f"Schnellanalyse: Voxelkante {h:.2f} mm, {elemente} Elemente (grobes Gitter).")
    # **F am Gitter des Nutzers, nicht am groben:** Spannungsspitzen wachsen mit feinerem Gitter
    # (Winkel: 0,060 bei 2,0 mm, 0,105 bei 0,7 mm); R ist über die Kante stabil, F nicht. Es ist
    # eine einzige Lösung. Passt sie nicht in den Speicher, gilt F am groben Gitter -- zu niedrig.
    h_nutzer = konfiguration.voxelgroesse_mm
    if h_nutzer >= h:
        voll, voll_h = auslastung_vollstaendig_gefuellt(erste), h
    elif feines_gitter_passt(volumen, h_nutzer):
        fein = baue_aufgabe(
            replace(konfiguration, ziel=ZielAngabe("prozent", reduktionen[0])), bettflaeche=lage
        ).aufgabe
        voll, voll_h = auslastung_vollstaendig_gefuellt(fein), h_nutzer
        melde(f"  Auslastung des vollen Entwurfsraums am Gitter des Nutzers ({h_nutzer:g} mm).")
    else:
        voll, voll_h = auslastung_vollstaendig_gefuellt(erste), h
        melde(
            f"  ACHTUNG: Das Gitter des Nutzers ({h_nutzer:g} mm) passt nicht in den freien "
            "Speicher; die Auslastung des vollen Entwurfsraums gilt am groben Gitter und "
            "unterschätzt Spannungsspitzen."
        )
    # **Der Faktor des Werkstoffprofils ist in der Auslastung schon enthalten** (Versagensindex mal
    # Profilfaktor). Gerechnet wird mit der rohen Spannung, damit der Faktor des Nutzers nicht noch
    # einmal obendrauf kommt: Bei Faktor gleich Profilwert gilt dasselbe Kriterium wie im Lauf.
    faktor_werkstoff = float(erste.material.sicherheitsfaktor)
    voll_mit = voll
    voll = voll_mit / faktor_werkstoff
    melde(
        f"  Auslastung des vollen Entwurfsraums: {voll_mit:.4f} (mit dem Sicherheitsfaktor "
        f"{faktor_werkstoff:g} des Werkstoffs), ohne ihn {voll:.4f}"
    )
    if voll * sicherheit >= 1.0:
        haltegrenze = haltegrenze_voll_zu_hoch(voll, sicherheit)
        melde(f"  {haltegrenze.text}")
        return Analyseergebnis(
            haltegrenze,
            voll,
            (),
            h,
            elemente,
            sicherheit,
            time.perf_counter() - beginn,
            voll_h,
            sicherheit_werkstoff=faktor_werkstoff,
            schluessel=schluessel,
            erstellt=erstellt,
        )

    voll_anteil = (
        grenzanteil_vollstaendig_gefuellt(erste, grenzen, gemeinsam) if mit_grenzen else None
    )
    konstanten = Konstanten(
        max_iterationen=plan.iterationen,
        strafexponent_alle=plan.strafexponent_alle,
        beta_alle=plan.beta_alle,
    )
    punkte: list[Stuetzpunkt] = []
    for reduktion in reduktionen:
        aufgabe = (
            erste
            if reduktion == reduktionen[0]
            else replace(aufgabe_fuer(reduktion), kraftgrenzen=())
        )
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=konstanten,
            mit_festigkeit=False,
            mindestgroesse_robust=not aufgabe.drucker.isotrop,
        )
        dichte = lauf.ergebnis.dichte
        # Das Feld, zu dem die Schwelle gehört (geglättet, Hohlräume gefüllt), nicht das rohe
        # (Durchsicht 28.11.2026).
        fertig = fertiges_netz(dichte, aufgabe)
        try:
            auslastung = pruefe_festigkeit(
                aufgabe, fertig.feld, schwelle=fertig.schwelle, vorlage=lauf.funktionale.operator
            ).auslastung()
        except LastknotenOhneMaterial as fehler:
            raise ValueError(
                f"Keine Schätzung der Haltegrenze möglich. Bei {reduktion:g} % Reduktion "
                f"fehlt die Lastanbindung im Voxelmodell. {fehler}"
            ) from fehler
        except RuntimeError as fehler:
            melde(f"  Reduktion {reduktion:.0f} %: Der Entwurf zerfällt ({fehler})")
            punkte.append(Stuetzpunkt(reduktion, None))
            break  # höhere Reduktionen zerfallen erst recht
        r = auslastung / voll_mit  # Verhältnis: der Werkstofffaktor kürzt sich heraus
        melde(f"  Reduktion {reduktion:.0f} %: Auslastung {auslastung:.4f}, R = {r:.2f}")
        anteil = (
            _grenzanteil_im_kurzlauf(aufgabe, grenzen, gemeinsam, lauf) if mit_grenzen else None
        )
        punkte.append(Stuetzpunkt(reduktion, r, anteil))
        gueltig = [p for p in punkte if p.r is not None]
        # Abbruch am Faktor 1, nicht am gewählten: Die Linie im Diagramm reicht bis dahin.
        if len(gueltig) >= 2 and r * voll > ABBRUCH_FAKTOR:
            break  # die Grenze ist auch bei Faktor 1 überschritten

    haltegrenze = bestimme_haltegrenze(punkte, voll, sicherheit=sicherheit)
    melde(f"  {haltegrenze.text}")
    raster = sicherheitsraster(voll)
    return Analyseergebnis(
        haltegrenze,
        voll,
        tuple(punkte),
        h,
        elemente,
        sicherheit,
        time.perf_counter() - beginn,
        voll_h,
        sicherheiten=raster,
        grenzen=haltegrenzen_je_sicherheit(punkte, voll, raster),
        grenzanteil_voll=voll_anteil,
        sicherheit_werkstoff=faktor_werkstoff,
        schluessel=schluessel,
        erstellt=erstellt,
    )
