# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Nichtnullmuster in int32, wo es passt (Optimierungsdurchsicht vom 17.11.2026).

`datamap` (nel Â· 576 EintrÃ¤ge) und `indices` (ein Eintrag je Nichtnull) waren int64, SciPy rechnet
aber mit int32. Gemessen bei 1 mm: 1,05 GB weniger bleibender Speicher, bitgleiche Matrix. Der
Wertebereich entscheidet: Die PlÃ¤tze sind Positionen im Datenfeld, also kleiner als die Zahl der
Nichtnullen; passt die in int32, reicht int32. DarÃ¼ber bleibt int64.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp

from voxwerk.core import Gitter
from voxwerk.fem.operator import FEOperator
from voxwerk.fem.zusammenbau import INT32_MAX_NICHTNULL, Zusammenbauer, indexdtyp, nichtnullmuster
from voxwerk.material import OrthotropeKennwerte, steifigkeit

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)


class TestIndexdtyp:
    def test_kleine_muster_sind_int32(self):
        assert indexdtyp(1_000_000) == np.int32

    def test_die_grenze_ist_der_wertebereich_von_int32(self):
        assert INT32_MAX_NICHTNULL == np.iinfo(np.int32).max
        assert indexdtyp(INT32_MAX_NICHTNULL) == np.int32
        assert indexdtyp(INT32_MAX_NICHTNULL + 1) == np.int64

    def test_riesige_muster_bleiben_int64(self):
        assert indexdtyp(5_000_000_000) == np.int64

    def test_unsinn_wird_gemeldet(self):
        with pytest.raises(ValueError, match="Nichtnull"):
            indexdtyp(-1)


class TestMuster:
    def _dofs(self, abm):
        gitter = Gitter(*abm, h_mm=1.0)
        operator = FEOperator(gitter, steifigkeit(PLA), np.arange(0, 12))
        return operator.dofzuordnung, operator.elementmatrix

    def test_datamap_und_indices_sind_int32(self):
        dofs, _ = self._dofs((4, 3, 5))
        muster = nichtnullmuster((4, 3, 5), dofs, np.arange(0, 12))
        assert muster.datamap.dtype == np.int32
        assert muster.indices.dtype == np.int32

    def test_indptr_bleibt_int64(self):
        dofs, _ = self._dofs((4, 3, 5))
        muster = nichtnullmuster((4, 3, 5), dofs, np.arange(0, 12))
        assert muster.indptr.dtype == np.int64

    def test_ueber_der_grenze_wird_int64_genommen(self, monkeypatch):
        import voxwerk.fem.zusammenbau as modul

        monkeypatch.setattr(modul, "INT32_MAX_NICHTNULL", 10)
        dofs, _ = self._dofs((4, 3, 5))
        muster = nichtnullmuster((4, 3, 5), dofs, np.arange(0, 12))
        assert muster.datamap.dtype == np.int64
        assert muster.indices.dtype == np.int64

    def test_die_matrix_ist_in_beiden_breiten_bitgleich(self, monkeypatch):
        import voxwerk.fem.zusammenbau as modul

        abm = (6, 4, 5)
        dofs, ke = self._dofs(abm)
        rng = np.random.default_rng(1)
        s = rng.uniform(1e-9, 1.0, int(np.prod(abm)))
        lager = np.arange(0, 24)
        schmal = Zusammenbauer(abm, dofs, ke, lager)(s)
        monkeypatch.setattr(modul, "INT32_MAX_NICHTNULL", 10)
        breit = Zusammenbauer(abm, dofs, ke, lager)(s)
        assert np.array_equal(schmal.data, breit.data)
        assert np.array_equal(schmal.indices, breit.indices)
        assert np.array_equal(schmal.indptr, breit.indptr)

    def test_ohne_lager_gilt_dasselbe(self):
        dofs, ke = self._dofs((3, 3, 3))
        muster = nichtnullmuster((3, 3, 3), dofs, None)
        assert muster.datamap.dtype == np.int32 and muster.bcadd is None

    def test_die_matrix_teilt_das_indexfeld_ohne_kopie(self):
        """Mit int32-Indizes muss SciPy nichts umwandeln: Die Matrix zeigt auf dasselbe Feld."""
        abm = (4, 3, 5)
        dofs, ke = self._dofs(abm)
        z = Zusammenbauer(abm, dofs, ke, np.arange(0, 12))
        k = z(np.ones(int(np.prod(abm))))
        assert isinstance(k, sp.csr_matrix)
        assert np.shares_memory(k.indices, z.muster.indices)

    def test_rechnen_mit_int32_plaetzen_gibt_die_gleiche_summe_wie_mit_int64(self):
        abm = (5, 4, 3)
        dofs, ke = self._dofs(abm)
        gitter_nel = int(np.prod(abm))
        s = np.linspace(0.1, 1.0, gitter_nel)
        z = Zusammenbauer(abm, dofs, ke, None)
        wert = (ke.ravel()[None, :] * s[:, None]).ravel()
        eins = np.zeros(z.muster.indices.size)
        np.add.at(eins, z.muster.datamap, wert)
        zwei = np.zeros(z.muster.indices.size)
        np.add.at(zwei, z.muster.datamap.astype(np.int64), wert)
        assert np.array_equal(eins, zwei)
