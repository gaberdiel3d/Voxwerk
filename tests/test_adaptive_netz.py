# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Räumliches Größenfeld für den adaptiven Tetraeder-Nachweis."""

from __future__ import annotations

import numpy as np
import pytest
from adaptive_netz import (
    Groessenfeld,
    Netzgroessen,
    schreibe_gmsh_pos,
    zielkanten_aus_auslastung,
)


class TestZielkanten:
    def test_hoch_belastet_wird_fein_niedrig_belastet_grob(self):
        kanten = zielkanten_aus_auslastung(np.array([0.0, 0.5, 1.0]))
        assert kanten.tolist() == pytest.approx([3.0, 2.0, 1.0])

    def test_lastskalierung_aendert_die_zielkanten_nicht(self):
        roh = np.array([0.1, 0.4, 0.8, 1.2])
        assert zielkanten_aus_auslastung(roh) == pytest.approx(
            zielkanten_aus_auslastung(100.0 * roh)
        )

    def test_ausnahmen_beeinflussen_weder_bezug_noch_feld(self):
        roh = np.array([0.2, 0.5, 1.0])
        bewertbar = np.array([True, True, False])
        kanten = zielkanten_aus_auslastung(roh, bewertbar)
        assert kanten[0] == pytest.approx(2.4)
        assert kanten[1] == pytest.approx(1.0)
        assert kanten[2] == pytest.approx(3.0)

    def test_ohne_bewertbare_elemente_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Kein Element"):
            zielkanten_aus_auslastung(np.ones(3), np.zeros(3, dtype=bool))

    @pytest.mark.parametrize("werte", [[], [0.0, 0.0], [0.0, np.nan], [-1.0, 2.0]])
    def test_unbrauchbare_auslastung_wird_abgelehnt(self, werte):
        with pytest.raises(ValueError):
            zielkanten_aus_auslastung(np.asarray(werte))


class TestGroessenfeld:
    def test_an_den_proben_gelten_deren_kanten(self):
        feld = Groessenfeld(np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]]), np.array([1.0, 2.0]))
        assert feld.an(feld.punkte_mm) == pytest.approx(feld.kanten_mm)

    def test_weit_entfernt_ist_es_grob(self):
        feld = Groessenfeld(np.array([[0.0, 0.0, 0.0]]), np.array([1.0]))
        assert feld.an(np.array([[100.0, 0.0, 0.0]]))[0] == pytest.approx(3.0)

    def test_uebergang_waechst_allmaehlich(self):
        feld = Groessenfeld(np.array([[0.0, 0.0, 0.0]]), np.array([1.0]))
        x = np.linspace(0.0, 3.0, 7)
        kanten = feld.an(np.column_stack([x, np.zeros_like(x), np.zeros_like(x)]))
        assert np.all(np.diff(kanten) >= 0.0)
        assert kanten[0] == pytest.approx(1.0)
        assert kanten[-1] == pytest.approx(3.0)

    def test_das_feld_bleibt_ueberall_in_den_grenzen(self):
        rng = np.random.default_rng(2)
        feld = Groessenfeld(rng.normal(size=(20, 3)), rng.uniform(1.0, 3.0, 20))
        kanten = feld.an(rng.normal(size=(200, 3)))
        assert np.all((kanten >= 1.0) & (kanten <= 3.0))


class TestGmshPos:
    def test_schreibt_eine_probe_je_punkt(self, tmp_path):
        pfad = schreibe_gmsh_pos(
            tmp_path / "feld.pos",
            np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]),
            np.array([1.0, 2.5]),
        )
        text = pfad.read_text(encoding="ascii")
        assert text.startswith('View "background mesh" {')
        assert text.count("ST(") == 2
        assert "ST(1,2,3){1};" in text
        assert "ST(4,5,6){2.5};" in text
        assert text.endswith("};\n")


class TestKonfiguration:
    @pytest.mark.parametrize(
        "argumente",
        [
            {"min_kante_mm": 0.0},
            {"min_kante_mm": 3.0, "max_kante_mm": 1.0},
            {"uebergang_mm": 0.0},
            {"unterer_anteil": 0.8, "oberer_anteil": 0.2},
            {"nachbarn": 0},
        ],
    )
    def test_unbrauchbar(self, argumente):
        with pytest.raises(ValueError):
            Netzgroessen(**argumente)
