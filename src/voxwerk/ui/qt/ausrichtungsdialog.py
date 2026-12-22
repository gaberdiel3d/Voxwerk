# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Dialog "Beste Bauteillage berechnen": rechnen im Hintergrund, Tabelle ansehen, entscheiden.

Wunsch des Nutzers vom 23.11.2026: Ab zwei Bauteillagen rechnet das Programm, welche am besten
hält, und **fragt danach**, welche gelten soll; die empfohlene ist markiert und vorgewählt, aber
erst "Diese Lage übernehmen" entscheidet (Konzept: "Der Nutzer bestätigt oder legt die Ausrichtung
selbst fest"). Bei nur einer Lage gibt es weder Rechnung noch Empfehlung (das Fenster fragt
`ui.ausrichtung.kurzrechnung_geht_nicht`, bevor es diesen Dialog öffnet).

**Wichtigster Punkt ist die Zwischenschichthaftung** (Nutzer, 23.11.2026): wie stark die Verbindung
zwischen den Schichten unter der Last von Kraft zu Lager beansprucht wird. Sie ist das erste
Kriterium der Rangfolge (`manufacturing/orientation.py`: Zug quer zur Schicht und Schub zwischen den
Schichten) und steht deshalb in der ersten Zahlenspalte; Stützbedarf und Bettfläche stehen daneben.

Gerechnet wird in `kurzrechnung` (derselbe Weg wie `voxwerk ausrichtung`), hier nur im eigenen
Faden, weil sie Sekunden bis Minuten dauert. Abgebrochen wird **zwischen zwei Lagen**: Innerhalb
einer Lage lässt sich die Rechnung nicht unterbrechen.
"""

from __future__ import annotations

from PySide6 import QtCore, QtWidgets

from voxwerk.fehlerprotokoll import ist_erwartet, protokoll_hinweis
from voxwerk.manufacturing.orientation import HINWEIS_VOLLER_BAUMRAUM, NICHT_MOEGLICH, kurzrechnung
from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.ausrichtung import farbe_der_lage, tabellenzeilen
from voxwerk.ui.qt.stil import farbsymbol
from voxwerk.ui.sprache import uebersetze, vorlage


def zellentexte(z, laenge: eh.Einheit) -> list[str | None]:
    """Die Texte einer Tabellenzeile; `None` steht für die Spalte mit dem Lagenamen.

    Mit dem eingestellten Dezimalzeichen und die Bettfläche in der Längeneinheit zum Quadrat
    (Audit B37, 05.12.2026: vorher fester Punkt und "mm²").
    """
    stuetz = zahlen.zahl(100.0 * z.stuetzbedarf, 1, "%") + (
        "" if z.stuetzbedarf_zaehlt else uebersetze(" (nur Auskunft)")
    )
    return [
        str(z.rang),
        None,
        zahlen.zahl(z.zwischenschicht, 3),
        stuetz,
        eh.formatiere_flaeche(z.bettflaeche_mm2, laenge, 0 if laenge.faktor == 1.0 else 3),
        uebersetze("empfohlen") if z.empfohlen else "",
    ]


ERKLAERUNG = (
    "Das wichtigste Kriterium ist die Beanspruchung zwischen den Schichten durch Zug quer zur "
    "Schicht und durch Schub. Ein kleinerer Index ist günstiger. Zum Vergleich zeigt die "
    "Tabelle auch die stützbedürftige Oberfläche und die Auflagefläche auf dem Druckbett."
)

KOPF = (
    "Rang",
    "Bauteillage",
    "Beanspruchung zwischen den Schichten\n(Index, kleiner ist besser)",
    "Stützbedürftige Oberfläche",
    "Bettfläche",
    "Empfehlung",
)

SPALTEN_HINWEIS = {
    2: (
        "Der Index setzt Zug quer zur Schicht und Zwischenschichtschub ins Verhältnis zur "
        "jeweiligen Festigkeit. Die Kurzrechnung bewertet den gefüllten Entwurfsraum außerhalb "
        "der Lasteinleitungszonen und fasst die Elementwerte mit dem Potenzmittel zusammen."
    ),
    3: (
        "Anteil der gesamten Bauteiloberfläche, der flacher als der eingestellte Überhangwinkel "
        "nach unten zeigt und nicht auf dem Druckbett liegt."
    ),
    4: "Größe der Fläche, auf der das Teil steht; je größer, desto sicherer steht es.",
}

_LAUFENDE: set[QtCore.QThread] = set()
"""Fäden, die noch rechnen, obwohl ihr Dialog weg ist: sonst würde Qt sie mitten im Lauf löschen."""


class _Abbruch(Exception):  # noqa: N818 -- ein Signal zum Abbrechen, kein Fehler
    """Wird aus der Rückmeldung geworfen, sobald der Nutzer abgebrochen hat."""


class AusrichtungsWerk(QtCore.QThread):
    """Rechnet die Kurzrechnung im eigenen Faden und meldet über Signale."""

    meldung = QtCore.Signal(str)
    fertig = QtCore.Signal(object)
    """Der `Ausrichtungsvorschlag`."""

    gescheitert = QtCore.Signal(str)
    abgebrochen = QtCore.Signal()

    def __init__(self, konfiguration, parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self._konfiguration = konfiguration
        self._abbruch = False

    def abbrechen(self) -> None:
        """Merkt den Abbruch vor; er wirkt vor der nächsten Lage."""
        self._abbruch = True

    def _melde(self, name: str) -> None:
        if self._abbruch:
            raise _Abbruch
        self.meldung.emit(f"{name} ...")

    def run(self) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        try:
            vorschlag = kurzrechnung(self._konfiguration, rueckmeldung=self._melde)
        except _Abbruch:
            self.abgebrochen.emit()
            return
        except Exception as fehler:  # noqa: BLE001 -- der Faden darf nichts durchlassen
            self.gescheitert.emit(
                str(fehler)
                if ist_erwartet(fehler)
                else f"{type(fehler).__name__}: {fehler}{protokoll_hinweis(fehler)}"
            )
            return
        self.fertig.emit(vorschlag)


class AusrichtungsDialog(QtWidgets.QDialog):
    """Rechnet die beste Bauteillage und fragt, welche gelten soll."""

    def __init__(
        self,
        konfiguration,
        parent: QtWidgets.QWidget | None = None,
        laenge: eh.Einheit | None = None,
    ) -> None:
        super().__init__(parent)
        self._laenge = laenge or eh.einheit("laenge", "mm")
        self.setWindowTitle("Beste Bauteillage berechnen")
        self.setMinimumWidth(760)
        self._konfiguration = konfiguration
        self._namen = [f.name for f in konfiguration.bettflaechen]
        self._werk: AusrichtungsWerk | None = None
        self._rechnet = False
        self._gewaehlt: str | None = None

        anordnung = QtWidgets.QVBoxLayout(self)
        self._erklaerung = QtWidgets.QLabel(ERKLAERUNG)
        self._erklaerung.setWordWrap(True)
        anordnung.addWidget(self._erklaerung)

        self._balken = QtWidgets.QProgressBar()
        self._balken.setRange(0, 0)
        self._balken.setVisible(False)
        anordnung.addWidget(self._balken)

        self._tabelle = QtWidgets.QTableWidget(0, len(KOPF))
        self._tabelle.setHorizontalHeaderLabels([uebersetze(text) for text in KOPF])
        for spalte, text in SPALTEN_HINWEIS.items():
            self._tabelle.horizontalHeaderItem(spalte).setToolTip(uebersetze(text))
        self._tabelle.verticalHeader().setVisible(False)
        self._tabelle.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tabelle.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self._tabelle.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self._tabelle.horizontalHeader().setStretchLastSection(True)
        self._tabelle.doubleClicked.connect(lambda _i: self._uebernehmen())
        anordnung.addWidget(self._tabelle)

        self._ergebnistext = QtWidgets.QLabel("")
        self._ergebnistext.setWordWrap(True)
        self._ergebnistext.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        anordnung.addWidget(self._ergebnistext)

        unten = QtWidgets.QHBoxLayout()
        unten.addStretch(1)
        self._knopf_uebernehmen = QtWidgets.QPushButton("Diese Lage übernehmen")
        self._knopf_uebernehmen.setEnabled(False)
        self._knopf_uebernehmen.clicked.connect(self._uebernehmen)
        self._knopf_abbrechen = QtWidgets.QPushButton("Abbrechen")
        self._knopf_abbrechen.clicked.connect(self._abbrechen)
        unten.addWidget(self._knopf_uebernehmen)
        unten.addWidget(self._knopf_abbrechen)
        anordnung.addLayout(unten)

    # ------------------------------------------------------------------ #
    # Ablauf
    # ------------------------------------------------------------------ #

    def gewaehlt(self) -> str | None:
        """Die übernommene Lage; `None`, wenn der Nutzer nichts entschieden hat."""
        return self._gewaehlt

    def starte(self) -> None:
        """Startet die Rechnung im Hintergrund."""
        if self._rechnet:
            return
        self._tabelle.setRowCount(0)
        self._ergebnistext.setToolTip("")
        self._ergebnistext.setText(
            uebersetze(
                "Die Berechnung läuft. Sie dauert je nach Bauteil Sekunden bis Minuten; "
                "Abbrechen wirkt nach der Lage, die gerade gerechnet wird."
            )
        )
        self._setze_laeuft(True)
        self._werk = AusrichtungsWerk(self._konfiguration)
        self._werk.meldung.connect(self._protokolliere)
        self._werk.fertig.connect(self._fertig)
        self._werk.gescheitert.connect(self._gescheitert)
        self._werk.abgebrochen.connect(self._abgebrochen)
        self._werk.finished.connect(self._faden_ende)
        _LAUFENDE.add(self._werk)
        self._werk.start()

    def _faden_ende(self) -> None:
        werk = self.sender()
        _LAUFENDE.discard(werk)  # type: ignore[arg-type]

    def _setze_laeuft(self, laeuft: bool) -> None:
        self._rechnet = laeuft
        self._balken.setVisible(laeuft)
        self._knopf_uebernehmen.setEnabled(False)
        self._knopf_abbrechen.setEnabled(True)  # nach einem Abbruch wieder (Audit B4a)
        self._knopf_abbrechen.setText(uebersetze("Abbrechen" if laeuft else "Keine Änderung"))

    def _protokolliere(self, zeile: str) -> None:
        """Eine Zeile, welche Lage gerade gerechnet wird; kein Protokoll (Nutzer, 27.11.2026)."""
        self._ergebnistext.setText(vorlage("Berechne {lage}", lage=zeile))

    def _fertig(self, vorschlag) -> None:
        self._setze_laeuft(False)
        zeilen = tabellenzeilen(vorschlag)
        self._tabelle.setRowCount(len(zeilen))
        for i, z in enumerate(zeilen):
            stelle = self._namen.index(z.name) if z.name in self._namen else i
            name = QtWidgets.QTableWidgetItem(farbsymbol(farbe_der_lage(stelle)), z.name)
            werte = zellentexte(z, self._laenge)
            for spalte, text in enumerate(werte):
                if spalte == 1:
                    self._tabelle.setItem(i, 1, name)
                    continue
                item = QtWidgets.QTableWidgetItem(text)
                if spalte == 2 or z.empfohlen:
                    schrift = item.font()
                    schrift.setBold(True)
                    item.setFont(schrift)
                self._tabelle.setItem(i, spalte, item)
        self._tabelle.resizeColumnsToContents()
        self._tabelle.selectRow(0)  # die empfohlene steht oben; entschieden ist noch nichts
        self._knopf_uebernehmen.setEnabled(True)
        # **Nur die Empfehlung** (Nutzer, 27.11.2026): Die Aufbauwarnungen jeder Lage standen hier
        # gesammelt (je Lage doppelt) und sagten nichts über die Wahl; sie erscheinen beim Aufbau
        # der gewählten Lage ohnehin. Genannt bleibt nur eine Lage, die gar nicht rechenbar war --
        # sie fehlt in der Tabelle. Die Grenze der Kurzrechnung steht im Tooltip.
        text = vorlage(
            "Ich empfehle {lage} (geringste Beanspruchung zwischen den Schichten).",
            lage=vorschlag.empfohlen.name,
        )
        nicht_moeglich = [w for w in vorschlag.warnungen if NICHT_MOEGLICH in w]
        if nicht_moeglich:
            text += "\n" + "\n".join(uebersetze(w) for w in nicht_moeglich)
        self._ergebnistext.setText(text)
        self._ergebnistext.setToolTip(uebersetze(HINWEIS_VOLLER_BAUMRAUM))

    def _gescheitert(self, grund: str) -> None:
        self._setze_laeuft(False)
        self._ergebnistext.setText(uebersetze(f"Berechnung fehlgeschlagen: {grund}"))

    def _abgebrochen(self) -> None:
        self._setze_laeuft(False)
        self._ergebnistext.setText(
            uebersetze("Die Berechnung wurde abgebrochen. Es hat sich nichts geändert.")
        )

    # ------------------------------------------------------------------ #
    # Entscheiden
    # ------------------------------------------------------------------ #

    def _uebernehmen(self) -> None:
        zeile = self._tabelle.currentRow()
        if self._rechnet or zeile < 0:
            return
        self._gewaehlt = self._tabelle.item(zeile, 1).text()
        self.accept()

    def _abbrechen(self) -> None:
        """Während der Rechnung: abbrechen (wirkt nach der laufenden Lage). Sonst: schließen."""
        if self._rechnet and self._werk is not None:
            self._werk.abbrechen()
            self._knopf_abbrechen.setEnabled(False)
            self._ergebnistext.setText(
                uebersetze("Wird abgebrochen, sobald die laufende Lage fertig ist ...")
            )
            return
        self._keine_aenderung()

    def _keine_aenderung(self) -> None:
        self._gewaehlt = None
        self.reject()

    def done(self, ergebnis: int) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        # Schließen mitten in der Rechnung: abbrechen lassen, der Faden läuft allein zu Ende. Seine
        # Ergebnisse gehen nicht mehr an den Dialog (Audit B4b); `finished` bleibt verbunden, damit
        # er aus `_LAUFENDE` verschwindet.
        if self._rechnet and self._werk is not None:
            self._werk.abbrechen()
            self._werk.meldung.disconnect(self._protokolliere)
            self._werk.fertig.disconnect(self._fertig)
            self._werk.gescheitert.disconnect(self._gescheitert)
            self._werk.abgebrochen.disconnect(self._abgebrochen)
            self._setze_laeuft(False)
        super().done(ergebnis)
