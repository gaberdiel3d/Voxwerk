"""messung_matrixfrei.py

Messskript der Beschleunigungsreihe vom 17.11.2026 (Ergebnisse: docs/beschleunigung_und_speicher.md,
docs/arbeitsstand.md). Spike, kein Produktcode; Aufruf siehe Quelltext. Pfade auf Eingabedateien
(Checkpoints, Konfiguration test1_1mm.yaml) stammen aus dem Arbeitsordner der Sitzung und sind
anzupassen.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise, kein Produktcode

import sys, time, numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import aufbau as A
from numba import njit, prange, set_num_threads
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale
from voxwerk.fem.operator import simp_skalierung
from voxwerk.fem.parallel import parallelisiere, THREAD_SCHWELLE


@njit(cache=True, parallel=True)
def mf_matvec(x, y, ke, skal, nx, ny, nz, farbe_el, farbe_start):
    """y += K x elementweise; Elemente einer Farbe teilen keine Knoten (keine Schreibkonflikte)."""
    nxn = nx + 1
    nyn = ny + 1
    for f in range(8):
        lo = farbe_start[f]
        hi = farbe_start[f + 1]
        for idx in prange(lo, hi):
            e = farbe_el[idx]
            ex = e % nx
            ey = (e // nx) % ny
            ez = e // (nx * ny)
            ue = np.empty(24)
            ye = np.zeros(24)
            dofs = np.empty(24, np.int64)
            for kn in range(8):
                dx = kn & 1
                dy = (kn >> 1) & 1
                dz = (kn >> 2) & 1
                node = (ex + dx) + nxn * ((ey + dy) + nyn * (ez + dz))
                for d in range(3):
                    dofs[3 * kn + d] = 3 * node + d
                    ue[3 * kn + d] = x[3 * node + d]
            s = skal[e]
            for i in range(24):
                acc = 0.0
                for j in range(24):
                    acc += ke[i, j] * ue[j]
                ye[i] = acc * s
            for i in range(24):
                y[dofs[i]] += ye[i]


voxel = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
auf = A.aufgabe(voxel)
kette = baue_entwurfskette(auf)
fun = baue_funktionale(auf, kette, mit_festigkeit=False, suche_grob=False, warmstart=False)
op = fun.operator
g = auf.gitter
x_ = np.clip(A.zufallsentwurf(auf.zonen.n_aktiv), 0.3, 1.0)
d = kette.forward(x_)
dichte = np.zeros(g.nel)
dichte[auf.zonen.aktiv] = d if d.size == auf.zonen.n_aktiv else d[auf.zonen.aktiv]
skal = simp_skalierung(dichte, 1e-9, 3.0)
K = op.zusammenbauen_ohne_lager(skal)
ke = np.asarray(op.elementmatrix)
nx, ny, nz = g.nelx, g.nely, g.nelz
e = np.arange(g.nel)
ex = e % nx
ey = (e // nx) % ny
ez = e // (nx * ny)
farbe = (ex % 2) + 2 * (ey % 2) + 4 * (ez % 2)
ordn = np.argsort(farbe, kind="stable")
farbe_el = e[ordn].astype(np.int64)
farbe_start = np.concatenate([[0], np.cumsum(np.bincount(farbe, minlength=8))]).astype(np.int64)
rng = np.random.default_rng(0)
xv = rng.standard_normal(g.ndof)
y = np.zeros(g.ndof)
mf_matvec(xv, y, ke, skal, nx, ny, nz, farbe_el, farbe_start)
ref = K @ xv
print(
    f"ndof {g.ndof}, nel {g.nel}; Abweichung matrixfrei gegen CSR: {np.max(np.abs(y - ref)) / np.max(np.abs(ref)):.2e}",
    flush=True,
)


def zeit(fn, n=7):
    fn()
    t = []
    for _ in range(n):
        a = time.perf_counter()
        fn()
        t.append(time.perf_counter() - a)
    return sorted(t)[len(t) // 2]


P = parallelisiere(K, THREAD_SCHWELLE)
print(
    f"CSR scipy seriell {zeit(lambda: K @ xv) * 1e3:.1f} ms | ParallelCsr (4 Threads) {zeit(lambda: P @ xv) * 1e3:.1f} ms | CSR-Speicher {(K.data.nbytes + K.indices.nbytes + K.indptr.nbytes) / 2**30:.2f} GB",
    flush=True,
)
for th in (1, 4, 6, 12):
    set_num_threads(th)

    def lauf():
        y[:] = 0.0
        mf_matvec(xv, y, ke, skal, nx, ny, nz, farbe_el, farbe_start)

    print(f"matrixfrei Numba {th:2d} Threads: {zeit(lauf) * 1e3:.1f} ms", flush=True)
