# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Nach Updates suchen und sie einspielen (Menü Datei, und still beim Start).

Die Arbeit macht `voxwerk.aktualisierung`; hier stehen nur Fäden, Dialoge und Texte.

**Warum `threading` und kein `QThread`:** Die Abfrage kann ohne Netz bis zum Zeitlimit hängen.
Ein laufender `QThread` beim Schließen des Fensters bringt das Programm zum Absturz („QThread:
Destroyed while thread is still running“, Audit B2). Ein Daemon-Faden hält das Beenden nicht auf;
sein Ergebnis kommt über ein Signal in den Faden der Oberfläche. Ist das Fenster dann schon weg,
geht das Signal ins Leere (`RuntimeError`, abgefangen).
"""

from __future__ import annotations

import tempfile
import threading
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from voxwerk import aktualisierung as akt
from voxwerk.ui.sprache import uebersetze, vorlage

START_VERZOEGERUNG_MS = 4000
"""Die stille Prüfung beim Start wartet, bis das Fenster steht."""


class _Bote(QtCore.QObject):
    """Bringt Ergebnisse aus einem Daemon-Faden in den Faden der Oberfläche."""

    gefunden = QtCore.Signal(object, bool)
    gescheitert = QtCore.Signal(str, bool)
    stand = QtCore.Signal(int, int)
    geladen = QtCore.Signal(str)
    nicht_geladen = QtCore.Signal(str)


def _sende(signal: QtCore.SignalInstance, *werte: object) -> None:
    try:
        signal.emit(*werte)
    except RuntimeError:
        pass  # Das Fenster ist inzwischen geschlossen; niemand wartet mehr.


class UpdateDialog(QtWidgets.QDialog):
    """Zeigt die neue Fassung mit Kurzfassung der Änderungen; `exec()` gibt Accepted bei
    „Jetzt aktualisieren“."""

    def __init__(
        self, fassung: akt.Fassung, kann_installieren: bool, parent: QtWidgets.QWidget | None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(uebersetze("Update verfügbar"))
        self.setMinimumWidth(520)
        aufbau = QtWidgets.QVBoxLayout(self)

        kopf = QtWidgets.QLabel(
            vorlage(
                "Voxwerk {neu} ist verfügbar. Installiert ist {alt}.",
                neu=fassung.nummer,
                alt=akt.installierte_fassung(),
            )
        )
        kopf.setWordWrap(True)
        schrift = kopf.font()
        schrift.setBold(True)
        kopf.setFont(schrift)
        aufbau.addWidget(kopf)

        aufbau.addWidget(QtWidgets.QLabel(uebersetze("Was sich geändert hat:")))
        notizen = QtWidgets.QTextBrowser()
        notizen.setOpenExternalLinks(True)
        kurz = akt.kurzfassung(fassung.notizen)
        notizen.setMarkdown(kurz or uebersetze("(Keine Beschreibung im Release.)"))
        notizen.setMinimumHeight(180)
        aufbau.addWidget(notizen)

        seite = QtWidgets.QLabel(
            f'<a href="{fassung.seite}">{uebersetze("Alle Änderungen auf GitHub ansehen")}</a>'
        )
        seite.setOpenExternalLinks(True)
        aufbau.addWidget(seite)

        if not kann_installieren:
            hinweis = QtWidgets.QLabel(
                uebersetze(
                    "Diese Fassung läuft nicht aus dem Setup (zum Beispiel aus dem Quellcode). "
                    "Lade das Update von der Release-Seite oder aktualisiere mit git."
                )
            )
            hinweis.setWordWrap(True)
            aufbau.addWidget(hinweis)

        knoepfe = QtWidgets.QDialogButtonBox()
        self.jetzt = knoepfe.addButton(
            uebersetze("Jetzt aktualisieren"), QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.jetzt.setEnabled(kann_installieren)
        spaeter = knoepfe.addButton(
            uebersetze("Später"), QtWidgets.QDialogButtonBox.ButtonRole.RejectRole
        )
        spaeter.setDefault(not kann_installieren)
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        aufbau.addWidget(knoepfe)


class Aktualisierer(QtCore.QObject):
    """Sucht nach Updates und spielt sie ein; gehört zum Hauptfenster."""

    def __init__(self, fenster: QtWidgets.QMainWindow) -> None:
        super().__init__(fenster)
        self._fenster = fenster
        self._bote = _Bote(self)
        self._bote.gefunden.connect(self._zeige)
        self._bote.gescheitert.connect(self._melde_fehler)
        self._sucht = False
        self._fortschritt: QtWidgets.QProgressDialog | None = None
        self._abbrechen = threading.Event()

    # --- Suchen ---

    def pruefe_beim_start(self) -> None:
        """Still nach einer Weile prüfen, nur in einer Installation aus dem Setup.

        Aus dem Quellcode (Entwicklung, Tests) geht keine Anfrage ins Netz.
        """
        if akt.installationsordner() is None:
            return
        QtCore.QTimer.singleShot(START_VERZOEGERUNG_MS, lambda: self.pruefe(still=True))

    def pruefe(self, still: bool = False) -> None:
        """Fragt GitHub im Hintergrund. `still`: nur melden, wenn es ein Update gibt."""
        if self._sucht:
            return
        self._sucht = True
        bote = self._bote

        def arbeit() -> None:
            try:
                fassung = akt.frage_neueste()
            except (OSError, ValueError) as fehler:
                _sende(bote.gescheitert, str(fehler), still)
            else:
                _sende(bote.gefunden, fassung, still)

        threading.Thread(target=arbeit, name="voxwerk-update-suche", daemon=True).start()

    def _melde_fehler(self, grund: str, still: bool) -> None:
        self._sucht = False
        if still:
            return  # Ohne Netz beim Start keine Meldung.
        QtWidgets.QMessageBox.warning(
            self._fenster,
            uebersetze("Nach Updates suchen"),
            uebersetze(
                "GitHub war nicht erreichbar. Prüfe die Internetverbindung und versuche es später "
                "noch einmal."
            )
            + "\n\n"
            + uebersetze(grund),
        )

    def _zeige(self, fassung: akt.Fassung, still: bool) -> None:
        self._sucht = False
        if not akt.ist_neuer(fassung.nummer, akt.installierte_fassung()):
            if not still:
                QtWidgets.QMessageBox.information(
                    self._fenster,
                    uebersetze("Nach Updates suchen"),
                    vorlage(
                        "Du hast die neueste Fassung ({nummer}).",
                        nummer=akt.installierte_fassung(),
                    ),
                )
            return
        kann = akt.installationsordner() is not None and fassung.setup_url is not None
        dialog = UpdateDialog(fassung, kann, self._fenster)
        if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted and kann:
            self._lade(fassung)

    # --- Herunterladen und installieren ---

    def _lade(self, fassung: akt.Fassung) -> None:
        assert fassung.setup_url is not None and fassung.setup_name is not None
        ziel = akt.download_ziel(Path(tempfile.gettempdir()), fassung.setup_name)
        self._abbrechen.clear()
        fortschritt = QtWidgets.QProgressDialog(
            vorlage("Lade Voxwerk {nummer} herunter ...", nummer=fassung.nummer),
            uebersetze("Abbrechen"),
            0,
            0,
            self._fenster,
        )
        fortschritt.setWindowTitle(uebersetze("Update"))
        fortschritt.setWindowModality(QtCore.Qt.WindowModality.WindowModal)
        fortschritt.setMinimumDuration(0)
        fortschritt.canceled.connect(self._abbrechen.set)
        self._fortschritt = fortschritt

        bote = _Bote(self)
        bote.stand.connect(self._zeige_stand)
        bote.geladen.connect(self._installiere)
        bote.nicht_geladen.connect(self._download_gescheitert)
        abbrechen = self._abbrechen
        url, groesse, summe = fassung.setup_url, fassung.setup_groesse, fassung.setup_sha256

        def arbeit() -> None:
            try:
                datei = akt.lade_herunter(
                    url,
                    ziel,
                    erwartet=groesse,
                    sha256=summe,
                    fortschritt=lambda a, b: _sende(bote.stand, a, b),
                    abbrechen=abbrechen.is_set,
                )
            except OSError as fehler:
                _sende(bote.nicht_geladen, str(fehler))
            else:
                _sende(bote.geladen, str(datei))

        threading.Thread(target=arbeit, name="voxwerk-update-download", daemon=True).start()
        fortschritt.show()

    def _zeige_stand(self, geladen: int, gesamt: int) -> None:
        if self._fortschritt is None:
            return
        if gesamt > 0:
            # In KiB, damit auch große Dateien in den int-Bereich des Balkens passen.
            self._fortschritt.setMaximum(gesamt // 1024)
            self._fortschritt.setValue(geladen // 1024)

    def _schliesse_fortschritt(self) -> None:
        if self._fortschritt is not None:
            self._fortschritt.canceled.disconnect()
            self._fortschritt.close()
            self._fortschritt = None

    def _download_gescheitert(self, grund: str) -> None:
        abgebrochen = self._abbrechen.is_set()
        self._schliesse_fortschritt()
        if abgebrochen:
            return
        QtWidgets.QMessageBox.warning(
            self._fenster,
            uebersetze("Update"),
            uebersetze("Das Update konnte nicht heruntergeladen werden.")
            + "\n\n"
            + uebersetze(grund),
        )

    def _installiere(self, datei: str) -> None:
        self._schliesse_fortschritt()
        antwort = QtWidgets.QMessageBox.question(
            self._fenster,
            uebersetze("Update"),
            uebersetze(
                "Das Update ist heruntergeladen. Voxwerk wird jetzt geschlossen, das Update "
                "installiert und Voxwerk danach neu gestartet. Ungespeicherte Änderungen werden "
                "vorher abgefragt."
            ),
            QtWidgets.QMessageBox.StandardButton.Ok | QtWidgets.QMessageBox.StandardButton.Cancel,
        )
        if antwort != QtWidgets.QMessageBox.StandardButton.Ok:
            return
        # Erst schließen (fragt nach ungespeicherten Änderungen), dann das Setup starten: Sagt der
        # Nutzer beim Schließen "Abbrechen", bleibt alles, wie es ist.
        if not self._fenster.close():
            return
        akt.starte_setup(Path(datei))
        QtGui.QGuiApplication.quit()
