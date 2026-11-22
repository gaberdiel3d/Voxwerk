# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Mausrad über Feldern der linken Spalte scrollt die Seite, ändert aber keinen Wert.

Anlass (Nutzer, 21.11.2026): Beim Hoch- und Runterscrollen änderten sich die Werte unter dem Zeiger.
"""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402

from voxwerk.ui.qt.bausteine import RadSchutz  # noqa: E402


def _rad(feld: QtWidgets.QWidget, delta: int = -120) -> None:
    mitte = QtCore.QPointF(feld.width() / 2, feld.height() / 2)
    ereignis = QtGui.QWheelEvent(
        mitte,
        feld.mapToGlobal(mitte),
        QtCore.QPoint(0, 0),
        QtCore.QPoint(0, delta),
        QtCore.Qt.MouseButton.NoButton,
        QtCore.Qt.KeyboardModifier.NoModifier,
        QtCore.Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QtWidgets.QApplication.sendEvent(feld, ereignis)


@pytest.fixture(scope="module")
def app():
    yield QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def aufbau(app):
    inhalt = QtWidgets.QWidget()
    spalte = QtWidgets.QVBoxLayout(inhalt)
    zahl = QtWidgets.QSpinBox()
    zahl.setValue(5)
    wahl = QtWidgets.QComboBox()
    wahl.addItems(["a", "b", "c"])
    schieber = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
    schieber.setValue(50)
    for teil in (zahl, wahl, schieber):
        spalte.addWidget(teil)
    spalte.addSpacing(2000)  # macht die Seite hoch genug zum Scrollen
    rolle = QtWidgets.QScrollArea()
    rolle.setWidgetResizable(True)
    rolle.setWidget(inhalt)
    rolle.resize(300, 300)
    rolle.show()
    schutz = RadSchutz(rolle)
    schutz.schuetze(inhalt)
    yield rolle, zahl, wahl, schieber, schutz
    rolle.close()


@pytest.mark.parametrize("name", ["zahl", "wahl", "schieber"])
def test_rad_scrollt_und_aendert_nichts(aufbau, name):
    rolle, zahl, wahl, schieber, _schutz = aufbau
    feld = {"zahl": zahl, "wahl": wahl, "schieber": schieber}[name]
    vorher = (zahl.value(), wahl.currentIndex(), schieber.value())
    _rad(feld, -120)
    assert (zahl.value(), wahl.currentIndex(), schieber.value()) == vorher
    assert rolle.verticalScrollBar().value() > 0


def test_mit_fokus_aendert_das_rad_den_wert(aufbau):
    _rolle, zahl, _wahl, _schieber, _schutz = aufbau
    zahl.setFocus()
    QtWidgets.QApplication.processEvents()
    if not zahl.hasFocus():
        pytest.skip("Der Fokus lässt sich in dieser Umgebung nicht setzen.")
    _rad(zahl, 120)
    assert zahl.value() == 6
