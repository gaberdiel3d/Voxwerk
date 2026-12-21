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

from collections.abc import Callable

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.ui import darstellung as da
from voxwerk.ui import einheiten as eh
from voxwerk.ui import tastenkuerzel as tk
from voxwerk.ui import zahlen
from voxwerk.ui.qt.uebersetzen import Uebersetzer
from voxwerk.ui.sprache import NAMEN, SPRACHEN, setze_sprache, sprache, uebersetze

EINHEIT_NAMEN: dict[str, str] = {
    "laenge": "Länge",
    "kraft": "Kraft",
    "spannung": "Spannung",
    "moment": "Moment",
    "masse": "Masse",
}
"""Die Beschriftung der Auswahlfelder je Größe (Schlüssel im Katalog)."""


class EinstellungenDialog(QtWidgets.QDialog):
    """Sprache, Dezimaltrennzeichen und Einheiten.

    Vorschau und Übernehmen laufen über Rückrufe des Hauptfensters.
    Dieses merkt die zuletzt bestätigten Werte und verwirft bei Abbruch
    ausschließlich die danach vorgenommenen Vorschauänderungen.
    """

    def __init__(
        self,
        eltern=None,
        einheiten: eh.Einheitenwahl = eh.METRISCH,
        kuerzel: dict[str, str] | None = None,
        maus: dict[str, str] | None = None,
        darstellung: da.Darstellung | None = None,
        bei_uebernehmen: Callable[[], None] | None = None,
        bei_vorschau: Callable[[da.Darstellung], None] | None = None,
        reservierte_kuerzel: dict[str, str] | None = None,
    ) -> None:
        super().__init__(eltern)
        vorher = sprache()
        setze_sprache("de")
        try:
            self.setWindowTitle(uebersetze("Einstellungen"))

            anordnung = QtWidgets.QVBoxLayout(self)
            self._bei_uebernehmen = bei_uebernehmen
            self._reservierte_kuerzel = reservierte_kuerzel or {}
            zeile = QtWidgets.QHBoxLayout()
            self.navigation = QtWidgets.QListWidget()
            self.navigation.setFixedWidth(160)
            self.seiten = QtWidgets.QStackedWidget()
            zeile.addWidget(self.navigation)
            zeile.addWidget(self.seiten, 1)
            anordnung.addLayout(zeile, 1)
            allgemein = QtWidgets.QWidget()
            maske = QtWidgets.QFormLayout(allgemein)
            maske.setRowWrapPolicy(QtWidgets.QFormLayout.RowWrapPolicy.WrapLongRows)

            self._sprache = QtWidgets.QComboBox()
            for code in SPRACHEN:
                self._sprache.addItem(NAMEN[code], code)
            self._sprache.setCurrentIndex(self._sprache.findData(vorher))
            self._sprache.setToolTip(
                uebersetze("Gilt für Oberfläche, Berichte und Meldungen der Rechnung.")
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

            self._zahlenbeispiel = QtWidgets.QLabel()
            self._zahlenbeispiel.setWordWrap(True)
            self._zahlenbeispiel.setProperty("rolle", "hinweis")
            maske.addRow(uebersetze("Zahlenbeispiel"), self._zahlenbeispiel)
            self._sprache.currentIndexChanged.connect(self._beispiel_aktualisieren)
            self._trenner.currentIndexChanged.connect(self._beispiel_aktualisieren)
            for feld in self._einheiten.values():
                feld.currentIndexChanged.connect(self._beispiel_aktualisieren)
            self._beispiel_aktualisieren()
            for titel, seite in (
                ("Allgemein", allgemein),
                ("Darstellung", self._baue_darstellung(darstellung or da.Darstellung())),
                ("Bedienung", self._baue_bedienung(kuerzel, maus)),
            ):
                self.navigation.addItem(uebersetze(titel))
                rolle = QtWidgets.QScrollArea()
                rolle.setWidgetResizable(True)
                rolle.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
                rolle.setWidget(seite)
                self.seiten.addWidget(rolle)
            self.navigation.currentRowChanged.connect(self.seiten.setCurrentIndex)
            self.navigation.setCurrentRow(0)
            standard = QtWidgets.QPushButton(uebersetze("Seite auf Standardwerte zurücksetzen"))
            standard.clicked.connect(self._seite_zuruecksetzen)
            anordnung.addWidget(standard, alignment=QtCore.Qt.AlignmentFlag.AlignLeft)
            if bei_vorschau is not None:
                self._transparenz.valueChanged.connect(
                    lambda _: bei_vorschau(self.gewaehlte_darstellung())
                )
                self._kanten_intensitaet.valueChanged.connect(
                    lambda _: bei_vorschau(self.gewaehlte_darstellung())
                )
                self._gestrichelt.toggled.connect(
                    lambda _: bei_vorschau(self.gewaehlte_darstellung())
                )

            hinweis = QtWidgets.QLabel(
                uebersetze("Die Einstellungen gelten für jedes Projekt, nicht nur für dieses.")
            )
            hinweis.setWordWrap(True)
            hinweis.setProperty("rolle", "hinweis")
            anordnung.addWidget(hinweis)

            knoepfe = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.StandardButton.Ok
                | QtWidgets.QDialogButtonBox.StandardButton.Cancel
                | QtWidgets.QDialogButtonBox.StandardButton.Apply
            )
            knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
                uebersetze("Abbrechen")
            )
            knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Apply).setText(
                uebersetze("Übernehmen")
            )
            knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Apply).clicked.connect(
                self._uebernehmen
            )
            knoepfe.accepted.connect(self.accept)
            knoepfe.rejected.connect(self.reject)
            anordnung.addWidget(knoepfe)
            self._pruefe_kuerzel()
            self.resize(760, 580)

            self._uebersetzer = Uebersetzer(self)
        finally:
            setze_sprache(vorher)
        self._beschrifte()

    def _uebernehmen(self) -> None:
        if self._bei_uebernehmen is not None:
            self._bei_uebernehmen()
        self._beschrifte()

    def _beschrifte(self) -> None:
        self._uebersetzer.anwenden()
        for i, titel in enumerate(("Allgemein", "Darstellung", "Bedienung")):
            self.navigation.item(i).setText(uebersetze(titel))
        for i, wert in enumerate(zahlen.TRENNER):
            self._trenner.setItemText(i, uebersetze(zahlen.NAMEN[wert]))
        for feld in self._mausfelder.values():
            for i in range(feld.count()):
                feld.setItemText(i, uebersetze(tk.MAUS_AKTIONEN[feld.itemData(i)]))
        # Diese Anzeigen sind Zahlen, keine Urtexte; der Übersetzer hat ihren Startwert gemerkt und
        # eben zurückgeschrieben (Audit B8, 04.12.2026).
        self._beispiel_aktualisieren()
        self._transparenz_anzeige.setText(f"{self._transparenz.value()} %")
        self._intensitaet_anzeige.setText(f"{self._kanten_intensitaet.value()} %")
        self._pruefe_kuerzel()

    def _beispiel_aktualisieren(self) -> None:
        komma = self._trenner.currentData() == zahlen.KOMMA or (
            self._trenner.currentData() == zahlen.WIE_SPRACHE
            and self._sprache.currentData() == "de"
        )
        locale = QtCore.QLocale("de_DE" if komma else "en_US")
        text = locale.toString(1234.56, "f", 2)
        einheiten = self.gewaehlte_einheiten()
        self._zahlenbeispiel.setText(text + " " + einheiten.laenge)

    def _seite_zuruecksetzen(self) -> None:
        seite = self.navigation.currentRow()
        if seite == 0:
            self._sprache.setCurrentIndex(self._sprache.findData("de"))
            self._trenner.setCurrentIndex(self._trenner.findData(zahlen.WIE_SPRACHE))
            for groesse, feld in self._einheiten.items():
                feld.setCurrentIndex(feld.findData(getattr(eh.METRISCH, groesse)))
        elif seite == 1:
            vorgabe = da.Darstellung()
            self._transparenz.setValue(round(100 * (1 - vorgabe.deckkraft)))
            self._kanten_intensitaet.setValue(round(100 * vorgabe.kanten_intensitaet))
            self._gestrichelt.setChecked(vorgabe.gestrichelt)
        else:
            self._kuerzel_zuruecksetzen()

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

        return gruppe

    def _pruefe_kuerzel(self, *_args) -> None:
        """Doppelt belegte Tasten melden und OK sperren (ein Abbruch bleibt möglich)."""
        try:
            tk.pruefe(self.gewaehlte_kuerzel())
            reserviert = {k.casefold(): v for k, v in self._reservierte_kuerzel.items()}
            konflikt = next(
                (
                    taste
                    for taste in self.gewaehlte_kuerzel().values()
                    if taste and taste.casefold() in reserviert
                ),
                None,
            )
            hinweis = ""
            if konflikt is not None:
                hinweis = (
                    uebersetze(
                        "Diese Tastenkombination ist bereits einem Programmbefehl zugeordnet."
                    )
                    + " "
                    + reserviert[konflikt.casefold()]
                )
        except ValueError as fehler:
            hinweis = uebersetze(str(fehler))  # Audit 3.3
        self._kuerzelhinweis.setText(hinweis)
        knoepfe = self.findChild(QtWidgets.QDialogButtonBox)
        if knoepfe is not None:
            for art in (
                QtWidgets.QDialogButtonBox.StandardButton.Ok,
                QtWidgets.QDialogButtonBox.StandardButton.Apply,
            ):
                knoepfe.button(art).setEnabled(not hinweis)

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
