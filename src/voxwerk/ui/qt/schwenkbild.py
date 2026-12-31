# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die kleine Zeichnung zum Schwenkbereich einer Kraft: wo 0° liegt und wohin sie sich bewegt
(Nutzer, 31.12.2026: „besonders das Rotieren der Kraftangabe“ war undurchsichtig)."""

from __future__ import annotations

import math

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.ui import zahlen
from voxwerk.ui.sprache import uebersetze

HOEHE = 150
BREITE = 300
FARBE = "#f08a24"
NABE_PX = 12.0


def endpunkt(grad: float, laenge: float) -> tuple[float, float]:
    """Wohin ein Pfeil bei `grad` zeigt, von der Nabe aus in Bildpunkten (y nach unten).

    0° zeigt nach unten. Der Blick geht entgegen der Drehachse; rechtsherum um die Achse
    (`core.drehbereich`) ist dann im Bild gegen den Uhrzeiger, also nach rechts.
    """
    w = math.radians(grad)
    return laenge * math.sin(w), laenge * math.cos(w)


class Schwenkbild(QtWidgets.QWidget):
    """Fächer zwischen zwei Winkeln, dazu der Pfeil bei 0°."""

    def __init__(self, von_grad: float, bis_grad: float) -> None:
        super().__init__()
        self.setFixedHeight(HOEHE)
        self.setMinimumWidth(BREITE)
        self._winkel = (von_grad, bis_grad)
        self.setToolTip(
            uebersetze(
                "Blick entgegen der Drehachse. Der kräftige Pfeil ist die Richtung, die oben bei "
                "der Kraft steht."
            )
        )

    def setze(self, von_grad: float, bis_grad: float) -> None:
        self._winkel = (von_grad, bis_grad)
        self.update()

    def winkel(self) -> tuple[float, float]:
        return self._winkel

    def paintEvent(self, _ereignis: QtGui.QPaintEvent) -> None:  # noqa: N802
        maler = QtGui.QPainter(self)
        maler.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        von, bis = self._winkel
        rundum = max(abs(von), abs(bis)) > 100.0
        laenge = 0.33 * HOEHE if rundum else 0.62 * HOEHE
        nabe = QtCore.QPointF(0.5 * self.width(), 0.5 * HOEHE if rundum else 24.0)
        text = self.palette().color(QtGui.QPalette.ColorRole.WindowText)

        if von < bis:
            faecher = QtGui.QColor(FARBE)
            faecher.setAlpha(70)
            maler.setPen(QtCore.Qt.PenStyle.NoPen)
            maler.setBrush(faecher)
            kreis = QtCore.QRectF(nabe.x() - laenge, nabe.y() - laenge, 2 * laenge, 2 * laenge)
            spanne = min(bis - von, 360.0)
            maler.drawPie(kreis, round(16 * (von - 90.0)), round(16 * spanne))
            blass = QtGui.QColor(FARBE)
            blass.setAlpha(150)
            for grad in (von, bis):
                if grad != 0.0:
                    self._pfeil(maler, nabe, grad, laenge, blass, f"{zahlen.kurz(grad)}°", text)
        self._pfeil(maler, nabe, 0.0, laenge, QtGui.QColor(FARBE), "0°", text)
        maler.setPen(QtGui.QPen(text, 2.0))
        maler.setBrush(self.palette().color(QtGui.QPalette.ColorRole.Window))
        maler.drawEllipse(nabe, NABE_PX, NABE_PX)
        maler.end()

    @staticmethod
    def _pfeil(maler, nabe, grad: float, laenge: float, farbe, beschriftung: str, text) -> None:
        dx, dy = endpunkt(grad, 1.0)
        spitze = nabe + QtCore.QPointF(laenge * dx, laenge * dy)
        maler.setPen(QtGui.QPen(farbe, 3.0))
        maler.drawLine(nabe, spitze)
        for seite in (-150.0, 150.0):
            ax, ay = endpunkt(grad + seite, 10.0)
            maler.drawLine(spitze, spitze + QtCore.QPointF(ax, ay))
        mitte = spitze + QtCore.QPointF(24.0 * dx, 13.0 * dy)
        maler.setPen(text)
        maler.drawText(
            QtCore.QRectF(mitte.x() - 35.0, mitte.y() - 9.0, 70.0, 18.0),
            int(QtCore.Qt.AlignmentFlag.AlignCenter),
            beschriftung,
        )
