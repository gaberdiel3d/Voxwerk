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
from voxwerk.ui.flaechen import Ebenenfund, Flaechenstueckfund, Kegelfund, Zylinderfund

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


BEGRENZUNG_RAND_MM = 2.0
"""So weit über den Rand des angeklickten Flächenstücks hinaus zählen Knoten noch dazu.

Die Knoten liegen auf dem Voxelgitter, nicht auf der Kante der Fläche; die Voxelkante beträgt
höchstens 2 mm (`VOXEL_MAX_MM`). Ein kleinerer Rand ließe Knoten am Rand der Fläche aus."""

BEGRENZUNG_DICKE_MM = 3.0
"""Halbe Dicke der Begrenzung senkrecht zur Ebene: größer als die Knotenwahl (eine Voxelkante)."""


def begrenzung_aus_fund(system: Druckkoordinatensystem, fund: Ebenenfund) -> dict:
    """Der Quader um das angeklickte ebene Flächenstück, im CAD-System, für die Datei.

    Mitte und Achsen des Fundes stehen im Druckkoordinatensystem; wie alle Angaben der Datei werden
    sie ins CAD-System zurückgerechnet. Die dritte Achse ist die Normale der Ebene.
    """
    mitte = np.asarray(system.punkt_zurueck(np.asarray(fund.mittelpunkt_mm, dtype=np.float64)))
    achsen = np.array(
        [
            np.asarray(system.richtung_zurueck(np.asarray(a, dtype=np.float64)), dtype=np.float64)
            for a in (fund.achse1, fund.achse2, fund.normale)
        ]
    )
    achsen = achsen / np.linalg.norm(achsen, axis=1, keepdims=True)
    halbe = np.asarray(fund.halbe_kanten_mm, dtype=np.float64).ravel()
    return {
        "mittelpunkt_mm": mitte,
        "achsen": achsen,
        "kanten_mm": 2.0
        * np.array(
            [halbe[0] + BEGRENZUNG_RAND_MM, halbe[1] + BEGRENZUNG_RAND_MM, BEGRENZUNG_DICKE_MM]
        ),
    }


def auswahl_aus_klick(
    system: Druckkoordinatensystem,
    punkt,
    normale,
    art: Literal["lager", "kraft", "ebene"] = "ebene",
    fund: Ebenenfund | None = None,
) -> AuswahlAngabe:
    """Macht aus einem Klick eine Auswahl fuer die Konfigurationsdatei.

    Args:
        system: Das Druckkoordinatensystem der gezeigten Aufgabe.
        punkt: Der getroffene Punkt, **im Druckkoordinatensystem**.
        normale: Die Flaechennormale dort, ebenfalls im Druck-System.
        art: "lager", "kraft" oder "ebene" -- alle drei ergeben eine Ebene.
        fund: Das angeklickte ebene Flächenstück. **Für ein Lager und eine Kraft ist es Pflicht**:
            Die Ebene gilt dann nur dort. Ohne es gäbe es eine unbegrenzte Ebene, die jede
            Stelle des Bauteils auf ihr sperrt oder belastet (Befund am Wandwinkel, 24.11.2026);
            das lehnt die Funktion ab. Für `art="ebene"` (Symmetrie, Bettfläche) bleibt die Ebene
            unbegrenzt gemeint.

    Raises:
        ValueError: bei unbekannter Art, einer Normalen von Laenge null oder einem Lager/einer
            Kraft ohne ebenes Flächenstück (gekrümmte Fläche).
    """
    if art not in _ALS_EBENE:
        raise ValueError(
            f"Aus einem einzelnen Klick lässt sich keine Auswahl der Art '{art}' "
            "ableiten. Ein Zylinder braucht Achse und Radius, ein Quader seine "
            "Kantenlängen -- beides wäre geraten. Möglich sind: "
            f"{', '.join(_ALS_EBENE)}."
        )
    if art in ("lager", "kraft") and fund is None:
        raise ValueError(
            "Unter dem Klick liegt keine ebene Fläche und keine Bohrung, sondern eine gekrümmte "
            "Fläche (Verrundung, Freiform). Eine Ebene durch den Trefferpunkt würde jede "
            "Stelle des Bauteils auf dieser Ebene mitsperren oder mitbelasten. Gewölbte Flächen "
            "lassen sich als Ganzes nur bei einem STEP-Bauteil wählen; bei STL eine ebene Fläche "
            "oder die Wandung der Bohrung anklicken."
        )
    ort, richtung = _ins_cad(system, punkt, normale)
    werte = {"punkt_mm": ort, "normale": richtung}
    if art in ("lager", "kraft"):
        werte["begrenzung"] = begrenzung_aus_fund(system, fund)  # type: ignore[arg-type]
    return AuswahlAngabe(art="ebene", werte=werte)


def _kegelwerte(system: Druckkoordinatensystem, fund: Kegelfund) -> dict:
    """Mitte und Achse eines Kegelfunds im CAD-System; die Radien hängen an der Achsrichtung.

    `anfang` liegt bei `mitte - achse * laenge / 2`, im Fund wie in der Auswahl. Die Drehung ins
    CAD-System dreht die Achse mit, also bleibt jeder Radius an seinem Ende.
    """
    mitte = np.asarray(system.punkt_zurueck(np.asarray(fund.mittelpunkt_mm, dtype=float)))
    achse = np.asarray(system.richtung_zurueck(np.asarray(fund.achse, dtype=float)))
    return {
        "mittelpunkt_mm": mitte,
        "achse": achse / float(np.linalg.norm(achse)),
        "laenge_mm": float(fund.laenge_mm),
    }


def flaeche_aus_fund(
    system: Druckkoordinatensystem, fund: Zylinderfund | Kegelfund | Flaechenstueckfund
) -> AuswahlAngabe:
    """Die angeklickte Zylinderfläche als Auswahl für Lager oder Kraft.

    Konzept: "In der GUI später durch Anklicken im 3D-Fenster;
    **Bohrungen erkennt das Programm dann aus den Zylinderflächen** der
    STEP-Datei und bietet sie zur Markierung an." Ein Lager an einer
    Bohrung ist der Zylinder, nicht eine Ebene durch den Trefferpunkt --
    eine Ebene würde quer durch das Loch schneiden und Knoten auf der
    ganzen Schnittfläche greifen.

    Eine **Senkung** ergibt die Kegelfläche (`kegel`), etwa für die Auflage eines Schraubenkopfs.
    Eine **gewölbte CAD-Fläche** ergibt das Flächenstück (`flaechenstueck`), ihre Dreiecke im
    CAD-System.
    """
    if isinstance(fund, Flaechenstueckfund):
        return AuswahlAngabe(art="flaechenstueck", werte=_stueckwerte(system, fund))
    if isinstance(fund, Kegelfund):
        return AuswahlAngabe(
            art="kegel",
            werte={
                **_kegelwerte(system, fund),
                "radius_anfang_mm": float(fund.radius_anfang_mm),
                "radius_ende_mm": float(fund.radius_ende_mm),
            },
        )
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


def _stueckwerte(system: Druckkoordinatensystem, fund: Flaechenstueckfund) -> dict:
    """Eckpunkte (ins CAD-System zurück) und Dreiecke eines Flächenstücks."""
    return {
        "eckpunkte_mm": np.asarray(system.punkt_zurueck(np.asarray(fund.punkte_mm, dtype=float))),
        "dreiecke": np.asarray(fund.dreiecke, dtype=np.int64),
    }


def wandung_aus_fund(
    system: Druckkoordinatensystem,
    fund: Zylinderfund | Kegelfund | Flaechenstueckfund,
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

    if isinstance(fund, Flaechenstueckfund):
        # Die Schale unter einer gewölbten Fläche, ins Material hinein (`Flaechenschale`).
        return AuswahlAngabe(
            art="flaechenschale",
            werte={**_stueckwerte(system, fund), "dicke_mm": float(wandstaerke_mm)},
        )
    if isinstance(fund, Kegelfund):
        # **Die Schale um eine Senkung ist ein Loft** (Entscheidung des Nutzers, 26.11.2026):
        # beide Kreise um den Offset größer. Außen derselbe Winkel, und am Übergang passt sie
        # ohne Stufe auf den Ring der Bohrung; senkrecht zur Fläche ist die Wand t * cos(alpha).
        if not fund.loch:
            raise ValueError(
                "Unter dem Klick liegt ein kegeliger Zapfen, keine Senkung. Eine Schutzzone um "
                "einen Kegelzapfen ist nicht vorgesehen; markiere ihn mit einem Quader oder in "
                "der Konfigurationsdatei."
            )
        t = float(wandstaerke_mm)
        return AuswahlAngabe(
            art="hohlkegel",
            werte={
                **_kegelwerte(system, fund),
                "innen_radius_anfang_mm": float(fund.radius_anfang_mm),
                "innen_radius_ende_mm": float(fund.radius_ende_mm),
                "aussen_radius_anfang_mm": float(fund.radius_anfang_mm) + t,
                "aussen_radius_ende_mm": float(fund.radius_ende_mm) + t,
            },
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
