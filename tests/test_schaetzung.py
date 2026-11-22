# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schätzung fehlender Werte ohne Materialklasse (Fasertypen und eigene Werkstoffe).

Nutzer, 11.11.2026: Ein reiner Fasertyp taugt nicht als Klasse, weil GF und CF verschieden sind
und die Matrix wechselt (Nylon, PET, PETG ...). Die Schätzung hängt deshalb nur an den
Datenblattwerten E1, E3, Xt, Zt.

Quellen (gelesen, `docs/materialwerte_recherche.md`, Nachtrag 7):
- Querkontraktion nach E: DuPont Zytel/Minlon Design Information (0,40 unter 1500 MPa, 0,35 bis
  10000 MPa).
- Schubmodul: Huber-Näherung für orthotrope Platten, Scapin et al. 2021, Gl. 3 (PMC8399301).
- Schub S = 0,5 Zt: Ticona "Designing with Plastic" (halbe Zugfestigkeit, Tresca).
- Druck gleich Zug: Annahme, bei Fasern nicht als konservativ belegt.
"""

from __future__ import annotations

import math

import pytest

from voxwerk.material.klassen import NICHT_IM_DATENBLATT
from voxwerk.material.schaetzung import (
    g13_huber,
    poisson_aus_modul,
    schaetze_fehlende,
    schaetzung_herkunft,
)


class TestPoissonAusDemModul:
    @pytest.mark.parametrize(
        "E, nu", [(500.0, 0.40), (1499.0, 0.40), (1500.0, 0.35), (10000.0, 0.35)]
    )
    def test_die_stufen_des_dupont_handbuchs(self, E: float, nu: float):
        assert poisson_aus_modul(E) == pytest.approx(nu)

    def test_ueber_zehntausend_deckt_die_quelle_nichts_ab(self):
        """Keine stille Annahme: Die Meldung nennt die Grenze."""
        with pytest.raises(ValueError, match="10000"):
            poisson_aus_modul(12000.0)

    @pytest.mark.parametrize("E", [0.0, -5.0])
    def test_ein_unbrauchbares_modul_wird_gemeldet(self, E: float):
        with pytest.raises(ValueError, match="positiv"):
            poisson_aus_modul(E)


class TestHuberFuerG13:
    def test_im_isotropen_fall_die_bekannte_formel(self):
        E, nu = 3000.0, 0.35
        assert g13_huber(E, E, nu) == pytest.approx(E / (2.0 * (1.0 + nu)))

    def test_gleicht_der_zahl_im_original(self):
        """Scapin et al. 2021, Nylforce Carbon: Exx = 2215, Ezz = 1200, Gzx = 630 MPa (Tab. 6).

        nu13 (Kontraktion in z bei Zug in x) = 0,22 * 2215 / 1200, aus der Gegenseitigkeit mit dem
        Wert 0,22 der Tabelle."""
        nu13 = 0.22 * 2215.0 / 1200.0
        assert g13_huber(2215.0, 1200.0, nu13) == pytest.approx(630.0, rel=0.01)

    def test_liegt_ueber_der_isotropen_schaetzung_aus_e3(self):
        """E3 / (2 (1 + nu)) ignoriert die steifere Ebene; Huber nimmt das geometrische Mittel."""
        assert g13_huber(2215.0, 1200.0, 0.406) > 1200.0 / (2.0 * 1.406)

    def test_ist_die_formel_der_quelle(self):
        E1, E3, nu13 = 5000.0, 2500.0, 0.35
        nu31 = nu13 * E3 / E1
        erwartet = math.sqrt(E1 * E3) / (2.0 * (1.0 + math.sqrt(nu13 * nu31)))
        assert g13_huber(E1, E3, nu13) == pytest.approx(erwartet)

    @pytest.mark.parametrize(
        "args", [(0.0, 1000.0, 0.3), (1000.0, -1.0, 0.3), (1000.0, 1000.0, -0.1)]
    )
    def test_unbrauchbare_eingaben_werden_gemeldet(self, args):
        with pytest.raises(ValueError):
            g13_huber(*args)


class TestDieSchaetzung:
    def test_sie_liefert_genau_die_fehlenden_sechs(self):
        werte = schaetze_fehlende(E1_MPa=5481.0, E3_MPa=3569.0, Xt_MPa=65.9, Zt_MPa=27.9)
        assert set(werte) == set(NICHT_IM_DATENBLATT)

    def test_die_werte_folgen_den_quellen(self):
        werte = schaetze_fehlende(E1_MPa=5481.0, E3_MPa=3569.0, Xt_MPa=65.9, Zt_MPa=27.9)
        assert werte["nu12"] == pytest.approx(0.35)
        assert werte["nu13"] == pytest.approx(0.35)
        assert werte["G13_MPa"] == pytest.approx(g13_huber(5481.0, 3569.0, 0.35))
        assert werte["Xc_MPa"] == pytest.approx(65.9)
        assert werte["Zc_MPa"] == pytest.approx(27.9)
        assert werte["S_MPa"] == pytest.approx(0.5 * 27.9)

    def test_sie_haengt_nur_an_den_vier_datenblattwerten(self):
        """Keine Klasse: Glas und Carbon, Nylon und PET bekommen dieselbe Regel."""
        a = schaetze_fehlende(E1_MPa=3000.0, E3_MPa=2000.0, Xt_MPa=50.0, Zt_MPa=30.0)
        b = schaetze_fehlende(E1_MPa=3000.0, E3_MPa=2000.0, Xt_MPa=50.0, Zt_MPa=30.0)
        assert a == b

    @pytest.mark.parametrize("fehlt", ["E1_MPa", "E3_MPa", "Xt_MPa", "Zt_MPa"])
    def test_fehlt_ein_datenblattwert_wird_es_gemeldet(self, fehlt: str):
        eingaben = {"E1_MPa": 3000.0, "E3_MPa": 2000.0, "Xt_MPa": 50.0, "Zt_MPa": 30.0}
        eingaben[fehlt] = None
        with pytest.raises(ValueError, match=fehlt):
            schaetze_fehlende(**eingaben)

    def test_ein_modul_ueber_der_quellengrenze_wird_gemeldet(self):
        with pytest.raises(ValueError, match="10000"):
            schaetze_fehlende(E1_MPa=15000.0, E3_MPa=6000.0, Xt_MPa=200.0, Zt_MPa=40.0)


class TestDieHerkunft:
    def test_sie_sagt_dass_es_annahmen_sind(self):
        text = schaetzung_herkunft("dem Datenblatt")
        assert "Annahme" in text
        assert "dem Datenblatt" in text

    def test_sie_nennt_die_quellen_und_die_grenze_des_ergebnisses(self):
        text = schaetzung_herkunft("dem Datenblatt")
        assert "Huber" in text and "DuPont" in text and "Ticona" in text
        assert "kein messtechnisch abgesicherter Festigkeitsnachweis" in text

    def test_sie_nennt_xc_gleich_xt_nicht_konservativ(self):
        assert "nicht als konservativ" in schaetzung_herkunft("dem Datenblatt")
