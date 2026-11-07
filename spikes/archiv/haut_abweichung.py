"""Wie weit liegt die Außenhaut eines Tetraedernetzes von der eingegebenen Haut?

Gmsh übernimmt die Haut unverändert; fTetWild darf sie innerhalb einer ε-Hülle
(Voreinstellung 1/1000 der Diagonale) verschieben. Das Skript misst bei einem
Netz (`netz.npz` mit `knoten`, `tets`) den Abstand seiner Randflächen zur Eingabehaut
und das Vorzeichen (negativ = nach innen verschoben, das Bauteil wird dünner).

Aufruf: python spikes/haut_abweichung.py <haut.stl> <netz.npz>
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh


def randflaechen(tets: np.ndarray) -> np.ndarray:
    """Dreiecke, die nur zu einem Tetraeder gehören."""
    lokal = ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))
    alle = np.concatenate([tets[:, list(f)] for f in lokal])
    sortiert = np.sort(alle, axis=1)
    _, erster, anzahl = np.unique(sortiert, axis=0, return_index=True, return_counts=True)
    return alle[erster[anzahl == 1]]


def main() -> int:
    haut = trimesh.load(Path(sys.argv[1]), force="mesh")
    netz = np.load(sys.argv[2])
    knoten, tets = netz["knoten"], netz["tets"]
    rand = randflaechen(tets)
    punkte = np.unique(rand)
    orte = knoten[punkte]
    # Positiv = innerhalb der Eingabehaut.
    vorzeichen = trimesh.proximity.signed_distance(haut, orte)
    betrag = np.abs(vorzeichen)
    diagonale = float(np.linalg.norm(haut.bounds[1] - haut.bounds[0]))
    print(f"Randknoten {len(punkte)}, Randdreiecke {len(rand)}, Diagonale {diagonale:.1f} mm")
    print(f"Hülle 1/1000 der Diagonale: {diagonale / 1000:.3f} mm")
    print(
        f"|Abstand| mittel {betrag.mean():.4f}  p50 {np.percentile(betrag, 50):.4f}  "
        f"p99 {np.percentile(betrag, 99):.4f}  max {betrag.max():.4f} mm"
    )
    print(
        f"Vorzeichen: mittel {vorzeichen.mean():+.4f} mm "
        f"(innen {np.mean(vorzeichen > 1e-6):.1%}, aussen {np.mean(vorzeichen < -1e-6):.1%}, "
        f"auf der Haut {np.mean(np.abs(vorzeichen) <= 1e-6):.1%})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
