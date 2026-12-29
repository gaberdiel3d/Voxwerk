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

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.ui.qt.bausteine import URTEXT
from voxwerk.ui.sprache import fassungen, sprache, uebersetze, urtext_von

# Welche Eigenschaft bei welcher Art von Bedienteil einen sichtbaren Text
# trägt. Seit 27.11.2026 auch Tooltips und Platzhalter (vorher blieben sie in
# jeder Sprache deutsch: 23 Tooltips allein im Hauptfenster).
_TEXTE = (
    (QtWidgets.QAbstractButton, "text", "setText"),
    (QtWidgets.QLabel, "text", "setText"),
    (QtWidgets.QGroupBox, "title", "setTitle"),
    (QtGui.QAction, "text", "setText"),
    (QtWidgets.QWidget, "toolTip", "setToolTip"),
    (QtWidgets.QLineEdit, "placeholderText", "setPlaceholderText"),
    (QtWidgets.QPlainTextEdit, "placeholderText", "setPlaceholderText"),
    (QtWidgets.QTextEdit, "placeholderText", "setPlaceholderText"),
    (QtWidgets.QComboBox, "placeholderText", "setPlaceholderText"),
    (QtGui.QAction, "toolTip", "setToolTip"),
    # Seit 05.12.2026 (Audit 3.3): "Voreinstellung" im Iterationsfeld, " Grad", " U/min".
    (QtWidgets.QAbstractSpinBox, "specialValueText", "setSpecialValueText"),
    (QtWidgets.QSpinBox, "suffix", "setSuffix"),
    (QtWidgets.QSpinBox, "prefix", "setPrefix"),
    (QtWidgets.QDoubleSpinBox, "suffix", "setSuffix"),
    (QtWidgets.QDoubleSpinBox, "prefix", "setPrefix"),
)


_QT_SPRACHE: dict[str, QtCore.QTranslator] = {}
"""Der eingesetzte Übersetzer für Qts eigene Texte, je Sprache; Qt hält ihn nicht selbst fest."""


def stelle_qt_um() -> None:
    """Qts eigene Texte (Ja, Nein, Abbrechen, Dateidialog) in der eingestellten Sprache.

    Englisch ist Qts Ursprung und braucht keinen Übersetzer. Unter Windows kommt der Dateidialog
    vom System, unter Linux oft von Qt; der war im deutschen Fenster englisch (29.12.2026).
    Ohne Wechsel geschieht nichts: Jeder Tausch benachrichtigt alle offenen Fenster.
    """
    if sprache() in _QT_SPRACHE:
        return
    while _QT_SPRACHE:
        QtCore.QCoreApplication.removeTranslator(_QT_SPRACHE.popitem()[1])
    if sprache() == "en":
        return
    ordner = QtCore.QLibraryInfo.path(QtCore.QLibraryInfo.LibraryPath.TranslationsPath)
    neu = QtCore.QTranslator()
    if neu.load(f"qtbase_{sprache()}", ordner):
        QtCore.QCoreApplication.installTranslator(neu)
        _QT_SPRACHE[sprache()] = neu


def _eigene_einheit(teil: object) -> bool:
    """Ein Feld, das seine Einheit selbst führt (`EinheitenFeld`): Sein Suffix wechselt mit der
    Einheit; ein gemerkter Urtext setzte nach dem Umstellen auf Zoll wieder " mm"."""
    return hasattr(teil, "setze_einheit")


class Uebersetzer:
    """Merkt sich die Urtexte eines Fensters und setzt sie um."""

    def __init__(self, fenster: QtWidgets.QWidget) -> None:
        self._fenster = fenster
        # Je Bedienteil **und** Eigenschaft: Ein Knopf hat Text und Tooltip.
        self._urtexte: dict[tuple[int, str], tuple[object, str, str, str]] = {}
        self._menues: dict[int, tuple[QtWidgets.QMenu, str]] = {}
        self._reiter: dict[tuple[int, int], tuple[QtWidgets.QTabBar, int, str]] = {}
        self._titel: str | None = None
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
                if (id(teil), schreiben) in self._urtexte:
                    continue
                if lesen in ("suffix", "prefix") and _eigene_einheit(teil):
                    continue
                text = getattr(teil, lesen)()
                if text and text.strip():
                    # Im englischen Fenster entstanden: den deutschen Urtext merken (Audit 3.3).
                    urtext = urtext_von(text)
                    self._urtexte[(id(teil), schreiben)] = (teil, urtext, schreiben, lesen)
        for menue in self._fenster.findChildren(QtWidgets.QMenu):
            if id(menue) not in self._menues and menue.title().strip():
                self._menues[id(menue)] = (menue, urtext_von(menue.title()))
        for leiste in self._fenster.findChildren(QtWidgets.QTabBar):
            for nummer in range(leiste.count()):
                if (id(leiste), nummer) not in self._reiter and leiste.tabText(nummer).strip():
                    self._reiter[(id(leiste), nummer)] = (
                        leiste,
                        nummer,
                        urtext_von(leiste.tabText(nummer)),
                    )
        if self._titel is None and self._fenster.isWindow():
            self._titel = urtext_von(self._fenster.windowTitle())

    def anwenden(self) -> int:
        """Setzt alle gemerkten Texte in der eingestellten Sprache.

        Returns:
            Wie viele Texte gesetzt wurden -- damit ein Test nachsehen kann,
            dass überhaupt etwas geschah.
        """
        gesetzt = 0
        for kennung, (teil, urtext, schreiben, lesen) in list(self._urtexte.items()):
            try:
                aktuell = getattr(teil, lesen)()
                if aktuell not in fassungen(urtext):
                    # **Der Code hat den Text inzwischen selbst gesetzt** (Fenstertitel mit
                    # Dateiname, Prozentzeile, Zusammenfassung). Der alte Urtext würde ihn
                    # überschreiben (Audit 3.3, 05.12.2026); der neue Text wird der Urtext.
                    urtext = urtext_von(aktuell)
                    self._urtexte[kennung] = (teil, urtext, schreiben, lesen)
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
        for leiste, nummer, urtext in self._reiter.values():
            try:
                leiste.setTabText(nummer, uebersetze(urtext))
                gesetzt += 1
            except RuntimeError:
                continue
        if self._titel:
            # Nur, solange der Titel noch der gemerkte ist: Das Hauptfenster setzt Dateiname und
            # Stern dazu, die verschwanden sonst beim Umschalten (Audit 3.3, 05.12.2026).
            if self._fenster.windowTitle() in fassungen(self._titel):
                self._fenster.setWindowTitle(uebersetze(self._titel))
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
            teil, urtext, schreiben, _ = self._urtexte[kennung]
            getattr(teil, schreiben)(uebersetze(urtext))


class DialogUebersetzer(QtCore.QObject):
    """Übersetzt jedes neue Fenster (Dialog, Meldung) beim ersten Zeigen.

    Dialoge entstehen erst, wenn man sie braucht -- nach dem Umschalten der Sprache. Vorher war
    jeder Dialog nur so weit englisch, wie sein Code `uebersetze` aufrief (Nutzer, 27.11.2026: die
    meisten Dialoge deutsch). Hier hört die Anwendung auf das erste Zeigen jedes Fensters und
    setzt seine Texte einmal um. Texte, die ein Dialog später selbst setzt (Zwischenstände,
    Ergebnisse), übersetzt er weiter selbst.

    Auf Deutsch geschieht nichts. Das Hauptfenster hat seinen eigenen `Uebersetzer` und ist
    ausgenommen.
    """

    def __init__(self, hauptfenster: QtWidgets.QWidget) -> None:
        super().__init__(hauptfenster)
        self._hauptfenster = hauptfenster

    def eventFilter(self, ziel: QtCore.QObject, ereignis: QtCore.QEvent) -> bool:  # noqa: N802
        if (
            ereignis.type() == QtCore.QEvent.Type.Show
            and isinstance(ziel, QtWidgets.QWidget)
            and ziel.isWindow()
            and ziel is not self._hauptfenster
            and sprache() != "de"
            and not ziel.property(_UEBERSETZT)
        ):
            ziel.setProperty(_UEBERSETZT, True)
            Uebersetzer(ziel).anwenden()
        return False


_UEBERSETZT = "voxwerk_uebersetzt"
"""Merkzeichen an einem Fenster, das schon übersetzt ist (das Zeigen kommt öfter)."""
