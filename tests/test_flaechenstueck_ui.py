# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Flächenstück und Flächenschale in Liste, Bearbeiten und Umriss (27.11.2026).

Ohne Qt: was die Liste über die Auswahl sagt, wie der Offset (die Dicke der Schale) zurückgelesen
und geändert wird und welche Linien der Umriss zeichnet.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("trimesh")

from voxwerk.config.lesen import AuswahlAngabe  # noqa: E402
from voxwerk.geometry_in.auswahl import Flaechenschale, Flaechenstueck  # noqa: E402
from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem  # noqa: E402
from voxwerk.ui import lasten  # noqa: E402
from voxwerk.ui.bearbeiten import zonenmass  # noqa: E402
from voxwerk.ui.klick import SEITEN  # noqa: E402
from voxwerk.ui.zonenumriss import umriss_linien  # noqa: E402

# Ein Quadrat 10 x 10 mm in der Ebene z = 0 aus vier Dreiecken um die Mitte, Normale +z.
ECKEN = np.array([[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0], [5, 5, 0.5]], dtype=float)
DREIECKE = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])


def _stueck_angabe() -> AuswahlAngabe:
    return AuswahlAngabe(art="flaechenstueck", werte={"eckpunkte_mm": ECKEN, "dreiecke": DREIECKE})


def _schale_angabe(dicke: float = 1.5) -> AuswahlAngabe:
    return AuswahlAngabe(
        art="flaechenschale",
        werte={"eckpunkte_mm": ECKEN, "dreiecke": DREIECKE, "dicke_mm": dicke},
    )


class TestListe:
    def test_das_flaechenstueck_nennt_flaeche_und_dreiecke(self):
        text = lasten.beschreibe_auswahl(_stueck_angabe())
        assert text.startswith("gewölbte Fläche")
        assert "4 Dreiecke" in text
        assert "mm²" in text

    def test_die_schale_nennt_ihre_dicke(self):
        text = lasten.beschreibe_auswahl(_schale_angabe(1.5))
        assert "Schale 1,50 mm" in text

    def test_der_offset_ist_die_dicke(self):
        assert lasten.offset_von(_schale_angabe(1.5)) == 1.5
        neu = lasten.mit_offset(_schale_angabe(1.5), 2.5)
        assert neu.werte["dicke_mm"] == 2.5
        assert np.array_equal(neu.werte["eckpunkte_mm"], ECKEN)

    def test_das_flaechenstueck_hat_keinen_offset(self):
        assert lasten.offset_von(_stueck_angabe()) is None

    def test_die_bedeutung_des_offsets_steht_da(self):
        assert "flaechenschale" in lasten.OFFSET_BEDEUTUNG


def test_beim_bearbeiten_wird_die_dicke_zurueckgelesen():
    system = Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "p")
    offset, seite = zonenmass(system, _schale_angabe(1.5), (5.0, 5.0, 0.5), (0.0, 0.0, 1.0))
    assert offset == 1.5
    assert seite == SEITEN[1]  # ins Bauteil


class TestUmriss:
    def test_das_flaechenstueck_zeigt_seinen_rand(self):
        stueck = Flaechenstueck(name="s", eckpunkte_mm=ECKEN, dreiecke=DREIECKE)
        punkte, linien = umriss_linien(stueck)
        assert len(linien) == 4  # die vier Randkanten, nicht die inneren zur Mitte
        rand = punkte[linien].reshape(-1, 3)
        assert np.allclose(rand[:, 2], 0.0)

    def test_die_schale_zeigt_den_rand_oben_und_um_die_dicke_darunter(self):
        schale = Flaechenschale(name="z", eckpunkte_mm=ECKEN, dreiecke=DREIECKE, dicke_mm=1.5)
        punkte, linien = umriss_linien(schale)
        z = punkte[linien].reshape(-1, 3)[:, 2]
        assert np.isclose(z.max(), 0.0)
        assert z.min() < -1.0  # ins Material, gegen die Normale
        assert len(linien) >= 8


class TestImFenster:
    def test_die_schale_wird_gezeichnet(self):
        pv = pytest.importorskip("pyvista")
        pytest.importorskip("PySide6")
        from types import SimpleNamespace

        from voxwerk.config.lesen import GeschuetztAngabe
        from voxwerk.ui.qt import szene

        konfiguration = SimpleNamespace(
            geschuetzt=[GeschuetztAngabe("s", _schale_angabe(1.5))], lager=[], kraefte=[], federn=[]
        )
        system = Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "p")
        ansicht = pv.Plotter(off_screen=True)
        try:
            assert szene._zeichne_zonen(ansicht, system, konfiguration) == 1
            assert "zone_0" in ansicht.actors
            z = np.asarray(ansicht.actors["zone_0"].mapper.dataset.points)[:, 2]
            assert z.max() < 0.0  # die Unterseite der Schale, im Material
        finally:
            ansicht.close()

    @pytest.mark.parametrize("laenge, text", [("mm", "100,5 mm²"), ("in", "0,2 in²")])
    def test_der_dialog_beschreibt_die_gewoelbte_flaeche(self, laenge, text):
        pytest.importorskip("PySide6")
        from voxwerk.ui import einheiten as eh
        from voxwerk.ui.flaechen import Flaechenstueckfund
        from voxwerk.ui.qt.markierdialog import beschreibe

        fund = Flaechenstueckfund(punkte_mm=ECKEN, dreiecke=DREIECKE)
        satz = beschreibe(fund, eh.Einheitenwahl(laenge=laenge))
        assert "gewölbte Fläche" in satz
        assert text in satz
        assert "Stich" in satz
