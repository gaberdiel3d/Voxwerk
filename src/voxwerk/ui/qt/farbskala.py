# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Farbskala als eigenes Qt-Element neben der 3D-Ansicht.

Nutzer (09.11.2026): "das Diagramm ist immer noch verschwommen", bei erhaltener Tiefenschattierung
des 3D-Bildes. Gemessen: Die Tiefenschattierung (Eye-Dome-Lighting) läuft als Nachbearbeitung über
das ganze Bild des Renderers und gab der Schrift der VTK-Skala einen Schatten; eine zweite
Renderebene für die Skala verträgt sich mit dem Nachbearbeitungspfad nicht (die Skala verschwand).
Deshalb zeichnet Qt die Skala selbst, **neben** dem 3D-Bild: scharf, mit der Schrift des
Systems und der Bildschirmskalierung von Windows.
"""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

BREITE_PX = 96
STUFEN = 48
"""Stützstellen des Farbverlaufs; mehr sieht man nicht."""

TICKS = 6
"""Beschriftete Marken von 0 bis zum Höchstwert."""

FARBTABELLE = "turbo"
"""Dieselbe wie in der 3D-Ansicht (`szene.zeichne_spannung`)."""


def farbe_bei(anteil: float) -> QtGui.QColor:
    """Farbe der Tabelle bei `anteil` (0 bis 1)."""
    import matplotlib

    r, g, b, _ = matplotlib.colormaps[FARBTABELLE](min(1.0, max(0.0, anteil)))
    return QtGui.QColor.fromRgbF(r, g, b)


def beschriftung(wert: float, maximum: float) -> str:
    """Eine Marke: eine Nachkommastelle, bei kleinen Höchstwerten zwei."""
    from voxwerk.ui import zahlen

    # Mit dem eingestellten Dezimalzeichen (Audit B37, 05.12.2026).
    return zahlen.zahl(wert, 2 if maximum < 1.0 else 1)


class Farbskala(QtWidgets.QWidget):
    """Senkrechte Skala mit Titel, Farbverlauf und Marken (von unten 0 bis oben Maximum)."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self._maximum = 0.0
        self._titel = ""
        self.setFixedWidth(BREITE_PX)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Expanding
        )
        self.hide()

    @property
    def maximum(self) -> float:
        return self._maximum

    @property
    def titel(self) -> str:
        return self._titel

    def setze(self, maximum: float, titel: str) -> None:
        """Höchstwert und Titel setzen und neu zeichnen."""
        self._maximum = float(maximum)
        self._titel = titel
        self.update()

    def paintEvent(self, ereignis: QtGui.QPaintEvent) -> None:  # noqa: N802 -- Qt gibt den Namen vor
        maler = QtGui.QPainter(self)
        maler.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        maler.setRenderHint(QtGui.QPainter.RenderHint.TextAntialiasing, True)
        maler.fillRect(self.rect(), self.palette().window())
        schrift = self.font()
        maler.setFont(schrift)
        metrik = QtGui.QFontMetrics(schrift)
        hoehe_text = metrik.height()

        oben = hoehe_text * 2 + 8
        unten = self.height() - hoehe_text
        if unten - oben < 20:
            return
        maler.setPen(self.palette().windowText().color())
        maler.drawText(
            QtCore.QRect(2, 2, self.width() - 4, hoehe_text * 2),
            QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.TextFlag.TextWordWrap,
            self._titel,
        )

        balken = QtCore.QRectF(8.0, float(oben), 18.0, float(unten - oben))
        verlauf = QtGui.QLinearGradient(balken.topLeft(), balken.bottomLeft())
        for i in range(STUFEN + 1):
            anteil = i / STUFEN
            verlauf.setColorAt(1.0 - anteil, farbe_bei(anteil))  # oben = Maximum
        maler.fillRect(balken, QtGui.QBrush(verlauf))
        maler.setPen(QtGui.QPen(self.palette().windowText().color(), 1.0))
        maler.drawRect(balken)

        for i in range(TICKS):
            anteil = i / (TICKS - 1)
            y = balken.bottom() - anteil * balken.height()
            maler.drawLine(QtCore.QPointF(balken.right(), y), QtCore.QPointF(balken.right() + 4, y))
            text = beschriftung(anteil * self._maximum, self._maximum)
            maler.drawText(
                QtCore.QPointF(balken.right() + 7, y + metrik.ascent() / 2.0 - 1.0), text
            )
        maler.end()
