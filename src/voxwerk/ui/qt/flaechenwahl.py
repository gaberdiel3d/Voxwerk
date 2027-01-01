# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Auswahlfeld für die Flächen eines Lagers, einer Last oder eines geschützten Bereichs.

Wie in CAD-Programmen (Nutzer, 31.12.2026): Ist das Feld umrandet, kommt der nächste Klick im Bild
dorthin. Darunter stehen die gewählten Flächen, jede mit einem ✕ zum Wegnehmen. Das Feld zeigt nur;
welche Fläche unter einem Klick liegt und ob sie passt, sagt das Hauptfenster.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6 import QtCore, QtWidgets

from voxwerk.ui.sprache import uebersetze

ZEILEN_MAX = 5
"""Mehr Flächen zeigt die Liste nicht auf einmal; darüber lässt sie sich rollen."""

HINWEIS_LEER = "Fläche oder Bohrung im Bild anklicken."
HINWEIS_WEITERE = "Weitere Flächen anklicken. Noch einmal anklicken nimmt eine wieder weg."
HINWEIS_EINE = "Eine andere Bohrung anklicken ersetzt diese."
HINWEIS_AUS = "Auf das Feld drücken, um Flächen hinzuzufügen oder wegzunehmen."
HINWEIS_STRG = "Strg loslassen, um die Auswahl gemeinsam zu bearbeiten."


class Flaechenwahl(QtWidgets.QWidget):
    """Feld und Liste.

    Args:
        texte: Die gewählten Flächen, je ein Satz.
        wartet: Ob das Feld gleich auf einen Klick wartet.
        aenderbar: `False` zeigt die Flächen nur.
        eine: Es gibt genau eine Fläche; ein weiterer Klick ersetzt sie.
    """

    entfernt = QtCore.Signal(int)
    """Das ✕ an dieser Stelle der Liste."""
    umgestellt = QtCore.Signal()
    """Das Feld wartet jetzt oder nicht mehr."""

    def __init__(
        self,
        texte: Sequence[str] = (),
        *,
        wartet: bool = True,
        aenderbar: bool = True,
        eine: bool = False,
    ) -> None:
        super().__init__()
        self._eine = eine
        self._aenderbar = aenderbar
        self._texte: list[str] = []
        self.kreuze: list[QtWidgets.QToolButton] = []
        anordnung = QtWidgets.QVBoxLayout(self)
        anordnung.setContentsMargins(0, 0, 0, 0)
        anordnung.setSpacing(3)
        self.feld = QtWidgets.QToolButton()
        self.feld.setObjectName("menuepunkte")
        self.feld.setCheckable(True)
        self.feld.setChecked(wartet and aenderbar)
        self.feld.setEnabled(aenderbar)
        self.feld.setMinimumWidth(170)
        self.feld.setToolTip(
            uebersetze(
                "Umrandet heißt: Ein Klick im Bild wählt hier eine Fläche aus. Drücken schaltet "
                "das Auswählen aus und wieder ein."
                if aenderbar
                else "Hier nicht änderbar: Die geschützten Bereiche dieser Flächen sind "
                "verschieden groß. Lösche sie zuerst oder gleiche ihren Offset an."
            )
        )
        self.feld.toggled.connect(self._umgeschaltet)
        anordnung.addWidget(self.feld)
        self._rolle = QtWidgets.QScrollArea()
        self._rolle.setWidgetResizable(True)
        self._rolle.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self._rolle.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        anordnung.addWidget(self._rolle)
        self._hinweis = QtWidgets.QLabel()
        self._hinweis.setWordWrap(True)
        anordnung.addWidget(self._hinweis)
        self.setze(texte)

    def texte(self) -> list[str]:
        return list(self._texte)

    def wartet(self) -> bool:
        """Ob ein Klick im Bild hierher gehört."""
        return self.feld.isChecked()

    def hinweis(self) -> str:
        return self._hinweis.text()

    def setze(self, texte: Sequence[str]) -> None:
        """Zeigt diese Flächen."""
        self._texte = list(texte)
        n = len(self._texte)
        if n == 0:
            self.feld.setText(uebersetze("Auswählen"))
        else:
            wort = uebersetze("Fläche" if n == 1 else "Flächen")
            self.feld.setText(f"✓ {n} {wort}")
        liste = QtWidgets.QWidget()
        raster = QtWidgets.QGridLayout(liste)
        raster.setContentsMargins(0, 0, 0, 0)
        raster.setSpacing(2)
        raster.setColumnStretch(0, 1)
        self.kreuze = []
        for i, text in enumerate(self._texte):
            raster.addWidget(QtWidgets.QLabel(f"{i + 1}. {text}" if n > 1 else text), i, 0)
            kreuz = QtWidgets.QToolButton()
            kreuz.setText("✕")
            kreuz.setAutoRaise(True)
            kreuz.setToolTip(uebersetze("Diese Fläche wegnehmen"))
            kreuz.setEnabled(self._aenderbar and n > 1)
            kreuz.setVisible(not self._eine)
            kreuz.clicked.connect(lambda _an, i=i: self.entfernt.emit(i))
            raster.addWidget(kreuz, i, 1)
            self.kreuze.append(kreuz)
        self._rolle.setWidget(liste)
        self._rolle.setVisible(n > 0)
        hoehe = liste.sizeHint().height()
        if n > ZEILEN_MAX:
            hoehe = round(hoehe * (ZEILEN_MAX + 0.5) / n)  # die halbe Zeile zeigt: es geht weiter
        self._rolle.setFixedHeight(hoehe)
        self._rolle.setMinimumWidth(liste.sizeHint().width() + (20 if n > ZEILEN_MAX else 0))
        self._zeige_hinweis()

    def sage(self, text: str, *, warnung: bool = True) -> None:
        """Ein Satz unter der Liste, bis sich die Auswahl ändert."""
        self._hinweis.setText(uebersetze(text))
        self._hinweis.setProperty("rolle", "warnung" if warnung else "hinweis")
        self._hinweis.style().unpolish(self._hinweis)
        self._hinweis.style().polish(self._hinweis)
        self._hinweis.setVisible(True)

    def _zeige_hinweis(self) -> None:
        if not self._aenderbar:
            self._hinweis.setVisible(False)
        elif not self._texte:
            self.sage(HINWEIS_LEER, warnung=False)
        elif not self.wartet():
            self.sage(HINWEIS_AUS, warnung=False)
        else:
            self.sage(HINWEIS_EINE if self._eine else HINWEIS_WEITERE, warnung=False)

    def _umgeschaltet(self, _an: bool) -> None:
        self._zeige_hinweis()
        self.umgestellt.emit()


class Auswahlfenster(QtWidgets.QDialog):
    """Steht da, bis die erste Fläche angeklickt ist; danach öffnet das Fenster zur Definition.

    Mit Strg gesammelte Flächen stehen schon hier in der Liste.
    """

    def __init__(self, titel: str, eltern: QtWidgets.QWidget | None = None) -> None:
        super().__init__(eltern)
        self.setModal(False)
        self.setWindowTitle(uebersetze(titel))
        anordnung = QtWidgets.QVBoxLayout(self)
        maske = QtWidgets.QFormLayout()
        self.flaechen = Flaechenwahl()
        # Hier gibt es nichts anderes zu tun als auszuwählen; Ausschalten hieße Abbrechen.
        self.flaechen.feld.toggled.connect(lambda _an: self.flaechen.feld.setChecked(True))
        maske.addRow(uebersetze("Flächen"), self.flaechen)
        anordnung.addLayout(maske)
        knoepfe = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Cancel)
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    def zeige(self, texte: Sequence[str]) -> None:
        """Die mit Strg gesammelten Flächen."""
        self.flaechen.setze(texte)
        for kreuz in self.flaechen.kreuze:
            kreuz.setEnabled(True)  # hier darf die Liste leer werden
        if texte:
            self.flaechen.sage(HINWEIS_STRG, warnung=False)
        QtCore.QTimer.singleShot(0, self, self.adjustSize)
