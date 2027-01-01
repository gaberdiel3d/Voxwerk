# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Fenster zum Messen, während im Bild ausgewählt wird (Nutzer, 01.01.2027).

Zwei Felder zeigen, was mit A und B gewählt ist, darunter stehen die Maße in Worten; im Bild stehen
nur A und B. Der erste Klick ist A, jeder weitere ist B: So misst man von einer Stelle aus alles
andere. Ein Klick neben das Bauteil hebt beide auf; ein Druck auf das Feld A wählt A neu.

Das Fenster sperrt nichts: Der Klick ins Bild geht ans Hauptfenster, das ihn hierher weitergibt
(`nimm`). Gerechnet wird in `ui/messen.py`.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6 import QtCore, QtWidgets

from voxwerk.ui import einheiten as eh
from voxwerk.ui.messen import Messung, messe_zwischen
from voxwerk.ui.qt.bausteine import Umbruchtext
from voxwerk.ui.sprache import uebersetze

ERSTE = "Fläche, Kante oder Ecke anklicken."
ZWEITE = "Für einen Abstand eine zweite Stelle anklicken."
FERTIG = "Jeder weitere Klick wählt B neu. Ein Klick neben das Bauteil hebt A und B auf."

NAMEN = {
    "flaeche": "Fläche",
    "bohrung": "Bohrung",
    "zapfen": "Runde Außenfläche",
    "kante": "Kante",
    "kreiskante": "Runde Kante",
    "bogen": "Runde Kante",
    "ecke": "Ecke",
}
"""Die Arten aus `messe_merkmal` in den Worten der übrigen Auswahlfelder (`ui/bezug.py`)."""


def _in_worten(messung: Messung | None) -> str:
    """Je Maß eine Zeile."""
    if messung is None:
        return ""
    zeilen = []
    for name, wert in messung.angaben:
        name = uebersetze(name)
        zeilen.append(f"{name[:1].upper()}{name[1:]}: {wert}")
    return "\n".join(zeilen)


class Messfenster(QtWidgets.QDialog):
    """Zwei Auswahlfelder mit ihren Maßen, der Abstand und Schließen.

    Args:
        eltern: Das Hauptfenster.
        bei_aenderung: Wird nach jeder Änderung gerufen; das Bild zeigt dann `merkmale` und `paar`.
        laenge: Die Einheit der Anzeige.
    """

    def __init__(
        self,
        eltern: QtWidgets.QWidget | None = None,
        bei_aenderung: Callable[[], None] | None = None,
        laenge: eh.Einheit | None = None,
    ) -> None:
        super().__init__(eltern)
        self._laenge = eh.einheit("laenge", "mm") if laenge is None else laenge
        self._bei_aenderung = bei_aenderung
        self._wahl: list[Messung | None] = [None, None]
        self._wartet = 0
        self.setModal(False)
        self.setWindowTitle(uebersetze("Messen"))
        anordnung = QtWidgets.QVBoxLayout(self)
        form = QtWidgets.QFormLayout()
        anordnung.addLayout(form)
        self.auswahlknoepfe: list[QtWidgets.QToolButton] = []
        self.werte: list[QtWidgets.QLabel] = []
        for nummer, feld in enumerate("AB"):
            knopf = QtWidgets.QToolButton()
            knopf.setObjectName("menuepunkte")
            knopf.setCheckable(True)
            knopf.setMinimumWidth(190)
            knopf.setToolTip(uebersetze(ERSTE))
            knopf.clicked.connect(lambda _an, n=nummer: self._warte_auf(n))
            self.auswahlknoepfe.append(knopf)
            form.addRow(feld, knopf)
            self.werte.append(self._wertefeld())
            form.addRow("", self.werte[-1])
        self.abstand = self._wertefeld()
        schrift = self.abstand.font()
        schrift.setBold(True)
        self.abstand.setFont(schrift)
        anordnung.addWidget(self.abstand)
        self.hinweis = Umbruchtext()
        self.hinweis.setMinimumHeight(3 * self.hinweis.fontMetrics().lineSpacing())
        anordnung.addWidget(self.hinweis)
        knoepfe = QtWidgets.QDialogButtonBox()
        zu = knoepfe.addButton(
            uebersetze("Schließen"), QtWidgets.QDialogButtonBox.ButtonRole.RejectRole
        )
        zu.setAutoDefault(False)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)
        self._zeige()

    @staticmethod
    def _wertefeld() -> QtWidgets.QLabel:
        """Platz für zwei Zeilen von Anfang an, damit das Fenster beim Messen nicht springt."""
        feld = QtWidgets.QLabel()
        feld.setMinimumHeight(2 * feld.fontMetrics().lineSpacing())
        feld.setAlignment(QtCore.Qt.AlignmentFlag.AlignTop | QtCore.Qt.AlignmentFlag.AlignLeft)
        feld.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        return feld

    def merkmale(self) -> list[Messung]:
        """Was gewählt ist, in der Reihenfolge der Felder."""
        return [m for m in self._wahl if m is not None]

    def paar(self) -> Messung | None:
        """Der Abstand, sobald beide Felder belegt sind."""
        a, b = self._wahl
        return None if a is None or b is None else messe_zwischen(a, b, laenge=self._laenge)

    def nimm(self, messung: Messung | None, grund: str = "") -> None:
        """Ein Klick im Bild: das Merkmal, oder `None` mit dem Grund, warum es nicht geht."""
        if messung is None:
            self._sage(grund, warnung=True)
            return
        self._wahl[self._wartet] = messung
        self._wartet = 1
        self._geaendert()

    def leere(self) -> None:
        """A und B aufheben: ein Klick daneben, oder das Bild zeigt jetzt etwas anderes."""
        self._wahl, self._wartet = [None, None], 0
        self._geaendert()

    def _warte_auf(self, nummer: int) -> None:
        self._wartet = nummer
        self._zeige()

    def _geaendert(self) -> None:
        self._zeige()
        if self._bei_aenderung is not None:
            self._bei_aenderung()

    def _zeige(self) -> None:
        for nummer, messung in enumerate(self._wahl):
            knopf = self.auswahlknoepfe[nummer]
            knopf.setText(
                uebersetze("Auswählen")
                if messung is None
                else f"✓ {uebersetze(NAMEN[messung.art])}"
            )
            knopf.setChecked(nummer == self._wartet)
            self.werte[nummer].setText(_in_worten(messung))
        paar = self.paar()
        self.abstand.setText(_in_worten(paar))
        if self._wartet == 0:
            self._sage(ERSTE)
        elif paar is None:
            self._sage(ZWEITE)
        else:
            self._sage(FERTIG)

    def _sage(self, text: str, warnung: bool = False) -> None:
        self.hinweis.setText(uebersetze(text))
        self.hinweis.setProperty("rolle", "warnung" if warnung else "hinweis")
        self.hinweis.style().unpolish(self.hinweis)
        self.hinweis.style().polish(self.hinweis)
