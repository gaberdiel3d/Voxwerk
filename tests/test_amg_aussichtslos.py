# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der AMG-Löser gibt auf, wenn er nicht mehr vorankommt (15.11.2026).

Anlass: Bei einem nach 10 Iterationen abgebrochenen Lauf (halb optimiert, schlecht gestellt)
fiel der Mehrgitterlöser auf AMG zurück, und der rechnete **2000 Iterationen, 337 s**, um mit einem
Residuum von 9,5e11 zu scheitern. Der gemessene Verlauf (400 Iterationen): Das Residuum fällt bis
Iteration 30 auf 2e-3 und **steigt danach stetig** (7e-3 bei 110, 2e-1 bei 270, 2 bei 400). Ab dort
kommt nichts mehr; die Wartezeit war reine Verschwendung.

Jetzt bricht der Löser ab, wenn das beste Residuum seit mindestens 50 Iterationen (oder einem
Viertel der bisherigen) nicht mehr unterboten wurde, und meldet das als Fehler -- derselbe Fehlertyp
wie bisher, damit die Aufrufer unverändert bleiben.
"""

from __future__ import annotations

import time

import numpy as np
import pytest
import scipy.sparse as sp

pytest.importorskip("pyamg")

from voxwerk.fem.loeser import AmgLoeser  # noqa: E402


def _laplace_dirichlet(n: int) -> sp.csr_matrix:
    """Ein gut gestelltes Problem: 1D-Laplace mit festen Enden."""
    return sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n), format="csr")


def _singulaer(n: int) -> sp.csr_matrix:
    """Neumann-Laplace: der Nullraum sind die konstanten Vektoren."""
    k = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n), format="lil")
    k[0, 0] = 1.0
    k[n - 1, n - 1] = 1.0
    return k.tocsr()


class TestGutGestellt:
    def test_ein_gutes_system_wird_weiter_geloest(self) -> None:
        n = 400
        k = _laplace_dirichlet(n)
        b = np.ones(n)
        loeser = AmgLoeser(k, np.ones((n, 1)), toleranz=1e-8, maxit=2000)
        u = loeser.solve(b)
        assert np.linalg.norm(k @ u - b) / np.linalg.norm(b) < 1e-7
        assert loeser.iterationen is not None and loeser.iterationen < 100

    def test_die_iterationsgrenze_wirkt_weiter_wie_vorher(self) -> None:
        """Mit einer einzigen Iteration scheitert der Löser an der Genauigkeit, nicht am Abbruch."""
        n = 400
        loeser = AmgLoeser(_laplace_dirichlet(n), np.ones((n, 1)), toleranz=1e-12, maxit=1)
        with pytest.raises(RuntimeError, match="Residuum"):
            loeser.solve(np.ones(n))


class TestAussichtslos:
    def _loeser(self, n: int = 600, maxit: int = 2000) -> AmgLoeser:
        return AmgLoeser(_singulaer(n), np.ones((n, 1)), toleranz=1e-10, maxit=maxit)

    def test_ein_unloesbares_system_bricht_lange_vor_der_grenze_ab(self) -> None:
        """Die rechte Seite liegt im Nullraum: Es gibt keine Lösung, das Residuum bleibt stehen."""
        n = 600
        loeser = self._loeser(n)
        with pytest.raises(RuntimeError, match="nicht mehr voran"):
            loeser.solve(np.ones(n))
        assert loeser.iterationen is not None
        assert loeser.iterationen < 400, loeser.iterationen  # nicht 2000

    def test_der_abbruch_spart_die_zeit(self) -> None:
        n = 600
        t = time.perf_counter()
        with pytest.raises(RuntimeError):
            self._loeser(n).solve(np.ones(n))
        assert time.perf_counter() - t < 20.0

    def test_die_meldung_nennt_die_zahlen_und_die_ursachen(self) -> None:
        n = 600
        with pytest.raises(RuntimeError) as fehler:
            self._loeser(n).solve(np.ones(n))
        text = str(fehler.value)
        assert "Iteration" in text and "Residuum" in text
        assert "freischwebende" in text.lower()

    def test_nach_dem_abbruch_stehen_iterationen_und_residuum_bereit(self) -> None:
        n = 600
        loeser = self._loeser(n)
        with pytest.raises(RuntimeError):
            loeser.solve(np.ones(n))
        assert loeser.residuum is not None and np.isfinite(loeser.residuum)
