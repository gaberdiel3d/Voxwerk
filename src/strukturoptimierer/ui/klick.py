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

from typing import TYPE_CHECKING, Literal

import numpy as np

from strukturoptimierer.config.lesen import AuswahlAngabe, Bettflaeche

if TYPE_CHECKING:
    from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem

# Was sich aus einem einzigen Klick ohne Raten ergibt.
ARTEN: tuple[str, ...] = ("lager", "kraft", "bettflaeche")

# Welche Auswahlform dahintersteht. Alle drei sind eine Ebene -- der
# Unterschied liegt darin, wohin der Eintrag in der Datei kommt.
_ALS_EBENE = ("lager", "kraft", "ebene")


def _ins_cad(system: Druckkoordinatensystem, punkt, normale) -> tuple[np.ndarray, np.ndarray]:
    """Punkt und Richtung aus der Ansicht zurueck ins CAD-System."""
    richtung = np.asarray(normale, dtype=np.float64).ravel()
    laenge = float(np.linalg.norm(richtung))
    if not np.isfinite(laenge) or laenge < 1e-12:
        raise ValueError(
            "Die Normale der angeklickten Flaeche ist der Nullvektor. Ein Klick ohne "
            "Flaechennormale trifft keine Flaeche -- in den leeren Raum geklickt?"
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
            f"Aus einem einzelnen Klick laesst sich keine Auswahl der Art '{art}' "
            "ableiten. Ein Zylinder braucht Achse und Radius, ein Quader seine "
            "Kantenlaengen -- beides waere geraten. Moeglich sind: "
            f"{', '.join(_ALS_EBENE)}."
        )
    ort, richtung = _ins_cad(system, punkt, normale)
    return AuswahlAngabe(
        art="ebene",
        werte={"punkt_mm": ort, "normale": richtung},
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
        raise ValueError("Eine Bettflaeche braucht einen Namen; er steht spaeter in der Datei.")
    ort, richtung = _ins_cad(system, punkt, normale)
    return Bettflaeche(name=name.strip(), punkt_mm=ort, normale=-richtung)
