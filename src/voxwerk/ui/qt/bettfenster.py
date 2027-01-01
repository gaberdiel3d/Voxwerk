# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Fenster zur Bettfläche, während im Bild ausgewählt wird (Nutzer, 01.01.2027).

Ein Feld zeigt, welche Fläche auf dem Druckbett liegt; es wartet, solange das Fenster offen ist, und
jeder Klick ersetzt die Auswahl. Gibt es schon eine Bauteillage, ändert das Fenster sie; eine
weitere zum Vergleichen („Beste Lage“) legt „Neue Bauteillage“ an.

Das Fenster sperrt nichts: Der Klick ins Bild geht ans Hauptfenster, das ihn hierher weitergibt
(`nimm`). Punkt und Normale sind CAD-Koordinaten.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace

from PySide6 import QtCore, QtWidgets

from voxwerk.config.lesen import Bettflaeche
from voxwerk.ui.qt.bausteine import Umbruchtext
from voxwerk.ui.sprache import uebersetze

ANKLICKEN = "Die ebene Fläche anklicken, auf der das Bauteil gedruckt wird."
ERSETZEN = "Mit OK übernehmen. Ein Klick auf eine andere Fläche ersetzt die Auswahl."
NICHT_EBEN = "Diese Fläche ist nicht eben. Auf dem Druckbett liegt nur eine ebene Fläche."
RAGT_DARUNTER = (
    "Auf dieser Fläche kann das Bauteil nicht liegen: Ein Teil davon ragt darunter hinaus."
)


class Bettfenster(QtWidgets.QDialog):
    """Auswahlfeld, Name, OK und Abbrechen.

    Args:
        lagen: Die vorhandenen Bauteillagen.
        gewaehlt: Der Name der geltenden; sie wird zum Ändern vorgeschlagen.
        vorschlag: Name für eine neue Lage.
        eltern: Das Hauptfenster.
        bei_aenderung: Wird nach jeder Änderung gerufen; das Bild zeigt dann `ergebnis`.
    """

    def __init__(
        self,
        lagen: Sequence[Bettflaeche],
        gewaehlt: str | None,
        vorschlag: str,
        eltern: QtWidgets.QWidget | None = None,
        bei_aenderung: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(eltern)
        self._lagen = {lage.name: lage for lage in lagen}
        self._vorschlag = vorschlag
        self._bei_aenderung = bei_aenderung
        self._flaeche: Bettflaeche | None = None
        self._neu_gewaehlt = False
        self.ergebnis: Bettflaeche | None = None
        """Die Bauteillage, wie sie gerade eingestellt ist; `None`, solange etwas fehlt."""
        self.setModal(False)
        self.setWindowTitle(uebersetze("Bettfläche"))
        anordnung = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        anordnung.addLayout(form)

        self.lage = QtWidgets.QComboBox()
        for name in self._lagen:
            self.lage.addItem(name, name)
        self.lage.addItem(uebersetze("Neue Bauteillage"), None)
        self.lage.setToolTip(
            uebersetze(
                "Welche Bauteillage geändert wird. Mehrere braucht man nur zum Vergleichen mit "
                "„Beste Lage“."
            )
        )
        if self._lagen:
            form.addRow(uebersetze("Bauteillage"), self.lage)
            self.lage.setCurrentIndex(max(0, self.lage.findData(gewaehlt)) if gewaehlt else 0)
        self.auswahlknopf = QtWidgets.QToolButton()
        self.auswahlknopf.setObjectName("menuepunkte")
        self.auswahlknopf.setCheckable(True)
        self.auswahlknopf.setMinimumWidth(170)
        self.auswahlknopf.setToolTip(uebersetze(ANKLICKEN))
        # Es ist das einzige Feld und wartet immer; ein Druck darauf ändert nichts.
        self.auswahlknopf.clicked.connect(lambda: self.auswahlknopf.setChecked(True))
        self.auswahlknopf.setChecked(True)
        form.addRow(uebersetze("Bettfläche"), self.auswahlknopf)
        self.name = QtWidgets.QLineEdit()
        self.name.textChanged.connect(self._rechne)
        form.addRow(uebersetze("Name"), self.name)
        self._hinweis = Umbruchtext()
        self._hinweis.setMinimumHeight(3 * self._hinweis.fontMetrics().lineSpacing())
        anordnung.addWidget(self._hinweis)

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        self.ok = knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)
        self.lage.currentIndexChanged.connect(self._lage_gewechselt)
        self._lage_gewechselt()

    def ersetzt(self) -> str | None:
        """Der Name der Bauteillage, die geändert wird; `None` bei einer neuen."""
        return self.lage.currentData()

    def nimm(self, flaeche: Bettflaeche | None, grund: str = "") -> None:
        """Ein Klick im Bild: die Fläche, oder `None` mit dem Grund, warum sie nicht geht."""
        if flaeche is None:
            self._sage(grund, warnung=True)
            return
        self._flaeche = flaeche
        self._neu_gewaehlt = True
        self._rechne()

    def _lage_gewechselt(self, *_nummer) -> None:
        alte = self.ersetzt()
        if not self._neu_gewaehlt:  # eine schon angeklickte Fläche gilt auch für die andere Lage
            self._flaeche = None if alte is None else self._lagen[alte]
        with QtCore.QSignalBlocker(self.name):
            self.name.setText(self._vorschlag if alte is None else alte)
        self._rechne()

    def _rechne(self, *_wert) -> None:
        name = self.name.text().strip()
        fehlt = None
        if not name:
            fehlt = "Die Bauteillage braucht einen Namen."
        elif name != self.ersetzt() and name in self._lagen:
            fehlt = "Diesen Namen gibt es schon. Wähle einen anderen."
        self.ergebnis = (
            None if self._flaeche is None or fehlt else replace(self._flaeche, name=name)
        )
        was = "Fläche" if self._neu_gewaehlt else "festgelegt"
        self.auswahlknopf.setText(
            uebersetze("Auswählen") if self._flaeche is None else f"✓ {uebersetze(was)}"
        )
        self.ok.setEnabled(self.ergebnis is not None)
        if fehlt:
            self._sage(fehlt, warnung=True)
        else:
            self._sage(ANKLICKEN if self._flaeche is None else ERSETZEN)
        if self._bei_aenderung is not None:
            self._bei_aenderung()

    def _sage(self, text: str, warnung: bool = False) -> None:
        self._hinweis.setText(uebersetze(text))
        self._hinweis.setProperty("rolle", "warnung" if warnung else "hinweis")
        self._hinweis.style().unpolish(self._hinweis)
        self._hinweis.style().polish(self._hinweis)
