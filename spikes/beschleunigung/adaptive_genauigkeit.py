"""Genauigkeit eines gemischten Gitters: K_ad = T'KT, Grobstufen des Programms unveraendert.

Aufruf: python spikes/beschleunigung/adaptive_genauigkeit.py PROJEKT.sopt lauf_001 1,3
"""

import gc
import io
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.ndimage import distance_transform_edt as edt

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.operator import erzeuge_operator, simp_skalierung
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.material import steifigkeit

projekt, lauf = sys.argv[1:3]
raender = [int(x) for x in sys.argv[3].split(",")]
TOL = 1e-7
with zipfile.ZipFile(projekt) as z, tempfile.TemporaryDirectory() as o:
    for n in z.namelist():
        if n.startswith(("bauteil/", "einstellungen/")):
            z.extract(n, o)
    f = Path(o) / "lauf.yaml"
    f.write_bytes(z.read(f"ergebnisse/{lauf}/konfiguration.yaml"))
    D = np.load(io.BytesIO(z.read(f"ergebnisse/{lauf}/dichtefeld.npz")))
    a = baue_aufgabe(lies_konfiguration(f)).aufgabe
g = a.gitter
nx, ny, nz = (int(D[k]) for k in ("nelx", "nely", "nelz"))
rho = np.clip(D["dichte"], 0, 1)
leer = np.asarray(a.zonen.leer)
op = erzeuge_operator(
    g, steifigkeit(a.material.steifigkeit), a.gesperrte_dofs, a.federn, aktiv=~leer
)
s = simp_skalierung(rho)
st = op.mehrgitterstruktur
st = st() if callable(st) else st
lasten = [np.asarray(last.kraft_bei(rho), float) for last in a.lastfaelle]
Kf = op.zusammenbauen_matrixfrei(s)
h = mg.baue_hierarchie(st, Kf, s, 0)
tot = np.zeros(op.ndof, bool)


def loese(A, h, bs):
    aus = []
    for b in bs:
        t = time.perf_counter()
        x, n, grund = mg.pcg(
            A,
            b,
            lambda r: mg.mehrgitterzyklus(h, r, mg.TSCHEBYSCHOW_GRAD, mg.GROBZYKLEN),
            None,
            TOL,
            300,
        )
        aus.append((float(b @ x), x, n, time.perf_counter() - t, grund))
    return aus


nk = op.ndof // 3
form = (nz + 1, ny + 1, nx + 1)
assert nk == np.prod(form)
da = np.zeros(form, bool)
L3 = leer.reshape(nz, ny, nx)
for dz in (0, 1):
    for dy in (0, 1):
        for dx in (0, 1):
            da[dz : nz + dz, dy : ny + dy, dx : nx + dx] |= ~L3
frei = np.repeat(da.ravel(), 3)
frei[op.gesperrte_dofs] = False
bs = [last * frei for last in lasten]
ref = loese(Kf, h, bs)
n0 = int(frei.sum())
print(projekt, "voll: Unbekannte", n0, "CG", [r[2] for r in ref], [r[4] for r in ref], flush=True)
K = op.zusammenbauen(s).tocsr()
B = np.zeros(nk, bool)
B[np.unique(op.gesperrte_dofs // 3)] = True
B = B.reshape(form)
r3 = rho.reshape(nz, ny, nx)
voll = r3 > 0.5
ab = np.where(voll, edt(voll), edt(~voll))
el = np.zeros(r3.shape, bool)
for dz in (0, 1):
    for dy in (0, 1):
        for dx in (0, 1):
            el |= B[dz : nz + dz, dy : ny + dy, dx : nx + dx]
P0k = mg.prolongation(nx, ny, nz)[::3, ::3].tocsr()
gf = tuple(mg._grob(n) + 1 for n in (nz, ny, nx))
for rand in raender:
    ok = (ab > rand) & ~L3 & ~el
    bz, by, bx = nz // 2, ny // 2, nx // 2
    grob = ok[: 2 * bz, : 2 * by, : 2 * bx].reshape(bz, 2, by, 2, bx, 2).all((1, 3, 5))
    ge = np.zeros(r3.shape, bool)
    ge[: 2 * bz, : 2 * by, : 2 * bx] = grob.repeat(2, 0).repeat(2, 1).repeat(2, 2)
    if not grob.any():
        print("  Rand", rand, "nichts grob")
        continue
    nah = np.zeros(form, bool)
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                nah[dz : nz + dz, dy : ny + dy, dx : nx + dx] |= ge
    k, j, i = np.indices(form)
    haengt = (nah & ((i % 2 == 1) | (j % 2 == 1) | (k % 2 == 1))).ravel()
    bleibt = ~haengt
    del k, j, i
    c = P0k[haengt].tocoo()
    cz, cy, cx = np.unravel_index(c.col, gf)
    ziel = (2 * cz) * form[1] * form[2] + (2 * cy) * form[2] + 2 * cx
    nr = np.cumsum(bleibt) - 1
    assert bleibt[ziel].all()
    zz = np.r_[np.flatnonzero(bleibt), np.flatnonzero(haengt)[c.row]]
    ss = np.r_[nr[bleibt], nr[ziel]]
    w = np.r_[np.ones(bleibt.sum()), c.data]
    T = sp.kron(
        sp.csr_matrix((w, (zz, ss)), shape=(nk, int(bleibt.sum()))), sp.identity(3), format="csr"
    )
    b3 = np.repeat(bleibt, 3)
    A = (T.T @ (K @ T)).tocsr()
    Q = sp.csr_matrix(h.prolongationen[0])[b3]
    dinv = 1 / A.diagonal()
    assert dinv.min() > 0
    h2 = mg.Hierarchie(
        [A, *h.matrizen[1:]],
        [Q, *h.prolongationen[1:]],
        [Q.T.tocsr(), *h.restriktionen[1:]],
        [dinv, *h.diagonalen_inv[1:]],
        [mg.lambda_max(A, dinv, np.random.default_rng(0)), *h.lambda_max[1:]],
        h.grob_lu,
    )
    e = loese(A, h2, [T.T @ b for b in bs])
    mat = np.repeat((np.pad(voll, ((0, 1),) * 3)).ravel(), 3)
    paare = list(zip(e, ref, strict=True))
    c = [f"{100 * (x[0] / r[0] - 1):+.4f} %" for x, r in paare]
    v = [
        f"{100 * np.abs(T @ x[1] - r[1])[mat].max() / np.abs(r[1][mat]).max():.3f} %"
        for x, r in paare
    ]
    anteil = 1 - 7 * grob.sum() / (~leer).sum()
    print(
        f"  Rand {rand}: Zellen {anteil:.2f}  Unbekannte {(frei & b3).sum() / n0:.2f}"
        f"  Nachgiebigkeit {c}  Verschiebungsfehler {v}  CG {[x[2] for x in e]} {e[0][4]}",
        flush=True,
    )
    del A, T, Q, h2, e, paare
    gc.collect()
