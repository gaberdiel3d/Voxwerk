# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Namen der Ordner, die der Nutzer sieht, in der Sprache des Programms (Nutzer, 01.01.2027).

Die Sprache wählt man bei der Installation oder in den Einstellungen. Angelegt wird in der jetzigen
Sprache, **gelesen werden alle**: Ein Archiv kann von jemandem mit anderer Sprache kommen, und wer
die Sprache umstellt, hat noch Ordner mit den alten Namen. Ordner im Arbeitsordner des Programms und
in der `.sopt` sieht niemand; sie heißen in jeder Sprache gleich (`lauf_NNN`).
"""

from __future__ import annotations

ERGEBNIS = {"de": "ergebnis", "en": "results"}
"""Ergebnisse neben dem Bauteil, solange es keine Projektdatei gibt."""

RUNDE = {"de": "runde", "en": "round"}
"""Die Runden von „So leicht wie möglich“ darin."""

ARCHIV = {"de": "ergebnisse", "en": "results"}
"""Die Läufe im Archiv: `<Projekt>_ergebnisse`."""

LAUF = {"de": "lauf", "en": "run"}
"""Ein Lauf im Archiv: `lauf_NNN`."""


def _name(tabelle: dict[str, str]) -> str:
    from voxwerk.ui.sprache import sprache

    return tabelle[sprache()]


def ergebnis() -> str:
    return _name(ERGEBNIS)


def runde(nummer: int) -> str:
    return f"{_name(RUNDE)}_{nummer}"


def archiv(projekt: str) -> str:
    return f"{projekt}_{_name(ARCHIV)}"


def lauf(nummer: int) -> str:
    return f"{_name(LAUF)}_{nummer:03d}"


def laufnummer(ordner: str) -> int | None:
    """Die Nummer aus `lauf_NNN` in jeder Sprache; `None` bei jedem anderen Namen."""
    vorn, _, zahl = ordner.partition("_")
    return int(zahl) if vorn in LAUF.values() and zahl.isdigit() else None
