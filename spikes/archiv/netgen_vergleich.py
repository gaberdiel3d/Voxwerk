"""Netgen auf derselben STL-Haut: zuerst Netzqualitaet, dann FE."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from netgen.stl import STLGeometry


def _qualitaet(knoten: np.ndarray, tets: np.ndarray) -> dict:
    kanten = []
    for a in range(4):
        for b in range(a + 1, 4):
            kanten.append(np.linalg.norm(knoten[tets[:, a]] - knoten[tets[:, b]], axis=1))
    laengen = np.max(kanten, axis=0)
    a, b, c, d = (knoten[tets[:, i]] for i in range(4))
    volumen = np.abs(np.einsum("ij,ij->i", a - d, np.cross(b - d, c - d)) / 6.0)
    flaechen = np.zeros(len(tets))
    for i, j, k in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)):
        flaechen += (
            np.linalg.norm(
                np.cross(
                    knoten[tets[:, j]] - knoten[tets[:, i]],
                    knoten[tets[:, k]] - knoten[tets[:, i]],
                ),
                axis=1,
            )
            / 2.0
        )
    guete = 36.0 * volumen / (np.sqrt(6.0) * flaechen * laengen)
    return {
        "tetraeder": len(tets),
        "knoten": len(knoten),
        "laengste_kante_mm": float(np.max(laengen)),
        "guete_min": float(np.min(guete)),
        "guete_q01": float(np.quantile(guete, 0.01)),
        "guete_median": float(np.median(guete)),
        "degeneriert": int(np.count_nonzero(volumen <= 1e-12)),
    }


def main() -> None:
    stl = Path(sys.argv[1])
    kante = float(sys.argv[2]) if len(sys.argv) > 2 else 2.0
    ziel = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("ergebnisse/netgen_2mm.npz")
    beginn = time.perf_counter()
    geometrie = STLGeometry(str(stl))
    netz = geometrie.GenerateMesh(
        maxh=kante,
        grading=0.2,
        segmentsperedge=2.0,
        optimize3d="cmdmustm",
        optsteps3d=5,
        elsizeweight=0.5,
    )
    sekunden = time.perf_counter() - beginn
    knoten = np.asarray([punkt.p for punkt in netz.Points()], dtype=np.float64)
    tets = np.asarray([element.vertices for element in netz.Elements3D()], dtype=np.int64) - 1
    ziel.parent.mkdir(parents=True, exist_ok=True)
    np.savez(ziel, knoten=knoten, tets=tets)
    ausgabe = _qualitaet(knoten, tets)
    ausgabe["sekunden"] = sekunden
    ausgabe["qualitaet_bestanden"] = bool(
        ausgabe["guete_min"] >= 0.01
        and ausgabe["guete_median"] >= 0.3
        and ausgabe["laengste_kante_mm"] <= 3.0
        and ausgabe["degeneriert"] == 0
    )
    ziel.with_suffix(".json").write_text(json.dumps(ausgabe, indent=2), encoding="utf-8")
    print(json.dumps(ausgabe, indent=2), flush=True)


if __name__ == "__main__":
    main()
