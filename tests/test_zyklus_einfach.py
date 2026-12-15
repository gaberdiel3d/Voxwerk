# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Mehrgitterzyklus in einfacher Genauigkeit (`mehrgitter.EINFACHER_ZYKLUS`, 13.12.2026).

CG, Residuum und Toleranz bleiben in float64; nur der Vorkonditionierer rechnet in float32.
Geprüft wird, dass der float32-Feinoperator dasselbe Produkt liefert (bis auf float32-Rundung),
dass der Löser dieselbe Genauigkeit erreicht wie mit dem Zyklus in float64 und kaum mehr Schritte
braucht, auch bei der engen Toleranz der Festigkeitsprüfung (1e-8), auch mit schrägen Sperren
(Bolzenlager), und wo der Weg nicht gilt.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from scipy.sparse.linalg import splu

from tests.test_kontakt import _aufbau
from tests.test_matrixfrei import _last, _operator
from voxwerk.core.rechenkern import NUMBA_DA
from voxwerk.fem import mehrgitter as mg

pytestmark = pytest.mark.skipif(not NUMBA_DA, reason="Numba ist nicht installiert")

ABM = (17, 9, 9)


class TestFeinoperator:
    @pytest.mark.parametrize("leer", [0.0, 0.5], ids=["voll", "mit_leeren"])
    @pytest.mark.parametrize("mit_feder", [False, True], ids=["ohne_feder", "mit_feder"])
    def test_gleich_dem_produkt_in_doppelter_genauigkeit(self, leer, mit_feder):
        op, s, rng = _operator((7, 5, 6), leer=leer, mit_feder=mit_feder)
        doppelt = op.zusammenbauen_matrixfrei(s)
        einfach = doppelt.einfach()
        assert einfach is not None
        for _ in range(3):
            x = rng.standard_normal(op.ndof)
            ref = doppelt @ x
            y = einfach @ x
            assert y.dtype == np.float32
            assert np.linalg.norm(y - ref) / np.linalg.norm(ref) < 1e-6

    def test_unabhaengig_von_der_threadzahl(self):
        import numba

        op, s, rng = _operator((9, 3, 8), leer=0.5)
        einfach = op.zusammenbauen_matrixfrei(s).einfach()
        x = rng.standard_normal(op.ndof)
        alt = numba.get_num_threads()
        try:
            numba.set_num_threads(1)
            eins = einfach @ x
            numba.set_num_threads(alt)
            viele = einfach @ x
        finally:
            numba.set_num_threads(alt)
        np.testing.assert_array_equal(eins, viele)


class TestLoeser:
    @pytest.mark.parametrize("toleranz", [1e-4, 1e-8, 1e-10])
    def test_gleich_genau_wie_der_zyklus_in_doppelter_genauigkeit(self, toleranz, monkeypatch):
        op, s, _ = _operator(ABM, leer=0.25, keim=3)
        f = _last(op, ABM)
        k = op.zusammenbauen(s)
        einfach = op.faktorisieren(
            op.zusammenbauen_matrixfrei(s), "mehrgitter", toleranz, skalierung=s
        )
        assert einfach._zyklus_typ is np.float32
        u32 = einfach.solve(f)
        monkeypatch.setattr(mg, "EINFACHER_ZYKLUS", False)
        doppelt = op.faktorisieren(
            op.zusammenbauen_matrixfrei(s), "mehrgitter", toleranz, skalierung=s
        )
        assert doppelt._zyklus_typ is np.float64
        u64 = doppelt.solve(f)
        assert einfach.rueckfaelle == 0
        assert np.linalg.norm(k @ u32 - f) / np.linalg.norm(f) <= mg.RESIDUUM_FAKTOR * toleranz
        assert abs(einfach.iterationen - doppelt.iterationen) <= 1
        u_direkt = splu(sp.csc_matrix(k)).solve(f)
        fehler32 = np.linalg.norm(u32 - u_direkt) / np.linalg.norm(u_direkt)
        fehler64 = np.linalg.norm(u64 - u_direkt) / np.linalg.norm(u_direkt)
        assert fehler32 <= 2.0 * fehler64 + 1e-12

    def test_braucht_weniger_speicher(self, monkeypatch):
        op, s, _ = _operator(ABM, leer=0.25, keim=3)
        einfach = op.faktorisieren(op.zusammenbauen_matrixfrei(s), "mehrgitter", 1e-8, skalierung=s)
        monkeypatch.setattr(mg, "EINFACHER_ZYKLUS", False)
        doppelt = op.faktorisieren(op.zusammenbauen_matrixfrei(s), "mehrgitter", 1e-8, skalierung=s)
        assert einfach.speicher_bytes() < doppelt.speicher_bytes()


class TestWoErNichtGilt:
    def test_csr_auf_der_feinsten_stufe_bleibt_doppelt(self):
        op, s, _ = _operator(ABM, leer=0.25, keim=3)
        loeser = op.faktorisieren(op.zusammenbauen(s), "mehrgitter", 1e-8, skalierung=s)
        assert loeser._zyklus_typ is np.float64


@pytest.fixture(scope="module")
def bolzen():
    """Lochplatte mit Bolzenlager (schräge Sperren), groß genug für zwei Grobstufen."""
    _, op, _, f, s, *_ = _aufbau(n=24, dicke=4, radius=4.0)
    return op, f, s


class TestSchraegeSperren:
    def test_gleich_dem_produkt_in_doppelter_genauigkeit(self, bolzen):
        op, _, s = bolzen
        doppelt = op.zusammenbauen_matrixfrei(s)
        einfach = doppelt.einfach()
        assert einfach is not None
        rng = np.random.default_rng(5)
        for _ in range(3):
            x = rng.standard_normal(op.ndof)
            ref = doppelt @ x
            x32 = x.astype(np.float32)
            vorher = x32.copy()
            y = einfach @ x32
            assert y.dtype == np.float32
            assert np.linalg.norm(y - ref) / np.linalg.norm(ref) < 1e-6
            np.testing.assert_array_equal(x32, vorher)  # Π x an Ort und Stelle, dann zurück

    @pytest.mark.parametrize("toleranz", [1e-4, 1e-8])
    def test_loeser_gleich_genau(self, bolzen, toleranz, monkeypatch):
        op, f, s = bolzen
        k = op.zusammenbauen(s)
        einfach = op.faktorisieren(
            op.zusammenbauen_matrixfrei(s), "mehrgitter", toleranz, skalierung=s
        )
        assert einfach._zyklus_typ is np.float32
        u32 = einfach.solve(f)
        monkeypatch.setattr(mg, "EINFACHER_ZYKLUS", False)
        doppelt = op.faktorisieren(
            op.zusammenbauen_matrixfrei(s), "mehrgitter", toleranz, skalierung=s
        )
        assert doppelt._zyklus_typ is np.float64
        u64 = doppelt.solve(f)
        assert einfach.rueckfaelle == 0
        assert np.linalg.norm(k @ u32 - f) / np.linalg.norm(f) <= mg.RESIDUUM_FAKTOR * toleranz
        assert abs(einfach.iterationen - doppelt.iterationen) <= 1
        assert np.linalg.norm(u32 - u64) / np.linalg.norm(u64) <= 10 * toleranz
