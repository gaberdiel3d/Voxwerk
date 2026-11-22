# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Hilfen für die Oberflächentests, die nur Tests brauchen.

Aus `src` hierher verschoben (14.11.2026, Aufräumen): Das Programm benutzte sie nirgends, nur Tests.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from voxwerk.ui.einheiten import Einheitenwahl

if TYPE_CHECKING:
    from voxwerk.ui.qt.leiste import Befehl

ZOLL = Einheitenwahl(laenge="in", kraft="lbf", spannung="psi", masse="lb")
"""Eine vollständige, vom Metrischen abweichende Einheitenwahl für die Tests der Umstellung."""

UNUEBERSETZT: frozenset[str] = frozenset(
    {
        "—",
        "g",
        "kg",
        "mm",
        "%",
        " %",
        " g",
        ":",
        ", ",
        "<b>",
        ".2f",
        "Strukturoptimierer",
        "Voxwerk",
    }
)
"""Zeichen und Bruchstücke, die in keiner Sprache anders heißen. Sie stehen hier, damit die Prüfung
sie nicht als fehlende Übersetzung meldet."""


def befehl_zu(kennung: str) -> Befehl:
    """Der Befehl der Leiste zu einer Kennung.

    Raises:
        KeyError: bei unbekannter Kennung -- ein Tippfehler darf nicht stillschweigend einen Knopf
            verschlucken.
    """
    from voxwerk.ui.qt.leiste import alle_befehle

    for befehl in alle_befehle():
        if befehl.kennung == kennung:
            return befehl
    raise KeyError(f"Es gibt keinen Befehl '{kennung}'.")
