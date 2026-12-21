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

import numpy as np
from PySide6 import QtWidgets

from voxwerk.config.lesen import FliehkraftAngabe, SchwerkraftAngabe
from voxwerk.ui import einheiten as eh
from voxwerk.ui.lasten import Zeile
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.sprache import uebersetze

ACHSEN = ("x", "y", "z")
NORMFALL_M_S2 = 9.80665
"""Normfallbeschleunigung (DIN 1305); wie `fem.lasten.ERDBESCHLEUNIGUNG_M_S2`."""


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
                "wird, sinkt die Gewichtskraft. Die Richtung steht in CAD-Koordinaten."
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
        klein, gross = (min(lastfaelle), max(lastfaelle)) if lastfaelle else (1, 1)
        self._lastfall.setRange(klein, gross)
        self._lastfall.setValue(klein if schwerkraft is None else int(schwerkraft.lastfall))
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


class FliehkraftDialog(QtWidgets.QDialog):
    """Die Fliehkraft als Last: Lastfall, Drehachse (Punkt, Richtung) und Drehzahl."""

    def __init__(
        self,
        fliehkraft: FliehkraftAngabe | None,
        lastfaelle: tuple[int, ...],
        eltern=None,
        einheiten: eh.Einheitenwahl = eh.METRISCH,
        einschalten: bool = False,
        achsen: list[tuple[str, np.ndarray, np.ndarray]] | None = None,
    ) -> None:
        super().__init__(eltern)
        self.setWindowTitle(uebersetze("Fliehkraft"))
        anordnung = QtWidgets.QVBoxLayout(self)
        hinweis = QtWidgets.QLabel(
            uebersetze(
                "Der Körper dreht sich um die Achse. Die Fliehkraft hängt von Drehzahl, Abstand "
                "zur Drehachse und Materialverteilung im Entwurf ab. Punkt und Richtung der Achse "
                "stehen in CAD-Koordinaten."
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
        form.addRow(uebersetze("Drehachse"), self._achswahl)

        punkt = (
            (0.0, 0.0, 0.0)
            if fliehkraft is None
            else tuple(float(x) for x in fliehkraft.achse_punkt_mm)
        )
        self._punkt: list[EinheitenFeld] = []
        for achse, wert in zip(ACHSEN, punkt, strict=True):
            feld = EinheitenFeld("laenge", einheiten.einheit("laenge"), 0.01, -1e6, 1e6)
            feld.setze_intern(wert)
            self._punkt.append(feld)
            form.addRow(f"{uebersetze('Punkt der Achse')} {achse}", feld)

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
            form.addRow(f"{uebersetze('Richtung der Achse')} {achse}", kasten)

        self._drehzahl = QtWidgets.QDoubleSpinBox()
        self._drehzahl.setRange(0.001, 1e9)
        self._drehzahl.setDecimals(3)
        self._drehzahl.setSuffix(uebersetze(" U/min"))
        self._drehzahl.setKeyboardTracking(False)
        self._drehzahl.setValue(1000.0 if fliehkraft is None else float(fliehkraft.drehzahl_U_min))
        form.addRow(uebersetze("Drehzahl"), self._drehzahl)
        anordnung.addLayout(form)
        _felder_folgen(self._an, [self._lastfall, *self._punkt, *self._richtung, self._drehzahl])
        self._achswahl.currentIndexChanged.connect(self._achse_gewaehlt)
        if fliehkraft is None and self._achsen:
            self._achswahl.setCurrentIndex(1)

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

    def _achse_gewaehlt(self, nummer: int) -> None:
        if nummer < 1:
            return
        _name, punkt, richtung = self._achsen[nummer - 1]
        for feld, wert in zip(self._punkt, punkt, strict=True):
            feld.setze_intern(float(wert))
        for kasten, wert in zip(self._richtung, richtung, strict=True):
            kasten.setValue(float(wert))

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
