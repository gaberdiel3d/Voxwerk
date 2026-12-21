# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Rechnung hinter den Drehringen im Bild (Nutzer, 20. und 21.12.2026).

Qt-frei: Winkel in der Ringebene, Strahl gegen Ebene, Einrasten, die Ringe um eine Offset-Zone und
um einen Kraftpfeil -- und dass der Drehsinn der Ringe derselbe ist wie der von `mit_drehung`, auch
wenn das Bild im gedrehten Druckkoordinatensystem steht.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from voxwerk.config.lesen import AuswahlAngabe
from voxwerk.ui import drehgriff as dg
from voxwerk.ui.lasten import drehung_von, mit_drehung

X, Y, Z = np.eye(3)


def _ring(radius: float = 5.0, start: float = 0.0) -> dg.Ring:
    return dg.Ring(np.array([1.0, 1.0, 1.0]), Z, X, radius, start)


class TestWinkelInDerEbene:
    def test_rechtsdrehend_um_die_normale(self) -> None:
        assert dg.ebenenwinkel(np.zeros(3), Z, X, X) == pytest.approx(0.0)
        assert dg.ebenenwinkel(np.zeros(3), Z, X, Y) == pytest.approx(90.0)
        assert dg.ebenenwinkel(np.zeros(3), Z, X, -Y) == pytest.approx(-90.0)
        assert dg.ebenenwinkel(np.zeros(3), -Z, X, Y) == pytest.approx(-90.0)

    def test_der_abstand_zur_ebene_zaehlt_nicht(self) -> None:
        mitte = np.array([5.0, 5.0, 5.0])
        assert dg.ebenenwinkel(mitte, Z, X, mitte + Y + 3.0 * Z) == pytest.approx(90.0)

    def test_im_mittelpunkt_gibt_es_keinen_winkel(self) -> None:
        assert dg.ebenenwinkel(np.zeros(3), Z, X, 2.0 * Z) is None

    @pytest.mark.parametrize(
        ("vorher", "jetzt", "schritt"),
        [(170.0, -170.0, 20.0), (-170.0, 170.0, -20.0), (10.0, 40.0, 30.0), (0.0, 180.0, 180.0)],
    )
    def test_der_kleinste_schritt_ueber_die_naht(self, vorher, jetzt, schritt) -> None:
        assert dg.winkelschritt(vorher, jetzt) == pytest.approx(schritt)


class TestEinrasten:
    def test_ohne_raster_bleibt_der_zug(self) -> None:
        assert dg.eingerastet(12.0, 20.0, None) == pytest.approx(20.0)

    @pytest.mark.parametrize(
        ("start", "zug", "ganz"), [(0.0, 7.0, 0.0), (0.0, 8.0, 15.0), (3.0, 20.0, 30.0)]
    )
    def test_mit_raster_rastet_der_ganze_winkel_ein(self, start, zug, ganz) -> None:
        assert start + dg.eingerastet(start, zug, dg.RASTER_GRAD) == pytest.approx(ganz)

    def test_das_raster_ist_15_grad(self) -> None:
        assert dg.RASTER_GRAD == 15.0

    @pytest.mark.parametrize(
        ("grad", "erwartet"), [(100.0, -80.0), (-100.0, 80.0), (90.0, 90.0), (-90.0, 90.0)]
    )
    def test_im_halbkreis_wie_drehung_von(self, grad, erwartet) -> None:
        assert dg.halbkreis(grad) == pytest.approx(erwartet)


class TestStrahl:
    def test_schnitt_mit_der_ebene(self) -> None:
        punkt = dg.schnitt_mit_ebene(np.array([1.0, 2.0, 10.0]), -Z, np.zeros(3), Z)
        np.testing.assert_allclose(punkt, [1.0, 2.0, 0.0])

    def test_parallel_zur_ebene_kein_schnitt(self) -> None:
        assert dg.schnitt_mit_ebene(np.array([0.0, 0.0, 1.0]), X, np.zeros(3), Z) is None

    def test_abstand_zum_linienzug(self) -> None:
        zug = np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0]])
        assert dg.abstand_zum_linienzug([5.0, 3.0], zug) == pytest.approx(3.0)
        assert dg.abstand_zum_linienzug([13.0, 14.0], zug) == pytest.approx(5.0)


class TestZonenring:
    def test_er_umschliesst_den_quader_in_seiner_ebene(self) -> None:
        ring = dg.ring_um_quader(np.zeros(3), np.eye(3), np.array([3.0, 4.0, 1.0]), 10.0)
        assert ring.radius > 5.0  # größer als die halbe Diagonale in der Ebene
        assert ring.start_grad == 10.0

    def test_der_griff_liegt_auf_dem_ring_in_kantenrichtung(self) -> None:
        r = _ring()
        np.testing.assert_allclose(dg.ringpunkt(r, 0.0), [6.0, 1.0, 1.0])
        np.testing.assert_allclose(dg.ringpunkt(r, 90.0), [1.0, 6.0, 1.0], atol=1e-12)


class TestKraftringe:
    """Drei Ringe um den Angriffspunkt, jeder mit eigenem Winkel."""

    ANKER = np.array([2.0, 3.0, 4.0])

    def _ringe(self, richtung, winkel=(0.0, 0.0, 0.0), achsen=None) -> list[dg.Ring]:
        achsen = np.eye(3) if achsen is None else achsen
        return dg.kraftringe(self.ANKER, -np.asarray(richtung, float), winkel, achsen, 10.0)

    @pytest.mark.parametrize("richtung", [X, Y, -Y, -Z, np.ones(3) / math.sqrt(3.0)])
    def test_es_gibt_immer_alle_drei_und_die_griffe_liegen_auseinander(self, richtung) -> None:
        griffe = [dg.ringpunkt(r, 0.0) for r in self._ringe(richtung)]
        assert len(griffe) == 3
        for i, j in ((0, 1), (0, 2), (1, 2)):
            assert np.linalg.norm(griffe[i] - griffe[j]) > 5.0

    @pytest.mark.parametrize("achse", [0, 1, 2])
    def test_am_ring_drehen_ist_der_eigene_winkel_plus_zug(self, achse) -> None:
        """Was man zieht (Drehung um die gezeigte Achse), ist genau die Änderung des Winkels."""
        winkel = [20.0, -35.0, 50.0]
        bezug = np.array([0.3, -0.9, 0.2]) / np.linalg.norm([0.3, -0.9, 0.2])
        im_bild = dg.drehmatrix([1.0, 2.0, 3.0], 40.0).T  # CAD-Achsen im Bild, als Zeilen
        ring = self._ringe(bezug, winkel, im_bild)[achse]
        gezogen = dg.drehe(dg.kraftrichtung(bezug, winkel) @ im_bild, ring.normale, 25.0)
        winkel[achse] += 25.0
        np.testing.assert_allclose(gezogen, dg.kraftrichtung(bezug, winkel) @ im_bild, atol=1e-9)

    def test_der_griff_bleibt_wo_er_hingezogen_wurde(self) -> None:
        vorher, nachher = self._ringe(-Y)[2], self._ringe(-Y, (0.0, 0.0, 30.0))[2]
        np.testing.assert_allclose(dg.ringpunkt(nachher, 0.0), dg.ringpunkt(vorher, 30.0))
        assert nachher.start_grad == 30.0


class TestKraftwinkel:
    """Ringwinkel aus einer Richtung (getippte Fx, Fy, Fz oder aus der Datei)."""

    def test_sie_treffen_die_richtung(self) -> None:
        zufall = np.random.default_rng(7)
        paare = zufall.normal(size=(400, 2, 3))
        paare /= np.linalg.norm(paare, axis=2, keepdims=True)
        achsparallel = [(a, b) for a in (X, Y, Z, -X, -Y, -Z) for b in (X, Y, Z, -X, -Y, -Z)]
        for bezug, ziel in [*paare, *achsparallel, *((a, p[0]) for p in paare for a in (X, Y, Z))]:
            winkel = dg.kraftwinkel(bezug, ziel)
            np.testing.assert_allclose(dg.kraftrichtung(bezug, winkel), ziel, atol=1e-6)

    @pytest.mark.parametrize("bezug", [X, -Y, -Z])
    @pytest.mark.parametrize("achse", [0, 1, 2])
    def test_ein_einzelner_winkel_kommt_genau_zurueck(self, bezug, achse) -> None:
        if abs(bezug[achse]) > 0.5:
            pytest.skip("um die eigene Achse ändert sich die Richtung nicht")
        winkel = [0.0, 0.0, 0.0]
        winkel[achse] = 30.0
        zurueck = dg.kraftwinkel(bezug, dg.kraftrichtung(bezug, winkel))
        np.testing.assert_allclose(zurueck, winkel, atol=1e-6)


def test_drehe_ist_rechtsdrehend() -> None:
    np.testing.assert_allclose(dg.drehe(X, Z, 90.0), Y, atol=1e-12)


@pytest.mark.parametrize("delta", [25.0, -40.0])
def test_derselbe_drehsinn_wie_mit_drehung(delta: float) -> None:
    """Der Ring misst im Bild (Druckkoordinaten), `mit_drehung` dreht im CAD."""
    r = dg.drehmatrix(X, 35.0)
    angabe = AuswahlAngabe(
        art="quader",
        werte={
            "mittelpunkt_mm": np.array([10.0, 0.0, 5.0]),
            "kanten_mm": np.array([12.0, 4.0, 3.0]),
            "achsen": np.eye(3),
        },
    )
    vorher = np.asarray(angabe.werte["achsen"]) @ r.T
    neu = mit_drehung(angabe, drehung_von(angabe) + delta)
    nachher = np.asarray(neu.werte["achsen"]) @ r.T
    gemessen = dg.ebenenwinkel(np.zeros(3), vorher[2], vorher[0], nachher[0])
    assert gemessen == pytest.approx(delta)
