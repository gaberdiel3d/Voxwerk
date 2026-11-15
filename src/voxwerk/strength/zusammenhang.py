"""Zusammenhangsprüfung vor dem Lösen: Material, das nicht am Lager hängt, trägt nichts.

**Der Anlass** (Profilmessung 11.11.2026, `docs/arbeitsstand.md`): Ein abgebrochener Lauf ließ ein
Bauteil aus zwei losen Teilen zurück. Das Gleichungssystem der binarisierten Prüfung war singulär
(die losen Teile hängen nur an der Reststeifigkeit `e_min` leerer Elemente), der AMG-Löser
scheiterte nach 2000 Iterationen, und der Rückfall auf ein direktes Verfahren kostete 547 s von
elf Minuten.

Lose Teile ohne Last tragen nichts; sie werden **vor dem Lösen** aus der Rechnung genommen. Last an
einem losen Teil lässt sich nicht lösen und wird gemeldet (`kraefte_auf_losem_material`).

**Zusammenhang wie in der FE-Rechnung:** Elemente, die einen Knoten teilen -- auch nur eine Kante
oder Ecke --, sind über die Steifigkeitsmatrix gekoppelt. Gerechnet wird auf dem Elementgitter mit
26er-Nachbarschaft (`scipy.ndimage.label`); das braucht keine Matrix und kaum Speicher.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage

_NACHBARSCHAFT = np.ones((3, 3, 3), dtype=bool)
"""26er-Nachbarschaft: Elemente mit gemeinsamem Knoten (Fläche, Kante oder Ecke)."""


def tragende_elemente(gitter, materiell: np.ndarray, gesperrte_dofs: np.ndarray) -> np.ndarray:
    """Die Elemente des Materials, die über Knoten mit einem Lagerknoten zusammenhängen.

    Args:
        gitter: Das Voxelgitter.
        materiell: Elementmaske, Form (nel,): was als Material gilt (fest oder binarisiert).
        gesperrte_dofs: Die gesperrten Freiheitsgrade des Lagers.

    Returns:
        Elementmaske, Form (nel,): Teilmenge von `materiell`. Ohne Material am Lager ist sie leer.

    Raises:
        ValueError: wenn die Maske nicht zu den Elementen des Gitters passt.
    """
    maske = np.asarray(materiell, dtype=bool).ravel()
    if maske.size != gitter.nel:
        raise ValueError(f"Die Maske braucht {gitter.nel} Elemente, angegeben sind {maske.size}.")
    if not np.any(maske):
        return np.zeros(gitter.nel, dtype=bool)

    etiketten, _anzahl = ndimage.label(
        maske.reshape(gitter.nelz, gitter.nely, gitter.nelx), structure=_NACHBARSCHAFT
    )
    etiketten = etiketten.ravel()

    lagerknoten = np.zeros(gitter.nknoten, dtype=bool)
    lagerknoten[np.unique(np.asarray(gesperrte_dofs, dtype=np.int64) // 3)] = True
    am_lager = lagerknoten[gitter.elementknoten()].any(axis=1) & maske
    gestuetzt = np.unique(etiketten[am_lager])
    gestuetzt = gestuetzt[gestuetzt > 0]
    return maske & np.isin(etiketten, gestuetzt)


def kraefte_auf_losem_material(
    gitter, tragend: np.ndarray, materiell: np.ndarray, kraft_N: np.ndarray
) -> bool:
    """Greift Last an einem Knoten an, der nur an **losem** Material hängt?

    Lose ist Material, das zu `materiell` gehört, aber nicht zu `tragend`. Last an einem losen
    Teil lässt sich nicht lösen: Das Teil hat kein Lager. Last an Knoten, die an gar keinem
    Material hängen, gehört nicht hierher (sie wirkt im Leeren, wie bisher).

    Raises:
        ValueError: bei einem Kraftvektor, der nicht zu den Freiheitsgraden des Gitters passt.
    """
    kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    if kraft.size != gitter.ndof:
        raise ValueError(
            f"Der Kraftvektor braucht {gitter.ndof} Freiheitsgrade, angegeben sind {kraft.size}."
        )
    belastet = np.unique(np.flatnonzero(kraft) // 3)
    if belastet.size == 0:
        return False
    lose = np.asarray(materiell, dtype=bool) & ~np.asarray(tragend, dtype=bool)
    an_losem = np.zeros(gitter.nknoten, dtype=bool)
    an_losem[gitter.elementknoten()[lose].ravel()] = True
    return bool(np.any(an_losem[belastet]))
