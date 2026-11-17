"""Numba-Kern fuer den Brueckenterm des Ueberhangfilters: Messung gegen NumPy (17.11.2026).

Spike, kein Produktcode (Numba ist keine Abhaengigkeit des Projekts). Aufruf in einer Umgebung mit
Numba (BSD-2; llvmlite BSD-2 und Apache-2.0 mit LLVM-Ausnahme):

    python spikes/numba_bruecke/messung.py 1.0 <checkpoint.npz eines Laufs>

Ergebnis am Beispielbauteil bei 1 mm (153 x 77 x 27, 25 Schichten mit Anker, echter Entwurf):
vorwaerts 1783 -> 193 ms (12 Threads, bitgleich), Gewichte rueckwaerts 3808 -> 1009 ms
(Abweichung 1e-15 relativ). Siehe docs/arbeitsstand.md, Nachtrag 17.11.2026.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise (Semikolons, lange Zeilen), kein Produktcode

import dataclasses
import os
import sys
import time
from pathlib import Path

import numpy as np
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(Path(__file__).parent.parent))
from numba import set_num_threads, get_num_threads
from kerne import vor_kern, rueck_kern
from voxwerk.config.lesen import lies_konfiguration
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.optimize.lauf import baue_entwurfskette
from voxwerk.manufacturing.ueberhang import Ueberhangfilter, Brueckengewichte, _hoch

voxel = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
if os.environ.get("KONFIG"):  # eine andere Aufgabe (z. B. Kopfhalter), Voxelkante wie dort
    konf = lies_konfiguration(Path(os.environ["KONFIG"]))
else:
    konf = dataclasses.replace(
        lies_konfiguration(Path(__file__).parents[2] / "examples" / "test1_kragarm.yaml"),
        voxelgroesse_mm=voxel,
    )
auf = baue_aufgabe(konf).aufgabe
kette = baue_entwurfskette(auf)
st = next(s for s in kette.stufen if isinstance(s, Ueberhangfilter))
x = np.load(sys.argv[2])["x"]
feld, lauf = st._lauf_zu(x)
p = float(st.p)
gerade = p % 2.0 == 0.0
pn = int(p) if p == int(p) and p >= 2 else 0
gr = st._brueckengruppen
g_dy = np.array([r[0] for r, *_ in gr], np.int64)
g_dx = np.array([r[1] for r, *_ in gr], np.int64)
amax = np.array([m for _, m, _, _ in gr], np.int64)
bmax = np.array([m for _, _, m, _ in gr], np.int64)
off_a = np.concatenate([[0], np.cumsum(amax + bmax + 1)[:-1]]).astype(np.int64)
off_x = np.concatenate([[0], np.cumsum(np.maximum(amax + bmax - 1, 1))[:-1]]).astype(np.int64)
pa, pb, pg, pq = [], [], [], []
for gi, (r, am, bm, paare) in enumerate(gr):
    for a, b in paare:
        pa.append(a)
        pb.append(b)
        pg.append(gi)
        pq.append(st._q_paare[(a, b)])
pa = np.array(pa, np.int64)
pb = np.array(pb, np.int64)
pg = np.array(pg, np.int64)
pq = np.array(pq, float)
pinv = 1.0 / pq
ny, nx = feld.shape[1:]
na = int((amax + bmax + 1).sum())
nxw = int(np.maximum(amax + bmax - 1, 1).sum())
nt = int((pa + pb + 1).max())
scr_u = np.empty((ny, nt))
scr_r = np.empty((ny, nt))
schichten = [s for s in range(st.bettschicht + 1, feld.shape[0]) if lauf.anker[s] is not None]
out = np.empty((ny, nx))


def vor(s):
    anker, rho = lauf.anker[s], feld[s]
    vor_kern((1.0 - anker) ** p, (1.0 - rho) ** p, g_dy, g_dx, pg, pa, pb, pinv, p, gerade, out)
    return out


def rueck(s):
    gross_xi, anker, bruecke, rho = lauf.gross_xis[s], lauf.anker[s], lauf.bruecken[s], feld[s]
    v_, teiler = st._normierter_anteil([gross_xi, bruecke], p)
    gem_gross = _hoch(gross_xi / teiler, p - 1.0)
    WA = np.zeros((na, ny, nx))
    WX = np.zeros((nxw, ny, nx))
    W0 = np.zeros((ny, nx))
    rueck_kern(
        1.0 - anker,
        1.0 - rho,
        teiler,
        g_dy,
        g_dx,
        amax,
        off_a,
        off_x,
        pg,
        pa,
        pb,
        pq,
        p,
        pn,
        gerade,
        scr_u,
        scr_r,
        WA,
        WX,
        W0,
    )
    da, dxd = {}, {(0, 0): W0}
    for g, (rr, am, bm, paare) in enumerate(gr):
        dy, dxx = rr
        for v in [*range(-am, 0), *range(1, bm + 1)]:
            da[(v * dy, v * dxx)] = WA[off_a[g] + am + v]
        for v in range(-(am - 1), bm):
            if v != 0:
                dxd[(v * dy, v * dxx)] = WX[off_x[g] + v + am - 1]
    return Brueckengewichte(v_, gem_gross, da, dxd)


set_num_threads(12)
vor(schichten[0])
rueck(schichten[0])
fe = 0.0
for s in schichten[::4]:
    ref = st._bruecke(lauf.anker[s], feld[s])
    fe = max(fe, float(np.max(np.abs(vor(s) - ref))))
print(f"Vorwaerts: groesste absolute Abweichung {fe:.2e} (0 = bitgleich)", flush=True)
rng = np.random.default_rng(3)
worst = 0.0
for s in schichten[::5]:
    ntr = [rng.standard_normal((ny, nx)) for _ in range(3)]
    a_ = [np.zeros_like(feld) for _ in range(3)]
    b_ = [np.zeros_like(feld) for _ in range(3)]
    ra = st._bruecken_rueckwaerts(s, feld, lauf, ntr, a_)
    rb = st._bruecken_rueckwaerts(s, feld, lauf, ntr, b_, rueck(s))
    for u, v in zip(ra + a_, rb + b_):
        worst = max(worst, float(np.max(np.abs(u - v)) / max(np.max(np.abs(u)), 1e-300)))
print(f"Rueckwaerts: groesste relative Abweichung {worst:.2e}", flush=True)


def zeit(fn, n=3):
    t = []
    for _ in range(n):
        a = time.perf_counter()
        fn()
        t.append(time.perf_counter() - a)
    return sorted(t)[len(t) // 2]


tn_v = zeit(lambda: [st._bruecke(lauf.anker[s], feld[s]) for s in schichten])
tn_r = zeit(lambda: [st._brueckengewichte(s, feld, lauf) for s in schichten])
print(
    f"NumPy seriell ueber {len(schichten)} Schichten: vorwaerts {tn_v * 1e3:.0f} ms, rueckwaerts-Gewichte {tn_r * 1e3:.0f} ms",
    flush=True,
)
for th in (1, 4, 6, 12):
    set_num_threads(th)
    tv = zeit(lambda: [vor(s) for s in schichten])
    tr = zeit(lambda: [rueck(s) for s in schichten])
    print(
        f"Numba {th:2d} Threads: vorwaerts {tv * 1e3:6.0f} ms (x{tn_v / tv:5.2f}) | rueckwaerts {tr * 1e3:6.0f} ms (x{tn_r / tr:5.2f})",
        flush=True,
    )
