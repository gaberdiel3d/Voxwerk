# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wie die 3D-Ansicht das Bauteil zeigt: Deckkraft und Art der verdeckten Kanten.

Beides beschreibt keine Aufgabe, sondern den Geschmack des Nutzers; es gehört deshalb zu den
allgemeinen Einstellungen (Ablage von Qt), nicht in die Konfigurationsdatei. Ohne Qt, damit es
sich ohne Fenster testen lässt.

Wunsch des Nutzers (24.11.2026): sichtbare Kanten normal, verdeckte feiner oder gestrichelt, die
Durchsichtigkeit einstellbar, und die verdeckten Kanten wahlweise wie die sichtbaren, gestrichelt
oder gar nicht.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

WIE_SICHTBAR = "wie_sichtbar"
FEIN = "fein"
GESTRICHELT = "gestrichelt"
AUS = "aus"
KANTENARTEN: tuple[str, ...] = (WIE_SICHTBAR, FEIN, GESTRICHELT, AUS)
"""Die Arten, verdeckte Kanten zu zeigen."""

KANTENNAMEN: dict[str, str] = {
    WIE_SICHTBAR: "Wie sichtbare Kanten",
    FEIN: "Fein und blass",
    GESTRICHELT: "Gestrichelt",
    AUS: "Nicht sichtbar",
}
"""Beschriftung der Auswahl im Einstellungsfenster."""

DECKKRAFT_MIN = 0.0
"""Ganz durchsichtig (Transparenz 100 %): Es bleiben nur die Kanten und das, was im Bauteil liegt.
Der Slider im Einstellungsfenster geht von 0 bis 100 % (Nutzer, 24.11.2026)."""

VORGABE_KANTEN = FEIN
"""Vorgabe: verdeckte Kanten durchgezogen, aber dünner und blass.

Gleich kräftig wie vorne waren sie zu gut zu sehen, gestrichelt wirkten sie körnig (Nutzer,
24.11.2026). Gestrichelt, wie sichtbar und nicht sichtbar bleiben wählbar.
"""

DECKKRAFT_STANDARD = 0.55
"""Vorgabe: Nutzer, 24.11.2026 "weniger transparent" als die frühere 0,35. [A] -- nach Augenmaß."""


@dataclass(frozen=True)
class Darstellung:
    """Deckkraft des Bauteils (1 = massiv) und Art der verdeckten Kanten."""

    deckkraft: float = DECKKRAFT_STANDARD
    verdeckte_kanten: str = VORGABE_KANTEN

    def __post_init__(self) -> None:
        if not (math.isfinite(self.deckkraft) and DECKKRAFT_MIN <= self.deckkraft <= 1.0):
            raise ValueError(
                f"Die Deckkraft muss zwischen {DECKKRAFT_MIN:g} und 1 liegen, "
                f"angegeben ist {self.deckkraft}."
            )
        if self.verdeckte_kanten not in KANTENARTEN:
            raise ValueError(
                f"Die Art der verdeckten Kanten ist '{self.verdeckte_kanten}'; "
                f"erlaubt sind {', '.join(KANTENARTEN)}."
            )


def aus_ablage(werte: Mapping[str, object]) -> Darstellung:
    """Die Darstellung aus den gespeicherten Werten.

    Ein fehlender oder unbrauchbarer Eintrag gibt die Vorgabe, nicht einen Absturz beim Start:
    Die Ablage kann von Hand oder von einer anderen Fassung beschrieben sein.
    """
    vorgabe = Darstellung()
    try:
        roh = werte.get("deckkraft")
        deckkraft = vorgabe.deckkraft if roh is None else float(roh)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        deckkraft = vorgabe.deckkraft
    art = werte.get("verdeckte_kanten")
    kanten = art if isinstance(art, str) and art in KANTENARTEN else vorgabe.verdeckte_kanten
    try:
        return Darstellung(deckkraft=deckkraft, verdeckte_kanten=kanten)
    except ValueError:
        return vorgabe


def zu_ablage(darstellung: Darstellung) -> dict[str, str]:
    """Die Werte zum Speichern (Text, wie es die Ablage ablegt)."""
    return {
        "deckkraft": repr(darstellung.deckkraft),
        "verdeckte_kanten": darstellung.verdeckte_kanten,
    }
