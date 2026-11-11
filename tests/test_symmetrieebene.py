"""Hilfen zur Symmetrieebene: Mittelebene zwischen zwei Flächen, Mitte des Bauraums."""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.geometry_in.symmetrieebene import bauraummitte, mittelebene


class TestMittelebene:
    def test_zwei_parallele_flaechen(self):
        p, n = mittelebene((0, 0, 0), (1, 0, 0), (10, 5, 7), (1, 0, 0))
        assert np.allclose(p, [5, 0, 0]) and np.allclose(n, [1, 0, 0])

    def test_entgegengesetzte_normalen_wie_bei_einem_steg(self):
        p, n = mittelebene((2, 0, 0), (-1, 0, 0), (12, 3, 3), (1, 0, 0))
        assert p[0] == pytest.approx(7.0)
        assert abs(n[0]) == pytest.approx(1.0)

    def test_die_reihenfolge_aendert_die_lage_nicht(self):
        p1, _ = mittelebene((0, 0, 0), (0, 1, 0), (0, 8, 0), (0, 1, 0))
        p2, _ = mittelebene((0, 8, 0), (0, 1, 0), (0, 0, 0), (0, 1, 0))
        assert np.allclose(p1, p2)

    def test_schraege_flaeche_im_lot_gerechnet(self):
        n = np.array([1.0, 1.0, 0.0]) / np.sqrt(2)
        p, nn = mittelebene((0, 0, 0), n, 10 * n + np.array([0, 0, 4.0]), n)
        assert np.allclose(p, 5 * n)

    def test_nicht_parallel_wird_gemeldet(self):
        with pytest.raises(ValueError, match="nicht parallel"):
            mittelebene((0, 0, 0), (1, 0, 0), (10, 0, 0), (1, 0.2, 0))

    def test_dieselbe_ebene_wird_gemeldet(self):
        with pytest.raises(ValueError, match="derselben Ebene"):
            mittelebene((0, 0, 0), (1, 0, 0), (0, 5, 5), (-1, 0, 0))

    def test_normale_null(self):
        with pytest.raises(ValueError, match="Normale"):
            mittelebene((0, 0, 0), (0, 0, 0), (1, 0, 0), (1, 0, 0))


class TestBauraummitte:
    @pytest.mark.parametrize("achse", [0, 1, 2])
    def test_die_mitte_je_achse(self, achse):
        p, n = bauraummitte((0, 0, 0), (60, 20, 10), achse)
        assert np.allclose(p, [30, 10, 5])
        assert np.allclose(n, np.eye(3)[achse])

    def test_falsche_angaben(self):
        with pytest.raises(ValueError, match="Achse"):
            bauraummitte((0, 0, 0), (1, 1, 1), 3)
        with pytest.raises(ValueError, match="Maximum"):
            bauraummitte((0, 0, 0), (0, 1, 1), 0)


class TestSenkrechteEbene:
    def test_mitte_und_richtung(self):
        from strukturoptimierer.geometry_in.symmetrieebene import senkrechte_ebene

        p, n = senkrechte_ebene((0, 0, 0), (10, 0, 0))
        assert np.allclose(p, [5, 0, 0]) and np.allclose(n, [1, 0, 0])

    def test_schraege_linie(self):
        from strukturoptimierer.geometry_in.symmetrieebene import senkrechte_ebene

        p, n = senkrechte_ebene((1, 2, 3), (1, 2 + 6, 3 + 8))
        assert np.allclose(p, [1, 5, 7]) and np.allclose(n, [0, 0.6, 0.8])

    def test_aufeinander_liegende_punkte(self):
        from strukturoptimierer.geometry_in.symmetrieebene import senkrechte_ebene

        with pytest.raises(ValueError, match="aufeinander"):
            senkrechte_ebene((1, 1, 1), (1, 1, 1))


class TestEbeneDurchLinie:
    def test_nullgrad_enthaelt_die_linie_und_die_hochachse(self):
        from strukturoptimierer.geometry_in.symmetrieebene import ebene_durch_linie

        p, n = ebene_durch_linie((0, 0, 0), (10, 0, 0), 0.0)
        assert np.allclose(np.abs(n), [0, 1, 0])  # die Ebene y = 0 enthält x und z

    def test_neunzig_grad_steht_senkrecht_dazu(self):
        from strukturoptimierer.geometry_in.symmetrieebene import ebene_durch_linie

        _, n0 = ebene_durch_linie((0, 0, 0), (10, 0, 0), 0.0)
        _, n90 = ebene_durch_linie((0, 0, 0), (10, 0, 0), 90.0)
        assert abs(n0 @ n90) < 1e-12
        assert np.allclose(np.abs(n90), [0, 0, 1])

    @pytest.mark.parametrize("winkel", [0, 17, 45, 90, 133, 180, -30])
    def test_die_ebene_enthaelt_immer_beide_punkte(self, winkel):
        from strukturoptimierer.geometry_in.symmetrieebene import ebene_durch_linie

        a, b = np.array([1.0, 2.0, 3.0]), np.array([4.0, -1.0, 9.0])
        p, n = ebene_durch_linie(a, b, winkel)
        assert abs((a - p) @ n) < 1e-12 and abs((b - p) @ n) < 1e-12
        assert np.linalg.norm(n) == pytest.approx(1.0)

    def test_hundertachtzig_grad_ist_dieselbe_ebene(self):
        from strukturoptimierer.geometry_in.symmetrieebene import ebene_durch_linie

        _, n0 = ebene_durch_linie((0, 0, 0), (3, 4, 5), 20.0)
        _, n1 = ebene_durch_linie((0, 0, 0), (3, 4, 5), 200.0)
        assert np.allclose(n0, -n1)

    def test_drehung_ist_gleichmaessig(self):
        from strukturoptimierer.geometry_in.symmetrieebene import ebene_durch_linie

        _, n0 = ebene_durch_linie((0, 0, 0), (1, 2, 3), 0.0)
        _, n30 = ebene_durch_linie((0, 0, 0), (1, 2, 3), 30.0)
        assert n0 @ n30 == pytest.approx(np.cos(np.radians(30.0)))

    def test_linie_parallel_zum_bezug_nimmt_ersatz(self):
        from strukturoptimierer.geometry_in.symmetrieebene import ebene_durch_linie

        a, b = np.array([0.0, 0.0, 0.0]), np.array([0.0, 0.0, 7.0])
        p, n = ebene_durch_linie(a, b, 0.0)
        assert abs((b - p) @ n) < 1e-12 and np.linalg.norm(n) == pytest.approx(1.0)

    def test_aufeinander_liegende_punkte_und_ungueltiger_winkel(self):
        from strukturoptimierer.geometry_in.symmetrieebene import ebene_durch_linie

        with pytest.raises(ValueError, match="aufeinander"):
            ebene_durch_linie((1, 1, 1), (1, 1, 1))
        with pytest.raises(ValueError, match="Drehwinkel"):
            ebene_durch_linie((0, 0, 0), (1, 0, 0), float("nan"))
