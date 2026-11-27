# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Gewölbte CAD-Flächen im Fenster: erkennen und als Auswahl anlegen (27.11.2026).

Bei STEP kennt das Programm jede CAD-Fläche einzeln. Eine Fläche, die weder eben noch Zylinder
noch Kegel ist, wird als **Flächenstück** angeboten: genau ihre Dreiecke. Eine leicht gewölbte
Fläche (Kugelkappe R = 200 mm, 1 mm Stich) galt bisher als Ebene, weil ihre Normalen nur wenig
streuen; ein Lager darauf hätte nur einen Streifen um die Mittelebene gefangen. Bei STEP gilt
eine Fläche deshalb nur noch als eben, wenn sie auf `EBEN_WOELBUNG_MM` genau eben ist.

Bei STL bleibt alles wie vorher: Dort wächst die Fläche über den Knickwinkel, und an einem
organischen Teil wäre das womöglich das ganze Bauteil.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

pytest.importorskip("OCP")
pytest.importorskip("trimesh")

from hilfen import schreibe_step_kuppel  # noqa: E402

from voxwerk.geometry_in.auswahl import Flaechenschale, Flaechenstueck  # noqa: E402
from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem  # noqa: E402
from voxwerk.geometry_in.laden import lade_geometrie  # noqa: E402
from voxwerk.ui.flaechen import (  # noqa: E402
    EBEN_WOELBUNG_MM,
    Flaechenstueckfund,
    finde_ebene,
    finde_flaechenstueck,
    finde_kegel,
    finde_zylinder,
    sammle_flaechenwissen,
)
from voxwerk.ui.klick import flaeche_aus_fund, wandung_aus_fund  # noqa: E402

RADIUS, STICH = 200.0, 1.0


@pytest.fixture(scope="module")
def kuppel(tmp_path_factory):
    """Netz, Wissen aus dem CAD und je Fläche ein Dreieck: die Kappe und die Oberseite."""
    pfad = schreibe_step_kuppel(tmp_path_factory.mktemp("kuppel") / "kuppel.step", RADIUS, STICH)
    g = lade_geometrie(pfad)
    p, d = np.asarray(g.netz.vertices), np.asarray(g.netz.faces)
    wissen = sammle_flaechenwissen(p, d, flaechennummer=g.flaechennummer, flaechenart=g.flaechenart)
    mitten = p[d].mean(axis=1)
    kappe = int(np.argmax(mitten[:, 2]))  # das höchste Dreieck liegt auf der Kappe
    oben = int(np.flatnonzero(np.abs(mitten[:, 2] - 10.0) < 1e-9)[0])  # Oberseite mit Loch
    return p, d, wissen, kappe, oben


def _flaeche(punkte, dreiecke) -> float:
    e = punkte[dreiecke]
    return float(0.5 * np.linalg.norm(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]), axis=1).sum())


class TestErkennen:
    def test_die_kappe_ist_weder_zylinder_noch_kegel_noch_ebene(self, kuppel):
        p, d, wissen, kappe, _oben = kuppel
        for suche in (finde_zylinder, finde_kegel, finde_ebene):
            with pytest.raises(ValueError):
                suche(p, d, kappe, wissen=wissen)

    def test_die_ebene_probe_haette_die_kappe_frueher_durchgelassen(self, kuppel):
        """Sie ist so flach, dass die Streuung der Normalen unter der alten Grenze bleibt.

        Das Wissen ohne CAD-Herkunft (Knickwinkel, wie bei STL) nimmt sie deshalb weiter als Ebene
        -- dort ändert sich nichts.
        """
        p, d, wissen, kappe, _oben = kuppel
        stl_wissen = sammle_flaechenwissen(p, d)
        fund = finde_ebene(p, d, kappe, wissen=stl_wissen)
        assert fund.abweichung_mm > 0.5

    def test_die_oberseite_bleibt_eine_ebene(self, kuppel):
        p, d, wissen, _kappe, oben = kuppel
        fund = finde_ebene(p, d, oben, wissen=wissen)
        assert fund.abweichung_mm <= EBEN_WOELBUNG_MM

    def test_die_kappe_wird_ein_flaechenstueck(self, kuppel):
        p, d, wissen, kappe, _oben = kuppel
        fund = finde_flaechenstueck(p, d, kappe, wissen=wissen)
        assert isinstance(fund, Flaechenstueckfund)
        assert len(fund.dreiecke) == len(wissen.flaeche_um(kappe))
        # Kugelkappe: 2 pi R h; die groben Facetten liegen innen, die Fläche ist 1,1 % kleiner.
        assert fund.flaeche_mm2 == pytest.approx(2.0 * math.pi * RADIUS * STICH, rel=0.02)
        assert _flaeche(fund.punkte_mm, fund.dreiecke) == pytest.approx(fund.flaeche_mm2)
        assert fund.normale @ [0.0, 0.0, 1.0] > 0.999
        assert fund.stich_mm == pytest.approx(STICH, abs=0.05)
        assert "gewölbte Fläche" in str(fund)

    def test_ohne_cad_flaechen_gibt_es_kein_flaechenstueck(self, kuppel):
        p, d, _wissen, kappe, _oben = kuppel
        with pytest.raises(ValueError, match="STEP"):
            finde_flaechenstueck(p, d, kappe, wissen=sammle_flaechenwissen(p, d))


class TestAlsAuswahl:
    @staticmethod
    def _system():
        """Gekippt: Bettnormale +y. Eine vergessene Umrechnung fiele hier auf."""
        return Druckkoordinatensystem.aus_bettflaeche(
            np.zeros(3), np.array([0.0, 1.0, 0.0]), "gekippt"
        )

    def test_lager_oder_kraft_ist_das_flaechenstueck_im_cad_system(self, kuppel):
        p, d, wissen, kappe, _oben = kuppel
        system = self._system()
        fund = finde_flaechenstueck(system.punkt_hin(p), d, kappe, wissen=wissen)
        angabe = flaeche_aus_fund(system, fund)
        assert angabe.art == "flaechenstueck"
        # im CAD-System liegen die Eckpunkte wieder auf der Kappe
        cad = np.asarray(angabe.werte["eckpunkte_mm"])
        assert cad[:, 2].max() == pytest.approx(10.0 + STICH, abs=1e-6)
        assert cad[:, 2].min() == pytest.approx(10.0, abs=1e-6)
        # und zurück im Druck-System ist es das Stück mit Normale nach außen
        stueck = angabe.erzeuge("s", system.drehmatrix, system.punkt_hin(np.zeros(3)))
        assert isinstance(stueck, Flaechenstueck)
        scheitel = system.punkt_hin(np.array([25.0, 25.0, 10.0 + STICH]))
        assert stueck.abstand(scheitel[None, :])[0] < 1e-3
        oben = system.richtung_hin(np.array([0.0, 0.0, 1.0]))
        assert stueck.normale_bei(scheitel[None, :])[0] @ oben > 0.99  # grobe Facette am Pol

    def test_geschuetzt_ist_die_schale_darunter(self, kuppel):
        p, d, wissen, kappe, _oben = kuppel
        system = self._system()
        fund = finde_flaechenstueck(system.punkt_hin(p), d, kappe, wissen=wissen)
        angabe = wandung_aus_fund(system, fund, wandstaerke_mm=1.5)
        assert angabe.art == "flaechenschale"
        assert angabe.werte["dicke_mm"] == 1.5
        schale = angabe.erzeuge("z", system.drehmatrix, system.punkt_hin(np.zeros(3)))
        assert isinstance(schale, Flaechenschale)
        unter = system.punkt_hin(np.array([[25.0, 25.0, 10.0 + STICH - 1.0]]))
        ueber = system.punkt_hin(np.array([[25.0, 25.0, 10.0 + STICH + 0.5]]))
        tief = system.punkt_hin(np.array([[25.0, 25.0, 10.0 + STICH - 2.0]]))
        assert schale.enthaelt(unter)[0]
        assert not schale.enthaelt(ueber)[0]
        assert not schale.enthaelt(tief)[0]

    def test_eine_schale_ohne_dicke_wird_abgelehnt(self, kuppel):
        p, d, wissen, kappe, _oben = kuppel
        fund = finde_flaechenstueck(p, d, kappe, wissen=wissen)
        with pytest.raises(ValueError, match="größer als null"):
            wandung_aus_fund(self._system(), fund, wandstaerke_mm=0.0)


def test_mit_der_cad_art_wird_die_kappe_kein_flacher_kegel(kuppel):
    """Geometrisch passte ein Kegel mit 173 Grad Öffnung auf 0,03 mm; die CAD-Art sagt: Kugel."""
    p, d, wissen, kappe, _oben = kuppel
    assert wissen.arten is not None
    with pytest.raises(ValueError, match="kugel"):
        finde_kegel(p, d, kappe, wissen=wissen)
