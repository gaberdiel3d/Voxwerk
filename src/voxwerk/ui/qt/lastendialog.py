# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Liste der Lager und Kräfte -- ändern und löschen.

Markieren konnte die Oberfläche; zurücknehmen nicht. Wer einen Betrag
korrigieren oder eine Kraft wieder loswerden wollte, musste die
Konfigurationsdatei öffnen.

**Dieses Modul entscheidet nichts.** Welche Angaben eine Zeile trägt,
was geprüft wird und was dabei erhalten bleibt, steht qt-frei in
`ui/lasten.py` und ist dort geprüft. Hier wird eine Tabelle gezeichnet.

**Geändert wird erst bei OK.** Der Dialog arbeitet auf Kopien der
Zeilen; ein Abbruch lässt die Aufgabe, wie sie war. Das ist bei einer
Liste wichtiger als anderswo: Wer versehentlich die falsche Zeile
löscht, soll sie mit "Abbrechen" zurückbekommen.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.bearbeiten import zonen_zu
from voxwerk.ui.lagerung import gleitachse
from voxwerk.ui.lasten import (
    ART_NAMEN,
    OFFSET_BEDEUTUNG,
    Zeile,
    bewegungstext,
    bohrungsachsen,
    mit_fliehkraft,
    mit_schwerkraft,
    uebernimm,
    unterart_von,
    zeilen_aus,
)
from voxwerk.ui.qt.bausteine import RadSchutz
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.qt.lagerwahl import Lagerwahl
from voxwerk.ui.qt.lastdetails import (
    FliehkraftDialog,
    KraftDetailDialog,
    SchwerkraftDialog,
)
from voxwerk.ui.sprache import uebersetze

SPALTEN = (
    "Art",
    "Name",
    "Lastfall",
    "Fx",
    "Fy",
    "Fz",
    "Druck",
    "Torsion",
    "Lagerung",
    "Offset",
    "Bereich drehen",
    "Richtung",
    "Geschützter Bereich",
    "Erlaubte Verformung",
    "Auswahl",
)

DRUCK = 6
TORSION = 7
RICHTUNGEN = 8
OFFSET = 9
DREHUNG = 10
BEWEGUNG = 11
SCHUTZ = 12
GRENZE = 13
AUSWAHL = 14

_NUR_LESEN = QtCore.Qt.ItemFlag.ItemIsEnabled | QtCore.Qt.ItemFlag.ItemIsSelectable
"""Zellen ohne Eingabe: nicht änderbar, aber ein Klick wählt die Zeile (Audit B9, 04.12.2026)."""


def vektortext(werte: np.ndarray, laenge: eh.Einheit) -> str:
    """Ein Punkt in der Längeneinheit, mit dem eingestellten Dezimalzeichen (Audit B37)."""
    zahl = zahlen.listentrenner().join(zahlen.kurz(float(x) / laenge.faktor) for x in werte)
    return f"({zahl}) {laenge.name}"


class LastenDialog(QtWidgets.QDialog):
    """Alle Lager und Kräfte in einer Tabelle."""

    def __init__(
        self,
        konfiguration,
        eltern=None,
        einheiten: eh.Einheitenwahl = eh.METRISCH,
        bearbeitbar: bool = True,
    ) -> None:
        """`bearbeitbar`: ob zu einer Zeile ihr Fenster aufgehen kann (das braucht das Bauteil)."""
        super().__init__(eltern)
        self._bearbeitbar = bearbeitbar
        self._einheiten = einheiten
        self.setWindowTitle(uebersetze("Lager, Kräfte und geschützte Bereiche"))
        self._konfiguration = konfiguration
        self.konfiguration = konfiguration
        self.wunsch: tuple[str, str] | None = None
        """Art und Name der Zeile, deren Fenster nach OK aufgehen soll."""
        self._zeilen: list[Zeile] = deepcopy(zeilen_aus(konfiguration))
        self._schwerkraft = konfiguration.schwerkraft
        self._fliehkraft = konfiguration.fliehkraft

        anordnung = QtWidgets.QVBoxLayout(self)
        text = uebersetze(
            "Beträge in N, im CAD-Koordinatensystem; ein Druck in MPa statt einer Kraft, eine "
            "Torsion in N mm um die Achse eines Zylinders. Die Auswahlgeometrie "
            "ändert sich hier nicht -- dafür wird neu markiert. Beim "
            "geschützten Bereich lässt sich der Offset verstellen: bei einer "
            "Bohrung die Wandstärke, beim Zapfen der Radius, bei einer Fläche "
            "die Dicke."
        )
        # Der Katalog führt "N" im Satz; die Einstellung ersetzt es (de und en).
        # Ebenso der Druck (Audit B23): Der Satz nannte MPa auch bei psi.
        text = text.replace(" in N,", f" in {einheiten.kraft},", 1)
        text = text.replace(" in MPa ", f" in {einheiten.spannung} ", 1)
        text = text.replace(" in N mm ", f" in {einheiten.moment} ", 1)
        kopf = QtWidgets.QLabel(text)
        kopf.setWordWrap(True)
        kopf.setProperty("rolle", "hinweis")
        kurz = QtWidgets.QLabel(
            uebersetze(
                "Doppelklick auf eine Zeile öffnet ihr Fenster mit allen Angaben. Name und Zahlen "
                "kannst du auch direkt in der Tabelle ändern. "
                "OK übernimmt alle Änderungen; Abbrechen verwirft sie."
            )
        )
        kurz.setWordWrap(True)
        anordnung.addWidget(kurz)
        hilfe = QtWidgets.QToolButton()
        hilfe.setText(uebersetze("Hinweise zu Lasten und Auswahl"))
        hilfe.setCheckable(True)
        hilfe.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        hilfe.setArrowType(QtCore.Qt.ArrowType.RightArrow)
        hilfe.toggled.connect(kopf.setVisible)
        hilfe.toggled.connect(
            lambda offen: hilfe.setArrowType(
                QtCore.Qt.ArrowType.DownArrow if offen else QtCore.Qt.ArrowType.RightArrow
            )
        )
        anordnung.addWidget(hilfe)
        anordnung.addWidget(kopf)
        kopf.hide()
        self.kategorien = QtWidgets.QTabBar()
        self.kategorien.setDrawBase(False)
        self._kategorien = (None, "lager", "kraft", "feder", "geschuetzt", "symmetrie")
        for name in ("Alle", "Lager", "Kräfte", "Federlager", "Geschützte Bereiche", "Symmetrie"):
            self.kategorien.addTab(uebersetze(name))
        self.kategorien.setExpanding(False)
        anordnung.addWidget(self.kategorien)
        self.suche = QtWidgets.QLineEdit()
        self.suche.setPlaceholderText(uebersetze("Nach Name oder Auswahl suchen"))
        anordnung.addWidget(self.suche)

        self.tabelle = QtWidgets.QTableWidget(len(self._zeilen), len(SPALTEN))
        self.tabelle.setHorizontalHeaderLabels([uebersetze(s) for s in SPALTEN])
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        for nummer, zeile in enumerate(self._zeilen):
            self._fuelle_zeile(nummer, zeile)
        self._radschutz = RadSchutz(self.tabelle, auch_mit_fokus=True)
        self._radschutz.schuetze(self.tabelle)
        self.tabelle.resizeColumnsToContents()
        # **Die Breiten von Hand.** Die Drehfelder melden einen Platzbedarf
        # von 154 Punkten je Kraftspalte; drei davon draengten die Spalte
        # "Auswahl" aus dem Fenster, und gerade sie sagt, welches Loch
        # gemeint ist.
        for spalte in (3, 4, 5, DRUCK, TORSION):
            self.tabelle.setColumnWidth(spalte, 95)
        self._lagerspalte_anpassen()
        self.tabelle.setColumnWidth(OFFSET, 95)
        self.tabelle.setColumnWidth(DREHUNG, 130)
        self.tabelle.setColumnWidth(BEWEGUNG, 195)
        self.tabelle.setColumnWidth(SCHUTZ, 145)
        self.tabelle.setColumnWidth(GRENZE, 150)
        self.tabelle.cellDoubleClicked.connect(self._doppelklick)
        self.tabelle.horizontalHeader().setSectionResizeMode(
            AUSWAHL, QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        anordnung.addWidget(self.tabelle, 1)
        self.kategorien.currentChanged.connect(self._filtern)
        self.suche.textChanged.connect(self._filtern)
        self._entf = QtGui.QShortcut(QtGui.QKeySequence(QtCore.Qt.Key.Key_Delete), self.tabelle)
        self._entf.setContext(QtCore.Qt.ShortcutContext.WidgetShortcut)
        self._entf.activated.connect(self.loesche_ausgewaehlte)

        unten = QtWidgets.QHBoxLayout()
        self.knopf_loeschen = QtWidgets.QPushButton(uebersetze("Zeile löschen"))
        self.knopf_loeschen.clicked.connect(self.loesche_ausgewaehlte)
        unten.addWidget(self.knopf_loeschen)
        self.knopf_bearbeiten = QtWidgets.QPushButton(uebersetze("Bearbeiten ..."))
        self.knopf_bearbeiten.setToolTip(
            uebersetze(
                "Übernimmt die Tabelle und öffnet das Fenster der gewählten Zeile, dasselbe wie "
                "beim Anlegen. Danach geht die Tabelle wieder auf."
            )
        )
        self.knopf_bearbeiten.clicked.connect(self._zeile_bearbeiten)
        unten.addWidget(self.knopf_bearbeiten)
        self.knopf_details = QtWidgets.QPushButton(uebersetze("Fernkraft und Moment ..."))
        self.knopf_details.setToolTip(
            uebersetze(
                "Für die gewählte Kraft: ein Angriffspunkt außerhalb der Auswahl (Fernkraft) und "
                "ein zusätzliches Moment."
            )
        )
        self.knopf_details.setEnabled(False)
        self.knopf_details.clicked.connect(self._details_bearbeiten)
        unten.addWidget(self.knopf_details)
        self.knopf_schwerkraft = QtWidgets.QPushButton()
        self.knopf_schwerkraft.clicked.connect(self._schwerkraft_bearbeiten)
        unten.addWidget(self.knopf_schwerkraft)
        self._schwerkraft_setzen(self._schwerkraft)
        self.knopf_fliehkraft = QtWidgets.QPushButton()
        self.knopf_fliehkraft.clicked.connect(self._fliehkraft_bearbeiten)
        unten.addWidget(self.knopf_fliehkraft)
        self._fliehkraft_setzen(self._fliehkraft)
        self.tabelle.itemSelectionChanged.connect(self._auswahl_geaendert)
        unten.addStretch(1)
        anordnung.addLayout(unten)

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
        # Acht Spalten brauchen Platz; mit 760 Punkten blieben fuer die
        # Auswahl 48 uebrig, und gerade sie sagt, welches Loch gemeint ist.
        self.tabelle.setColumnWidth(1, 150)
        self.resize(1080, 560)
        self._filtern()
        self._auswahl_geaendert()

    # ----------------------------------------------------------------- #
    # Die Tabelle
    # ----------------------------------------------------------------- #

    def _filtern(self, *_args) -> None:
        """Filter blenden nur aus; auch ausgeblendete Änderungen werden mit OK übernommen."""
        art = self._kategorien[self.kategorien.currentIndex()]
        suche = self.suche.text().strip().casefold()
        self.tabelle.clearSelection()
        for nummer, zeile in enumerate(self._zeilen):
            name = self.tabelle.item(nummer, 1)
            text = (name.text() if name else zeile.name) + " " + zeile.beschreibung
            self.tabelle.setRowHidden(
                nummer, (art is not None and zeile.art != art) or suche not in text.casefold()
            )
        uebersicht = {0, 1, AUSWAHL}  # die drei Nur-Lesen-Spalten stehen unter „Kräfte“
        for zeile in self._zeilen:
            if zeile.ist_kraft:
                uebersicht.update((2, 3, 4, 5))
                if zeile.druck_MPa:
                    uebersicht.add(DRUCK)
                if zeile.torsion_Nmm:
                    uebersicht.add(TORSION)
            elif zeile.ist_feder:
                uebersicht.update((3, 4, 5))
            elif zeile.ist_zone and zeile.offset_mm is not None:
                uebersicht.add(OFFSET)
                if zeile.drehung_grad is not None:
                    uebersicht.add(DREHUNG)
            elif zeile.art == "lager":
                uebersicht.add(RICHTUNGEN)
        lastspalten = {DRUCK, TORSION} & uebersicht  # nur, wenn eine Last sie benutzt
        spalten = {
            None: uebersicht,
            "lager": {1, RICHTUNGEN, SCHUTZ, AUSWAHL},
            "kraft": {1, 2, 3, 4, 5, *lastspalten, BEWEGUNG, SCHUTZ, GRENZE, AUSWAHL},
            "feder": {1, 3, 4, 5, SCHUTZ, AUSWAHL},
            "geschuetzt": {1, OFFSET, DREHUNG, AUSWAHL},
            "symmetrie": {1, AUSWAHL},
        }[art]
        for nummer in range(len(SPALTEN)):
            self.tabelle.setColumnHidden(nummer, nummer not in spalten)
        for nummer, achse in enumerate(("x", "y", "z"), start=3):
            if art == "feder":
                text = f"K{achse} [N/mm]"
            elif art == "kraft":
                text = f"F{achse} [{self._einheiten.kraft}]"
            else:
                text = achse.upper()
            self.tabelle.horizontalHeaderItem(nummer).setText(text)
            self.tabelle.horizontalHeaderItem(nummer).setToolTip(
                uebersetze("Kräfte in der eingestellten Krafteinheit; Federsteifigkeiten in N/mm.")
            )
        self.tabelle.horizontalHeaderItem(DRUCK).setText(
            uebersetze("Druck") + " [" + self._einheiten.spannung + "]"
        )
        self.tabelle.horizontalHeaderItem(TORSION).setText(
            uebersetze("Torsion") + " [" + self._einheiten.moment + "]"
        )
        self.tabelle.horizontalHeaderItem(OFFSET).setText(
            uebersetze("Offset") + " [" + self._einheiten.laenge + "]"
        )
        self.tabelle.horizontalHeaderItem(SCHUTZ).setToolTip(
            uebersetze("Offset des geschützten Bereichs, der zu dieser Zeile angelegt wurde.")
        )
        self.tabelle.horizontalHeaderItem(DREHUNG).setText(uebersetze("Bereich drehen") + " [°]")
        self._auswahl_geaendert()

    def _fuelle_zeile(self, nummer: int, zeile: Zeile) -> None:
        art = QtWidgets.QTableWidgetItem(uebersetze(ART_NAMEN[zeile.art]))
        art.setFlags(_NUR_LESEN)
        self.tabelle.setItem(nummer, 0, art)
        self.tabelle.setItem(nummer, 1, QtWidgets.QTableWidgetItem(zeile.name))
        bewegung = zeile.ist_kraft and zeile.masse_g is None
        for spalte, text in (
            (BEWEGUNG, uebersetze(bewegungstext(zeile.quelle)) if bewegung else "—"),
            (SCHUTZ, self._schutztext(zeile)),
            (GRENZE, self._grenztext(zeile.quelle) if zeile.ist_kraft else "—"),
        ):
            feld = QtWidgets.QTableWidgetItem(text)
            feld.setFlags(_NUR_LESEN)
            self.tabelle.setItem(nummer, spalte, feld)

        if zeile.ist_zone:
            # **Nur der Offset.** Die Geometrie aendert man durch neues
            # Markieren; eine Mitte in Zahlen zu verstellen, ohne sie zu
            # sehen, waere Raten.
            for spalte in (2, 3, 4, 5, DRUCK, TORSION, RICHTUNGEN):
                self._leer(nummer, spalte)
            if zeile.offset_mm is None:
                self._leer(nummer, OFFSET)
            else:
                feld = EinheitenFeld("laenge", self._einheiten.einheit("laenge"), 0.01, 0.01, 1e4)
                feld.setze_intern(float(zeile.offset_mm))
                feld.setToolTip(
                    uebersetze(OFFSET_BEDEUTUNG.get(zeile.quelle.auswahl.art, "Offset"))
                )
                feld.valueChanged.connect(self._schutz_auffrischen)
                self.tabelle.setCellWidget(nummer, OFFSET, feld)
            if zeile.drehung_grad is None:
                self._leer(nummer, DREHUNG)
            else:
                drehung = QtWidgets.QDoubleSpinBox()
                drehung.setRange(-90.0, 90.0)
                drehung.setDecimals(2)
                drehung.setSuffix(" °")
                drehung.setKeyboardTracking(False)
                drehung.setValue(float(zeile.drehung_grad))
                drehung.setToolTip(
                    uebersetze(
                        "Drehung des Quaders um seine Dickenrichtung, gemessen von der "
                        "CAD-x-Achse (steht die Dicke in x: von der y-Achse). 0 stellt ihn "
                        "gerade; Mitte, Kanten und Dicke bleiben."
                    )
                )
                self.tabelle.setCellWidget(nummer, DREHUNG, drehung)
        elif zeile.ist_symmetrie:
            # Nur Name und Beschreibung; die Ebene ändert man durch neu Anlegen.
            for spalte in (2, 3, 4, 5, DRUCK, TORSION, RICHTUNGEN, OFFSET, DREHUNG):
                self._leer(nummer, spalte)
        elif zeile.ist_feder:
            # Drei Steifigkeiten in den Spalten der Kraft; Null heißt: in der Richtung keine Feder.
            for spalte in (2, DRUCK, TORSION, RICHTUNGEN, OFFSET, DREHUNG):
                self._leer(nummer, spalte)
            for spalte, wert in enumerate(np.asarray(zeile.steifigkeit_N_mm, dtype=float), start=3):
                feld = QtWidgets.QDoubleSpinBox()
                feld.setRange(0.0, 1e9)
                feld.setDecimals(3)
                feld.setSuffix(" N/mm")
                feld.setKeyboardTracking(False)
                feld.setValue(float(wert))
                feld.setToolTip(
                    uebersetze(
                        "Gesamtsteifigkeit der Feder in dieser Richtung (CAD-Koordinaten), "
                        "gleichmäßig auf die Fläche verteilt; null heißt: keine Feder."
                    )
                )
                self.tabelle.setCellWidget(nummer, spalte, feld)
        elif zeile.masse_g is not None:
            # Kein Lastfall und keine Kraft; Masse und Schwerpunkt ändert das Fenster der Fläche.
            for spalte in (2, 3, 4, 5, DRUCK, TORSION, OFFSET, DREHUNG, RICHTUNGEN):
                self._leer(nummer, spalte)
        elif zeile.ist_kraft:
            self._leer(nummer, OFFSET)
            self._leer(nummer, DREHUNG)
            self._leer(nummer, RICHTUNGEN)
            lastfall = QtWidgets.QSpinBox()
            lastfall.setRange(1, 99)
            lastfall.setValue(int(zeile.lastfall or 1))
            self.tabelle.setCellWidget(nummer, 2, lastfall)
            for spalte, wert in enumerate(np.asarray(zeile.kraft_N, dtype=float), start=3):
                feld = EinheitenFeld("kraft", self._einheiten.einheit("kraft"), 0.01, -1e9, 1e9)
                feld.setze_intern(float(wert))
                self.tabelle.setCellWidget(nummer, spalte, feld)
            # Ein Druck ersetzt die Kraft; null heißt: kein Druck. Positiv drückt ins Bauteil.
            druck = EinheitenFeld("spannung", self._einheiten.einheit("spannung"), 0.001, -1e6, 1e6)
            druck.setze_intern(0.0 if zeile.druck_MPa is None else float(zeile.druck_MPa))
            druck.setToolTip(
                uebersetze(
                    "Flächendruck statt Kraft; positiv drückt ins Bauteil, null heißt: kein Druck. "
                    "Kraft und Druck zugleich gibt es nicht."
                )
            )
            self.tabelle.setCellWidget(nummer, DRUCK, druck)
            # Nur ein einzelner Zylinder: Bei mehreren Auswahlen lehnt die Datei Torsion ab
            # (Audit B23, 04.12.2026).
            if zeile.quelle.auswahl.art == "zylinder" and len(zeile.quelle.auswahlen) == 1:
                torsion = EinheitenFeld(
                    "moment", self._einheiten.einheit("moment"), 0.001, -1e9, 1e9
                )
                torsion.setze_intern(float(zeile.torsion_Nmm or 0.0))
                torsion.setToolTip(
                    uebersetze(
                        "Moment um die Achse des Zylinders (Rechte-Hand-Regel um die Achsrichtung "
                        "der Auswahl); null heißt: keine Torsion."
                    )
                )
                self.tabelle.setCellWidget(nummer, TORSION, torsion)
            else:
                self._leer(nummer, TORSION)
            self._beschrifte_name(nummer)
        else:
            # **Ein Lager hat weder Betrag noch Offset.** Leere Felder
            # anzubieten, die nichts tun, waere eine Einladung zum
            # Missverstaendnis.
            for spalte in (2, 3, 4, 5, DRUCK, TORSION, OFFSET, DREHUNG):
                self._leer(nummer, spalte)
            self.tabelle.setCellWidget(nummer, RICHTUNGEN, self._lagerwahl(zeile))

        auswahl = QtWidgets.QTableWidgetItem(uebersetze(zeile.beschreibung))  # Audit 3.3
        auswahl.setFlags(_NUR_LESEN)
        self.tabelle.setItem(nummer, AUSWAHL, auswahl)

    def _schutztext(self, zeile: Zeile) -> str:
        """Der Offset der geschützten Bereiche, die zu dieser Last oder diesem Lager gehören."""
        if zeile.ist_zone or zeile.ist_symmetrie:
            return "—"
        zonen = [z for z in self._zeilen if z.ist_zone]
        namen = set(zonen_zu(zeile.quelle.name, (z.quelle.name for z in zonen)))
        e = self._einheiten.einheit("laenge")
        eigene = [z for z in zonen if z.quelle.name in namen]
        # Beim Zapfen ist die Zahl der Radius (`OFFSET_BEDEUTUNG`), keine Dicke.
        texte = {
            uebersetze("ja")
            if z.offset_mm is None
            else ("r = " if z.quelle.auswahl.art == "zylinder" else "")
            + eh.formatiere(z.offset_mm, e, 0.01)
            for z in eigene
        }
        return ", ".join(sorted(texte)) if texte else "—"

    def _grenztext(self, kraft) -> str:
        """Die eigenen Grenzen einer Last in Kurzform."""
        teile = []
        if kraft.verschiebung_mm is not None:
            e = self._einheiten.einheit("laenge")
            teile.append(eh.formatiere(kraft.verschiebung_mm, e, 0.001))
        if kraft.verdrehung_grad is not None:
            teile.append(f"{zahlen.kurz(kraft.verdrehung_grad)}°")
        return ", ".join(teile) if teile else "—"

    def _schutz_auffrischen(self, *_args) -> None:
        """Nach einem neuen Offset steht er auch bei der Last und dem Lager, zu denen er gehört."""
        self.gelesene_zeilen()
        for nummer, zeile in enumerate(self._zeilen):
            self.tabelle.item(nummer, SCHUTZ).setText(self._schutztext(zeile))

    def _doppelklick(self, nummer: int, spalte: int) -> None:
        if spalte == 1:
            return  # der Name wird an Ort und Stelle geändert
        self.tabelle.selectRow(nummer)
        self._zeile_bearbeiten()

    def _zu_bearbeiten(self) -> int | None:
        """Die gewählte Zeile, wenn es genau eine ist und ein Fenster alle ihre Angaben zeigt."""
        nummern = {
            i.row() for i in self.tabelle.selectedIndexes() if not self.tabelle.isRowHidden(i.row())
        }
        if len(nummern) != 1 or not self._bearbeitbar:
            return None
        nummer = nummern.pop()
        return None if unterart_von(self._zeilen[nummer]) is None else nummer

    def _zeile_bearbeiten(self) -> None:
        """Erst die Tabelle übernehmen, dann schließt sie; das Hauptfenster öffnet das andere."""
        self.gelesene_zeilen()  # was gerade getippt wurde, entscheidet mit, welches Fenster passt
        nummer = self._zu_bearbeiten()
        if nummer is None:
            self._auswahl_geaendert()
            return
        zeile = self._zeilen[nummer]
        self.wunsch = (zeile.art, zeile.name)
        self._annehmen()
        if self.result() != QtWidgets.QDialog.DialogCode.Accepted:
            self.wunsch = None

    def _lagerwahl(self, zeile: Zeile) -> Lagerwahl:
        """Die Lagerung in einer Zelle; bei „Eigene Richtungen“ wächst die Spalte mit den Haken."""
        wahl = Lagerwahl(kompakt=True)
        wahl.setze(zeile.richtungen, zeile.ist_bohrungslager, gleitachse(zeile.quelle.auswahlen))
        wahl.umgestellt.connect(self._lagerspalte_anpassen)
        return wahl

    def _lagerspalte_anpassen(self) -> None:
        breiten = [
            zelle.sizeHint().width()
            for nummer in range(self.tabelle.rowCount())
            if (zelle := self.tabelle.cellWidget(nummer, RICHTUNGEN)) is not None
        ]
        self.tabelle.setColumnWidth(RICHTUNGEN, max(breiten, default=120))

    def _leer(self, nummer: int, spalte: int) -> None:
        """Ein Strich statt eines Feldes, das nichts tun wuerde."""
        leer = QtWidgets.QTableWidgetItem("—")
        leer.setFlags(_NUR_LESEN)
        self.tabelle.setItem(nummer, spalte, leer)

    def _beschrifte_name(self, nummer: int) -> None:
        """Die Namenszelle sagt per Tooltip, was die Zeile außerdem trägt (Fernkraft, Moment)."""
        zeile = self._zeilen[nummer]
        teile = []
        laenge = self._einheiten.einheit("laenge")
        if zeile.angriffspunkt_mm is not None:
            p = vektortext(np.asarray(zeile.angriffspunkt_mm, dtype=float), laenge)
            teile.append(f"{uebersetze('Fernkraft am Punkt')} {p}")
        moment = zeile.quelle.moment_Nmm if zeile.moment_Nmm is None else zeile.moment_Nmm
        if np.any(np.asarray(moment, dtype=float)):
            kraft = self._einheiten.einheit("kraft")
            m = np.asarray(moment, dtype=float) / (kraft.faktor * laenge.faktor)
            werte = zahlen.listentrenner().join(zahlen.kurz(float(x)) for x in m)
            teile.append(f"{uebersetze('Moment')} ({werte}) {kraft.name} {laenge.name}")
        feld = self.tabelle.item(nummer, 1)
        if feld is not None:
            feld.setToolTip("; ".join(teile))

    def _auswahl_geaendert(self) -> None:
        """Der Knopf für Fernkraft und Moment gilt nur für genau eine gewählte Kraftzeile."""
        nummern = sorted(
            {
                i.row()
                for i in self.tabelle.selectedIndexes()
                if not self.tabelle.isRowHidden(i.row())
            }
        )
        self.knopf_loeschen.setEnabled(bool(nummern))
        self.knopf_bearbeiten.setEnabled(self._zu_bearbeiten() is not None)
        self.knopf_details.setEnabled(
            len(nummern) == 1
            and 0 <= nummern[0] < len(self._zeilen)
            and self._zeilen[nummern[0]].ist_kraft
            and self._zeilen[nummern[0]].masse_g is None
        )

    def _details_setzen(self, nummer: int, angriffspunkt, moment) -> None:
        """Fernkraft und Moment einer Kraftzeile setzen (aus dem Detaildialog)."""
        zeile = self._zeilen[nummer]
        zeile.angriffspunkt_mm = None if angriffspunkt is None else np.asarray(angriffspunkt, float)
        zeile.moment_Nmm = np.asarray(moment, dtype=float)
        self._beschrifte_name(nummer)

    def _details_bearbeiten(self) -> None:
        nummern = sorted({i.row() for i in self.tabelle.selectedIndexes()})
        if len(nummern) != 1 or not self._zeilen[nummern[0]].ist_kraft:
            return
        nummer = nummern[0]
        if self._zeilen[nummer].masse_g is not None:
            return
        dialog = KraftDetailDialog(self._zeilen[nummer], self, self._einheiten)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            punkt, moment = dialog.ergebnis()
            self._details_setzen(nummer, punkt, moment)

    def _schwerkraft_setzen(self, schwerkraft) -> None:
        self._schwerkraft = schwerkraft
        if schwerkraft is None:
            text = uebersetze("Schwerkraft ... (aus)")
        else:
            richtung = ", ".join(f"{x:g}" for x in schwerkraft.richtung)
            lastfall = f"{uebersetze('Lastfall')} {schwerkraft.lastfall or uebersetze('alle')}"
            text = f"{uebersetze('Schwerkraft')} ... ({lastfall}, {richtung})"
        self.knopf_schwerkraft.setText(text)

    def _lastfaelle(self) -> list[int]:
        """Die Lastfälle der Tabelle und der Beschleunigungen."""
        nummern = {int(z.lastfall) for z in self.gelesene_zeilen() if z.ist_kraft and z.lastfall}
        return sorted(nummern | {b.lastfall for b in self._konfiguration.beschleunigungen})

    def _schwerkraft_bearbeiten(self) -> None:
        lastfaelle = tuple(self._lastfaelle())
        dialog = SchwerkraftDialog(self._schwerkraft, lastfaelle, self)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self._schwerkraft_setzen(dialog.ergebnis())

    def _fliehkraft_setzen(self, fliehkraft) -> None:
        self._fliehkraft = fliehkraft
        if fliehkraft is None:
            text = uebersetze("Fliehkraft ... (aus)")
        else:
            lastfall = f"{uebersetze('Lastfall')} {fliehkraft.lastfall}"
            drehzahl = f"{zahlen.kurz(fliehkraft.drehzahl_U_min)} {uebersetze('U/min')}"
            text = f"{uebersetze('Fliehkraft')} ... ({lastfall}, {drehzahl})"
        self.knopf_fliehkraft.setText(text)

    def _fliehkraft_bearbeiten(self) -> None:
        lastfaelle = tuple(self._lastfaelle())
        dialog = FliehkraftDialog(
            self._fliehkraft,
            lastfaelle,
            self,
            self._einheiten,
            achsen=bohrungsachsen(self._konfiguration),
        )
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted:
            self._fliehkraft_setzen(dialog.ergebnis())

    def loesche_ausgewaehlte(self) -> None:
        """Die ausgewählten Zeilen aus der Tabelle nehmen.

        Nur aus der Tabelle: Verbindlich wird es mit OK. Bis dahin holt
        "Abbrechen" alles zurück.
        """
        nummern = sorted(
            {
                i.row()
                for i in self.tabelle.selectedIndexes()
                if not self.tabelle.isRowHidden(i.row())
            },
            reverse=True,
        )
        for nummer in nummern:
            self.tabelle.removeRow(nummer)
            del self._zeilen[nummer]
        self._filtern()

    def gelesene_zeilen(self) -> list[Zeile]:
        """Was gerade in der Tabelle steht."""
        for nummer, zeile in enumerate(self._zeilen):
            feld = self.tabelle.item(nummer, 1)
            zeile.name = "" if feld is None else feld.text().strip()
            if zeile.ist_zone:
                kasten = self.tabelle.cellWidget(nummer, OFFSET)
                if kasten is not None:
                    zeile.offset_mm = kasten.intern()
                drehung = self.tabelle.cellWidget(nummer, DREHUNG)
                if drehung is not None:
                    zeile.drehung_grad = float(drehung.value())
                continue
            if zeile.ist_symmetrie:
                continue
            if zeile.ist_feder:
                zeile.steifigkeit_N_mm = np.array(
                    [
                        (
                            0.0
                            if self.tabelle.cellWidget(nummer, s) is None
                            else float(self.tabelle.cellWidget(nummer, s).value())
                        )
                        for s in (3, 4, 5)
                    ]
                )
                continue
            if not zeile.ist_kraft:
                wahl = self.tabelle.cellWidget(nummer, RICHTUNGEN)
                if wahl is not None:
                    zeile.richtungen = wahl.richtungen()
                continue
            if zeile.masse_g is not None:
                continue
            lastfall = self.tabelle.cellWidget(nummer, 2)
            if lastfall is not None:
                zeile.lastfall = int(lastfall.value())
            werte = []
            for spalte in (3, 4, 5):
                kasten = self.tabelle.cellWidget(nummer, spalte)
                werte.append(0.0 if kasten is None else kasten.intern())
            zeile.kraft_N = np.asarray(werte, dtype=float)
            druck = self.tabelle.cellWidget(nummer, DRUCK)
            if druck is not None:
                zeile.druck_MPa = druck.intern()
            torsion = self.tabelle.cellWidget(nummer, TORSION)
            if torsion is not None:
                zeile.torsion_Nmm = torsion.intern()
        return self._zeilen

    def _annehmen(self) -> None:
        """Die Tabelle in eine Konfiguration -- oder sagen, warum nicht.

        Eine abgelehnte Eingabe schließt den Dialog **nicht**: Sonst
        wäre die Arbeit weg, und der Nutzer müsste raten, welche Zeile
        gemeint war.
        """
        try:
            # Die Schwerkraft wird erst nach den Kräften geprüft: Sie gehört zu einem Lastfall, der
            # eine Kraft hat, und die Kräfte können sich in diesem Dialog geändert haben.
            basis = replace(self._konfiguration, schwerkraft=None, fliehkraft=None)
            neu = uebernimm(basis, self.gelesene_zeilen())
            self.konfiguration = mit_fliehkraft(
                mit_schwerkraft(neu, self._schwerkraft), self._fliehkraft
            )
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Lager und Kräfte"), str(fehler))
            return
        self.accept()
