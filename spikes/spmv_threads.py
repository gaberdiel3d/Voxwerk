"""Skaliert das Matrix-Vektor-Produkt der 1-mm-Matrix mit Threads?

Die Matrix wird in Zeilenbloecke geteilt; jeder Thread rechnet seinen Block mit
scipy. Skaliert das, gibt scipy die GIL frei und ein Mehrkernweg braucht keine
neue Abhaengigkeit. Skaliert es nicht, ist die Speicherbandbreite oder die GIL
die Grenze.

Aufruf: python spikes/spmv_threads.py
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np
import scipy.sparse as sp

from strukturoptimierer.config.lesen import lies_konfiguration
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
    dichte = np.asarray(np.load(wurzel / "ergebnisse" / "tet_mit_festigkeit.npz")["dichte"])
    a = sp.csr_matrix(operator.zusammenbauen(simp_skalierung(dichte.ravel(), strafexponent=3.0)))
    n = a.shape[0]
    x = np.random.default_rng(0).standard_normal(n)
    print(f"{n} Freiheitsgrade, {a.nnz} Nichtnullen", flush=True)

    def serie(wiederholungen: int = 10) -> float:
        a @ x
        t = time.perf_counter()
        for _ in range(wiederholungen):
            a @ x
        return (time.perf_counter() - t) / wiederholungen

    t1 = serie()
    print(f"seriell: {t1 * 1000:.1f} ms", flush=True)
    referenz = a @ x
    for k in (2, 4, 6, 12):
        grenzen = np.linspace(0, n, k + 1).astype(int)
        bloecke = [a[grenzen[i] : grenzen[i + 1]] for i in range(k)]
        y = np.empty(n)

        def arbeit(i, bloecke=bloecke, grenzen=grenzen, y=y):
            y[grenzen[i] : grenzen[i + 1]] = bloecke[i] @ x

        with ThreadPoolExecutor(k) as pool:
            list(pool.map(arbeit, range(k)))
            t = time.perf_counter()
            for _ in range(10):
                list(pool.map(arbeit, range(k)))
            dt = (time.perf_counter() - t) / 10
        print(
            f"{k:2d} Threads: {dt * 1000:6.1f} ms  Beschleunigung {t1 / dt:4.2f}  "
            f"richtig: {np.allclose(y, referenz, rtol=0, atol=1e-9 * np.abs(referenz).max())}",
            flush=True,
        )


if __name__ == "__main__":
    main()
