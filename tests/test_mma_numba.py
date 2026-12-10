# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Numba-Teilproblemlöser für MMA (17.11.2026, Testliste T4).

MMA braucht in jeder Iteration den primal-dualen Newton-Löser des Teilproblems (`subsolv` aus
pyMOTO). In NumPy legt jeder Schritt Dutzende Felder der Länge n an (bei 268.550 Variablen 2,4 s je
Iteration, ein Fünftel der Zeit). Der Kern rechnet jede Variable in einem Zug. Die Summen über die
Variablen laufen in **festen Teilstücken** und werden der Reihe nach addiert: Das Ergebnis hängt
nicht von der Zahl der Threads ab.

Gleich dem Löser aus pyMOTO ist er nicht bitgleich (Summationsreihenfolge, `np.dot` gegen
Schleifen), aber auf Rundungsniveau; die Tests prüfen 1e-9.
"""

from __future__ import annotations

import numpy as np
import pytest

import voxwerk.optimize.mma_kern as mma_kern
from voxwerk.optimize.optimierer import MmaOptimierer

numba = pytest.importorskip("numba", reason="Numba ist nicht installiert (Extra 'schnell')")

TOLERANZ = 1e-9


def _teilproblem(n: int, m: int, seed: int):
    rng = np.random.default_rng(seed)
    x = rng.uniform(0.15, 0.85, n)
    dx = 1.0
    shift = rng.uniform(0.2, 1.0, n)
    low, upp = x - shift, x + shift
    alfa = np.maximum.reduce([low + 0.1 * shift, x - 0.2 * dx, np.zeros(n)])
    beta = np.minimum.reduce([upp - 0.1 * shift, x + 0.2 * dx, np.ones(n)])
    dg = rng.standard_normal((m + 1, n)) * 0.01
    dg_plus, dg_min = np.maximum(dg, 0), np.maximum(-dg, 0)
    dx2 = shift**2
    P = dx2 * (1.001 * dg_plus + 0.001 * dg_min + 1e-5)
    Q = dx2 * (0.001 * dg_plus + 1.001 * dg_min + 1e-5)
    g = np.concatenate([[1.0], rng.uniform(-0.5, 0.5, m)])
    rhs = P @ (1 / shift) + Q @ (1 / shift) - g
    a0 = 1.0
    a = np.zeros(m)
    c = np.full(m, 1000.0)
    d = np.ones(m)
    epsimin = 1e-7 * np.sqrt(m + n)
    return epsimin, low, upp, alfa, beta, P, Q, a0, a, rhs[1:], c, d, x


def _referenz(args):
    from pymoto.routines import MMA

    return MMA.subsolv(*args[:-1], x0=args[-1])


class TestTeilproblem:
    @pytest.mark.parametrize("n", [3, 50, 700, 5000])
    @pytest.mark.parametrize("m", [1, 2, 4])
    def test_gleich_dem_loeser_aus_pymoto(self, n, m):
        args = _teilproblem(n, m, seed=n * 10 + m)
        soll = _referenz(args)
        ist = mma_kern.subsolv_numba(*args[:-1], x0=args[-1])
        for name, a, b in zip(
            ("x", "y", "z", "lam", "xsi", "eta", "mu", "zet", "s"), soll, ist, strict=True
        ):
            a, b = np.atleast_1d(a), np.atleast_1d(b)
            massstab = max(1.0, float(np.max(np.abs(a))))
            assert float(np.max(np.abs(a - b))) / massstab < TOLERANZ, name

    def test_ohne_startwert_wie_pymoto(self):
        args = _teilproblem(300, 2, seed=1)
        from pymoto.routines import MMA

        soll = MMA.subsolv(*args[:-1], x0=None)
        ist = mma_kern.subsolv_numba(*args[:-1], x0=None)
        assert float(np.max(np.abs(soll[0] - ist[0]))) < TOLERANZ

    def test_unabhaengig_von_der_zahl_der_threads(self):
        args = _teilproblem(4000, 3, seed=2)
        ergebnisse = []
        for threads in (1, 3, numba.config.NUMBA_NUM_THREADS):
            numba.set_num_threads(threads)
            ergebnisse.append(mma_kern.subsolv_numba(*args[:-1], x0=args[-1])[0].copy())
        numba.set_num_threads(numba.config.NUMBA_NUM_THREADS)
        assert np.array_equal(ergebnisse[0], ergebnisse[1])
        assert np.array_equal(ergebnisse[0], ergebnisse[2])

    def test_falsche_formen_werden_gemeldet(self):
        args = list(_teilproblem(20, 2, seed=3))
        args[5] = args[5][:1]  # P mit zu wenigen Zeilen
        with pytest.raises(ValueError, match="Form"):
            mma_kern.subsolv_numba(*args[:-1], x0=args[-1])


class TestImOptimierer:
    def test_mehrere_schritte_stimmen_mit_dem_numpy_weg(self):
        """Verdrahtung: mit dem Innere-Punkte-Kern sind beide Wege auf Rundungsniveau gleich."""
        n, m = 800, 2
        rng = np.random.default_rng(7)
        numpy_weg = MmaOptimierer(n, m, kern="numpy")
        numba_weg = MmaOptimierer(n, m, kern="numba")
        numba_weg._mma.subsolv = mma_kern.subsolv_numba
        x_a = x_b = rng.uniform(0.2, 0.8, n)
        for _ in range(6):
            d_ziel = rng.standard_normal(n) * 1e-3
            d_bed = rng.standard_normal((m, n)) * 1e-3
            bed = rng.uniform(-0.3, 0.3, m)
            x_a = numpy_weg.schritt(x_a, 5.0, d_ziel, bed, d_bed)
            x_b = numba_weg.schritt(x_b, 5.0, d_ziel, bed, d_bed)
            assert float(np.max(np.abs(x_a - x_b))) < 1e-7
        for name, wert in numpy_weg.zustand().items():
            assert float(np.max(np.abs(wert - numba_weg.zustand()[name]))) < 1e-7, name

    def test_der_numba_weg_nutzt_das_duale_verfahren(self):
        """Ein Schritt mit dem dualen Kern liegt im Rahmen des Innere-Punkte-Verfahrens.

        Ueber mehrere Schritte laufen die Wege auseinander, weil die Asymptoten vom Verlauf von x
        abhaengen; die Genauigkeit des dualen Kerns selbst prueft `test_mma_dual.py` (KKT).
        """
        n, m = 800, 2
        rng = np.random.default_rng(7)
        numpy_weg = MmaOptimierer(n, m, kern="numpy")
        numba_weg = MmaOptimierer(n, m, kern="numba")
        assert numba_weg._mma.subsolv is mma_kern.subsolv_dual
        x = rng.uniform(0.2, 0.8, n)
        d_ziel = rng.standard_normal(n) * 1e-3
        d_bed = rng.standard_normal((m, n)) * 1e-3
        bed = rng.uniform(-0.3, 0.3, m)
        x_a = numpy_weg.schritt(x, 5.0, d_ziel, bed, d_bed)
        x_b = numba_weg.schritt(x, 5.0, d_ziel, bed, d_bed)
        assert float(np.max(np.abs(x_a - x_b))) < 1e-4

    def test_der_zustand_gilt_fuer_beide_wege(self):
        """Ein Checkpoint aus dem einen Weg setzt im anderen fort (gleiche Felder)."""
        n, m = 200, 1
        rng = np.random.default_rng(8)
        a = MmaOptimierer(n, m, kern="numpy")
        x = rng.uniform(0.3, 0.7, n)
        for _ in range(3):
            x = a.schritt(
                x,
                1.0,
                rng.standard_normal(n) * 1e-3,
                np.array([0.1]),
                rng.standard_normal((m, n)) * 1e-3,
            )
        b = MmaOptimierer(n, m, kern="numba")
        b.zustand_setzen(a.zustand())
        assert set(b.zustand()) == set(a.zustand())

    def test_unbekannter_kern_wird_gemeldet(self):
        with pytest.raises(ValueError, match="Rechenkern"):
            MmaOptimierer(10, 1, kern="gpu")

    def test_ohne_numba_laeuft_automatisch_numpy(self, monkeypatch):
        import voxwerk.core.rechenkern as bk

        monkeypatch.setattr(bk, "NUMBA_DA", False)
        assert MmaOptimierer(10, 1).kern == "numpy"
