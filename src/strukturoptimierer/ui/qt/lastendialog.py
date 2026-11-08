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

import numpy as np
from PySide6 import QtCore, QtWidgets

from strukturoptimierer.ui import einheiten as eh
from strukturoptimierer.ui.lasten import (
    OFFSET_BEDEUTUNG,
    Zeile,
    uebernimm,
    zeilen_aus,
)
from strukturoptimierer.ui.qt.einheitenfeld import EinheitenFeld
from strukturoptimierer.ui.sprache import uebersetze

SPALTEN = ("Art", "Name", "Lastfall", "Fx", "Fy", "Fz", "Offset", "Auswahl")

OFFSET = 6
AUSWAHL = 7


class LastenDialog(QtWidgets.QDialog):
    """Alle Lager und Kräfte in einer Tabelle."""

    def __init__(
        self, konfiguration, eltern=None, einheiten: eh.Einheitenwahl = eh.METRISCH
    ) -> None:
        super().__init__(eltern)
        self._einheiten = einheiten
        self.setWindowTitle(uebersetze("Lager, Kräfte und geschützte Bereiche"))
        self._konfiguration = konfiguration
        self.konfiguration = konfiguration
        self._zeilen: list[Zeile] = [
            Zeile(
                art=z.art,
                name=z.name,
                beschreibung=z.beschreibung,
                quelle=z.quelle,
                lastfall=z.lastfall,
                kraft_N=None if z.kraft_N is None else np.asarray(z.kraft_N).copy(),
                offset_mm=z.offset_mm,
            )
            for z in zeilen_aus(konfiguration)
        ]
        self._vorlagen = deepcopy(self._zeilen)

        anordnung = QtWidgets.QVBoxLayout(self)
        text = uebersetze(
            "Beträge in N, im CAD-Koordinatensystem. Die Auswahlgeometrie "
            "ändert sich hier nicht -- dafür wird neu markiert. Beim "
            "geschützten Bereich lässt sich der Offset verstellen: bei einer "
            "Bohrung die Wandstärke, beim Zapfen der Radius, bei einer Fläche "
            "die Dicke."
        )
        # Der Katalog führt "N" im Satz; die Einstellung ersetzt es (de und en).
        kopf = QtWidgets.QLabel(text.replace(" in N,", f" in {einheiten.kraft},", 1))
        kopf.setWordWrap(True)
        kopf.setStyleSheet("QLabel { color: #666; }")
        anordnung.addWidget(kopf)

        self.tabelle = QtWidgets.QTableWidget(len(self._zeilen), len(SPALTEN))
        self.tabelle.setHorizontalHeaderLabels([uebersetze(s) for s in SPALTEN])
        self.tabelle.verticalHeader().setVisible(False)
        self.tabelle.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        for nummer, zeile in enumerate(self._zeilen):
            self._fuelle_zeile(nummer, zeile)
        self.tabelle.resizeColumnsToContents()
        # **Die Breiten von Hand.** Die Drehfelder melden einen Platzbedarf
        # von 154 Punkten je Kraftspalte; drei davon draengten die Spalte
        # "Auswahl" aus dem Fenster, und gerade sie sagt, welches Loch
        # gemeint ist.
        for spalte in (3, 4, 5):
            self.tabelle.setColumnWidth(spalte, 95)
        self.tabelle.setColumnWidth(OFFSET, 95)
        self.tabelle.horizontalHeader().setSectionResizeMode(
            AUSWAHL, QtWidgets.QHeaderView.ResizeMode.Stretch
        )
        anordnung.addWidget(self.tabelle)

        unten = QtWidgets.QHBoxLayout()
        self.knopf_loeschen = QtWidgets.QPushButton(uebersetze("Zeile löschen"))
        self.knopf_loeschen.clicked.connect(self.loesche_ausgewaehlte)
        unten.addWidget(self.knopf_loeschen)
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
        self.resize(1000, 400)

    # ----------------------------------------------------------------- #
    # Die Tabelle
    # ----------------------------------------------------------------- #

    def _fuelle_zeile(self, nummer: int, zeile: Zeile) -> None:
        art = QtWidgets.QTableWidgetItem(uebersetze(zeile.art))
        art.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
        self.tabelle.setItem(nummer, 0, art)
        self.tabelle.setItem(nummer, 1, QtWidgets.QTableWidgetItem(zeile.name))

        if zeile.ist_zone:
            # **Nur der Offset.** Die Geometrie aendert man durch neues
            # Markieren; eine Mitte in Zahlen zu verstellen, ohne sie zu
            # sehen, waere Raten.
            for spalte in (2, 3, 4, 5):
                self._leer(nummer, spalte)
            if zeile.offset_mm is None:
                self._leer(nummer, OFFSET)
            else:
                feld = EinheitenFeld("laenge", self._einheiten.einheit("laenge"), 0.01, 0.01, 1e4)
                feld.setze_intern(float(zeile.offset_mm))
                feld.setToolTip(
                    uebersetze(OFFSET_BEDEUTUNG.get(zeile.quelle.auswahl.art, "Offset"))
                )
                self.tabelle.setCellWidget(nummer, OFFSET, feld)
        elif zeile.ist_kraft:
            self._leer(nummer, OFFSET)
            lastfall = QtWidgets.QSpinBox()
            lastfall.setRange(1, 99)
            lastfall.setValue(int(zeile.lastfall or 1))
            self.tabelle.setCellWidget(nummer, 2, lastfall)
            for spalte, wert in enumerate(np.asarray(zeile.kraft_N, dtype=float), start=3):
                feld = EinheitenFeld("kraft", self._einheiten.einheit("kraft"), 0.01, -1e9, 1e9)
                feld.setze_intern(float(wert))
                self.tabelle.setCellWidget(nummer, spalte, feld)
        else:
            # **Ein Lager hat weder Betrag noch Offset.** Leere Felder
            # anzubieten, die nichts tun, waere eine Einladung zum
            # Missverstaendnis.
            for spalte in (2, 3, 4, 5, OFFSET):
                self._leer(nummer, spalte)

        auswahl = QtWidgets.QTableWidgetItem(zeile.beschreibung)
        auswahl.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
        self.tabelle.setItem(nummer, AUSWAHL, auswahl)

    def _leer(self, nummer: int, spalte: int) -> None:
        """Ein Strich statt eines Feldes, das nichts tun wuerde."""
        leer = QtWidgets.QTableWidgetItem("—")
        leer.setFlags(QtCore.Qt.ItemFlag.ItemIsEnabled)
        self.tabelle.setItem(nummer, spalte, leer)

    def loesche_ausgewaehlte(self) -> None:
        """Die ausgewählten Zeilen aus der Tabelle nehmen.

        Nur aus der Tabelle: Verbindlich wird es mit OK. Bis dahin holt
        "Abbrechen" alles zurück.
        """
        nummern = sorted({i.row() for i in self.tabelle.selectedIndexes()}, reverse=True)
        for nummer in nummern:
            self.tabelle.removeRow(nummer)
            del self._zeilen[nummer]

    def gelesene_zeilen(self) -> list[Zeile]:
        """Was gerade in der Tabelle steht."""
        for nummer, zeile in enumerate(self._zeilen):
            feld = self.tabelle.item(nummer, 1)
            zeile.name = "" if feld is None else feld.text().strip()
            if zeile.ist_zone:
                kasten = self.tabelle.cellWidget(nummer, OFFSET)
                if kasten is not None:
                    zeile.offset_mm = kasten.intern()
                continue
            if not zeile.ist_kraft:
                continue
            lastfall = self.tabelle.cellWidget(nummer, 2)
            if lastfall is not None:
                zeile.lastfall = int(lastfall.value())
            werte = []
            for spalte in (3, 4, 5):
                kasten = self.tabelle.cellWidget(nummer, spalte)
                werte.append(0.0 if kasten is None else kasten.intern())
            zeile.kraft_N = np.asarray(werte, dtype=float)
        return self._zeilen

    def _annehmen(self) -> None:
        """Die Tabelle in eine Konfiguration -- oder sagen, warum nicht.

        Eine abgelehnte Eingabe schließt den Dialog **nicht**: Sonst
        wäre die Arbeit weg, und der Nutzer müsste raten, welche Zeile
        gemeint war.
        """
        try:
            self.konfiguration = uebernimm(self._konfiguration, self.gelesene_zeilen())
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Lager und Kräfte"), str(fehler))
            return
        self.accept()
