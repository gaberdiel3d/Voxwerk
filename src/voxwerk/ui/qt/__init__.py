# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Qt-Schicht der Oberflaeche -- und sonst nichts.

**Hier wird nicht gerechnet.** Jede Zahl, jede Grenze und jeder Text kommt
aus `ui/` oder aus der Engine; dieses Paket legt Felder aufs Fenster und
verbindet Signale. Der Grund steht im Konzept, "Code-Architektur":
"Aussenwelt ... haengt ueber Adapter am Rand und enthaelt keine Rechenlogik."

Importiert wird Qt deshalb erst hier. Wer die Engine benutzt, braucht kein
PySide6 -- und auf einem Rechner ohne Bildschirm laeuft sie weiter.
"""
