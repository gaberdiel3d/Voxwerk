# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wahl des Rechenkerns (`voxwerk.core.rechenkern`).

Bis 30.11.2026 als Teil von `test_ueberhang_numba.py`; die Numba-Kerne des Brückenterms sind
mit dem Brückenterm entfallen, die Wahl des Kerns bleibt für MMA, Operator und Mehrgitter.
"""

from __future__ import annotations

import pytest

import voxwerk.core.rechenkern as kerne

numba = pytest.importorskip(
    "numba", reason="Numba ist nicht installiert (optional: Extra 'schnell')"
)


class TestWahlDesKerns:
    def test_automatisch_nimmt_numba_wenn_es_da_ist(self):
        assert kerne.waehle_kern("automatisch") == "numba"

    def test_automatisch_faellt_ohne_numba_auf_numpy_zurueck(self, monkeypatch):
        monkeypatch.setattr(kerne, "NUMBA_DA", False)
        assert kerne.waehle_kern("automatisch") == "numpy"

    def test_ausdruecklich_numba_ohne_numba_ist_ein_fehler(self, monkeypatch):
        monkeypatch.setattr(kerne, "NUMBA_DA", False)
        with pytest.raises(ValueError, match="Numba"):
            kerne.waehle_kern("numba")

    def test_numpy_geht_immer(self, monkeypatch):
        monkeypatch.setattr(kerne, "NUMBA_DA", False)
        assert kerne.waehle_kern("numpy") == "numpy"

    @pytest.mark.parametrize("falsch", ["", "gpu", "Numba", None, 3])
    def test_unbekannte_wahl_wird_gemeldet(self, falsch):
        with pytest.raises(ValueError, match="Rechenkern"):
            kerne.waehle_kern(falsch)

    def test_die_auskunft_nennt_den_kern(self):
        text = kerne.kern_info("numba")
        assert "Numba" in text and numba.__version__ in text
        assert "NumPy" in kerne.kern_info("numpy")
