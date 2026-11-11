"""Datenblatt-Modus im Material-Dialog (Datenschicht, ohne Qt).

Normaler Modus: Der Nutzer gibt Dichte, E1, E3, Xt, Zt (und optional die weiteren Datenblattwerte)
ein; nu12, nu13, G13, Xc, Zc, S und die Streuungen sind **angenommen** und folgen aus diesen
Werten. Experten-Modus: Die sechs Werte und die Streuungen sind Eingaben; was der Nutzer ändert,
ist gegeben, was er nicht ändert, bleibt, wie es war (angenommen oder gegeben).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from strukturoptimierer.config.lesen import mitgelieferte_profile
from strukturoptimierer.config.material import lies_profil
from strukturoptimierer.material.klassen import NICHT_IM_DATENBLATT
from strukturoptimierer.material.schaetzung import STREUUNG, g13_huber
from strukturoptimierer.ui.materialwerte import (
    DATENBLATT_FELDER,
    EXPERTENFELDER,
    FELDER,
    datenblattwerte_aus_profil,
    profil_aus_werten,
    schaetzung_fuer_anzeige,
    werte_aus_profil,
)

KERN = """
name: Test
steifigkeit: {E1_MPa: 3000.0, E3_MPa: 2000.0}
festigkeit: {Xt_MPa: 50.0, Zt_MPa: 30.0}
dichte_t_mm3: 1.2e-9
"""


@pytest.fixture
def datenblattprofil(tmp_path: Path):
    pfad = tmp_path / "p.yaml"
    pfad.write_text(KERN, encoding="utf-8")
    return lies_profil(pfad)


@pytest.fixture
def altprofil():
    return lies_profil(mitgelieferte_profile() / "bambu_abs.yaml")


class TestDieFelder:
    def test_die_expertenfelder_sind_die_sechs_und_die_streuungen(self):
        assert set(EXPERTENFELDER) == {
            "nu12",
            "nu13",
            "G13_MPa",
            "Xc_MPa",
            "Zc_MPa",
            "S_MPa",
            "streuung_Zt",
            "streuung_S",
            "streuung_G13",
        }
        assert {f.schluessel for f in FELDER} >= set(EXPERTENFELDER)

    def test_die_datenblattfelder_sind_die_neun_des_bildes(self):
        assert len(DATENBLATT_FELDER) == 9
        namen = {f.schluessel for f in DATENBLATT_FELDER}
        assert "bruchdehnung_z_prozent" in namen and "charpy_ungekerbt_z_kJ_m2" in namen

    def test_ihre_schluessel_sind_die_der_datenklasse(self):
        from dataclasses import fields

        from strukturoptimierer.material.profil import Datenblattwerte

        assert {f.schluessel for f in DATENBLATT_FELDER} == {
            f.name for f in fields(Datenblattwerte)
        }


class TestDieAnzeigeDerSchaetzung:
    def test_sie_liefert_die_sechs_aus_den_vier_werten(self):
        s = schaetzung_fuer_anzeige(
            {"E1_MPa": 3000.0, "E3_MPa": 2000.0, "Xt_MPa": 50.0, "Zt_MPa": 30.0}
        )
        assert set(s) == set(NICHT_IM_DATENBLATT)
        assert s["G13_MPa"] == pytest.approx(g13_huber(3000.0, 2000.0, 0.35))
        assert s["S_MPa"] == pytest.approx(15.0)

    def test_bei_einem_unbrauchbaren_wert_gibt_es_nichts(self):
        assert (
            schaetzung_fuer_anzeige(
                {"E1_MPa": 15000.0, "E3_MPa": 6000.0, "Xt_MPa": 50.0, "Zt_MPa": 30.0}
            )
            is None
        )
        assert (
            schaetzung_fuer_anzeige({"E1_MPa": 0.0, "E3_MPa": 1.0, "Xt_MPa": 1.0, "Zt_MPa": 1.0})
            is None
        )


class TestNormalerModus:
    def test_ein_datenblattprofil_laeuft_den_rundweg_ohne_aenderung(self, datenblattprofil):
        werte = werte_aus_profil(datenblattprofil)
        neu = profil_aus_werten(datenblattprofil, werte, experte=False)
        assert neu == datenblattprofil

    def test_ein_geaendertes_e1_zieht_die_schaetzung_nach(self, datenblattprofil):
        werte = werte_aus_profil(datenblattprofil)
        werte["E1_MPa"] = 4000.0
        neu = profil_aus_werten(datenblattprofil, werte, experte=False)
        assert neu.steifigkeit.E1_MPa == 4000.0
        assert neu.steifigkeit.G13_MPa == pytest.approx(g13_huber(4000.0, 2000.0, 0.35))
        assert set(neu.angenommen) == set(NICHT_IM_DATENBLATT)

    def test_expertenwerte_aus_der_maske_werden_im_normalen_modus_verworfen(self, datenblattprofil):
        werte = werte_aus_profil(datenblattprofil)
        werte["S_MPa"] = 99.0
        neu = profil_aus_werten(datenblattprofil, werte, experte=False)
        assert neu.festigkeit.S_MPa == pytest.approx(15.0)
        assert "S_MPa" in neu.angenommen

    def test_ein_profil_mit_gegebenen_werten_verliert_sie_im_normalen_modus(self, altprofil):
        """Das ist die Bedeutung von 'normal': Ein altes Vollprofil wird zum Datenblattprofil."""
        werte = werte_aus_profil(altprofil)
        neu = profil_aus_werten(altprofil, werte, experte=False)
        assert set(neu.angenommen) == set(NICHT_IM_DATENBLATT)
        assert neu.streuung.Zt == STREUUNG["Zt"]

    def test_ueber_zehntausend_mpa_wird_gemeldet(self, datenblattprofil):
        werte = werte_aus_profil(datenblattprofil)
        werte["E1_MPa"], werte["E3_MPa"] = 15000.0, 6000.0
        with pytest.raises(ValueError, match="10000"):
            profil_aus_werten(datenblattprofil, werte, experte=False)


class TestExpertenModus:
    def test_ohne_aenderung_bleibt_alles_wie_es_war(self, altprofil, datenblattprofil):
        for profil in (altprofil, datenblattprofil):
            werte = werte_aus_profil(profil)
            assert profil_aus_werten(profil, werte, experte=True) == profil

    def test_ein_geaenderter_wert_wird_gegeben(self, datenblattprofil):
        werte = werte_aus_profil(datenblattprofil)
        werte["S_MPa"] = 20.0
        neu = profil_aus_werten(datenblattprofil, werte, experte=True)
        assert neu.festigkeit.S_MPa == 20.0
        assert "S_MPa" not in neu.angenommen
        assert "Xc_MPa" in neu.angenommen

    def test_ein_ungeaenderter_geschaetzter_wert_folgt_weiter_e1(self, datenblattprofil):
        werte = werte_aus_profil(datenblattprofil)
        werte["E1_MPa"] = 4000.0
        neu = profil_aus_werten(datenblattprofil, werte, experte=True)
        assert neu.steifigkeit.G13_MPa == pytest.approx(g13_huber(4000.0, 2000.0, 0.35))
        assert "G13_MPa" in neu.angenommen

    def test_ein_gegebener_wert_bleibt_gegeben(self, altprofil):
        werte = werte_aus_profil(altprofil)
        werte["Xc_MPa"] = werte["Xc_MPa"] + 5.0
        neu = profil_aus_werten(altprofil, werte, experte=True)
        assert neu.festigkeit.Xc_MPa == pytest.approx(altprofil.festigkeit.Xc_MPa + 5.0)
        assert neu.angenommen == ()

    def test_die_streuung_ist_im_expertenmodus_eine_eingabe(self, datenblattprofil):
        werte = werte_aus_profil(datenblattprofil)
        werte["streuung_Zt"] = 12.0
        neu = profil_aus_werten(datenblattprofil, werte, experte=True)
        assert neu.streuung.Zt == pytest.approx(0.12)


class TestDerStandardDesModus:
    def test_ein_datenblattprofil_ist_normal(self, datenblattprofil):
        """Ohne Angabe gilt: Hat das Profil gegebene Werte, ist es ein Expertenprofil."""
        werte = werte_aus_profil(datenblattprofil)
        werte["S_MPa"] = 20.0
        neu = profil_aus_werten(datenblattprofil, werte)  # experte=None
        assert neu.festigkeit.S_MPa == pytest.approx(15.0)

    def test_ein_vollprofil_ist_experte(self, altprofil):
        werte = werte_aus_profil(altprofil)
        werte["S_MPa"] = werte["S_MPa"] + 1.0
        neu = profil_aus_werten(altprofil, werte)
        assert neu.festigkeit.S_MPa == pytest.approx(altprofil.festigkeit.S_MPa + 1.0)


class TestDatenblattwerte:
    def test_sie_werden_aus_dem_profil_gelesen(self, tmp_path):
        pfad = tmp_path / "p.yaml"
        pfad.write_text(
            KERN + "datenblatt:\n  biegemodul_xy_MPa: 1900.0\n  bruchdehnung_z_prozent: 4.0\n",
            encoding="utf-8",
        )
        profil = lies_profil(pfad)
        d = datenblattwerte_aus_profil(profil)
        assert d["biegemodul_xy_MPa"] == 1900.0 and d["bruchdehnung_z_prozent"] == 4.0
        assert d["charpy_gekerbt_xy_kJ_m2"] is None

    def test_sie_kommen_in_das_profil(self, datenblattprofil):
        werte = werte_aus_profil(datenblattprofil)
        d = {f.schluessel: None for f in DATENBLATT_FELDER}
        d["biegemodul_z_MPa"] = 1500.0
        neu = profil_aus_werten(datenblattprofil, werte, datenblatt=d, experte=False)
        assert neu.datenblatt.biegemodul_z_MPa == 1500.0
        assert neu.datenblatt.biegemodul_xy_MPa is None

    def test_ohne_angabe_bleiben_die_vorhandenen(self, tmp_path):
        pfad = tmp_path / "p.yaml"
        pfad.write_text(KERN + "datenblatt:\n  biegemodul_xy_MPa: 1900.0\n", encoding="utf-8")
        profil = lies_profil(pfad)
        neu = profil_aus_werten(profil, werte_aus_profil(profil), experte=False)
        assert neu.datenblatt.biegemodul_xy_MPa == 1900.0

    def test_ein_leerer_wert_loescht_ihn(self, tmp_path):
        pfad = tmp_path / "p.yaml"
        pfad.write_text(KERN + "datenblatt:\n  biegemodul_xy_MPa: 1900.0\n", encoding="utf-8")
        profil = lies_profil(pfad)
        d = {f.schluessel: None for f in DATENBLATT_FELDER}
        neu = profil_aus_werten(profil, werte_aus_profil(profil), datenblatt=d, experte=False)
        assert neu.datenblatt.biegemodul_xy_MPa is None
