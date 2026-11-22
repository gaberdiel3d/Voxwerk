# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was die Schieber des Dialogs rechnen muessen.

Konzept, "Oberflaeche": "**Gewichtsreduktion** als Schieber von 5 % bis 95 %
oder als Eingabe in Gramm oder Kilogramm. Ausgangsmasse (Entwurfsraum) und
Zielmasse stehen daneben und aendern sich sofort mit; eine Eingabe der
Zielmasse stellt den Prozentwert um." Und: "**Voxelgroesse** als Schieber
(kleiner heisst genauer), darunter die geschaetzte Rechenzeit."

## Die Masse hat zwei Bedeutungen, und beide gehoeren hin

Die Reduktion bezieht sich auf den **Entwurfsraum ohne die geschuetzten
Bereiche** -- so steht es im Konzept und so rechnet `Zielvorgabe`. Das
gedruckte Bauteil enthaelt die geschuetzten Zonen aber. Wer 60 Prozent
einstellt, bekommt deshalb kein Bauteil mit 40 Prozent der Ausgangsmasse.

Das Konzept beschriftet den Schieber mit "Ausgangsmasse (Entwurfsraum)", legt
also den Entwurfsraum zugrunde. `Massenbild` weist trotzdem **beide** Zahlen
aus: die Zielmasse des Entwurfsraums, auf die sich der Prozentwert bezieht,
und daneben die erwartete Masse des Bauteils. Das ist keine andere Bedeutung,
sondern eine Zahl mehr -- und es ist die, die der Nutzer nachher auf der
Waage hat.

## Nach oben eine Grenze, nach unten keine

Nach oben ist eine **Empfehlung** ausrechenbar: `h <= d_min / 4`
(`EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER`, gemessen, [A]); gerechnet wird
weiter mit der Rechenuntergrenze `3 * h` (`VOXELTEILER`). Die Empfehlung
steht neben dem Schieber und ist der Startwert eines neuen Entwurfs; den
Schieber selbst sperrt sie nicht. Nach unten gibt das Konzept nichts her:
kleiner heisst nur genauer und teurer.
Hier wird deshalb **keine** untere Grenze erfunden. Was eine feine
Voxelgroesse kostet, sagt die Schaetzung aus `optimize/planer.py`, die unter
dem Schieber steht -- eine gesetzte Zahl waere auf dem naechsten Rechner
falsch.

Und ueberschreiten darf man die Empfehlung: Das Konzept fuehrt die Regel
als **Warnung**, nicht als Abbruch. Den Satz dazu liefert
`config.lesen.vorgabenwarnungen`, damit im Dialog dasselbe steht wie im
Bericht.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from voxwerk.core.problem import EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER, Zielvorgabe

# Eine Tonne in Gramm. Intern wird in Tonnen gerechnet (Konzept, Einheiten),
# angezeigt wird in Gramm.
GRAMM_JE_TONNE = 1e6


@dataclass(frozen=True)
class Massenbild:
    """Die Zahlen, die neben dem Schieber stehen -- alle in Gramm."""

    entwurfsraum_g: float
    """Ausgangsmasse: der vollständig gefüllte Entwurfsraum, ohne die
    geschützten Bereiche. Darauf bezieht sich die Reduktion."""
    geschuetzt_g: float
    """Die geschützten Zonen. Sie bleiben stehen und sind keine Variablen."""
    ziel_entwurfsraum_g: float
    """Zielmasse des Entwurfsraums nach der Reduktion."""
    bauteil_g: float
    """Was am Ende gedruckt wird: Zielmasse plus geschützte Masse."""
    reduktion_prozent: float


def massenbild(
    entwurfsraum_masse_t: float, geschuetzte_masse_t: float, reduktion_prozent: float
) -> Massenbild:
    """Rechnet die Anzeige neben dem Schieber.

    Die Grenzen 5 bis 95 Prozent prueft `Zielvorgabe` -- hier werden sie
    nicht noch einmal hingeschrieben, sonst laufen zwei Fassungen
    auseinander (Lektion 27).

    Raises:
        ValueError: bei unbrauchbaren Massen oder einer Reduktion ausserhalb
            der Grenzen des Konzepts.
    """
    if not math.isfinite(entwurfsraum_masse_t) or entwurfsraum_masse_t <= 0.0:
        raise ValueError(
            f"Die Masse des Entwurfsraums muss positiv sein, angegeben ist "
            f"{entwurfsraum_masse_t} t. Ohne Entwurfsraum gibt es nichts zu reduzieren."
        )
    if not math.isfinite(geschuetzte_masse_t) or geschuetzte_masse_t < 0.0:
        raise ValueError(
            f"Die geschützte Masse darf nicht negativ sein, angegeben ist {geschuetzte_masse_t} t."
        )

    ziel = Zielvorgabe(reduktion_prozent)
    entwurfsraum_g = entwurfsraum_masse_t * GRAMM_JE_TONNE
    geschuetzt_g = geschuetzte_masse_t * GRAMM_JE_TONNE
    ziel_g = entwurfsraum_g * ziel.verbleibender_anteil
    return Massenbild(
        entwurfsraum_g=entwurfsraum_g,
        geschuetzt_g=geschuetzt_g,
        ziel_entwurfsraum_g=ziel_g,
        bauteil_g=ziel_g + geschuetzt_g,
        reduktion_prozent=ziel.gewichtsreduktion_prozent,
    )


def reduktion_aus_zielmasse(ziel_entwurfsraum_g: float, entwurfsraum_g: float) -> float:
    """Der Rueckweg: Der Nutzer tippt die Zielmasse, der Schieber folgt.

    Bezogen ist die Angabe auf den **Entwurfsraum**, so wie die Beschriftung
    des Schiebers ("Ausgangsmasse (Entwurfsraum)").

    Raises:
        ValueError: bei unbrauchbaren Massen, bei einer Zielmasse ueber der
            Ausgangsmasse, oder wenn die Reduktion ausserhalb von 5 bis 95
            Prozent laege.
    """
    for name, wert in (("Zielmasse", ziel_entwurfsraum_g), ("Ausgangsmasse", entwurfsraum_g)):
        if not math.isfinite(wert) or wert <= 0.0:
            raise ValueError(f"Die {name} muss positiv sein, angegeben sind {wert} g.")
    if ziel_entwurfsraum_g > entwurfsraum_g:
        raise ValueError(
            f"Die Zielmasse {ziel_entwurfsraum_g:.3g} g ist größer als die Ausgangsmasse "
            f"{entwurfsraum_g:.3g} g. Es lässt sich nur Material entfernen, keines "
            "hinzufügen."
        )
    # Ueber `Zielvorgabe`, damit Grenzen und Meldung aus einer Quelle kommen.
    prozent = 100.0 * (1.0 - ziel_entwurfsraum_g / entwurfsraum_g)
    return Zielvorgabe(prozent).gewichtsreduktion_prozent


def groesste_voxelgroesse_mm(min_durchmesser_xy_mm: float) -> float:
    """Die **empfohlene** groesste Voxelkante: d_min / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER.

    Seit 14.11.2026 d_min / 4 statt d_min / 3 (Messung x achse test, 35 %, je ein Lauf, [A]:
    bei 3 Voxeln je Mindestdurchmesser 0,45 % der Flaeche zu duenn, bei 4 Voxeln 0,01 %).
    Das ist eine Empfehlung und der Startwert eines neuen Entwurfs, keine Sperre: Gerechnet
    wird weiter mit der Rechenuntergrenze d_rechnen = VOXELTEILER * Voxelkante (Konzept,
    "Pruefungen vor dem Rechnen": "als Faustregel gilt die dreifache Elementkante"), siehe
    `core.problem.wirksamer_mindestdurchmesser`. Wer der Empfehlung folgt, bekommt weder den
    Rechen- noch den Knappheitshinweis.

    **Eine untere Grenze gibt es hier nicht**, und das ist Absicht: Das
    Konzept nennt keine, und eine gesetzte Zahl waere auf dem naechsten
    Rechner falsch. Was eine feine Voxelgroesse kostet, sagt die Schaetzung
    des Planers unter dem Schieber.

    Raises:
        ValueError: bei unbrauchbarem Durchmesser.
    """
    if not math.isfinite(min_durchmesser_xy_mm) or min_durchmesser_xy_mm <= 0.0:
        raise ValueError(
            f"Der kleinste Durchmesser in XY muss positiv sein, angegeben ist "
            f"{min_durchmesser_xy_mm} mm."
        )
    return min_durchmesser_xy_mm / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER
