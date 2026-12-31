# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Frequenzbereiche, in denen das Bauteil nicht mitschwingen soll (Nutzer, 31.12.2026)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

FREQUENZ_MAX_HZ = 100_000.0
"""Obergrenze der Eingabe, wie bei „Resonanzfrequenzen bis“."""


@dataclass(frozen=True)
class Frequenzbereich:
    """Von `von_Hz` bis `bis_Hz` soll keine Resonanzfrequenz liegen."""

    name: str
    von_Hz: float
    bis_Hz: float

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Der Frequenzbereich braucht einen Namen.")
        zahlen_da = all(
            isinstance(w, int | float) and not isinstance(w, bool) and math.isfinite(w)
            for w in (self.von_Hz, self.bis_Hz)
        )
        if not zahlen_da or not 0.0 <= self.von_Hz < self.bis_Hz <= FREQUENZ_MAX_HZ:
            raise ValueError(
                f"Der Frequenzbereich '{self.name}' geht von {self.von_Hz} bis {self.bis_Hz} Hz. "
                "Das Ende muss über dem Anfang liegen, der Anfang bei 0 oder darüber und das Ende "
                f"höchstens bei {FREQUENZ_MAX_HZ:.0f} Hz."
            )

    def enthaelt(self, frequenz_Hz: float) -> bool:
        return self.von_Hz <= frequenz_Hz <= self.bis_Hz


@dataclass(frozen=True)
class Punktmasse:
    """Eine Punktmasse am Gitter: Sie schwingt mit den Knoten ihrer Flächen mit."""

    name: str
    masse_t: float
    knoten: np.ndarray
    schwerpunkt_mm: np.ndarray
    """Druckkoordinaten."""


@dataclass(frozen=True)
class Bereichsbefund:
    """Ein Frequenzbereich gegen die Resonanzfrequenzen des fertigen Bauteils."""

    bereich: Frequenzbereich
    darin_Hz: tuple[float, ...]
    darunter_Hz: tuple[float, ...]
    vollstaendig: bool
    """Ob alle Frequenzen bis zum Ende des Bereichs bekannt sind; sonst belegt ein leeres
    `darin_Hz` nichts."""

    @property
    def frei(self) -> bool:
        return self.vollstaendig and not self.darin_Hz


def pruefe_bereich(
    bereich: Frequenzbereich, frequenzen_Hz: Sequence[float], vollstaendig: bool
) -> Bereichsbefund:
    """`frequenzen_Hz`: die tiefsten, lückenlos. Liegt eine über dem Bereich, fehlt darin keine;
    sonst sagt `vollstaendig`, ob es bis zum Ende des Bereichs noch weitere gibt."""
    werte = sorted(float(f) for f in frequenzen_Hz)
    return Bereichsbefund(
        bereich,
        tuple(f for f in werte if bereich.enthaelt(f)),
        tuple(f for f in werte if f < bereich.von_Hz),
        vollstaendig or bool(werte and werte[-1] > bereich.bis_Hz),
    )


def frequenzausnutzung(befunde: Sequence[Bereichsbefund], frequenzen_Hz: Sequence[float]) -> float:
    """(Bereichsende / Frequenz)² an der engsten Stelle: über 1 liegt eine Frequenz im Bereich.

    Wie Verformung und Festigkeit fällt der Wert mit der Steifigkeit; damit rechnet die Suche
    „So leicht wie möglich“.
    """
    werte = [
        max((b.bereich.bis_Hz / f) ** 2, float(np.nextafter(1.0, 2.0)))
        for b in befunde
        for f in b.darin_Hz
    ]
    if werte:
        return max(werte)
    ende = max(b.bereich.bis_Hz for b in befunde)
    return max(((ende / f) ** 2 for f in frequenzen_Hz if f > ende), default=0.0)


def oberes_ende_Hz(bereiche: Sequence[Frequenzbereich]) -> float | None:  # noqa: N802 -- Einheit
    """Das höchste Ende aller Bereiche; None ohne Bereich."""
    return max((b.bis_Hz for b in bereiche), default=None)
