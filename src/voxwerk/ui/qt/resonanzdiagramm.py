# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Diagramm der Resonanzfrequenzen: bei welcher Frequenz das Bauteil mitschwingt.

Gerechnet ist, **wo** die Spitzen liegen. Ihre Höhe hängt an der Dämpfung, die in keinem Datenblatt
steht; deshalb hat die senkrechte Achse keine Zahlen (`strength.resonanzbild.verstaerkung`).
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.core.frequenz import Frequenzbereich
from voxwerk.strength.resonanzbild import verstaerkung
from voxwerk.ui import zahlen
from voxwerk.ui.sprache import uebersetze

RICHTUNGSFARBEN = ("#338ced", "#e76624", "#00a888")
"""x, y, z; auf dem dunklen Grund auch bei Farbenblindheit zu unterscheiden."""

BEREICHSFARBE = "#ffc566"
"""Die Frequenzbereiche, die frei bleiben sollen."""

HOEHE_PX = 210
RAND_PX = 10
PUNKTE = 600
UEBERSTAND = 1.12
"""So weit reicht die Achse über die höchste gerechnete Frequenz hinaus; darüber ist nichts
gerechnet."""


def achsenschritt(ende: float, hoechstens: int = 7) -> float:
    """Der kleinste runde Abstand (1, 2 oder 5 mal Zehnerpotenz) mit höchstens so vielen Marken."""
    zehner = 10.0 ** math.floor(math.log10(ende / hoechstens))
    return next(f * zehner for f in (1.0, 2.0, 5.0, 10.0) if ende / (f * zehner) <= hoechstens)


class Resonanzdiagramm(QtWidgets.QWidget):
    """Eine Kurve je Richtung, dazu ein Strich je gerechneter Frequenz; ein Klick wählt sie."""

    gewaehlt = QtCore.Signal(int)

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(HOEHE_PX)
        self.setToolTip(
            "Rüttelt etwas, zum Beispiel ein Motor, nahe an einer Spitze, schwingt das Bauteil "
            "stark mit. Die Lage der Spitzen ist gerechnet. Ihre Höhe ist nur geschätzt, weil sie "
            "davon abhängt, wie stark der Werkstoff Schwingungen dämpft. Klicke eine Spitze an, um "
            "die Bewegung zu sehen."
        )
        self._frequenzen: np.ndarray = np.zeros(0)
        self._ende = 1.0
        self._stellen: np.ndarray = np.zeros(0)
        self._kurven: np.ndarray = np.zeros((0, 3))
        self._nummer = 0
        self._bereiche: tuple[Frequenzbereich, ...] = ()

    def fuelle(
        self,
        frequenzen_Hz: Sequence[float],
        massenanteile: np.ndarray,
        bereiche: Sequence[Frequenzbereich] = (),
    ) -> None:
        """Neue Schwingungen; gewählt ist danach die tiefste. `bereiche` sollen frei bleiben."""
        self._bereiche = tuple(bereiche)
        self._frequenzen = np.asarray(frequenzen_Hz, dtype=np.float64)
        self._nummer = 0
        if self._frequenzen.size:
            self._ende = UEBERSTAND * float(self._frequenzen.max())
            # Die Spitzen selbst gehören dazu; zwischen zwei Stützstellen ginge ihre Höhe verloren.
            self._stellen = np.union1d(np.linspace(0.0, self._ende, PUNKTE), self._frequenzen)
            self._kurven = verstaerkung(self._stellen, self._frequenzen, massenanteile)
        self.update()

    def waehle(self, nummer: int) -> None:
        """Hebt eine Frequenz hervor, ohne es zu melden."""
        self._nummer = nummer
        self.update()

    def _zeichenflaeche(self) -> QtCore.QRectF:
        zeile = QtGui.QFontMetrics(self.font()).height()
        return QtCore.QRectF(
            RAND_PX,
            2.0 * zeile + 10,
            max(1.0, self.width() - 2.0 * RAND_PX),
            max(1.0, self.height() - 5.0 * zeile - 16),
        )

    def stelle_px(self, frequenz_Hz: float) -> float:
        """Wo eine Frequenz auf der waagerechten Achse liegt."""
        flaeche = self._zeichenflaeche()
        return flaeche.left() + frequenz_Hz / self._ende * flaeche.width()

    def baender_px(self) -> list[tuple[float, float]]:
        """Anfang und Ende jedes Frequenzbereichs, so weit die Achse reicht."""
        return [
            (self.stelle_px(b.von_Hz), self.stelle_px(min(b.bis_Hz, self._ende)))
            for b in self._bereiche
            if b.von_Hz < self._ende
        ]

    @staticmethod
    def _bandfarbe(deckung: int) -> QtGui.QColor:
        farbe = QtGui.QColor(BEREICHSFARBE)
        farbe.setAlpha(deckung)
        return farbe

    def mousePressEvent(self, ereignis: QtGui.QMouseEvent) -> None:  # noqa: N802 -- Name von Qt
        if self._frequenzen.size and ereignis.button() == QtCore.Qt.MouseButton.LeftButton:
            x = ereignis.position().x()
            self.gewaehlt.emit(
                int(np.argmin([abs(self.stelle_px(float(f)) - x) for f in self._frequenzen]))
            )

    def paintEvent(self, ereignis: QtGui.QPaintEvent) -> None:  # noqa: N802 -- Name von Qt
        if not self._frequenzen.size:
            return
        maler = QtGui.QPainter(self)
        try:
            maler.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing, True)
            self._zeichne(maler)
        finally:
            maler.end()

    def _zeichne(self, maler: QtGui.QPainter) -> None:
        metrik = QtGui.QFontMetrics(self.font())
        flaeche = self._zeichenflaeche()
        text = self.palette().windowText().color()
        leise = QtGui.QColor(text)
        leise.setAlpha(150)
        strich = QtGui.QColor(text)
        strich.setAlpha(60)
        mitte = QtCore.Qt.AlignmentFlag.AlignHCenter

        # Kopfzeile: in welche Richtung gerüttelt wird.
        x = float(RAND_PX)
        maler.setPen(leise)
        kopf = uebersetze("Rütteln in Richtung")
        maler.drawText(QtCore.QPointF(x, metrik.ascent() + 1), kopf)
        x += metrik.horizontalAdvance(kopf) + 12
        for name, farbe in zip("xyz", RICHTUNGSFARBEN, strict=True):
            y = metrik.height() / 2.0 + 1
            maler.setPen(QtGui.QPen(QtGui.QColor(farbe), 3.0))
            maler.drawLine(QtCore.QPointF(x, y), QtCore.QPointF(x + 14, y))
            maler.setPen(text)
            maler.drawText(QtCore.QPointF(x + 19, metrik.ascent() + 1), name)
            x += 42
        if self._bereiche:
            maler.fillRect(QtCore.QRectF(x, 3, 14, metrik.height() - 4), self._bandfarbe(110))
            maler.drawText(QtCore.QPointF(x + 19, metrik.ascent() + 1), uebersetze("frei halten"))
        for links, rechts in self.baender_px():
            band = QtCore.QRectF(links, flaeche.top(), rechts - links, flaeche.height())
            maler.fillRect(band, self._bandfarbe(60))

        # Ein Strich je Frequenz: Eine Drehung hat kleine Massenanteile und damit keine Spitze.
        for nummer, f in enumerate(self._frequenzen):
            px = self.stelle_px(float(f))
            gewaehlt = nummer == self._nummer
            maler.setPen(QtGui.QPen(text if gewaehlt else strich, 1.0, QtCore.Qt.PenStyle.DashLine))
            maler.drawLine(QtCore.QPointF(px, flaeche.top()), QtCore.QPointF(px, flaeche.bottom()))
            if gewaehlt:
                marke = f"{zahlen.zahl(float(f), 0)} Hz"
                breite = metrik.horizontalAdvance(marke)
                links = min(max(px - breite / 2.0, 0.0), self.width() - breite - 1.0)
                maler.setPen(text)
                maler.drawText(QtCore.QPointF(links, flaeche.top() - 4), marke)

        hoechste = float(self._kurven.max())
        px = flaeche.left() + self._stellen / self._ende * flaeche.width()
        py = flaeche.bottom() - self._kurven / hoechste * flaeche.height()
        for spalte, farbe in enumerate(RICHTUNGSFARBEN):
            maler.setPen(QtGui.QPen(QtGui.QColor(farbe), 2.0))
            maler.drawPolyline(
                [QtCore.QPointF(a, b) for a, b in zip(px, py[:, spalte], strict=True)]
            )

        maler.setPen(QtGui.QPen(leise, 1.0))
        maler.drawLine(flaeche.bottomLeft(), flaeche.bottomRight())
        schritt = achsenschritt(self._ende)
        for i in range(int(self._ende / schritt) + 1):
            wert = i * schritt
            marke = zahlen.zahl(wert, 0 if schritt >= 1.0 else 2)
            stelle = self.stelle_px(wert)
            unten = flaeche.bottom()
            maler.drawLine(QtCore.QPointF(stelle, unten), QtCore.QPointF(stelle, unten + 4))
            breite = metrik.horizontalAdvance(marke)
            links = min(max(stelle - breite / 2.0, 0.0), self.width() - breite - 1.0)
            maler.drawText(QtCore.QPointF(links, unten + 5 + metrik.ascent()), marke)
        zeile = QtCore.QRectF(
            0, flaeche.bottom() + 5 + metrik.height(), self.width(), metrik.height()
        )
        maler.drawText(zeile, mitte, uebersetze("Frequenz in Hz"))
        zeile.translate(0, metrik.height())
        maler.drawText(zeile, mitte, uebersetze("Höhe der Spitzen nur geschätzt"))
