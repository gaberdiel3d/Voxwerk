# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Strukturoptimierer: 3D-Topologieoptimierung (SIMP) fuer FDM-Bauteile.

Verbindliche Quelle ist docs/konzept.md.
"""

import os

# **Matplotlib bekommt einen bildschirmfreien Zeichensatz, bevor pyMOTO es
# importiert.** pyMOTO zieht matplotlib mit, und matplotlib sucht sich beim
# ersten Import selbst ein Fenstersystem -- auf diesem Rechner `TkAgg`.
# Laeuft bereits eine Qt-Anwendung, verweigert es den Dienst:
#
#     ImportError: Cannot load backend 'TkAgg' which requires the 'tk'
#     interactive framework, as 'qt' is currently running
#
# Gefunden, als ein Qt-Test im selben Prozess vor den Lauftests lief: zwoelf
# Tests scheiterten, jeder davon allein gruen. Es ist aber **kein**
# Testproblem -- es haette den Knopf "Generieren" in der Oberflaeche zum
# Absturz gebracht, also genau dann, wenn ein Nutzer rechnen will.
#
# Die Engine zeichnet nichts. `Agg` ist der richtige Zeichensatz dafuer, und
# `setdefault` laesst einer Anwendung, die es besser weiss, ihre eigene Wahl.
os.environ.setdefault("MPLBACKEND", "Agg")

__all__: list[str] = []
