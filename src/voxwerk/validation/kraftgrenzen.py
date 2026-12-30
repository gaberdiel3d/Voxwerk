# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Grenzen je Kraft am fertigen Netz: erreichter Wert gegen Erlaubtes (Konzept, „Grenzen je
Kraft“). Gemessen wird mit `core.bewegung`, wie in der Optimierung."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Any

import numpy as np

from voxwerk.core.bewegung import Kraftgrenze, gemeinsame_punkte

VERSCHIEBUNG = "verschiebung"
VERDREHUNG = "verdrehung"


@dataclass(frozen=True)
class Grenzbefund:
    """Eine Grenze einer Kraft in einem Lastfall."""

    kraft: str
    lastfall: str
    art: str
    """`VERSCHIEBUNG` (mm) oder `VERDREHUNG` (Grad)."""
    richtung: str
    """In welcher Richtung die Verschiebung zählt (`core.bewegung`); bei Verdrehung „alle“."""
    erreicht: float
    grenze: float

    @property
    def einheit(self) -> str:
        return "Grad" if self.art == VERDREHUNG else "mm"

    @property
    def anteil(self) -> float:
        return self.erreicht / self.grenze

    @property
    def eingehalten(self) -> bool:
        return self.erreicht <= self.grenze

    def meldung(self) -> str:
        """Die Zeile für das Protokoll."""
        if self.art == VERDREHUNG:
            return (
                f"  Lastfall {self.lastfall}: '{self.kraft}' verdreht sich um {self.erreicht:.3g} "
                f"Grad, erlaubt sind {self.grenze:.3g} Grad."
            )
        return (
            f"  Lastfall {self.lastfall}: '{self.kraft}' verschiebt sich um {self.erreicht:.3g} "
            f"mm, erlaubt sind {self.grenze:.3g} mm."
        )


def ecken_mit_flaeche(netz: Any, facetten: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Die Ecken von Randfacetten und je Ecke ihr Anteil an der Fläche in mm^2."""
    dreiecke = netz.facets[:, facetten]  # (3, Facetten)
    a, b, c = (netz.p[:, dreiecke[i]].T for i in range(3))
    flaeche = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    ecken, stelle = np.unique(dreiecke, return_inverse=True)
    return ecken, np.bincount(stelle.ravel(), weights=np.tile(flaeche / 3.0, 3))


def kraftgrenzen_am_netz(
    grenzen: Sequence[Kraftgrenze],
    konfiguration: Any,
    system: Any,
    basis: Any,
    punkte: np.ndarray,
    toleranz_mm: float,
) -> tuple[Kraftgrenze, ...]:
    """Dieselben Grenzen auf den Knoten des Netzes (Ecken und Kantenmitten).

    Für die Drehung zählen die Ecken, gewichtet nach Fläche; für die Verschiebung alle Knoten.
    """
    from voxwerk.validation.am_netz import lastfacetten

    angaben = {k.name: k for k in konfiguration.kraefte}
    ergebnis = []
    for g in grenzen:
        facetten = lastfacetten(angaben[g.name], system, basis, toleranz_mm)[0]
        knoten = np.unique(basis.get_dofs(facetten).all() // 3)
        ecken, flaeche = ecken_mit_flaeche(basis.mesh, facetten)
        gewichte = np.zeros(knoten.size)
        gewichte[np.searchsorted(knoten, basis.nodal_dofs[0, ecken] // 3)] = flaeche
        ergebnis.append(replace(g, knoten=knoten, orte_mm=punkte[knoten], gewichte=gewichte))
    return tuple(ergebnis)


def pruefe_kraftgrenzen(
    grenzen: Sequence[Kraftgrenze], nummer: int, lastfall: str, u: np.ndarray
) -> list[Grenzbefund]:
    """Alle Grenzen in einem Lastfall bei der Verschiebung `u` (alle Freiheitsgrade)."""
    feld = np.asarray(u, dtype=np.float64).reshape(-1, 3)
    befunde = []
    for g in grenzen:
        bewegung = feld[g.knoten]
        if g.verschiebung_mm is not None:
            betrag = g.verschiebung(nummer, bewegung)
            if betrag is not None:
                befunde.append(
                    Grenzbefund(
                        g.name,
                        lastfall,
                        VERSCHIEBUNG,
                        g.richtung,
                        float(betrag.max()),
                        g.verschiebung_mm,
                    )
                )
        if g.verdrehung_grad is not None:
            winkel = g.verdrehung(bewegung)
            befunde.append(
                Grenzbefund(g.name, lastfall, VERDREHUNG, "alle", winkel, g.verdrehung_grad)
            )
    return befunde


def pruefe_loesungen(
    grenzen: Sequence[Kraftgrenze],
    nummern: Sequence[int],
    loesungen: Sequence[np.ndarray],
    gemeinsam_mm: float | None,
) -> list[Grenzbefund]:
    """Alle Grenzen in allen Lastfällen am Voxelmodell, auch die gemeinsame (`kraft` leer)."""
    rest = gemeinsame_punkte(grenzen)
    befunde: list[Grenzbefund] = []
    for nummer, u in zip(nummern, loesungen, strict=True):
        befunde += pruefe_kraftgrenzen(grenzen, nummer, str(nummer), u)
        if gemeinsam_mm is not None and rest.size:
            betrag = np.linalg.norm(np.asarray(u).reshape(-1, 3)[rest], axis=1)
            befunde.append(
                Grenzbefund(
                    "", str(nummer), VERSCHIEBUNG, "alle", float(betrag.max()), gemeinsam_mm
                )
            )
    return befunde


def engste(befunde: Sequence[Grenzbefund]) -> Grenzbefund | None:
    """Die Grenze, die am weitesten ausgenutzt ist; None ohne Grenze."""
    return max(befunde, key=lambda b: b.anteil, default=None)


def schlimmste_je_grenze(befunde: Sequence[Grenzbefund]) -> tuple[Grenzbefund, ...]:
    """Je Kraft und Art der Lastfall, der am meisten braucht, in der Reihenfolge der Kräfte."""
    aus: dict[tuple[str, str], Grenzbefund] = {}
    for b in befunde:
        alt = aus.get((b.kraft, b.art))
        if alt is None or b.erreicht > alt.erreicht:
            aus[b.kraft, b.art] = b
    return tuple(aus.values())
