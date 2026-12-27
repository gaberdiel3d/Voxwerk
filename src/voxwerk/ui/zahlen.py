# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wie Zahlen geschrieben werden -- Komma oder Punkt.

In Deutschland trennt ein **Komma** die Nachkommastellen und ein Punkt
die Tausender, im englischen Sprachraum genau umgekehrt. "1.234" heißt
hier tausendzweihundertvierunddreißig und dort eins Komma zwei drei
vier. Das ist kein Schönheitsfehler: Wer eine Spannung von "1.234 MPa"
liest, liegt um den Faktor tausend daneben.

**Eine eigene Einstellung, nicht an die Sprache gekoppelt.** Der Nutzer
hat es so verlangt, und es ist auch sachlich richtig: Jemand kann die
Oberfläche auf Englisch stellen und trotzdem deutsche Zahlen lesen
wollen (oder umgekehrt, wenn er Datenblätter aus den USA abtippt).
Voreingestellt ist `WIE_SPRACHE` -- dann folgt die Zahl der Sprache,
und wer nichts einstellt, bekommt das Erwartete.

**Hier steht die einzige Stelle, die das entscheidet.** Vorher lag
dieselbe Regel dreimal im Code (im Markierdialog, in der Lastenliste
und im Planer), jedes Mal als `if sprache() == "de"`. Drei Orte für
eine Regel sind zwei zu viel.
"""

from __future__ import annotations

import re

WIE_SPRACHE = "wie die Sprache"
KOMMA = ","
PUNKT = "."

TRENNER: tuple[str, ...] = (WIE_SPRACHE, KOMMA, PUNKT)
"""Was sich einstellen lässt."""

NAMEN: dict[str, str] = {
    WIE_SPRACHE: "wie die Sprache (Deutsch: Komma, Englisch: Punkt)",
    KOMMA: "Komma: 1.234,56",
    PUNKT: "Punkt: 1,234.56",
}

_eingestellt = WIE_SPRACHE


def einstellung() -> str:
    """Was eingestellt ist -- einer der Werte aus `TRENNER`."""
    return _eingestellt


def setze_einstellung(wert: str) -> None:
    """Stellt das Dezimaltrennzeichen um.

    Raises:
        ValueError: bei einem unbekannten Wert -- lieber eine Meldung
            als still beim Alten zu bleiben.
    """
    global _eingestellt
    if wert not in TRENNER:
        raise ValueError(
            f"Unbekanntes Dezimaltrennzeichen '{wert}'. Möglich sind: {', '.join(TRENNER)}."
        )
    _eingestellt = wert


def dezimal() -> str:
    """Das Zeichen vor den Nachkommastellen."""
    if _eingestellt != WIE_SPRACHE:
        return _eingestellt
    from voxwerk.ui.sprache import sprache

    return KOMMA if sprache() == "de" else PUNKT


def tausender() -> str:
    """Das Zeichen zwischen den Tausendern -- das jeweils andere."""
    return PUNKT if dezimal() == KOMMA else KOMMA


def zahl(wert: float, stellen: int = 2, einheit: str = "") -> str:
    """Eine Zahl mit dem eingestellten Trennzeichen.

    Args:
        wert: Die Zahl.
        stellen: Nachkommastellen.
        einheit: Wird mit einem Leerzeichen angehängt, wenn angegeben.
    """
    text = f"{wert:,.{stellen}f}"
    # Erst auf Platzhalter, sonst vertauschen sich die beiden Zeichen.
    text = text.replace(",", "\x00").replace(".", dezimal()).replace("\x00", tausender())
    return f"{text} {einheit}".strip()


def kurz(wert: float) -> str:
    """Eine Zahl so kurz wie nötig (wie `:g`), mit dem eingestellten Dezimalzeichen."""
    return f"{wert:g}".replace(".", dezimal())


_IN_SAETZEN = re.compile(r"'[^']*'|(?<![\w.,])(\d+)\.(\d+)(?![\w]|\.\d)")


def mit_trennzeichen(text: str) -> str:
    """Setzt das eingestellte Dezimalzeichen in einen fertigen Satz des Rechenkerns.

    Der Kern schreibt Zahlen mit Punkt; Sätze daraus sollen im Fenster nicht anders aussehen als
    die Zahlen daneben. Namen in Anführungszeichen, Datumsangaben und Versionen bleiben.
    """
    if dezimal() == PUNKT:
        return text
    return _IN_SAETZEN.sub(
        lambda m: m[0] if m[1] is None else f"{m[1]}{dezimal()}{m[2]}",
        text,
    )


def listentrenner() -> str:
    """Zwischen mehreren Zahlen: beim Dezimalkomma ein Strichpunkt, sonst ein Komma."""
    return "; " if dezimal() == KOMMA else ", "


def ganzzahl(wert: int, einheit: str = "") -> str:
    """Eine ganze Zahl mit dem eingestellten Tausendertrenner."""
    text = f"{wert:,}".replace(",", tausender())
    return f"{text} {einheit}".strip()
