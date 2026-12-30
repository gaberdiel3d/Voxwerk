# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Den Lauf in einem eigenen Faden fahren.

Ein Lauf dauert Minuten bis Stunden. Liefe er im Faden der Oberflaeche,
waere das Fenster die ganze Zeit eingefroren -- Windows wuerde es als "reagiert
nicht" melden, und der Nutzer koennte nicht einmal zusehen.

## Was hier **nicht** passiert

Gerechnet wird nicht hier, sondern in `projekt.rechne_projekt` -- demselben
Weg, den `voxwerk rechne` geht. Dieses Modul schiebt ihn in
einen Faden und leitet seine Meldungen als Qt-Signale zurueck. Gaebe es hier
einen zweiten Ablauf, haette das Programm zwei Wahrheiten.

## Warum die Meldungen ueber Signale laufen

Ein Qt-Bedienteil darf **nur** aus dem Faden der Oberflaeche angefasst
werden. Ein Rueckruf, der aus dem Rechenfaden heraus direkt in ein Textfeld
schreibt, geht eine Weile gut und stuerzt dann ab. Signale sind der Weg, den
Qt dafuer vorsieht: Sie werden in die Warteschlange des Zielfadens gelegt.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6 import QtCore

from voxwerk.fehlerprotokoll import ist_erwartet, protokoll_hinweis


class Laufwerk(QtCore.QThread):
    """Faehrt `rechne_projekt` und meldet, was dabei herauskommt."""

    meldung = QtCore.Signal(str)
    """Eine Zeile, wie sie die Kommandozeile ausgeben würde."""

    fortschritt = QtCore.Signal(int, int)
    """Gefahrene und geplante Iterationen -- für den Balken."""

    fertig = QtCore.Signal(int, str)
    """Rückgabewert und Ausgabeordner."""

    gescheitert = QtCore.Signal(str)
    """Die Meldung eines Fehlers, in Worten und nicht als Abbruchspur."""

    voll_reicht_nicht = QtCore.Signal(str)
    """Schon das Bauteil ohne Gewichtsreduktion hält nicht. Der Faden wartet auf `antworte`."""

    abgelehnt = QtCore.Signal()
    """Nach `antworte(False)`: Es wurde nicht gerechnet."""

    def __init__(
        self,
        konfigurationsdatei: Path,
        ausgabe: Path,
        *,
        iterationen: int | None = None,
        kein_nachweis: bool = False,
        kein_original: bool = False,
        resonanzen: int = 0,
        resonanz_bis_Hz: float = 0.0,
        knicken: bool = False,
        ueberschreiben: bool = False,
        speicher_ignorieren: bool = False,
        fertigstellen_aus: Path | None = None,
        warmstart_aus: Path | None = None,
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._datei = Path(konfigurationsdatei)
        # Neu fertigstellen: der Ordner des Laufs, dessen Entwurf ohne neue Optimierung fertig wird.
        self._fertigstellen_aus = fertigstellen_aus
        # Weiter mit neuen Werten: der Ordner des Laufs, ab dessen Optimiererstand gerechnet wird.
        self._warmstart_aus = warmstart_aus
        self._ausgabe = Path(ausgabe)
        self._iterationen = iterationen
        # Trotz zu wenig freiem Speicher rechnen (Windows lagert dann aus): erst nach einer
        # ausdruecklichen Frage im Fenster, nie von selbst.
        self._speicher_ignorieren = speicher_ignorieren
        # **Der Vorschaulauf.** Der unabhaengige Nachweis am
        # Tetraedernetz kostet am Bauteil aus `examples` bei 3 mm
        # 442 von 827 Sekunden -- mehr als die Haelfte. Wer eine
        # Topologie ansehen will, braucht ihn nicht; wer ein Bauteil
        # abnimmt, sehr wohl. Voreingestellt ist deshalb der volle Lauf.
        self._kein_nachweis = kein_nachweis
        # Die Spannung am Original (zweite Netzrechnung, nur für die Ansicht) lässt sich einzeln
        # abwählen; sie kostet etwa so viel wie der Nachweis am optimierten Teil.
        self._kein_original = kein_original
        self._resonanzen = resonanzen
        self._resonanz_bis_Hz = resonanz_bis_Hz
        self._knicken = knicken
        self._ueberschreiben = ueberschreiben
        self._antwort_da = threading.Event()
        self._trotzdem = False

    def antworte(self, trotzdem: bool) -> None:
        """Ob trotz `voll_reicht_nicht` gerechnet wird."""
        self._trotzdem = trotzdem
        self._antwort_da.set()

    def _frage(self, text: str) -> bool:
        self._antwort_da.clear()
        self.voll_reicht_nicht.emit(text)
        self._antwort_da.wait()
        return self._trotzdem

    def _laufangaben(self) -> dict[str, Any]:
        """Was ein einzelner Lauf und jede Runde von „So leicht wie möglich“ gemeinsam haben."""
        return dict(
            iterationen=self._iterationen,
            kein_nachweis=self._kein_nachweis,
            kein_original=self._kein_original,
            resonanzen=self._resonanzen,
            resonanz_bis_Hz=self._resonanz_bis_Hz,
            knicken=self._knicken,
            ueberschreiben=self._ueberschreiben,
            speicher_ignorieren=self._speicher_ignorieren,
            melde=self.meldung.emit,
        )

    def run(self) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        from voxwerk import prioritaet
        from voxwerk.optimize import Konstanten
        from voxwerk.projekt import LaufAbgelehnt, rechne_projekt

        geplant = Konstanten().max_iterationen if self._iterationen is None else self._iterationen

        def je_iteration(zeile) -> None:
            self.fortschritt.emit(int(zeile.iteration), geplant)

        try:
            # Mit niedrigerer Priorität, damit der PC bedienbar bleibt (M8-Test, 24.11.2026).
            with prioritaet.niedrige_prioritaet():
                code = rechne_projekt(
                    self._datei,
                    self._ausgabe,
                    je_iteration=je_iteration,
                    fertigstellen_aus=self._fertigstellen_aus,
                    warmstart_aus=self._warmstart_aus,
                    bei_voll=self._frage,
                    **self._laufangaben(),
                )
        except LaufAbgelehnt:
            self.abgelehnt.emit()
            return
        except Exception as fehler:  # noqa: BLE001 -- der Faden darf nichts durchlassen
            # **Ein Fehler im Faden darf das Programm nicht mitnehmen.** Eine
            # Ausnahme, die aus `run` herausfliegt, beendet den Faden ohne
            # Nachricht; der Nutzer saehe ein Fenster, das einfach nichts mehr
            # tut. Also abfangen und als Satz weitergeben.
            self.gescheitert.emit(f"{type(fehler).__name__}: {fehler}{protokoll_hinweis(fehler)}")
            return
        self.fertig.emit(int(code), str(self._ausgabe))


class Suchwerk(Laufwerk):
    """Fährt „So leicht wie möglich“ (`voxwerk.leichtsuche`): mehrere Läufe hintereinander."""

    runde = QtCore.Signal(int)
    """Die Nummer der Runde, die gerade beginnt."""

    gefunden = QtCore.Signal(object)
    """Das `Suchergebnis`; ersetzt `fertig`."""

    def __init__(
        self, konfigurationsdatei: Path, ordner_fuer: Callable[[int], Path], **angaben: Any
    ) -> None:
        super().__init__(konfigurationsdatei, Path(konfigurationsdatei).parent, **angaben)
        self._ordner_fuer = ordner_fuer
        self._beendet = threading.Event()
        self.ordner: list[Path] = []
        """Die Ordner der begonnenen Runden."""

    def beende(self) -> None:
        """Bricht die laufende Optimierung bei der nächsten Iteration ab; ein laufender Nachweis
        wird noch fertig. Das beste Ergebnis bis dahin bleibt."""
        self._beendet.set()

    def run(self) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        from voxwerk import prioritaet
        from voxwerk.leichtsuche import suche_leichtestes
        from voxwerk.optimize import Konstanten

        geplant = Konstanten().max_iterationen if self._iterationen is None else self._iterationen
        beginn: list[int] = []  # Weitergerechnet zählt die Iteration ab dem Anfang der alten Runde

        def ordner_fuer(nummer: int) -> Path:
            beginn.clear()
            ordner = Path(self._ordner_fuer(nummer))
            self.ordner.append(ordner)
            self.runde.emit(nummer)
            return ordner

        def je_iteration(zeile) -> None:
            if not beginn:
                beginn.append(int(zeile.iteration))
            self.fortschritt.emit(int(zeile.iteration) - beginn[0], geplant)

        try:
            with prioritaet.niedrige_prioritaet():
                ergebnis = suche_leichtestes(
                    self._datei,
                    ordner_fuer,
                    je_iteration=je_iteration,
                    beendet=self._beendet.is_set,
                    **self._laufangaben(),
                )
        except Exception as fehler:  # noqa: BLE001 -- der Faden darf nichts durchlassen
            self.gescheitert.emit(f"{type(fehler).__name__}: {fehler}{protokoll_hinweis(fehler)}")
            return
        self.gefunden.emit(ergebnis)


class VollWerk(QtCore.QThread):
    """Rechnet, wie weit sich das voll gefüllte Bauteil verformt (`analyse.verformung_voll_mm`)."""

    fertig = QtCore.Signal(float)
    gescheitert = QtCore.Signal(str)

    def __init__(self, konfigurationsdatei: Path, parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self._datei = Path(konfigurationsdatei)

    def run(self) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        from voxwerk.analyse.ablauf import verformung_voll_mm
        from voxwerk.config.lesen import lies_konfiguration

        try:
            wert = verformung_voll_mm(lies_konfiguration(self._datei))
        except Exception as fehler:  # noqa: BLE001 -- der Faden darf nichts durchlassen
            self.gescheitert.emit(str(fehler))
            return
        self.fertig.emit(wert)


class OriginalWerk(QtCore.QThread):
    """Rechnet die Spannung am Original am Netz (`projekt.rechne_original_spannung`).

    Ohne Optimierung dazwischen: Das Original hängt nur von Bauteil, Lagern, Lasten und Werkstoff
    ab. Wie `Laufwerk` im eigenen Faden, damit das Fenster nicht einfriert; die Meldungen kommen
    als Signale zurück.
    """

    meldung = QtCore.Signal(str)
    fertig = QtCore.Signal(object)
    """Das Feld (`knoten`, `tetraeder`, `werte`)."""

    gescheitert = QtCore.Signal(str)
    """Der Grund in Worten."""

    def __init__(self, konfigurationsdatei: Path, parent: QtCore.QObject | None = None) -> None:
        super().__init__(parent)
        self._datei = Path(konfigurationsdatei)

    def run(self) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        from voxwerk.projekt import rechne_original_spannung

        try:
            feld = rechne_original_spannung(self._datei, melde=self.meldung.emit)
        except Exception as fehler:  # noqa: BLE001 -- der Faden darf nichts durchlassen
            self.gescheitert.emit(
                str(fehler)
                if ist_erwartet(fehler)
                else f"{type(fehler).__name__}: {fehler}{protokoll_hinweis(fehler)}"
            )
            return
        self.fertig.emit(feld)


class StepWerk(QtCore.QThread):
    """Schreibt das Ergebnis als STEP (`step_export.exportiere_ergebnis_step`).

    Dauert etwa eine Minute bei 24.000 Dreiecken und länger bei feinerem
    Gitter; im Faden der Oberfläche würde das Fenster einfrieren.
    """

    meldung = QtCore.Signal(str)
    fertig = QtCore.Signal(str)
    """Der Pfad der geschriebenen Datei."""

    gescheitert = QtCore.Signal(str)

    def __init__(
        self,
        ergebnisordner: Path,
        ziel: Path,
        aufloesung_mm: float,
        parent: QtCore.QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._ordner = Path(ergebnisordner)
        self._ziel = Path(ziel)
        self._aufloesung = float(aufloesung_mm)

    def run(self) -> None:  # noqa: D102 -- Qt gibt den Namen vor
        from voxwerk.step_export import exportiere_ergebnis_step

        try:
            datei = exportiere_ergebnis_step(
                self._ordner, self._ziel, melde=self.meldung.emit, aufloesung_mm=self._aufloesung
            )
        except Exception as fehler:  # noqa: BLE001 -- der Faden darf nichts durchlassen
            self.gescheitert.emit(f"{type(fehler).__name__}: {fehler}{protokoll_hinweis(fehler)}")
            return
        self.fertig.emit(str(datei))
