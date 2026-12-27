# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Startseite: Sie steht anstelle des Arbeitsplatzes, solange kein Bauteil geöffnet ist."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date

from PySide6 import QtCore, QtWidgets

from voxwerk.ui import start
from voxwerk.ui.qt.stil import FARBEN
from voxwerk.ui.sprache import uebersetze

BREITE = 360
"""Breite der Knöpfe in Bildpunkten."""


class Zeile(QtWidgets.QPushButton):
    """Eine zuletzt benutzte Datei: links der Name, rechts der Tag."""

    def __init__(self) -> None:
        super().__init__()
        self.pfad = ""
        self.setMinimumHeight(34)
        reihe = QtWidgets.QHBoxLayout(self)
        reihe.setContentsMargins(12, 0, 12, 0)
        self.name, self.tag = QtWidgets.QLabel(), QtWidgets.QLabel()
        self.tag.setProperty("rolle", "hinweis")
        for schild in (self.name, self.tag):
            schild.setTextFormat(QtCore.Qt.TextFormat.PlainText)
            schild.setAttribute(QtCore.Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        # Ein langer Name wird abgeschnitten statt die Seite zu verbreitern; der Tooltip zeigt ihn.
        self.name.setSizePolicy(
            QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Preferred
        )
        reihe.addWidget(self.name, 1)
        reihe.addWidget(self.tag)

    def zeige(self, eintrag: start.Zuletzt | None) -> None:
        """Füllt die Zeile; ohne Eintrag ist sie unsichtbar."""
        self.setVisible(eintrag is not None)
        self.pfad = "" if eintrag is None else eintrag.pfad
        self.name.setText("" if eintrag is None else eintrag.name)
        self.tag.setText("" if eintrag is None else eintrag.tag)
        self.setToolTip(self.pfad)
        self.setAccessibleName(self.name.text())


class Startseite(QtWidgets.QScrollArea):
    """Links der Einstieg, rechts die fünf Schritte."""

    def __init__(
        self,
        bauteil: Callable[[], None],
        projekt: Callable[[], None],
        oeffne: Callable[[str], None],
        pfade: Callable[[], Iterable[str]],
    ) -> None:
        super().__init__()
        self._pfade = pfade
        self.setWidgetResizable(True)
        self.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        seite = QtWidgets.QWidget()
        self.setWidget(seite)
        reihe = QtWidgets.QHBoxLayout(seite)
        reihe.addStretch(1)

        einstieg = QtWidgets.QWidget()
        einstieg.setFixedWidth(BREITE)
        links = QtWidgets.QVBoxLayout(einstieg)
        links.setContentsMargins(0, 0, 0, 0)
        links.setSpacing(10)
        links.addStretch(1)
        self.titel = QtWidgets.QLabel()
        self.titel.setStyleSheet("font-size: 18pt; font-weight: bold;")
        self.titel.setWordWrap(True)
        self.bauteil = QtWidgets.QPushButton()
        self.bauteil.setObjectName("hauptknopf")
        self.bauteil.setMinimumHeight(42)
        self.bauteil.clicked.connect(lambda _an=False: bauteil())
        self.projekt = QtWidgets.QPushButton()
        self.projekt.setMinimumHeight(34)
        self.projekt.clicked.connect(lambda _an=False: projekt())
        self.zuletzt_titel = QtWidgets.QLabel()
        self.zuletzt_titel.setProperty("rolle", "hinweis")
        self.zuletzt_titel.setContentsMargins(0, 14, 0, 0)
        for teil in (self.titel, self.bauteil, self.projekt, self.zuletzt_titel):
            links.addWidget(teil)
        # Feste Zeilen, die nur neu gefüllt werden: Der Übersetzer merkt sich jedes Bedienteil.
        self.zeilen = tuple(Zeile() for _ in range(start.HOECHSTENS))
        for zeile in self.zeilen:
            zeile.clicked.connect(lambda _an=False, z=zeile: oeffne(z.pfad))
            links.addWidget(zeile)
        links.addStretch(2)
        reihe.addWidget(einstieg)
        reihe.addSpacing(70)

        rechts = QtWidgets.QVBoxLayout()
        rechts.addStretch(1)
        self.anleitung = QtWidgets.QLabel()
        self.anleitung.setStyleSheet("font-size: 12pt; font-weight: bold;")
        rechts.addWidget(self.anleitung)
        gitter = QtWidgets.QGridLayout()
        gitter.setHorizontalSpacing(10)
        gitter.setVerticalSpacing(2)
        self.schritte: list[tuple[QtWidgets.QLabel, QtWidgets.QLabel]] = []
        for nummer in range(len(start.SCHRITTE)):
            zahl = QtWidgets.QLabel(str(nummer + 1))
            zahl.setStyleSheet(f"color: {FARBEN['akzent']}; font-weight: bold;")
            name, erklaerung = QtWidgets.QLabel(), QtWidgets.QLabel()
            name.setStyleSheet("font-weight: bold;")
            erklaerung.setProperty("rolle", "hinweis")
            erklaerung.setContentsMargins(0, 0, 0, 10)
            gitter.addWidget(zahl, 2 * nummer, 0)
            gitter.addWidget(name, 2 * nummer, 1)
            gitter.addWidget(erklaerung, 2 * nummer + 1, 1)
            self.schritte.append((name, erklaerung))
        rechts.addLayout(gitter)
        rechts.addStretch(2)
        reihe.addLayout(rechts)
        reihe.addStretch(1)
        self.beschrifte_neu()

    def beschrifte_neu(self) -> None:
        """Setzt alle Texte in der eingestellten Sprache; Dateinamen bleiben, wie sie sind."""
        for schild, text in (
            (self.titel, start.TITEL),
            (self.bauteil, start.BAUTEIL),
            (self.projekt, start.PROJEKT),
            (self.zuletzt_titel, start.ZULETZT),
            (self.anleitung, start.ANLEITUNG),
        ):
            schild.setText(uebersetze(text))
        for schilder, texte in zip(self.schritte, start.SCHRITTE, strict=True):
            for schild, text in zip(schilder, texte, strict=True):
                schild.setText(uebersetze(text))
        self.fuelle()

    def fuelle(self) -> None:
        """Liest die zuletzt benutzten Dateien neu."""
        eintraege = start.zuletzt(self._pfade(), date.today())
        self.zuletzt_titel.setVisible(bool(eintraege))
        for nummer, zeile in enumerate(self.zeilen):
            zeile.zeige(eintraege[nummer] if nummer < len(eintraege) else None)
