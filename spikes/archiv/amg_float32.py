"""float32-Hierarchie als Vorkonditionierer fuer ein float64-CG.

Die Bandbreite begrenzt die Mehrkernrechnung (siehe spmv_threads.py). Eine
float32-Hierarchie halbiert den Speicherverkehr des V-Zyklus; CG und das echte
Residuum bleiben float64, die Loesung ist also gleich genau.

Aufruf: python spikes/amg_float32.py
"""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pyamg
import scipy.sparse as sp
from scipy.sparse.linalg import LinearOperator, cg

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.fem.loeser import LOESER_KEIM, SUCHTOLERANZ, starrkoerpermoden
from strukturoptimierer.fem.operator import simp_skalierung
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.optimize.lauf import baue_funktionale


def main() -> None:
    wurzel = Path.cwd()
    konf = replace(
        lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufgabe = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe
    operator = baue_funktionale(aufgabe).operator
    kraft = aufgabe.lastfaelle[0].kraft_N
    moden = starrkoerpermoden(aufgabe.gitter.knotenkoordinaten())
    dichte = np.asarray(np.load(wurzel / "ergebnisse" / "tet_mit_festigkeit.npz")["dichte"])
    a = sp.csr_matrix(operator.zusammenbauen(simp_skalierung(dichte.ravel(), strafexponent=3.0)))
    n = a.shape[0]

    for name, typ in (("float64", np.float64), ("float32", np.float32)):
        np.random.seed(LOESER_KEIM)  # noqa: NPY002
        t = time.perf_counter()
        h = pyamg.smoothed_aggregation_solver(a.astype(typ), B=moden.astype(typ))
        aufbau = time.perf_counter() - t
        vz = h.aspreconditioner()
        schritte = {"zahl": 0}

        def anwenden(r, vz=vz, typ=typ, schritte=schritte):
            schritte["zahl"] += 1
            return np.asarray(vz(np.asarray(r, dtype=typ)), dtype=np.float64)

        m = LinearOperator((n, n), matvec=anwenden, dtype=np.float64)
        t = time.perf_counter()
        u, info = cg(a, kraft, rtol=SUCHTOLERANZ, maxiter=500, M=m)
        loesen = time.perf_counter() - t
        rest = float(np.linalg.norm(kraft - a @ u) / np.linalg.norm(kraft))
        print(
            f"{name}: Aufbau {aufbau:6.1f} s  Loesen {loesen:6.1f} s "
            f" V-Zyklen {schritte['zahl']:3d}"
            f"  je Zyklus {loesen / max(schritte['zahl'], 1):5.2f} s  info {info}"
            f"  Rest {rest:.2e}  c {kraft @ u:.9f}",
            flush=True,
        )


if __name__ == "__main__":
    main()
