# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein fertiges Fenster in die andere Sprache bringen.

## Warum ein Durchgang durch den Baum und kein `tr()` an jeder Stelle

Qt kennt `tr()`, und das ist der übliche Weg -- aber er verlangt, dass
jede Beschriftung beim Entstehen eingepackt wird. In diesem Fenster sind
das über sechzig Stellen, und jede neue Beschriftung wäre eine Stelle, die
jemand vergessen kann.

Hier wird das Fenster stattdessen **einmal gelesen**: Jedes Bedienteil mit
Text gibt seinen deutschen Urtext ab, der wird gemerkt, und beim Umschalten
setzt der Übersetzer die passende Fassung. Eine neue Beschriftung ist damit
von selbst dabei.

**Der Urtext muss gemerkt werden**, sonst ginge das Umschalten nur einmal:
Nach dem ersten Wechsel steht Englisch im Feld, und Englisch findet im
Katalog keinen Eintrag mehr. Gemerkt wird je Bedienteil, nicht je Text --
zwei Knöpfe dürfen dieselbe Aufschrift tragen.
"""

from __future__ import annotations

from PySide6 import QtGui, QtWidgets

from voxwerk.ui.qt.bausteine import URTEXT
from voxwerk.ui.sprache import uebersetze

# Welche Eigenschaft bei welcher Art von Bedienteil den sichtbaren Text
# trägt. Mehr braucht dieses Fenster nicht; was fehlt, bleibt deutsch und
# faellt beim Ansehen auf.
_TEXTE = (
    (QtWidgets.QAbstractButton, "text", "setText"),
    (QtWidgets.QLabel, "text", "setText"),
    (QtWidgets.QGroupBox, "title", "setTitle"),
    (QtGui.QAction, "text", "setText"),
)


class Uebersetzer:
    """Merkt sich die Urtexte eines Fensters und setzt sie um."""

    def __init__(self, fenster: QtWidgets.QWidget) -> None:
        self._fenster = fenster
        self._urtexte: dict[int, tuple[object, str, str]] = {}
        self._menues: dict[int, tuple[QtWidgets.QMenu, str]] = {}
        self._sammle()

    def _sammle(self) -> None:
        """Liest einmal durch und merkt sich jeden deutschen Text."""
        # **Nur neue Bedienteile aufnehmen.** Ein zweiter Durchgang nach
        # dem Umschalten laese sonst den **englischen** Text als Urtext ein
        # -- und zurueck auf Deutsch faende der Katalog nichts mehr. Genau
        # das ist beim ersten Versuch passiert: Die Knoepfe blieben
        # englisch.
        for art, lesen, schreiben in _TEXTE:
            for teil in self._fenster.findChildren(art):
                if id(teil) in self._urtexte:
                    continue
                text = getattr(teil, lesen)()
                if text and text.strip():
                    self._urtexte[id(teil)] = (teil, text, schreiben)
        for menue in self._fenster.findChildren(QtWidgets.QMenu):
            if id(menue) not in self._menues and menue.title().strip():
                self._menues[id(menue)] = (menue, menue.title())

    def anwenden(self) -> int:
        """Setzt alle gemerkten Texte in der eingestellten Sprache.

        Returns:
            Wie viele Texte gesetzt wurden -- damit ein Test nachsehen kann,
            dass überhaupt etwas geschah.
        """
        gesetzt = 0
        for teil, urtext, schreiben in self._urtexte.values():
            try:
                getattr(teil, schreiben)(uebersetze(urtext))
                gesetzt += 1
            except RuntimeError:
                # Das Bedienteil ist inzwischen weg (Qt hat es geloescht).
                continue
        for menue, urtext in self._menues.values():
            try:
                menue.setTitle(uebersetze(urtext))
                gesetzt += 1
            except RuntimeError:
                continue
        gesetzt += self._auswahllisten()
        return gesetzt

    def _auswahllisten(self) -> int:
        """Setzt die Einträge der Auswahllisten, die ihren Urtext tragen (`bausteine.eintrag`)."""
        gesetzt = 0
        for auswahl in self._fenster.findChildren(QtWidgets.QComboBox):
            for nummer in range(auswahl.count()):
                urtext = auswahl.itemData(nummer, URTEXT)
                if urtext:
                    auswahl.setItemText(nummer, uebersetze(str(urtext)))
                    gesetzt += 1
        return gesetzt

    def nachtragen(self) -> None:
        """Neue Bedienteile aufnehmen, die nach dem Erzeugen dazukamen.

        Ein Auswahlmenü bekommt seinen Eintrag "Ergebnis" erst nach einem
        Lauf. Ohne Nachtragen bliebe er in jeder Sprache deutsch.
        """
        vorher = set(self._urtexte)
        self._sammle()
        for kennung in set(self._urtexte) - vorher:
            teil, urtext, schreiben = self._urtexte[kennung]
            getattr(teil, schreiben)(uebersetze(urtext))
