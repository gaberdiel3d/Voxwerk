# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Galerkin-Grobstufen mit Numba-Kernen (Durchsicht Tempo und Speicher, 10.12.2026).

Gemessen vorher (Kragarm 1 mm, 318.087 Elemente): `galerkin_grobmatrizen` 0,56 s je Iteration,
davon 0,31 s für die Elemente der zweiten Stufe (Stapelprodukte über kleine Matrizen), 0,06 s für
das Einsammeln (`bincount`, einfädig) und 0,07 s für Diagonale und `+ sp.diags`.

Hier steht, was die Kerne erfüllen müssen:
- Einsammeln in die Grobmatrix **bitgleich** zu `np.bincount` (gleiche Summanden je Platz in
  derselben Reihenfolge), bei halbem Indexspeicher (int32 statt int64).
- Die Elemente der gröberen Stufen gleich dem Stapelprodukt bis auf Rundung.
- Die fertigen Grobmatrizen gleich der NumPy-Fassung (Struktur gleich, Werte bis auf Rundung).
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from test_mehrgitter import KENNWERTE

import voxwerk.fem.mehrgitter as mg
from voxwerk.core import Gitter
from voxwerk.core.rechenkern import NUMBA_DA
from voxwerk.fem.mehrgitter import elementfreiheitsgrade
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import steifigkeit

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")


@pytest.mark.parametrize("abm", [(2, 2, 2), (5, 3, 4), (8, 6, 7)])
def test_einsammeln_ist_bitgleich_zu_bincount(abm):
    edofs = elementfreiheitsgrade(*abm)
    ndof = 3 * (abm[0] + 1) * (abm[1] + 1) * (abm[2] + 1)
    muster = mg.Muster(edofs, ndof)
    werte = np.random.default_rng(0).standard_normal((edofs.shape[0], 24, 24))
    platz = muster._platz_fuer_test()
    erwartet = np.bincount(platz, weights=werte.ravel(), minlength=muster.nnz)
    assert np.array_equal(muster.matrix(werte).data, erwartet)


def test_der_index_ist_int32():
    abm = (6, 5, 4)
    muster = mg.Muster(elementfreiheitsgrade(*abm), 3 * 7 * 6 * 5)
    assert muster.quellen.dtype == np.int32


def _numpy_stufe(fein, stufe, t):
    neu = np.zeros((stufe.nel, 24, 24))
    for c, kinder in enumerate(stufe.kinder):
        if kinder.size:
            neu[stufe.eltern[kinder]] += t[c].T @ fein[kinder] @ t[c]
    return neu


@pytest.mark.parametrize("abm", [(4, 4, 4), (7, 5, 6), (9, 3, 8)])
def test_grobe_elemente_gleich_dem_stapelprodukt(abm):
    gitter = Gitter(*abm, h_mm=1.0)
    gesperrt = np.zeros(gitter.ndof, dtype=bool)
    struktur = mg.baue_struktur(
        abm,
        elementfreiheitsgrade(*abm),
        gesperrt,
        np.eye(24),
        grobste_ndof=10,
    )
    stufe = struktur.stufen[0]
    fein = np.random.default_rng(1).standard_normal((gitter.nel, 24, 24))
    t = mg.kinduebertragung()
    erwartet = _numpy_stufe(fein, stufe, t)
    neu = mg.grobe_elemente(fein, stufe)
    assert np.allclose(neu, erwartet, rtol=1e-13, atol=1e-13 * np.abs(erwartet).max())


@pytest.mark.parametrize("abm", [(12, 10, 14), (17, 9, 11)])
def test_grobmatrizen_gleich_der_numpy_fassung(abm, monkeypatch):
    monkeypatch.setattr(mg, "GROBSTE_NDOF", 300)  # drei Stufen auch am kleinen Gitter
    gitter = Gitter(*abm, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    op = FEOperator(gitter, steifigkeit(KENNWERTE), gesperrt)
    s = simp_skalierung(np.random.default_rng(2).uniform(0.0, 1.0, gitter.nel) ** 3, e_min=1e-9)
    k = op.zusammenbauen(s)
    struktur = op.mehrgitterstruktur()
    neu, _ = mg.galerkin_grobmatrizen(struktur, k, s)
    monkeypatch.setattr(mg, "_NUMBA", False)
    alt, _ = mg.galerkin_grobmatrizen(struktur, k, s)
    assert len(neu) == len(alt) >= 3
    for a, b in zip(neu[1:], alt[1:], strict=True):
        assert sp.isspmatrix_csr(a) or isinstance(a, sp.csr_array)
        assert np.array_equal(a.indptr, b.indptr)
        assert np.array_equal(a.indices, b.indices)
        assert np.allclose(a.data, b.data, rtol=1e-12, atol=1e-12 * np.abs(b.data).max())
