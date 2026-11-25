# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tschebyschow und CG mit parallelen Kernen statt einfädiger NumPy-Felder (25.11.2026).

Gemessen am Wandwinkel2 (1,2 mm, 2,6 Mio. Freiheitsgrade): eine NumPy-Zeile wie `x * fm` kostet
rund 5 ms, weil NumPy elementweise auf einem Kern rechnet; Tschebyschow brauchte 6,4 s je Lösung,
davon 3,0 s Produkte. Die Kerne rechnen **dieselben Ausdrücke in derselben Reihenfolge**; das
Ergebnis ist deshalb bitgleich zur früheren NumPy-Fassung, die hier als Maßstab steht.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp

from voxwerk.fem import mehrgitter
from voxwerk.manufacturing.bruecke_kerne import NUMBA_DA

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")


def tschebyschow_alt(a, dinv, lmax, b, x, grad):
    """Die NumPy-Fassung bis 25.11.2026, wörtlich."""
    lmin = lmax * mehrgitter.TSCHEBYSCHOW_UNTEN
    theta, delta = 0.5 * (lmax + lmin), 0.5 * (lmax - lmin)
    sigma = theta / delta
    rho = 1.0 / sigma
    r = b.copy() if x is None else b - a @ x
    d = dinv * r / theta
    x = d.copy() if x is None else x + d
    for _ in range(grad - 1):
        r -= a @ d
        rho_neu = 1.0 / (2.0 * sigma - rho)
        d = rho_neu * rho * d + (2.0 * rho_neu / delta) * (dinv * r)
        x += d
        rho = rho_neu
    return x


def pcg_alt(a, b, m, x0, toleranz, maxit):
    """Die NumPy-Fassung bis 25.11.2026, wörtlich."""
    x = np.zeros_like(b) if x0 is None else np.array(x0, dtype=np.float64, copy=True)
    r = b - a @ x
    grenze = toleranz * float(np.linalg.norm(b))
    if float(np.linalg.norm(r)) <= grenze:
        return x, 0, "konvergiert"
    z = m(r)
    rz = float(r @ z)
    if not np.isfinite(rz) or rz <= 0.0:
        return x, 0, "indefinit"
    p = z.copy()
    for schritt in range(1, maxit + 1):
        q = a @ p
        pq = float(p @ q)
        if not np.isfinite(pq) or pq <= 0.0:
            return x, schritt - 1, "indefinit"
        alpha = rz / pq
        x += alpha * p
        r -= alpha * q
        if float(np.linalg.norm(r)) <= grenze:
            return x, schritt, "konvergiert"
        z = m(r)
        rz_neu = float(r @ z)
        if not np.isfinite(rz_neu) or rz_neu <= 0.0:
            return x, schritt, "indefinit"
        p = z + (rz_neu / rz) * p
        rz = rz_neu
    return x, maxit, "deckel"


def _spd(n: int, keim: int = 0):
    rng = np.random.default_rng(keim)
    a = sp.random(n, n, density=5.0 / n, random_state=rng)
    a = a @ a.T + sp.identity(n) * 2.0
    return a.tocsr(), rng


@pytest.mark.parametrize("n", [50, 3001])
@pytest.mark.parametrize("mit_start", [False, True])
@pytest.mark.parametrize("grad", [1, 3])
def test_tschebyschow_bitgleich(n, mit_start, grad):
    a, rng = _spd(n)
    dinv = 1.0 / a.diagonal()
    b = rng.standard_normal(n)
    x = rng.standard_normal(n) if mit_start else None
    lmax = 1.9
    neu = mehrgitter.tschebyschow(a, dinv, lmax, b, None if x is None else x.copy(), grad)
    alt = tschebyschow_alt(a, dinv, lmax, b, None if x is None else x.copy(), grad)
    assert np.array_equal(neu, alt)


def test_tschebyschow_laesst_eingaben_unberuehrt():
    a, rng = _spd(200)
    dinv = 1.0 / a.diagonal()
    b = rng.standard_normal(200)
    x = rng.standard_normal(200)
    b0, x0 = b.copy(), x.copy()
    mehrgitter.tschebyschow(a, dinv, 1.9, b, x, 3)
    assert np.array_equal(b, b0) and np.array_equal(x, x0)


@pytest.mark.parametrize("n", [60, 4000])
@pytest.mark.parametrize("mit_start", [False, True])
def test_pcg_bitgleich(n, mit_start):
    a, rng = _spd(n, keim=1)
    dinv = 1.0 / a.diagonal()
    b = rng.standard_normal(n)
    x0 = rng.standard_normal(n) if mit_start else None

    def m(r):
        return dinv * r

    neu = mehrgitter.pcg(a, b, m, x0, 1e-10, 500)
    alt = pcg_alt(a, b, m, x0, 1e-10, 500)
    assert neu[1:] == alt[1:]
    assert np.array_equal(neu[0], alt[0])


def test_pcg_laesst_den_start_unberuehrt():
    a, rng = _spd(100)
    b = rng.standard_normal(100)
    x0 = rng.standard_normal(100)
    kopie = x0.copy()
    mehrgitter.pcg(a, b, lambda r: r, x0, 1e-8, 50)
    assert np.array_equal(x0, kopie)
