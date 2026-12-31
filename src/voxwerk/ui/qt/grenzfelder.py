# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Grenzen einer Kraft oder Punktmasse im Markierdialog: höchstens verschieben, höchstens
verdrehen (Nutzer, 30.12.2026). Ohne Haken gilt keine eigene Grenze."""

from __future__ import annotations

from typing import Any

from PySide6 import QtCore, QtWidgets

from voxwerk.core.bewegung import RICHTUNG_ALLE, RICHTUNG_KRAFT
from voxwerk.ui import einheiten as eh
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.sprache import uebersetze

VERSCHIEBUNG_STANDARD_MM = 0.5
VERDREHUNG_STANDARD_GRAD = 1.0

TIPP_VERSCHIEBEN = (
    "So weit darf sich diese Fläche unter Last höchstens verschieben, in jedem Lastfall. Die "
    "Optimierung verteilt das Material danach, geprüft wird am fertigen Bauteil. Ohne Haken gilt "
    "„Verformung begrenzen“, wenn es gesetzt ist."
)
TIPP_VERDREHEN = (
    "So weit darf sich diese Fläche unter Last höchstens verdrehen oder schief stellen, um jede "
    "Achse. Mehrere Flächen zählen zusammen: bei einem Motor an vier Bohrungen also, wie schief "
    "der Motor steht. 1° sind etwa 1,7 mm auf 100 mm Länge."
)
TIPP_ALLE = "Zählt jede Bewegung der Fläche, egal wohin. Das ist die strengste Wahl."
TIPP_KRAFT = (
    "Zählt nur die Bewegung in der Richtung, in die die Kraft wirkt, und nur in den Lastfällen, in "
    "denen sie wirkt."
)
TIPP_ACHSE = "Zählt nur die Bewegung entlang dieser Achse (CAD-Koordinaten), vor und zurück."


class Grenzfelder(QtCore.QObject):
    """Die Zeilen in der Maske des Markierdialogs.

    Args:
        maske: Wohin die Zeilen kommen.
        vor: `KraftAngabe`-Felder `verschiebung_mm`, `verschiebung_richtung`, `verdrehung_grad`;
            leer beim Anlegen.
        mit_kraftrichtung: Ob die Last eine Kraftrichtung hat (Moment und Torsion: nein).
    """

    umgestellt = QtCore.Signal()
    """Eine Zeile wurde ein- oder ausgeblendet; das Fenster passt seine Größe an."""

    def __init__(
        self,
        maske: QtWidgets.QFormLayout,
        einheiten: eh.Einheitenwahl,
        vor: dict[str, Any],
        mit_kraftrichtung: bool,
        eltern: QtWidgets.QWidget,
    ) -> None:
        super().__init__(eltern)
        self._maske = maske
        weg, winkel = vor.get("verschiebung_mm"), vor.get("verdrehung_grad")

        self._weg_an = QtWidgets.QCheckBox(uebersetze("Verschiebung höchstens"))
        self._weg_an.setToolTip(uebersetze(TIPP_VERSCHIEBEN))
        self._weg = EinheitenFeld("laenge", einheiten.einheit("laenge"), 0.001, 0.001, 1000.0)
        self._weg.setze_intern(VERSCHIEBUNG_STANDARD_MM if weg is None else weg)
        self._weg.setToolTip(uebersetze(TIPP_VERSCHIEBEN))
        maske.addRow(self._weg_an, self._weg)

        self._reihe = QtWidgets.QWidget()
        reihe = QtWidgets.QHBoxLayout(self._reihe)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.setSpacing(4)
        self._richtungen = QtWidgets.QButtonGroup(self)
        self._richtungen.setExclusive(True)
        wahl = [(RICHTUNG_ALLE, "In alle Richtungen", TIPP_ALLE)]
        if mit_kraftrichtung:
            wahl.append((RICHTUNG_KRAFT, "In Kraftrichtung", TIPP_KRAFT))
        wahl += [(achse, achse.upper(), TIPP_ACHSE) for achse in "xyz"]
        for richtung, text, tipp in wahl:
            knopf = QtWidgets.QToolButton()
            knopf.setText(uebersetze(text))
            knopf.setToolTip(uebersetze(tipp))
            knopf.setCheckable(True)
            knopf.setProperty("richtung", richtung)
            knopf.setChecked(richtung == vor.get("verschiebung_richtung", RICHTUNG_ALLE))
            self._richtungen.addButton(knopf)
            reihe.addWidget(knopf)
        reihe.addStretch(1)
        maske.addRow("", self._reihe)

        self._winkel_an = QtWidgets.QCheckBox(uebersetze("Verdrehung höchstens"))
        self._winkel_an.setToolTip(uebersetze(TIPP_VERDREHEN))
        self._winkel = QtWidgets.QDoubleSpinBox()
        self._winkel.setRange(0.01, 45.0)
        self._winkel.setDecimals(2)
        self._winkel.setSingleStep(0.1)
        self._winkel.setSuffix(" °")
        self._winkel.setKeyboardTracking(False)
        self._winkel.setValue(VERDREHUNG_STANDARD_GRAD if winkel is None else winkel)
        self._winkel.setToolTip(uebersetze(TIPP_VERDREHEN))
        maske.addRow(self._winkel_an, self._winkel)

        # Ungerundet gemerkt: Das Feld zeigt nur zwei Stellen, eine Datei kann mehr haben.
        self._winkel_vor = (self._winkel.value(), winkel)
        self._weg_an.setChecked(weg is not None)
        self._winkel_an.setChecked(winkel is not None)
        self._weg_an.toggled.connect(self._zeige)
        self._winkel_an.toggled.connect(self._zeige)
        self._zeige()

    def _zeige(self) -> None:
        self._weg.setEnabled(self._weg_an.isChecked())
        self._winkel.setEnabled(self._winkel_an.isChecked())
        self._maske.setRowVisible(self._reihe, self._weg_an.isChecked())
        self.umgestellt.emit()

    def zusammenfassung(self) -> str:
        """Was gilt, in Kurzform für den zugeklappten Bereich."""
        teile = []
        if self._weg_an.isChecked():
            teile.append(self._weg.text())
        if self._winkel_an.isChecked():
            teile.append(self._winkel.text())
        return ", ".join(teile) if teile else "keine Grenze"

    def werte(self) -> dict[str, Any]:
        """Die drei Felder für `KraftAngabe`; ohne Haken `None`."""
        aus: dict[str, Any] = {
            "verschiebung_mm": None,
            "verschiebung_richtung": RICHTUNG_ALLE,
            "verdrehung_grad": None,
        }
        if self._weg_an.isChecked():
            aus["verschiebung_mm"] = self._weg.intern()
            aus["verschiebung_richtung"] = self._richtungen.checkedButton().property("richtung")
        if self._winkel_an.isChecked():
            gezeigt, genau = self._winkel_vor
            wert = self._winkel.value()
            aus["verdrehung_grad"] = genau if genau is not None and wert == gezeigt else wert
        return aus
