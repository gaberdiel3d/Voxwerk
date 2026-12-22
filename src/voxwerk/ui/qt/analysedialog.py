# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Dialog der Schnellanalyse: Sicherheitsfaktor wählen, rechnen, Diagramm ansehen.

Entscheidung des Nutzers vom 19.11.2026: **ein Knopf** (er ersetzt den vorgemerkten Knopf „kleinste
Masse"), **Sicherheitsfaktor mit der Voreinstellung 2**, frei änderbar, nicht unter 1, und als
Anzeige **eine Linie**, die zu jedem Faktor die größte mögliche Reduktion zeigt
(`analyse/diagramm.py`).

Gerechnet wird in `analyse/ablauf.py` -- demselben Weg wie `voxwerk analysiere`, hier nur im eigenen
Faden (`AnalyseWerk`), damit das Fenster nicht einfriert. Ändert sich der Faktor **nach** der
Rechnung, entstehen Satz und Diagramm sofort neu: Die Kurve R(V) und F stehen fest, nur die Grenze
`1 / Faktor` wandert. Eine neue Rechnung braucht es nur, wenn beim ersten Faktor schon der volle
Entwurfsraum nicht hielt (dann wurde nichts gerechnet).
"""

from __future__ import annotations

import tempfile
from dataclasses import replace
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk.analyse.ablauf import SICHERHEIT_STANDARD, Analyseergebnis, analysiere
from voxwerk.analyse.diagramm import zeichne_diagramm
from voxwerk.analyse.schnell import bestimme_haltegrenze, haltegrenze_voll_zu_hoch
from voxwerk.analyse.speicher import analyse_pfad, schreibe_analyse
from voxwerk.fehlerprotokoll import ist_erwartet, protokoll_hinweis
from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.qt.stil import festbreite
from voxwerk.ui.sprache import uebersetze, vorlage


def zusatztext(ergebnis, laenge: eh.Einheit) -> str:
    """Die Zeile unter dem Satz: Auslastung, Gitter, Kurzläufe, Rechenzeit.

    Mit dem eingestellten Dezimalzeichen und in der Längeneinheit (Audit B37, 05.12.2026).
    """
    return vorlage(
        "\nF = {f} am Gitter {gitter}; Kurzläufe auf {kante} ({n} Elemente), {s} s.",
        f=zahlen.zahl(ergebnis.auslastung_voll, 3),
        gitter=zahlen.kurz(eh.nach_anzeige(ergebnis.auslastung_voll_gitter_mm, laenge))
        + f" {laenge.name}",
        kante=eh.formatiere(ergebnis.voxelkante_mm, laenge, 0.01),
        n=zahlen.ganzzahl(ergebnis.elemente),
        s=zahlen.zahl(ergebnis.sekunden, 0),
    )


FADEN_HINWEIS = "Die Analyse läuft; sie dauert je nach Bauteil ein bis fünf Minuten."

BILD_BREITE_MAX = 740
"""Größte Breite des Diagramms im Dialog in Pixeln (das Fenster ist mindestens 780 breit)."""


class AnalyseWerk(QtCore.QThread):
    """Rechnet die Schnellanalyse im eigenen Faden und meldet über Signale."""

    meldung = QtCore.Signal(str)
    fertig = QtCore.Signal(object)
    """Das `Analyseergebnis`."""

    gescheitert = QtCore.Signal(str)
    """Der Grund in Worten."""

    def __init__(
        self,
        konfigurationsdatei: Path,
        sicherheit: float,
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._datei = Path(konfigurationsdatei)
        self._sicherheit = float(sicherheit)

    def run(self) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        from voxwerk.config.lesen import lies_konfiguration

        try:
            erg = analysiere(
                lies_konfiguration(self._datei),
                sicherheit=self._sicherheit,
                melde=self.meldung.emit,
            )
        except Exception as fehler:  # noqa: BLE001 -- der Faden darf nichts durchlassen
            self.gescheitert.emit(
                str(fehler)
                if ist_erwartet(fehler)
                else f"{type(fehler).__name__}: {fehler}{protokoll_hinweis(fehler)}"
            )
            return
        self.fertig.emit(erg)


class AnalyseDialog(QtWidgets.QDialog):
    """Faktor, Knopf „Rechnen", Satz und Diagramm."""

    ergebnis_geaendert = QtCore.Signal(object)
    """Das Analyseergebnis mit dem angezeigten Faktor (für die Warnung vor dem Generieren)."""

    def __init__(
        self,
        konfigurationsdatei: Path,
        parent: QtWidgets.QWidget | None = None,
        werkstoff_faktor: float | None = None,
        laenge: eh.Einheit | None = None,
    ) -> None:
        super().__init__(parent)
        self._laenge = laenge or eh.einheit("laenge", "mm")
        self.setWindowTitle("Schnellanalyse: Wie viel Material kann weg?")
        self.setMinimumWidth(780)
        self._datei = Path(konfigurationsdatei)
        self._werk: AnalyseWerk | None = None
        self._ergebnis: Analyseergebnis | None = None
        self._rechnet = False

        anordnung = QtWidgets.QVBoxLayout(self)
        erklaerung = QtWidgets.QLabel(
            "Kurze Optimierungsläufe auf einem groben Gitter schätzen die erreichbare "
            "Gewichtsreduktion unter den angegebenen Lasten. Die Spanne beruht auf "
            "angenommenen Festigkeitswerten. Für den Festigkeitsnachweis ist eine gesonderte "
            "Prüfung erforderlich."
        )
        erklaerung.setWordWrap(True)
        anordnung.addWidget(erklaerung)

        reihe = QtWidgets.QHBoxLayout()
        reihe.addWidget(QtWidgets.QLabel("Sicherheitsfaktor:"))
        self._faktor = QtWidgets.QDoubleSpinBox()
        self._faktor.setDecimals(1)
        self._faktor.setSingleStep(0.1)
        self._faktor.setRange(1.0, 10.0)
        self._faktor.setValue(SICHERHEIT_STANDARD)
        # Erst beim Verlassen oder Enter: Jeder Tastendruck zeichnete sonst das Diagramm und
        # schrieb die Datei (Audit B31, 04.12.2026).
        self._faktor.setKeyboardTracking(False)
        self._faktor.setToolTip(
            "Der Sicherheitsfaktor gibt an, welches Vielfache der angegebenen Last das Bauteil "
            "rechnerisch tragen soll. Bei Faktor 2 wird die doppelte Last angesetzt. Dieser "
            "Wert ersetzt den Sicherheitsfaktor des Werkstoffprofils."
        )
        self._faktor.valueChanged.connect(self._faktor_geaendert)
        reihe.addWidget(self._faktor)
        self._knopf_rechnen = QtWidgets.QPushButton("Rechnen")
        self._knopf_rechnen.clicked.connect(self._rechnen)
        reihe.addWidget(self._knopf_rechnen)
        reihe.addStretch(1)
        anordnung.addLayout(reihe)
        if werkstoff_faktor is not None:
            hinweis = QtWidgets.QLabel(
                f"Der Werkstoff hat den Sicherheitsfaktor {werkstoff_faktor:g}; er gilt im Lauf. "
                "Hier wird er nicht noch einmal aufgeschlagen: Der Faktor oben ersetzt ihn. Bei "
                f"gleichem Wert ({werkstoff_faktor:g}) gilt dasselbe Kriterium wie im Lauf."
            )
            hinweis.setWordWrap(True)
            hinweis.setProperty("rolle", "hinweis")
            anordnung.addWidget(hinweis)

        self._balken = QtWidgets.QProgressBar()
        self._balken.setRange(0, 0)
        self._balken.setVisible(False)
        anordnung.addWidget(self._balken)
        self._protokoll = QtWidgets.QPlainTextEdit()
        festbreite(self._protokoll)
        self._protokoll.setReadOnly(True)
        self._protokoll.setMaximumHeight(90)
        anordnung.addWidget(self._protokoll)

        self._satz = QtWidgets.QLabel("")
        self._satz.setWordWrap(True)
        self._satz.setTextInteractionFlags(QtCore.Qt.TextInteractionFlag.TextSelectableByMouse)
        anordnung.addWidget(self._satz)
        self._bild = QtWidgets.QLabel()
        self._bild.setAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        anordnung.addWidget(self._bild)

        unten = QtWidgets.QHBoxLayout()
        unten.addStretch(1)
        self._knopf_schliessen = QtWidgets.QPushButton("Schließen")
        self._knopf_schliessen.clicked.connect(self.close)
        unten.addWidget(self._knopf_schliessen)
        anordnung.addLayout(unten)

    # ------------------------------------------------------------------ #
    # Rechnen
    # ------------------------------------------------------------------ #

    def _setze_laeuft(self, laeuft: bool) -> None:
        self._rechnet = laeuft
        self._knopf_rechnen.setEnabled(not laeuft)
        self._knopf_schliessen.setEnabled(not laeuft)
        self._faktor.setEnabled(not laeuft)
        self._balken.setVisible(laeuft)
        if laeuft:
            self._satz.setText(uebersetze(FADEN_HINWEIS))

    def _rechnen(self) -> None:
        if self._rechnet:
            return
        self._protokoll.clear()
        self._ergebnis = None
        self._bild.clear()
        self._setze_laeuft(True)
        self._werk = AnalyseWerk(self._datei, self._faktor.value(), self)
        self._werk.meldung.connect(self._protokolliere)
        self._werk.fertig.connect(self._fertig)
        self._werk.gescheitert.connect(self._gescheitert)
        self._werk.start()

    def _protokolliere(self, zeile: str) -> None:
        self._protokoll.appendPlainText(uebersetze(zeile.rstrip()))

    def _fertig(self, ergebnis: Analyseergebnis) -> None:
        self._setze_laeuft(False)
        self._ergebnis = ergebnis
        self._zeige(ergebnis)

    def _gescheitert(self, grund: str) -> None:
        self._setze_laeuft(False)
        self._satz.setText(uebersetze(f"Die Analyse ist gescheitert: {grund}"))
        self._bild.clear()

    # ------------------------------------------------------------------ #
    # Anzeige
    # ------------------------------------------------------------------ #

    def _faktor_geaendert(self, faktor: float) -> None:
        """Satz und Diagramm zum neuen Faktor, ohne neue Rechnung (wo es geht)."""
        e = self._ergebnis
        if e is None or self._rechnet:
            return
        if not e.stuetzpunkte:
            # Beim ersten Faktor hielt schon der volle Raum nicht, es wurde nichts gerechnet.
            if faktor * e.auslastung_voll < 1.0:
                self._satz.setText(
                    uebersetze(
                        "Für diesen Faktor liegen keine Kurzläufe vor. Bitte Rechnen drücken."
                    )
                )
                self._bild.clear()
                # Die gespeicherte Analyse gehört zum alten Faktor und gilt nicht mehr: weder im
                # Bericht noch für die Warnung vor dem Generieren (Audit B31).
                analyse_pfad(self._datei).unlink(missing_ok=True)
                self.ergebnis_geaendert.emit(None)
            else:
                self._zeige(
                    replace(
                        e,
                        sicherheit=faktor,
                        haltegrenze=haltegrenze_voll_zu_hoch(e.auslastung_voll, faktor),
                    )
                )
            return
        neu = replace(
            e,
            sicherheit=faktor,
            haltegrenze=bestimme_haltegrenze(
                list(e.stuetzpunkte), e.auslastung_voll, sicherheit=faktor
            ),
        )
        self._zeige(neu)

    def _zeige(self, ergebnis: Analyseergebnis) -> None:
        self.ergebnis_geaendert.emit(ergebnis)
        self._schreibe(ergebnis)
        self._satz.setText(
            uebersetze(ergebnis.haltegrenze.text) + zusatztext(ergebnis, self._laenge)
        )
        if not ergebnis.grenzen:
            self._bild.clear()
            return
        with tempfile.TemporaryDirectory() as ordner:
            pfad = Path(ordner) / "linie.png"
            zeichne_diagramm(ergebnis, pfad)
            bild = QtGui.QPixmap(str(pfad))
        # Auf die Breite des Fensters skalieren: Das Diagramm ist 840 Pixel breit, das Fenster
        # mindestens 780 (sonst wird es an den Rändern abgeschnitten).
        if bild.width() > BILD_BREITE_MAX:
            bild = bild.scaledToWidth(
                BILD_BREITE_MAX, QtCore.Qt.TransformationMode.SmoothTransformation
            )
        self._bild.setPixmap(bild)
        self.adjustSize()

    def _schreibe(self, ergebnis: Analyseergebnis) -> None:
        """Legt die angezeigte Analyse neben die Konfiguration (für den Bericht des Laufs)."""
        if self._datei.parent.is_dir():
            try:
                schreibe_analyse(analyse_pfad(self._datei), ergebnis)
            except OSError as fehler:
                self._protokolliere(f"Die Analyse konnte nicht gespeichert werden: {fehler}")

    def closeEvent(self, ereignis: QtGui.QCloseEvent) -> None:  # noqa: N802 -- Qt gibt den Namen vor
        """Während der Rechnung nicht schließen: Der Faden lässt sich nicht sauber abbrechen."""
        if self._rechnet:
            ereignis.ignore()
            return
        super().closeEvent(ereignis)

    def reject(self) -> None:
        """Esc ruft `reject` direkt und umgeht `closeEvent` (Audit B3); auch hier sperren."""
        if self._rechnet:
            return
        super().reject()
