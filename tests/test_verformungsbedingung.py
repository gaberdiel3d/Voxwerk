# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Verformungsgrenze als Bedingung (`optimize/verformung.py`, 23.12.2026)."""

from __future__ import annotations

import numpy as np
import pytest
from test_volumenlast_dichte import E_MIN, P, _aufbau

from voxwerk.core import Lastfall
from voxwerk.fem.operator import simp_skalierung
from voxwerk.optimize.verformung import (
    Verformungsbedingung,
    lastknoten,
    verformung_und_ableitung,
)


def _loese(op, v, fest, rho):
    s = simp_skalierung(rho, e_min=E_MIN, strafexponent=P)
    loeser = op.faktorisieren(op.matrix_zum_loesen(s, "direkt"), "direkt", skalierung=s)
    return loeser, loeser.solve(fest + v @ rho)


def _knoten(fest):
    return np.flatnonzero(np.any(fest.reshape(-1, 3) != 0.0, axis=1))


class TestWert:
    def test_die_normierung_laeuft_auf_das_maximum_zu(self):
        u = np.random.default_rng(3).normal(size=60)
        b = Verformungsbedingung(np.arange(20), 0.5)
        for _ in range(60):
            wert, _ = b.auswerten(u)
        hoechste = np.linalg.norm(u.reshape(-1, 3), axis=1).max()
        assert wert.hoechste_mm == pytest.approx(hoechste)
        assert wert.wert == pytest.approx(hoechste / 0.5, rel=1e-12)

    def test_nur_die_genannten_knoten_zaehlen(self):
        u = np.zeros(30)
        u[0] = 9.0  # Knoten 0 zählt nicht
        u[3 * 4 + 1] = -0.2
        wert, d_u = Verformungsbedingung(np.array([4, 5]), 1.0).auswerten(u)
        assert wert.hoechste_mm == pytest.approx(0.2)
        assert np.flatnonzero(d_u).tolist() == [13]

    def test_ohne_verschiebung_ist_nichts_verletzt(self):
        wert, d_u = Verformungsbedingung(np.arange(3), 1.0).auswerten(np.zeros(9))
        assert wert.wert == 0.0
        assert not np.any(d_u)

    @pytest.mark.parametrize("grenze", [0.0, -1.0, float("nan")])
    def test_unbrauchbare_grenze(self, grenze):
        with pytest.raises(ValueError, match="Verformungsgrenze"):
            Verformungsbedingung(np.arange(3), grenze)


class TestLastknoten:
    def test_volumenlasten_zaehlen_nicht(self):
        g, _, v, fest, _ = _aufbau()
        faelle = [Lastfall(1, fest + v @ np.ones(g.nel), einleitung_N=fest, volumenlast=v)]
        assert np.array_equal(lastknoten(faelle), _knoten(fest))

    def test_nur_volumenlasten_ist_ein_fehler(self):
        g, _, v, fest, _ = _aufbau()
        fall = Lastfall(1, v @ np.ones(g.nel), einleitung_N=np.zeros_like(fest), volumenlast=v)
        with pytest.raises(ValueError, match="keine"):
            lastknoten([fall])


class TestAbleitung:
    @pytest.mark.parametrize("mit_volumenlast", [False, True])
    def test_differenzenquotient(self, mit_volumenlast):
        _, op, v, fest, rho = _aufbau()
        if not mit_volumenlast:
            v = v * 0.0
        b = Verformungsbedingung(_knoten(fest), 0.1)

        def werte(dichte, nachfuehren=False):
            loeser, u = _loese(op, v, fest, dichte)
            w, d = verformung_und_ableitung(
                op,
                dichte,
                [b],
                loeser,
                [u],
                e_min=E_MIN,
                strafexponent=P,
                nachfuehren=nachfuehren,
                volumen=[v],
            )
            return w[0].wert, d[0]

        werte(rho, nachfuehren=True)
        _, ableitung = werte(rho)
        richtung = np.random.default_rng(8).normal(size=rho.size)
        eps = 1e-5
        quotient = (werte(rho + eps * richtung)[0] - werte(rho - eps * richtung)[0]) / (2 * eps)
        assert quotient == pytest.approx(float(ableitung @ richtung), rel=1e-6)

    def test_das_vielfache_einer_last_spart_die_loesung(self):
        _, op, v, fest, rho = _aufbau()
        loeser, u = _loese(op, v * 0.0, fest, rho)

        def rechne(vielfache):
            bed = [Verformungsbedingung(_knoten(fest), 0.1) for _ in range(2)]
            return verformung_und_ableitung(
                op, rho, bed, loeser, [u, -0.5 * u], vielfache=vielfache, e_min=E_MIN
            )

        w_voll, d_voll = rechne(None)
        w_kurz, d_kurz = rechne([None, (0, -0.5)])
        assert w_kurz[1].wert == pytest.approx(w_voll[1].wert, rel=1e-12)
        assert w_kurz[1].hoechste_mm == pytest.approx(w_voll[1].hoechste_mm, rel=1e-12)
        assert np.allclose(d_kurz[1], d_voll[1], rtol=1e-9)
