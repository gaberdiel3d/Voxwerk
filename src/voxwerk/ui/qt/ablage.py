# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Ablage der Einstellungen des Nutzers: Sprache, Einheiten, Maus- und Tastenbelegung,
zuletzt geöffnete Dateien, Fenstergröße.

**Eine Stelle, damit sich die Ablage umleiten lässt.** Unter Windows liegt sie in der
Registry (Schlüssel `Strukturoptimierer`, `Oberflaeche` unter HKCU). Jeder Test und jedes
Hilfsskript, das ein Fenster öffnete, schrieb früher dorthin und änderte so die Einstellungen
des Nutzers (gefunden am 21.11.2026: Beispieldateien in der Liste der zuletzt geöffneten, ein
Testwert in der Mausbelegung). Ist `VOXWERK_EINSTELLUNGEN` gesetzt, liegt die Ablage in dieser
INI-Datei.
"""

from __future__ import annotations

import os

from PySide6.QtCore import QSettings

UMGEBUNGSVARIABLE = "VOXWERK_EINSTELLUNGEN"
"""Pfad einer INI-Datei, in der die Ablage statt in der Registry liegt (Tests, Hilfsskripte)."""


def oeffne_ablage() -> QSettings:
    """Die Einstellungen des Nutzers, oder die Datei aus `VOXWERK_EINSTELLUNGEN`."""
    datei = os.environ.get(UMGEBUNGSVARIABLE)
    if datei:
        return QSettings(datei, QSettings.Format.IniFormat)
    return QSettings("Strukturoptimierer", "Oberflaeche")
