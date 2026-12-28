# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Blockprodukt der Grobstufen und feste Zwischenfelder im Mehrgitter (28.12.2026).

Beides ändert nur, wie gerechnet wird: Matrixprodukt, Zyklus und ganze Lösung sind **bitgleich** zur
Fassung mit CSR-Matrizen und neuen Feldern je Schritt, die hier als Maßstab steht.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from test_galerkin_kerne import _fall
from test_mehrgitter_kerne import pcg_alt, tschebyschow_alt

import voxwerk.fem.mehrgitter as mg
from voxwerk.core.rechenkern import NUMBA_DA
from voxwerk.fem.blockprodukt import Blockmatrix
from voxwerk.fem.parallel import ParallelCsr

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")


def _lueckig(n, keim=0):
    """Volle 3x3-Blöcke, dann einzelne Einträge und ganze Zeilen heraus (tote Freiheitsgrade)."""
    rng = np.random.default_rng(keim)
    a = sp.kron(sp.random(n, n, 0.2, random_state=rng), np.ones((3, 3))).tocsr()
    a.data = rng.standard_normal(a.nnz) * (rng.uniform(size=a.nnz) > 0.1)
    a = a.tolil()
    a[4] = 0.0
    a[4, 4] = 1.0
    a = a.tocsr()
    a.eliminate_zeros()
    a.sort_indices()
    return a, rng


@pytest.mark.parametrize("n", [1, 7, 150])
def test_blockprodukt_bitgleich_zur_csr_matrix(n):
    a, rng = _lueckig(max(n, 2), n)
    a32 = a.astype(np.float32)
    x = rng.standard_normal(a.shape[0]).astype(np.float32)
    b = Blockmatrix(a)
    erwartet = a32 @ x
    assert np.array_equal(b @ x, erwartet)
    aus = np.full(a.shape[0], np.nan, dtype=np.float32)
    assert b.mal(x, aus) is aus and np.array_equal(aus, erwartet)


def test_blockmatrix_verlangt_drei_freiheitsgrade_je_knoten():
    with pytest.raises(ValueError, match="drei Freiheitsgraden"):
        Blockmatrix(sp.identity(8, format="csr"))


def test_parallele_csr_in_ein_festes_feld():
    a, rng = _lueckig(40)
    x = rng.standard_normal(a.shape[0])
    aus = np.empty(a.shape[0])
    ParallelCsr(a).mal(x, aus)
    assert np.array_equal(aus, a @ x)


@pytest.mark.parametrize("art", ["lager", "maske", "schraeg"])
def test_feinoperator_in_ein_festes_feld(art):
    g, op = _fall(art)
    k = op.zusammenbauen_matrixfrei(np.random.default_rng(1).uniform(0.1, 1.0, g.nel))
    x = np.random.default_rng(2).standard_normal(g.ndof)
    for a in (k, k.einfach()):
        v = x.astype(a.dtype)
        aus = np.full(g.ndof, np.nan, dtype=a.dtype)
        vorher = v.copy()
        a.mal(v, aus)
        assert np.array_equal(aus, a @ v) and np.array_equal(v, vorher)


def _stufe_alt(h, nummer, b, grad, grobzyklen):
    if nummer == len(h.matrizen) - 1:
        return np.asarray(h.grob_lu.solve(b))
    a, dinv, lmax = h.matrizen[nummer], h.diagonalen_inv[nummer], h.lambda_max[nummer]
    x = tschebyschow_alt32(a, dinv, lmax, b, None, grad)
    for _ in range(1 if nummer == 0 else grobzyklen):
        rest = b - a @ x
        grob = _stufe_alt(h, nummer + 1, h.restriktionen[nummer] @ rest, grad, grobzyklen)
        x = x + h.prolongationen[nummer] @ grob
    return tschebyschow_alt32(a, dinv, lmax, b, x, grad)


def tschebyschow_alt32(a, dinv, lmax, b, x, grad):
    """Wie bis 28.12.2026: die Kerne einzeln, jedes Produkt und jedes Feld neu.

    In float32 rechnen die Kerne die Skalare in float64; die reine NumPy-Fassung
    (`tschebyschow_alt`) rundet dort anders und ist nur in float64 bitgleich.
    """
    lmin = lmax * mg.TSCHEBYSCHOW_UNTEN
    theta, delta = 0.5 * (lmax + lmin), 0.5 * (lmax - lmin)
    sigma = theta / delta
    rho = 1.0 / sigma
    r = b.copy() if x is None else b - a @ x
    dd = (dinv * r).astype(np.float64) / theta
    d = dd.astype(b.dtype)
    x = d.copy() if x is None else x + d
    for _ in range(grad - 1):
        r = r - a @ d
        rho_neu = 1.0 / (2.0 * sigma - rho)
        di = rho_neu * rho * d.astype(np.float64) + (2.0 * rho_neu / delta) * (dinv * r).astype(
            np.float64
        )
        d = di.astype(b.dtype)
        x = (x.astype(np.float64) + di).astype(b.dtype)
        rho = rho_neu
    return x


@pytest.mark.parametrize("grobzyklen", [1, 2])
@pytest.mark.parametrize("art", ["lager", "maske", "schraeg"])
def test_zyklus_und_loesung_bitgleich(art, grobzyklen, monkeypatch):
    monkeypatch.setattr(mg, "GROBSTE_NDOF", 60)
    monkeypatch.setattr(mg, "GROBZYKLEN", grobzyklen)
    g, op = _fall(art)
    s = np.random.default_rng(3).uniform(0.05, 1.0, g.nel)
    k = op.zusammenbauen_matrixfrei(s)
    loeser = op.faktorisieren(k, "mehrgitter", 1e-8, skalierung=s)
    h = loeser._zyklus
    assert len(h.matrizen) >= 4 and isinstance(h.matrizen[1], Blockmatrix)
    f = op.sperre(np.random.default_rng(4).standard_normal(g.ndof))
    f[op.gesperrte_dofs] = 0.0
    f[op.tote_dofs] = 0.0
    r = f.astype(np.float32)
    einmal = mg.mehrgitterzyklus(h, r, 3, grobzyklen)
    assert np.array_equal(einmal, _stufe_alt(h, 0, r, 3, grobzyklen))
    # Ein zweiter Aufruf überschreibt das erste Ergebnis nicht.
    kopie = einmal.copy()
    mg.mehrgitterzyklus(h, 2.0 * r, 3, grobzyklen)
    assert np.array_equal(einmal, kopie)

    def m(rest):
        return _stufe_alt(h, 0, rest.astype(np.float32), 3, grobzyklen).astype(np.float64)

    erwartet, schritte, grund = pcg_alt(k, f, m, None, 1e-8, 200)
    u = loeser.solve(f)
    assert (loeser.iterationen, grund) == (schritte, "konvergiert")
    assert np.array_equal(u, erwartet)
    erste = u.copy()
    loeser.solve(0.5 * f + 1e-3 * op.sperre(f**2))
    assert np.array_equal(u, erste)


def test_float64_bitgleich_mit_festen_feldern():
    a, rng = _lueckig(30)
    a = (a @ a.T + sp.identity(a.shape[0])).tocsr()
    b, x = rng.standard_normal(a.shape[0]), rng.standard_normal(a.shape[0])
    dinv = 1.0 / a.diagonal()
    felder = mg.Felder.fuer(b)
    for start in (None, x):
        neu = mg.tschebyschow(a, dinv, 1.9, b, start, 3, felder)
        assert np.array_equal(neu, tschebyschow_alt(a, dinv, 1.9, b, start, 3))
