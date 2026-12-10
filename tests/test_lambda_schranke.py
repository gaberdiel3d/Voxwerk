# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""lambda_max der feinsten Stufe aus der Elementschranke statt Lanczos (Stufe 2, 10.12.2026).

Fuer K = Summe s_e K_e und D = diag(K) gilt x^T K x <= max(lambda_0, 1) x^T D x mit
lambda_0 = lambda_max(diag(K_0)^-1 K_0): Je Element ist der Rayleigh-Quotient hoechstens
lambda_0 (bei gesperrten oder toten Freiheitsgraden eine Hauptuntermatrix, also nach Cauchy
ebenfalls hoechstens lambda_0), gesperrte Zeilen und Federn tragen Quotient 1 bei. Die Schranke
haengt nur am Werkstoff, nicht an der Dichte. Hier wird sie gegen den genauen Eigenwert geprueft.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_mehrgitter import KENNWERTE, _modell, _struktur

from voxwerk.core import Gitter
from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import OrthotropeKennwerte
from voxwerk.material.orthotrop import steifigkeit

ABM = (6, 4, 3)


def _genau(k) -> float:
    """Der groesste Eigenwert von D^-1 K, dicht gerechnet (kleines Gitter)."""
    a = k.toarray() if hasattr(k, "toarray") else np.asarray(k)
    d = np.sqrt(np.diag(a))
    return float(np.linalg.eigvalsh(a / np.outer(d, d)).max())


class TestElementschranke:
    def test_haengt_nur_an_der_elementmatrix(self):
        operator, *_ = _modell(ABM)
        lam = mg.elementschranke(operator.elementmatrix)
        assert lam == mg.elementschranke(operator.elementmatrix.copy())
        assert lam >= 1.0

    @pytest.mark.parametrize("lager", ["teilflaeche", "einzeln", "dick"])
    @pytest.mark.parametrize("keim", [0, 1, 2])
    def test_liegt_ueber_dem_genauen_eigenwert(self, lager, keim):
        operator, k, _s, _ = _modell(ABM, keim=keim, lager=lager)
        assert _genau(k) <= mg.elementschranke(operator.elementmatrix) * (1.0 + 1e-12)

    def test_gilt_mit_leeren_zonen(self):
        gitter = Gitter(*ABM, h_mm=1.0)
        aktiv = np.random.default_rng(3).random(gitter.nel) > 0.3
        aktiv[: ABM[0]] = True
        op = FEOperator(gitter, steifigkeit(KENNWERTE), np.arange(0, 12), aktiv=aktiv)
        rho = np.random.default_rng(4).uniform(0.0, 1.0, gitter.nel)
        k = op.zusammenbauen(simp_skalierung(rho, e_min=1e-9))
        assert _genau(k) <= mg.elementschranke(op.elementmatrix) * (1.0 + 1e-12)

    def test_gilt_mit_federn(self):
        gitter = Gitter(*ABM, h_mm=1.0)
        feder_dofs = np.arange(3 * 30, 3 * 36)
        # Steife und weiche Federn: Der Quotient einer Feder ist 1, nie mehr.
        werte = np.geomspace(1e-3, 1e6, feder_dofs.size)
        op = FEOperator(gitter, steifigkeit(KENNWERTE), np.arange(0, 6), federn=(feder_dofs, werte))
        rho = np.random.default_rng(5).uniform(0.0, 1.0, gitter.nel)
        k = op.zusammenbauen(simp_skalierung(rho, e_min=1e-9))
        assert _genau(k) <= mg.elementschranke(op.elementmatrix) * (1.0 + 1e-12)

    def test_gilt_fuer_stark_anisotropen_werkstoff(self):
        weich = OrthotropeKennwerte(E1_MPa=4000.0, E3_MPa=400.0, nu12=0.4, nu13=0.3, G13_MPa=150.0)
        gitter = Gitter(*ABM, h_mm=0.5)
        op = FEOperator(gitter, steifigkeit(weich), np.arange(0, 12))
        rho = np.random.default_rng(6).uniform(0.0, 1.0, gitter.nel)
        k = op.zusammenbauen(simp_skalierung(rho, e_min=1e-9))
        assert _genau(k) <= mg.elementschranke(op.elementmatrix) * (1.0 + 1e-12)


class TestInDerHierarchie:
    def test_die_feinste_stufe_nimmt_die_schranke(self):
        operator, k, s, _ = _modell((9, 7, 11))
        struktur = _struktur(operator, grobste_ndof=60)
        h = mg.baue_hierarchie(struktur, k, s, keim=0)
        assert h.lambda_max[0] == mg.elementschranke(struktur.elementmatrix)

    def test_grobstufen_rechnen_weiter_mit_lanczos(self):
        operator, k, s, _ = _modell((9, 7, 11))
        struktur = _struktur(operator, grobste_ndof=60)
        h = mg.baue_hierarchie(struktur, k, s, keim=0)
        assert len(h.lambda_max) >= 2
        for a, dinv, lam in zip(
            h.matrizen[1:-1], h.diagonalen_inv[1:], h.lambda_max[1:], strict=True
        ):
            d = np.sqrt(dinv)
            genau = float(np.linalg.eigvalsh(d[:, None] * a.toarray() * d[None, :]).max())
            # Lanczos naehert von unten, der Zuschlag hebt darueber; die Schranke ist hier nicht im
            # Spiel (sie gilt nur fuer die feinste Stufe, die Grobmatrizen sind keine Elementsummen
            # derselben K_0).
            assert lam != mg.elementschranke(struktur.elementmatrix)
            assert lam >= genau * 0.95
