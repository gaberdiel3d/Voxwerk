# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Arbeitsoberfläche mit den Bereichen Vorbereiten, Rechnen und Ergebnis."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.config import projektdatei as pdatei
from voxwerk.report.kennzahlen import lies_kennzahlen
from voxwerk.ui import einheiten as eh
from voxwerk.ui.bearbeiten import zonen_zu
from voxwerk.ui.lagerung import gleitachse
from voxwerk.ui.lasten import ART_NAMEN, uebernimm, unterart_von, zeilen_aus
from voxwerk.ui.laufanzeige import laufname
from voxwerk.ui.qt.bausteine import Klappbereich, RadSchutz
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.qt.ergebniskarte import Ergebniskarte
from voxwerk.ui.qt.lagerwahl import Lagerwahl
from voxwerk.ui.qt.markierdialog import TIPP_STARR
from voxwerk.ui.qt.startseite import Startseite
from voxwerk.ui.sprache import uebersetze

if TYPE_CHECKING:
    from voxwerk.ui.qt.fenster import Hauptfenster


LEISTENHOEHE_MIN = 94
"""Kleinste Höhe der Befehlsleiste; sonst folgt sie ihrem Inhalt."""

INSPEKTOR_MIN = 280
DEFINITIONEN_MIN = 240
"""Kleinste Breiten der Seitenleisten in Bildpunkten."""


ALLGEMEINE = {"schwerkraft": "Schwerkraft", "fliehkraft": "Fliehkraft"}
"""Einwirkungen auf das ganze Bauteil: Feld der Konfiguration und Anzeige."""

ROLLE_ALLGEMEIN = QtCore.Qt.ItemDataRole.UserRole + 1
"""Im Baum: welche allgemeine Einwirkung der Eintrag ist (Schlüssel aus `ALLGEMEINE`)."""


BESCHLEUNIGUNG = "beschleunigung:"
"""Vorsatz in `ROLLE_ALLGEMEIN`: Beschleunigungen gibt es mehrere, dahinter steht ihr Name."""

ROLLE_LAUF = QtCore.Qt.ItemDataRole.UserRole + 2
"""Im Baum: der Ordner des Laufs als Text."""


class Arbeitsoberflaeche(QtCore.QObject):
    """Ordnet die Bedienelemente nach Arbeitsschritt an."""

    def __init__(self, fenster: Hauptfenster, ansicht: QtWidgets.QWidget) -> None:
        super().__init__(fenster)
        self.f = fenster
        self.ansicht = ansicht
        self._kennung = None
        self._baue_modern()
        self._ordne_arbeitsfelder()
        self._phase(0)
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(400)
        self.timer.timeout.connect(self.aktualisiere)
        self.timer.start()

    def _baue_modern(self) -> None:
        self.modern = QtWidgets.QWidget(self.f)
        self.modern.setObjectName("modernerArbeitsplatz")
        layout = QtWidgets.QVBoxLayout(self.modern)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        kopf = QtWidgets.QHBoxLayout()
        self.phasen = QtWidgets.QTabBar()
        for text in ("Vorbereiten", "Rechnen", "Ergebnis"):
            self.phasen.addTab(text)
        self.phasen.setExpanding(False)
        self.phasen.setDrawBase(False)  # sonst zeichnet Qt Striche links und rechts der Reiter
        kopf.addWidget(self.phasen)
        kopf.addStretch()
        self.zustand = QtWidgets.QLabel()
        kopf.addWidget(self.zustand)
        layout.addLayout(kopf)
        self.befehle = QtWidgets.QScrollArea()
        self.befehle.setWidgetResizable(True)
        self.befehle.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.befehle.setFixedHeight(LEISTENHOEHE_MIN)
        self.befehle.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.befehle)

        self.teilung = QtWidgets.QSplitter()
        self.baum = QtWidgets.QTreeWidget()
        self.baum.setHeaderLabel("Projektübersicht")
        self.baum.setMinimumWidth(170)
        self.baum.setMaximumWidth(480)
        self.baum.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.ExtendedSelection)
        loeschen = QtGui.QAction("Auswahl löschen", self.baum)
        loeschen.setShortcut(QtGui.QKeySequence(QtCore.Qt.Key.Key_Delete))
        loeschen.setShortcutContext(QtCore.Qt.ShortcutContext.WidgetShortcut)
        loeschen.triggered.connect(self._auswahl_loeschen)
        self.baum.addAction(loeschen)
        self.baum.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.ActionsContextMenu)
        self.baum.itemActivated.connect(self._eintrag_oeffnen)
        self.baum.itemClicked.connect(self._lauf_angeklickt)
        self.baum.currentItemChanged.connect(self._auswahl)

        self.inspektor = QtWidgets.QWidget()
        # Schmaler als bis 05.12.2026 (350 und 300 px): Bei 1280 logischen Bildpunkten blieben
        # der 3D-Ansicht sonst weniger als 45 % (Audit Paket C, Punkt 6).
        self.inspektor.setMinimumWidth(INSPEKTOR_MIN)
        self.inspektor.setMaximumWidth(500)
        rechts = QtWidgets.QVBoxLayout(self.inspektor)
        rechts.setContentsMargins(0, 0, 8, 0)
        self.bauteil = self.f._bauteil
        rechts.addWidget(self.bauteil)
        self.seiten = QtWidgets.QStackedWidget()
        self.formulare = {}
        self.vorbereiten = QtWidgets.QWidget()
        self.vorbereitung = QtWidgets.QVBoxLayout(self.vorbereiten)
        self.vorbereitung.setContentsMargins(0, 0, 0, 0)
        self.details = QtWidgets.QLabel("Wähle einen Eintrag in der Projektübersicht.")
        self.details.setWordWrap(True)
        self.eigenschaften = QtWidgets.QGroupBox("Eigenschaften")
        eigenschaften = QtWidgets.QFormLayout(self.eigenschaften)
        self.name = QtWidgets.QLineEdit()
        eigenschaften.addRow("Name", self.name)
        self.lastfall = QtWidgets.QSpinBox()
        self.lastfall.setRange(1, 100000)
        eigenschaften.addRow("Lastfall", self.lastfall)
        self.komponenten = []
        for achse in ("X", "Y", "Z"):
            feld = EinheitenFeld("kraft", self.f._einheiten.einheit("kraft"), 0.001, -1e12, 1e12)
            self.komponenten.append(feld)
            eigenschaften.addRow(achse, feld)
        self.lagerwahl = Lagerwahl()
        eigenschaften.addRow("Lagerung", self.lagerwahl)
        self.federwerte = []
        for achse in ("X", "Y", "Z"):
            feld = QtWidgets.QDoubleSpinBox()
            feld.setRange(0, 1e9)
            feld.setDecimals(3)
            feld.setSuffix(" N/mm")
            feld.setKeyboardTracking(False)
            self.federwerte.append(feld)
            eigenschaften.addRow("K" + achse.lower(), feld)
        self.druck = EinheitenFeld(
            "spannung", self.f._einheiten.einheit("spannung"), 0.001, -1e6, 1e6
        )
        eigenschaften.addRow("Druck", self.druck)
        moment = self.f._einheiten.einheit("moment")
        self.torsion = EinheitenFeld("moment", moment, 0.001, -1e9, 1e9)
        eigenschaften.addRow("Torsion", self.torsion)
        self.momente = []
        for achse in ("X", "Y", "Z"):
            feld = EinheitenFeld("moment", moment, 0.001, -1e12, 1e12)
            self.momente.append(feld)
            eigenschaften.addRow("M" + achse.lower(), feld)
        self.masse = EinheitenFeld(
            "masse", self.f._einheiten.einheit("masse"), 1e-3 * eh.GRAMM_IN_T, 0.0, 1e3
        )
        eigenschaften.addRow("Masse", self.masse)
        self.schwerpunkt = []
        for achse in ("x", "y", "z"):
            feld = EinheitenFeld("laenge", self.f._einheiten.einheit("laenge"), 0.001, -1e6, 1e6)
            self.schwerpunkt.append(feld)
            eigenschaften.addRow(f"Schwerpunkt {achse}", feld)
        self.starr = QtWidgets.QCheckBox("Verbindet die Flächen starr")
        self.starr.setToolTip(TIPP_STARR)
        eigenschaften.addRow(self.starr)
        self.offset = EinheitenFeld("laenge", self.f._einheiten.einheit("laenge"), 0.001, 0, 1e6)
        eigenschaften.addRow("Offset", self.offset)
        speichern = QtWidgets.QPushButton("Eigenschaften übernehmen")
        speichern.clicked.connect(self._eigenschaften_uebernehmen)
        eigenschaften.addRow(speichern)
        self.definitionen = QtWidgets.QWidget()
        definitionen = QtWidgets.QVBoxLayout(self.definitionen)
        definitionen.setContentsMargins(8, 0, 0, 0)
        definitionen.addWidget(self.baum, 1)
        self.f._knopf_lasten = QtWidgets.QPushButton("Alle Definitionen bearbeiten ...")
        self.f._knopf_lasten.setEnabled(False)
        self.f._knopf_lasten.clicked.connect(self.f._lasten_bearbeiten)
        definitionen.addWidget(self.f._knopf_lasten)
        definitionen.addWidget(self.details)
        self.eigenschaftrolle = self._scroll(self.eigenschaften)
        # Das Mausrad scrollt hier wie links und verstellt keine Zahl (Audit B24, 04.12.2026).
        RadSchutz(self.eigenschaftrolle).schuetze(self.eigenschaften)
        self.eigenschaftrolle.setMinimumHeight(240)
        definitionen.addWidget(self.eigenschaftrolle, 1)
        self.definitionen.setMinimumWidth(DEFINITIONEN_MIN)
        self.definitionen.setMaximumWidth(480)
        self.teilung.addWidget(self.definitionen)
        self.eigenschaften.hide()
        self.eigenschaftrolle.hide()
        self._ausgewaehlt = None
        self.vorbereitung.addStretch()
        self.seiten.addWidget(self._scroll(self.vorbereiten))
        for phase, titel in ((1, "Berechnung"), (2, "Ergebnisauswertung")):
            inhalt = QtWidgets.QWidget()
            spalte = QtWidgets.QVBoxLayout(inhalt)
            spalte.setContentsMargins(0, 0, 0, 0)
            if phase == 1:
                gruppen = ("Optimierungsziel", "Auflösung", "Prüfungen", "Erweitert")
            else:
                self.karte = Ergebniskarte(self.f._masse_text)
                spalte.addWidget(self.karte)
                gruppen = ("Nachbearbeitung",)
                for text, aktion in (
                    ("Ergebnis als STL exportieren ...", self.f._exportieren),
                    ("Ergebnis als STEP exportieren ...", self.f._step_exportieren),
                    ("Läufe ...", self.f._laeufe_aktion),
                ):
                    knopf = QtWidgets.QPushButton(text)
                    knopf.clicked.connect(aktion.trigger)
                    aktion.changed.connect(lambda a=aktion, b=knopf: b.setEnabled(a.isEnabled()))
                    knopf.setEnabled(aktion.isEnabled())
                    if aktion is self.f._exportieren:
                        knopf.setObjectName("hauptknopf")
                    spalte.addWidget(knopf)
                self.bericht = QtWidgets.QPushButton("Bericht öffnen")
                self.bericht.clicked.connect(self._bericht_oeffnen)
                spalte.insertWidget(spalte.count() - 1, self.bericht)
            for titel in gruppen:
                bereich = Klappbereich(titel, offen=titel != "Erweitert")
                self.formulare[titel] = bereich.innen
                spalte.addWidget(bereich)
            spalte.addStretch()
            self.seiten.addWidget(self._scroll(inhalt))
        rechts.addWidget(self.seiten, 1)
        self.warnungen = self.f._warnfeld
        self.warnungen.hide()
        self.warnknopf = QtWidgets.QToolButton()
        self.warnknopf.setObjectName("warnknopf")
        self.warnknopf.setCheckable(True)
        self.warnknopf.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.warnknopf.toggled.connect(lambda _an: self._zeige_meldungen())
        self.hinweise = self.f._hinweisfeld
        self.hinweise.hide()
        for feld in (self.warnknopf, self.warnungen, self.hinweise):
            rechts.addWidget(feld)
        self.fortschritt = self.f._balken
        rechts.addWidget(self.fortschritt)
        self.laufphase = QtWidgets.QLabel()
        self.laufphase.setWordWrap(True)
        self.laufphase.setProperty("rolle", "hinweis")
        rechts.addWidget(self.laufphase)
        self.anwenden = QtWidgets.QPushButton("Übernehmen")
        self.anwenden.setObjectName("uebernehmen")
        self.anwenden.setProperty("offen", False)
        self.anwenden.clicked.connect(self.f._uebernehmen)
        rechts.addWidget(self.anwenden)
        self.start = self.f._knopf_rechnen
        rechts.addWidget(self.start)
        self.analyse = self.f._knopf_analyse
        rechts.addWidget(self.analyse)
        self.protokoll = QtWidgets.QCheckBox("Protokoll anzeigen")
        self.protokoll.toggled.connect(self.f._protokoll.setVisible)
        rechts.addWidget(self.protokoll)
        self.startseite = Startseite(
            self.f._neu_aus_modell, self.f._oeffnen_waehlen, self.f._oeffne_zuletzt, self.f._zuletzt
        )
        self.flaeche = QtWidgets.QStackedWidget()
        self.flaeche.addWidget(self.startseite)
        self.flaeche.addWidget(self.teilung)
        layout.addWidget(self.flaeche, 1)
        self.phasen.currentChanged.connect(self._phase)
        # Die Regeln für Baum und Reiter stehen seit 05.12.2026 in `stil.py`; die Checkboxen
        # sehen hier aus wie überall (Audit Paket C, Punkte 1 und 3).

    def _scroll(self, inhalt: QtWidgets.QWidget) -> QtWidgets.QScrollArea:
        rolle = QtWidgets.QScrollArea()
        rolle.setWidgetResizable(True)
        rolle.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        rolle.setWidget(inhalt)
        return rolle

    def _gruppe(self, label: QtWidgets.QLabel | None, feld: QtWidgets.QWidget, letzte: str) -> str:
        f = self.f
        if feld in (
            f._nachrechnung_an,
            f._nachweis_an,
            f._resonanz_zeile,
            f._knicken_an,
            f._original_an,
            f._knopf_original,
        ):
            return "Prüfungen"
        # Der zweite Rundungsschieber gehört zum Reiter Rechnen (05.12.2026), der Knopf
        # "Neu fertigstellen" bleibt bei der Nachbearbeitung im Reiter Ergebnis.
        if feld in (f._feldglaettung_rechnen.zeile, f._feldglaettung_anzeige_rechnen):
            return "Auflösung"
        if feld is f._knopf_neu_fertig:
            return "Nachbearbeitung"
        name = label.text() if label is not None else ""
        # Die deutschen Beschriftungen werden vor dem ersten Übersetzen gespeichert.
        return {
            "Modus": "Optimierungsziel",
            "Einstellung": "Erweitert",
            "Voxelgröße": "Auflösung",
            "Gewichtsreduktion": "Optimierungsziel",
            "Ausgangsmasse": "Optimierungsziel",
            "Zielmasse": "Optimierungsziel",
            "erwartetes Bauteil": "Optimierungsziel",
            "Iterationsgrenze": "Erweitert",
            "Glättung (Schritte)": "Nachbearbeitung",
            "Rundung": "Nachbearbeitung",
        }.get(name, letzte)

    def _ordne_arbeitsfelder(self) -> None:
        f = self.f
        form = f._optimierung.innen
        gruppe = "Optimierungsziel"
        while form.rowCount():
            zeile = form.takeRow(0)
            label = zeile.labelItem.widget() if zeile.labelItem else None
            feld = zeile.fieldItem.widget()
            gruppe = self._gruppe(label, feld, gruppe)
            ziel = self.formulare[gruppe]
            if label is None:
                ziel.addRow(feld)
            else:
                ziel.addRow(label, feld)

        for i, bereich in enumerate((f._material, f._drucker)):
            self.vorbereitung.insertWidget(i, bereich)
            bereich._knopf.setChecked(True)
            bereich.innen.setRowWrapPolicy(QtWidgets.QFormLayout.RowWrapPolicy.WrapLongRows)
            bereich.innen.setFieldGrowthPolicy(
                QtWidgets.QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow
            )

        for i in range(self.seiten.count()):
            rolle = self.seiten.widget(i)
            for feld in rolle.findChildren(QtWidgets.QAbstractSpinBox):
                feld.setButtonSymbols(QtWidgets.QAbstractSpinBox.ButtonSymbols.NoButtons)
            RadSchutz(rolle).schuetze(rolle.widget())

        self.teilung.insertWidget(0, self.inspektor)
        self.teilung.insertWidget(1, self.ansicht)
        self.teilung.setSizes([350, 800, 340])
        # Die Mitte wächst mit dem Fenster, die Leisten behalten ihre Breite.
        for nummer, dehnung in enumerate((0, 1, 0)):
            self.teilung.setStretchFactor(nummer, dehnung)
        self.befehle.setWidget(f._leiste)
        f._leiste.reiterleiste.hide()  # vor dem Messen: Sie zählte sonst zur Höhe
        f._leiste.layout().invalidate()
        f._leiste.layout().activate()
        # Die Höhe aus dem Inhalt statt fester 94 px: Bei 125 bis 150 % Skalierung oder sichtbarer
        # Bildlaufleiste schnitt sie die Gruppenüberschriften ab (Audit Paket C, Punkt 5).
        self.befehle.setFixedHeight(
            max(
                LEISTENHOEHE_MIN,
                f._leiste.sizeHint().height()
                + self.befehle.horizontalScrollBar().sizeHint().height(),
            )
        )
        f._protokoll.hide()

    def _phase(self, index: int) -> None:
        self.seiten.setCurrentIndex(index)
        self.f._leiste.reiterleiste.setCurrentIndex(index)
        self.analyse.setVisible(index == 1)
        self.start.setVisible(index == 1)
        self.anwenden.setVisible(index != 2)
        self._zeige_meldungen()

    def zeige_start(self, an: bool) -> None:
        """Ohne Bauteil die Startseite, sonst der Arbeitsplatz mit Ansicht und Seitenleisten."""
        self.flaeche.setCurrentWidget(self.startseite if an else self.teilung)
        self.zustand.setVisible(not an)
        for phase in (1, 2):
            self.phasen.setTabEnabled(phase, not an)

    def _zeige_meldungen(self) -> None:
        """Warnungen als eine Zeile zum Aufklappen, Hinweise grau; im Reiter Ergebnis beides nicht:
        Sie betreffen die nächste Rechnung, nicht das gezeigte Ergebnis."""
        eingabe = self.phasen.currentIndex() != 2
        text = bool(self.warnungen.text())
        anzahl = self.f._zahl_warnungen
        offen = self.warnknopf.isChecked()
        self.warnknopf.setText(f"{anzahl} {uebersetze('Warnung' if anzahl == 1 else 'Warnungen')}")
        self.warnknopf.setArrowType(
            QtCore.Qt.ArrowType.DownArrow if offen else QtCore.Qt.ArrowType.RightArrow
        )
        self.warnknopf.setVisible(eingabe and text and anzahl > 0)
        self.warnungen.setVisible(eingabe and text and (offen or anzahl == 0))
        self.hinweise.setVisible(eingabe and bool(self.hinweise.text()))

    def _hebe_uebernehmen_hervor(self, offen: bool) -> None:
        """Orange umrandet, solange Änderungen nicht angewendet sind (Regel in `stil.py`)."""
        if self.anwenden.property("offen") == offen:
            return  # läuft im Takt des Zeitgebers; neu gezeichnet wird nur beim Wechsel
        self.anwenden.setProperty("offen", offen)
        self.anwenden.style().unpolish(self.anwenden)
        self.anwenden.style().polish(self.anwenden)

    def aktualisiere(self) -> None:
        f = self.f
        self.zustand.setText(
            uebersetze(
                "Änderungen noch nicht angewendet"
                if f._veraltet
                else ("Aufbau aktuell" if f.aufbau is not None else "Bauteil vorbereiten")
            )
        )
        self._hebe_uebernehmen_hervor(f._veraltet)
        self._zeige_meldungen()
        self.laufphase.setVisible(not f._balken.isHidden())
        self.laufphase.setText(f._protokoll.document().lastBlock().text())
        if not f._balken.isHidden():
            self.zustand.setText(f.statusBar().currentMessage())
        self.bericht.setEnabled(f._ergebnisnetz is not None)
        try:
            self._projektbaum()
        except ValueError as fehler:
            self.zustand.setText(uebersetze(str(fehler)))

    def beschrifte_neu(self) -> None:
        self.baum.setHeaderLabel(uebersetze("Projektübersicht"))
        for layout in self.formulare.values():
            layout.parentWidget().parentWidget().aktualisiere()
        self._kennung = None
        for feld in self.komponenten:
            feld.setze_einheit(self.f._einheiten.einheit("kraft"))
        self.offset.setze_einheit(self.f._einheiten.einheit("laenge"))
        self.druck.setze_einheit(self.f._einheiten.einheit("spannung"))
        self.lagerwahl.beschrifte_neu()
        self.startseite.beschrifte_neu()
        self.aktualisiere()

    def _bericht_oeffnen(self) -> None:
        if self.f._ergebnisnetz is not None:
            self.f._zeige_bericht(self.f._ergebnisnetz.parent / "bericht.html")

    def _projektbaum(self) -> None:
        f = self.f
        k = f.aktuelle_konfiguration() if f.konfiguration is not None else None
        signatur = (repr(k), f._ergebnisnetz, f._geaendert, self._laufstand())
        if signatur == self._kennung:
            return
        self._kennung = signatur
        zeilen = zeilen_aus(k) if k is not None else []
        gewaehlt = self._ausgewaehlt
        blockiert = QtCore.QSignalBlocker(self.baum)
        self.baum.clear()
        wiedergefunden = False
        for titel, arten in (
            ("Lager", ("lager", "feder")),
            ("Direkte Einwirkungen", ("kraft",)),
            ("Allgemeine Einwirkungen", ()),
            ("Geschützte Bereiche", ("geschuetzt",)),
            ("Symmetrie", ("symmetrie",)),
        ):
            gruppe = QtWidgets.QTreeWidgetItem(self.baum, [uebersetze(titel)])
            for zeile in zeilen:
                if zeile.art in arten:
                    eintrag = QtWidgets.QTreeWidgetItem(gruppe, [zeile.name])
                    eintrag.setData(0, QtCore.Qt.ItemDataRole.UserRole, zeile)
                    hinweis = zeile.name + "\n" + uebersetze(zeile.beschreibung)
                    if zeile.gegenanteil is not None:
                        hinweis += "\n" + uebersetze("wirkt in beide Richtungen")
                    eintrag.setToolTip(0, hinweis)
                    if gewaehlt == (zeile.art, zeile.name):
                        self.baum.setCurrentItem(eintrag)
                        wiedergefunden = True
            if titel == "Allgemeine Einwirkungen" and k is not None:
                for art, name in ALLGEMEINE.items():
                    if getattr(k, art) is not None:
                        eintrag = QtWidgets.QTreeWidgetItem(gruppe, [uebersetze(name)])
                        eintrag.setData(0, ROLLE_ALLGEMEIN, art)
                        nummer = getattr(k, art).lastfall or uebersetze("alle")
                        lastfall = f"{uebersetze('Lastfall')} {nummer}"
                        eintrag.setToolTip(0, f"{uebersetze(name)}\n{lastfall}")
                for b in k.beschleunigungen:
                    eintrag = QtWidgets.QTreeWidgetItem(gruppe, [b.name])
                    eintrag.setData(0, ROLLE_ALLGEMEIN, BESCHLEUNIGUNG + b.name)
                    hinweis = (
                        f"{uebersetze('Beschleunigung')} {b.wert_g:g} g\n"
                        f"{uebersetze('Lastfall')} {b.lastfall}"
                    )
                    if b.gegenanteil is not None:
                        hinweis += "\n" + uebersetze("wirkt in beide Richtungen")
                    eintrag.setToolTip(0, hinweis)
            gruppe.setExpanded(True)
        if k is not None:
            material = QtWidgets.QTreeWidgetItem(self.baum, [uebersetze("Material")])
            QtWidgets.QTreeWidgetItem(material, [str(k.material.name)])
            material.setExpanded(True)
        self._laufgruppe()
        self.karte.zeige(None if f._ergebnisnetz is None else f._ergebnisnetz.parent)
        if not wiedergefunden:
            self.eigenschaften.hide()
            self.eigenschaftrolle.hide()
            self._ausgewaehlt = None
        blockiert.unblock()

    def _laufstand(self) -> tuple[object, int]:
        """Ändert sich, sobald ein Laufordner dazukommt oder wegfällt (ein `stat` je Takt)."""
        projekt = self.f._projektdatei
        if projekt is None:
            return None, 0
        try:
            return projekt, pdatei.ergebnisordner(projekt).stat().st_mtime_ns
        except OSError:
            return projekt, 0

    def _laufgruppe(self) -> None:
        """Alle Läufe des Projekts, der neueste oben, der gezeigte fett."""
        f = self.f
        gezeigt = None if f._ergebnisnetz is None else f._ergebnisnetz.parent
        try:
            laeufe = [] if f._projektdatei is None else pdatei.lies_laeufe(f._projektdatei)
        except (OSError, ValueError):
            laeufe = []  # beim Öffnen meldet das Fenster eine kaputte Datei selbst
        if not laeufe and gezeigt is None:
            return
        gruppe = QtWidgets.QTreeWidgetItem(self.baum, [uebersetze("Ergebnis")])
        for lauf in reversed(laeufe):
            text = laufname(lauf.name, lauf.angelegt, lies_kennzahlen(lauf.ordner))
            eintrag = QtWidgets.QTreeWidgetItem(gruppe, [text])
            eintrag.setToolTip(
                0, f"{text}\n{lauf.ordner.name}, {uebersetze(lauf.urteil or 'ohne Urteil')}"
            )
            if not lauf.hat_ergebnis:
                eintrag.setText(0, f"{text} · {uebersetze('ohne Ergebnis')}")
                eintrag.setDisabled(True)
                continue
            eintrag.setData(0, ROLLE_LAUF, str(lauf.ordner))
            if lauf.ordner == gezeigt:
                schrift = eintrag.font(0)
                schrift.setBold(True)
                eintrag.setFont(0, schrift)
        if not laeufe:  # eine Konfiguration ohne Projektdatei hat nur das gezeigte Ergebnis
            QtWidgets.QTreeWidgetItem(gruppe, [gezeigt.name])
        gruppe.setExpanded(True)

    def laeufe_neu_zeigen(self) -> None:
        """Nach einem neuen Namen: Er ändert nichts, woran die Übersicht es merken könnte."""
        self._kennung = None
        self.aktualisiere()

    def _lauf_angeklickt(self, eintrag: QtWidgets.QTreeWidgetItem, _spalte: int = 0) -> None:
        """Zeigt den Lauf; nicht während einer Rechnung (wie der Knopf „Läufe ...“)."""
        ordner = eintrag.data(0, ROLLE_LAUF)
        if ordner is None or not self.f._laeufe_aktion.isEnabled():
            return
        ziel = Path(ordner)
        self.phasen.setCurrentIndex(2)
        if self.f._ergebnisnetz is not None and self.f._ergebnisnetz.parent == ziel:
            # Schon geladen (auch beim Doppelklick): nur zurück zur Ansicht des Ergebnisses.
            wahl = self.f._ansichtswahl
            wahl.setCurrentIndex(max(0, wahl.findData("Ergebnis")))
            return
        # Erst nach dem Klick: Das Zeigen baut den Baum neu auf, samt diesem Eintrag.
        QtCore.QTimer.singleShot(0, lambda: self.f._zeige_ergebnis(ziel))

    def _auswahl(
        self,
        eintrag: QtWidgets.QTreeWidgetItem | None,
        vorher: QtWidgets.QTreeWidgetItem | None,
    ) -> None:
        self.eigenschaften.hide()
        self.eigenschaftrolle.hide()
        if eintrag is None:
            return
        zeile = eintrag.data(0, QtCore.Qt.ItemDataRole.UserRole)
        if zeile is not None:
            self.details.setText(uebersetze(ART_NAMEN[zeile.art]) + " · " + zeile.name)
            self.details.setToolTip(uebersetze(zeile.beschreibung))
            self._ausgewaehlt = (zeile.art, zeile.name)
            self._editor_kennung = self._eintrag_stand(self._ausgewaehlt)
            self.name.setText(zeile.name)
            form = self.eigenschaften.layout()
            # Nur die Felder der Lastart; vereint ein Eintrag mehrere (aus der Datei), alle.
            unter = unterart_von(zeile)

            def zeigt(art: str) -> bool:
                return zeile.ist_kraft and unter in (None, art)

            masse = zeile.masse_g is not None
            form.setRowVisible(self.lastfall, zeile.ist_kraft and not masse)
            self.masse.setze_einheit(self.f._einheiten.einheit("masse"))
            form.setRowVisible(self.masse, masse)
            self.masse.setze_intern((zeile.masse_g or 0.0) * eh.GRAMM_IN_T)
            for i, feld in enumerate(self.schwerpunkt):
                feld.setze_einheit(self.f._einheiten.einheit("laenge"))
                form.setRowVisible(feld, masse)
                feld.setze_intern(float(zeile.angriffspunkt_mm[i]) if masse else 0.0)
            form.setRowVisible(self.starr, masse)
            self.starr.setChecked(zeile.verbindet_starr)
            self.lastfall.setValue(zeile.lastfall or 1)
            for i, feld in enumerate(self.komponenten):
                feld.setze_einheit(self.f._einheiten.einheit("kraft"))
                form.setRowVisible(feld, zeigt("kraft"))
                feld.setze_intern(0.0 if zeile.kraft_N is None else zeile.kraft_N[i])
            form.setRowVisible(self.lagerwahl, zeile.art == "lager")
            if zeile.art == "lager":
                self.lagerwahl.setze(
                    zeile.richtungen, zeile.ist_bohrungslager, gleitachse(zeile.quelle.auswahlen)
                )
            for i, feld in enumerate(self.federwerte):
                form.setRowVisible(feld, zeile.ist_feder)
                feld.setValue(0 if zeile.steifigkeit_N_mm is None else zeile.steifigkeit_N_mm[i])
            self.druck.setze_einheit(self.f._einheiten.einheit("spannung"))
            form.setRowVisible(self.druck, zeigt("druck"))
            self.druck.setze_intern(zeile.druck_MPa or 0.0)
            form.setRowVisible(
                self.torsion, zeigt("torsion") and zeile.quelle.auswahl.art == "zylinder"
            )
            self.torsion.setze_intern(zeile.torsion_Nmm or 0.0)
            moment = zeile.moment_Nmm
            if moment is None and zeile.ist_kraft:
                moment = zeile.quelle.moment_Nmm
            for i, feld in enumerate(self.momente):
                form.setRowVisible(
                    feld, zeigt("moment") or (zeigt("kraft") and bool(np.any(moment)))
                )
                feld.setze_intern(0.0 if moment is None else moment[i])
            self.offset.setze_einheit(self.f._einheiten.einheit("laenge"))
            form.setRowVisible(self.offset, zeile.offset_mm is not None)
            self.offset.setze_intern(zeile.offset_mm or 0.0)
            self.eigenschaften.show()
            self.eigenschaftrolle.show()
        else:
            self._ausgewaehlt = None

    def _eintrag_stand(self, schluessel) -> str | None:
        """Der Stand eines Eintrags (Art, Name) als Text, `None`, wenn es ihn nicht gibt."""
        if schluessel is None or self.f.konfiguration is None:
            return None
        for z in zeilen_aus(self.f.aktuelle_konfiguration()):
            if (z.art, z.name) == schluessel:
                return repr(z)
        return None

    def _eigenschaften_uebernehmen(self) -> None:
        if self._ausgewaehlt is None:
            return
        k = self.f.aktuelle_konfiguration()
        # Nur der gewählte Eintrag zählt; eine Änderung anderswo (Voxelkante, anderer Eintrag)
        # verwarf sonst die Eingabe hier (Audit B24).
        if self._eintrag_stand(self._ausgewaehlt) != self._editor_kennung:
            QtWidgets.QMessageBox.information(
                self.f,
                uebersetze("Eigenschaften"),
                uebersetze("Die Aufgabe wurde geändert. Wähle den Eintrag erneut aus."),
            )
            return
        zeilen = deepcopy(zeilen_aus(k))
        zeile = next(z for z in zeilen if (z.art, z.name) == self._ausgewaehlt)
        alter_name = zeile.name
        zeile.name = self.name.text().strip()
        # Die zugeordneten Zonen (`<Name>_zone*`) wandern mit, wie beim Bearbeiten im Fenster
        # (Audit B18, 04.12.2026: sonst wechselte ihre Farbe auf Grün und sie blieben beim
        # späteren Löschen übrig).
        if zeile.name != alter_name and zeile.art in ("lager", "feder", "kraft"):
            zugeordnet = set(zonen_zu(alter_name, (z.name for z in zeilen if z.ist_zone)))
            for z in zeilen:
                if z.ist_zone and z.name in zugeordnet:
                    z.name = zeile.name + z.name[len(alter_name) :]
        if zeile.masse_g is not None:
            zeile.masse_g = round(self.masse.intern() / eh.GRAMM_IN_T, 9)
            zeile.angriffspunkt_mm = np.asarray([feld.intern() for feld in self.schwerpunkt])
            zeile.verbindet_starr = self.starr.isChecked()
        elif zeile.ist_kraft:
            zeile.lastfall = self.lastfall.value()
            zeile.kraft_N = np.asarray([feld.intern() for feld in self.komponenten])
            zeile.druck_MPa = self.druck.intern() or None
            zeile.torsion_Nmm = self.torsion.intern() or None
            zeile.moment_Nmm = np.asarray([feld.intern() for feld in self.momente])
        if zeile.art == "lager":
            zeile.richtungen = self.lagerwahl.richtungen()
        if zeile.ist_feder:
            zeile.steifigkeit_N_mm = np.asarray([feld.value() for feld in self.federwerte])
        if zeile.offset_mm is not None:
            zeile.offset_mm = self.offset.intern()
        try:
            neu = uebernimm(k, zeilen)
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(
                self.f, uebersetze("Eigenschaften"), uebersetze(str(fehler))
            )
            return
        self.f.konfiguration = neu
        self.f._neue.clear()
        self.f._veraltet = True
        self.f._definitionen_neu_zeigen()
        self._ausgewaehlt = (zeile.art, zeile.name)
        self._editor_kennung = self._eintrag_stand(self._ausgewaehlt)
        self._kennung = None
        self.aktualisiere()

    def _eintrag_oeffnen(self, eintrag: QtWidgets.QTreeWidgetItem, spalte: int) -> None:
        if eintrag.data(0, ROLLE_LAUF) is not None:
            self._lauf_angeklickt(eintrag)
            return
        allgemein = eintrag.data(0, ROLLE_ALLGEMEIN)
        if allgemein is not None:
            # Erst nach dem Klick: Der Dialog baut den Baum neu auf, samt diesem Eintrag.
            if allgemein.startswith(BESCHLEUNIGUNG):
                name = allgemein.removeprefix(BESCHLEUNIGUNG)
                QtCore.QTimer.singleShot(0, lambda: self.f._beschleunigung_festlegen(name))
            else:
                QtCore.QTimer.singleShot(0, getattr(self.f, f"_{allgemein}_festlegen"))
            return
        if eintrag.data(0, QtCore.Qt.ItemDataRole.UserRole) is not None:
            self._auswahl(eintrag, None)
            self.name.setFocus()
            self.name.selectAll()

    def _auswahl_loeschen(self) -> None:
        gewaehlt = {
            (zeile.art, zeile.name)
            for item in self.baum.selectedItems()
            if (zeile := item.data(0, QtCore.Qt.ItemDataRole.UserRole)) is not None
        }
        allgemein = {
            art
            for item in self.baum.selectedItems()
            if (art := item.data(0, ROLLE_ALLGEMEIN)) is not None
        }
        if not (gewaehlt or allgemein) or self.f.konfiguration is None:
            return
        k = self.f.aktuelle_konfiguration()
        k = replace(
            k,
            beschleunigungen=tuple(
                b for b in k.beschleunigungen if BESCHLEUNIGUNG + b.name not in allgemein
            ),
            **dict.fromkeys(allgemein & ALLGEMEINE.keys()),
        )
        zonen = set()
        for art, name in gewaehlt:
            if art in ("lager", "feder", "kraft"):
                zonen.update(zonen_zu(name, (g.name for g in k.geschuetzt)))
        zeilen = [
            z
            for z in zeilen_aus(k)
            if (z.art, z.name) not in gewaehlt and not (z.ist_zone and z.name in zonen)
        ]
        try:
            neu = uebernimm(k, zeilen)
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(
                self.f, uebersetze("Auswahl löschen"), uebersetze(str(fehler))
            )
            return
        self.f.konfiguration = neu
        self.f._neue.clear()
        self.f._veraltet = True
        self.f._definitionen_neu_zeigen()
        self._kennung = None
        self.aktualisiere()
