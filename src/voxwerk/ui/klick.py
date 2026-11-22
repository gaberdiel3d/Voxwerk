# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Vom Klick im 3D-Fenster zu einem Eintrag in der Konfigurationsdatei.

Konzept, "Oberflaeche": "**Modellansicht:** 3D-Fenster, in dem Kraefte,
Lager, geschuetzte Bereiche und Bettflaechen durch Anklicken markiert
werden."

## Die Umrechnung ist der ganze Punkt

Die Modellansicht zeigt alles im **Druckkoordinatensystem** (z =
Druckrichtung, Bettebene bei z = 0); ein Klick liefert Koordinaten in
diesem System. Die Konfigurationsdatei dagegen sagt ausdruecklich: "Alle
Koordinaten und Richtungen im CAD-Koordinatensystem; das Programm dreht sie
mit."

Wer den Klickpunkt unverrechnet hineinschreibt, erzeugt eine Datei, die
beim naechsten Oeffnen etwas anderes bedeutet. Und der Fehler versteckt
sich: Liegt das Bauteil ohnehin flach, ist die Drehung die Einheitsmatrix
und alles stimmt. Erst bei einer gekippten Lage sitzt das Lager woanders.

## Was aus einem Klick folgt -- und was nicht

Ein Klick auf eine Flaeche gibt einen Punkt und eine Normale. Daraus wird
eine **Ebene**, und die taugt fuer Lager, Kraefte und Bettflaechen.

Fuer `zylinder`, `hohlzylinder` und `quader` reicht ein Klick **nicht**:
Sie brauchen Achse, Radius oder Kantenlaengen. Die aus einem einzelnen
Punkt zu raten waere der Anfang stiller Annahmen; sie bleiben vorerst der
Datei vorbehalten, und `ARTEN` sagt, was hier geht.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING, Literal

import numpy as np

from voxwerk.config.lesen import AuswahlAngabe, Bettflaeche
from voxwerk.ui.flaechen import Ebenenfund, Zylinderfund

if TYPE_CHECKING:
    from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

# Was sich aus einem einzigen Klick ohne Raten ergibt.
ARTEN: tuple[str, ...] = ("lager", "kraft", "bettflaeche", "geschuetzt")

# Welche Auswahlform dahintersteht. Alle drei sind eine Ebene -- der
# Unterschied liegt darin, wohin der Eintrag in der Datei kommt.
_ALS_EBENE = ("lager", "kraft", "ebene")


def _ins_cad(system: Druckkoordinatensystem, punkt, normale) -> tuple[np.ndarray, np.ndarray]:
    """Punkt und Richtung aus der Ansicht zurueck ins CAD-System."""
    richtung = np.asarray(normale, dtype=np.float64).ravel()
    laenge = float(np.linalg.norm(richtung))
    if not np.isfinite(laenge) or laenge < 1e-12:
        raise ValueError(
            "Die Normale der angeklickten Fläche ist der Nullvektor. Ein Klick ohne "
            "Flächennormale trifft keine Fläche -- in den leeren Raum geklickt?"
        )
    im_cad = np.asarray(system.punkt_zurueck(np.asarray(punkt, dtype=np.float64)))
    richtung_cad = np.asarray(system.richtung_zurueck(richtung / laenge))
    return im_cad, richtung_cad / float(np.linalg.norm(richtung_cad))


def auswahl_aus_klick(
    system: Druckkoordinatensystem,
    punkt,
    normale,
    art: Literal["lager", "kraft", "ebene"] = "ebene",
) -> AuswahlAngabe:
    """Macht aus einem Klick eine Auswahl fuer die Konfigurationsdatei.

    Args:
        system: Das Druckkoordinatensystem der gezeigten Aufgabe.
        punkt: Der getroffene Punkt, **im Druckkoordinatensystem**.
        normale: Die Flaechennormale dort, ebenfalls im Druck-System.
        art: "lager", "kraft" oder "ebene" -- alle drei ergeben eine Ebene.

    Raises:
        ValueError: bei unbekannter Art oder einer Normalen von Laenge null.
    """
    if art not in _ALS_EBENE:
        raise ValueError(
            f"Aus einem einzelnen Klick lässt sich keine Auswahl der Art '{art}' "
            "ableiten. Ein Zylinder braucht Achse und Radius, ein Quader seine "
            "Kantenlängen -- beides wäre geraten. Möglich sind: "
            f"{', '.join(_ALS_EBENE)}."
        )
    ort, richtung = _ins_cad(system, punkt, normale)
    return AuswahlAngabe(
        art="ebene",
        werte={"punkt_mm": ort, "normale": richtung},
    )


def flaeche_aus_fund(system: Druckkoordinatensystem, fund: Zylinderfund) -> AuswahlAngabe:
    """Die angeklickte Zylinderfläche als Auswahl für Lager oder Kraft.

    Konzept: "In der GUI später durch Anklicken im 3D-Fenster;
    **Bohrungen erkennt das Programm dann aus den Zylinderflächen** der
    STEP-Datei und bietet sie zur Markierung an." Ein Lager an einer
    Bohrung ist der Zylinder, nicht eine Ebene durch den Trefferpunkt --
    eine Ebene würde quer durch das Loch schneiden und Knoten auf der
    ganzen Schnittfläche greifen.
    """
    mitte = np.asarray(system.punkt_zurueck(np.asarray(fund.mittelpunkt_mm, dtype=float)))
    achse = np.asarray(system.richtung_zurueck(np.asarray(fund.achse, dtype=float)))
    return AuswahlAngabe(
        art="zylinder",
        werte={
            "mittelpunkt_mm": mitte,
            "achse": achse / float(np.linalg.norm(achse)),
            "radius_mm": float(fund.radius_mm),
            "laenge_mm": float(fund.laenge_mm),
        },
    )


def wandung_aus_fund(
    system: Druckkoordinatensystem,
    fund: Zylinderfund,
    *,
    wandstaerke_mm: float,
) -> AuswahlAngabe:
    """Macht aus einer gefundenen Zylinderflaeche eine Auswahl.

    Ein **Loch** ergibt einen Hohlzylinder: Das Material liegt aussen,
    geschuetzt werden soll die Wandung um die Bohrung. Ein **Zapfen**
    ergibt einen Zylinder: Dort liegt das Material innen, und zu
    schuetzen ist er selbst.

    Die Wandstaerke steht in keiner Geometrie -- wie viel Material um
    eine Bohrung stehen bleiben soll, entscheidet der Nutzer. Sie kommt
    deshalb von aussen herein und wird hier nur geprueft.

    Args:
        system: Das Druckkoordinatensystem der gezeigten Aufgabe.
        fund: Die Flaeche, **im Druckkoordinatensystem**.
        wandstaerke_mm: Wie weit die Zone ueber den Radius hinausreicht.

    Raises:
        ValueError: bei einer Wandstaerke, die keine ist.
    """
    if not math.isfinite(wandstaerke_mm) or wandstaerke_mm <= 0.0:
        raise ValueError(
            f"Die Wandstärke muss größer als null sein, angegeben ist {wandstaerke_mm}. "
            "Ein Hohlzylinder ohne Wand umschließt kein einziges Element -- die "
            "Markierung wäre wirkungslos, ohne dass man es sieht."
        )

    mitte = np.asarray(system.punkt_zurueck(np.asarray(fund.mittelpunkt_mm, dtype=float)))
    achse = np.asarray(system.richtung_zurueck(np.asarray(fund.achse, dtype=float)))
    achse = achse / float(np.linalg.norm(achse))

    if not fund.loch:
        # **Der Offset gilt auch hier.** Beim ersten Entwurf bekam der
        # Zapfen nur seinen gemessenen Radius, die eingegebene Zahl fiel
        # still unter den Tisch -- und der Nutzer haette eine Zone
        # bestellt und eine andere bekommen. Beim Loch waechst der
        # aeussere Radius, beim Zapfen der Radius selbst.
        return AuswahlAngabe(
            art="zylinder",
            werte={
                "mittelpunkt_mm": mitte,
                "achse": achse,
                "radius_mm": float(fund.radius_mm) + float(wandstaerke_mm),
                "laenge_mm": float(fund.laenge_mm),
            },
        )
    return AuswahlAngabe(
        art="hohlzylinder",
        werte={
            "mittelpunkt_mm": mitte,
            "achse": achse,
            "innen_radius_mm": float(fund.radius_mm),
            "aussen_radius_mm": float(fund.radius_mm) + float(wandstaerke_mm),
            "laenge_mm": float(fund.laenge_mm),
        },
    )


SEITEN: tuple[str, ...] = ("beidseitig", "ins Bauteil", "nach außen")
"""Wohin die Zone um eine **Fläche** reicht.

Der Nutzer hat es so beschrieben: "wie eine symmetrische Extrusion (im
CAD) in beide Seiten oder eine, je nach Auswahl". `beidseitig` legt den
Offset auf **jede** Seite der Fläche, die beiden anderen nur auf eine --
"ins Bauteil" entgegen der Flächennormalen, denn die zeigt nach außen.
"""


def zone_aus_ebene(
    system: Druckkoordinatensystem,
    fund: Ebenenfund,
    *,
    offset_mm: float,
    seite: str = "beidseitig",
) -> AuswahlAngabe:
    """Macht aus einer angeklickten Fläche eine geschützte Zone.

    Die Zone ist die Fläche, um `offset_mm` **senkrecht** herausgezogen
    -- quer dazu bleibt sie so groß wie das angeklickte Flächenstück.
    Das ist die Extrusion, die der Nutzer gemeint hat; in der Fläche zu
    wachsen hieße, Material zu schützen, auf das niemand geklickt hat.

    Args:
        system: Das Druckkoordinatensystem der gezeigten Aufgabe.
        fund: Das Flächenstück, **im Druckkoordinatensystem**.
        offset_mm: Wie weit die Zone über die Fläche hinausreicht, je Seite.
        seite: Einer der Werte aus `SEITEN`.

    Raises:
        ValueError: bei einem Offset, der keiner ist, einer unbekannten
            Seite oder einem Flächenstück ohne Ausdehnung.
    """
    if not math.isfinite(offset_mm) or offset_mm <= 0.0:
        raise ValueError(
            f"Der Offset muss größer als null sein, angegeben ist {offset_mm}. "
            "Eine Zone ohne Dicke umschließt kein einziges Element."
        )
    if seite not in SEITEN:
        raise ValueError(f"Unbekannte Seite '{seite}'. Möglich sind: {', '.join(SEITEN)}.")

    halbe = np.asarray(fund.halbe_kanten_mm, dtype=float)
    if halbe.size != 2 or np.any(halbe <= 0.0):
        raise ValueError(
            "Das angeklickte Flächenstück hat keine Ausdehnung; daraus entsteht keine Zone."
        )

    # Die Normale zeigt aus dem Bauteil heraus.
    if seite == "beidseitig":
        halbe_dicke = float(offset_mm)
        versatz = 0.0
    else:
        halbe_dicke = 0.5 * float(offset_mm)
        versatz = halbe_dicke if seite == "nach außen" else -halbe_dicke

    mitte = np.asarray(fund.mittelpunkt_mm, dtype=float) + versatz * np.asarray(
        fund.normale, dtype=float
    )
    achsen = np.vstack(
        [
            system.richtung_zurueck(np.asarray(fund.achse1, dtype=float)),
            system.richtung_zurueck(np.asarray(fund.achse2, dtype=float)),
            system.richtung_zurueck(np.asarray(fund.normale, dtype=float)),
        ]
    )
    return AuswahlAngabe(
        art="quader",
        werte={
            "mittelpunkt_mm": np.asarray(system.punkt_zurueck(mitte)),
            "achsen": achsen,
            "kanten_mm": np.array([2.0 * halbe[0], 2.0 * halbe[1], 2.0 * halbe_dicke]),
        },
    )


def bettflaeche_aus_klick(system: Druckkoordinatensystem, punkt, normale, name: str) -> Bettflaeche:
    """Macht aus einem Klick eine Druckrichtung.

    **Die Normale wird umgedreht.** Angeklickt wird die Aussenseite des
    Bauteils; eine Bettflaeche braucht die Richtung, in die das Bauteil
    liegt ("Die Normale zeigt ins Bauteil"). Wer das vergisst, stellt das
    Teil auf den Kopf, und der Ueberhangfilter arbeitet gegen die falsche
    Seite -- ein Fehler, der erst am gedruckten Teil auffaellt.

    Raises:
        ValueError: bei leerem Namen oder einer Normalen von Laenge null.
    """
    if not name or not name.strip():
        raise ValueError("Eine Bettfläche braucht einen Namen; er steht später in der Datei.")
    ort, richtung = _ins_cad(system, punkt, normale)
    return Bettflaeche(name=name.strip(), punkt_mm=ort, normale=-richtung)
