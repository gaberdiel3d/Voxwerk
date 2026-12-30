# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Rückfrage nach einem Lauf, dessen Festigkeit nicht hält (Nutzer, 18.12.2026) oder der
seine Verformungsgrenze am fertigen Netz überschreitet (Nutzer, 23.12.2026).

Ersetzt die automatische Nachrechnung: Der Nutzer erfährt, dass so viel Material nicht weg kann,
sieht die empfohlene Reduktion (`nachrechnung.Empfehlung`) auf Schieber und Eingabefeld
voreingestellt, kann sie ändern und entscheidet:

- „Abbrechen und Eingaben überarbeiten“: nichts wird gerechnet, das Ergebnis bleibt stehen.
- „Weiter mit neuen Werten“: das Fenster übernimmt die Reduktion und rechnet ab dem
  Optimiererstand dieses Laufs weiter (`rechne_projekt(..., warmstart_aus=...)`).

Bei der Verformungsgrenze kann die empfohlene Reduktion die bestellte sein: Dann rechnet der
nächste Lauf nur mit einer strengeren Grenze (`nachrechnung.Verformungsempfehlung`).

Hilft mehr Material nicht (der volle Entwurfsraum hält auch nicht) oder geht es nicht (die
Reduktion steht an der Untergrenze), gibt es kein „Weiter“; der Text sagt, was sich ändern muss.

Wie im Hauptfenster stehen darunter Ausgangsmasse, Zielmasse und erwartetes Bauteil (Nutzer,
18.12.2026). Die Zielmasse lässt sich in g, kg oder lb tippen; der Schieber folgt, auf ganze
Prozent gerundet wie im Hauptfenster.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from PySide6 import QtCore, QtWidgets

from voxwerk.core.problem import REDUKTION_MAX_PROZENT, REDUKTION_MIN_PROZENT
from voxwerk.optimize.nachrechnung import Empfehlung, Verformungsempfehlung
from voxwerk.ui import einheiten as eh
from voxwerk.ui.eingabe import massenbild, reduktion_aus_zielmasse
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.sprache import uebersetze

MASSE_AUFLOESUNG_T = 0.01 * eh.GRAMM_IN_T
"""Die Eingabegenauigkeit der Zielmasse wie im Hauptfenster: 0,01 g, intern in t."""

FRAGE = "Mit weniger Gewichtsreduktion ab diesem Ergebnis weiterrechnen?"
FRAGE_VERFORMUNG = "Ab diesem Ergebnis weiterrechnen?"


@dataclass(frozen=True)
class Massen:
    """Was das Dialogfenster für die Massenzeilen braucht, aus der Aufgabe des Laufs."""

    entwurfsraum_t: float
    geschuetzt_t: float
    einheit: str
    """Name der Masseneinheit, wie im Hauptfenster gewählt (g, kg, lb)."""


class EmpfehlungDialog(QtWidgets.QDialog):
    """Schieber und Feld für die Reduktion, die Massen und die zwei Knöpfe."""

    def __init__(
        self,
        empfehlung: Empfehlung | Verformungsempfehlung,
        parent: QtWidgets.QWidget | None = None,
        massen: Massen | None = None,
    ) -> None:
        super().__init__(parent)
        self._massen = massen
        verformung = isinstance(empfehlung, Verformungsempfehlung)
        self.setWindowTitle(
            uebersetze("Verformungsgrenze überschritten" if verformung else "Festigkeit hält nicht")
        )
        self.setModal(True)
        moeglich = empfehlung.reduktion_empfohlen is not None

        text = uebersetze(empfehlung.text())
        if moeglich:
            text += "\n\n" + uebersetze(FRAGE_VERFORMUNG if verformung else FRAGE)
        self._text = QtWidgets.QLabel(text)
        self._text.setWordWrap(True)
        self._text.setMinimumWidth(460)

        unten, oben = int(REDUKTION_MIN_PROZENT), int(REDUKTION_MAX_PROZENT)
        start = (
            empfehlung.reduktion_empfohlen
            if empfehlung.reduktion_empfohlen is not None
            else int(round(empfehlung.reduktion_bestellt))
        )
        self._schieber = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self._schieber.setRange(unten, oben)
        self._feld = QtWidgets.QSpinBox()
        self._feld.setRange(unten, oben)
        self._feld.setSuffix(" %")
        self._schieber.setValue(start)
        self._feld.setValue(start)
        # Gekoppelt in beide Richtungen; `setValue` mit gleichem Wert sendet nichts, also keine
        # Schleife.
        self._schieber.valueChanged.connect(self._feld.setValue)
        self._feld.valueChanged.connect(self._schieber.setValue)
        # Ab einem fertigen Ergebnis Material wegzunehmen, zerstört den Entwurf (Halter1: 29 %
        # weicher, ein Lager abgerissen; 30.12.2026). Dann rechnet das Programm von vorn.
        self._bestellt = float(empfehlung.reduktion_bestellt)
        self._von_vorn = QtWidgets.QLabel(
            uebersetze(
                "Das ist mehr Gewichtsreduktion als im letzten Lauf. Das Programm rechnet dann "
                "von vorn, denn ab dem letzten Ergebnis könnte das Bauteil zerfallen."
            )
        )
        self._von_vorn.setWordWrap(True)
        self._von_vorn.setVisible(not self.ab_letztem_ergebnis())
        self._feld.valueChanged.connect(
            lambda _wert: self._von_vorn.setVisible(not self.ab_letztem_ergebnis())
        )
        self._schieber.setEnabled(moeglich)
        self._feld.setEnabled(moeglich)

        raster = QtWidgets.QGridLayout()
        raster.addWidget(QtWidgets.QLabel(uebersetze("Gewichtsreduktion")), 0, 0)
        reihe = QtWidgets.QHBoxLayout()
        reihe.addWidget(self._schieber, 1)
        reihe.addWidget(self._feld)
        raster.addLayout(reihe, 0, 1)

        self._ausgangsmasse = QtWidgets.QLabel("—")
        self._zielmasse: EinheitenFeld | None = None
        self._masseneinheit = QtWidgets.QComboBox()
        self._bauteilmasse = QtWidgets.QLabel("—")
        if massen is not None:
            einheit = eh.einheit("masse", massen.einheit)
            self._zielmasse = EinheitenFeld(
                "masse",
                einheit,
                MASSE_AUFLOESUNG_T,
                0.0001 * eh.GRAMM_IN_T,
                1e7 * eh.GRAMM_IN_T,
            )
            self._zielmasse.setEnabled(moeglich)
            self._masseneinheit.addItems(eh.namen("masse"))
            self._masseneinheit.setCurrentText(massen.einheit)
            ziel = QtWidgets.QHBoxLayout()
            ziel.addWidget(self._zielmasse, 1)
            ziel.addWidget(self._masseneinheit)
            raster.addWidget(QtWidgets.QLabel(uebersetze("Ausgangsmasse")), 1, 0)
            raster.addWidget(self._ausgangsmasse, 1, 1)
            raster.addWidget(QtWidgets.QLabel(uebersetze("Zielmasse")), 2, 0)
            raster.addLayout(ziel, 2, 1)
            raster.addWidget(QtWidgets.QLabel(uebersetze("erwartetes Bauteil")), 3, 0)
            raster.addWidget(self._bauteilmasse, 3, 1)
            self._schieber.valueChanged.connect(self._zeige_massen)
            self._zielmasse.valueChanged.connect(self._zielmasse_geaendert)
            self._masseneinheit.currentTextChanged.connect(self._einheit_gewechselt)
            self._zeige_massen()

        self._abbrechen = QtWidgets.QPushButton(uebersetze("Abbrechen und Eingaben überarbeiten"))
        self._weiter = QtWidgets.QPushButton(uebersetze("Weiter mit neuen Werten"))
        self._abbrechen.clicked.connect(self.reject)
        self._weiter.clicked.connect(self.accept)
        self._weiter.setEnabled(moeglich)
        if moeglich:
            self._weiter.setDefault(True)
        else:
            self._abbrechen.setDefault(True)
        knoepfe = QtWidgets.QHBoxLayout()
        knoepfe.addStretch(1)
        knoepfe.addWidget(self._abbrechen)
        knoepfe.addWidget(self._weiter)

        aussen = QtWidgets.QVBoxLayout(self)
        aussen.addWidget(self._text)
        aussen.addLayout(raster)
        aussen.addWidget(self._von_vorn)
        aussen.addLayout(knoepfe)

    def reduktion(self) -> int:
        """Die gewählte Gewichtsreduktion in ganzen Prozent."""
        return int(self._feld.value())

    def ab_letztem_ergebnis(self) -> bool:
        """Ob ab dem letzten Ergebnis weitergerechnet wird: nur ohne zusätzliche Reduktion."""
        return self.reduktion() <= math.ceil(self._bestellt)

    # ----------------------------------------------------------------- #
    # Massen
    # ----------------------------------------------------------------- #

    def _masse_text(self, gramm: float) -> str:
        einheit = eh.einheit("masse", self._masseneinheit.currentText())
        return eh.formatiere(gramm * eh.GRAMM_IN_T, einheit, MASSE_AUFLOESUNG_T)

    def _zeige_massen(self) -> None:
        """Ausgangsmasse, Zielmasse und Bauteil zur Reduktion im Feld (wie `_zeige_massen` im
        Hauptfenster)."""
        if self._massen is None or self._zielmasse is None:
            return
        bild = massenbild(
            self._massen.entwurfsraum_t, self._massen.geschuetzt_t, float(self._feld.value())
        )
        self._ausgangsmasse.setText(self._masse_text(bild.entwurfsraum_g))
        self._bauteilmasse.setText(
            uebersetze(
                f"{self._masse_text(bild.bauteil_g)}  "
                f"(davon {self._masse_text(bild.geschuetzt_g)} geschützt)"
            )
        )
        self._zielmasse.blockSignals(True)
        self._zielmasse.setze_intern(bild.ziel_entwurfsraum_g * eh.GRAMM_IN_T)
        self._zielmasse.blockSignals(False)

    def _zielmasse_geaendert(self) -> None:
        """Getippte Zielmasse: der Schieber folgt, auf ganze Prozent gerundet."""
        assert self._massen is not None and self._zielmasse is not None
        try:
            prozent = reduktion_aus_zielmasse(
                self._zielmasse.intern() / eh.GRAMM_IN_T, self._massen.entwurfsraum_t * 1e6
            )
        except ValueError as fehler:
            self._zielmasse.setToolTip(uebersetze(str(fehler)))
            self._zeige_massen()
            return
        self._zielmasse.setToolTip("")
        self._feld.setValue(int(round(prozent)))
        self._zeige_massen()

    def _einheit_gewechselt(self) -> None:
        """Dieselbe Masse in anderer Schrift, wie im Hauptfenster."""
        assert self._zielmasse is not None
        self._zielmasse.setze_einheit(eh.einheit("masse", self._masseneinheit.currentText()))
        self._zeige_massen()
