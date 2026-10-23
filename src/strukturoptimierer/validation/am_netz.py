"""Prüfungen am fertigen Netz -- erreicht die Aufgabe es überhaupt noch?

## Der Befund, der dieses Modul ausgelöst hat

Beim Bau des Nachweises am Tetraedernetz (24.10.2026) scheiterte schon
der erste Schritt: Das Lager traf das fertige Netz nicht. Nachgemessen
am Testteil, 150 Iterationen, 50 % Reduktion:

| | STL reicht von … bis | Lager entfernt | Kraft entfernt |
|---|---|---|---|
| ohne geschützte Zonen | 2,18 – 21,76 mm | 2,18 mm | 2,24 mm |
| mit geschützten Zonen | 0,00 – 24,00 mm | 0,000 mm | 0,000 mm |

**Das gedruckte Teil berührte weder Lager noch Lasteinleitung.** Der
Optimierer lässt dort graues Material stehen (gemessen: Dichte 0,39 bis
0,49), die Binarisierung schneidet es weg, die Glättung zieht die
Flächen weiter ein -- und der CAD-Boolean setzt nichts zurück, er
schneidet nur zu.

**Das Voxel-FE merkt davon nichts.** Dort existieren die Lastknoten im
Gitter weiter, und graues Material trägt mit SIMP-Steifigkeit. Der
Bericht sagte "hält", über ein Bauteil, das die Last gar nicht
aufnehmen kann.

## Die Abhilfe steht im Programm

Eine geschützte Zone an Lager und Last hält das Material: Sie hat
Dichte 1, übersteht jede Schwelle, und der Vereinigungsschritt des
Booleans setzt sie exakt wieder ein. Im Fenster genügt dafür ein
Offset beim Markieren.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

ANTEIL_VOXELKANTE = 0.5
"""Ab welchem Abstand gewarnt wird, als Anteil der Voxelkante.

Gemessen: Im schlechten Fall lagen 2,18 mm zwischen Lagerfläche und
Netz (Voxelkante 2 mm), im guten 0,000 mm. Dazwischen ist viel Platz;
die halbe Voxelkante trennt beide sicher und meldet nicht bei jeder
Facettierung.
"""


@dataclass(frozen=True)
class Erreichbarkeit:
    """Wie weit eine Auswahl vom fertigen Netz entfernt ist."""

    art: str
    name: str
    abstand_mm: float
    grenze_mm: float

    @property
    def erreicht(self) -> bool:
        return self.abstand_mm <= self.grenze_mm

    def als_text(self) -> str:
        if self.erreicht:
            return f"{self.art} '{self.name}': am Netz ({self.abstand_mm:.3f} mm)"
        return (
            f"{self.art} '{self.name}' liegt {self.abstand_mm:.3f} mm vom fertigen Netz "
            f"entfernt (Grenze {self.grenze_mm:.3f} mm). Das gedruckte Bauteil reicht dort "
            "nicht hin: Die Binarisierung hat das graue Material an der Einleitung "
            "weggeschnitten, die Glättung die Fläche weiter eingezogen. **Die Rechnung "
            "gilt damit für ein anderes Bauteil als das gedruckte.** Abhilfe: die Fläche "
            "als geschützten Bereich markieren -- im Fenster genügt ein Offset beim "
            "Markieren."
        )


def pruefe_erreichbarkeit(
    konfiguration,
    system,
    netz,
    voxelkante_mm: float,
    anteil: float = ANTEIL_VOXELKANTE,
) -> tuple[Erreichbarkeit, ...]:
    """Misst für jedes Lager und jede Kraft den Abstand zum fertigen Netz.

    Args:
        konfiguration: Die gelesene Konfiguration -- sie trägt die
            Auswahlangaben.
        system: Das Druckkoordinatensystem des Aufbaus.
        netz: Das fertige Dreiecksnetz, im Druckkoordinatensystem.
        voxelkante_mm: Für die Grenze.
        anteil: Anteil der Voxelkante, ab dem gewarnt wird.

    Returns:
        Je Lager und Kraft ein Befund, in der Reihenfolge der Datei.

    Raises:
        ValueError: wenn das Netz keine Punkte hat.
    """
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl

    punkte = np.asarray(netz.vertices, dtype=np.float64)
    if punkte.size == 0:
        raise ValueError("Das Netz hat keine Punkte; daran lässt sich nichts messen.")

    grenze = float(anteil) * float(voxelkante_mm)
    befunde: list[Erreichbarkeit] = []
    for art, angaben in (("Lager", konfiguration.lager), ("Kraft", konfiguration.kraefte)):
        for angabe in angaben:
            auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, art)
            befunde.append(
                Erreichbarkeit(
                    art=art,
                    name=angabe.name,
                    abstand_mm=float(np.min(auswahl.abstand(punkte))),
                    grenze_mm=grenze,
                )
            )
    return tuple(befunde)


def warnungen(befunde) -> tuple[str, ...]:
    """Die Sätze zu den Befunden, die nicht erreicht werden."""
    return tuple(b.als_text() for b in befunde if not b.erreicht)
