# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Oberflaeche (M8).

**Zwei Schichten, und die Trennung ist nicht Formsache.**

`ui/` selbst ist **qt-frei**: Umrechnungen, Grenzen, Texte, Warnungen --
alles, was gerechnet oder entschieden wird. Es laesst sich mit gewoehnlichem
pytest pruefen und laeuft auf einem Rechner ohne Bildschirm.

`ui/qt/` haelt das Fenster und sonst nichts. Es ruft hier herein und
entscheidet selbst nichts.

Der Grund steht im Konzept, Abschnitt "Code-Architektur": "Aussenwelt (STEP,
CalculiX, Gmsh, GUI) haengt ueber Adapter am Rand und enthaelt keine
Rechenlogik." Eine Engine, die Qt zum Importieren braucht, waere im Betrieb
ohne Bildschirm nicht mehr zu rechnen -- und eine Oberflaeche, die rechnet,
waere nicht zu pruefen.
"""

from voxwerk.ui.eingabe import (
    Massenbild,
    groesste_voxelgroesse_mm,
    massenbild,
    reduktion_aus_zielmasse,
)

__all__ = [
    "Massenbild",
    "groesste_voxelgroesse_mm",
    "massenbild",
    "reduktion_aus_zielmasse",
]
