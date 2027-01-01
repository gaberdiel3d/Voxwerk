# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fliehkraft: die Drehachse im Bild anklicken statt Zahlen abtippen (Nutzer, 01.01.2027).

Es läuft der echte Dialog mit seiner Ereignisschleife, am Knauf aus `test_ui_bezug.py` (Achse bei
x = 30, y = 40).
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from test_ui_drehgriff import anwendung  # noqa: F401
from test_ui_drehsymmetrie import AUSSEN, KNAUF, _klicke, knauf  # noqa: F401

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
from PySide6 import QtCore  # noqa: E402


@pytest.fixture
def f(knauf, monkeypatch):  # noqa: F811
    """Der Knauf; eine Last gibt es schon, denn die Fliehkraft gehört zu ihrem Lastfall."""
    from voxwerk.ui.qt.markierdialog import MarkierDialog

    def gleich_ok(self) -> int:
        self._annehmen()
        return int(qt.QDialog.DialogCode.Accepted)

    with monkeypatch.context() as nur_hier:
        nur_hier.setattr(MarkierDialog, "exec", gleich_ok)
        knauf._markiermodus_kraft()
        _klicke(knauf, nur_hier, KNAUF + (15, 0, 10))
        knauf._markiermodus_kraft()
    return knauf


def _im_dialog(f, tun) -> None:
    fehler: list[BaseException] = []

    def los() -> None:
        dialog = f._achsdialog
        if dialog is None:  # das Fenster ging nicht auf; der Grund kommt aus dem Aufruf unten
            return
        try:
            tun(dialog)
        except BaseException as grund:  # sonst hinge die Schleife des Dialogs
            fehler.append(grund)
            dialog.reject()

    QtCore.QTimer.singleShot(0, los)
    f._fliehkraft_festlegen()
    if fehler:
        raise fehler[0]


def _achse_im_bild(f) -> bool:
    return any(str(n).startswith("drehachse") for n in f.ansicht.actors)


def test_ein_klick_legt_die_drehachse_fest(f, monkeypatch):
    def tun(d) -> None:
        assert d.isVisible() and not d.isModal() and d.wartet()
        assert d.achsknopf.text() == "Auswählen" and not d._handfelder.ist_offen()
        _klicke(f, monkeypatch, AUSSEN)
        assert d.achsknopf.text() == "✓ Runde Außenfläche" and not d.wartet()
        assert _achse_im_bild(f)
        d._drehzahl.setValue(500.0)
        d.accept()

    _im_dialog(f, tun)
    fl = f.konfiguration.fliehkraft
    assert np.allclose(fl.achse_punkt_mm[:2], KNAUF[:2], atol=0.03)
    assert np.allclose(fl.achse_richtung, [0, 0, 1], atol=1e-3)
    assert fl.drehzahl_U_min == 500.0
    assert f._achsdialog is None and not _achse_im_bild(f)


def test_was_nicht_rund_ist_wird_erklaert(f, monkeypatch):
    def tun(d) -> None:
        _klicke(f, monkeypatch, KNAUF + (15, 0, 10))
        assert d.wartet() and "nichts Rundes" in d._achshinweis.text()
        d.reject()

    _im_dialog(f, tun)
    assert f.konfiguration.fliehkraft is None


def test_ohne_gewaehlte_achse_gibt_es_kein_ok(f):
    """Sonst gälte still eine Achse durch den Nullpunkt."""

    def tun(d) -> None:
        assert not d._ok.isEnabled()
        d._punkt[0].setze_intern(3.0)  # von Hand geht es auch
        assert d._ok.isEnabled() and d.achsknopf.text() == "✓ eigene Werte"
        d._an.setChecked(False)
        d._an.setChecked(True)
        assert d._ok.isEnabled()
        d.reject()

    _im_dialog(f, tun)


def test_beim_aendern_wartet_das_feld_erst_nach_einem_druck(f, monkeypatch):
    _im_dialog(f, lambda d: (_klicke(f, monkeypatch, AUSSEN), d.accept()))
    vorher = f.konfiguration.fliehkraft

    def tun(d) -> None:
        assert not d.wartet() and d.achsknopf.text() == "✓ festgelegt" and _achse_im_bild(f)
        _klicke(f, monkeypatch, AUSSEN)
        assert d.achsknopf.text() == "✓ festgelegt"
        d.achsknopf.click()
        assert d.wartet()
        _klicke(f, monkeypatch, AUSSEN - (0, 0, 5))
        assert d.achsknopf.text() == "✓ Runde Kante"
        d.reject()

    _im_dialog(f, tun)
    assert f.konfiguration.fliehkraft is vorher


def test_nur_rundes_leuchtet_und_der_rest_ist_gesperrt(f, monkeypatch):
    def tun(d) -> None:
        ereignis = SimpleNamespace(type=lambda: QtCore.QEvent.Type.MouseButtonPress)
        assert f._gesperrt(f._liste if hasattr(f, "_liste") else f.statusBar(), ereignis)
        for ort, leuchtet in ((KNAUF + (15, 0, 10), False), (AUSSEN, True)):
            treffer = (f._system.punkt_hin(np.asarray(ort, float)), np.array([0.0, 0, 1]))
            monkeypatch.setattr(type(f), "_picke", lambda _s, *a, t=treffer: t)
            f._zeige_flaeche_unter_zeiger()
            assert (f._hoverflaeche is not None) is leuchtet
        d._an.setChecked(False)
        assert not d.wartet()
        d.reject()

    _im_dialog(f, tun)
    assert f._hoverflaeche is None


def test_ein_anderer_modus_geht_vorher_aus(f):
    f._markiermodus_lager()
    _im_dialog(f, lambda d: (f._auswahlfenster is None or pytest.fail("noch offen"), d.reject()))
    assert f._markierung == "aus"
