"""Der Tetraeder-Operator der Optimierung.

Versuchszweig `versuch/tetraeder`. skfem braucht für den Zusammenbau einer
quadratischen Steifigkeitsmatrix 91 s bei 54.000 Tetraedern und 318 s bei
162.000 -- je Iteration nicht tragbar. Die Elementmatrizen ändern sich aber
nicht, nur ihre Skalierung. Der Operator berechnet sie einmal und baut je
Iteration nur den Wertevektor neu (Regel aus CLAUDE.md: Nichtnullmuster
einmal, je Iteration nur die Werte).

Die Zusagen, auf die alles andere aufbaut:

1. Bei Skalierung 1 ist die Matrix **dieselbe** wie die von skfem.
2. Skalierung wirkt je Tetraeder, nicht global.
3. Lager sind Zeile und Spalte genullt, Eins auf der Diagonalen -- wie im
   Voxelmodell.
4. Die Elementenergie stimmt mit u^T K u überein.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp

from strukturoptimierer.fem.tetoperator import TetOperator
from strukturoptimierer.validation.tetraeder_fe import (
    baue_basis,
    doflagen,
    steifigkeitsmatrix,
)

C = np.eye(6) * 1000.0
C[:3, :3] = np.array([[2000.0, 800.0, 800.0], [800.0, 2000.0, 800.0], [800.0, 800.0, 2000.0]])


def _netz(n=3, laenge=3.0):
    from skfem import MeshTet

    achse = np.linspace(0.0, laenge, n + 1)
    netz = MeshTet.init_tensor(achse, achse, achse)
    return netz.p.T.copy(), netz.t.T.copy()


def _lager(knoten, ordnung=2):
    basis = baue_basis(*_netz(), ordnung)
    orte = doflagen(basis)
    return np.flatnonzero(orte[:, 0] <= 1e-9)


@pytest.fixture(params=[1, 2])
def operator(request):
    knoten, tet = _netz()
    return TetOperator(knoten, tet, C, _lager(knoten, request.param), ordnung=request.param)


class TestDieMatrixIstDieVonSkfem:
    @pytest.mark.parametrize("ordnung", [1, 2])
    def test_ohne_lager_und_skalierung_eins(self, ordnung):
        knoten, tet = _netz()
        # Ein Lager ist nötig; dessen Zeilen werden unten ausgeklammert.
        lager = _lager(knoten, ordnung)
        op = TetOperator(knoten, tet, C, lager, ordnung=ordnung)
        ref = steifigkeitsmatrix(baue_basis(knoten, tet, ordnung), C).tocsr()
        frei = np.setdiff1d(np.arange(op.ndof), lager)
        k = op.zusammenbauen(np.ones(op.anzahl_tetraeder)).tocsr()
        unterschied = (k[frei][:, frei] - ref[frei][:, frei]).tocoo()
        groesste = np.abs(unterschied.data).max() if unterschied.nnz else 0.0
        assert groesste < 1e-8 * np.abs(ref.data).max()

    def test_sie_ist_symmetrisch(self, operator):
        k = operator.zusammenbauen(
            np.random.default_rng(0).uniform(0.1, 1.0, operator.anzahl_tetraeder)
        )
        assert abs(k - k.T).max() < 1e-9 * abs(k).max()


class TestDieSkalierungWirktJeTetraeder:
    def test_global_verdoppelt_verdoppelt_die_matrix(self, operator):
        k1 = operator.zusammenbauen(np.ones(operator.anzahl_tetraeder)).tocsr()
        k2 = operator.zusammenbauen(np.full(operator.anzahl_tetraeder, 2.0)).tocsr()
        frei = operator.freie_dofs
        assert abs(k2[frei][:, frei] - 2.0 * k1[frei][:, frei]).max() < 1e-9 * abs(k1).max()

    def test_ein_einzelner_tetraeder_aendert_nur_seine_dofs(self, operator):
        s = np.ones(operator.anzahl_tetraeder)
        k0 = operator.zusammenbauen(s).tocsr()
        s[5] = 0.5
        k1 = operator.zusammenbauen(s).tocsr()
        geaendert = np.unique((k1 - k0).nonzero()[0])
        erlaubt = set(operator.element_dofs[:, 5].tolist())
        assert set(geaendert.tolist()) <= erlaubt


class TestDieLager:
    def test_zeile_und_spalte_sind_genullt(self, operator):
        k = operator.zusammenbauen(np.ones(operator.anzahl_tetraeder)).tocsr()
        for i in operator.gesperrte_dofs[:10]:
            zeile = k[i].toarray().ravel()
            assert zeile[i] == 1.0
            assert np.count_nonzero(zeile) == 1
            spalte = k[:, i].toarray().ravel()
            assert np.count_nonzero(spalte) == 1

    def test_ohne_lager_ist_es_ein_fehler(self):
        knoten, tet = _netz()
        with pytest.raises(ValueError, match="Lager"):
            TetOperator(knoten, tet, C, np.array([], dtype=int))


class TestDieElementenergie:
    def test_summe_ist_u_k_u(self, operator):
        rng = np.random.default_rng(1)
        s = rng.uniform(0.2, 1.0, operator.anzahl_tetraeder)
        u = rng.standard_normal(operator.ndof)
        u[operator.gesperrte_dofs] = 0.0
        k = operator.zusammenbauen(s)
        assert float(np.sum(s * operator.elementenergie(u))) == pytest.approx(
            float(u @ (k @ u)), rel=1e-9
        )

    def test_sie_ist_nicht_negativ(self, operator):
        u = np.random.default_rng(2).standard_normal(operator.ndof)
        assert np.all(operator.elementenergie(u) >= -1e-9)


class TestDerGradientDerNachgiebigkeit:
    """c = f^T u mit K(s) u = f hat dc/ds_e = -u_e^T K_e0 u_e."""

    def test_differenzenquotient(self):
        knoten, tet = _netz()
        lager = _lager(knoten, 2)
        op = TetOperator(knoten, tet, C, lager, ordnung=2)
        rng = np.random.default_rng(3)
        s = rng.uniform(0.3, 1.0, op.anzahl_tetraeder)
        f = np.zeros(op.ndof)
        orte = doflagen(baue_basis(knoten, tet, 2))
        rechts = np.flatnonzero(orte[:, 0] >= 3.0 - 1e-9)
        f[rechts[rechts % 3 == 2]] = -1.0

        def nachgiebigkeit(skalierung):
            u = sp.linalg.spsolve(op.zusammenbauen(skalierung).tocsc(), f)
            return float(f @ u), u

        c0, u = nachgiebigkeit(s)
        analytisch = -op.elementenergie(u)
        for e in rng.choice(op.anzahl_tetraeder, 6, replace=False):
            vor, zurueck = s.copy(), s.copy()
            vor[e] += 1e-6
            zurueck[e] -= 1e-6
            numerisch = (nachgiebigkeit(vor)[0] - nachgiebigkeit(zurueck)[0]) / 2e-6
            assert numerisch == pytest.approx(analytisch[e], rel=1e-5, abs=1e-12)


class TestFehler:
    def test_eine_falsche_skalierung_wird_abgelehnt(self, operator):
        with pytest.raises(ValueError, match="Tetraeder"):
            operator.zusammenbauen(np.ones(3))

    def test_nichtpositive_skalierung_wird_abgelehnt(self, operator):
        s = np.ones(operator.anzahl_tetraeder)
        s[0] = 0.0
        with pytest.raises(ValueError, match="positiv"):
            operator.zusammenbauen(s)
