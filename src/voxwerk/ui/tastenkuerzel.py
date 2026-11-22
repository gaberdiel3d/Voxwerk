# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Belegung von Tasten und Maus in der 3D-Ansicht (ohne Qt, damit sie sich testen lässt).

**Anlass (15.11.2026, Maus geändert 16.11.2026).** Wunsch des Nutzers: rechte Maustaste = Bauteil
verschieben, Mausrad gedrückt = drehen (bis 16.11.2026 war es umgekehrt), Doppelklick aufs Mausrad
= Bauteil ganz ins Bild (Home), 1/2/3 = Ansichten,
F = Kraft, L = Lager, Z = geschützter Bereich -- und all das **in den Einstellungen änderbar**,
auch mit zwei Tasten zugleich (Strg+L) und mit Einfach- oder Doppelklick.

**Zwei Teile.** (1) *Tastenkürzel*: je Aktion eine Tastenfolge im Qt-Textformat ("L", "Strg+L",
"Strg+K, Strg+L"); leer heißt: keine Taste. (2) *Maus*: je Platz (Mausrad drücken, Mausrad
Doppelklick, rechte Taste drücken, rechte Taste Doppelklick) eine Aktion aus einer festen Liste.

Gespeichert wird in der Ablage von Qt (`tastenkuerzel/<Aktion>`, `maus/<Platz>`), nicht im
Projekt: Es ist eine Gewohnheit des Nutzers und gilt für jedes Projekt.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Aktion:
    """Etwas, das sich per Taste auslösen lässt."""

    kennung: str
    beschriftung: str
    standard: str
    methode: str
    """Name der Methode des Hauptfensters, die es ausführt."""


AKTIONEN: tuple[Aktion, ...] = (
    Aktion("ansicht_vorn", "Ansicht von vorn", "1", "_ansicht_vorn"),
    Aktion("ansicht_oben", "Ansicht von oben", "2", "_ansicht_oben"),
    Aktion("ansicht_rechts", "Ansicht von rechts", "3", "_ansicht_rechts"),
    Aktion("einpassen", "Bauteil ins Bild (Home)", "Home", "_kamera_home"),
    Aktion("kraft", "Kraft anlegen", "F", "_markiermodus_kraft"),
    Aktion("lager", "Lager anlegen", "L", "_markiermodus_lager"),
    Aktion("geschuetzt", "Geschützten Bereich anlegen", "Z", "_markiermodus_geschuetzt"),
)
"""Die Aktionen mit Vorgabetaste. Die Reihenfolge ist die im Einstellungsdialog."""

_BESCHRIFTUNG = {a.kennung: a.beschriftung for a in AKTIONEN}


def standardbelegung() -> dict[str, str]:
    """Aktion -> Vorgabetaste."""
    return {a.kennung: a.standard for a in AKTIONEN}


def _normal(taste: str) -> str:
    """Zum Vergleichen: ohne Leerraum und ohne Groß-/Kleinschreibung."""
    return "".join(taste.split()).upper()


def pruefe(belegung: Mapping[str, str]) -> None:
    """Prüft eine Belegung der Tasten.

    Raises:
        ValueError: bei einer unbekannten Aktion oder bei derselben Taste für zwei Aktionen
            (Meldung nennt beide Aktionen). Eine leere Taste ist erlaubt und darf mehrfach stehen.
    """
    for kennung in belegung:
        if kennung not in _BESCHRIFTUNG:
            raise ValueError(f"Die Aktion '{kennung}' ist unbekannt.")
    vergeben: dict[str, str] = {}
    for a in AKTIONEN:
        taste = belegung.get(a.kennung, "")
        if not taste.strip():
            continue
        schluessel = _normal(taste)
        if schluessel in vergeben:
            raise ValueError(
                f"Die Taste {taste} ist doppelt belegt: '{_BESCHRIFTUNG[vergeben[schluessel]]}' "
                f"und '{a.beschriftung}'. Eine Taste kann nur eine Aktion auslösen."
            )
        vergeben[schluessel] = a.kennung


def aus_ablage(werte: Mapping[str, str | None]) -> dict[str, str]:
    """Die gemerkte Belegung: Fehlendes nimmt die Vorgabe, ein leerer Eintrag bleibt leer."""
    belegung = standardbelegung()
    for kennung, wert in werte.items():
        if kennung in belegung and wert is not None:
            belegung[kennung] = str(wert)
    return belegung


# ----------------------------------------------------------------------------------------------
# Maus
# ----------------------------------------------------------------------------------------------

MAUS_AKTIONEN: dict[str, str] = {
    "schieben": "Bauteil verschieben",
    "drehen": "Bauteil drehen",
    "einpassen": "Bauteil ins Bild (Home)",
    "ansicht_vorn": "Ansicht von vorn",
    "ansicht_oben": "Ansicht von oben",
    "ansicht_rechts": "Ansicht von rechts",
    "keine": "nichts",
}
"""Was die Maus tun kann (Kennung -> Anzeige)."""

_BEWEGUNG = ("schieben", "drehen", "keine")
_ANSICHT = ("einpassen", "ansicht_vorn", "ansicht_oben", "ansicht_rechts", "keine")


@dataclass(frozen=True)
class Mausplatz:
    """Eine Maustaste mit einer Art des Klickens."""

    kennung: str
    beschriftung: str
    standard: str
    erlaubt: tuple[str, ...]
    """Welche Aktionen hier Sinn ergeben: Gedrückt halten bewegt, ein Doppelklick löst aus."""


MAUSPLAETZE: tuple[Mausplatz, ...] = (
    Mausplatz("mitte_druck", "Mausrad drücken und ziehen", "drehen", _BEWEGUNG),
    Mausplatz("mitte_doppel", "Mausrad doppelklicken", "einpassen", _ANSICHT),
    Mausplatz("rechts_druck", "Rechte Taste drücken und ziehen", "schieben", _BEWEGUNG),
    Mausplatz("rechts_doppel", "Rechte Taste doppelklicken", "keine", _ANSICHT),
)
"""Die linke Taste fehlt mit Absicht: Sie markiert und fasst die Kamera nicht an."""


def mausbelegung_standard() -> dict[str, str]:
    """Platz -> Vorgabeaktion."""
    return {p.kennung: p.standard for p in MAUSPLAETZE}


def pruefe_maus(belegung: Mapping[str, str]) -> None:
    """Prüft eine Mausbelegung.

    Raises:
        ValueError: bei einem unbekannten Platz oder einer Aktion, die dort nichts bedeutet
            (zum Beispiel "verschieben" auf einem Doppelklick).
    """
    plaetze = {p.kennung: p for p in MAUSPLAETZE}
    for kennung, aktion in belegung.items():
        if kennung not in plaetze:
            raise ValueError(f"Der Mausplatz '{kennung}' ist unbekannt.")
        platz = plaetze[kennung]
        if aktion not in platz.erlaubt:
            raise ValueError(
                f"'{MAUS_AKTIONEN.get(aktion, aktion)}' ist für '{platz.beschriftung}' nicht "
                "möglich: Ziehen bewegt das Bauteil, ein Doppelklick löst eine einmalige "
                "Aktion aus."
            )


def maus_aus_ablage(werte: Mapping[str, str | None]) -> dict[str, str]:
    """Die gemerkte Mausbelegung; ungültige oder fehlende Einträge nehmen die Vorgabe."""
    belegung = mausbelegung_standard()
    plaetze = {p.kennung: p for p in MAUSPLAETZE}
    for kennung, wert in werte.items():
        if kennung in plaetze and wert in plaetze[kennung].erlaubt:
            belegung[kennung] = str(wert)
    return belegung
