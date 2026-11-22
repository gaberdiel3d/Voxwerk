# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der isotrope Modus hat keine Fertigungsfilter und keine Mindestgrößen (Nutzer, 22.11.2026).

Was man dort sieht und einstellt, ist weg: Überhang- und Brückenfilter, Mindestdicke, b1n und der
Filterradius in Konsole, Bericht und Prüfansicht. Der **Dichtefilter bleibt als Numerik** in der
Kette; ohne ihn zerfiel das Ergebnis in Schachbrettmuster (`isotrop_kragarm`: 36 lose Teile).
Der FDM-Modus bleibt, wie er ist.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_kette_mit_filter import aufgabe as fdm_aufgabe

from voxwerk.core import DruckerVorgaben
from voxwerk.design import Dichtefilter, HeavisideProjektion, Zonenmaske
from voxwerk.design.stufen import filterradien, r_xy_der_aufgabe
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.optimize.lauf import baue_entwurfskette


def isotrope_aufgabe():
    a = fdm_aufgabe()
    return replace(a, drucker=DruckerVorgaben.ohne_druck(a.gitter.h_mm))


def _arten(kette) -> list[type]:
    return [type(s) for s in kette.stufen]


class TestDieKette:
    def test_isotrop_hat_den_dichtefilter_aber_keinen_ueberhangfilter(self) -> None:
        arten = _arten(baue_entwurfskette(isotrope_aufgabe()))
        assert Dichtefilter in arten
        assert Ueberhangfilter not in arten

    def test_isotrop_besteht_aus_filter_projektion_und_zonenmaske(self) -> None:
        assert _arten(baue_entwurfskette(isotrope_aufgabe())) == [
            Dichtefilter,
            HeavisideProjektion,
            Zonenmaske,
        ]

    def test_fdm_behaelt_den_dichtefilter(self) -> None:
        assert Dichtefilter in _arten(baue_entwurfskette(fdm_aufgabe()))


class TestDerGradient:
    @pytest.mark.parametrize("beta", [1.0, 4.0])
    def test_gesamtgradient_gegen_den_differenzenquotienten(self, beta: float) -> None:
        a = isotrope_aufgabe()
        kette = baue_entwurfskette(a, beta_start=beta)
        rng = np.random.default_rng(2026)
        x = 0.3 + 0.4 * rng.random(a.zonen.n_aktiv)
        gewichte = rng.random(a.zonen.nel)

        def ziel(werte: np.ndarray) -> float:
            return float(gewichte @ np.sin(kette.forward(werte)))

        rho = kette.forward(x)
        analytisch = kette.backward(gewichte * np.cos(rho))
        numerisch = np.empty_like(x)
        h = 1e-6
        for i in range(x.size):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += h
            zurueck[i] -= h
            numerisch[i] = (ziel(vor) - ziel(zurueck)) / (2.0 * h)
        assert np.allclose(analytisch, numerisch, rtol=1e-5, atol=1e-8)


class TestDieRadien:
    def test_isotrop_hat_in_allen_achsen_denselben_radius_aus_der_voxelkante(self) -> None:
        a = isotrope_aufgabe()
        r_xy, r_z = filterradien(a.drucker, a.gitter.h_mm)
        assert r_xy == pytest.approx(r_z)
        assert r_xy == pytest.approx(3.0 * a.gitter.h_mm / 0.59, rel=0.05)

    def test_fdm_behaelt_seinen_radius(self) -> None:
        a = fdm_aufgabe()
        assert r_xy_der_aufgabe(a.drucker, a.gitter.h_mm) > 0.0
