# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Zeilenblock-Threads im Matrix-Vektor-Produkt des Mehrgitterlösers.

Gemessen im Archivspike (`spikes/archiv/loeser_feinabstimmung.py`, Variante thr):
bitgleich, 8 bis 14 % der Iteration. Eingebaut wird nur, was bitgleich ist; die
Tests sichern genau das zu: dieselben Bits wie scipy, kleine Matrizen bleiben
seriell, die Lösung des Lösers ändert sich nicht.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from test_mehrgitter import _loeser, _modell

from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.parallel import (
    THREAD_SCHWELLE,
    ParallelCsr,
    parallelisiere,
)


def _matrix(n: int, m: int | None = None, dichte: float = 0.05, seed: int = 0) -> sp.csr_matrix:
    m = n if m is None else m
    return sp.random(n, m, density=dichte, format="csr", random_state=seed)


class TestParallelCsr:
    @pytest.mark.parametrize("teile", [1, 2, 3, 4, 7])
    def test_bitgleich_wie_scipy(self, teile: int) -> None:
        a = _matrix(500)
        x = np.random.default_rng(1).standard_normal(500)
        assert np.array_equal(ParallelCsr(a, teile) @ x, a @ x)

    def test_nichtquadratisch(self) -> None:
        a = _matrix(400, 150, seed=2)
        x = np.random.default_rng(3).standard_normal(150)
        assert np.array_equal(ParallelCsr(a, 4) @ x, a @ x)

    def test_mehr_teile_als_zeilen(self) -> None:
        a = _matrix(3, 5, dichte=0.8, seed=4)
        x = np.arange(5.0)
        assert np.array_equal(ParallelCsr(a, 8) @ x, a @ x)

    def test_leere_zeilen(self) -> None:
        a = sp.csr_matrix(np.diag([1.0, 0.0, 2.0, 0.0, 3.0]))
        x = np.ones(5)
        assert np.array_equal(ParallelCsr(a, 4) @ x, a @ x)

    def test_gibt_form_typ_und_diagonale_weiter(self) -> None:
        a = _matrix(120)
        p = ParallelCsr(a, 4)
        assert p.shape == a.shape and p.dtype == a.dtype
        assert np.array_equal(p.diagonal(), a.diagonal())
        assert p.data is a.data and p.indices is a.indices and p.indptr is a.indptr

    def test_blocke_sind_ansichten_keine_kopien(self) -> None:
        a = _matrix(400)
        p = ParallelCsr(a, 4)
        assert all(np.shares_memory(b.data, a.data) for b in p.bloecke if b.nnz)

    def test_wiederholte_aufrufe_geben_neue_felder(self) -> None:
        a = _matrix(300)
        p = ParallelCsr(a, 4)
        x = np.ones(300)
        y1, y2 = p @ x, p @ x
        assert y1 is not y2 and np.array_equal(y1, y2)

    def test_falsche_teilezahl(self) -> None:
        with pytest.raises(ValueError, match="Teile"):
            ParallelCsr(_matrix(10), 0)


class TestParallelisiere:
    def test_kleine_matrizen_bleiben_seriell(self) -> None:
        a = _matrix(100)
        assert parallelisiere(a) is a

    def test_grosse_werden_umhuellt(self) -> None:
        a = sp.identity(THREAD_SCHWELLE + 1, format="csr")
        assert isinstance(parallelisiere(a), ParallelCsr)

    def test_schwelle_ist_ueberschreitbar_zum_testen(self) -> None:
        a = _matrix(60)
        assert isinstance(parallelisiere(a, schwelle=10), ParallelCsr)


class TestImLoeser:
    def test_loesung_bitgleich_mit_und_ohne_threads(self, monkeypatch) -> None:
        operator, k, s, f = _modell((9, 5, 5))[:4]
        seriell = _loeser(operator, k, s).solve(f)

        monkeypatch.setattr(mg, "THREAD_SCHWELLE_LOESER", 10)
        loeser = _loeser(operator, k, s)
        assert isinstance(loeser._hierarchie.matrizen[0], ParallelCsr)
        assert np.array_equal(loeser.solve(f), seriell)

    def test_speicherzaehlung_bleibt_moeglich(self, monkeypatch) -> None:
        operator, k, s, f = _modell((9, 5, 5))[:4]
        monkeypatch.setattr(mg, "THREAD_SCHWELLE_LOESER", 10)
        assert _loeser(operator, k, s).speicher_bytes() > 0
