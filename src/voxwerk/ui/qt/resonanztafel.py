# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Liste der Resonanzfrequenzen neben dem 3D-Bild, mit Abspielen und Ausschlag.

Die Tafel zeigt nur an und meldet, was gewählt ist; bewegt wird das Bauteil vom `Schwinger`. Eine
Schwingung hat keine berechnete Größe, deshalb stehen hier nirgends Millimeter.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Sequence

import numpy as np
from PySide6 import QtCore, QtWidgets

from voxwerk.ui import zahlen
from voxwerk.ui.sprache import uebersetze

PERIODE_S = 1.6
"""Dauer einer gezeigten Schwingung; die echte wäre für das Auge viel zu schnell."""

BILDABSTAND_MS = 30

AUSSCHLAG_STANDARD = 5
"""Größter gezeigter Ausschlag in Prozent der Bauteildiagonale, wie bei der Verformung."""

AUSSCHLAG_MAX = 20


class Resonanztafel(QtWidgets.QWidget):
    """Liste (Nummer, Hz, Massenanteile), Abspielen und Ausschlag."""

    gewaehlt = QtCore.Signal(int)
    """Eine andere Zeile: die Nummer der Schwingung ab 0."""

    abspielen = QtCore.Signal(bool)
    ausschlag = QtCore.Signal(float)
    """Größter Ausschlag als Anteil der Bauteildiagonale."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._werte: tuple[tuple[float, tuple[float, ...]], ...] = ()
        spalte = QtWidgets.QVBoxLayout(self)
        spalte.setContentsMargins(8, 0, 0, 0)
        ueberschrift = QtWidgets.QLabel("Resonanzfrequenzen")
        ueberschrift.setToolTip(
            "Frequenzen, in denen das Bauteil mit seinen Lagern und Punktmassen von selbst "
            "schwingt. Klicke eine Zeile an, um die Bewegung zu sehen."
        )
        spalte.addWidget(ueberschrift)
        self.liste = QtWidgets.QTableWidget(0, 5)
        self.liste.setHorizontalHeaderLabels(["Nr.", "Hz", "x [%]", "y [%]", "z [%]"])
        for nummer in (2, 3, 4):
            self.liste.horizontalHeaderItem(nummer).setToolTip(
                "Massenanteil: So viel der Masse schwingt in dieser Richtung mit. Drehende und "
                "gegenläufige Bewegungen haben kleine Anteile."
            )
        self.liste.verticalHeader().hide()
        self.liste.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.liste.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.liste.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        kopf = self.liste.horizontalHeader()
        kopf.setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeMode.Stretch)
        spalte.addWidget(self.liste, 1)
        self.knopf = QtWidgets.QPushButton("Anhalten")
        self.knopf.setCheckable(True)
        spalte.addWidget(self.knopf)
        zeile = QtWidgets.QHBoxLayout()
        beschriftung = QtWidgets.QLabel("Ausschlag")
        tipp = (
            "Wie weit das Bauteil im Bild schwingt. Das ist nur die Darstellung: Wie weit es "
            "wirklich ausschlägt, hängt von der Anregung und der Dämpfung ab."
        )
        beschriftung.setToolTip(tipp)
        self.schieber = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.schieber.setRange(1, AUSSCHLAG_MAX)
        self.schieber.setValue(AUSSCHLAG_STANDARD)
        self.schieber.setToolTip(tipp)
        zeile.addWidget(beschriftung)
        zeile.addWidget(self.schieber, 1)
        spalte.addLayout(zeile)
        farben = QtWidgets.QLabel("Blau bewegt sich kaum, Rot am stärksten.")
        farben.setWordWrap(True)
        farben.setProperty("rolle", "hinweis")
        spalte.addWidget(farben)
        self.setFixedWidth(260)
        self.liste.itemSelectionChanged.connect(self._zeile_gewaehlt)
        self.knopf.toggled.connect(self._umgeschaltet)
        self.schieber.valueChanged.connect(lambda w: self.ausschlag.emit(w / 100.0))
        self.hide()

    @property
    def anteil(self) -> float:
        """Der eingestellte Ausschlag als Anteil der Bauteildiagonale."""
        return self.schieber.value() / 100.0

    @property
    def nummer(self) -> int:
        return max(0, self.liste.currentRow())

    @property
    def laeuft(self) -> bool:
        return not self.knopf.isChecked()

    def fuelle(self, frequenzen_Hz: Sequence[float], massenanteile: np.ndarray) -> None:
        """Neue Schwingungen; gewählt ist danach die tiefste."""
        self._werte = tuple(
            (float(f), tuple(float(w) for w in a))
            for f, a in zip(frequenzen_Hz, massenanteile, strict=True)
        )
        with QtCore.QSignalBlocker(self.liste):
            self.liste.setRowCount(len(self._werte))
            self._schreibe()
            self.liste.setCurrentCell(0, 0)

    def beschrifte_neu(self) -> None:
        """Nach einem Sprachwechsel: Zahlen und Knopf in der neuen Schreibweise."""
        with QtCore.QSignalBlocker(self.liste):
            self._schreibe()
        self._beschrifte_knopf()

    def _schreibe(self) -> None:
        for zeile, (frequenz, anteile) in enumerate(self._werte):
            texte = [str(zeile + 1), zahlen.zahl(frequenz, 1)]
            texte += [zahlen.zahl(100.0 * w, 0) for w in anteile]
            for spalte, text in enumerate(texte):
                eintrag = QtWidgets.QTableWidgetItem(text)
                eintrag.setTextAlignment(
                    QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter
                )
                self.liste.setItem(zeile, spalte, eintrag)

    def _zeile_gewaehlt(self) -> None:
        if self.liste.selectedItems():
            self.gewaehlt.emit(self.nummer)

    def _umgeschaltet(self, _angehalten: bool) -> None:
        self._beschrifte_knopf()
        self.abspielen.emit(self.laeuft)

    def _beschrifte_knopf(self) -> None:
        self.knopf.setText(uebersetze("Anhalten" if self.laeuft else "Abspielen"))


class Schwinger(QtCore.QObject):
    """Bewegt die Punkte des gezeigten Netzes hin und her.

    Nach jedem Bild wird das nächste erst bestellt; dauert das Zeichnen länger, ruckelt die
    Bewegung, aber das Fenster bleibt bedienbar.
    """

    def __init__(self, zeichne: Callable[[float], bool], parent: QtCore.QObject) -> None:
        """`zeichne(faktor)` stellt den Ausschlag (-1 bis 1) dar; False: Es ist nichts mehr da."""
        super().__init__(parent)
        self._zeichne = zeichne
        self._beginn = 0.0
        self.uhr = QtCore.QTimer(self)
        self.uhr.setSingleShot(True)
        self.uhr.setInterval(BILDABSTAND_MS)
        self.uhr.timeout.connect(self._bild)

    @property
    def laeuft(self) -> bool:
        return self.uhr.isActive()

    def starte(self) -> None:
        self._beginn = time.perf_counter()
        self.uhr.start()

    def halte(self) -> None:
        self.uhr.stop()

    def _bild(self) -> None:
        phase = (time.perf_counter() - self._beginn) / PERIODE_S
        if self._zeichne(math.sin(2.0 * math.pi * phase)):
            self.uhr.start()
