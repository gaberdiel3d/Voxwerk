# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Zwei kleine Dialoge zum Lastendialog: Fernkraft mit Moment, und die Schwerkraft.

Beide sind Eingabemasken ohne eigene Entscheidung. Was eine Angabe taugt, prüft `ui/lasten.py`
(`uebernimm`, `mit_schwerkraft`), mit denselben Regeln wie der Leser der Konfiguration.

**Fernkraft** (`angriffspunkt_mm`): die Kraft wirkt an einem Punkt außerhalb der Auswahl; das
Programm rechnet das Moment (Angriffspunkt minus Schwerpunkt) mal Kraft dazu. **Moment**
(`moment_Nmm`): ein Moment, das zusätzlich wirkt. **Schwerkraft**: Eigengewicht als Last eines
Lastfalls.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from PySide6 import QtCore, QtWidgets

from voxwerk.config.lesen import (
    ALLE_LASTFAELLE,
    BeschleunigungAngabe,
    FliehkraftAngabe,
    SchwerkraftAngabe,
)
from voxwerk.core.frequenz import FREQUENZ_MAX_HZ, Frequenzbereich
from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.lasten import Zeile
from voxwerk.ui.qt.bausteine import Klappbereich, Umbruchtext, zeige_neben_bild
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.sprache import uebersetze

ACHSEN = ("x", "y", "z")
NORMFALL_M_S2 = 9.80665
"""Normfallbeschleunigung (DIN 1305); wie `fem.lasten.ERDBESCHLEUNIGUNG_M_S2`."""


ACHSE_ANKLICKEN = (
    "Etwas Rundes im Bild anklicken, das um die Drehachse liegt: Bohrung, runde Außenfläche, Kegel "
    "oder runde Kante."
)
ACHSE_NEU = "Das Feld anklicken, um die Drehachse neu auszuwählen."
NICHTS_RUNDES = (
    "Hier ist nichts Rundes. Die Drehachse geben eine Bohrung, eine runde Außenfläche, ein Kegel "
    "oder eine runde Kante."
)


class KraftDetailDialog(QtWidgets.QDialog):
    """Fernkraft (Angriffspunkt) und Moment einer Kraftzeile."""

    def __init__(
        self, zeile: Zeile, eltern=None, einheiten: eh.Einheitenwahl = eh.METRISCH
    ) -> None:
        super().__init__(eltern)
        self.setWindowTitle(f"{uebersetze('Fernkraft und Moment')}: {zeile.name}")
        anordnung = QtWidgets.QVBoxLayout(self)
        hinweis = QtWidgets.QLabel(
            uebersetze(
                "Fernkraft: Die Kraft wirkt am Angriffspunkt (CAD-Koordinaten). Das Programm "
                "rechnet das Moment des Hebelarms zur Auswahl dazu. Nur mit einer Kraft, nicht "
                "mit einem Druck."
            )
        )
        hinweis.setWordWrap(True)
        hinweis.setProperty("rolle", "hinweis")
        anordnung.addWidget(hinweis)

        self._fern = QtWidgets.QGroupBox(uebersetze("Fernkraft (Angriffspunkt)"))
        self._fern.setCheckable(True)
        self._fern.setChecked(zeile.angriffspunkt_mm is not None)
        form = QtWidgets.QFormLayout(self._fern)
        punkt = (
            np.zeros(3)
            if zeile.angriffspunkt_mm is None
            else np.asarray(zeile.angriffspunkt_mm, dtype=float)
        )
        self._punkt: list[EinheitenFeld] = []
        for achse, wert in zip(ACHSEN, punkt, strict=True):
            feld = EinheitenFeld("laenge", einheiten.einheit("laenge"), 0.01, -1e6, 1e6)
            feld.setze_intern(float(wert))
            self._punkt.append(feld)
            form.addRow(achse, feld)
        anordnung.addWidget(self._fern)

        gruppe = QtWidgets.QGroupBox(uebersetze("Zusätzliches Moment"))
        form2 = QtWidgets.QFormLayout(gruppe)
        moment = (
            np.asarray(zeile.quelle.moment_Nmm, dtype=float)
            if zeile.moment_Nmm is None
            else np.asarray(zeile.moment_Nmm, dtype=float)
        )
        self._moment: list[EinheitenFeld] = []
        for achse, wert in zip(ACHSEN, moment, strict=True):
            kasten = EinheitenFeld("moment", einheiten.einheit("moment"), 0.001, -1e9, 1e9)
            kasten.setze_intern(float(wert))
            self._moment.append(kasten)
            form2.addRow(achse, kasten)
        anordnung.addWidget(gruppe)

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    def ergebnis(self) -> tuple[np.ndarray | None, np.ndarray]:
        """(Angriffspunkt oder `None`, Moment) wie in der Maske."""
        punkt = (
            np.array([f.intern() for f in self._punkt], dtype=float)
            if self._fern.isChecked()
            else None
        )
        moment = np.array([k.intern() for k in self._moment], dtype=float)
        return punkt, moment


class SchwerkraftDialog(QtWidgets.QDialog):
    """Das Eigengewicht als Last: Lastfall, Richtung und Beschleunigung.

    `einschalten` setzt den Haken schon: Wer den Knopf der Leiste drückt, will die Last haben.
    """

    def __init__(
        self,
        schwerkraft: SchwerkraftAngabe | None,
        lastfaelle: tuple[int, ...],
        eltern=None,
        einschalten: bool = False,
    ) -> None:
        super().__init__(eltern)
        self.setWindowTitle(uebersetze("Schwerkraft"))
        anordnung = QtWidgets.QVBoxLayout(self)
        hinweis = QtWidgets.QLabel(
            uebersetze(
                "Das Eigengewicht folgt der Materialverteilung im Entwurf: Wo Material entfernt "
                "wird, sinkt die Gewichtskraft. Auf Punktmassen wirkt die Schwerkraft auch; ihr "
                "Gewicht bleibt gleich. Die Richtung steht in CAD-Koordinaten."
            )
        )
        hinweis.setWordWrap(True)
        hinweis.setProperty("rolle", "hinweis")
        anordnung.addWidget(hinweis)

        self._an = QtWidgets.QCheckBox(uebersetze("Eigengewicht berücksichtigen"))
        self._an.setChecked(schwerkraft is not None or einschalten)
        anordnung.addWidget(self._an)

        form = QtWidgets.QFormLayout()
        self._lastfall = QtWidgets.QSpinBox()
        # Null heißt „alle“ und ist der Vorschlag (Nutzer, 21.12.2026).
        self._lastfall.setRange(ALLE_LASTFAELLE, max(lastfaelle, default=1))
        self._lastfall.setSpecialValueText(uebersetze("alle"))
        self._lastfall.setValue(
            ALLE_LASTFAELLE if schwerkraft is None else int(schwerkraft.lastfall)
        )
        form.addRow(uebersetze("Lastfall"), self._lastfall)

        richtung = (
            (0.0, 0.0, -1.0)
            if schwerkraft is None
            else tuple(float(x) for x in schwerkraft.richtung)
        )
        self._richtung: list[QtWidgets.QDoubleSpinBox] = []
        for achse, wert in zip(ACHSEN, richtung, strict=True):
            kasten = QtWidgets.QDoubleSpinBox()
            kasten.setRange(-1e6, 1e6)
            kasten.setDecimals(4)
            kasten.setKeyboardTracking(False)
            kasten.setValue(wert)
            self._richtung.append(kasten)
            form.addRow(f"{uebersetze('Richtung')} {achse}", kasten)

        self._g = QtWidgets.QDoubleSpinBox()
        self._g.setRange(0.001, 1e6)
        self._g.setDecimals(5)
        self._g.setSuffix(" m/s²")
        self._g.setKeyboardTracking(False)
        self._g.setValue(
            NORMFALL_M_S2 if schwerkraft is None else float(schwerkraft.beschleunigung_m_s2)
        )
        form.addRow(uebersetze("Beschleunigung"), self._g)
        anordnung.addLayout(form)
        _felder_folgen(self._an, [self._lastfall, *self._richtung, self._g])

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    def ergebnis(self) -> SchwerkraftAngabe | None:
        """Die Angabe der Maske; `None`, wenn die Schwerkraft ausgeschaltet ist.

        Die Richtung wird hier **nicht** geprüft: Eine Richtung null lehnt `mit_schwerkraft` mit
        einer Meldung ab, nicht der Dialog.
        """
        if not self._an.isChecked():
            return None
        richtung = np.array([k.value() for k in self._richtung], dtype=float)
        laenge = float(np.linalg.norm(richtung))
        return SchwerkraftAngabe(
            lastfall=int(self._lastfall.value()),
            richtung=richtung / laenge if laenge > 0.0 else richtung,
            beschleunigung_m_s2=float(self._g.value()),
        )


def _felder_folgen(haken: QtWidgets.QCheckBox, felder: list[QtWidgets.QWidget]) -> None:
    """Die Felder sind nur bedienbar, solange der Haken sitzt (Audit B30, 04.12.2026)."""

    def setzen(an: bool) -> None:
        for feld in felder:
            feld.setEnabled(an)

    haken.toggled.connect(setzen)
    setzen(haken.isChecked())


class BeschleunigungDialog(QtWidgets.QDialog):
    """Eine Beschleunigung: Name, Größe, Lastfall, Richtung und ob sie auch zurück wirkt.

    `lastfaelle` ist die höchste Nummer der übrigen Lasten; eins mehr legt einen neuen Lastfall an.
    """

    def __init__(
        self,
        angabe: BeschleunigungAngabe | None,
        lastfaelle: int,
        eltern=None,
        vorschlag: str = "Beschleunigung 1",
    ) -> None:
        super().__init__(eltern)
        self.setWindowTitle(
            uebersetze("Beschleunigung" if angabe is None else "Beschleunigung bearbeiten")
        )
        anordnung = QtWidgets.QVBoxLayout(self)
        hinweis = QtWidgets.QLabel(
            uebersetze(
                "Sie wirkt auf das Bauteil und auf alle Punktmassen. Die Richtung sagt, wohin die "
                "Massen gedrückt werden: Steigt eine Drohne nach oben, drücken sie nach unten."
            )
        )
        hinweis.setWordWrap(True)
        hinweis.setProperty("rolle", "hinweis")
        anordnung.addWidget(hinweis)
        form = QtWidgets.QFormLayout()

        self._name = QtWidgets.QLineEdit(vorschlag if angabe is None else angabe.name)
        form.addRow(uebersetze("Name"), self._name)

        # Ungerundet gemerkt; die Felder zeigen nur ihre Stellen.
        self._wert_g = 0.0 if angabe is None else float(angabe.wert_g)
        gegen = None if angabe is None else angabe.gegenanteil
        self._gegenanteil = 1.0 if gegen is None else float(gegen)
        self._einheit = QtWidgets.QComboBox()
        self._einheit.addItem("g", 1.0)
        self._einheit.addItem("m/s²", NORMFALL_M_S2)
        self._wert = self._zahlenfeld(
            uebersetze(
                "Wie stark beschleunigt wird. 1 g ist so viel wie die normale Schwerkraft. Die "
                "Schwerkraft selbst ist hier nicht enthalten; sie hat einen eigenen Knopf."
            )
        )
        form.addRow(uebersetze("Größe"), _nebeneinander(self._wert, self._einheit))

        self._lastfall = QtWidgets.QSpinBox()
        self._lastfall.setRange(1, max(lastfaelle + 1, 1 if angabe is None else angabe.lastfall))
        self._lastfall.setValue(max(lastfaelle, 1) if angabe is None else int(angabe.lastfall))
        self._lastfall.setToolTip(
            uebersetze(
                "Lasten mit derselben Nummer wirken gleichzeitig. Eine andere Nummer ist ein "
                "eigener Fall, zum Beispiel eine Kraft von der Seite; das Bauteil muss "
                "jeden Fall für sich aushalten."
            )
        )
        form.addRow(uebersetze("Lastfall"), self._lastfall)

        richtung = (0.0, 0.0, -1.0) if angabe is None else tuple(angabe.richtung)
        self._richtung: list[QtWidgets.QDoubleSpinBox] = []
        for achse, wert in zip(ACHSEN, richtung, strict=True):
            kasten = QtWidgets.QDoubleSpinBox()
            kasten.setRange(-1e6, 1e6)
            kasten.setDecimals(4)
            kasten.setKeyboardTracking(False)
            kasten.setValue(float(wert))
            kasten.setToolTip(uebersetze("Wohin die Massen gedrückt werden (CAD-Koordinaten)."))
            self._richtung.append(kasten)
            form.addRow(f"{uebersetze('Richtung')} {achse}", kasten)

        self._gegen = QtWidgets.QCheckBox(uebersetze("wirkt in beide Richtungen"))
        self._gegen.setToolTip(
            uebersetze(
                "Die umgekehrte Beschleunigung wird ein eigener Fall; das Bauteil muss beide "
                "aushalten. Die Schwerkraft wird dabei nicht umgekehrt."
            )
        )
        form.addRow("", self._gegen)
        self._gegenwert = self._zahlenfeld(
            uebersetze("Wie groß die Beschleunigung in Gegenrichtung ist.")
        )
        self._gegenprozent = QtWidgets.QDoubleSpinBox()
        self._gegenprozent.setRange(0.0, 1e6)
        self._gegenprozent.setDecimals(1)
        self._gegenprozent.setSuffix(" %")
        self._gegenprozent.setKeyboardTracking(False)
        zeile = _nebeneinander(self._gegenwert, self._gegenprozent)
        form.addRow(uebersetze("Gegenrichtung"), zeile)
        self._gegen.setChecked(gegen is not None)
        form.setRowVisible(zeile, gegen is not None)
        self._gegen.toggled.connect(lambda an: form.setRowVisible(zeile, an))
        anordnung.addLayout(form)

        self._zeige()
        self._einheit.currentIndexChanged.connect(self._zeige)
        self._wert.valueChanged.connect(self._wert_getippt)
        self._gegenwert.valueChanged.connect(self._gegenwert_getippt)
        self._gegenprozent.valueChanged.connect(self._gegenprozent_getippt)

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self._annehmen)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    @staticmethod
    def _zahlenfeld(hinweis: str) -> QtWidgets.QDoubleSpinBox:
        feld = QtWidgets.QDoubleSpinBox()
        feld.setRange(0.0, 1e7)
        feld.setDecimals(3)
        feld.setKeyboardTracking(False)
        feld.setToolTip(hinweis)
        return feld

    def _zeige(self, *_nummer) -> None:
        faktor = float(self._einheit.currentData())
        self._gegenwert.setEnabled(self._wert_g > 0.0)
        for feld, wert in (
            (self._wert, self._wert_g * faktor),
            (self._gegenwert, self._wert_g * self._gegenanteil * faktor),
            (self._gegenprozent, 100.0 * self._gegenanteil),
        ):
            feld.blockSignals(True)
            feld.setValue(wert)
            feld.blockSignals(False)

    def _wert_getippt(self, wert: float) -> None:
        self._wert_g = float(wert) / float(self._einheit.currentData())
        self._zeige()

    def _gegenwert_getippt(self, wert: float) -> None:
        if self._wert_g > 0.0:
            self._gegenanteil = float(wert) / float(self._einheit.currentData()) / self._wert_g
        self._zeige()

    def _gegenprozent_getippt(self, prozent: float) -> None:
        self._gegenanteil = float(prozent) / 100.0
        self._zeige()

    def _annehmen(self) -> None:
        """Was fehlt, wird gleich gesagt; der Dialog bleibt dabei offen."""
        fehler = None
        if not self._name.text().strip():
            fehler = "Die Beschleunigung braucht einen Namen."
        elif self._wert_g <= 0.0:
            fehler = "Die Beschleunigung muss größer als null sein."
        elif not any(k.value() for k in self._richtung):
            fehler = "Die Richtung der Beschleunigung darf nicht null sein."
        elif self._gegen.isChecked() and self._gegenanteil <= 0.0:
            fehler = "Die Größe in Gegenrichtung muss größer als null sein."
        if fehler is not None:
            QtWidgets.QMessageBox.warning(self, uebersetze("Beschleunigung"), uebersetze(fehler))
            return
        self.accept()

    def ergebnis(self) -> BeschleunigungAngabe:
        """Die Angabe der Maske; geprüft wird sie in `ui/lasten.mit_beschleunigung`."""
        return BeschleunigungAngabe(
            name=self._name.text().strip(),
            lastfall=int(self._lastfall.value()),
            richtung=np.array([k.value() for k in self._richtung], dtype=float),
            wert_g=self._wert_g,
            gegenanteil=self._gegenanteil if self._gegen.isChecked() else None,
        )


class FrequenzbereichDialog(QtWidgets.QDialog):
    """Ein Bereich, in dem das Bauteil nicht mitschwingen soll: Name, von, bis."""

    def __init__(
        self, angabe: Frequenzbereich | None, eltern=None, vorschlag: str = "Frequenzbereich 1"
    ) -> None:
        super().__init__(eltern)
        self.setWindowTitle(
            uebersetze("Frequenzbereich" if angabe is None else "Frequenzbereich bearbeiten")
        )
        anordnung = QtWidgets.QVBoxLayout(self)
        hinweis = QtWidgets.QLabel(
            uebersetze(
                "In diesem Bereich soll das Bauteil nicht mitschwingen, zum Beispiel weil ein "
                "Motor oder die Maschine, an der es hängt, dort rüttelt."
            )
        )
        hinweis.setWordWrap(True)
        hinweis.setProperty("rolle", "hinweis")
        anordnung.addWidget(hinweis)
        form = QtWidgets.QFormLayout()
        self._name = QtWidgets.QLineEdit(vorschlag if angabe is None else angabe.name)
        form.addRow(uebersetze("Name"), self._name)
        self._von = self._feld(
            0.0 if angabe is None else angabe.von_Hz,
            "Wo der Bereich anfängt. Mit 0 darf das Bauteil erst über dem Ende mitschwingen.",
        )
        form.addRow(uebersetze("Von"), self._von)
        self._bis = self._feld(
            0.0 if angabe is None else angabe.bis_Hz,
            "Wo der Bereich endet. Lass Abstand: Das Bauteil schwingt auch knapp neben seiner "
            "Resonanzfrequenz mit. Rüttelt ein Motor bis 120 Hz, trage hier etwa 150 Hz ein.",
        )
        form.addRow(uebersetze("Bis"), self._bis)
        self._drehzahl = QtWidgets.QLabel()
        self._drehzahl.setProperty("rolle", "hinweis")
        form.addRow("", self._drehzahl)
        anordnung.addLayout(form)
        for feld in (self._von, self._bis):
            feld.valueChanged.connect(self._zeige_drehzahl)
        self._zeige_drehzahl()

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self._annehmen)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    @staticmethod
    def _feld(wert: float, hinweis: str) -> QtWidgets.QDoubleSpinBox:
        feld = QtWidgets.QDoubleSpinBox()
        feld.setRange(0.0, FREQUENZ_MAX_HZ)
        feld.setDecimals(1)
        feld.setSuffix(" Hz")
        feld.setKeyboardTracking(False)
        feld.setValue(wert)
        feld.setToolTip(uebersetze(hinweis))
        return feld

    def _zeige_drehzahl(self, *_wert) -> None:
        von, bis = (zahlen.zahl(60.0 * f.value(), 0) for f in (self._von, self._bis))
        self._drehzahl.setText(uebersetze(f"Das sind {von} bis {bis} U/min."))

    def _annehmen(self) -> None:
        """Was fehlt, wird gleich gesagt; der Dialog bleibt dabei offen."""
        try:
            self.ergebnis()
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(
                self, uebersetze("Frequenzbereich"), uebersetze(str(fehler))
            )
            return
        self.accept()

    def ergebnis(self) -> Frequenzbereich:
        return Frequenzbereich(
            self._name.text().strip(), float(self._von.value()), float(self._bis.value())
        )


def _nebeneinander(*felder: QtWidgets.QWidget) -> QtWidgets.QWidget:
    zeile = QtWidgets.QWidget()
    reihe = QtWidgets.QHBoxLayout(zeile)
    reihe.setContentsMargins(0, 0, 0, 0)
    for feld in felder:
        reihe.addWidget(feld)
    return zeile


class FliehkraftDialog(QtWidgets.QDialog):
    """Die Fliehkraft als Last: Lastfall, Drehachse (Punkt, Richtung) und Drehzahl.

    Neben dem Bild (`bei_aenderung` angegeben) steht für die Drehachse ein Auswahlfeld wie bei der
    Drehsymmetrie: Es wartet auf einen Klick, den das Hauptfenster mit `nimm` weitergibt (Nutzer,
    01.01.2027). In der Lastentabelle gibt es kein Bild; dort wählt man eine markierte Bohrung oder
    tippt die Zahlen ein.

    Args:
        bei_aenderung: Wird nach jeder Änderung der Achse gerufen; das Bild zeigt dann `achse`.
        lege_hin: Rückt den Dialog neben das Bild.
    """

    def __init__(
        self,
        fliehkraft: FliehkraftAngabe | None,
        lastfaelle: tuple[int, ...],
        eltern=None,
        einheiten: eh.Einheitenwahl = eh.METRISCH,
        einschalten: bool = False,
        achsen: list[tuple[str, np.ndarray, np.ndarray]] | None = None,
        bei_aenderung: Callable[[], None] | None = None,
        lege_hin: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(eltern)
        self._bei_aenderung, self._lege_hin = bei_aenderung, lege_hin
        self.setWindowTitle(uebersetze("Fliehkraft"))
        anordnung = QtWidgets.QVBoxLayout(self)
        hinweis = QtWidgets.QLabel(
            uebersetze(
                "Der Körper dreht sich um die Achse. Die Fliehkraft hängt von Drehzahl, Abstand "
                "zur Drehachse und Materialverteilung im Entwurf ab."
            )
        )
        hinweis.setWordWrap(True)
        hinweis.setProperty("rolle", "hinweis")
        anordnung.addWidget(hinweis)

        self._an = QtWidgets.QCheckBox(uebersetze("Fliehkraft berücksichtigen"))
        self._an.setChecked(fliehkraft is not None or einschalten)
        anordnung.addWidget(self._an)

        form = QtWidgets.QFormLayout()
        self._lastfall = QtWidgets.QSpinBox()
        klein, gross = (min(lastfaelle), max(lastfaelle)) if lastfaelle else (1, 1)
        self._lastfall.setRange(klein, gross)
        self._lastfall.setValue(klein if fliehkraft is None else int(fliehkraft.lastfall))
        form.addRow(uebersetze("Lastfall"), self._lastfall)

        # **Die Achse aus einer markierten Bohrung** (21.12.2026): Punkt und Richtung musste man
        # sonst im CAD ablesen und abtippen.
        self._achsen = achsen or []
        self._achswahl = QtWidgets.QComboBox()
        self._achswahl.addItem(uebersetze("eigene Werte"))
        for name, _punkt, _richtung in self._achsen:
            self._achswahl.addItem(f"{uebersetze('Bohrung oder Welle')}: {name}")
        self._achswahl.setToolTip(
            uebersetze("Übernimmt die Achse einer Bohrung oder Welle, die schon markiert ist.")
        )
        self._achswahl.setEnabled(bool(self._achsen))
        # Was im Auswahlfeld steht; `None`: Es ist noch keine Achse gewählt.
        self._gewaehlt: str | None = None if fliehkraft is None else "festgelegt"
        self.achsknopf: QtWidgets.QToolButton | None = None
        self._achshinweis = Umbruchtext()
        if bei_aenderung is None:
            form.addRow(uebersetze("Drehachse"), self._achswahl)
        else:
            self.achsknopf = QtWidgets.QToolButton()
            self.achsknopf.setObjectName("menuepunkte")
            self.achsknopf.setCheckable(True)
            self.achsknopf.setMinimumWidth(170)
            self.achsknopf.setChecked(fliehkraft is None)
            self.achsknopf.setToolTip(uebersetze(ACHSE_ANKLICKEN))
            self.achsknopf.clicked.connect(self._zeige_achse)
            form.addRow(uebersetze("Drehachse"), self.achsknopf)
            form.addRow("", self._achshinweis)

        punkt = (
            (0.0, 0.0, 0.0)
            if fliehkraft is None
            else tuple(float(x) for x in fliehkraft.achse_punkt_mm)
        )
        # Neben dem Bild braucht man die Zahlen selten: Dort wird angeklickt.
        self._handfelder = Klappbereich("Achse in Zahlen (CAD)", offen=bei_aenderung is None)
        zahlenform = self._handfelder.innen
        self._punkt: list[EinheitenFeld] = []
        for achse, wert in zip(ACHSEN, punkt, strict=True):
            feld = EinheitenFeld("laenge", einheiten.einheit("laenge"), 0.01, -1e6, 1e6)
            feld.setze_intern(wert)
            self._punkt.append(feld)
            zahlenform.addRow(f"{uebersetze('Punkt der Achse')} {achse}", feld)

        richtung = (
            (0.0, 0.0, 1.0)
            if fliehkraft is None
            else tuple(float(x) for x in fliehkraft.achse_richtung)
        )
        self._richtung: list[QtWidgets.QDoubleSpinBox] = []
        for achse, wert in zip(ACHSEN, richtung, strict=True):
            kasten = QtWidgets.QDoubleSpinBox()
            kasten.setRange(-1e6, 1e6)
            kasten.setDecimals(4)
            kasten.setKeyboardTracking(False)
            kasten.setValue(wert)
            self._richtung.append(kasten)
            zahlenform.addRow(f"{uebersetze('Richtung der Achse')} {achse}", kasten)

        self._drehzahl = QtWidgets.QDoubleSpinBox()
        self._drehzahl.setRange(0.001, 1e9)
        self._drehzahl.setDecimals(3)
        self._drehzahl.setSuffix(uebersetze(" U/min"))
        self._drehzahl.setKeyboardTracking(False)
        self._drehzahl.setValue(1000.0 if fliehkraft is None else float(fliehkraft.drehzahl_U_min))
        form.addRow(uebersetze("Drehzahl"), self._drehzahl)
        anordnung.addLayout(form)
        anordnung.addWidget(self._handfelder)
        _felder_folgen(self._an, [self._lastfall, *self._punkt, *self._richtung, self._drehzahl])
        self._achswahl.currentIndexChanged.connect(self._achse_gewaehlt)
        self._ok: QtWidgets.QPushButton | None = None
        if fliehkraft is None and self._achsen:
            self._achswahl.setCurrentIndex(1)
        for feld in (*self._punkt, *self._richtung):
            feld.valueChanged.connect(self._von_hand)
        self._handfelder.umgeklappt.connect(lambda _offen: self.adjustSize())

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)
        self._ok = knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Ok)
        self._an.toggled.connect(self._zeige_achse)
        self._zeige_achse()

    def exec(self) -> int:
        """Neben dem Bild (`zeige_neben_bild`), in der Lastentabelle modal."""
        if self._bei_aenderung is None:
            return super().exec()
        return zeige_neben_bild(self, self._lege_hin, self._bei_aenderung)

    def _achse_gewaehlt(self, nummer: int) -> None:
        if nummer < 1:
            return
        name, punkt, richtung = self._achsen[nummer - 1]
        self._setze_achse(punkt, richtung, name)

    def _setze_achse(self, punkt: np.ndarray, richtung: np.ndarray, name: str) -> None:
        for feld, wert in zip(self._punkt, punkt, strict=True):
            with QtCore.QSignalBlocker(feld):
                feld.setze_intern(float(wert))
        for kasten, wert in zip(self._richtung, richtung, strict=True):
            with QtCore.QSignalBlocker(kasten):
                kasten.setValue(float(wert))
        self._gewaehlt = name

    def _von_hand(self, *_wert) -> None:
        """Eingetippte Zahlen gelten genauso."""
        self._gewaehlt = "eigene Werte"
        self._zeige_achse()

    # ----------------------------------------------------------------- #
    # Auswählen im Bild
    # ----------------------------------------------------------------- #

    def wartet(self) -> bool:
        """Ob ein Klick im Bild die Drehachse wählt."""
        return self.achsknopf is not None and self._an.isChecked() and self.achsknopf.isChecked()

    def nimm(self, name: str | None, punkt: np.ndarray, richtung: np.ndarray | None) -> None:
        """Ein Klick im Bild: was dort liegt, mit Mitte und Achse (CAD); ohne Achse eine Absage."""
        if not self.wartet() or self.achsknopf is None:
            return
        if name is None or richtung is None:
            self._sage(NICHTS_RUNDES, warnung=True)
            return
        # Für die Fliehkraft ist es gleich, wie herum die Achse zeigt; positiv liest es sich besser.
        vorn = np.sign(richtung[int(np.argmax(np.abs(richtung)))])
        self._setze_achse(punkt, vorn * richtung, name)
        self.achsknopf.setChecked(False)
        self._zeige_achse()

    def achse(self) -> tuple[np.ndarray, np.ndarray] | None:
        """Punkt und Richtung (CAD) zum Zeigen; `None`, solange keine gilt."""
        angabe = self.ergebnis()
        if angabe is None or self._gewaehlt is None or not np.any(angabe.achse_richtung):
            return None
        return angabe.achse_punkt_mm, angabe.achse_richtung

    def _sage(self, text: str, warnung: bool = False) -> None:
        self._achshinweis.setText(uebersetze(text))
        self._achshinweis.setProperty("rolle", "warnung" if warnung else "hinweis")
        self._achshinweis.style().unpolish(self._achshinweis)
        self._achshinweis.style().polish(self._achshinweis)
        self._achshinweis.updateGeometry()

    def _zeige_achse(self, *_an) -> None:
        if self.achsknopf is None or self._ok is None or self._bei_aenderung is None:
            return
        an = self._an.isChecked()
        self.achsknopf.setEnabled(an)
        self.achsknopf.setText(
            uebersetze("Auswählen") if self._gewaehlt is None else f"✓ {uebersetze(self._gewaehlt)}"
        )
        self._sage(ACHSE_ANKLICKEN if self.wartet() else ACHSE_NEU)
        # Ohne gewählte Achse gälte still eine durch den Nullpunkt.
        self._ok.setEnabled(not an or self._gewaehlt is not None)
        self._bei_aenderung()

    def ergebnis(self) -> FliehkraftAngabe | None:
        """Die Angabe der Maske; `None`, wenn die Fliehkraft ausgeschaltet ist.

        Die Richtung wird hier **nicht** geprüft: Eine Richtung null lehnt `mit_fliehkraft` mit
        einer Meldung ab, nicht der Dialog.
        """
        if not self._an.isChecked():
            return None
        richtung = np.array([k.value() for k in self._richtung], dtype=float)
        laenge = float(np.linalg.norm(richtung))
        return FliehkraftAngabe(
            lastfall=int(self._lastfall.value()),
            achse_punkt_mm=np.array([f.intern() for f in self._punkt], dtype=float),
            achse_richtung=richtung / laenge if laenge > 0.0 else richtung,
            drehzahl_U_min=float(self._drehzahl.value()),
        )
