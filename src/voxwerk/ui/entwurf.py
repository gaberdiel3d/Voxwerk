# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine Konfiguration aus einem 3D-Modell anlegen.

## Warum es das gibt

Die Oberflaeche konnte bis zum 24.10.2026 nur eine **bestehende**
Konfiguration oeffnen; das Dateimenue filterte auf `*.yaml`. Wer
anfangen wollte, musste die YAML von Hand schreiben. Gemeldet vom
Nutzer, zusammen mit dem leeren Werkstoffmenue -- das hatte dieselbe
Ursache: ohne Konfiguration kein Projektordner, ohne Projektordner
keine Profile.

## Warum der Entwurf unvollstaendig ist, und das mit Absicht

`lies_konfiguration` verlangt **mindestens ein Lager** ("Ohne Lager ist
das Gleichungssystem nicht loesbar"). Ein Lager zu erfinden waere genau
der stille Vorgabewert, den das Projekt verbietet -- und zwar bei der
Angabe, die ueber das ganze Ergebnis entscheidet.

Der Entwurf traegt deshalb kein Lager und keine Kraft. Er ist ein
Zwischenzustand im Fenster: Das Teil steht in der 3D-Ansicht, Lager und
Kraefte werden angeklickt, und erst dann entsteht eine Datei, die der
Leser annimmt. `was_fehlt` sagt in ganzen Saetzen, was dazu noch fehlt.

## Was abgelesen und was gesetzt wird

| Groesse | woher |
|---|---|
| Bauraumdatei | das gewaehlte Modell |
| Bettflaeche | die Unterkante des Modells, Normale nach oben |
| Voxelgroesse | aus Mindestdurchmesser und duennster Richtung, siehe unten |
| Drucker | `VORGABE_DRUCKER`, im Fenster sichtbar und aenderbar |
| Werkstoff | das erste Profil aus den Quellen |
| Ziel | `VORGABE_REDUKTION_PROZENT` |

Die beiden Vorgaben sind **keine stillen** Werte: Sie stehen im Fenster
in ihren Feldern, und der Nutzer sieht sie, bevor er rechnet.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np

from voxwerk.config.lesen import MODELLLAGE, MODI, Bettflaeche, Konfiguration, ZielAngabe
from voxwerk.config.material import finde_profil_in_quellen, profilnamen_aus_quellen
from voxwerk.core.problem import VOXELTEILER, DruckerVorgaben
from voxwerk.optimize.speichergrenze import groesste_elementzahl, schaetze_speicher

#: Endungen, aus denen sich ein Entwurf bauen laesst.
MODELLENDUNGEN: tuple[str, ...] = (".step", ".stp", ".stl")

VORGABE_REDUKTION_PROZENT = 50.0
"""Womit das Zielfeld anfaengt.

Die Hälfte wegnehmen ist der Fall, mit dem die meisten anfangen, und
die Zahl steht im Fenster, bevor gerechnet wird.
"""

VORGABE_DRUCKER = DruckerVorgaben(
    schichthoehe_mm=0.2,
    ueberhangwinkel_grad=45.0,
    bruecken_laenge_mm=10.0,
    min_durchmesser_xy_mm=1.8,
    wandzahl=2,
    wandbreite_mm=0.45,
)
"""Die Druckwerte, mit denen ein Entwurf anfaengt.

Abgeschrieben aus dem Beispiel des Konzepts
(`examples/beispiel_konfiguration.yaml`) -- nicht gewaehlt. Sie stehen
im Fenster in ihren Feldern; wer einen anderen Drucker hat, sieht sie
dort und ändert sie.
"""

ELEMENTE_UEBER_DIE_DUENNSTE_RICHTUNG = 8
"""Wie viele Voxel die dünnste Richtung des Bauteils mindestens bekommt.

Ein Blech, das zwei Voxel dick ist, kann der Optimierer nicht
gestalten: Es bleibt ganz oder gar nicht, und dazwischen gibt es nichts
zu entscheiden.

**Nicht zu verwechseln mit der 31-Elemente-Regel** aus `befunde.md`.
Die sagt, wann eine **Messaufgabe** gültig ist, und ergäbe als
Vorgabewert für ein 60 x 20 x 10 mm Teil rund 360.000 Elemente. Hier
geht es um einen brauchbaren Anfangswert, nicht um eine Messung.
"""


def entwurf_aus_modell(
    modell: Path | str,
    *,
    quellen,
    einheit: str | None = None,
    drucker: DruckerVorgaben = VORGABE_DRUCKER,
    werkstoff: str | None = None,
    verfuegbar_gb: float | None = None,
    modus: str = "fdm",
) -> Konfiguration:
    """Baut aus einem STEP oder STL eine Konfiguration **ohne** Lasten.

    Args:
        modell: Die STEP- oder STL-Datei.
        quellen: Die Profilordner, siehe `config.lesen.profilquellen`.
        einheit: Die Laengeneinheit. Bei STL **noetig** -- das Format
            traegt keine, und Millimeter stillschweigend anzunehmen
            waere genau der stille Vorgabewert, den das Konzept
            ausschliesst. Bei STEP steht sie in der Datei.
        drucker: Die Druckwerte. Vorbelegt aus dem Beispiel des Konzepts.
        werkstoff: Der Dateiname eines Profils. Ohne Angabe das erste
            aus den Quellen.
        verfuegbar_gb: Der freie Speicher in GB (die Oberflaeche liest ihn). Mit Angabe startet
            die Voxelkante nie so fein, dass die Optimierung nicht hineinpasst, siehe
            `voxelgroesse_fuer`; ohne Angabe gilt nur die Empfehlung.
        modus: `fdm` (Voreinstellung) oder `isotrop` (Nicht-FDM-Modus: kein Druckverfahren,
            `version` 2, die Druckwerte entfallen, nur ein isotropes Profil gilt).

    Returns:
        Eine Konfiguration mit leerem `lager` und `kraefte`. Sie laesst
        sich **noch nicht** schreiben und lesen; `was_fehlt` sagt, was
        noch dazu muss.

    Raises:
        FileNotFoundError: wenn es die Modelldatei nicht gibt.
        ValueError: bei unbekannter Endung, fehlender Einheit zu einem
            STL oder wenn kein Profil zu finden ist.
    """
    pfad = Path(modell)
    if not pfad.is_file():
        raise FileNotFoundError(f"Die Modelldatei '{pfad}' gibt es nicht.")
    if pfad.suffix.lower() not in MODELLENDUNGEN:
        raise ValueError(
            f"'{pfad.name}' ist weder STEP noch STL. Lesbar sind: {', '.join(MODELLENDUNGEN)}."
        )

    if modus not in MODI:
        raise ValueError(f"Der Modus ist {modus!r}. Möglich sind: {', '.join(MODI)}.")
    isotrop = modus == "isotrop"
    name, profil, quelle = _waehle_werkstoff(quellen, isotrop, werkstoff)

    if pfad.suffix.lower() == ".stl" and not einheit:
        raise ValueError(
            f"Zu '{pfad.name}' fehlt die Längeneinheit. STL trägt keine -- die Datei "
            "besteht nur aus Zahlen, und Millimeter anzunehmen wäre geraten. Gib sie "
            "an (zum Beispiel 'mm' oder 'inch')."
        )

    unten, oben = _ausmasse(pfad, einheit)
    if isotrop:
        voxel = voxelgroesse_isotrop(oben - unten, verfuegbar_gb)
        return Konfiguration(
            version=2,
            modus="isotrop",
            bauraum_datei=pfad,
            bauraum_einheit=einheit,
            drucker=DruckerVorgaben.ohne_druck(voxel),
            bettflaechen=(),
            richtung_wahl=MODELLLAGE,
            material=profil,
            material_name=name,
            material_quelle=quelle,
            voxelgroesse_mm=voxel,
            ziel=ZielAngabe(einheit="prozent", wert=VORGABE_REDUKTION_PROZENT),
            lager=(),
            kraefte=(),
            geschuetzt=(),
            experte={},
            warnungen=(),
            quelle=None,
        )
    bett = Bettflaeche(
        name="flach",
        punkt_mm=np.array([unten[0], unten[1], unten[2]], dtype=np.float64),
        normale=np.array([0.0, 0.0, 1.0]),
    )
    ausdehnung = oben - unten
    empfohlen = voxelgroesse_fuer(ausdehnung, drucker.min_durchmesser_xy_mm)
    voxel = voxelgroesse_fuer(ausdehnung, drucker.min_durchmesser_xy_mm, verfuegbar_gb)
    warnungen: tuple[str, ...] = ()
    if verfuegbar_gb is not None and voxel > empfohlen * (1.0 + 1e-9):
        feiner = schaetze_speicher(max(int(np.prod(ausdehnung / empfohlen)), 1)).optimierung_gb
        warnungen = (
            f"Die Voxelkante startet bei {voxel:.3g} mm statt der empfohlenen {empfohlen:.3g} mm: "
            f"Mit {empfohlen:.3g} mm bräuchte die Optimierung rund {feiner:.0f} GB, frei sind "
            f"{verfuegbar_gb:.0f} GB (Schätzung aus Messungen an einem Bauteil). Feiner stellen "
            "geht, wenn der Speicher reicht.",
        )

    return Konfiguration(
        version=1,
        bauraum_datei=pfad,
        bauraum_einheit=einheit,
        drucker=drucker,
        bettflaechen=(bett,),
        richtung_wahl=bett.name,
        material=profil,
        material_name=name,
        material_quelle=quelle,
        voxelgroesse_mm=voxel,
        ziel=ZielAngabe(einheit="prozent", wert=VORGABE_REDUKTION_PROZENT),
        lager=(),
        kraefte=(),
        geschuetzt=(),
        experte={},
        warnungen=warnungen,
        quelle=None,
    )


def _waehle_werkstoff(quellen, isotrop: bool, werkstoff: str | None):
    """(Name, Profil, Ordner): das gewünschte oder das erste Profil, das zum Modus passt."""
    namen = profilnamen_aus_quellen(quellen, isotrop=isotrop)
    if not namen:
        art = "isotropes " if isotrop else ""
        raise ValueError(
            f"Es ist kein {art}Werkstoffprofil zu finden. Durchsucht wurden: "
            + (", ".join(str(q) for q in quellen) or "keine Ordner")
            + "."
            + (" Ein isotropes Profil trägt 'typ: isotrop'." if isotrop else "")
        )
    name = werkstoff if werkstoff is not None else namen[0]
    profil, quelle = finde_profil_in_quellen(name, quellen)
    if profil.ist_isotrop != isotrop:
        raise ValueError(
            f"Das Profil '{name}' ist "
            f"{'ein isotropes' if profil.ist_isotrop else 'kein isotropes'} Profil, der Modus "
            f"ist aber '{'isotrop' if isotrop else 'fdm'}'. Im isotropen Modus "
            "gelten nur isotrope Profile ('typ: isotrop'), im FDM-Modus nur FDM-Profile."
        )
    return name, profil, quelle


def voxelgroesse_isotrop(ausdehnung: np.ndarray, verfuegbar_gb: float | None = None) -> float:
    """Ein Anfangswert für die Voxelkante im isotropen Modus, in mm.

    Ohne Mindestdicke (die gehört zum Drucken) gibt es kein Maß, aus dem die Kante folgt. Es gilt
    nur die Regel für dünne Teile: Die dünnste Richtung bekommt mindestens
    `ELEMENTE_UEBER_DIE_DUENNSTE_RICHTUNG` Voxel. Mit Angabe des freien Speichers wird die Kante nie
    so fein, dass die Schätzung (`optimize/speichergrenze.py`, [A]) für die Quaderzahl der
    Ausdehnung nicht mehr passt; sie wird dann gröber, nie feiner.
    """
    masse = np.asarray(ausdehnung, dtype=np.float64).ravel()
    if masse.size != 3 or np.any(masse <= 0.0):
        raise ValueError(f"Die Ausdehnung muss drei positive Zahlen sein: {ausdehnung}.")
    kante = float(masse.min()) / ELEMENTE_UEBER_DIE_DUENNSTE_RICHTUNG
    if verfuegbar_gb is None:
        return kante
    n_max = groesste_elementzahl(verfuegbar_gb)
    if n_max <= 0:
        return kante
    return max(kante, float(np.cbrt(np.prod(masse) / n_max)))


def wechsle_modus(konfiguration: Konfiguration, modus: str, *, quellen) -> Konfiguration:
    """Führt eine Konfiguration in den anderen Modus über; Lager, Kräfte, Zonen und Ziel bleiben.

    Die Auswahlen stehen im CAD-System und hängen weder an einer Bettfläche noch am Druckverfahren.

    - **fdm nach isotrop:** `version` 2, neutrale Vorgaben (`DruckerVorgaben.ohne_druck`), keine
      Bettfläche, das erste isotrope Profil. Die Voxelkante bleibt.
    - **isotrop nach fdm:** die Druckvorgaben des Entwurfs (`VORGABE_DRUCKER`), die Bettfläche
      „flach“ an der Unterkante des Modells, das erste FDM-Profil. Die Voxelkante bleibt; ob sie
      zum Mindestdurchmesser passt, sagt der Knappheitshinweis im Fenster.

    Das Material wird **nicht** übernommen (ein Profil gilt nur in seinem Modus); der Nutzer wählt
    es danach im Fenster.

    Raises:
        ValueError: bei unbekanntem Modus oder wenn es kein Profil des Zielmodus gibt.
    """
    if modus not in MODI:
        raise ValueError(f"Der Modus ist {modus!r}. Möglich sind: {', '.join(MODI)}.")
    if modus == konfiguration.modus:
        return konfiguration
    name, profil, quelle = _waehle_werkstoff(quellen, modus == "isotrop", None)
    if modus == "isotrop":
        return replace(
            konfiguration,
            version=2,
            modus="isotrop",
            drucker=DruckerVorgaben.ohne_druck(konfiguration.voxelgroesse_mm),
            bettflaechen=(),
            richtung_wahl=MODELLLAGE,
            material=profil,
            material_name=name,
            material_quelle=quelle,
            warnungen=(),
        )
    unten, _oben = _ausmasse(konfiguration.bauraum_datei, konfiguration.bauraum_einheit)
    bett = Bettflaeche(
        name="flach",
        punkt_mm=np.array([unten[0], unten[1], unten[2]], dtype=np.float64),
        normale=np.array([0.0, 0.0, 1.0]),
    )
    return replace(
        konfiguration,
        version=2,
        modus="fdm",
        drucker=VORGABE_DRUCKER,
        bettflaechen=(bett,),
        richtung_wahl=bett.name,
        material=profil,
        material_name=name,
        material_quelle=quelle,
        warnungen=(),
    )


def voxelgroesse_fuer(
    ausdehnung: np.ndarray, min_durchmesser_xy_mm: float, verfuegbar_gb: float | None = None
) -> float:
    """Ein brauchbarer Anfangswert fuer die Voxelkante, in mm.

    **Speicher als Untergrenze der Kante (14.11.2026).** Mit der Empfehlung d/4 startet ein neues
    Projekt bei 1,8 mm Mindestdurchmesser mit 0,45 mm; am x-Achse-Bauteil (202 x 27 x 22 mm) waeren
    das 1,3 Millionen Elemente und nach der Speicherschaetzung 21 GB, also Abbruch vor dem Lauf.
    Ist `verfuegbar_gb` angegeben, wird die Kante nie so fein, dass die Schaetzung
    (`optimize/speichergrenze.py`, [A]) fuer die Quaderzahl der Ausdehnung nicht mehr "ok" meldet.
    Der Wert darf dann groeber sein als die Empfehlung, aber nie groeber als die Rechenuntergrenze
    d / 3 (der alte Startwert); der Knappheitshinweis sagt es. Ohne Angabe gilt nur das Folgende.

    Zwei Schranken, die kleinere gewinnt:

    1. Die empfohlene groesste Voxelkante `groesste_voxelgroesse_mm`, d / 4
       (`EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER`, gemessen, [A]). Die
       Rechenuntergrenze d/3 (`VOXELTEILER`) liegt darueber; mit d/3 kaeme
       beim Start sofort der Knappheitshinweis.
    2. Die duennste Richtung des Bauteils bekommt mindestens
       `ELEMENTE_UEBER_DIE_DUENNSTE_RICHTUNG` Voxel.

    Die zweite greift bei flachen Teilen: Ein Blech, das zwei Voxel dick
    ist, kann der Optimierer nicht gestalten.
    """
    from voxwerk.ui.eingabe import groesste_voxelgroesse_mm

    masse = np.asarray(ausdehnung, dtype=np.float64).ravel()
    if masse.size != 3 or np.any(masse <= 0.0):
        raise ValueError(f"Die Ausdehnung muss drei positive Zahlen sein: {ausdehnung}.")
    aus_durchmesser = groesste_voxelgroesse_mm(min_durchmesser_xy_mm)
    aus_bauteil = float(masse.min()) / ELEMENTE_UEBER_DIE_DUENNSTE_RICHTUNG
    kante = min(aus_durchmesser, aus_bauteil)
    if verfuegbar_gb is None:
        return kante
    # Die feinste Kante, deren Quaderzahl noch in den Speicher passt. Nie feiner als `kante`
    # (die Empfehlung), nur groeber; passt gar nichts, gilt weiter `kante` und der Begrenzer vor
    # dem Lauf sagt, was zu tun ist.
    # Nie groeber als die Rechenuntergrenze d / VOXELTEILER (der Startwert vor d/4): Sonst hobe
    # sie den Mindestdurchmesser des Nutzers an. Reicht der Speicher auch dafuer nicht, bleibt es
    # dabei, und der Begrenzer vor dem Lauf meldet es.
    n_max = groesste_elementzahl(verfuegbar_gb)
    if n_max <= 0:
        return kante
    aus_speicher = float(np.cbrt(np.prod(masse) / n_max))
    return max(kante, min(aus_speicher, min_durchmesser_xy_mm / VOXELTEILER))


def was_fehlt(konfiguration: Konfiguration) -> tuple[str, ...]:
    """Was noch fehlt, bis sich die Konfiguration rechnen laesst.

    In ganzen Saetzen und mit dem Weg dorthin: Eine Liste von
    Hauptwoertern ("Lager, Kraft") sagt einem Nutzer nicht, was er tun
    soll.
    """
    fehlt: list[str] = []
    if not konfiguration.lager and not konfiguration.federn:
        fehlt.append(
            "Es fehlt ein Lager. Klicke im Fenster die Fläche an, an der das Bauteil "
            "gehalten wird -- ohne Lager ist das Gleichungssystem nicht lösbar. Ein Federlager "
            "(Abschnitt 'federn' der Datei) genügt auch."
        )
    if not konfiguration.kraefte:
        fehlt.append(
            "Es fehlt eine Kraft. Klicke die Fläche an, an der die Last angreift, und "
            "gib ihren Betrag in Newton an."
        )
    return tuple(fehlt)


def _ausmasse(pfad: Path, einheit: str | None) -> tuple[np.ndarray, np.ndarray]:
    """Die untere und obere Ecke des Modells, in mm.

    Geladen wird ueber denselben Weg wie im Lauf -- auch die Einheit
    eines STEP kommt von dort und nicht aus einer zweiten Herleitung.
    """
    from voxwerk.geometry_in.laden import lade_geometrie

    geometrie: Any = lade_geometrie(pfad, einheit)
    grenzen = np.asarray(geometrie.netz.bounds, dtype=np.float64)
    return grenzen[0], grenzen[1]
