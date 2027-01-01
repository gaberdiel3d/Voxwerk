# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Karte über der Ansicht „Bruchgefahr“: Sicherheitsfaktor und Beanspruchung."""

from __future__ import annotations

import math

from PySide6 import QtWidgets

from voxwerk.strength.bruchgefahr import BRUCHTEXTE, Bruchgefahr
from voxwerk.ui import zahlen
from voxwerk.ui.qt.bausteine import Umbruchtext
from voxwerk.ui.qt.stil import FARBEN
from voxwerk.ui.sprache import uebersetze


def urteil(gefahr: Bruchgefahr) -> tuple[str, str]:
    """Satz (deutsch) und Farbe. Die Sicherheit fehlt genau dann, wenn die Auslastung über 1 ist."""
    if gefahr.hoechste <= 1.0:
        return "Sicherheitsfaktor erreicht", "gut"
    if gefahr.sicherheit >= 1.0:
        return "Sicherheitsfaktor unter Zielwert", "warnung"
    return "Bauteil versagt unter der angegebenen Last", "fehler"


def sicherheitssatz(gefahr: Bruchgefahr) -> str:
    """Der rechnerische Sicherheitsfaktor neben dem Zielwert."""
    mal = gefahr.sicherheit
    if mal > 100.0:
        text = uebersetze("über 100")
    else:
        # Abgerundet: 1,999 soll nicht wie die verlangte 2 aussehen.
        stellen = 2 if mal < 10.0 else 1
        text = zahlen.zahl(math.floor(mal * 10**stellen + 1e-6) / 10**stellen, stellen)
    ziel = gefahr.sicherheitsfaktor
    zieltext = zahlen.zahl(ziel, 1 if round(ziel, 1) == round(ziel, 4) else 2)
    return uebersetze(f"Rechnerischer Sicherheitsfaktor: {text} (Ziel: ≥ {zieltext})")


class Bruchkarte(QtWidgets.QFrame):
    """Drei Zeilen: Urteil groß und farbig, Sicherheitsfaktor, Beanspruchung."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("ergebniskarte")
        spalte = QtWidgets.QVBoxLayout(self)
        spalte.setContentsMargins(12, 8, 12, 8)
        spalte.setSpacing(2)
        self.urteil, self.last, self.art = (Umbruchtext() for _ in range(3))
        self.art.setProperty("rolle", "hinweis")
        for zeile in (self.urteil, self.last, self.art):
            spalte.addWidget(zeile)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Preferred, QtWidgets.QSizePolicy.Policy.Maximum
        )
        self.hide()

    def zeige(self, gefahr: Bruchgefahr) -> None:
        """Füllt die Karte (auch nach einem Wechsel der Sprache)."""
        satz, farbe = urteil(gefahr)
        self.urteil.setText(uebersetze(satz))
        self.urteil.setStyleSheet(f"color: {FARBEN[farbe]}; font-size: 13pt; font-weight: bold;")
        self.last.setText(sicherheitssatz(gefahr))
        art = f"{uebersetze('Kritische Beanspruchung')}: {uebersetze(BRUCHTEXTE[gefahr.mode])}"
        if gefahr.lastfall:
            art += f" ({uebersetze('Lastfall')} {uebersetze(gefahr.lastfall)})"
        self.art.setText(art)
        self.setToolTip(
            uebersetze("Gerechnet mit Datenblattwerten. Das ersetzt keinen eigenen Test.")
        )
        self.show()
