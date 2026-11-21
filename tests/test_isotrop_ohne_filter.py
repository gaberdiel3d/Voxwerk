"""Der isotrope Modus hat keine Filter und keine Mindestgrößen (Nutzer, 22.11.2026).

Der Nutzer hat es so festgelegt: Im isotropen Modus (kein Druckverfahren) gibt es weder
Fertigungsfilter noch Mindestmaße, auch keinen Dichtefilter. Die Entwurfskette besteht dort nur aus
Symmetrie, Projektion und Zonenmaske; Konsole, Bericht und Prüfansicht nennen keinen Filterradius.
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
    def test_isotrop_hat_keinen_dichtefilter_und_keinen_ueberhangfilter(self) -> None:
        arten = _arten(baue_entwurfskette(isotrope_aufgabe()))
        assert Dichtefilter not in arten
        assert Ueberhangfilter not in arten

    def test_isotrop_besteht_aus_projektion_und_zonenmaske(self) -> None:
        assert _arten(baue_entwurfskette(isotrope_aufgabe())) == [HeavisideProjektion, Zonenmaske]

    def test_fdm_behaelt_den_dichtefilter(self) -> None:
        assert Dichtefilter in _arten(baue_entwurfskette(fdm_aufgabe()))

    def test_ohne_filter_gilt_die_ausgabe_gleich_dem_projizierten_eingang(self) -> None:
        a = isotrope_aufgabe()
        kette = baue_entwurfskette(a)
        x = np.full(a.zonen.n_aktiv, 0.5)
        rho = kette.forward(x)
        assert np.allclose(rho[a.zonen.aktiv], 0.5)  # eta 0,5 bleibt bei 0,5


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
    def test_isotrop_hat_keinen_filterradius(self) -> None:
        a = isotrope_aufgabe()
        assert filterradien(a.drucker, a.gitter.h_mm) == (0.0, 0.0)
        assert r_xy_der_aufgabe(a.drucker, a.gitter.h_mm) == 0.0

    def test_fdm_behaelt_seinen_radius(self) -> None:
        a = fdm_aufgabe()
        assert r_xy_der_aufgabe(a.drucker, a.gitter.h_mm) > 0.0
