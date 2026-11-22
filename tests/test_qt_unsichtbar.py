# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Oberflächentests öffnen keine sichtbaren Fenster (14.11.2026).

Anlass: Der Nutzer sah während der Testläufe ein "Python"-Fenster kurz auf- und zugehen. Gemessen
(Fensterbeobachtung eines UI-Testlaufs): fünf sichtbare Fenster der Klasse `Qt683QWindowIcon` mit
dem Titel "python" (der Qt-Programmname) in zehn Sekunden. Abhilfe: Qt läuft in den Tests auf der
Plattform `offscreen`, gesetzt in `tests/conftest.py`.
"""

from __future__ import annotations

import os

import pytest


def test_qt_laeuft_in_den_tests_auf_der_offscreen_plattform():
    assert os.environ.get("QT_QPA_PLATFORM") == "offscreen"


def test_ein_gezeigtes_fenster_ist_nicht_auf_dem_bildschirm_sichtbar():
    qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
    app = qt.QApplication.instance() or qt.QApplication([])
    assert app.platformName() == "offscreen"
