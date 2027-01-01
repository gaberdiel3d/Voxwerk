# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Start mit einer Datei: Erst steht das Hauptfenster da, dann wird geöffnet (01.01.2027).

Beim Öffnen einer STEP-Datei fragt das Programm nach der Herstellung. Kam die Frage vor dem
Hauptfenster, lag sie unbemerkt hinter anderen Programmen.
"""

from __future__ import annotations

from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")


@pytest.mark.parametrize("datei", ["teil.step", None])
def test_das_hauptfenster_ist_vor_dem_oeffnen_sichtbar(monkeypatch, tmp_path, datei):
    from PySide6 import QtCore

    from voxwerk import dateizuordnung
    from voxwerk.ui.qt import fenster as modul

    app = qt.QApplication.instance() or qt.QApplication([])
    pfad = None if datei is None else tmp_path / datei
    gesehen: list[tuple[Path, bool]] = []
    monkeypatch.setattr(modul, "_installiere_fehlerhaken", lambda: None)
    monkeypatch.setattr(modul.stil, "wende_an", lambda _app: None)
    monkeypatch.setattr(dateizuordnung, "setze_programmkennung", lambda: None)
    monkeypatch.setattr(
        modul.Hauptfenster, "oeffne", lambda f, p: gesehen.append((p, f.isVisible()))
    )

    def kurz(*_args) -> int:
        for _ in range(5):
            app.processEvents(QtCore.QEventLoop.ProcessEventsFlag.AllEvents, 50)
        for f in app.topLevelWidgets():
            if isinstance(f, modul.Hauptfenster):
                f.close()
        return 0

    monkeypatch.setattr(qt.QApplication, "exec", kurz)
    assert modul.starte(pfad) == 0
    assert gesehen == ([] if pfad is None else [(pfad, True)])
