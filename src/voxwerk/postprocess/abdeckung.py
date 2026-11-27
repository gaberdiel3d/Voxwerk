# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Abdeckung von Lager- und Kraftflächen im Ergebnis.

Nutzer (09.11.2026): Der Bericht soll ausweisen, wie viel der gewählten Fläche im Ergebnis
erhalten ist -- zuerst nur als Anzeige, ohne automatischen Schutzring. Anlass: Bei einem früheren
Lauf waren Flächen für Kraft und Lager im Ergebnis weg.

**Was gemessen wird.** Je Auswahl die Knoten, an denen sie im Entwurfsraum angreift
(`Flaechenauswahl.knoten`, wie in der Aufgabe), und davon der Anteil, der im **fertigen Teil**
noch an einem materiellen Element hängt (Dichte über der Schwelle oder geschützte Zone). Es ist
eine Aussage über das Voxelmodell des Ergebnisses, nicht über das geglättete Netz; für dieses
gibt es den Abschnitt „Lager und Kräfte am Netz" (Abstand zur Auswahl).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

GRENZE_ANTEIL = 0.9
"""Darunter warnt der Bericht. [A] -- gewählt, nicht gemessen."""

SCHWELLE = 0.5
"""Voreinstellung, ab welcher Dichte ein Element als Material gilt. Der Lauf übergibt die Schwelle
des fertigen Netzes (wie Festigkeitsprüfung und Spannungsbild, 27.11.2026)."""


@dataclass(frozen=True)
class Abdeckung:
    """Wie viele Angriffsknoten einer Lager- oder Kraftfläche im Ergebnis an Material hängen."""

    art: str
    name: str
    knoten: int
    mit_material: int

    @property
    def anteil(self) -> float:
        """Anteil der Knoten mit Material; 0 ohne Knoten."""
        return self.mit_material / self.knoten if self.knoten > 0 else 0.0


def abdeckung_der_auswahlen(
    gitter,
    zonen,
    dichte: np.ndarray,
    auswahlen,
    schwelle: float = SCHWELLE,
) -> list[Abdeckung]:
    """Die Abdeckung jeder Auswahl.

    Args:
        gitter: Das Gitter der Aufgabe.
        zonen: Die Zonen der Aufgabe (fest und leer).
        dichte: Das volle Dichtefeld des Ergebnisses, Form (nel,).
        auswahlen: ``[(Art, Name, Flächenauswahl), ...]`` im Druckkoordinatensystem.
        schwelle: Ab welcher Dichte ein Element als Material gilt.

    Raises:
        ValueError: bei falscher Länge des Dichtefelds. Eine Auswahl, die im Entwurfsraum keinen
            Knoten trifft, wirft schon beim Aufbau der Aufgabe; hier wird sie übersprungen.
    """
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    if rho.size != gitter.nel:
        raise ValueError(
            f"Das Dichtefeld braucht {gitter.nel} Elemente, angegeben sind {rho.size}."
        )
    entwurf = ~np.asarray(zonen.leer, dtype=bool)
    fertig = ((rho > schwelle) | np.asarray(zonen.fest, dtype=bool)) & entwurf
    knoten_fertig = gitter.materielle_knoten(fertig)

    ergebnis: list[Abdeckung] = []
    for art, name, auswahl in auswahlen:
        try:
            angriff = auswahl.knoten(gitter, entwurf)
        except ValueError:
            continue
        ergebnis.append(
            Abdeckung(
                art=art,
                name=name,
                knoten=int(len(angriff)),
                mit_material=int(np.count_nonzero(knoten_fertig[angriff])),
            )
        )
    return ergebnis


def warnungen_zur_abdeckung(abdeckungen) -> list[str]:
    """Ein Satz je Fläche, deren Abdeckung unter `GRENZE_ANTEIL` liegt."""
    text: list[str] = []
    for a in abdeckungen:
        if a.anteil < GRENZE_ANTEIL:
            text.append(
                f"{a.art} '{a.name}': Nur {a.anteil:.0%} der Angriffsknoten ({a.mit_material} von "
                f"{a.knoten}) hängen im Ergebnis an Material. Die Fläche liegt zum Teil frei -- "
                "ein geschützter Bereich um sie hält sie."
            )
    return text
