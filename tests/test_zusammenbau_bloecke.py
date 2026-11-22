# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Blockweiser Zusammenbau der Matrix (17.11.2026, Testliste S1 der Beschleunigungsliste).

Der Zusammenbau legte alle `nel · 576` Elementeinträge auf einmal an (bei 318.087 Elementen 1,47 GB
Zwischenfeld). Jetzt gehen die Elemente in Blöcken ein, in **derselben Reihenfolge**: Jede Summe im
Datenfeld bekommt ihre Beiträge in derselben Folge, das Ergebnis bleibt **bitgleich**.
"""

from __future__ import annotations

import tracemalloc

import numpy as np
import pytest

import voxwerk.fem.zusammenbau as zusammenbau
from voxwerk.core import Gitter
from voxwerk.fem.operator import FEOperator
from voxwerk.material import OrthotropeKennwerte, steifigkeit

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)


def _operator(nx: int = 9, ny: int = 7, nz: int = 5) -> FEOperator:
    gitter = Gitter(nx, ny, nz, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    lager = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    return FEOperator(gitter, steifigkeit(PLA), lager)


def _alt(op: FEOperator, skalierung: np.ndarray):
    """Die Fassung vor der Änderung: alle Einträge auf einmal."""
    zb = op._mit_lagern
    werte = (zb._ke_flach[None, :] * skalierung[:, None]).ravel()
    daten = np.zeros(zb.muster.indices.size, dtype=np.float64)
    np.add.at(daten, zb.muster.datamap, werte)
    if zb.muster.bcadd is not None:
        daten[zb.muster.bcadd] = zb.bcdiagval
    return daten


class TestBlockweise:
    @pytest.mark.parametrize("block", [1, 7, 64, 100000])
    def test_bitgleich_zur_fassung_auf_einmal(self, block, monkeypatch):
        monkeypatch.setattr(zusammenbau, "ZUSAMMENBAU_BLOCK", block)
        op = _operator()
        rng = np.random.default_rng(3)
        for skal in (
            rng.uniform(1e-9, 1.0, op.nel),
            np.ones(op.nel),
            rng.uniform(0.0, 1.0, op.nel),
        ):
            neu = op.zusammenbauen(skal)
            assert np.array_equal(neu.data, _alt(op, skal))

    def test_ohne_lager_ebenso(self, monkeypatch):
        monkeypatch.setattr(zusammenbau, "ZUSAMMENBAU_BLOCK", 11)
        op = _operator()
        skal = np.random.default_rng(4).uniform(1e-9, 1.0, op.nel)
        a = op.zusammenbauen_ohne_lager(skal)
        monkeypatch.setattr(zusammenbau, "ZUSAMMENBAU_BLOCK", 10**9)
        b = op.zusammenbauen_ohne_lager(skal)
        assert np.array_equal(a.data, b.data)

    def test_die_spitze_sinkt_mit_kleineren_bloecken(self, monkeypatch):
        op = _operator(16, 12, 10)
        skal = np.random.default_rng(5).uniform(1e-9, 1.0, op.nel)
        spitzen = {}
        for name, block in (("alles", 10**9), ("bloecke", 256)):
            monkeypatch.setattr(zusammenbau, "ZUSAMMENBAU_BLOCK", block)
            op.zusammenbauen(skal)  # warm
            tracemalloc.start()
            op.zusammenbauen(skal)
            spitzen[name] = tracemalloc.get_traced_memory()[1]
            tracemalloc.stop()
        zwischenfeld = op.nel * 576 * 8
        # Mit allen Elementen auf einmal liegt das Zwischenfeld in der Spitze, blockweise nicht.
        assert spitzen["alles"] - spitzen["bloecke"] > 0.6 * zwischenfeld

    def test_ein_unsinniger_block_wird_gemeldet(self, monkeypatch):
        monkeypatch.setattr(zusammenbau, "ZUSAMMENBAU_BLOCK", 0)
        op = _operator()
        with pytest.raises(ValueError, match="Block"):
            op.zusammenbauen(np.ones(op.nel))
