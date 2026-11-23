# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Kein Test lässt den Fehlerhaken der Oberfläche zurück (Linux-Testlauf 23.11.2026).

`starte()` ersetzt `sys.excepthook` durch einen Haken, der jeden Fehler in einem **modalen**
Dialog nennt. Blieb er nach dem Test stehen, traf ihn beim Beenden von Python ein Fehler aus dem
Abbau der Fenster (`QtInteractor.close`: "already deleted"); der Dialog wartete im Testlauf auf
einen Klick, der nie kam, und der Prozess lief nach der Zusammenfassung weiter (unter Linux mehr
als 17 Minuten lang, danach von Hand beendet, über 14.000 Zeilen "No fbo, cannot render").
`conftest.py` stellt den Haken nach jedem Test wieder her; die beiden Tests prüfen das.
"""

from __future__ import annotations

import sys

import pytest

pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

_stand: dict[str, object] = {}


def test_a_ein_test_installiert_den_haken() -> None:
    from voxwerk.ui.qt.fenster import _installiere_fehlerhaken

    _stand["vorher"] = sys.excepthook
    _installiere_fehlerhaken()
    assert sys.excepthook is not _stand["vorher"]


def test_b_der_naechste_test_sieht_wieder_den_alten_haken() -> None:
    assert "vorher" in _stand, "Dieser Test gehört hinter den ersten und läuft nicht allein."
    assert sys.excepthook is _stand["vorher"]
