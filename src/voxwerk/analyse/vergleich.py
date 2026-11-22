# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Schnellanalyse gegen das Ergebnis des Laufs halten.

Der Lauf prüft die Schätzung damit selbst: Die Analyse sagt voraus, welche Last das Teil bei der
Ziel-Reduktion noch aushält; der Lauf misst die Auslastung am Ergebnis. Beides wird als
**Lastfaktor** verglichen (wie viel mal die angegebene Last hält das Teil), nicht als Reduktion.

Die gemessene Auslastung enthält den Sicherheitsfaktor des Werkstoffs, `auslastung_voll` der
Analyse nicht (`Analyseergebnis.sicherheit_werkstoff`); hier wird er aus der Messung
herausgerechnet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from voxwerk.analyse.ablauf import Analyseergebnis
from voxwerk.analyse.schnell import vorhergesagtes_r


@dataclass(frozen=True)
class Schnellanalysebefund:
    """Was der Lauf über die Schnellanalyse weiß; Eingabe für den Berichtsabschnitt."""

    status: str
    """`keine` (gibt es nicht), `veraltet` (andere Aufgabe), `unlesbar` oder `passt`."""
    ergebnis: Analyseergebnis | None
    ziel_prozent: float | None
    """Die Ziel-Reduktion dieses Laufs in Prozent; `None`, wenn das Ziel keine Reduktion ist."""
    auslastung_gemessen: float | None
    """Auslastung am Ergebnis (mit Werkstofffaktor); `None` ohne Festigkeitsprüfung."""
    sicherheit_werkstoff: float
    hinweis: str = ""
    """Beim Status `unlesbar` der Grund."""


@dataclass(frozen=True)
class Vergleich:
    """Vorhergesagter und gemessener Lastfaktor."""

    faktor_vorhergesagt: float | None
    """`None`, wenn das Ziel über dem untersuchten Bereich liegt."""
    faktor_gemessen: float
    abweichung: float | None
    """Vorhergesagt durch gemessen minus 1; positiv heißt: die Schätzung war zu optimistisch."""


def vergleiche_mit_ergebnis(
    ergebnis: Analyseergebnis,
    ziel_prozent: float,
    auslastung_gemessen: float | None,
    sicherheit_werkstoff: float,
) -> Vergleich | None:
    """Vorhergesagter gegen gemessenen Lastfaktor bei der Ziel-Reduktion; `None` ohne Vergleich.

    `None` kommt, wenn keine Auslastung gemessen wurde, die Messung nicht brauchbar ist oder die
    Analyse keine Kurve hat.
    """
    if (
        auslastung_gemessen is None
        or not math.isfinite(auslastung_gemessen)
        or auslastung_gemessen <= 0.0
        or not ergebnis.stuetzpunkte
    ):
        return None
    gemessen = 1.0 / (auslastung_gemessen / sicherheit_werkstoff)
    try:
        r = vorhergesagtes_r(list(ergebnis.stuetzpunkte), ziel_prozent)
    except ValueError:
        return None
    if r is None:
        return Vergleich(None, gemessen, None)
    vorhergesagt = 1.0 / (r * ergebnis.auslastung_voll)
    return Vergleich(vorhergesagt, gemessen, vorhergesagt / gemessen - 1.0)
