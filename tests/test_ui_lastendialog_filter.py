# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Kategorien erleichtern das Bearbeiten und erhalten verdeckte Eingaben."""

from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets")


@pytest.fixture
def dialog():
    from voxwerk.config.lesen import lies_konfiguration
    from voxwerk.ui.qt.lastendialog import LastenDialog

    app = qt.QApplication.instance() or qt.QApplication([])
    k = lies_konfiguration(Path(__file__).resolve().parents[1] / "examples/test1_kragarm.yaml")
    d = LastenDialog(k)
    yield d
    d.close()
    app.processEvents()


def test_lagerfilter_zeigt_nur_passende_zeilen_und_spalten(dialog):
    from voxwerk.ui.qt.lastendialog import AUSWAHL, RICHTUNGEN

    dialog.kategorien.setCurrentIndex(1)
    assert not dialog.tabelle.isColumnHidden(RICHTUNGEN)
    assert not dialog.tabelle.isColumnHidden(AUSWAHL)
    assert dialog.tabelle.isColumnHidden(3)
    for i, zeile in enumerate(dialog._zeilen):
        assert dialog.tabelle.isRowHidden(i) == (zeile.art != "lager")


def test_filter_erhaelt_aenderungen_an_ausgeblendeten_kraeften(dialog):
    i = next(i for i, z in enumerate(dialog._zeilen) if z.ist_kraft)
    dialog.tabelle.cellWidget(i, 3).setze_intern(123.0)
    dialog.kategorien.setCurrentIndex(1)
    assert dialog.gelesene_zeilen()[i].kraft_N[0] == 123.0


def test_suche_filtert_auch_nach_geaendertem_namen(dialog):
    dialog.tabelle.item(0, 1).setText("Meine Befestigung")
    dialog.suche.setText("befestigung")
    assert not dialog.tabelle.isRowHidden(0)
    assert all(dialog.tabelle.isRowHidden(i) for i in range(1, len(dialog._zeilen)))


def test_loeschen_nach_filter_entfernt_nur_sichtbare_auswahl(dialog):
    vorher = len(dialog._zeilen)
    dialog.kategorien.setCurrentIndex(1)
    i = next(i for i, z in enumerate(dialog._zeilen) if z.art == "lager")
    name = dialog._zeilen[i].name
    dialog.tabelle.selectRow(i)
    dialog.loesche_ausgewaehlte()
    assert len(dialog._zeilen) == vorher - 1
    assert name not in [z.name for z in dialog._zeilen]


@pytest.mark.parametrize("spalte", [2, 3, 4, 5, 6, 7])
@pytest.mark.parametrize("fokus", [False, True])
def test_mausrad_ueber_zahlenfeld_scrollt_liste_ohne_wertaenderung(dialog, spalte, fokus):
    from PySide6 import QtCore, QtGui

    nummer = next(i for i, z in enumerate(dialog._zeilen) if z.ist_kraft)
    feld = dialog.tabelle.cellWidget(nummer, spalte)
    assert isinstance(feld, qt.QAbstractSpinBox)
    dialog.tabelle.setFixedHeight(80)
    dialog.show()
    if fokus:
        feld.setFocus()
    else:
        dialog.suche.setFocus()
    qt.QApplication.processEvents()
    vorher = feld.value()
    mitte = QtCore.QPointF(feld.width() / 2, feld.height() / 2)
    ereignis = QtGui.QWheelEvent(
        mitte,
        feld.mapToGlobal(mitte),
        QtCore.QPoint(0, 0),
        QtCore.QPoint(0, -120),
        QtCore.Qt.MouseButton.NoButton,
        QtCore.Qt.KeyboardModifier.NoModifier,
        QtCore.Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    qt.QApplication.sendEvent(feld, ereignis)
    assert feld.value() == vorher
    assert dialog.tabelle.verticalScrollBar().value() > 0
