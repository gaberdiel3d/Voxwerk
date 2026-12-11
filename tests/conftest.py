# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Gemeinsame Vorbereitung fuer die Tests.

Das Paket `voxwerk` liegt unter src/ und ist im Bearbeitungsmodus
installiert, es braucht hier nichts. Die Spike-Skripte liegen dagegen ausserhalb
des Pakets; damit Tests sie einbinden koennen, kommt spikes/ auf den Suchpfad.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Qt ohne sichtbare Fenster: Die Oberflächentests erzeugten sonst echte Fenster mit dem Titel
# "python", die auf dem Bildschirm kurz aufblitzten (14.11.2026, gemessen). Muss vor dem ersten
# QApplication gesetzt sein; `setdefault`, damit man es zum Ansehen bewusst überschreiben kann.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

SPIKES = Path(__file__).resolve().parents[1] / "spikes"
if str(SPIKES) not in sys.path:
    sys.path.insert(0, str(SPIKES))


@pytest.fixture(autouse=True)
def eigener_profilordner(tmp_path_factory, monkeypatch):
    """Kein Test fasst den echten Profilordner des Nutzers an.

    **Der Anlass ist kein Gedankenspiel.** Beim Bau der Profilquellen
    am 24.10.2026 hat ein Test der Materialmaske `pla_eigen.yaml` in
    `%APPDATA%/voxwerk/materials` geschrieben -- in den
    echten Ordner des Nutzers, nicht in `tmp_path`. Aufgefallen ist es
    nur, weil der Test danach aus einem anderen Grund fehlschlug.

    `eigene_profile()` liest `VOXWERK_PROFILE`; die Variable
    zeigt hier auf einen Ordner je Testlauf. Automatisch fuer **jeden**
    Test, denn die Stellen, die schreiben, sind nicht alle bekannt.
    """
    monkeypatch.setenv("VOXWERK_PROFILE", str(tmp_path_factory.mktemp("eigene_profile")))


@pytest.fixture(autouse=True)
def eigener_zwischenspeicher(tmp_path_factory, monkeypatch):
    """Kein Test fasst den echten Zwischenspeicher des Nutzers an (`validation/netzspeicher.py`).

    Ein Test mit einem Ersatz-Nachweis hat am 15.11.2026 sein Feld in den echten Ordner gelegt,
    und ein zweiter Test desselben Teils bekam es von dort zurück statt seines Fehlers. Der
    Ordner ist je Test ein eigener; Tests, die den Speicher prüfen, setzen die Variable selbst.
    """
    monkeypatch.setenv("VOXWERK_ZWISCHENSPEICHER", str(tmp_path_factory.mktemp("zwischenspeicher")))


@pytest.fixture(autouse=True)
def eigene_einstellungen(tmp_path_factory, monkeypatch):
    """Kein Test schreibt in die echten Einstellungen des Nutzers (Registry unter Windows).

    Das Fenster liest und schreibt Sprache, Einheiten, Maus- und Tastenbelegung, zuletzt
    geöffnete Dateien und die Fenstergröße (`ui/qt/ablage.py`). Gefunden am 21.11.2026: Tests
    öffneten ein `Hauptfenster` mit der echten Ablage; die Liste der zuletzt geöffneten Dateien
    enthielt Beispieldateien, und ein Testwert landete in der Mausbelegung. Die Ablage liegt hier
    je Test in einer eigenen INI-Datei.
    """
    ordner = tmp_path_factory.mktemp("einstellungen")
    monkeypatch.setenv("VOXWERK_EINSTELLUNGEN", str(ordner / "einstellungen.ini"))


@pytest.fixture(autouse=True)
def eigene_datenordner(tmp_path_factory, monkeypatch):
    """`%APPDATA%` und `%LOCALAPPDATA%` zeigen in jedem Test auf einen eigenen Ordner.

    Kein Test liest oder schreibt die echten Datenordner des Nutzers (Läufe, Bibliothek,
    Fehlerprotokolle). Keiner löst die einmalige Übernahme des alten Ordners `strukturoptimierer`
    aus (`voxwerk/ordner.py`); die soll nur der echte Start machen.
    """
    monkeypatch.setenv("APPDATA", str(tmp_path_factory.mktemp("appdata")))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path_factory.mktemp("localappdata")))


@pytest.fixture(autouse=True)
def fehlerhaken_zurueck():
    """`sys.excepthook` ist nach jedem Test wieder der von vorher.

    `starte()` der Oberfläche setzt einen Haken mit modalem Dialog (`ui/qt/fenster.py`). Blieb er
    stehen, hing der Prozess beim Beenden unter Linux an diesem Dialog (23.11.2026,
    `tests/test_fehlerhaken_zurueck.py`).
    """
    vorher = sys.excepthook
    yield
    sys.excepthook = vorher


@pytest.fixture(scope="module", autouse=True)
def fenster_aufraeumen():
    """Nach jeder Testdatei alle Qt-Fenster löschen, nicht nur schließen.

    `close()` versteckt ein Fenster nur; das Objekt samt aller Unterwidgets und VTK-Ansichten
    bleibt bis zum Ende des Testlaufs liegen. Gemessen am 11.12.2026: nach 660 Oberflächentests
    3.128 Fenster mit 80.667 Widgets, und das Anlegen eines Hauptfensters dauerte statt 1,3 s
    (Datei allein) bis zu 14 s (volle Suite). Gelöscht wird je Datei, damit Fenster aus
    modulweiten Fixtures ihre Datei überleben.
    """
    yield
    if "PySide6.QtWidgets" not in sys.modules:
        return
    import gc

    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    anwendung = QApplication.instance()
    if anwendung is None:
        return
    # Ohne `close()`: Das Hauptfenster fragt beim Schließen nach ungespeicherten Änderungen, und
    # der modale Dialog hielt den Testlauf an (11.12.2026). `deleteLater` löscht ohne closeEvent.
    for fenster in anwendung.topLevelWidgets():
        fenster.hide()
        fenster.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    anwendung.processEvents()
    gc.collect()
