# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Kleine Bedienteile, die Qt nicht mitbringt.

Bisher eines: der aufklappbare Bereich. Das Konzept verlangt ihn
ausdruecklich -- "Die uebrigen Eingaben stehen im selben Fenster in
aufklappbaren Bereichen ... eingeklappt zeigt jeder Bereich seine
wichtigsten Werte" -- und Qt hat nichts dafuer. `QToolBox` koennte es fast,
zeigt aber immer genau einen Bereich offen und keine Zusammenfassung am
eingeklappten.

Die Zusammenfassung ist dabei der eigentliche Punkt. Ein eingeklappter
Bereich, der nur seinen Namen zeigt, zwingt zum Aufklappen, um zu sehen, ob
etwas zu tun ist. Einer, der seine wichtigsten Werte zeigt, beantwortet die
Frage im Vorbeigehen.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.ui.sprache import uebersetze


def zeige_neben_bild(
    dialog: QtWidgets.QDialog, lege_hin: Callable[[], None] | None, gezeigt: Callable[[], None]
) -> int:
    """Zeigt den Dialog, ohne das Bild zu sperren, und wartet auf OK oder Abbrechen.

    Ein modaler Dialog sperrte das ganze Hauptfenster, auch das Bild. Hier wartet eine eigene
    Ereignisschleife, und das Hauptfenster sperrt selbst alles außer dem Bild
    (`fenster.eventFilter`).

    Args:
        lege_hin: Rückt den Dialog an seinen Platz, noch ehe er zu sehen ist.
        gezeigt: Läuft, sobald er zu sehen ist.
    """
    dialog.setWindowFlag(QtCore.Qt.WindowType.Tool, True)
    dialog.setModal(False)
    schleife = QtCore.QEventLoop()
    dialog.finished.connect(schleife.quit)
    if lege_hin is not None:
        dialog.adjustSize()
        lege_hin()
    dialog.show()
    gezeigt()
    schleife.exec()
    return dialog.result()


class Umbruchtext(QtWidgets.QLabel):
    """Ein Text mit Zeilenumbruch, der im Formular seine ganze Höhe behält.

    `QFormLayout` vergisst bei wenig Platz, dass die Höhe von der Breite abhängt, und gibt einem
    `QLabel` nur eine Zeile: Der Text wurde abgeschnitten (Test unter Linux, 29.12.2026). Deshalb
    meldet dieser Text seine Höhe bei der jetzigen Breite als feste Größe.
    """

    def __init__(self, text: str = "") -> None:
        super().__init__(text)
        self.setWordWrap(True)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 -- Qt gibt den Namen vor
        return False

    def minimumSizeHint(self) -> QtCore.QSize:  # noqa: N802
        return QtCore.QSize(super().minimumSizeHint().width(), self.heightForWidth(self.width()))

    def sizeHint(self) -> QtCore.QSize:  # noqa: N802
        return QtCore.QSize(super().sizeHint().width(), self.heightForWidth(self.width()))

    def resizeEvent(self, ereignis: QtGui.QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(ereignis)
        if ereignis.size().width() != ereignis.oldSize().width():
            self.updateGeometry()


class Klappbereich(QtWidgets.QWidget):
    """Ein Bereich mit Kopfzeile, der sich auf- und zuklappen laesst.

    Eingeklappt steht neben dem Titel die Zusammenfassung, die
    `zusammenfassung` liefert. Sie wird bei jedem Zuklappen neu geholt --
    sonst zeigte sie den Stand von vorhin.
    """

    umgeklappt = QtCore.Signal(bool)

    def __init__(
        self,
        titel: str,
        zusammenfassung: Callable[[], str] | None = None,
        offen: bool = False,
        parent: QtWidgets.QWidget | None = None,
        *,
        betont: bool = False,
    ) -> None:
        super().__init__(parent)
        self._zusammenfassung = zusammenfassung

        self._knopf = QtWidgets.QToolButton()
        if betont:
            schrift = self._knopf.font()
            schrift.setBold(True)
            self._knopf.setFont(schrift)
        self._knopf.setStyleSheet("QToolButton { border: none; text-align: left; }")
        self._knopf.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._knopf.setCheckable(True)
        self._knopf.setChecked(offen)
        self._titel = titel
        self._knopf.toggled.connect(self._umschalten)

        self._inhalt = QtWidgets.QWidget()
        self._inhalt.setVisible(offen)
        self.innen = QtWidgets.QFormLayout(self._inhalt)
        self.innen.setContentsMargins(18, 4, 4, 8)

        anordnung = QtWidgets.QVBoxLayout(self)
        anordnung.setContentsMargins(0, 0, 0, 0)
        anordnung.setSpacing(0)
        anordnung.addWidget(self._knopf)
        anordnung.addWidget(self._inhalt)
        self._beschrifte()

    def _umschalten(self, offen: bool) -> None:
        self._inhalt.setVisible(offen)
        self._beschrifte()
        self.umgeklappt.emit(offen)

    def _beschrifte(self) -> None:
        offen = self._knopf.isChecked()
        self._knopf.setArrowType(
            QtCore.Qt.ArrowType.DownArrow if offen else QtCore.Qt.ArrowType.RightArrow
        )
        # Der Titel durch den Katalog: Der Bereich setzt ihn bei jedem Auf- und Zuklappen neu,
        # am Übersetzer des Fensters vorbei (27.11.2026: blieb auf Englisch deutsch).
        titel = uebersetze(self._titel)
        if offen or self._zusammenfassung is None:
            self._knopf.setText(titel)
            return
        self._knopf.setText(f"{titel}    {uebersetze(self._zusammenfassung())}")

    def ist_offen(self) -> bool:
        return self._knopf.isChecked()

    def klappe(self, offen: bool) -> None:
        self._knopf.setChecked(offen)

    def aktualisiere(self) -> None:
        """Holt die Zusammenfassung neu -- nach jeder Aenderung im Bereich."""
        self._beschrifte()

    def zeile(self, beschriftung: str, feld: QtWidgets.QWidget) -> None:
        """Haengt eine beschriftete Zeile in den Bereich."""
        self.innen.addRow(beschriftung, feld)


class RadSchutz(QtCore.QObject):
    """Mausrad über Schiebern, Zahlenfeldern und Auswahllisten scrollt die Seite, ändert nichts.

    Ohne diesen Filter änderte Scrollen durch die linke Spalte die Werte unter dem Zeiger
    (Nutzer, 21.11.2026). Ein Feld mit Tastaturfokus behält das Rad: Wer hineingeklickt hat,
    will den Wert verstellen. Mit auch_mit_fokus wird auch dort ausschließlich gescrollt.
    """

    _ARTEN = (
        QtWidgets.QAbstractSpinBox,
        QtWidgets.QComboBox,
        QtWidgets.QAbstractSlider,
    )

    def __init__(
        self, rolle: QtWidgets.QAbstractScrollArea, *, auch_mit_fokus: bool = False
    ) -> None:
        super().__init__(rolle)
        self._rolle = rolle
        self._auch_mit_fokus = auch_mit_fokus

    def schuetze(self, wurzel: QtWidgets.QWidget) -> None:
        """Hängt den Filter an alle passenden Felder unterhalb von `wurzel`."""
        for art in self._ARTEN:
            for feld in wurzel.findChildren(art):
                if isinstance(feld, QtWidgets.QScrollBar):
                    continue
                feld.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
                feld.installEventFilter(self)

    def eventFilter(self, objekt: QtCore.QObject, ereignis: QtCore.QEvent) -> bool:
        if ereignis.type() == QtCore.QEvent.Type.Wheel and (
            self._auch_mit_fokus or not objekt.hasFocus()
        ):
            QtWidgets.QApplication.sendEvent(self._rolle.verticalScrollBar(), ereignis)
            return True
        return False


URTEXT = QtCore.Qt.ItemDataRole.UserRole + 100
"""Rolle, in der ein Eintrag einer Auswahlliste seinen deutschen Urtext merkt (Sprachwechsel)."""


def uebersetzter_eintrag(auswahl: QtWidgets.QComboBox, urtext: str, daten: object = None) -> None:
    """Fügt einen Eintrag hinzu, der beim Wechsel der Sprache mit umgesetzt wird.

    Der sichtbare Text kommt aus dem Katalog; der deutsche Urtext bleibt am Eintrag (`URTEXT`),
    damit der Wechsel in jede Sprache und zurück von vorn übersetzen kann (`Uebersetzer`).
    `daten` trägt die Kennung, auf die der Ablauf hört, **nicht** den sichtbaren Text.
    """
    auswahl.addItem(uebersetze(urtext), daten)
    auswahl.setItemData(auswahl.count() - 1, urtext, URTEXT)
