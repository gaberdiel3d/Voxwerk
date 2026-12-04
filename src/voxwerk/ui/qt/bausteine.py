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

from PySide6 import QtCore, QtWidgets

from voxwerk.ui.sprache import uebersetze


class Klappbereich(QtWidgets.QWidget):
    """Ein Bereich mit Kopfzeile, der sich auf- und zuklappen laesst.

    Eingeklappt steht neben dem Titel die Zusammenfassung, die
    `zusammenfassung` liefert. Sie wird bei jedem Zuklappen neu geholt --
    sonst zeigte sie den Stand von vorhin.
    """

    def __init__(
        self,
        titel: str,
        zusammenfassung: Callable[[], str] | None = None,
        offen: bool = False,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._zusammenfassung = zusammenfassung

        self._knopf = QtWidgets.QToolButton()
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
