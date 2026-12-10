# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""`datamap` des Nichtnullmusters entsteht erst bei Bedarf (Speicher, 22.11.2026).

Der matrixfreie Feinoperator braucht `datamap` nie: Die Platzabbildung der Elementeintraege auf die
CSR-Matrix dient nur dem CSR-Zusammenbau. Im Beispiel `winkel_test` bei 0,6 mm sind das 0,32 von
1,32 GB bleibendem Speicher. Hier steht, was dabei gleich bleiben muss: dieselben Werte (bitgleich),
und wer die Matrix doch braucht, bekommt sie wie vorher.
"""

from __future__ import annotations

import numpy as np

from voxwerk.core import Gitter
from voxwerk.fem.operator import FEOperator
from voxwerk.fem.zusammenbau import Zusammenbauer, nichtnullmuster
from voxwerk.material import OrthotropeKennwerte, steifigkeit

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
ABM = (5, 4, 6)


def _operator(aktiv: np.ndarray | None = None) -> FEOperator:
    gitter = Gitter(*ABM, h_mm=1.0)
    return FEOperator(gitter, steifigkeit(PLA), np.arange(0, 12), aktiv=aktiv)


def _maske() -> np.ndarray:
    nel = ABM[0] * ABM[1] * ABM[2]
    aktiv = np.ones(nel, dtype=bool)
    aktiv[::7] = False
    return aktiv


class TestMusterSpaet:
    def test_standard_baut_datamap_sofort(self):
        op = _operator()
        muster = nichtnullmuster(ABM, op.dofzuordnung, np.arange(0, 12))
        assert muster.datamap_gebaut

    def test_spaet_baut_datamap_erst_beim_zugriff(self):
        op = _operator()
        muster = nichtnullmuster(ABM, op.dofzuordnung, np.arange(0, 12), datamap_sofort=False)
        assert not muster.datamap_gebaut
        _ = muster.datamap
        assert muster.datamap_gebaut

    def test_spaete_datamap_ist_bitgleich_ohne_maske(self):
        op = _operator()
        sofort = nichtnullmuster(ABM, op.dofzuordnung, np.arange(0, 12))
        spaet = nichtnullmuster(ABM, op.dofzuordnung, np.arange(0, 12), datamap_sofort=False)
        assert np.array_equal(spaet.datamap, sofort.datamap)
        assert spaet.datamap.dtype == sofort.datamap.dtype

    def test_spaete_datamap_ist_bitgleich_mit_maske_und_lagern(self):
        op = _operator()
        aktiv = _maske()
        sofort = nichtnullmuster(ABM, op.dofzuordnung, np.arange(0, 12), aktiv=aktiv)
        spaet = nichtnullmuster(
            ABM, op.dofzuordnung, np.arange(0, 12), aktiv=aktiv, datamap_sofort=False
        )
        assert np.array_equal(spaet.datamap, sofort.datamap)
        assert np.array_equal(spaet.indices, sofort.indices)
        assert np.array_equal(spaet.bcadd, sofort.bcadd)

    def test_zweiter_zugriff_gibt_dasselbe_feld(self):
        op = _operator()
        muster = nichtnullmuster(ABM, op.dofzuordnung, np.arange(0, 12), datamap_sofort=False)
        assert muster.datamap is muster.datamap

    def test_ohne_zugriff_bleibt_die_zuordnung_ungenutzt(self):
        op = _operator()
        muster = nichtnullmuster(ABM, op.dofzuordnung, None, datamap_sofort=False)
        assert muster.indices.size > 0 and not muster.datamap_gebaut


class TestZusammenbauerSpaet:
    def test_matrix_ist_bitgleich(self):
        op = _operator()
        aktiv = _maske()
        ke = op.elementmatrix
        s = np.random.default_rng(0).uniform(0.1, 1.0, ABM[0] * ABM[1] * ABM[2])
        eins = Zusammenbauer(ABM, op.dofzuordnung, ke, np.arange(0, 12), aktiv=aktiv)
        zwei = Zusammenbauer(
            ABM, op.dofzuordnung, ke, np.arange(0, 12), aktiv=aktiv, datamap_sofort=False
        )
        assert not zwei.muster.datamap_gebaut
        a, b = eins(s), zwei(s)
        assert zwei.muster.datamap_gebaut
        assert np.array_equal(a.data, b.data)
        assert np.array_equal(a.indices, b.indices) and np.array_equal(a.indptr, b.indptr)

    def test_kopie_mit_anderer_elementmatrix_teilt_die_spaete_datamap(self):
        op = _operator()
        ke = op.elementmatrix
        z = Zusammenbauer(ABM, op.dofzuordnung, ke, np.arange(0, 12), datamap_sofort=False)
        kopie = z.mit_elementmatrix(2.0 * ke)
        s = np.ones(ABM[0] * ABM[1] * ABM[2])
        kopie(s)
        assert z.muster.datamap_gebaut  # geteilt: einmal gebaut, fuer beide


class TestOperatorSpaet:
    def test_operator_baut_datamap_nicht_im_konstruktor(self):
        op = _operator(_maske())
        assert not op._mit_lagern.muster.datamap_gebaut

    def test_matrixfreier_zusammenbau_und_mehrgitterstruktur_brauchen_sie_nicht(self):
        op = _operator(_maske())
        s = np.ones(op.nel)
        op.zusammenbauen_matrixfrei(s)
        op.mehrgitterstruktur()
        assert not op._mit_lagern.muster.datamap_gebaut

    def test_csr_zusammenbau_baut_sie_und_gleicht_dem_sofortigen_weg(self):
        aktiv = _maske()
        op = _operator(aktiv)
        s = np.random.default_rng(1).uniform(0.1, 1.0, op.nel)
        k = op.zusammenbauen(s)
        assert op._mit_lagern.muster.datamap_gebaut
        sofort = Zusammenbauer(
            ABM, op.dofzuordnung, op.elementmatrix, op.gesperrte_dofs, aktiv=op.aktiv
        )
        assert np.array_equal(k.data, sofort(s).data)

    def test_mit_werkstoff_teilt_die_spaete_datamap(self):
        op = _operator()
        neu = op.mit_werkstoff(steifigkeit(PLA) * 1.5)
        neu.zusammenbauen(np.ones(op.nel))
        assert op._mit_lagern.muster.datamap_gebaut


class TestMusterGanzSpaet:
    """Das ganze feine Muster (`indices`, `indptr`) entsteht erst beim CSR-Zusammenbau (10.12.2026).

    Der matrixfreie Weg braucht es nie: Gemessen am Speicherinventar sind das bei 1 mm rund 1 GB je
    Million Elemente, die bisher vom Operatorbau bis zum Laufende lagen.
    """

    def test_zusammenbauer_ohne_muster_sofort_baut_es_beim_ersten_aufruf(self):
        op = _operator()
        z = Zusammenbauer(
            ABM, op.dofzuordnung, op.elementmatrix, np.arange(0, 12), muster_sofort=False
        )
        assert not z.muster_gebaut
        s = np.random.default_rng(2).uniform(0.1, 1.0, op.nel)
        k = z(s)
        assert z.muster_gebaut
        sofort = Zusammenbauer(ABM, op.dofzuordnung, op.elementmatrix, np.arange(0, 12))
        assert np.array_equal(k.data, sofort(s).data)
        assert np.array_equal(k.indices, sofort(s).indices)

    def test_kopie_teilt_das_spaete_muster(self):
        op = _operator()
        z = Zusammenbauer(
            ABM, op.dofzuordnung, op.elementmatrix, np.arange(0, 12), muster_sofort=False
        )
        kopie = z.mit_elementmatrix(2.0 * op.elementmatrix)
        kopie(np.ones(op.nel))
        assert z.muster_gebaut
        assert z.muster is kopie.muster

    def test_operator_baut_das_muster_nicht_im_konstruktor(self):
        op = _operator(_maske())
        assert not op._mit_lagern.muster_gebaut

    def test_matrixfreier_weg_mit_mehrgitter_braucht_es_nicht(self, monkeypatch):
        import pytest

        import voxwerk.fem.mehrgitter as mg
        from voxwerk.core.rechenkern import waehle_kern

        if waehle_kern("automatisch") != "numba":
            pytest.skip("ohne Numba rechnet das Mehrgitter mit der CSR-Matrix")
        # Mehrere Stufen erzwingen: Waere die feinste zugleich die groebste, braeuchte ihr direkter
        # Loeser die CSR-Matrix (dann zu Recht mit Muster).
        monkeypatch.setattr(mg, "GROBSTE_NDOF", 100)
        op = _operator(_maske())
        s = np.random.default_rng(3).uniform(0.1, 1.0, op.nel)
        k = op.zusammenbauen_matrixfrei(s)
        loeser = op.faktorisieren(k, "mehrgitter", skalierung=s)
        f = np.zeros(op.ndof)
        f[-3:] = 1.0
        loeser.solve(f)
        assert not op._mit_lagern.muster_gebaut

    def test_federn_kommen_auch_mit_spaetem_muster_auf_die_diagonale(self):
        gitter = Gitter(*ABM, h_mm=1.0)
        feder_dofs = np.array([3 * 40 + 2, 3 * 41 + 2])
        op = FEOperator(
            gitter, steifigkeit(PLA), np.arange(0, 12), federn=(feder_dofs, np.array([5.0, 7.0]))
        )
        s = np.ones(op.nel)
        k = op.zusammenbauen(s)
        ohne = Zusammenbauer(ABM, op.dofzuordnung, op.elementmatrix, np.arange(0, 12))(s)
        d = (k - ohne).tocsr()
        d.eliminate_zeros()
        assert np.allclose(d.diagonal()[feder_dofs], [5.0, 7.0], rtol=0, atol=0)
        assert d.nnz == 2
