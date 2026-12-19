# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""MMA-Teilproblem über das duale Problem (Durchsicht Tempo und Speicher, 10.12.2026).

Gemessen am Fontblock (0,65 mm, 803.177 Variablen, 2 Bedingungen): Das primal-duale
Innere-Punkte-Verfahren brauchte je Teilproblem 0,7 bis 24 s, weil es nach jeder Verkleinerung von
epsi alle Komplementaritätsbedingungen mit Schrittweiten um 1 % nachzieht (bis 221 Newton-Schritte
und 3.111 Rückverfolgungen je Teilproblem). Früher aufhören geht nicht: Die letzten beiden Stufen
ändern die Dichten um bis zu 0,1.

Das duale Problem (Svanberg 1987) hat bei a = 0 nur die m Multiplikatoren als Unbekannte; jede
Dichte folgt in geschlossener Form. Hier steht, was die Lösung erfüllen muss: die KKT-Bedingungen
des Teilproblems, dieselbe Lösung wie das Innere-Punkte-Verfahren im Rahmen von dessen Toleranz,
und der Rückfall auf dieses, wo das duale Verfahren nicht gilt.
"""

from __future__ import annotations

import numpy as np
import pytest
from hilfen_pymoto import pymoto_oder_ueberspringen

from voxwerk.core.rechenkern import NUMBA_DA

# Über die Hilfe, nicht direkt: pyMOTO schaltet beim Import auf TkAgg, das unter Linux ohne
# tkinter das Einsammeln aller Tests abbricht (Linux-Testlauf 19.12.2026).
MMA = pymoto_oder_ueberspringen().common.mma.MMA

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")

if NUMBA_DA:
    from voxwerk.optimize.mma_kern import subsolv_dual, subsolv_numba


def _teilproblem(n, m, keim, aktiv=True):
    """Ein Teilproblem wie aus `MMA.mmasub` (MMA2007: P, Q streng positiv)."""
    rng = np.random.default_rng(keim)
    xval = rng.uniform(0.05, 0.95, n)
    shift = rng.uniform(0.05, 0.5, n)
    low, upp = xval - shift, xval + shift
    alfa = np.maximum.reduce([low + 0.1 * shift, xval - 0.2, np.zeros(n)])
    beta = np.minimum.reduce([upp - 0.1 * shift, xval + 0.2, np.ones(n)])
    dg = rng.standard_normal((m + 1, n))
    dg[0] = -np.abs(dg[0])  # Nachgiebigkeit faellt mit mehr Material
    dg[1:] = np.abs(dg[1:]) / n  # Volumen steigt mit mehr Material
    g = np.zeros(m + 1)
    g[1:] = 0.3 if aktiv else -0.5  # aktiv: verletzt am Startpunkt
    dx2 = shift**2
    p = dx2 * (1.001 * np.maximum(dg, 0) + 0.001 * np.maximum(-dg, 0) + 1e-5)
    q = dx2 * (0.001 * np.maximum(dg, 0) + 1.001 * np.maximum(-dg, 0) + 1e-5)
    rhs = p @ (1 / shift) + q @ (1 / shift) - g
    return dict(
        low=low, upp=upp, alfa=alfa, beta=beta, P=p, Q=q, a0=1.0, a=np.zeros(m),
        b=rhs[1:], c=np.full(m, 1000.0), d=np.ones(m), x0=xval,
    )  # fmt: skip


def _args(t, epsimin):
    return (
        epsimin, t["low"], t["upp"], t["alfa"], t["beta"], t["P"], t["Q"], t["a0"], t["a"],
        t["b"], t["c"], t["d"], t["x0"],
    )  # fmt: skip


def _kkt(t, x, lam):
    """Verletzung der KKT-Bedingungen bei gegebenem x und lambda (y aus lambda, z = 0)."""
    p = t["P"][0] + lam @ t["P"][1:]
    q = t["Q"][0] + lam @ t["Q"][1:]
    ux, xl = t["upp"] - x, x - t["low"]
    dpsi = p / ux**2 - q / xl**2
    # Stationaritaet: innen dpsi = 0, an alfa dpsi >= 0, an beta dpsi <= 0.
    innen = (x > t["alfa"]) & (x < t["beta"])
    stat = np.abs(dpsi[innen]).max(initial=0.0)
    stat = max(stat, -dpsi[x <= t["alfa"]].min(initial=0.0), dpsi[x >= t["beta"]].max(initial=0.0))
    gi = t["P"][1:] @ (1 / ux) + t["Q"][1:] @ (1 / xl)
    y = np.maximum(0.0, (lam - t["c"]) / t["d"])
    verletzt = gi - y - t["b"]
    zulaessig = np.maximum(verletzt, 0.0).max()
    kompl = np.abs(lam * verletzt).max()
    return stat, zulaessig, kompl


@pytest.mark.parametrize("m", [1, 2, 3])
@pytest.mark.parametrize("aktiv", [True, False])
@pytest.mark.parametrize("keim", [0, 1, 2])
def test_kkt_erfuellt(m, aktiv, keim):
    t = _teilproblem(2000, m, keim, aktiv)
    x, y, z, lam, *_ = subsolv_dual(*_args(t, 1e-10 * np.sqrt(2000 + m)))
    assert np.all(x >= t["alfa"]) and np.all(x <= t["beta"])
    assert np.all(lam >= 0.0)
    assert z == 0.0
    stat, zulaessig, kompl = _kkt(t, x, lam)
    skala = 1.0 + np.abs(t["b"]).max()
    assert stat <= 1e-8
    assert zulaessig <= 1e-9 * skala
    assert kompl <= 1e-9 * skala


@pytest.mark.parametrize("m", [1, 2])
@pytest.mark.parametrize("keim", [3, 4])
def test_gleich_dem_inneren_punkte_verfahren(m, keim):
    t = _teilproblem(3000, m, keim)
    epsimin = 1e-10 * np.sqrt(3000 + m)
    dual = subsolv_dual(*_args(t, epsimin))
    ip = MMA.subsolv(*_args(t, epsimin))
    # Das Innere-Punkte-Verfahren endet bei epsi um 1e-7; seine Barriere haelt Dichten nahe einer
    # Schranke etwas vom Rand weg (gemessen bis 1,3e-5). Naeher liegen beide nicht beieinander.
    assert np.abs(dual[0] - ip[0]).max() <= 1e-4
    assert np.allclose(dual[3], ip[3], rtol=1e-4, atol=1e-7)


def test_rueckfall_bei_a_ungleich_null():
    t = _teilproblem(500, 2, 5)
    t["a"] = np.array([1.0, 0.0])
    dual = subsolv_dual(*_args(t, 1e-8))
    ip = subsolv_numba(*_args(t, 1e-8))
    assert np.array_equal(dual[0], ip[0])


def test_unabhaengig_von_der_threadzahl():
    import numba

    t = _teilproblem(5000, 2, 6)
    alt = numba.get_num_threads()
    try:
        numba.set_num_threads(1)
        eins = subsolv_dual(*_args(t, 1e-8))[0]
        numba.set_num_threads(alt)
        alle = subsolv_dual(*_args(t, 1e-8))[0]
    finally:
        numba.set_num_threads(alt)
    assert np.array_equal(eins, alle)
