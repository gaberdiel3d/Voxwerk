# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schieber mit Zahlenfeld und der kleine Menüknopf neben einer Auswahl (Nutzer, 27.12.2026)."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.qt.stil import FARBEN

BREITE_MENUEKNOPF = 34


class Schieber(QtWidgets.QSlider):
    """Ein waagerechter Schieber, dessen Wert daneben in einem Feld steht und sich eintippen lässt.

    Der Schieber führt den Wert, das Feld zeigt ihn. Es folgt über `sliderChange`: Qt ruft das
    auch bei gesperrten Signalen auf, und das Fenster sperrt sie beim Füllen der Felder.

    Args:
        feld: Das Zahlenfeld, mit Einheit und Nachkommastellen.
        je_einheit: Schieberschritte je Einheit des Felds (bei `EinheitenFeld`: je mm).
        klein: Kleinster Wert in Schieberschritten.
        gross: Größter Wert in Schieberschritten.
    """

    def __init__(
        self, feld: QtWidgets.QDoubleSpinBox, je_einheit: int, klein: int, gross: int
    ) -> None:
        super().__init__(QtCore.Qt.Orientation.Horizontal)
        self.feld = feld
        self._je_einheit = je_einheit
        feld.setKeyboardTracking(False)
        feld.setFixedWidth(feld.fontMetrics().horizontalAdvance("00,00 Voxel") + 16)
        feld.valueChanged.connect(self._getippt)
        self.setRange(klein, gross)
        self._zeige()
        self.zeile = nebeneinander(self, feld)

    def sliderChange(self, art: QtWidgets.QAbstractSlider.SliderChange) -> None:  # noqa: N802
        super().sliderChange(art)
        aenderung = QtWidgets.QAbstractSlider.SliderChange
        if art in (aenderung.SliderValueChange, aenderung.SliderRangeChange):
            self._zeige()

    def _zeige(self) -> None:
        """Grenzen und Wert des Schiebers ins Feld schreiben, ohne dass es sich meldet."""
        klein, gross, wert = (
            zahl / self._je_einheit for zahl in (self.minimum(), self.maximum(), self.value())
        )
        vorher = self.feld.blockSignals(True)
        try:
            if isinstance(self.feld, EinheitenFeld):
                self.feld.setze_bereich_intern(klein, gross)
                self.feld.setze_intern(wert)
            else:
                self.feld.setRange(klein, gross)
                self.feld.setValue(wert)
        finally:
            self.feld.blockSignals(vorher)

    def _getippt(self, angezeigt: float) -> None:
        wert = self.feld.intern() if isinstance(self.feld, EinheitenFeld) else angezeigt
        self.setValue(int(round(wert * self._je_einheit)))
        self._zeige()  # auch wenn der Schieber schon dort stand: Das Feld zeigt, was gilt


def nebeneinander(breit: QtWidgets.QWidget, schmal: QtWidgets.QWidget) -> QtWidgets.QWidget:
    """Zwei Bedienteile als eine Zeile; das erste nimmt den freien Platz."""
    huelle = QtWidgets.QWidget()
    reihe = QtWidgets.QHBoxLayout(huelle)
    reihe.setContentsMargins(0, 0, 0, 0)
    reihe.addWidget(breit, 1)
    reihe.addWidget(schmal)
    return huelle


def menueknopf(
    name: str, eintraege: Sequence[tuple[str, Callable[..., object]]]
) -> tuple[QtWidgets.QToolButton, list[QtGui.QAction]]:
    """Ein kleiner Knopf mit drei Punkten und Menü, für die selteneren Befehle zu einer Auswahl.

    Args:
        name: Wofür das Menü ist; steht als Tooltip und für Vorleseprogramme am Knopf.
        eintraege: Aufschrift und Befehl je Eintrag.

    Returns:
        Der Knopf und die Einträge in derselben Reihenfolge.
    """
    knopf = QtWidgets.QToolButton()
    knopf.setObjectName("menuepunkte")
    knopf.setIcon(_drei_punkte())
    knopf.setToolTip(name)
    knopf.setAccessibleName(name)
    knopf.setPopupMode(QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup)
    knopf.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
    knopf.setFixedWidth(BREITE_MENUEKNOPF)
    knopf.setSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Minimum)
    menue = QtWidgets.QMenu(knopf)
    aktionen = []
    for text, befehl in eintraege:
        aktion = menue.addAction(text)
        aktion.triggered.connect(befehl)
        aktionen.append(aktion)
    knopf.setMenu(menue)
    return knopf, aktionen


def _drei_punkte() -> QtGui.QIcon:
    """Drei Punkte, gezeichnet: Das Schriftzeichen ist je nach Schriftart kaum zu sehen."""
    bild = QtGui.QPixmap(64, 64)
    bild.fill(QtCore.Qt.GlobalColor.transparent)
    maler = QtGui.QPainter(bild)
    try:
        maler.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        maler.setPen(QtCore.Qt.PenStyle.NoPen)
        maler.setBrush(QtGui.QColor(FARBEN["text"]))
        for x in (10.0, 32.0, 54.0):
            maler.drawEllipse(QtCore.QPointF(x, 32.0), 6.5, 6.5)
    finally:
        maler.end()
    return QtGui.QIcon(bild)
