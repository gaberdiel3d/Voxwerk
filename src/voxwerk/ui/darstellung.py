# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wie die 3D-Ansicht das Bauteil zeigt: Deckkraft und verdeckte Kanten.

Beides beschreibt keine Aufgabe, sondern den Geschmack des Nutzers; es gehört deshalb zu den
allgemeinen Einstellungen (Ablage von Qt), nicht in die Konfigurationsdatei. Ohne Qt, damit es
sich ohne Fenster testen lässt.

Wunsch des Nutzers (24.11.2026): sichtbare Kanten normal, verdeckte schwächer; die Durchsichtigkeit
des Bauteils und die **Intensität** der verdeckten Kanten je als Slider von 0 bis 100 % (bei den
Kanten: 100 ist wie die sichtbaren, 0 ist nicht mehr da); wahlweise gestrichelt.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

DECKKRAFT_MIN = 0.0
"""Ganz durchsichtig (Transparenz 100 %): Es bleiben nur die Kanten und das, was im Bauteil liegt.
Der Slider im Einstellungsfenster geht von 0 bis 100 % (Nutzer, 24.11.2026)."""

DECKKRAFT_STANDARD = 1.0
"""Vorgabe: massiv, wie in einem CAD-Programm (Nutzer, 02.12.2026; vorher 0,55 nach dem Wunsch
vom 24.11.2026 "weniger transparent" als 0,35). Durchsicht bleibt über den Slider einstellbar."""

INTENSITAET_STANDARD = 0.4
"""Vorgabe für die verdeckten Kanten. Gleich kräftig wie vorne waren sie zu gut zu sehen
(Nutzer, 24.11.2026). [A] -- nach Augenmaß."""


def _pruefe_anteil(wert: float, name: str, unten: float) -> None:
    if not (math.isfinite(wert) and unten <= wert <= 1.0):
        raise ValueError(f"{name} muss zwischen {unten:g} und 1 liegen, angegeben ist {wert}.")


@dataclass(frozen=True)
class Darstellung:
    """Deckkraft des Bauteils (1 = massiv), Intensität der verdeckten Kanten, Strichart."""

    deckkraft: float = DECKKRAFT_STANDARD
    kanten_intensitaet: float = INTENSITAET_STANDARD
    """1 = verdeckte Kanten wie die sichtbaren, 0 = nicht zu sehen."""
    gestrichelt: bool = False

    def __post_init__(self) -> None:
        _pruefe_anteil(self.deckkraft, "Die Deckkraft", DECKKRAFT_MIN)
        _pruefe_anteil(self.kanten_intensitaet, "Die Intensität der verdeckten Kanten", 0.0)


def _anteil(wert: object, vorgabe: float, unten: float) -> float:
    """Ein gespeicherter Anteil; fehlt er oder ist er unbrauchbar, gilt die Vorgabe."""
    if wert is None:
        return vorgabe
    try:
        zahl = float(wert)  # type: ignore[arg-type]
        _pruefe_anteil(zahl, "Wert", unten)
    except (TypeError, ValueError):
        return vorgabe
    return zahl


def aus_ablage(werte: Mapping[str, object]) -> Darstellung:
    """Die Darstellung aus den gespeicherten Werten.

    Ein fehlender oder unbrauchbarer Eintrag gibt die Vorgabe **dieses Felds**, nicht einen
    Absturz beim Start: Die Ablage kann von Hand oder von einer anderen Fassung beschrieben sein.
    Einträge, die es nicht mehr gibt (`verdeckte_kanten` bis 24.11.2026), werden nicht gelesen.
    """
    vorgabe = Darstellung()
    gestrichelt = werte.get("gestrichelt")
    return Darstellung(
        deckkraft=_anteil(werte.get("deckkraft"), vorgabe.deckkraft, DECKKRAFT_MIN),
        kanten_intensitaet=_anteil(
            werte.get("kanten_intensitaet"), vorgabe.kanten_intensitaet, 0.0
        ),
        gestrichelt=gestrichelt is True
        or (isinstance(gestrichelt, str) and gestrichelt.strip().lower() in ("true", "1")),
    )


def zu_ablage(darstellung: Darstellung) -> dict[str, str]:
    """Die Werte zum Speichern (Text, wie es die Ablage ablegt)."""
    return {
        "deckkraft": repr(darstellung.deckkraft),
        "kanten_intensitaet": repr(darstellung.kanten_intensitaet),
        "gestrichelt": "true" if darstellung.gestrichelt else "false",
    }
