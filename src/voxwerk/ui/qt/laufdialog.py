# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Läufe eines Projekts als Liste: Ergebnis erneut öffnen, Bericht, STEP, Ordner.

Der Dialog liest nur (`config.projektdatei.lies_laeufe`) und meldet, was gewählt wird, über Signale;
das Fenster tut dann, was es auch nach einem frischen Lauf tut. Ein Lauf ohne `ergebnis.stl` (etwa
ein abgebrochener) hat keinen Ergebnisknopf, ohne `bericht.html` keinen Berichtsknopf.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.config.projektdatei import LAUFNAME_LAENGE, LaufInfo, benenne_lauf
from voxwerk.report.bericht import laenge_text
from voxwerk.report.kennzahlen import lies_kennzahlen
from voxwerk.ui.sprache import uebersetze
from voxwerk.ui.zahlen import zahl

SPALTEN = ("Lauf", "Datum", "Urteil", "Masse", "Leichter", "Auslastung", "Verformung")
"""Nebeneinander, damit sich zwei Läufe vergleichen lassen."""


def _anzeigename(lauf: LaufInfo) -> str:
    nummer = f"lauf_{lauf.nummer:03d}"
    return f"{lauf.name} ({nummer})" if lauf.name else nummer


class LaufDialog(QtWidgets.QDialog):
    """Liste der Läufe mit den Knöpfen, die zu einem Lauf passen."""

    ergebnis_oeffnen = QtCore.Signal(Path)
    bericht_oeffnen = QtCore.Signal(Path)
    step_exportieren = QtCore.Signal(Path)

    zu_loeschen: Path | None = None
    """Der Ordner des Laufs, den der Nutzer löschen will (nach der Rückfrage); sonst `None`. Der
    Dialog löscht nicht selbst: Er schließt sich, das Fenster löscht und öffnet ihn neu."""

    umbenannt = False
    """Ein Lauf hat einen neuen Namen; das Fenster übernimmt ihn in die Projektdatei."""

    def __init__(self, laeufe: list[LaufInfo], parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(uebersetze("Läufe"))
        self.resize(820, 360)
        self._laeufe = list(laeufe)

        spalte = QtWidgets.QVBoxLayout(self)
        self.tabelle = QtWidgets.QTableWidget(len(laeufe), len(SPALTEN))
        # Zeilennummern sagen nichts (die Lauf-Nummer steht in der ersten Spalte); abwechselnde
        # Zeilen lesen sich leichter (Audit Paket C, Punkt 12).
        self.tabelle.verticalHeader().hide()
        self.tabelle.setAlternatingRowColors(True)
        self.tabelle.setHorizontalHeaderLabels([uebersetze(s) for s in SPALTEN])
        self.tabelle.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabelle.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.tabelle.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabelle.horizontalHeader().setStretchLastSection(True)
        for zeile, lauf in enumerate(laeufe):
            k = lies_kennzahlen(lauf.ordner)
            leichter = k.leichter_prozent
            werte = (
                _anzeigename(lauf),
                f"{lauf.angelegt:%d.%m.%Y %H:%M}",
                uebersetze(lauf.urteil or "ohne Urteil"),
                "-" if k.masse_nachher_g is None else zahl(k.masse_nachher_g, 1, "g"),
                "-" if leichter is None else f"{zahl(leichter, 0)} %",
                "-" if k.auslastung is None else zahl(k.auslastung, 2),
                "-" if k.verformung_mm is None else laenge_text(k.verformung_mm),
            )
            for spalte_nr, text in enumerate(werte):
                self.tabelle.setItem(zeile, spalte_nr, QtWidgets.QTableWidgetItem(text))
        self.tabelle.itemSelectionChanged.connect(self._auswahl_geaendert)
        self.tabelle.itemDoubleClicked.connect(lambda *_: self.knopf_ergebnis.click())
        spalte.addWidget(self.tabelle)
        if not laeufe:
            spalte.addWidget(QtWidgets.QLabel(uebersetze("Es gibt noch keinen Lauf.")))

        reihe = QtWidgets.QHBoxLayout()
        self.knopf_ergebnis = QtWidgets.QPushButton(uebersetze("Ergebnis öffnen"))
        self.knopf_bericht = QtWidgets.QPushButton(uebersetze("Bericht öffnen"))
        self.knopf_step = QtWidgets.QPushButton(uebersetze("Als STEP exportieren ..."))
        self.knopf_umbenennen = QtWidgets.QPushButton(uebersetze("Umbenennen ..."))
        self.knopf_ordner = QtWidgets.QPushButton(uebersetze("Ordner zeigen"))
        self.knopf_loeschen = QtWidgets.QPushButton(uebersetze("Lauf löschen ..."))
        schliessen = QtWidgets.QPushButton(uebersetze("Schließen"))
        for knopf in (
            self.knopf_ergebnis,
            self.knopf_bericht,
            self.knopf_step,
            self.knopf_umbenennen,
            self.knopf_ordner,
            self.knopf_loeschen,
        ):
            reihe.addWidget(knopf)
        reihe.addStretch(1)
        reihe.addWidget(schliessen)
        spalte.addLayout(reihe)

        self.knopf_ergebnis.clicked.connect(lambda: self._sende(self.ergebnis_oeffnen))
        self.knopf_bericht.clicked.connect(lambda: self._sende(self.bericht_oeffnen))
        self.knopf_step.clicked.connect(lambda: self._sende(self.step_exportieren))
        self.knopf_umbenennen.clicked.connect(self._umbenennen)
        self.knopf_ordner.clicked.connect(self._ordner_zeigen)
        self.knopf_loeschen.clicked.connect(self._loeschen_fragen)
        schliessen.clicked.connect(self.accept)
        if laeufe:
            self.tabelle.selectRow(len(laeufe) - 1)  # der letzte Lauf ist meist der gemeinte
        self._auswahl_geaendert()

    def gewaehlt(self) -> LaufInfo | None:
        zeilen = self.tabelle.selectionModel().selectedRows()
        if not zeilen:
            return None
        return self._laeufe[zeilen[0].row()]

    def _auswahl_geaendert(self) -> None:
        lauf = self.gewaehlt()
        self.knopf_ergebnis.setEnabled(lauf is not None and lauf.hat_ergebnis)
        self.knopf_bericht.setEnabled(lauf is not None and lauf.hat_bericht)
        self.knopf_step.setEnabled(
            lauf is not None
            and (lauf.ordner / "ergebnis_optimiert.stl").is_file()
            and (lauf.ordner / "export_info.json").is_file()
        )
        self.knopf_umbenennen.setEnabled(lauf is not None)
        self.knopf_ordner.setEnabled(lauf is not None)
        self.knopf_loeschen.setEnabled(lauf is not None)

    def _sende(self, signal) -> None:
        lauf = self.gewaehlt()
        if lauf is not None:
            signal.emit(lauf.ordner)

    def _umbenennen(self) -> None:
        """Fragt nach einem Namen; ein leerer nimmt ihn wieder weg."""
        lauf = self.gewaehlt()
        if lauf is None:
            return
        name, ja = QtWidgets.QInputDialog.getText(
            self,
            uebersetze("Lauf umbenennen"),
            uebersetze("Name (leer: Datum und Uhrzeit)"),
            QtWidgets.QLineEdit.EchoMode.Normal,
            lauf.name,
        )
        if not ja:
            return
        try:
            benenne_lauf(lauf.ordner, name)
        except (OSError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, uebersetze("Lauf umbenennen"), str(fehler))
            return
        self.umbenannt = True
        zeile = self._laeufe.index(lauf)
        self._laeufe[zeile] = replace(lauf, name=" ".join(name.split())[:LAUFNAME_LAENGE])
        self.tabelle.item(zeile, 0).setText(_anzeigename(self._laeufe[zeile]))

    def _loeschen_fragen(self) -> None:
        """Fragt nach und meldet den Lauf zum Löschen; ohne "Ja" geschieht nichts."""
        lauf = self.gewaehlt()
        if lauf is None:
            return
        text = (
            f"lauf_{lauf.nummer:03d} ({lauf.angelegt:%d.%m.%Y %H:%M}): "
            f"{uebersetze('endgültig aus dem Projekt löschen?')}\n\n"
            f"{uebersetze('Das lässt sich nicht rückgängig machen.')}"
        )
        if any(lauf.ordner.rglob("*.step")) or any(lauf.ordner.rglob("*.stp")):
            # Ein STEP-Export liegt im Laufordner und ginge mit ihm verloren (er steht nicht in der
            # Projektdatei): Der Nutzer soll das vorher wissen.
            text += (
                f"\n\n{uebersetze('Ein dort gespeicherter STEP-Export wird ebenfalls gelöscht.')}"
            )
        # „Nein“ vorausgewählt: Ein versehentliches Enter löscht nichts (Audit B29, 04.12.2026).
        knoepfe = QtWidgets.QMessageBox.StandardButton
        antwort = QtWidgets.QMessageBox.question(
            self, uebersetze("Lauf löschen"), text, knoepfe.Yes | knoepfe.No, knoepfe.No
        )
        if antwort == QtWidgets.QMessageBox.StandardButton.Yes:
            self.zu_loeschen = lauf.ordner
            self.accept()

    def _ordner_zeigen(self) -> None:
        lauf = self.gewaehlt()
        if lauf is not None:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(lauf.ordner)))
