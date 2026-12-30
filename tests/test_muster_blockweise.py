# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Muster der Grobstufen entsteht aus Knotenblöcken (29.12.2026), gleich dem aus Einträgen."""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp

import voxwerk.fem.mehrgitter as mg


def _aus_eintraegen(edofs, ndof):
    """Wie bis 29.12.2026: jeder Elementeintrag einzeln (Maßstab)."""
    zeilen = np.repeat(edofs, 24, axis=1).ravel()
    spalten = np.tile(edofs, (1, 24)).ravel()
    m = sp.csr_matrix((np.ones(zeilen.size), (zeilen, spalten)), shape=(ndof, ndof))
    m.sum_duplicates()
    m.sort_indices()
    zeile = np.repeat(np.arange(ndof, dtype=np.int64), np.diff(m.indptr))
    platz = np.searchsorted(zeile * ndof + m.indices, zeilen * ndof + spalten)
    quellen = np.argsort(platz, kind="stable")
    zeiger = np.concatenate([[0], np.cumsum(np.bincount(platz, minlength=m.nnz))])
    return m, platz, quellen, zeiger, np.flatnonzero(m.indices == zeile)


@pytest.mark.parametrize("numba", [True, False])
@pytest.mark.parametrize("abm", [(4, 3, 5), (1, 1, 1), (7, 1, 2)])
def test_gleich_dem_muster_aus_eintraegen(abm, numba, monkeypatch):
    if numba and not mg._NUMBA:
        pytest.skip("Numba ist nicht installiert")
    monkeypatch.setattr(mg, "_NUMBA", numba)
    ndof = 3 * int(np.prod([n + 1 for n in abm]))
    edofs = mg.elementfreiheitsgrade(*abm)
    m, platz, quellen, zeiger, diagonale = _aus_eintraegen(edofs, ndof)
    muster = mg.Muster(edofs, ndof)
    assert muster.nnz == m.nnz
    assert np.array_equal(muster.indptr, m.indptr) and muster.indptr.dtype == m.indptr.dtype
    assert np.array_equal(muster.indices, m.indices) and muster.indices.dtype == m.indices.dtype
    assert np.array_equal(muster.diagonale, diagonale)
    if numba:
        assert np.array_equal(muster.quellen, quellen) and muster.quellen.dtype == np.int32
        assert np.array_equal(muster.zeiger, zeiger) and muster.zeiger.dtype == np.int32
    else:
        assert np.array_equal(muster.platz, platz)


def test_freiheitsgrade_muessen_nach_knoten_geordnet_sein():
    edofs = mg.elementfreiheitsgrade(2, 1, 1)[:, ::-1]
    with pytest.raises(ValueError, match="je Knoten"):
        mg.Muster(edofs, 36)
