# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wie weit sich die Fläche einer Kraft verschiebt und verdreht, und die Grenzen dafür.

Konzept, „Grenzen je Kraft“ (Nutzer, 30.12.2026). Optimierung (Voxelmodell) und Nachweis
(fertiges Netz) messen mit denselben Funktionen; nur Punkte und Gewichte sind andere.

**Verdrehung:** Der Bewegung der Punkte wird die nächste **starre** Bewegung angepasst (kleinste
Quadrate, gewichtet). Ihre Drehung ist linear in der Verschiebung:

    omega = Summe_i A_i v_i,   A_i = w_i I^-1 [r_i]x,   I = Summe_i w_i (|r_i|^2 E - r_i r_i^T)

mit r_i vom gewichteten Schwerpunkt aus. Was die Fläche nur in sich verformt, geht nicht ein.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

RICHTUNG_ALLE = "alle"
RICHTUNG_KRAFT = "kraft"
VERSCHIEBUNGSRICHTUNGEN = (RICHTUNG_ALLE, RICHTUNG_KRAFT, "x", "y", "z")
"""In allen Richtungen (Betrag), entlang der Kraft, oder entlang einer CAD-Achse."""

LINIE_TOLERANZ = 1e-9
"""Kleinstes durch größtes Hauptträgheitsmoment: Darunter liegen die Punkte auf einer Linie."""


def drehanteile(orte_mm: np.ndarray, gewichte: np.ndarray) -> np.ndarray:
    """Die Matrizen `A_i`, Form (n, 3, 3), mit denen die Drehung aus der Verschiebung folgt.

    Raises:
        ValueError: wenn die Punkte auf einer Linie liegen; um sie herum ist keine Drehung messbar.
    """
    ort = np.asarray(orte_mm, dtype=np.float64).reshape(-1, 3)
    w = np.asarray(gewichte, dtype=np.float64).ravel()
    w = w / w.sum()
    r = ort - w @ ort
    traegheit = (w @ np.einsum("ij,ij->i", r, r)) * np.eye(3) - (w[:, None] * r).T @ r
    eigen = np.linalg.eigvalsh(traegheit)
    if eigen[0] <= LINIE_TOLERANZ * eigen[-1]:
        raise ValueError(
            "Die Punkte liegen auf einer Linie oder in einem Punkt; ihre Verdrehung ist nicht "
            "messbar."
        )
    kreuz = np.zeros((len(r), 3, 3))
    kreuz[:, 0, 1], kreuz[:, 0, 2] = -r[:, 2], r[:, 1]
    kreuz[:, 1, 0], kreuz[:, 1, 2] = r[:, 2], -r[:, 0]
    kreuz[:, 2, 0], kreuz[:, 2, 1] = -r[:, 1], r[:, 0]
    return w[:, None, None] * (np.linalg.inv(traegheit) @ kreuz)


def drehung(anteile: np.ndarray, verschiebung: np.ndarray) -> np.ndarray:
    """Der Drehvektor (rad) der starren Bewegung."""
    return np.einsum("kij,kj->i", anteile, np.asarray(verschiebung).reshape(-1, 3))


@dataclass(frozen=True)
class Kraftgrenze:
    """Die Fläche einer Kraft oder Punktmasse und wie weit sie sich bewegen darf.

    Ohne `verschiebung_mm` gilt für sie die gemeinsame Verformungsgrenze, wenn es eine gibt.
    Punkte und Richtungen stehen im Druckkoordinatensystem.
    """

    name: str
    knoten: np.ndarray
    orte_mm: np.ndarray
    gewichte: np.ndarray
    verschiebung_mm: float | None = None
    richtungen: Mapping[int, np.ndarray] | None = None
    """Je Lastfall die Richtung (normiert), in der die Verschiebung zählt; fehlt ein Lastfall, gilt
    die Grenze dort nicht. `None`: alle Richtungen in allen Lastfällen."""
    richtung: str = RICHTUNG_ALLE
    """Die Wahl des Nutzers, für Bericht und Meldungen."""
    verdrehung_grad: float | None = None

    def __post_init__(self) -> None:
        for wert, was in ((self.verschiebung_mm, "mm"), (self.verdrehung_grad, "Grad")):
            pruefe_bewegungsgrenze(wert, was, f"Kraft '{self.name}'")
        if self.richtung not in VERSCHIEBUNGSRICHTUNGEN:
            raise ValueError(f"Unbekannte Richtung '{self.richtung}' für die Verschiebung.")
        if (self.richtung == RICHTUNG_ALLE) != (self.richtungen is None):
            raise ValueError(
                f"Kraft '{self.name}': Die Richtung '{self.richtung}' der Verschiebungsgrenze "
                "passt nicht zu ihren Vektoren."
            )

    @property
    def hat_grenze(self) -> bool:
        return self.verschiebung_mm is not None or self.verdrehung_grad is not None

    def verschiebung(self, nummer: int, bewegung: np.ndarray) -> np.ndarray | None:
        """Je Punkt der zählende Betrag in mm; `None`, wenn die Grenze im Lastfall nicht gilt."""
        v = np.asarray(bewegung).reshape(-1, 3)
        if self.richtungen is None:
            return np.linalg.norm(v, axis=1)
        d = self.richtungen.get(nummer)
        return None if d is None else np.abs(v @ d)

    def verdrehung(self, bewegung: np.ndarray) -> float:
        """Der Winkel der gemeinsamen Drehung aller Punkte, in Grad."""
        anteile = drehanteile(self.orte_mm, self.gewichte)
        return math.degrees(float(np.linalg.norm(drehung(anteile, bewegung))))


def pruefe_bewegungsgrenze(wert: float | None, einheit: str, stelle: str) -> None:
    """Raises: ValueError, wenn die Grenze gesetzt und keine positive Zahl ist."""
    if wert is not None and (not math.isfinite(wert) or wert <= 0.0):
        raise ValueError(
            f"{stelle}: Die Grenze muss eine positive Zahl in {einheit} sein, angegeben ist {wert}."
        )


def gemeinsame_punkte(grenzen: Sequence[Kraftgrenze]) -> np.ndarray:
    """Die Knoten aller Kräfte ohne eigene Verschiebungsgrenze; für sie gilt die gemeinsame."""
    ohne = [g.knoten for g in grenzen if g.verschiebung_mm is None]
    return np.unique(np.concatenate(ohne)) if ohne else np.empty(0, dtype=np.int64)
