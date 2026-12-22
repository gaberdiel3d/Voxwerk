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

import functools

from PySide6 import QtCore, QtGui, QtWidgets

BREITE_PX = 96
"""Kleinste Breite; breiter wird sie, wenn Titel oder Marken mehr Platz brauchen."""

BREITE_MAX_PX = 180
"""Darüber bricht der Titel um, statt die Ansicht zu verdrängen."""

BALKEN_LINKS, BALKEN_BREITE, MARKE_ABSTAND = 8.0, 18.0, 7.0
STUFEN = 48
"""Stützstellen des Farbverlaufs; mehr sieht man nicht."""

TICKS = 6
"""Beschriftete Marken von 0 bis zum Höchstwert."""

FARBTABELLE = "turbo"
"""Dieselbe wie in der 3D-Ansicht (`szene.zeichne_spannung`)."""


def farbe_bei(anteil: float) -> QtGui.QColor:
    """Farbe der Tabelle bei `anteil` (0 bis 1)."""
    r, g, b, _ = _tabelle()(min(1.0, max(0.0, anteil)))
    return QtGui.QColor.fromRgbF(r, g, b)


@functools.lru_cache(maxsize=1)
def _tabelle():
    """Die Farbtabelle, einmal geholt (vorher bei jedem Zeichnen 49-mal, Audit Paket C, Punkt 8)."""
    import matplotlib

    return matplotlib.colormaps[FARBTABELLE]


@functools.lru_cache(maxsize=1)
def _verlauf() -> tuple[tuple[float, QtGui.QColor], ...]:
    """Die Stützstellen des Verlaufs, oben das Maximum."""
    return tuple((1.0 - i / STUFEN, farbe_bei(i / STUFEN)) for i in range(STUFEN + 1))


def beschriftung(wert: float, maximum: float) -> str:
    """Eine Marke: eine Nachkommastelle, bei kleinen Höchstwerten so viele, dass sich die Marken
    unterscheiden (Verformungen liegen oft unter 0,1 mm)."""
    from voxwerk.ui import zahlen

    # Mit dem eingestellten Dezimalzeichen (Audit B37, 05.12.2026).
    stellen = 1
    while stellen < 6 and 0.0 < maximum < 10.0 ** (1 - stellen):
        stellen += 1
    return zahlen.zahl(wert, stellen)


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
        self.setFixedWidth(self.noetige_breite())
        self.update()

    def noetige_breite(self) -> int:
        """So breit, dass die längste Marke und die Wörter des Titels passen (in Grenzen).

        Mit fester Breite wurden Werte ab 1000 rechts abgeschnitten (Audit Paket C, Punkt 8).
        """
        metrik = QtGui.QFontMetrics(self.font())
        marken = max(
            metrik.horizontalAdvance(beschriftung(i / (TICKS - 1) * self._maximum, self._maximum))
            for i in range(TICKS)
        )
        fuer_marken = int(BALKEN_LINKS + BALKEN_BREITE + MARKE_ABSTAND) + marken + 6
        woerter = [w for zeile in self._titel.split("\n") for w in zeile.split()]
        fuer_titel = max((metrik.horizontalAdvance(w) for w in woerter), default=0) + 6
        return min(BREITE_MAX_PX, max(BREITE_PX, fuer_marken, fuer_titel))

    def titelhoehe(self) -> int:
        """Die Höhe des umbrochenen Titels, gemessen statt fest zwei Zeilen."""
        metrik = QtGui.QFontMetrics(self.font())
        flaeche = metrik.boundingRect(
            QtCore.QRect(0, 0, max(1, self.width() - 4), 10_000),
            int(QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.TextFlag.TextWordWrap),
            self._titel,
        )
        return max(metrik.height(), flaeche.height())

    def paintEvent(self, ereignis: QtGui.QPaintEvent) -> None:  # noqa: N802 -- Qt gibt den Namen vor
        maler = QtGui.QPainter(self)
        maler.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
        maler.setRenderHint(QtGui.QPainter.RenderHint.TextAntialiasing, True)
        maler.fillRect(self.rect(), self.palette().window())
        schrift = self.font()
        maler.setFont(schrift)
        metrik = QtGui.QFontMetrics(schrift)
        hoehe_text = metrik.height()

        titel_hoehe = self.titelhoehe()
        oben = titel_hoehe + 8
        unten = self.height() - hoehe_text
        if unten - oben < 20:
            maler.end()
            return
        maler.setPen(self.palette().windowText().color())
        maler.drawText(
            QtCore.QRect(2, 2, self.width() - 4, titel_hoehe),
            QtCore.Qt.AlignmentFlag.AlignLeft | QtCore.Qt.TextFlag.TextWordWrap,
            self._titel,
        )

        balken = QtCore.QRectF(BALKEN_LINKS, float(oben), BALKEN_BREITE, float(unten - oben))
        verlauf = QtGui.QLinearGradient(balken.topLeft(), balken.bottomLeft())
        for stelle, farbe in _verlauf():
            verlauf.setColorAt(stelle, farbe)
        maler.fillRect(balken, QtGui.QBrush(verlauf))
        maler.setPen(QtGui.QPen(self.palette().windowText().color(), 1.0))
        maler.drawRect(balken)

        for i in range(TICKS):
            anteil = i / (TICKS - 1)
            y = balken.bottom() - anteil * balken.height()
            maler.drawLine(QtCore.QPointF(balken.right(), y), QtCore.QPointF(balken.right() + 4, y))
            text = beschriftung(anteil * self._maximum, self._maximum)
            maler.drawText(
                QtCore.QPointF(balken.right() + MARKE_ABSTAND, y + metrik.ascent() / 2.0 - 1.0),
                text,
            )
        maler.end()
