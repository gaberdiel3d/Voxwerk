"""messung_float32.py

Messskript der Beschleunigungsreihe vom 17.11.2026 (Ergebnisse: docs/beschleunigung_und_speicher.md,
docs/arbeitsstand.md). Spike, kein Produktcode; Aufruf siehe Quelltext. Pfade auf Eingabedateien
(Checkpoints, Konfiguration test1_1mm.yaml) stammen aus dem Arbeitsordner der Sitzung und sind
anzupassen.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise, kein Produktcode

import sys, time, numpy as np, scipy.sparse as sp

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import aufbau as A
import voxwerk.fem.mehrgitter as M
from voxwerk.fem.mehrgitter import (
    Hierarchie,
    v_zyklus,
    pcg,
    baue_hierarchie,
    TSCHEBYSCHOW_GRAD,
    LOESER_KEIM,
)
from voxwerk.fem.parallel import parallelisiere, THREAD_SCHWELLE
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale
from voxwerk.fem.operator import simp_skalierung

voxel = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
auf = A.aufgabe(voxel)
kette = baue_entwurfskette(auf)
fun = baue_funktionale(auf, kette, mit_festigkeit=False, suche_grob=False, warmstart=False)
op = fun.operator
x = np.clip(A.zufallsentwurf(auf.zonen.n_aktiv), 0.3, 1.0)
d = kette.forward(x)
dichte = np.zeros(auf.gitter.nel)
dichte[auf.zonen.aktiv] = d if d.size == auf.zonen.n_aktiv else d[auf.zonen.aktiv]
skal = simp_skalierung(dichte, 1e-9, 3.0)
K = op.zusammenbauen(skal)
struktur = op.mehrgitterstruktur()
print("ndof", K.shape[0], "nnz", K.nnz, flush=True)
h = baue_hierarchie(struktur, K, skal, LOESER_KEIM)


def par(h, dt):
    f = lambda m: parallelisiere(m.astype(dt) if hasattr(m, "astype") else m, THREAD_SCHWELLE)
    lu = h.grob_lu

    class LU:
        shape = lu.shape
        nnz = lu.nnz

        def solve(self, b):
            return np.asarray(lu.solve(np.asarray(b, np.float64)), dtype=dt)

    return Hierarchie(
        matrizen=[f(m) for m in h.matrizen],
        prolongationen=[f(m) for m in h.prolongationen],
        restriktionen=[f(m) for m in h.restriktionen],
        diagonalen_inv=[np.asarray(v, dt) for v in h.diagonalen_inv],
        lambda_max=list(h.lambda_max),
        grob_lu=(LU() if dt == np.float32 else lu),
    )


h64, h32 = par(h, np.float64), par(h, np.float32)
rng = np.random.default_rng(0)
b = rng.standard_normal(K.shape[0])
frei = np.ones(K.shape[0], bool)


def zeit(fn, n=5):
    fn()
    t = []
    for _ in range(n):
        a = time.perf_counter()
        fn()
        t.append(time.perf_counter() - a)
    return sorted(t)[len(t) // 2]


t64 = zeit(lambda: v_zyklus(h64, b, TSCHEBYSCHOW_GRAD))
b32 = b.astype(np.float32)
t32 = zeit(lambda: v_zyklus(h32, b32, TSCHEBYSCHOW_GRAD))
print(
    f"V-Zyklus: float64 {t64 * 1e3:.1f} ms, float32 {t32 * 1e3:.1f} ms, Faktor {t64 / t32:.2f}",
    flush=True,
)
A64 = parallelisiere(K, THREAD_SCHWELLE)
A32 = parallelisiere(K.astype(np.float32), THREAD_SCHWELLE)
x64 = b
x32 = b32
print(
    f"Matrix-Vektor fein: float64 {zeit(lambda: A64 @ x64) * 1e3:.1f} ms, float32 {zeit(lambda: A32 @ x32) * 1e3:.1f} ms",
    flush=True,
)
# CG mit beiden Vorkonditionierern
for name, m in (
    ("float64", lambda r: v_zyklus(h64, r, TSCHEBYSCHOW_GRAD)),
    (
        "float32",
        lambda r: v_zyklus(h32, r.astype(np.float32), TSCHEBYSCHOW_GRAD).astype(np.float64),
    ),
):
    t = time.perf_counter()
    u, n, grund = pcg(A64, b, m, None, 1e-8, 300)
    dt_ = time.perf_counter() - t
    res = np.linalg.norm(K @ u - b) / np.linalg.norm(b)
    print(
        f"PCG mit Vorkonditionierer {name}: {n} Schritte ({grund}), {dt_:.2f} s, echtes Residuum {res:.2e}",
        flush=True,
    )
