# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Symmetrie des Entwurfs zu einer achsparallelen Ebene.

Die Entwurfsvariablen werden vor dem Dichtefilter gemittelt:

    y = (x + P x) / 2

`P` ist die Spiegelzuordnung der aktiven Elemente (jedes Element auf sein Spiegelbild, Elemente
ohne aktiven Partner auf sich selbst). Das ist linear, erhält die Summe (damit das Volumen) und ist
eine Projektion (`P` ist eine Involution, also `y` symmetrisch und eine zweite Anwendung ändert
nichts). Rückwärts ist es dieselbe Abbildung, `(g + P g) / 2`. Zwei Ebenen in verschiedenen Achsen
sind zwei Stufen; sie kommutieren, das Ergebnis ist die Mittelung über die vier Spiegelbilder.

Das Rechenmodell wird **nicht** halbiert. Last und Lager müssen nicht symmetrisch sein; die
Symmetrie ist eine Vorgabe an die Form, keine Folge der Aufgabe.

Die Ebene liegt auf einer Gitterebene: Vielfache der halben Voxelkante vom Gitterursprung. Eine
Ebene dazwischen wird auf die nächste verschoben, höchstens um eine Viertelkante (`gitterebene`);
wie weit, meldet der Aufbau. Spiegelt eine Zelle aus dem Gitter hinaus oder trifft auf eine feste
oder leere Zone, bleibt sie frei (`ohne_partner`).
"""

from __future__ import annotations

import numpy as np

from voxwerk.core.problem import Gitter, Zonen
from voxwerk.design.stufen import Entwurfsstufe

ACHSEN = ("x", "y", "z")


def gitterebene(lage_mm: float, ursprung_mm: float, h_mm: float) -> float:
    """Die nächste gültige Ebenenlage: ein Vielfaches der halben Voxelkante vom Ursprung."""
    halbe = 0.5 * float(h_mm)
    return (
        float(ursprung_mm) + float(np.round((float(lage_mm) - float(ursprung_mm)) / halbe)) * halbe
    )


def spiegelpartner(
    gitter: Gitter, zonen: Zonen, achse: int, lage_mm: float
) -> tuple[np.ndarray, int]:
    """Das Spiegelbild jedes Elements an der Ebene (`achse`, `lage_mm`).

    Returns:
        - Form (nel,): die Nummer des Partners; ein Element ohne **aktiven** Partner (und jedes
          nicht aktive) steht für sich selbst. Der Partner eines aktiven Elements auf der Ebene
          ist es selbst und zählt als gepaart.
        - Die Zahl der aktiven Elemente ohne aktiven Partner.

    Raises:
        ValueError: bei unbekannter Achse oder wenn die Ebene das Gitter nicht schneidet (kein
            einziges Element hätte ein Spiegelbild im Gitter).
    """
    if achse not in (0, 1, 2):
        raise ValueError(
            f"Die Achse der Symmetrieebene muss 0, 1 oder 2 sein, angegeben ist {achse}."
        )
    h = gitter.h_mm
    ursprung = float(gitter.ursprung_mm[achse])
    n = (gitter.nelx, gitter.nely, gitter.nelz)[achse]
    lage = gitterebene(lage_mm, ursprung, h)
    m = int(np.round(2.0 * (lage - ursprung) / h))  # ganze Zahl: Lage in halben Voxelkanten
    indizes = list(gitter.elementindizes())
    spiegel = m - 1 - indizes[achse]
    gueltig = (spiegel >= 0) & (spiegel < n)
    if not np.any(gueltig):
        raise ValueError(
            f"Die Symmetrieebene bei {lage_mm:g} mm ({ACHSEN[achse]}-Achse) schneidet das Gitter "
            f"nicht: Es reicht dort von {ursprung:g} bis {ursprung + n * h:g} mm, und kein "
            "Element hätte ein Spiegelbild darin."
        )
    gespiegelt = list(indizes)
    gespiegelt[achse] = np.where(gueltig, spiegel, indizes[achse])
    roh = gitter.elementnummer(*gespiegelt).astype(np.int64)
    aktiv = np.asarray(zonen.aktiv, dtype=bool)
    gepaart = gueltig & aktiv & aktiv[roh]
    partner = np.where(gepaart, roh, np.arange(gitter.nel, dtype=np.int64))
    return partner, int(np.count_nonzero(aktiv & ~gepaart))


class Symmetriestufe(Entwurfsstufe):
    """Mittelt die Entwurfsvariablen mit ihrem Spiegelbild an einer Ebene.

    Args:
        gitter: Das Voxelgitter.
        zonen: Die Zonen; nur aktive Elemente sind Variablen und haben Partner.
        achse: Die Achse, zu der die Ebene senkrecht steht (0, 1, 2 im Druckkoordinatensystem).
        lage_mm: Die Lage der Ebene auf dieser Achse (Druckkoordinatensystem); sie wird auf die
            nächste Gitterebene gelegt (`lage_gitter_mm`).
    """

    def __init__(self, gitter: Gitter, zonen: Zonen, achse: int, lage_mm: float) -> None:
        partner, ohne = spiegelpartner(gitter, zonen, achse, lage_mm)
        aktiv = np.asarray(zonen.aktiv, dtype=bool)
        nummer = np.full(gitter.nel, -1, dtype=np.int64)
        nummer[aktiv] = np.arange(int(np.count_nonzero(aktiv)), dtype=np.int64)
        self.achse = int(achse)
        self.lage_gitter_mm = gitterebene(lage_mm, float(gitter.ursprung_mm[achse]), gitter.h_mm)
        self._partner = nummer[partner[aktiv]]
        self.n_aktiv = int(np.count_nonzero(aktiv))
        self.ohne_partner = ohne
        self.mit_partner = self.n_aktiv - ohne

    def _pruefe(self, werte: np.ndarray, was: str) -> np.ndarray:
        v = np.asarray(werte, dtype=np.float64)
        if v.shape != (self.n_aktiv,):
            raise ValueError(
                f"{was} muss die Form ({self.n_aktiv},) haben (eine je Entwurfsvariable), "
                f"angegeben ist {v.shape}."
            )
        return v

    def forward(self, x: np.ndarray) -> np.ndarray:
        """`(x + P x) / 2`."""
        v = self._pruefe(x, "Die Entwurfsvariablen")
        return 0.5 * (v + v[self._partner])

    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray:
        """`(g + P g) / 2`; die Stufe ist linear und selbstadjungiert (`P` ist eine Involution)."""
        self._pruefe(x, "Die Entwurfsvariablen")
        ableitung = self._pruefe(g, "Die Entwurfsvariablen der Ableitung")
        return 0.5 * (ableitung + ableitung[self._partner])
