# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die allgemeinen Einstellungen -- Sprache, Zahlenschreibweise und Einheiten.

Die Sprache stand bisher als eigenes Menü in der Leiste. Der Nutzer
wollte sie zusammen mit dem Dezimaltrennzeichen "in einer allgemeinen
Einstellung ..., wo auch die Sprache und andere zukünftige
Einstellungen sein werden, die allgemein sind" -- also ein Ort statt
eines Menüs je Schalter.

**Was hier hinein gehört und was nicht.** Allgemein heißt: Es gilt für
jedes Projekt und beschreibt kein Bauteil. Sprache,
Zahlenschreibweise und Einheiten sind das; Voxelgröße, Material und Lasten nicht --
die stehen in der Konfigurationsdatei. Gespeichert wird deshalb in der
Ablage von Qt, nicht in der Datei des Projekts.
"""

from __future__ import annotations

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.ui import darstellung as da
from voxwerk.ui import einheiten as eh
from voxwerk.ui import tastenkuerzel as tk
from voxwerk.ui import zahlen
from voxwerk.ui.sprache import NAMEN, SPRACHEN, sprache, uebersetze

EINHEIT_NAMEN: dict[str, str] = {
    "laenge": "Länge",
    "kraft": "Kraft",
    "spannung": "Spannung",
    "masse": "Masse",
}
"""Die Beschriftung der Auswahlfelder je Größe (Schlüssel im Katalog)."""


class EinstellungenDialog(QtWidgets.QDialog):
    """Sprache, Dezimaltrennzeichen und Einheiten.

    Der Dialog **ändert nichts von sich aus**; er gibt zurück, was
    gewählt wurde. Das Fenster stellt um und schreibt es in die Ablage
    -- so bleibt ein Abbruch folgenlos.
    """

    def __init__(
        self,
        eltern=None,
        einheiten: eh.Einheitenwahl = eh.METRISCH,
        kuerzel: dict[str, str] | None = None,
        maus: dict[str, str] | None = None,
        darstellung: da.Darstellung | None = None,
    ) -> None:
        super().__init__(eltern)
        self.setWindowTitle(uebersetze("Einstellungen"))

        anordnung = QtWidgets.QVBoxLayout(self)
        maske = QtWidgets.QFormLayout()

        self._sprache = QtWidgets.QComboBox()
        for code in SPRACHEN:
            self._sprache.addItem(NAMEN[code], code)
        self._sprache.setCurrentIndex(self._sprache.findData(sprache()))
        self._sprache.setToolTip(
            uebersetze(
                "Gilt für Oberfläche und Bericht. Die Meldungen der Rechnung bleiben deutsch."
            )
        )
        maske.addRow(uebersetze("Sprache"), self._sprache)

        self._trenner = QtWidgets.QComboBox()
        for wert in zahlen.TRENNER:
            self._trenner.addItem(uebersetze(zahlen.NAMEN[wert]), wert)
        self._trenner.setCurrentIndex(self._trenner.findData(zahlen.einstellung()))
        self._trenner.setToolTip(
            uebersetze(
                "In Deutschland trennt ein Komma die Nachkommastellen, im "
                "englischen Sprachraum ein Punkt. Wer das verwechselt, liegt um "
                "den Faktor tausend daneben."
            )
        )
        maske.addRow(uebersetze("Dezimaltrennzeichen"), self._trenner)

        # **Einheiten: nur Anzeige und Eingabe der Zahlenfelder.** Die
        # Konfigurationsdatei, der Bericht und die Konsole bleiben in
        # mm, N, MPa; gerechnet wird intern ebenso.
        self._einheiten: dict[str, QtWidgets.QComboBox] = {}
        for groesse, name in EINHEIT_NAMEN.items():
            auswahl = QtWidgets.QComboBox()
            for kurz in eh.namen(groesse):
                auswahl.addItem(kurz, kurz)
            auswahl.setCurrentIndex(auswahl.findData(getattr(einheiten, groesse)))
            auswahl.setToolTip(
                uebersetze(
                    "Wirkt nur auf Anzeige und Eingabe der Zahlenfelder. Die "
                    "Konfigurationsdatei, der Bericht und die Konsole bleiben in "
                    "mm, N und MPa."
                )
            )
            self._einheiten[groesse] = auswahl
            maske.addRow(uebersetze(name), auswahl)

        anordnung.addLayout(maske)
        anordnung.addWidget(self._baue_darstellung(darstellung or da.Darstellung()))
        anordnung.addWidget(self._baue_bedienung(kuerzel, maus))

        hinweis = QtWidgets.QLabel(
            uebersetze("Die Einstellungen gelten für jedes Projekt, nicht nur für dieses.")
        )
        hinweis.setWordWrap(True)
        hinweis.setProperty("rolle", "hinweis")
        anordnung.addWidget(hinweis)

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
        self._pruefe_kuerzel()

    def _baue_darstellung(self, wahl: da.Darstellung) -> QtWidgets.QGroupBox:
        """Durchsichtigkeit des Bauteils und Art der verdeckten Kanten in der 3D-Ansicht."""
        gruppe = QtWidgets.QGroupBox(uebersetze("Darstellung in der 3D-Ansicht"))
        maske = QtWidgets.QFormLayout(gruppe)

        # Der Nutzer denkt in Transparenz, die Ansicht rechnet mit Deckkraft (1 - Transparenz).
        self._transparenz = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self._transparenz.setRange(0, 100)
        self._transparenz_anzeige = QtWidgets.QLabel()
        self._transparenz_anzeige.setMinimumWidth(40)
        self._transparenz.valueChanged.connect(
            lambda wert: self._transparenz_anzeige.setText(f"{wert} %")
        )
        self._transparenz.setValue(round(100 * (1.0 - wahl.deckkraft)))
        self._transparenz_anzeige.setText(f"{self._transparenz.value()} %")
        tip = uebersetze(
            "Wie durchsichtig das Bauteil ist, sobald etwas darin liegt (Lager, Kraft, "
            "geschützter Bereich). 0 % ist massiv, 100 % ganz durchsichtig; je höher, desto "
            "besser sieht man hinein."
        )
        self._transparenz.setToolTip(tip)
        zeile = QtWidgets.QWidget()
        innen = QtWidgets.QHBoxLayout(zeile)
        innen.setContentsMargins(0, 0, 0, 0)
        innen.addWidget(self._transparenz, stretch=1)
        innen.addWidget(self._transparenz_anzeige)
        maske.addRow(uebersetze("Transparenz des Bauteils"), zeile)

        # Verdeckte Kanten: 100 % sind wie die sichtbaren, 0 % sind nicht mehr da.
        self._kanten_intensitaet = QtWidgets.QSlider(QtCore.Qt.Orientation.Horizontal)
        self._kanten_intensitaet.setRange(0, 100)
        self._intensitaet_anzeige = QtWidgets.QLabel()
        self._intensitaet_anzeige.setMinimumWidth(40)
        self._kanten_intensitaet.valueChanged.connect(
            lambda wert: self._intensitaet_anzeige.setText(f"{wert} %")
        )
        self._kanten_intensitaet.setValue(round(100 * wahl.kanten_intensitaet))
        self._intensitaet_anzeige.setText(f"{self._kanten_intensitaet.value()} %")
        self._kanten_intensitaet.setToolTip(
            uebersetze(
                "Kanten, die vom Betrachter weg zeigen, also hinten liegen. 100 % sind sie so "
                "kräftig wie die sichtbaren Kanten, 0 % sind sie nicht mehr zu sehen. Welche "
                "Kante hinten liegt, ist eine Näherung."
            )
        )
        zeile2 = QtWidgets.QWidget()
        innen2 = QtWidgets.QHBoxLayout(zeile2)
        innen2.setContentsMargins(0, 0, 0, 0)
        innen2.addWidget(self._kanten_intensitaet, stretch=1)
        innen2.addWidget(self._intensitaet_anzeige)
        maske.addRow(uebersetze("Intensität der verdeckten Kanten"), zeile2)

        self._gestrichelt = QtWidgets.QCheckBox(uebersetze("Verdeckte Kanten gestrichelt"))
        self._gestrichelt.setChecked(wahl.gestrichelt)
        maske.addRow("", self._gestrichelt)
        return gruppe

    def _baue_bedienung(
        self, kuerzel: dict[str, str] | None, maus: dict[str, str] | None
    ) -> QtWidgets.QGroupBox:
        """Tasten und Maus der 3D-Ansicht: je Aktion ein Feld, je Mausplatz eine Auswahl."""
        gruppe = QtWidgets.QGroupBox(uebersetze("Tasten und Maus in der 3D-Ansicht"))
        spalte = QtWidgets.QVBoxLayout(gruppe)
        maske = QtWidgets.QFormLayout()
        belegung = kuerzel if kuerzel is not None else tk.standardbelegung()
        self._kuerzelfelder: dict[str, QtWidgets.QKeySequenceEdit] = {}
        for aktion in tk.AKTIONEN:
            feld = QtWidgets.QKeySequenceEdit(QtGui.QKeySequence(belegung.get(aktion.kennung, "")))
            # Eine Taste oder eine Kombination (Strg+L), keine Abfolge hintereinander.
            feld.setMaximumSequenceLength(1)
            feld.setClearButtonEnabled(True)
            feld.setToolTip(
                uebersetze(
                    "Taste drücken, auch zwei zugleich (zum Beispiel Strg+L). "
                    "Leer lassen: keine Taste."
                )
            )
            feld.keySequenceChanged.connect(self._pruefe_kuerzel)
            self._kuerzelfelder[aktion.kennung] = feld
            maske.addRow(uebersetze(aktion.beschriftung), feld)

        mausbelegung = maus if maus is not None else tk.mausbelegung_standard()
        self._mausfelder: dict[str, QtWidgets.QComboBox] = {}
        for platz in tk.MAUSPLAETZE:
            auswahl = QtWidgets.QComboBox()
            for kennung in platz.erlaubt:
                auswahl.addItem(uebersetze(tk.MAUS_AKTIONEN[kennung]), kennung)
            auswahl.setCurrentIndex(max(0, auswahl.findData(mausbelegung.get(platz.kennung))))
            self._mausfelder[platz.kennung] = auswahl
            maske.addRow(uebersetze(platz.beschriftung), auswahl)
        spalte.addLayout(maske)

        self._kuerzelhinweis = QtWidgets.QLabel()
        self._kuerzelhinweis.setWordWrap(True)
        self._kuerzelhinweis.setProperty("rolle", "fehler")
        spalte.addWidget(self._kuerzelhinweis)

        zuruecksetzen = QtWidgets.QPushButton(uebersetze("Auf die Vorgaben zurücksetzen"))
        zuruecksetzen.clicked.connect(self._kuerzel_zuruecksetzen)
        spalte.addWidget(zuruecksetzen, alignment=QtCore.Qt.AlignmentFlag.AlignLeft)
        return gruppe

    def _pruefe_kuerzel(self, *_args) -> None:
        """Doppelt belegte Tasten melden und OK sperren (ein Abbruch bleibt möglich)."""
        try:
            tk.pruefe(self.gewaehlte_kuerzel())
            hinweis = ""
        except ValueError as fehler:
            hinweis = str(fehler)
        self._kuerzelhinweis.setText(hinweis)
        knoepfe = self.findChild(QtWidgets.QDialogButtonBox)
        if knoepfe is not None:
            knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setEnabled(not hinweis)

    def _kuerzel_zuruecksetzen(self) -> None:
        for kennung, taste in tk.standardbelegung().items():
            self._kuerzelfelder[kennung].setKeySequence(QtGui.QKeySequence(taste))
        for kennung, aktion in tk.mausbelegung_standard().items():
            feld = self._mausfelder[kennung]
            feld.setCurrentIndex(feld.findData(aktion))

    def gewaehlte_kuerzel(self) -> dict[str, str]:
        """Aktion -> Taste im Qt-Textformat (portabel, also unabhängig von der Sprache)."""
        return {
            k: f.keySequence().toString(QtGui.QKeySequence.SequenceFormat.PortableText)
            for k, f in self._kuerzelfelder.items()
        }

    def gewaehlte_maus(self) -> dict[str, str]:
        return {k: str(f.currentData()) for k, f in self._mausfelder.items()}

    def gewaehlte_darstellung(self) -> da.Darstellung:
        return da.Darstellung(
            deckkraft=round(1.0 - self._transparenz.value() / 100.0, 4),
            kanten_intensitaet=round(self._kanten_intensitaet.value() / 100.0, 4),
            gestrichelt=self._gestrichelt.isChecked(),
        )

    def gewaehlte_sprache(self) -> str:
        return str(self._sprache.currentData())

    def gewaehltes_trennzeichen(self) -> str:
        return str(self._trenner.currentData())

    def gewaehlte_einheiten(self) -> eh.Einheitenwahl:
        return eh.Einheitenwahl(
            **{g: str(feld.currentData()) for g, feld in self._einheiten.items()}
        )
