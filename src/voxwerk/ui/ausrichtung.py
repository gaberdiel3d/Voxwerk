# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bauteillage in der Oberfläche, ohne Fenster: Namen, Farben, Tabelle, Voraussetzungen.

Wunsch des Nutzers vom 23.11.2026: Bettflächen heißen "Bauteillage 1, 2, 3 ...", jede hat im Bild
und in den Listen ihre eigene Farbe, nach der Kurzrechnung (`manufacturing/orientation.py`) wird
**gefragt**, welche Lage gilt, und bei nur einer Lage gibt es weder Rechnung noch Empfehlung
(Konzept: "bei nur einer Richtung läuft keine Kurzrechnung").

Hier steht nur, was sich ohne Qt prüfen lässt; Zeichnen und Dialog sind in `ui/qt/`.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from voxwerk.config.lesen import lastfehler

STAMM = "Bauteillage"
"""Der Anfang des vorgegebenen Namens einer neuen Bettfläche."""

LAGEN_FARBEN: tuple[str, ...] = (
    "#ff8c1a",  # orange
    "#a0522d",  # sienna
    "#9acd32",  # gelbgrün
    "#ff69b4",  # rosa
    "#00b4d8",  # cyan
    "#8c8c8c",  # grau
)
"""Die Farben der Bauteillagen, in der Reihenfolge der Liste. Sie meiden die der Markierungen
(Lager blau, Kraft rot, geschützt grün, Symmetrie violett, Feder türkis, Mauszeiger gelb)."""


def naechster_name(vorhandene: Iterable[str]) -> str:
    """Der erste freie Name "Bauteillage N" (N ab 1), Groß- und Kleinschreibung egal.

    Fremde Namen aus einer Datei (zum Beispiel "flach") zählen nicht mit; eine Lücke wird gefüllt.
    """
    belegt = {str(n).strip().lower() for n in vorhandene}
    nummer = 1
    while f"{STAMM} {nummer}".lower() in belegt:
        nummer += 1
    return f"{STAMM} {nummer}"


def farbe_der_lage(stelle: int) -> str:
    """Die Farbe der Lage an der `stelle` (ab 0); nach der letzten Farbe beginnt es von vorn.

    Raises:
        ValueError: bei negativer Stelle.
    """
    if stelle < 0:
        raise ValueError(f"Die Stelle der Bauteillage muss ab 0 sein, angegeben ist {stelle}.")
    return LAGEN_FARBEN[stelle % len(LAGEN_FARBEN)]


def farben_der_lagen(namen: Sequence[str]) -> dict[str, str]:
    """Je Name eine Farbe, nach der Stelle in der Liste (so bleibt sie beim Neuzeichnen gleich).

    Raises:
        ValueError: wenn ein Name doppelt vorkommt.
    """
    if len(set(namen)) != len(namen):
        doppelt = sorted({n for n in namen if list(namen).count(n) > 1})
        raise ValueError(f"Die Bauteillage heißt doppelt: {', '.join(doppelt)}.")
    return {name: farbe_der_lage(i) for i, name in enumerate(namen)}


@dataclass(frozen=True)
class Tabellenzeile:
    """Eine Zeile der Ergebnistabelle der Kurzrechnung."""

    rang: int
    name: str
    empfohlen: bool
    zwischenschicht: float
    stuetzbedarf: float
    bettflaeche_mm2: float
    stuetzbedarf_zaehlt: bool
    """Ob der Stützbedarf die Rangfolge mitbestimmt (bei "Support aus" nur Auskunft)."""


def tabellenzeilen(vorschlag) -> list[Tabellenzeile]:
    """Die Zeilen der Tabelle in der Reihenfolge der Rangfolge (bester zuerst)."""
    return [
        Tabellenzeile(
            rang=i,
            name=b.name,
            empfohlen=b is vorschlag.empfohlen,
            zwischenschicht=float(b.zwischenschicht),
            stuetzbedarf=float(b.stuetzbedarf),
            bettflaeche_mm2=float(b.bettflaeche_mm2),
            stuetzbedarf_zaehlt=bool(vorschlag.support_aktiv),
        )
        for i, b in enumerate(vorschlag.befunde, start=1)
    ]


def kurzrechnung_geht_nicht(konfiguration) -> str | None:
    """Warum die Kurzrechnung jetzt nicht läuft, oder `None`, wenn sie laufen kann.

    Sie braucht mindestens zwei Bauteillagen (Konzept), und sie bewertet den vollen Bauraum unter
    den Lasten: also mindestens ein Lager und eine Kraft. Der Text sagt, was zu tun ist.
    """
    if konfiguration.modus == "isotrop":
        return "Im isotropen Modus gibt es keine Bauteillage und keine Empfehlung."
    n = len(konfiguration.bettflaechen)
    if n == 0:
        return (
            "Es ist keine Bauteillage markiert. Wähle 'Bettfläche' und klicke die Fläche an, "
            "auf der das Teil stehen soll; für eine Empfehlung braucht es mindestens zwei."
        )
    if n == 1:
        return (
            "Es ist nur eine Bauteillage markiert: Dann gibt es nichts zu vergleichen, und es "
            "läuft keine Berechnung. Markiere eine zweite Bettfläche für eine Empfehlung."
        )
    if not konfiguration.lager and not konfiguration.federn:
        # Ein Federlager hält das Teil auch (Audit B17, 04.12.2026).
        return "Für die Empfehlung fehlt ein Lager: Ohne Lager lässt sich nichts berechnen."
    if not konfiguration.kraefte:
        return "Für die Empfehlung fehlt eine Kraft: Die Lage hängt davon ab, wo belastet wird."
    return lastfehler(konfiguration)
