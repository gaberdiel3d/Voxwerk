# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Karte im Reiter Ergebnis: Urteil mit Grund, darunter die wichtigsten Werte des Laufs."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from PySide6 import QtWidgets

from voxwerk.report.bericht import laenge_text
from voxwerk.report.kennzahlen import lies_gruende, lies_kennzahlen
from voxwerk.ui.qt.stil import FARBEN
from voxwerk.ui.sprache import uebersetze
from voxwerk.ui.zahlen import mit_trennzeichen, zahl

URTEILE = {
    "bestanden": ("Bestanden", "gut"),
    "beanstandet": ("Beanstandet", "warnung"),
    "unvollständig": ("Nicht vollständig geprüft", "warnung"),
}
"""Urteil aus `status.json`: Anzeige und Farbe."""

TIPPS = {
    "Masse": "Masse des fertigen Bauteils samt geschützter Bereiche.",
    "Auslastung": "Ab 1,0 hält das Bauteil nicht mehr; der Sicherheitsfaktor ist eingerechnet.",
    "Verformung": "Die größte Verformung über alle Lastfälle.",
    "Startinseln": "Stellen, an denen der Druck in der Luft beginnt.",
}


class Ergebniskarte(QtWidgets.QFrame):
    """Zeigt einen Lauf; ohne Lauf steht da, wie man zu einem kommt."""

    def __init__(self, masse: Callable[[float], str] | None = None) -> None:
        super().__init__()
        self.setObjectName("ergebniskarte")
        self._masse = masse or (lambda g: zahl(g, 1, "g"))
        spalte = QtWidgets.QVBoxLayout(self)
        self.urteil = QtWidgets.QLabel()
        self.urteil.setWordWrap(True)
        spalte.addWidget(self.urteil)
        self.gruende = QtWidgets.QLabel()
        self.gruende.setWordWrap(True)
        spalte.addWidget(self.gruende)
        self._form = QtWidgets.QFormLayout()
        self._form.setHorizontalSpacing(12)
        self.werte: dict[str, QtWidgets.QLabel] = {}
        self._namen: dict[str, QtWidgets.QLabel] = {}
        for name in TIPPS:
            schild, feld = QtWidgets.QLabel(name), QtWidgets.QLabel()
            schild.setProperty("rolle", "hinweis")
            feld.setWordWrap(True)
            self._namen[name], self.werte[name] = schild, feld
            self._form.addRow(schild, feld)
        spalte.addLayout(self._form)
        self.zeige(None)

    def zeige(self, ordner: Path | None) -> None:
        """Füllt die Karte neu (auch nach einem Wechsel der Sprache oder der Einheit)."""
        texte = {} if ordner is None else self._werte(ordner)
        gruende = () if ordner is None else lies_gruende(ordner)
        if ordner is None:
            titel, farbe = "Noch kein Ergebnis. Im Reiter Rechnen startest du einen Lauf.", None
        else:
            titel, farbe = URTEILE.get(_urteil(ordner), ("Kein Urteil vorhanden", None))
        self.urteil.setText(uebersetze(titel))
        self.urteil.setStyleSheet(
            "" if farbe is None else f"color: {FARBEN[farbe]}; font-size: 13pt; font-weight: bold;"
        )
        self.urteil.setToolTip(
            uebersetze("Sagt, was die Prüfungen gefunden haben. Das ersetzt keinen eigenen Test.")
            if farbe
            else ""
        )
        self.gruende.setText(
            "\n".join(
                mit_trennzeichen(uebersetze(name) + (f": {uebersetze(grund)}" if grund else ""))
                for name, grund in gruende
            )
        )
        self.gruende.setVisible(bool(gruende))
        for name, feld in self.werte.items():
            feld.setText(texte.get(name, ""))
            self._namen[name].setText(uebersetze(name))
            for teil in (feld, self._namen[name]):
                teil.setToolTip(uebersetze(TIPPS[name]))
                teil.setVisible(name in texte)

    def _werte(self, ordner: Path) -> dict[str, str]:
        """Nur bekannte Werte; was ein Lauf nicht geprüft hat, bekommt keine Zeile."""
        k = lies_kennzahlen(ordner)
        texte: dict[str, str] = {}
        if k.masse_nachher_g is not None:
            texte["Masse"] = self._masse(k.masse_nachher_g)
            leichter = k.leichter_prozent
            if leichter is not None and leichter >= 0.5:
                texte["Masse"] += f" ({zahl(leichter, 0)} % {uebersetze('leichter')})"
        if k.auslastung is not None:
            texte["Auslastung"] = zahl(k.auslastung, 2)
            if not k.auslastung_am_netz:
                texte["Auslastung"] += f" ({uebersetze('am Voxelmodell')})"
        if k.verformung_mm is not None:
            texte["Verformung"] = laenge_text(k.verformung_mm)
        if k.startinseln is not None:
            texte["Startinseln"] = (
                uebersetze("keine")
                if k.startinseln == 0
                else f"{k.startinseln}, {uebersetze('im Slicer stützen')}"
            )
        return texte


def _urteil(ordner: Path) -> str:
    try:
        return str(json.loads((ordner / "status.json").read_text(encoding="utf-8")).get("urteil"))
    except (OSError, ValueError, AttributeError):
        return ""
