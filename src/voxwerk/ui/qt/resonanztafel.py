# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Listen der Resonanzfrequenzen und der Knickfaktoren neben dem 3D-Bild, mit Abspielen.

Die Tafel zeigt nur an und meldet, was gewählt ist; bewegt wird das Bauteil vom `Schwinger`. Eine
Schwingung oder Knickform hat keine berechnete Größe, deshalb stehen hier nirgends Millimeter.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Sequence

import numpy as np
from PySide6 import QtCore, QtWidgets

from voxwerk.core.frequenz import Frequenzbereich
from voxwerk.report.bericht import knickhinweis
from voxwerk.ui import zahlen
from voxwerk.ui.qt.resonanzdiagramm import Resonanzdiagramm
from voxwerk.ui.sprache import uebersetze

PERIODE_S = 1.6
"""Dauer einer gezeigten Schwingung; die echte wäre für das Auge viel zu schnell."""

BILDABSTAND_MS = 30

AUSSCHLAG_STANDARD = 5
"""Größter gezeigter Ausschlag in Prozent der Bauteildiagonale, wie bei der Verformung."""

AUSSCHLAG_MAX = 20

BREITE_MIT_DIAGRAMM_PX = 380


class Bewegungstafel(QtWidgets.QWidget):
    """Liste mit einer Bewegung je Zeile, dazu Abspielen und Ausschlag."""

    gewaehlt = QtCore.Signal(int)
    """Eine andere Zeile, ab 0."""

    abspielen = QtCore.Signal(bool)
    ausschlag = QtCore.Signal(float)
    """Größter Ausschlag als Anteil der Bauteildiagonale."""

    def __init__(
        self,
        titel: str,
        tipp: str,
        spalten: Sequence[tuple[str, str]],
        ausschlagtipp: str,
        breite_spalte: int,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        """`spalten`: Überschrift und Tooltip (leer: keiner); `breite_spalte` füllt den Platz."""
        super().__init__(parent)
        spalte = QtWidgets.QVBoxLayout(self)
        spalte.setContentsMargins(8, 0, 0, 0)
        ueberschrift = QtWidgets.QLabel(titel)
        ueberschrift.setToolTip(tipp)
        spalte.addWidget(ueberschrift)
        self.liste = QtWidgets.QTableWidget(0, len(spalten))
        self.liste.setHorizontalHeaderLabels([name for name, _ in spalten])
        for nummer, (_, text) in enumerate(spalten):
            self.liste.horizontalHeaderItem(nummer).setToolTip(text)
        self.liste.verticalHeader().hide()
        self.liste.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.liste.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.liste.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        kopf = self.liste.horizontalHeader()
        kopf.setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        kopf.setSectionResizeMode(breite_spalte, QtWidgets.QHeaderView.ResizeMode.Stretch)
        spalte.addWidget(self.liste, 1)
        self.aussage = QtWidgets.QLabel()
        self.aussage.setWordWrap(True)
        self.aussage.hide()
        spalte.addWidget(self.aussage)
        self.knopf = QtWidgets.QPushButton("Anhalten")
        self.knopf.setCheckable(True)
        spalte.addWidget(self.knopf)
        zeile = QtWidgets.QHBoxLayout()
        beschriftung = QtWidgets.QLabel("Ausschlag")
        beschriftung.setToolTip(ausschlagtipp)
        self.schieber = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self.schieber.setRange(1, AUSSCHLAG_MAX)
        self.schieber.setValue(AUSSCHLAG_STANDARD)
        self.schieber.setToolTip(ausschlagtipp)
        zeile.addWidget(beschriftung)
        zeile.addWidget(self.schieber, 1)
        spalte.addLayout(zeile)
        farben = QtWidgets.QLabel("Blau bewegt sich kaum, Rot am stärksten.")
        farben.setWordWrap(True)
        farben.setProperty("rolle", "hinweis")
        spalte.addWidget(farben)
        self.setFixedWidth(260)
        self.liste.itemSelectionChanged.connect(self._zeile_gewaehlt)
        self.knopf.toggled.connect(self._umgeschaltet)
        self.schieber.valueChanged.connect(lambda w: self.ausschlag.emit(w / 100.0))
        self.hide()

    @property
    def anteil(self) -> float:
        """Der eingestellte Ausschlag als Anteil der Bauteildiagonale."""
        return self.schieber.value() / 100.0

    @property
    def nummer(self) -> int:
        return max(0, self.liste.currentRow())

    @property
    def laeuft(self) -> bool:
        return not self.knopf.isChecked()

    def _texte(self) -> list[list[str]]:
        """Die Zeilen der Liste in der Sprache des Fensters."""
        raise NotImplementedError

    def _aussage(self) -> str:
        """Ein Satz zur gewählten Zeile; leer: keiner."""
        return ""

    def _neu(self, zeilen: int, gewaehlt: int) -> None:
        with QtCore.QSignalBlocker(self.liste):
            self.liste.setRowCount(zeilen)
            self._schreibe()
            self.liste.setCurrentCell(gewaehlt, 0)
        self._zeige_aussage()

    def _zeige_aussage(self) -> None:
        text = self._aussage()
        self.aussage.setText(text)
        self.aussage.setVisible(bool(text))

    def beschrifte_neu(self) -> None:
        """Nach einem Sprachwechsel: Zahlen und Knopf in der neuen Schreibweise."""
        with QtCore.QSignalBlocker(self.liste):
            self._schreibe()
        self._zeige_aussage()
        self._beschrifte_knopf()

    def _schreibe(self) -> None:
        for zeile, texte in enumerate(self._texte()):
            for spalte, text in enumerate(texte):
                eintrag = QtWidgets.QTableWidgetItem(text)
                eintrag.setTextAlignment(
                    QtCore.Qt.AlignmentFlag.AlignRight | QtCore.Qt.AlignmentFlag.AlignVCenter
                )
                self.liste.setItem(zeile, spalte, eintrag)

    def _zeile_gewaehlt(self) -> None:
        if self.liste.selectedItems():
            self._zeige_aussage()
            self.gewaehlt.emit(self.nummer)

    def _umgeschaltet(self, _angehalten: bool) -> None:
        self._beschrifte_knopf()
        self.abspielen.emit(self.laeuft)

    def _beschrifte_knopf(self) -> None:
        self.knopf.setText(uebersetze("Anhalten" if self.laeuft else "Abspielen"))


class Resonanztafel(Bewegungstafel):
    """Nummer, Hz und Massenanteile je Schwingung, darunter das Diagramm."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        anteil = (
            "Massenanteil: So viel der Masse schwingt in dieser Richtung mit. Drehende und "
            "gegenläufige Bewegungen haben kleine Anteile."
        )
        super().__init__(
            "Resonanzfrequenzen",
            "Frequenzen, in denen das Bauteil mit seinen Lagern und Punktmassen von selbst "
            "schwingt. Klicke eine Zeile an, um die Bewegung zu sehen.",
            [("Nr.", ""), ("Hz", ""), ("x [%]", anteil), ("y [%]", anteil), ("z [%]", anteil)],
            "Wie weit das Bauteil im Bild schwingt. Das ist nur die Darstellung: Wie weit es "
            "wirklich ausschlägt, hängt von der Anregung und der Dämpfung ab.",
            1,
            parent,
        )
        self.setFixedWidth(BREITE_MIT_DIAGRAMM_PX)
        self.diagramm = Resonanzdiagramm()
        spalte = self.layout()
        assert isinstance(spalte, QtWidgets.QVBoxLayout)
        spalte.insertWidget(spalte.indexOf(self.aussage), self.diagramm)
        self.diagramm.gewaehlt.connect(lambda nummer: self.liste.setCurrentCell(nummer, 0))
        self.gewaehlt.connect(self.diagramm.waehle)
        self._werte: tuple[tuple[float, tuple[float, ...]], ...] = ()
        self._bereiche: tuple[Frequenzbereich, ...] = ()

    def fuelle(
        self,
        frequenzen_Hz: Sequence[float],
        massenanteile: np.ndarray,
        bereiche: Sequence[Frequenzbereich] = (),
    ) -> None:
        """Neue Schwingungen; gewählt ist danach die tiefste."""
        self._werte = tuple(
            (float(f), tuple(float(w) for w in a))
            for f, a in zip(frequenzen_Hz, massenanteile, strict=True)
        )
        self._bereiche = tuple(bereiche)
        self.diagramm.fuelle(frequenzen_Hz, massenanteile, bereiche)
        self._neu(len(self._werte), 0)

    def _aussage(self) -> str:
        if not self._werte:
            return ""
        f = self._werte[self.nummer][0]
        saetze = [f"Ein Motor mit {zahlen.zahl(60.0 * f, 0)} U/min rüttelt mit dieser Frequenz."]
        saetze += [
            f"Sie liegt in '{b.name}' und sollte dort nicht liegen."
            for b in self._bereiche
            if b.enthaelt(f)
        ]
        return " ".join(uebersetze(s) for s in saetze)

    def _texte(self) -> list[list[str]]:
        return [
            [str(i), zahlen.zahl(f, 1), *(zahlen.zahl(100.0 * w, 0) for w in anteile)]
            for i, (f, anteile) in enumerate(self._werte, start=1)
        ]


class Knicktafel(Bewegungstafel):
    """Lastfall und Knickfaktor."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(
            "Knicken",
            "Beim Wievielfachen der Last das Bauteil seitlich wegknickt. Klicke eine Zeile an, um "
            "zu sehen, welche Stelle dabei ausweicht.",
            [
                ("Lastfall", ""),
                (
                    "Faktor",
                    "Unter 1 knickt das Bauteil schon unter der angegebenen Last. Unter 3 ist der "
                    "Abstand klein, weil gedruckte Teile nie ganz gerade sind.",
                ),
            ],
            "Wie weit das Bauteil im Bild ausweicht. Das ist nur die Darstellung: Die Rechnung "
            "sagt, wo und bei welcher Last es knickt, aber nicht, wie weit.",
            0,
            parent,
        )
        self._werte: tuple[tuple[str, float | None], ...] = ()

    def fuelle(self, lastfaelle: Sequence[str], faktoren: Sequence[float | None]) -> None:
        """Neue Faktoren; gewählt ist danach der kleinste."""
        self._werte = tuple(zip(lastfaelle, faktoren, strict=True))
        werte = [math.inf if f is None else f for f in faktoren]
        self._neu(len(self._werte), werte.index(min(werte)))

    @staticmethod
    def _faktor(wert: float) -> str:
        return zahlen.zahl(wert, 2 if wert < 10.0 else 1)

    def _texte(self) -> list[list[str]]:
        return [
            [uebersetze(name), uebersetze("über 100") if f is None else self._faktor(f)]
            for name, f in self._werte
        ]

    def _aussage(self) -> str:
        if not self._werte:
            return ""
        faktor = self._werte[self.nummer][1]
        if faktor is None:
            return uebersetze(
                "Das Bauteil knickt erst bei mehr als dem 100-Fachen der Last. Eine Bewegung gibt "
                "es dafür nicht."
            )
        satz = uebersetze(f"Das Bauteil knickt beim {self._faktor(faktor)}-Fachen der Last.")
        hinweis = knickhinweis(faktor)
        return f"{satz} {uebersetze(hinweis)}" if hinweis else satz


class Schwinger(QtCore.QObject):
    """Bewegt die Punkte des gezeigten Netzes hin und her.

    Nach jedem Bild wird das nächste erst bestellt; dauert das Zeichnen länger, ruckelt die
    Bewegung, aber das Fenster bleibt bedienbar.
    """

    def __init__(self, zeichne: Callable[[float], bool], parent: QtCore.QObject) -> None:
        """`zeichne(faktor)` stellt den Ausschlag (-1 bis 1) dar; False: Es ist nichts mehr da."""
        super().__init__(parent)
        self._zeichne = zeichne
        self._beginn = 0.0
        self.uhr = QtCore.QTimer(self)
        self.uhr.setSingleShot(True)
        self.uhr.setInterval(BILDABSTAND_MS)
        self.uhr.timeout.connect(self._bild)

    @property
    def laeuft(self) -> bool:
        return self.uhr.isActive()

    def starte(self) -> None:
        self._beginn = time.perf_counter()
        self.uhr.start()

    def halte(self) -> None:
        self.uhr.stop()

    def _bild(self) -> None:
        phase = (time.perf_counter() - self._beginn) / PERIODE_S
        if self._zeichne(math.sin(2.0 * math.pi * phase)):
            self.uhr.start()
