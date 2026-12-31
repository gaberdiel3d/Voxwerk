# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Drehbereich einer Kraft im Markierdialog (Nutzer, 30.12.2026): Die eingegebene Richtung ist
0 Grad, von da aus kann die Kraft zwischen zwei Winkeln wandern."""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from voxwerk.core.drehbereich import ACHSE_AUSWAHL, Drehbereich
from voxwerk.ui.qt.schwenkbild import Schwenkbild
from voxwerk.ui.sprache import uebersetze

STANDARD_GRAD = (-45.0, 45.0)

TIPP_AN = (
    "Für Kräfte, deren Richtung sich verstellt, zum Beispiel am Gelenk einer Lampe. Die Richtung "
    "oben ist 0°. Voxwerk rechnet Stellungen im Abstand von höchstens 30°, jede als eigenen "
    "Lastfall; das Bauteil muss alle aushalten. Mehr Stellungen brauchen mehr Rechenzeit."
)
TIPP_WINKEL = (
    "Winkel ab der eingegebenen Kraftrichtung (0°). Die blassen Pfeile am Bauteil zeigen die "
    "gerechneten Stellungen."
)
TIPP_AUSWAHL = "Dreht um die Achse der Bohrung oder um die Senkrechte der Fläche."
TIPP_ACHSE = "Dreht um diese Achse (CAD-Koordinaten)."


class Drehfelder(QtCore.QObject):
    """Zwei Winkel, die Drehachse und eine Zeichnung als Zeilen in der Maske des Markierdialogs.

    Args:
        maske: Wohin die Zeilen kommen.
        knopf: Die Wahl „Winkelbereich“; nur solange sie gilt, stehen die Zeilen da.
        vor: Der gespeicherte Drehbereich oder `None`.
    """

    geaendert = QtCore.Signal()
    umgestellt = QtCore.Signal()
    """Die Zeilen wurden ein- oder ausgeblendet; das Fenster passt seine Größe an."""

    def __init__(
        self,
        maske: QtWidgets.QFormLayout,
        knopf: QtWidgets.QAbstractButton,
        vor: Drehbereich | None,
        eltern: QtWidgets.QWidget,
    ) -> None:
        super().__init__(eltern)
        self._maske = maske
        self.knopf = knopf
        knopf.setToolTip(uebersetze(TIPP_AN))

        werte = STANDARD_GRAD if vor is None else (vor.von_grad, vor.bis_grad)
        self._winkelzeile = QtWidgets.QWidget()
        reihe = QtWidgets.QHBoxLayout(self._winkelzeile)
        reihe.setContentsMargins(0, 0, 0, 0)
        self._felder = []
        for text, wert in zip(("von", "bis"), werte, strict=True):
            feld = QtWidgets.QDoubleSpinBox()
            feld.setRange(-360.0, 360.0)
            feld.setDecimals(1)
            feld.setSingleStep(5.0)
            feld.setSuffix(" °")
            feld.setKeyboardTracking(False)
            feld.setValue(wert)
            feld.setToolTip(uebersetze(TIPP_WINKEL))
            feld.valueChanged.connect(self._winkel_geaendert)
            reihe.addWidget(QtWidgets.QLabel(uebersetze(text)))
            reihe.addWidget(feld, 1)
            self._felder.append(feld)
        maske.addRow(uebersetze("Winkel"), self._winkelzeile)
        # Ungerundet gemerkt: Das Feld zeigt eine Stelle, eine Datei kann mehr haben.
        self._gemerkt = [(f.value(), w) for f, w in zip(self._felder, werte, strict=True)]

        self._achszeile = QtWidgets.QWidget()
        reihe = QtWidgets.QHBoxLayout(self._achszeile)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.setSpacing(4)
        self._achsen = QtWidgets.QButtonGroup(self)
        self._achsen.setExclusive(True)
        wahl = [(ACHSE_AUSWAHL, "Bohrung oder Fläche", TIPP_AUSWAHL)]
        wahl += [(a, a.upper(), TIPP_ACHSE) for a in "xyz"]
        for achse, text, tipp in wahl:
            achsknopf = QtWidgets.QToolButton()
            achsknopf.setText(uebersetze(text))
            achsknopf.setToolTip(uebersetze(tipp))
            achsknopf.setCheckable(True)
            achsknopf.setProperty("achse", achse)
            achsknopf.setChecked(achse == (ACHSE_AUSWAHL if vor is None else vor.achse))
            achsknopf.clicked.connect(self.geaendert)
            self._achsen.addButton(achsknopf)
            reihe.addWidget(achsknopf)
        reihe.addStretch(1)
        maske.addRow(uebersetze("Drehachse"), self._achszeile)

        self.bild = Schwenkbild(*werte)
        maske.addRow(self.bild)

        self._zeige()
        knopf.toggled.connect(self._umgeschaltet)

    def _zeige(self) -> None:
        for zeile in (self._winkelzeile, self._achszeile, self.bild):
            self._maske.setRowVisible(zeile, self.knopf.isChecked())

    def _winkel_geaendert(self, *_wert) -> None:
        self.bild.setze(*(f.value() for f in self._felder))
        self.geaendert.emit()

    def _umgeschaltet(self, _an: bool) -> None:
        self._zeige()
        self.umgestellt.emit()
        self.geaendert.emit()

    def fehler(self) -> str | None:
        """Was an den Winkeln nicht stimmt, als deutscher Satz."""
        try:
            self.wert()
        except ValueError as fehler:
            return str(fehler)
        return None

    def wert(self) -> Drehbereich | None:
        """Der Drehbereich, `None`, wenn die Kraft keinen Winkelbereich hat.

        Raises:
            ValueError: bei unbrauchbaren Winkeln.
        """
        if not self.knopf.isChecked():
            return None
        von, bis = (
            genau if f.value() == gezeigt else f.value()
            for f, (gezeigt, genau) in zip(self._felder, self._gemerkt, strict=True)
        )
        return Drehbereich(von, bis, self._achsen.checkedButton().property("achse"))
