# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Profile aus Datenblattwerten (Datenblatt-Modus, Vorschlag vom 11.11.2026).

Pflicht im Profil: Dichte, E1, E3, Xt, Zt. Die sechs Werte nu12, nu13, G13, Xc, Zc, S sind
freiwillig (Experten-Modus): Fehlen sie, schätzt das Programm sie (`material/schaetzung.py`) und
merkt sich in `angenommen`, welche. Die Datenblattwerte aus dem Bild des Nutzers (Bruchdehnung,
Biegung, Charpy) stehen im Abschnitt `datenblatt` und gehen nicht in die Rechnung ein.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from voxwerk.config.lesen import mitgelieferte_profile
from voxwerk.config.material import lies_profil, schreibe_profil
from voxwerk.material.schaetzung import STREUUNG, g13_huber

KERN = """
name: Test
steifigkeit: {E1_MPa: 3000.0, E3_MPa: 2000.0}
festigkeit: {Xt_MPa: 50.0, Zt_MPa: 30.0}
dichte_t_mm3: 1.2e-9
"""


def _lies(tmp_path: Path, text: str):
    pfad = tmp_path / "profil.yaml"
    pfad.write_text(text, encoding="utf-8")
    return lies_profil(pfad)


class TestNurDatenblattwerte:
    def test_ein_profil_mit_nur_den_fuenf_werten_ist_gueltig(self, tmp_path):
        profil = _lies(tmp_path, KERN)
        assert profil.steifigkeit.E1_MPa == 3000.0
        assert profil.festigkeit.Zt_MPa == 30.0

    def test_die_sechs_fehlenden_werden_geschaetzt(self, tmp_path):
        profil = _lies(tmp_path, KERN)
        assert profil.steifigkeit.nu12 == pytest.approx(0.35)
        assert profil.steifigkeit.nu13 == pytest.approx(0.35)
        assert profil.steifigkeit.G13_MPa == pytest.approx(g13_huber(3000.0, 2000.0, 0.35))
        assert profil.festigkeit.Xc_MPa == pytest.approx(50.0)
        assert profil.festigkeit.Zc_MPa == pytest.approx(30.0)
        assert profil.festigkeit.S_MPa == pytest.approx(15.0)

    def test_das_profil_merkt_sich_was_angenommen_ist(self, tmp_path):
        profil = _lies(tmp_path, KERN)
        assert set(profil.angenommen) == {"nu12", "nu13", "G13_MPa", "Xc_MPa", "Zc_MPa", "S_MPa"}

    def test_ohne_streuung_gilt_die_angesetzte(self, tmp_path):
        profil = _lies(tmp_path, KERN)
        assert profil.streuung.Zt == STREUUNG["Zt"]
        assert profil.streuung.S == STREUUNG["S"]
        assert profil.streuung.G13 == STREUUNG["G13"]

    @pytest.mark.parametrize("feld", ["dichte_t_mm3"])
    def test_die_dichte_bleibt_pflicht(self, tmp_path, feld):
        text = "\n".join(z for z in KERN.splitlines() if not z.startswith(feld))
        with pytest.raises(ValueError, match="dichte_t_mm3"):
            _lies(tmp_path, text)

    @pytest.mark.parametrize("feld", ["E1_MPa", "E3_MPa", "Xt_MPa", "Zt_MPa"])
    def test_fehlt_ein_datenblattwert_gibt_es_eine_klare_meldung(self, tmp_path, feld):
        text = KERN.replace(f"{feld}:", "unbekannt:")
        with pytest.raises(ValueError):
            _lies(tmp_path, text)

    def test_ueber_zehntausend_mpa_ohne_nu_wird_gemeldet(self, tmp_path):
        text = KERN.replace("E1_MPa: 3000.0", "E1_MPa: 15000.0").replace(
            "E3_MPa: 2000.0", "E3_MPa: 8000.0"
        )
        with pytest.raises(ValueError, match="10000"):
            _lies(tmp_path, text)

    def test_ueber_zehntausend_mpa_mit_nu_im_experten_modus_geht(self, tmp_path):
        text = (
            KERN.replace("E1_MPa: 3000.0", "E1_MPa: 15000.0")
            .replace("E3_MPa: 2000.0", "E3_MPa: 8000.0")
            .replace("{E1_MPa", "{nu12: 0.3, nu13: 0.3, E1_MPa")
        )
        profil = _lies(tmp_path, text)
        assert profil.steifigkeit.nu12 == 0.3
        assert "nu12" not in profil.angenommen


class TestExpertenModus:
    def test_ein_gegebener_wert_bleibt_und_der_rest_wird_geschaetzt(self, tmp_path):
        text = KERN.replace("{Xt_MPa: 50.0,", "{S_MPa: 20.0, Xt_MPa: 50.0,")
        profil = _lies(tmp_path, text)
        assert profil.festigkeit.S_MPa == 20.0
        assert "S_MPa" not in profil.angenommen
        assert "Xc_MPa" in profil.angenommen

    def test_g13_nach_huber_nutzt_das_gegebene_nu13(self, tmp_path):
        text = KERN.replace("{E1_MPa", "{nu13: 0.30, E1_MPa")
        profil = _lies(tmp_path, text)
        assert profil.steifigkeit.nu13 == 0.30
        assert profil.steifigkeit.G13_MPa == pytest.approx(g13_huber(3000.0, 2000.0, 0.30))

    def test_ein_vollstaendiges_altes_profil_hat_nichts_angenommen(self):
        profil = lies_profil(mitgelieferte_profile() / "bambu_abs.yaml")
        assert profil.angenommen == ()

    def test_ein_vollstaendiges_profil_behaelt_seine_streuung(self):
        profil = lies_profil(mitgelieferte_profile() / "bambu_abs.yaml")
        assert profil.streuung.Zt == 0.2


class TestDatenblattwerteDesBildes:
    TEXT = (
        KERN
        + """
datenblatt:
  bruchdehnung_xy_prozent: 10.5
  bruchdehnung_z_prozent: 4.7
  biegemodul_xy_MPa: 1880.0
  biegemodul_z_MPa: 1590.0
  biegefestigkeit_xy_MPa: 62.0
  biegefestigkeit_z_MPa: 39.0
  charpy_gekerbt_xy_kJ_m2: 21.5
  charpy_ungekerbt_xy_kJ_m2: 39.3
  charpy_ungekerbt_z_kJ_m2: 12.0
"""
    )

    def test_sie_werden_gelesen(self, tmp_path):
        d = _lies(tmp_path, self.TEXT).datenblatt
        assert d.bruchdehnung_z_prozent == 4.7
        assert d.biegemodul_xy_MPa == 1880.0
        assert d.charpy_ungekerbt_z_kJ_m2 == 12.0

    def test_ohne_den_abschnitt_ist_er_leer(self, tmp_path):
        d = _lies(tmp_path, KERN).datenblatt
        assert d.bruchdehnung_xy_prozent is None and d.biegemodul_z_MPa is None

    def test_einzelne_felder_duerfen_fehlen(self, tmp_path):
        text = KERN + "\ndatenblatt:\n  biegemodul_xy_MPa: 1900.0\n"
        d = _lies(tmp_path, text).datenblatt
        assert d.biegemodul_xy_MPa == 1900.0 and d.biegemodul_z_MPa is None

    def test_ein_negativer_wert_wird_gemeldet(self, tmp_path):
        text = KERN + "\ndatenblatt:\n  biegemodul_xy_MPa: -5.0\n"
        with pytest.raises(ValueError, match="biegemodul_xy_MPa"):
            _lies(tmp_path, text)

    def test_ein_unbekanntes_feld_wird_gemeldet(self, tmp_path):
        text = KERN + "\ndatenblatt:\n  zauberwert: 1.0\n"
        with pytest.raises(ValueError, match="zauberwert"):
            _lies(tmp_path, text)

    def test_sie_aendern_die_rechnung_nicht(self, tmp_path):
        a = _lies(tmp_path, KERN)
        b = _lies(tmp_path, self.TEXT)
        assert a.steifigkeit == b.steifigkeit and a.festigkeit == b.festigkeit


class TestRundlauf:
    def test_geschaetzte_werte_stehen_nicht_in_der_datei(self, tmp_path):
        profil = _lies(tmp_path, KERN)
        ziel = schreibe_profil(tmp_path / "aus.yaml", profil)
        daten = yaml.safe_load(ziel.read_text(encoding="utf-8"))
        assert set(daten["steifigkeit"]) == {"E1_MPa", "E3_MPa"}
        assert set(daten["festigkeit"]) == {"Xt_MPa", "Zt_MPa"}

    def test_lesen_schreiben_lesen_aendert_nichts(self, tmp_path):
        profil = _lies(tmp_path, TestDatenblattwerteDesBildes.TEXT)
        ziel = schreibe_profil(tmp_path / "aus.yaml", profil)
        assert lies_profil(ziel) == profil

    def test_gegebene_expertenwerte_werden_mitgeschrieben(self, tmp_path):
        profil = _lies(tmp_path, KERN.replace("{Xt_MPa", "{S_MPa: 20.0, Xt_MPa"))
        daten = yaml.safe_load(
            schreibe_profil(tmp_path / "aus.yaml", profil).read_text(encoding="utf-8")
        )
        assert daten["festigkeit"]["S_MPa"] == 20.0
        assert "Xc_MPa" not in daten["festigkeit"]

    def test_ein_vollstaendiges_profil_schreibt_alles(self, tmp_path):
        profil = lies_profil(mitgelieferte_profile() / "bambu_abs.yaml")
        daten = yaml.safe_load(
            schreibe_profil(tmp_path / "aus.yaml", profil).read_text(encoding="utf-8")
        )
        assert "G13_MPa" in daten["steifigkeit"] and "S_MPa" in daten["festigkeit"]
