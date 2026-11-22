# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Ablage der Einstellungen des Nutzers: Sprache, Einheiten, Maus- und Tastenbelegung,
zuletzt geöffnete Dateien, Fenstergröße.

**Eine Stelle, damit sich die Ablage umleiten lässt.** Unter Windows liegt sie in der
Registry (Schlüssel `Voxwerk` unter HKCU). Jeder Test und jedes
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


ORGANISATION = "Voxwerk"
"""Der Schlüssel der Einstellungen unter Windows (HKCU, Software); darunter der Unterschlüssel
für die Oberfläche."""

ALTE_ORGANISATION = "Strukturoptimierer"
"""Der Schlüssel bis zum 22.11.2026; nur noch für die Übernahme."""


def uebernimm_einstellungen(alt: QSettings, neu: QSettings) -> int:
    """Kopiert die Einstellungen von `alt` nach `neu`, wenn `neu` noch leer ist.

    Die alten Einstellungen werden **nicht gelöscht**. Hat `neu` schon Einträge, wird nichts
    überschrieben.

    Returns:
        Wie viele Einträge übernommen wurden.
    """
    if neu.allKeys():
        return 0
    schluessel = alt.allKeys()
    for name in schluessel:
        neu.setValue(name, alt.value(name))
    neu.sync()
    return len(schluessel)


def oeffne_ablage() -> QSettings:
    """Die Einstellungen des Nutzers, oder die Datei aus `VOXWERK_EINSTELLUNGEN`.

    Beim ersten Start nach der Umbenennung werden die Einstellungen aus dem alten Schlüssel
    übernommen.
    """
    datei = os.environ.get(UMGEBUNGSVARIABLE)
    if datei:
        return QSettings(datei, QSettings.Format.IniFormat)
    neu = QSettings(ORGANISATION, "Oberflaeche")
    uebernimm_einstellungen(QSettings(ALTE_ORGANISATION, "Oberflaeche"), neu)
    return neu
