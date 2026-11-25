# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Matrixfreier Feinoperator mit Numba (Testliste S5, 18.11.2026).

Das Produkt `K x` der feinsten Stufe wird je Knoten aus den bis zu acht angrenzenden Elementen
gerechnet (kein Schreibkonflikt, feste Summenreihenfolge, also unabhängig von der Threadzahl)
statt aus der CSR-Matrix: Die Matrix, ihre Zuordnung `datamap` und der Zusammenbau je Iteration
entfallen. Geprüft wird: (a) gleiches Produkt und gleiche Diagonale wie die CSR-Matrix, mit
Lagern, Federn und leeren Elementen; (b) bitgleich bei jeder Threadzahl; (c) Mehrgitter-Löser mit
der matrixfreien Matrix gegen den mit CSR; (d) Rückfall auf AMG über `tocsr`; (e) Funktionale.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from voxwerk.core import Gitter
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.manufacturing.bruecke_kerne import NUMBA_DA
from voxwerk.material import OrthotropeKennwerte, steifigkeit

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
E_MIN = 1e-9

ABMESSUNGEN = [(1, 1, 1), (2, 1, 3), (5, 4, 3), (7, 5, 6), (9, 3, 8)]


def _operator(abm, leer=0.0, keim=0, mit_feder=False):
    gitter = Gitter(*abm, h_mm=0.8)
    knoten = gitter.knotenkoordinaten()
    lager = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    federn = None
    if mit_feder:
        ziel = np.flatnonzero(knoten[:, 0] > abm[0] * 0.8 - 1e-9)[:2]
        dofs = 3 * ziel + 1
        federn = (dofs, np.array([7.0, 11.0])[: dofs.size])
    rng = np.random.default_rng(keim)
    aktiv = None
    if leer > 0.0:
        aktiv = rng.random(gitter.nel) >= leer
        aktiv[0] = True
        i, _, _ = gitter.elementindizes()
        aktiv[i == 0] = True  # Einspannseite bleibt, damit das Bauteil am Lager haengt
        aktiv[i == abm[0] - 1] = True  # und die Federseite
    op = FEOperator(gitter, steifigkeit(PLA), lager, federn=federn, aktiv=aktiv)
    s = simp_skalierung(rng.uniform(0.0, 1.0, gitter.nel), e_min=E_MIN)
    return op, s, rng


class TestProdukt:
    @pytest.mark.parametrize("abm", ABMESSUNGEN, ids=lambda a: "x".join(map(str, a)))
    @pytest.mark.parametrize("leer", [0.0, 0.5], ids=["voll", "mit_leeren"])
    @pytest.mark.parametrize("mit_feder", [False, True], ids=["ohne_feder", "mit_feder"])
    def test_gleich_der_csr_matrix(self, abm, leer, mit_feder):
        op, s, rng = _operator(abm, leer=leer, mit_feder=mit_feder)
        k = op.zusammenbauen(s)
        mf = op.zusammenbauen_matrixfrei(s)
        assert mf.shape == k.shape
        for _ in range(3):
            x = rng.standard_normal(op.ndof)
            ref = k @ x
            np.testing.assert_allclose(mf @ x, ref, rtol=1e-12, atol=1e-12 * np.abs(ref).max())

    @pytest.mark.parametrize("leer", [0.0, 0.5])
    def test_diagonale_gleich(self, leer):
        op, s, _ = _operator((6, 5, 4), leer=leer, mit_feder=True)
        np.testing.assert_allclose(
            op.zusammenbauen_matrixfrei(s).diagonal(), op.zusammenbauen(s).diagonal(), rtol=1e-13
        )

    def test_tocsr_gleich_zusammenbau(self):
        op, s, _ = _operator((6, 5, 4), leer=0.4, mit_feder=True)
        k = op.zusammenbauen(s)
        a = op.zusammenbauen_matrixfrei(s).tocsr()
        assert abs(a - k).max() == 0.0

    def test_gesperrte_eintraege_bleiben_gesperrt(self):
        op, s, rng = _operator((5, 4, 3), leer=0.3)
        mf = op.zusammenbauen_matrixfrei(s)
        x = rng.standard_normal(op.ndof)
        y = mf @ x
        lager = op.gesperrte_dofs
        # Zeile und Spalte null, Diagonale bcdiagval: Der gesperrte Eintrag haengt nur an sich.
        x2 = x.copy()
        x2[np.setdiff1d(np.arange(op.ndof), lager)] = 0.0
        y2 = mf @ x2
        assert np.all(y2[np.setdiff1d(np.arange(op.ndof), lager)] == 0.0)
        assert np.all(y[lager] == y2[lager])

    def test_skalierung_leerer_elemente_zaehlt_nicht(self):
        op, s, rng = _operator((6, 5, 4), leer=0.5)
        s2 = s.copy()
        s2[~op.aktiv] = 99.0
        x = rng.standard_normal(op.ndof)
        assert np.array_equal(
            op.zusammenbauen_matrixfrei(s) @ x, op.zusammenbauen_matrixfrei(s2) @ x
        )

    def test_bitgleich_bei_jeder_threadzahl(self):
        import numba

        op, s, rng = _operator((12, 9, 8), leer=0.3)
        mf = op.zusammenbauen_matrixfrei(s)
        x = rng.standard_normal(op.ndof)
        voll = numba.get_num_threads()
        try:
            ergebnisse = []
            for n in (1, 3, voll):
                numba.set_num_threads(n)
                ergebnisse.append(mf @ x)
        finally:
            numba.set_num_threads(voll)
        assert np.array_equal(ergebnisse[0], ergebnisse[1])
        assert np.array_equal(ergebnisse[0], ergebnisse[2])

    def test_falsche_formen(self):
        op, s, _ = _operator((3, 3, 3))
        mf = op.zusammenbauen_matrixfrei(s)
        with pytest.raises(ValueError, match="Form"):
            mf @ np.zeros(op.ndof + 1)
        with pytest.raises(ValueError, match="Skalierung"):
            op.zusammenbauen_matrixfrei(np.ones(3))


def _last(op, abm):
    knoten = op.gitter.knotenkoordinaten()
    f = np.zeros(op.ndof)
    ziel = np.flatnonzero(
        (knoten[:, 0] > abm[0] * op.gitter.h_mm - 1e-9)
        & (knoten[:, 1] > abm[1] * op.gitter.h_mm - 1e-9)
    )
    f[3 * ziel + 1] = -1.0
    f[op.stuetz_dofs] = 0.0
    return f


class TestLoeser:
    ABM = (17, 9, 9)

    def test_mehrgitter_mit_matrixfreiem_operator(self):
        op, s, _ = _operator(self.ABM, leer=0.25, keim=3)
        f = _last(op, self.ABM)
        k = op.zusammenbauen(s)
        mf = op.zusammenbauen_matrixfrei(s)
        a = op.faktorisieren(k, "mehrgitter", 1e-10, skalierung=s)
        b = op.faktorisieren(mf, "mehrgitter", 1e-10, skalierung=s)
        ua, ub = a.solve(f), b.solve(f)
        u_direkt = splu(sp.csc_matrix(k)).solve(f)
        assert np.linalg.norm(ub - u_direkt) / np.linalg.norm(u_direkt) < 1e-7
        assert abs(a.iterationen - b.iterationen) <= 1
        assert b.rueckfaelle == 0
        assert f @ ub == pytest.approx(f @ ua, rel=1e-8)

    def test_rueckfall_auf_amg_braucht_die_matrix(self, monkeypatch):
        import voxwerk.fem.mehrgitter as mg

        op, s, _ = _operator(self.ABM, leer=0.25, keim=3)
        f = _last(op, self.ABM)
        monkeypatch.setattr(mg, "MEHRGITTER_DECKEL", 1)  # erzwingt den Rueckfall
        loeser = op.faktorisieren(op.zusammenbauen_matrixfrei(s), "mehrgitter", 1e-8, skalierung=s)
        u = loeser.solve(f)
        assert loeser.rueckfaelle == 1
        k = op.zusammenbauen(s)
        assert np.linalg.norm(k @ u - f) / np.linalg.norm(f) < 1e-6

    def test_speicher_ohne_matrix(self):
        op, s, _ = _operator(self.ABM, leer=0.25, keim=3)
        f = _last(op, self.ABM)
        mit = op.faktorisieren(op.zusammenbauen(s), "mehrgitter", 1e-8, skalierung=s)
        ohne = op.faktorisieren(op.zusammenbauen_matrixfrei(s), "mehrgitter", 1e-8, skalierung=s)
        mit.solve(f)
        ohne.solve(f)
        assert ohne.speicher_bytes() < mit.speicher_bytes()


class TestFunktionale:
    def test_matrixfrei_und_csr_geben_dasselbe(self):
        from test_mehrgitter import _aufgabe

        from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale

        aufgabe = _aufgabe()
        kette = baue_entwurfskette(aufgabe)
        x = np.random.default_rng(5).uniform(0.4, 1.0, aufgabe.zonen.n_aktiv)
        ergebnisse = []
        for feinoperator in ("numba", "numpy"):
            fun = baue_funktionale(
                aufgabe, kette, verfahren="mehrgitter", feinoperator=feinoperator
            )
            ergebnisse.append(fun.auswerten(x, 3.0))
        a, b = ergebnisse
        assert a.nachgiebigkeit == pytest.approx(b.nachgiebigkeit, rel=1e-6)
        np.testing.assert_allclose(
            a.d_nachgiebigkeit,
            b.d_nachgiebigkeit,
            rtol=1e-4,
            atol=1e-6 * np.abs(b.d_nachgiebigkeit).max(),
        )

    def test_numba_ohne_numba_ist_ein_fehler(self, monkeypatch):
        import voxwerk.manufacturing.bruecke_kerne as k

        monkeypatch.setattr(k, "NUMBA_DA", False)
        from test_mehrgitter import _aufgabe

        from voxwerk.optimize.lauf import baue_funktionale

        with pytest.raises(ValueError, match="Numba"):
            baue_funktionale(_aufgabe(), feinoperator="numba")


class TestNurLebendeKnoten:
    """Das Produkt geht nur über Knoten mit einem Element im System (25.11.2026).

    Gemessen am Wandwinkel2 (1,2 mm): 58 % der Elemente leer, 43 % der Knoten am Bauteil; das
    Produkt ohne ein einziges Element kostete 12,8 von 23,2 ms, nur für den Gang über die Knoten.
    Die übrigen Knoten haben nur gesperrte (tote) Freiheitsgrade, ihr Ergebnis ist `bcdiag * x`.
    """

    def _l_form(self):
        gitter = Gitter(10, 8, 6, h_mm=1.0)
        i, j, k = gitter.elementindizes()
        aktiv = (i < 3) | (k < 2)  # ein L: der Rest des Quaders ist leer
        knoten = gitter.knotenkoordinaten()
        lager = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
        op = FEOperator(gitter, steifigkeit(PLA), lager, aktiv=aktiv)
        rng = np.random.default_rng(3)
        s = simp_skalierung(rng.uniform(0.0, 1.0, gitter.nel), e_min=E_MIN)
        return op, s, rng

    def test_bitgleich_zum_gang_ueber_alle_knoten(self):
        from voxwerk.fem.matrixfrei import MatrixfreieMatrix

        op, s, rng = self._l_form()
        mf = op.zusammenbauen_matrixfrei(s)
        assert mf.lebende_knoten is not None and mf.lebende_knoten.size < (11 * 9 * 7)
        alle = MatrixfreieMatrix(
            op.gitter.abmessungen,
            op.elementmatrix,
            mf._s,
            mf._fm,
            mf._bcdiag,
            mf._feder_dofs,
            mf._feder_k,
            mf._zu_csr,
        )
        assert alle.lebende_knoten is None
        for _ in range(3):
            x = rng.standard_normal(op.ndof)
            assert np.array_equal(mf @ x, alle @ x)

    def test_gleich_der_csr_matrix(self):
        op, s, rng = self._l_form()
        k = op.zusammenbauen(s)
        mf = op.zusammenbauen_matrixfrei(s)
        x = rng.standard_normal(op.ndof)
        ref = k @ x
        np.testing.assert_allclose(mf @ x, ref, rtol=1e-12, atol=1e-12 * np.abs(ref).max())

    def test_ohne_leere_elemente_gilt_der_alte_weg(self):
        op, s, _ = _operator((4, 3, 3))
        assert op.zusammenbauen_matrixfrei(s).lebende_knoten is None

    def test_ein_freier_freiheitsgrad_an_einem_toten_knoten_ist_ein_fehler(self):
        from voxwerk.fem.matrixfrei import MatrixfreieMatrix

        op, s, _ = self._l_form()
        mf = op.zusammenbauen_matrixfrei(s)
        fm = mf._fm.copy()
        tot = np.setdiff1d(np.arange(op.ndof // 3), mf.lebende_knoten)[0]
        fm[3 * tot] = 1.0
        with pytest.raises(ValueError, match="tot"):
            MatrixfreieMatrix(
                op.gitter.abmessungen,
                op.elementmatrix,
                mf._s,
                fm,
                mf._bcdiag,
                mf._feder_dofs,
                mf._feder_k,
                mf._zu_csr,
                lebende_knoten=mf.lebende_knoten,
            )
