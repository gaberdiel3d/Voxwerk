# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was auf der Startseite steht: Texte, die fünf Schritte und die zuletzt benutzten Dateien."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from voxwerk.ui.laufanzeige import MONATE
from voxwerk.ui.sprache import sprache, uebersetze

TITEL = "Womit fängst du an?"
BAUTEIL = "Bauteil öffnen (STEP oder STL) ..."
PROJEKT = "Projekt öffnen ..."
ZULETZT = "Zuletzt benutzt"
ANLEITUNG = "So geht es"

SCHRITTE: tuple[tuple[str, str], ...] = (
    ("Bauteil", "Der Raum, in dem Material stehen darf"),
    ("Lager", "Wo das Teil befestigt ist"),
    ("Last", "Was daran zieht oder drückt"),
    ("Material", "Womit du druckst und auf welcher Fläche es liegt"),
    ("Rechnen", "Ziel wählen und starten"),
)
"""Name und Erklärung, in der Reihenfolge des Arbeitsablaufs."""

HOECHSTENS = 5
"""So viele Dateien zeigt die Startseite; das Menü „Zuletzt geöffnet“ zeigt alle gemerkten."""


@dataclass(frozen=True)
class Zuletzt:
    """Eine zuletzt benutzte Datei: Pfad, angezeigter Name und Tag der letzten Änderung."""

    pfad: str
    name: str
    tag: str


def tag(wann: date, heute: date) -> str:
    """„heute“, „gestern“ oder das Datum; das Jahr nur, wenn es ein anderes ist."""
    if wann == heute:
        return uebersetze("heute")
    if wann == heute - timedelta(days=1):
        return uebersetze("gestern")
    anderes = wann.year != heute.year
    if sprache() == "de":
        return f"{wann.day}.{wann.month}." + (str(wann.year) if anderes else "")
    return f"{wann.day} {MONATE[wann.month - 1]}" + (f" {wann.year}" if anderes else "")


def zuletzt(pfade: Iterable[str], heute: date) -> tuple[Zuletzt, ...]:
    """Die ersten vorhandenen Dateien; bei gleichem Namen steht der Ordner dabei."""
    gefunden: list[tuple[Path, date]] = []
    for text in pfade:
        pfad = Path(text)
        try:
            if not pfad.is_file():
                continue
            geaendert = datetime.fromtimestamp(pfad.stat().st_mtime).date()
        except OSError:  # etwa ein getrenntes Laufwerk
            continue
        gefunden.append((pfad, geaendert))
        if len(gefunden) == HOECHSTENS:
            break
    haeufig = Counter(p.stem.casefold() for p, _ in gefunden)
    return tuple(
        Zuletzt(
            pfad=str(p),
            name=p.stem if haeufig[p.stem.casefold()] == 1 else f"{p.stem} ({p.parent.name})",
            tag=tag(wann, heute),
        )
        for p, wann in gefunden
    )
