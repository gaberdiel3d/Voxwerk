# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Gesamtstatus eines Laufs: fertig gerechnet ist nicht geprueft.

## Warum es das gibt

`rechne_projekt` gab bis zum 24.10.2026 immer 0 zurueck -- auch wenn der
CAD-Boolean scheiterte, die Festigkeitspruefung nicht lief, Lager und
Kraft das fertige Netz nicht erreichten oder der Nachweis ausfiel. Die
Oberflaeche meldete danach pauschal "Fertig".

**Das fail-soft-Verhalten bleibt.** Nach einem langen Lauf sind Dateien
und Bericht das Wertvolle; ein gescheiterter Nachweis darf sie nicht
wegwerfen. Aber "Rechnung beendet" und "Bauteil geprueft" sind zwei
Zustaende, und bisher gab es nur einen Rueckgabewert fuer beide.

## Die vier Zustaende je Schritt

| Zustand | heisst |
|---|---|
| `bestanden` | gelaufen, nichts gefunden |
| `beanstandet` | gelaufen, etwas gefunden |
| `nicht_ausfuehrbar` | konnte nicht laufen -- Grund steht dabei |
| `nicht_angefordert` | abgewaehlt, etwa mit `--kein-nachweis` |

Der letzte ist **kein Mangel**: Wer den Nachweis abwaehlt, hat das
entschieden. Ein Werkzeug, das die Entscheidung des Nutzers als Fehler
meldet, wird abgeschaltet.

## Was nicht hineingehoert

Die Abweichung des Netznachweises zum Voxelmodell ist **Auskunft**,
keine Beanstandung -- solange die Auswertevorschrift ungeeicht ist,
waere sonst jeder Lauf rot, und ein Signal, das immer leuchtet, ist
keines. Dasselbe gilt fuer die Wechselwirkung der Versagensmoden.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

BESTANDEN = "bestanden"
BEANSTANDET = "beanstandet"
NICHT_AUSFUEHRBAR = "nicht_ausfuehrbar"
NICHT_ANGEFORDERT = "nicht_angefordert"

ZUSTAENDE: tuple[str, ...] = (BESTANDEN, BEANSTANDET, NICHT_AUSFUEHRBAR, NICHT_ANGEFORDERT)

#: Zustaende, die ohne Begruendung keine Auskunft waeren.
BRAUCHT_GRUND: tuple[str, ...] = (BEANSTANDET, NICHT_AUSFUEHRBAR)

RUECKGABE_BESTANDEN = 0
"""Alle verlangten Prüfungen sind gelaufen und haben nichts gefunden."""

RUECKGABE_PROGRAMMFEHLER = 1
"""Vergeben von der Kommandozeile, nicht hier -- der Lauf kam nicht durch."""

RUECKGABE_BEANSTANDET = 2
"""Der Lauf ist fertig, aber am Bauteil ist etwas zu beanstanden."""

RUECKGABE_UNVOLLSTAENDIG = 3
"""Der Lauf ist fertig, aber eine verlangte Prüfung fehlt oder scheiterte."""

STATUS_JSON = "status.json"


@dataclass(frozen=True)
class Schritt:
    """Ein Schritt des Laufs und was er ergeben hat.

    Args:
        name: Kurzname, zugleich der Schluessel in der Datei.
        zustand: einer aus `ZUSTAENDE`.
        grund: Pflicht bei `beanstandet` und `nicht_ausfuehrbar`. Ein
            Mangel ohne Grund ist keine Auskunft, sondern ein Raetsel.
        pflicht: Ob ein Ausfall dieses Schrittes das Urteil
            unvollstaendig macht. Falsch nur fuer reine Auskuenfte.
    """

    name: str
    zustand: str
    grund: str = ""
    pflicht: bool = True

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Ein Schritt braucht einen Namen; er ist der Schlüssel in der Datei.")
        if self.zustand not in ZUSTAENDE:
            raise ValueError(
                f"Unbekannter Zustand '{self.zustand}' für den Schritt '{self.name}'. "
                f"Möglich sind: {', '.join(ZUSTAENDE)}."
            )
        if self.zustand in BRAUCHT_GRUND and not self.grund.strip():
            raise ValueError(
                f"Der Schritt '{self.name}' steht auf '{self.zustand}' und nennt keinen "
                "Grund. Ohne Grund ist das keine Auskunft -- wer es liest, weiß nicht, "
                "was zu tun ist."
            )

    @property
    def fehlt(self) -> bool:
        """Ob dieser Schritt eine Luecke im Urteil hinterlaesst."""
        return self.pflicht and self.zustand == NICHT_AUSFUEHRBAR

    @property
    def mangel(self) -> bool:
        return self.zustand == BEANSTANDET


@dataclass(frozen=True)
class Gesamturteil:
    """Was der Lauf insgesamt sagt."""

    schritte: tuple[Schritt, ...] = field(default_factory=tuple)

    @property
    def beanstandet(self) -> tuple[Schritt, ...]:
        return tuple(s for s in self.schritte if s.mangel)

    @property
    def fehlend(self) -> tuple[Schritt, ...]:
        return tuple(s for s in self.schritte if s.fehlt)

    @property
    def rueckgabewert(self) -> int:
        """0, 2 oder 3 -- die 1 vergibt die Kommandozeile bei einem Programmfehler.

        **Eine Luecke wiegt schwerer als eine Beanstandung.** Bei einer
        Beanstandung weiss man, was los ist; bei einer fehlenden
        Pruefung weiss man es nicht einmal, und das Urteil ueber alles
        andere wird dadurch vorlaeufig. Im Text und in der Datei stehen
        beide.
        """
        if self.fehlend:
            return RUECKGABE_UNVOLLSTAENDIG
        if self.beanstandet:
            return RUECKGABE_BEANSTANDET
        return RUECKGABE_BESTANDEN

    @property
    def urteil(self) -> str:
        return {
            RUECKGABE_BESTANDEN: "bestanden",
            RUECKGABE_BEANSTANDET: "beanstandet",
            RUECKGABE_UNVOLLSTAENDIG: "unvollständig",
        }[self.rueckgabewert]

    def als_text(self) -> str:
        """Ein Absatz fuer Konsole und Bericht."""
        if not self.schritte:
            raise ValueError("Ein Urteil ohne Schritte sagt nichts; das wäre keine Auskunft.")
        if self.rueckgabewert == RUECKGABE_BESTANDEN:
            angefordert = [s for s in self.schritte if s.zustand != NICHT_ANGEFORDERT]
            satz = (
                f"Alle {len(angefordert)} verlangten Prüfungen bestanden. "
                "Das heißt: Keine der Prüfungen, die dieses Programm kennt, hat etwas "
                "gefunden -- nicht, dass das Bauteil hält."
            )
            # **Eine abgewaehlte Pruefung gehoert in denselben Absatz.**
            # "Alle Pruefungen bestanden" liest sich sonst wie ein
            # abgenommenes Bauteil, auch wenn die Zahl davor richtig
            # gezaehlt ist. Wer eine Vorschau rechnet, soll das im Urteil
            # sehen und nicht erst in der Tabelle darunter.
            ausgelassen = [s for s in self.schritte if s.zustand == NICHT_ANGEFORDERT]
            if ausgelassen:
                namen = ", ".join(s.name for s in ausgelassen)
                satz += (
                    f"\n\nNicht angefordert und damit ungeprüft: {namen}. "
                    "Dazu sagt dieser Lauf nichts -- weder gut noch schlecht."
                )
            return satz
        teile = []
        if self.fehlend:
            teile.append(
                "Diese Prüfungen fehlen, das Urteil ist damit unvollständig:\n"
                + "\n".join(f"  - {s.name}: {s.grund}" for s in self.fehlend)
            )
        if self.beanstandet:
            teile.append(
                "Das Bauteil ist beanstandet:\n"
                + "\n".join(f"  - {s.name}: {s.grund}" for s in self.beanstandet)
            )
        return "\n".join(teile)

    def als_json(self) -> dict:
        """Die maschinenlesbare Fassung.

        Raises:
            ValueError: bei doppelten Namen -- der zweite ueberschriebe
                den ersten, und die Datei wuerde stillschweigend luegen.
        """
        namen = [s.name for s in self.schritte]
        doppelt = sorted({n for n in namen if namen.count(n) > 1})
        if doppelt:
            raise ValueError(
                f"Diese Schritte stehen zweimal im Urteil: {', '.join(doppelt)}. "
                "In der Datei überschriebe der zweite den ersten."
            )
        return {
            "lauf": "abgeschlossen",
            "urteil": self.urteil,
            "rueckgabewert": self.rueckgabewert,
            "schritte": {
                s.name: {"zustand": s.zustand, "grund": s.grund, "pflicht": s.pflicht}
                for s in self.schritte
            },
        }


def schreibe_status(
    pfad: Path | str,
    urteil: Gesamturteil,
    empfehlung: dict | None = None,
    verformungsempfehlung: dict | None = None,
    messwerte: dict | None = None,
) -> Path:
    """Legt `status.json` ab und gibt den Pfad zurueck.

    Mit Umlauten statt `\\u00f6`-Folgen: Die Datei soll sich auch von
    Hand lesen lassen.

    `empfehlung`: die geringere Gewichtsreduktion, wenn die Festigkeit nicht hält
    (`nachrechnung.Empfehlung.als_json`); das Fenster liest sie nach dem Lauf für die Rückfrage.
    `verformungsempfehlung`: dasselbe für die Verformungsgrenze (`Verformungsempfehlung`).
    `messwerte`: die Zahlen hinter dem Urteil; „So leicht wie möglich“ wählt damit die nächste
    Runde (`voxwerk/leichtsuche.py`).
    """
    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    daten = urteil.als_json()
    if empfehlung is not None:
        daten["empfehlung"] = empfehlung
    if verformungsempfehlung is not None:
        daten["verformungsempfehlung"] = verformungsempfehlung
    if messwerte is not None:
        daten["messwerte"] = messwerte
    ziel.write_text(json.dumps(daten, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return ziel
