# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Laufende Rechnungen und das Fenster (Audit B2, 04.12.2026).

Schließen während eines Laufs zerstörte den Rechenthread („QThread: Destroyed while thread is still
running“), und ein Projektwechsel mitten im Lauf schrieb dessen Ergebnis ins neue Projekt.
"""

from __future__ import annotations

import pytest

qt = pytest.importorskip("PySide6.QtWidgets")
pytest.importorskip("pyvistaqt")
from PySide6 import QtGui  # noqa: E402


class _Laeuft:
    def isRunning(self) -> bool:  # noqa: N802 -- wie QThread
        return True


@pytest.fixture(autouse=True)
def keine_dialoge(monkeypatch):
    """Kein Dialog darf auf eine Eingabe warten (der Test hinge sonst)."""
    for art in ("information", "warning", "critical"):
        monkeypatch.setattr(qt.QMessageBox, art, lambda *a, **k: qt.QMessageBox.StandardButton.Ok)
    monkeypatch.setattr(
        qt.QMessageBox, "question", lambda *a, **k: qt.QMessageBox.StandardButton.No
    )


@pytest.fixture
def fenster():
    from voxwerk.ui.qt.fenster import Hauptfenster

    app = qt.QApplication.instance() or qt.QApplication([])
    f = Hauptfenster()
    yield f
    f._laufwerk = None
    f._geaendert = False
    f.close()
    app.processEvents()


def test_schliessen_waehrend_lauf_fragt_und_wartet(fenster, monkeypatch):
    fenster._laufwerk = _Laeuft()
    monkeypatch.setattr(fenster, "_frage_laufender_vorgang", lambda: False)
    ereignis = QtGui.QCloseEvent()
    fenster.closeEvent(ereignis)
    assert not ereignis.isAccepted()


def test_schliessen_waehrend_lauf_sofort_beenden(fenster, monkeypatch):
    fenster._laufwerk = _Laeuft()
    beendet = []
    monkeypatch.setattr(fenster, "_frage_laufender_vorgang", lambda: True)
    monkeypatch.setattr(fenster, "_sofort_beenden", lambda: beendet.append(True))
    fenster.closeEvent(QtGui.QCloseEvent())
    assert beendet == [True]


def test_ohne_lauf_keine_frage(fenster, monkeypatch):
    monkeypatch.setattr(
        fenster, "_frage_laufender_vorgang", lambda: pytest.fail("ohne Lauf keine Frage")
    )
    ereignis = QtGui.QCloseEvent()
    fenster.closeEvent(ereignis)
    assert ereignis.isAccepted()


def test_waehrend_lauf_sind_neu_oeffnen_vorschau_und_uebernehmen_gesperrt(fenster):
    fenster._setze_bedienbar(False)
    for kennung in ("datei.neu", "datei.oeffnen", "rechnen.vorschau"):
        assert not fenster._knoepfe[kennung].isEnabled(), kennung
    assert not fenster._arbeitsoberflaeche.anwenden.isEnabled()
    fenster._setze_bedienbar(True)
    for kennung in ("datei.neu", "datei.oeffnen", "rechnen.vorschau"):
        assert fenster._knoepfe[kennung].isEnabled(), kennung


def test_oeffnen_waehrend_lauf_wird_abgelehnt(fenster, monkeypatch, tmp_path):
    fenster._laufwerk = _Laeuft()
    hinweise = []
    monkeypatch.setattr(qt.QMessageBox, "information", lambda *a, **k: hinweise.append(a[2]))
    fenster.oeffne(tmp_path / "gibt_es_nicht.sopt")
    assert hinweise and fenster.konfiguration is None
