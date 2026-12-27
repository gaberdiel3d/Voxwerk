# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Bedienteil für die Lagerung: Vorwahl, erklärender Satz und die Haken dahinter.

Die Haken tragen immer den gültigen Stand; die Vorwahl setzt sie nur. Zu sehen sind sie bei
„Eigene Richtungen“.
"""

from __future__ import annotations

from collections.abc import Collection

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.fem.schraeg import BOLZEN_RICHTUNGEN
from voxwerk.ui import lagerung as lg
from voxwerk.ui.qt.bausteine import uebersetzter_eintrag
from voxwerk.ui.sprache import uebersetze

SATZBREITE_MIN = 200
"""Bildpunkte, mit denen vor dem ersten Zeigen gerechnet wird."""


class Lagerwahl(QtWidgets.QWidget):
    """Vorwahl und Haken; `kompakt` für eine Tabellenzelle (nebeneinander, Satz als Tooltip)."""

    umgestellt = QtCore.Signal()
    """Der Platzbedarf kann sich geändert haben."""

    def __init__(self, kompakt: bool = False) -> None:
        super().__init__()
        self._kompakt = kompakt
        self._bohrung = False
        self._achse: str | None = None
        self._setzt = False
        richtung = QtWidgets.QBoxLayout.Direction
        layout = QtWidgets.QBoxLayout(
            richtung.LeftToRight if kompakt else richtung.TopToBottom, self
        )
        layout.setContentsMargins(4 if kompakt else 0, 0, 4 if kompakt else 0, 0)
        self.wahl = QtWidgets.QComboBox()
        layout.addWidget(self.wahl)
        self.satz = QtWidgets.QLabel()
        self.satz.setWordWrap(True)
        self.satz.setProperty("rolle", "hinweis")
        self.satz.setVisible(not kompakt)
        layout.addWidget(self.satz)
        self.kaesten: dict[str, QtWidgets.QCheckBox] = {}
        for r, text in lg.KASTENTEXTE.items():
            kasten = QtWidgets.QCheckBox(r if kompakt else text)
            kasten.setToolTip(text if kompakt else "")
            kasten.setProperty("richtung", r)
            kasten.toggled.connect(lambda an, r=r: self._angehakt(r, an))
            self.kaesten[r] = kasten
            layout.addWidget(kasten)
        self.wahl.currentIndexChanged.connect(self._gewaehlt)
        self.setze(lg.ACHSEN, False, None)

    def richtungen(self) -> tuple[str, ...]:
        """Die gesperrten Richtungen."""
        return tuple(r for r, k in self.kaesten.items() if k.isChecked())

    def setze(self, richtungen: Collection[str], bohrung: bool, achse: str | None) -> None:
        """Zeigt ein Lager; `bohrung` und `achse` bestimmen, welche Vorwahlen es gibt."""
        self._bohrung, self._achse = bohrung, achse
        with QtCore.QSignalBlocker(self.wahl):
            self.wahl.clear()
            for name in lg.vorwahlen(bohrung, achse):
                uebersetzter_eintrag(self.wahl, lg.NAMEN[name], name)
        self._setze_haken(richtungen)
        self._stelle_vorwahl(lg.vorwahl_von(richtungen, bohrung, achse))

    def beschrifte_neu(self) -> None:
        """Nach einem Sprachwechsel; Vorwahl und Haken übersetzt der Übersetzer des Fensters."""
        self._zeige()

    def resizeEvent(self, ereignis: QtGui.QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(ereignis)
        self._satz_ganz_zeigen()

    def _satz_ganz_zeigen(self) -> None:
        """Ein Formular gibt umbrochenem Text nur zwei Zeilen; der Rest wäre abgeschnitten."""
        self.satz.setMinimumHeight(self.satz.heightForWidth(max(self.width(), SATZBREITE_MIN)))

    def _setze_haken(self, richtungen: Collection[str]) -> None:
        self._setzt = True
        for r, kasten in self.kaesten.items():
            kasten.setChecked(r in richtungen)
        self._setzt = False

    def _stelle_vorwahl(self, name: str) -> None:
        with QtCore.QSignalBlocker(self.wahl):
            self.wahl.setCurrentIndex(self.wahl.findData(name))
        self._zeige()

    def _gewaehlt(self, _nummer: int) -> None:
        name = self.wahl.currentData()
        if name != lg.EIGENE:  # sonst bleiben die Haken als Ausgangspunkt stehen
            self._setze_haken(lg.vorwahlen(self._bohrung, self._achse)[name])
        self._zeige()

    def _angehakt(self, richtung: str, an: bool) -> None:
        """Ein Lager sperrt entweder CAD-Achsen oder Richtungen zur Bohrung, nie beides."""
        if self._setzt:
            return
        if an:
            am_bolzen = richtung in BOLZEN_RICHTUNGEN
            self._setze_haken(
                [r for r in self.richtungen() if (r in BOLZEN_RICHTUNGEN) == am_bolzen]
            )
        self._stelle_vorwahl(lg.EIGENE)

    def _zeige(self) -> None:
        name = self.wahl.currentData()
        satz = uebersetze(lg.erklaerung(name, self.richtungen()))
        self.satz.setText(satz)
        self.wahl.setToolTip(satz)
        self._satz_ganz_zeigen()
        for r, kasten in self.kaesten.items():
            kasten.setVisible(name == lg.EIGENE and (self._bohrung or r in lg.ACHSEN))
        self.umgestellt.emit()
