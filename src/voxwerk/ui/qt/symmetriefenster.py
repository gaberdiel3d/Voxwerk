# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Fenster zu einer Symmetrie, während im Bild ausgewählt wird (Nutzer, 31.12.2026).

Wie in CAD-Programmen steht je nötiger Auswahl ein Feld da. Das umrandete Feld wartet auf einen
Klick im Bild; ein Druck auf ein Feld macht es zum wartenden, so lässt sich jede Auswahl einzeln
ersetzen. Sind alle Felder belegt, zeigt das Bild die Symmetrie, und OK wird frei.

Das Fenster sperrt nichts: Der Klick ins Bild geht ans Hauptfenster, das ihn hierher weitergibt
(`nimm`). Alle Punkte und Richtungen sind CAD-Koordinaten.
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass, replace

import numpy as np
from PySide6 import QtCore, QtWidgets

from voxwerk.config.lesen import DrehsymmetrieAngabe, SymmetrieAngabe
from voxwerk.core.problem import TEILUNGEN_MAX
from voxwerk.geometry_in.symmetrieebene import ebene_durch_linie, mittelebene, senkrechte_ebene
from voxwerk.ui import zahlen
from voxwerk.ui.sprache import uebersetze

DREH = "symmetrie.dreh"

AUSWAHLFELDER: dict[str, tuple[str, tuple[tuple[str, str], tuple[str, str]]]] = {
    "symmetrie.mitte": (
        "Symmetrieebene in der Mitte",
        (
            ("Erste Fläche", "Erste Fläche im Bild anklicken."),
            ("Zweite Fläche", "Zweite Fläche anklicken. Sie muss parallel zur ersten sein."),
        ),
    ),
    "symmetrie.senkrecht": (
        "Symmetrieebene senkrecht zur Linie",
        (
            ("Erster Punkt", "Ersten Punkt auf dem Bauteil anklicken."),
            ("Zweiter Punkt", "Zweiten Punkt auf dem Bauteil anklicken."),
        ),
    ),
    "symmetrie.linie": (
        "Symmetrieebene durch Linie",
        (
            ("Erster Punkt", "Ersten Punkt auf dem Bauteil anklicken."),
            ("Zweiter Punkt", "Zweiten Punkt auf dem Bauteil anklicken."),
        ),
    ),
    DREH: (
        "Drehsymmetrie",
        (
            (
                "Drehachse",
                "Etwas Rundes anklicken, das um die Mitte liegt: Bohrung, runde Außenfläche, Kegel "
                "oder runde Kante.",
            ),
            (
                "0°-Punkt",
                "Hier beginnt die Teilung: Bohrung, Kante, Ecke oder Fläche neben der Achse "
                "anklicken. Es zählt ihre Mitte.",
            ),
        ),
    ),
}
"""Je Markierart der Titel und die Auswahlfelder: Name und was zu tun ist, solange es wartet."""


AUF_DER_ACHSE_MM = 0.2
"""Näher an der Drehachse gibt eine Mitte keine Richtung an; im Netz liegt sie nie genau darauf.
[A]"""


@dataclass(frozen=True)
class Klick:
    """Ein Klick auf das Bauteil: Punkt, Flächennormale und, bei der Drehsymmetrie, was dort liegt
    (`ui/bezug.py`): sein Name, seine Mitte und bei etwas Rundem die Achse."""

    punkt_mm: np.ndarray
    normale: np.ndarray
    mitte_mm: np.ndarray | None = None
    achse: np.ndarray | None = None
    name: str = "Punkt"


@dataclass(frozen=True)
class _Wahl:
    text: str
    klick: Klick


class Symmetriefenster(QtWidgets.QDialog):
    """Zwei Auswahlfelder, darunter die Werte der gewählten Symmetrieart, OK und Abbrechen.

    Args:
        art: Schlüssel aus `AUSWAHLFELDER`.
        eltern: Das Hauptfenster.
        bei_aenderung: Wird nach jeder Änderung gerufen; das Bild zeigt dann `ergebnis`.
        name: Namensvorschlag einer Symmetrieebene.
        belegt: Namen, die es schon gibt.
        dreh: Die vorhandene Drehsymmetrie; ihre Achse und ihr 0°-Punkt sind dann schon gewählt.
    """

    def __init__(
        self,
        art: str,
        eltern: QtWidgets.QWidget | None = None,
        bei_aenderung: Callable[[], None] | None = None,
        name: str = "symmetrie1",
        belegt: Collection[str] = (),
        dreh: DrehsymmetrieAngabe | None = None,
    ) -> None:
        super().__init__(eltern)
        self.art = art
        self.ergebnis: SymmetrieAngabe | DrehsymmetrieAngabe | None = None
        """Was gerade eingestellt ist; `None`, solange etwas fehlt oder nicht zusammenpasst."""
        self._bei_aenderung = bei_aenderung
        self._belegt = set(belegt)
        titel, self._felder = AUSWAHLFELDER[art]
        self._wahl: list[_Wahl | None] = [None, None]
        self._wartet: int | None = 0
        self.setModal(False)
        self.setWindowTitle(uebersetze(titel))
        anordnung = QtWidgets.QVBoxLayout(self)
        self._form = QtWidgets.QFormLayout()
        anordnung.addLayout(self._form)
        self.auswahlknoepfe: list[QtWidgets.QToolButton] = []
        for nummer, (feld, hinweis) in enumerate(self._felder):
            knopf = QtWidgets.QToolButton()
            knopf.setObjectName("menuepunkte")
            knopf.setCheckable(True)
            knopf.setMinimumWidth(170)
            knopf.setToolTip(uebersetze(hinweis))
            knopf.clicked.connect(lambda _an, n=nummer: self._warte_auf(n))
            self.auswahlknoepfe.append(knopf)
            self._form.addRow(uebersetze(feld), knopf)
        if art == DREH:
            self._baue_drehfelder(dreh)
        else:
            self._baue_ebenenfelder(name)
        self._hinweis = QtWidgets.QLabel()
        self._hinweis.setWordWrap(True)
        self._hinweis.setMinimumHeight(3 * self._hinweis.fontMetrics().lineSpacing())
        anordnung.addWidget(self._hinweis)

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        self._ok = knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)
        if dreh is not None:
            vorhanden = uebersetze("festgelegt")
            achse, null = dreh.achse_punkt_mm, dreh.nullpunkt_mm
            richtung = dreh.achse_richtung
            self._wahl = [
                _Wahl(vorhanden, Klick(achse, richtung, achse, richtung)),
                _Wahl(vorhanden, Klick(null, richtung)),
            ]
            self._wartet = None
        self._rechne()

    # ------------------------------------------------------------------ #
    # Felder je Art
    # ------------------------------------------------------------------ #

    def _baue_ebenenfelder(self, name: str) -> None:
        self._winkel: QtWidgets.QDoubleSpinBox | None = None
        if self.art == "symmetrie.linie":
            self._winkel = self._winkelfeld(
                -360.0,
                "Drehwinkel um die Linie in Grad. Bei 0 enthält die Ebene zusätzlich "
                "die Hochrichtung z des CAD; 90 steht quer dazu.",
            )
            self._winkel.valueChanged.connect(self._rechne)
            self._form.addRow(uebersetze("Winkel"), self._winkel)
        self._name = QtWidgets.QLineEdit(name)
        self._name.textChanged.connect(self._rechne)
        self._form.addRow(uebersetze("Name"), self._name)

    def _baue_drehfelder(self, dreh: DrehsymmetrieAngabe | None) -> None:
        self._anzahl = QtWidgets.QSpinBox()
        self._anzahl.setRange(2, TEILUNGEN_MAX)
        self._anzahl.setValue(2 if dreh is None else dreh.anzahl)
        self._anzahl.setToolTip(
            uebersetze(
                "In so viele gleiche Abschnitte wird geteilt. Am besten so oft, wie sich die "
                "Bohrungen im Bauteil wiederholen."
            )
        )
        self._anzahl.valueChanged.connect(self._rechne)
        self._abschnitt = QtWidgets.QLabel()
        zeile = QtWidgets.QHBoxLayout()
        zeile.addWidget(self._anzahl)
        zeile.addWidget(self._abschnitt)
        self._form.addRow(uebersetze("Anzahl Teilungen"), zeile)
        self._winkel = self._winkelfeld(
            0.0,
            "Hier beginnt die Teilung. Der Wert kommt vom angeklickten 0°-Punkt; gemessen "
            "wird um die Drehachse, von der Achse x des CAD an.",
        )
        self._winkel.setWrapping(True)
        self._winkel.valueChanged.connect(self._winkel_geaendert)
        self._form.addRow(uebersetze("0° liegt bei"), self._winkel)
        self._gespiegelt = QtWidgets.QCheckBox(uebersetze("Jeder Abschnitt in sich gespiegelt"))
        self._gespiegelt.setChecked(dreh is not None and dreh.gespiegelt)
        self._gespiegelt.setToolTip(
            uebersetze(
                "Die linke und die rechte Hälfte jedes Abschnitts werden gleich. Die erste "
                "Spiegellinie liegt bei 0°."
            )
        )
        self._gespiegelt.toggled.connect(self._rechne)
        self._form.addRow(self._gespiegelt)

    @staticmethod
    def _winkelfeld(kleinster: float, hinweis: str) -> QtWidgets.QDoubleSpinBox:
        feld = QtWidgets.QDoubleSpinBox()
        feld.setRange(kleinster, 360.0)
        feld.setDecimals(2)
        feld.setSuffix("°")
        feld.setKeyboardTracking(False)
        feld.setToolTip(uebersetze(hinweis))
        return feld

    # ------------------------------------------------------------------ #
    # Auswählen
    # ------------------------------------------------------------------ #

    def nimm(self, klick: Klick) -> None:
        """Ein Klick im Bild belegt das wartende Feld; danach wartet das nächste leere."""
        if self._wartet is None:
            return
        if self.wartet_auf_achse() and klick.achse is None:
            self._sage(
                "Hier ist nichts Rundes. Die Drehachse geben eine Bohrung, eine runde Außenfläche, "
                "ein Kegel oder eine runde Kante."
            )
            return
        text = "Fläche" if self.art == "symmetrie.mitte" else klick.name
        self._wahl[self._wartet] = _Wahl(uebersetze(text), klick)
        self._wartet = next((i for i, w in enumerate(self._wahl) if w is None), None)
        self._rechne()

    def wartet_auf_achse(self) -> bool:
        return self.art == DREH and self._wartet == 0

    def wartet(self) -> bool:
        """Ob ein Klick im Bild gerade etwas auswählt."""
        return self._wartet is not None

    def _warte_auf(self, nummer: int) -> None:
        self._wartet = nummer
        self._zeige_felder()
        self._sage(self._felder[nummer][1], warnung=False)

    def beschriftung(self) -> list[tuple[np.ndarray, str]]:
        """Wo im Bild steht, was schon gewählt ist; leer, sobald die Symmetrie selbst da ist."""
        if self.ergebnis is not None:
            return []
        return [
            (w.klick.punkt_mm if w.klick.mitte_mm is None else w.klick.mitte_mm, uebersetze(name))
            for w, (name, _hinweis) in zip(self._wahl, self._felder, strict=True)
            if w is not None
        ]

    # ------------------------------------------------------------------ #
    # Rechnen
    # ------------------------------------------------------------------ #

    def _rechne(self, *_wert) -> None:
        self.ergebnis = None
        warnung = None
        if self.art == DREH:
            grad = zahlen.kurz(360.0 / self._anzahl.value())
            self._abschnitt.setText(uebersetze(f"je Abschnitt {grad}°"))
            self._winkel.setEnabled(all(self._wahl))
        if all(self._wahl):
            try:
                self.ergebnis = self._dreh() if self.art == DREH else self._ebene()
            except ValueError as fehler:
                warnung = str(fehler)
        self._zeige_felder()
        if warnung is not None:
            self._sage(warnung)
        elif self._wartet is not None:
            self._sage(self._felder[self._wartet][1], warnung=False)
        else:
            self._sage("Mit OK übernehmen. Ein Feld anklicken, um neu auszuwählen.", warnung=False)
        if self._bei_aenderung is not None:
            self._bei_aenderung()

    def _ebene(self) -> SymmetrieAngabe:
        a, b = (w.klick for w in self._wahl if w is not None)
        if self.art == "symmetrie.mitte":
            punkt, normale = mittelebene(a.punkt_mm, a.normale, b.punkt_mm, b.normale)
        elif self.art == "symmetrie.senkrecht":
            punkt, normale = senkrechte_ebene(a.punkt_mm, b.punkt_mm)
        else:
            assert self._winkel is not None
            punkt, normale = ebene_durch_linie(a.punkt_mm, b.punkt_mm, self._winkel.value())
        name = self._name.text().strip()
        if not name:
            raise ValueError("Die Symmetrieebene braucht einen Namen.")
        if name in self._belegt:
            raise ValueError("Diesen Namen gibt es schon. Wähle einen anderen.")
        return SymmetrieAngabe(name, punkt, normale)

    def _dreh(self) -> DrehsymmetrieAngabe:
        achse, null = (w.klick for w in self._wahl if w is not None)
        # Es zählt die Mitte des Angeklickten. Liegt sie auf der Drehachse (Oberseite, Außenrand,
        # dieselbe Bohrung noch einmal), gibt nur der angeklickte Punkt eine Richtung an.
        punkt = null.punkt_mm
        if null.mitte_mm is not None:
            weg = null.mitte_mm - achse.mitte_mm
            weg = weg - (weg @ achse.achse) * achse.achse / float(achse.achse @ achse.achse)
            if float(np.linalg.norm(weg)) > AUF_DER_ACHSE_MM:
                punkt = null.mitte_mm
            else:
                self._wahl[1] = _Wahl(uebersetze("Punkt"), Klick(punkt, null.normale))
        angabe = DrehsymmetrieAngabe(
            achse_punkt_mm=achse.mitte_mm,
            achse_richtung=achse.achse,
            nullpunkt_mm=punkt,
            anzahl=self._anzahl.value(),
            gespiegelt=self._gespiegelt.isChecked(),
        )
        with QtCore.QSignalBlocker(self._winkel):
            self._winkel.setValue(angabe.winkel_grad)
        return angabe

    def _winkel_geaendert(self, grad: float) -> None:
        """Der 0°-Punkt dreht sich um die Achse mit; sonst bliebe er genau, wo er angeklickt war."""
        null = self._wahl[1]
        if isinstance(self.ergebnis, DrehsymmetrieAngabe) and null is not None:
            punkt = self.ergebnis.mit_winkel(grad).nullpunkt_mm
            self._wahl[1] = replace(null, klick=Klick(punkt, null.klick.normale))
            self._rechne()

    def _zeige_felder(self) -> None:
        for nummer, (knopf, wahl) in enumerate(zip(self.auswahlknoepfe, self._wahl, strict=True)):
            knopf.setText(uebersetze("Auswählen") if wahl is None else f"✓ {wahl.text}")
            knopf.setChecked(nummer == self._wartet)
        self._ok.setEnabled(self.ergebnis is not None)

    def _sage(self, text: str, warnung: bool = True) -> None:
        self._hinweis.setText(uebersetze(text))
        self._hinweis.setProperty("rolle", "warnung" if warnung else "hinweis")
        self._hinweis.style().unpolish(self._hinweis)
        self._hinweis.style().polish(self._hinweis)
