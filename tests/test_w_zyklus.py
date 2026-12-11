# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""W-Zyklus auf den Grobstufen (`mehrgitter.mehrgitterzyklus`, `GROBZYKLEN`).

Gemessen am Fontblock 0,65 mm (11.12.2026, `docs/arbeitsstand.md`): In der Mittelphase
(Iterationen 25 bis 56, viele Zwischendichten) braucht der V-Zyklus 15 bis 35 CG-Schritte; mit
zwei Grobkorrekturen je Grobstufe 129 statt 193 bis 203 Schritte über sechs Iterationen. Die
Tests prüfen, was ein Vorkonditionierer für CG sein muss (symmetrisch, positiv), dass ein
Grobzyklus der alte V-Zyklus bleibt, und dass der W-Zyklus bei hohem Kontrast weniger Schritte
braucht.
"""

from __future__ import annotations

import numpy as np
import pytest

from tests.test_mehrgitter import _loeser, _modell
from voxwerk.fem import mehrgitter as mg


def _hierarchie(abm=(16, 8, 8), keim=3):
    operator, k, s, kraft = _modell(abm, keim=keim)
    loeser = _loeser(operator, k, s, grobste_ndof=60)
    assert loeser._hierarchie is not None
    assert len(loeser._hierarchie.matrizen) >= 3, "der Test braucht mindestens zwei Grobstufen"
    return loeser, k, kraft


def test_ein_grobzyklus_ist_der_v_zyklus():
    loeser, k, _ = _hierarchie()
    r = np.random.default_rng(0).standard_normal(k.shape[0])
    h = loeser._hierarchie
    v = mg.v_zyklus(h, r, mg.TSCHEBYSCHOW_GRAD)
    assert np.array_equal(mg.mehrgitterzyklus(h, r, mg.TSCHEBYSCHOW_GRAD, 1), v)


@pytest.mark.parametrize("grobzyklen", [1, 2, 3])
def test_der_zyklus_ist_symmetrisch_und_positiv(grobzyklen):
    loeser, k, _ = _hierarchie()
    h = loeser._hierarchie
    rng = np.random.default_rng(1)
    x, y = rng.standard_normal((2, k.shape[0]))
    mx = mg.mehrgitterzyklus(h, x, mg.TSCHEBYSCHOW_GRAD, grobzyklen)
    my = mg.mehrgitterzyklus(h, y, mg.TSCHEBYSCHOW_GRAD, grobzyklen)
    assert y @ mx == pytest.approx(x @ my, rel=1e-10)
    assert x @ mx > 0.0 and y @ my > 0.0


def test_das_produkt_nimmt_grobzyklen():
    loeser, k, _ = _hierarchie()
    r = np.random.default_rng(2).standard_normal(k.shape[0])
    erwartet = mg.mehrgitterzyklus(loeser._hierarchie, r, mg.TSCHEBYSCHOW_GRAD, mg.GROBZYKLEN)
    assert np.array_equal(loeser._vorkonditioniere(r), erwartet)
    assert mg.GROBZYKLEN == 1  # W-Zyklus aus seit 11.12.2026 (Nutzerentscheid)


def test_w_zyklus_braucht_bei_hohem_kontrast_weniger_schritte(monkeypatch):
    schritte = {}
    for grobzyklen in (1, 2):
        monkeypatch.setattr(mg, "GROBZYKLEN", grobzyklen)
        loeser, k, kraft = _hierarchie(abm=(24, 8, 8), keim=5)
        u = loeser.solve(kraft)
        assert loeser.verfahren_zuletzt == "mehrgitter"
        assert np.linalg.norm(k @ u - kraft) <= 1e-9 * np.linalg.norm(kraft)
        schritte[grobzyklen] = loeser.iterationen
    assert schritte[2] < schritte[1], schritte


def test_grobzyklen_muss_positiv_sein():
    loeser, k, _ = _hierarchie()
    with pytest.raises(ValueError, match="Grobzyklen"):
        mg.mehrgitterzyklus(loeser._hierarchie, np.ones(k.shape[0]), mg.TSCHEBYSCHOW_GRAD, 0)
