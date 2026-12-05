# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein Projekt, ein Fenster: Ist ein Projekt schon offen, kommt sein Fenster nach vorn.

**Anlass (14.11.2026).** Ein zweiter Doppelklick auf eine `.sopt`, die schon offen ist, öffnete
ein zweites Fenster (vom Nutzer bestätigt). Beide Prozesse teilen sich den Arbeitsordner des
Projekts und die Läufe: Das zweite Öffnen entpackt das Projekt neu (`projektdatei.oeffne_projekt`
ersetzt den Arbeitsordner), und rechnen beide, vergeben sie dieselbe Lauf-Nummer.

**Wie.** Jedes Fenster, das ein Projekt offen hat, lauscht auf einem lokalen Kanal (`QLocalServer`,
unter Windows eine benannte Pipe), dessen Name aus dem Pfad des Projekts folgt. Ein neu gestarteter
Prozess fragt zuerst dort nach (`melde`): Antwortet jemand, bekommt er die Anfrage "anzeigen", das
Fenster kommt nach vorn, und der neue Prozess beendet sich leise. Andere Projekte haben andere Namen
und öffnen ihr eigenes Fenster.

**Grenzen, nicht verschwiegen.** (1) Zwei Prozesse, die in derselben Sekunde starten, können sich
verpassen (der erste lauscht noch nicht); die Wache beginnt deshalb ganz früh, noch vor dem Aufbau
des Fensters. (2) Stürzt ein Prozess ab, verschwindet sein Kanal mit ihm; ein Rest wird beim
nächsten Lauschen entfernt. (3) Windows erlaubt einem Prozess nicht immer, sich in den Vordergrund
zu holen; deshalb erlaubt der neue Prozess es ausdrücklich (`AllowSetForegroundWindow`), und das
Fenster blinkt in der Taskleiste, falls es trotzdem nicht klappt.
"""

from __future__ import annotations

import hashlib
import os
import sys
from pathlib import Path

from PySide6 import QtCore, QtNetwork

ANFRAGE = b"anzeigen"
"""Das einzige Wort, auf das die Wache hört; alles andere wird ignoriert."""

ANTWORT = b"ok"
"""Die Bestätigung: Erst sie macht aus "ich habe geschrieben" ein "es ist angekommen"."""

PRAEFIX = "voxwerk-projekt-"


def servername(projekt: Path | str) -> str:
    """Der Name des Kanals zu einem Projekt: aus dem aufgelösten, großgeschriebenen-egalen Pfad.

    `resolve` und `normcase` machen aus `a/../b.sopt`, `B.SOPT` und `b.sopt` (Windows kennt keinen
    Unterschied) denselben Namen; der Hash hält ihn kurz und frei von Sonderzeichen.
    """
    pfad = os.path.normcase(str(Path(projekt).resolve()))
    return PRAEFIX + hashlib.sha1(pfad.encode("utf-8")).hexdigest()[:16]


def _erlaube_vordergrund() -> None:
    """Dem Prozess des offenen Fensters erlauben, sich nach vorn zu holen (nur Windows)."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
    except (AttributeError, OSError):
        pass


class Instanzwache(QtCore.QObject):
    """Lauscht für das Projekt, das ein Fenster offen hat, und meldet Anfragen."""

    angefragt = QtCore.Signal()
    """Ein anderer Start wollte dieses Projekt öffnen: Das Fenster soll nach vorn."""

    def __init__(self, eltern: QtCore.QObject | None = None) -> None:
        super().__init__(eltern)
        self._server: QtNetwork.QLocalServer | None = None
        self._name: str | None = None

    def bewache(self, projekt: Path | str | None) -> None:
        """Lauscht für dieses Projekt (ein früheres wird freigegeben); `None` gibt alles frei.

        Dasselbe Projekt noch einmal ändert nichts (kein Loch im Lauschen).
        """
        name = servername(projekt) if projekt is not None else None
        if name == self._name and self._server is not None:
            return
        self._schliesse()
        if name is None:
            return
        QtNetwork.QLocalServer.removeServer(name)  # Rest eines abgestürzten Prozesses
        server = QtNetwork.QLocalServer(self)
        if not server.listen(name):
            return  # ohne Wache funktioniert alles wie vorher, nur ohne den Schutz
        server.newConnection.connect(self._neue_verbindung)
        self._server, self._name = server, name

    def bewacht(self, projekt: Path | str) -> bool:
        """Lauscht diese Wache selbst gerade für dieses Projekt? (Dann ist es unser eigenes.)"""
        return self._server is not None and self._name == servername(projekt)

    def _schliesse(self) -> None:
        if self._server is not None:
            for verbindung in self._server.findChildren(QtNetwork.QLocalSocket):
                verbindung.abort()  # offene Verbindungen nicht dem Zufall überlassen
                verbindung.deleteLater()
            self._server.close()
            self._server.deleteLater()
        self._server, self._name = None, None

    def _neue_verbindung(self) -> None:
        server = self._server
        while server is not None and server.hasPendingConnections():
            verbindung = server.nextPendingConnection()
            verbindung.readyRead.connect(lambda v=verbindung: self._gelesen(v))
            verbindung.disconnected.connect(verbindung.deleteLater)
            if verbindung.bytesAvailable():
                self._gelesen(verbindung)

    def _gelesen(self, verbindung: QtNetwork.QLocalSocket) -> None:
        # Zeilenweise: Eine Anfrage kann in mehreren Stücken ankommen; ohne Zeilenende bleibt der
        # Anfang im Puffer, bis der Rest da ist (Audit B26, 04.12.2026).
        while verbindung.canReadLine():
            if bytes(verbindung.readLine()).strip() == ANFRAGE:
                verbindung.write(ANTWORT + b"\n")  # erst bestätigen, dann anzeigen
                verbindung.flush()
                self.angefragt.emit()

    @staticmethod
    def melde(projekt: Path | str, wartezeit_ms: int = 400, antwortzeit_ms: int = 2000) -> bool:
        """Fragt, ob das Projekt in einem anderen Fenster offen ist, und holt es nach vorn.

        **Erst die Bestätigung zählt.** Wer schreibt und sofort trennt, verliert die Nachricht
        (gemessen: der Server sah eine Verbindung mit 0 Bytes und dann das Ende). Deshalb wartet
        der Aufrufer auf "ok".

        Returns:
            Wahr, wenn dort jemand lauscht und bestätigt hat; falsch, wenn es den Kanal nicht gibt
            (sofort) oder niemand antwortet (dann öffnet der Aufrufer ein eigenes Fenster).
        """
        verbindung = QtNetwork.QLocalSocket()
        verbindung.connectToServer(servername(projekt))
        if not verbindung.waitForConnected(wartezeit_ms):
            return False
        _erlaube_vordergrund()
        verbindung.write(ANFRAGE + b"\n")
        verbindung.flush()
        bestaetigt = False
        # Das Ergebnis von `waitForBytesWritten` zählt nicht: Es ist falsch, wenn nichts mehr zu
        # schreiben war (gemessen), und das ist der Normalfall. Entscheidend ist die Antwort. Sie
        # kann schon da sein (dann gibt es kein weiteres `readyRead`): erst nachsehen, dann warten.
        verbindung.waitForBytesWritten(wartezeit_ms)
        # Bis eine ganze Zeile da ist: Auch die Antwort kann geteilt ankommen (Audit B26).
        ende = QtCore.QDeadlineTimer(antwortzeit_ms)
        while not verbindung.canReadLine() and not ende.hasExpired():
            if not verbindung.waitForReadyRead(max(1, ende.remainingTime())):
                break
        if verbindung.canReadLine():
            bestaetigt = bytes(verbindung.readLine()).strip() == ANTWORT
        verbindung.disconnectFromServer()
        return bestaetigt
