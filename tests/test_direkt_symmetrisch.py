# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""SuperLU mit symmetrischer Ordnung fuer die positiv definite Steifigkeitsmatrix (`zerlege_spd`).

Gemessen am 11.12.2026 (`docs/arbeitsstand.md`): Kragbalken aus `test_lastarten_gesamt`,
56.511 Freiheitsgrade -- Vorgabe von SuperLU (COLAMD, Pivotsuche) 49,2 s und 150,8 Mio.
Nichtnullen in L+U; MMD auf A^T+A mit Diagonalpivot 12,0 s und 92,6 Mio., Residuum 2,6e-13
gegen 4,4e-13.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from tests.test_mehrgitter import _modell
from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.loeser import DirekterLoeser, zerlege_spd


@pytest.fixture(scope="module")
def matrix():
    _operator, k, _s, kraft = _modell((12, 6, 6))
    return sp.csr_matrix(k), kraft


def test_loest_auf_rundungsgenauigkeit(matrix):
    k, kraft = matrix
    u = zerlege_spd(k).solve(kraft)
    assert np.linalg.norm(k @ u - kraft) <= 1e-12 * np.linalg.norm(kraft)


def test_weniger_auffuellung_als_die_vorgabe(matrix):
    k, _ = matrix
    assert zerlege_spd(k).nnz < splu(sp.csc_matrix(k)).nnz


def test_der_direkte_loeser_nimmt_sie(matrix, monkeypatch):
    k, kraft = matrix
    aufrufe = []
    import voxwerk.fem.loeser as modul

    echt = modul.zerlege_spd
    monkeypatch.setattr(modul, "zerlege_spd", lambda a: aufrufe.append(1) or echt(a))
    u = DirekterLoeser(k).solve(kraft)
    assert aufrufe == [1]
    assert np.linalg.norm(k @ u - kraft) <= 1e-12 * np.linalg.norm(kraft)


def test_die_groebste_stufe_nimmt_sie(monkeypatch):
    aufrufe = []
    echt = mg.zerlege_spd
    monkeypatch.setattr(mg, "zerlege_spd", lambda a: aufrufe.append(a.shape) or echt(a))
    from tests.test_mehrgitter import _loeser

    operator, k, s, kraft = _modell((8, 4, 4))
    loeser = _loeser(operator, k, s)
    u = loeser.solve(kraft)
    assert loeser.verfahren_zuletzt == "mehrgitter"
    assert len(aufrufe) == 1
    assert np.linalg.norm(k @ u - kraft) <= 1e-9 * np.linalg.norm(kraft)


def test_eine_singulaere_matrix_wird_gemeldet():
    k = sp.csr_matrix(np.diag([1.0, 0.0, 2.0]))
    with pytest.raises(RuntimeError):
        zerlege_spd(k)
