# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Generische Profile der fünf Materialklassen (PLA, PETG, ABS, ASA, Nylon).

Nutzer, 10.11.2026: ein Profil je Klasse unter dem Klassennamen.
Die Absolutwerte (Dichte, E1, Xt) sind Mediane der Klasseneinträge aus filamentdb.app
(nur Herstellerdatenblatt-Werte). Z-Werte und die übrigen Werte folgen aus der Klasse.

Die Dateien in `materials/` sind aus `generisches_profil` erzeugt; der Test prüft, dass beide
übereinstimmen, damit die Zahlen nur an einer Stelle stehen.
"""

from __future__ import annotations

import pytest

from voxwerk.config.lesen import mitgelieferte_profile
from voxwerk.config.material import lies_profil
from voxwerk.material.klassen import (
    GENERISCHE_KLASSEN,
    KLASSEN,
    generisches_profil,
)

DATEIEN = {
    "PLA": "generisch_pla.yaml",
    "PETG": "generisch_petg.yaml",
    "ABS": "generisch_abs.yaml",
    "ASA": "generisch_asa.yaml",
    "Nylon": "generisch_nylon.yaml",
}


def test_es_sind_die_fuenf_klassen_ohne_fasern():
    assert set(GENERISCHE_KLASSEN) == {"PLA", "PETG", "ABS", "ASA", "Nylon"}
    assert "PET-CF" not in GENERISCHE_KLASSEN


@pytest.mark.parametrize("name", sorted(DATEIEN))
def test_das_profil_traegt_den_klassennamen(name: str):
    profil = generisches_profil(name)
    assert profil.name == name
    assert profil.klasse == name
    assert profil.hersteller == "Generisch"


def test_pla_nimmt_die_mediane_der_datenbank():
    profil = generisches_profil("PLA")
    assert profil.steifigkeit.E1_MPa == pytest.approx(2300.0)
    assert profil.festigkeit.Xt_MPa == pytest.approx(43.1)
    assert profil.dichte_t_mm3 == pytest.approx(1.24e-9)


@pytest.mark.parametrize("name", sorted(DATEIEN))
def test_z_werte_folgen_aus_den_klassenverhaeltnissen(name: str):
    profil = generisches_profil(name)
    klasse = KLASSEN[name]
    assert profil.steifigkeit.E3_MPa == pytest.approx(
        klasse.modul_z_zu_xy * profil.steifigkeit.E1_MPa
    )
    assert profil.festigkeit.Zt_MPa == pytest.approx(
        klasse.festigkeit_z_zu_xy * profil.festigkeit.Xt_MPa
    )


@pytest.mark.parametrize("name", sorted(DATEIEN))
def test_die_herkunft_nennt_den_generischen_ursprung(name: str):
    text = generisches_profil(name).probenprofil
    assert "Generisch" in text and "Median" in text and "filamentdb" in text


def test_nylon_ist_als_duenn_belegt_gekennzeichnet():
    assert "Annahme" in generisches_profil("Nylon").probenprofil


def test_eine_unbekannte_klasse_wird_gemeldet():
    with pytest.raises(ValueError, match="keine generischen Werte"):
        generisches_profil("PET-CF")


@pytest.mark.parametrize("name", sorted(DATEIEN))
def test_die_mitgelieferte_datei_entspricht_der_funktion(name: str):
    gelesen = lies_profil(mitgelieferte_profile() / DATEIEN[name])
    assert gelesen == generisches_profil(name)


class TestDatenblattwerteDerGenerischen:
    """Datenblatt-Modus: Die generischen Profile tragen die Mediane aller Datenblattwerte."""

    def test_pla_traegt_die_mediane(self):
        d = generisches_profil("PLA").datenblatt
        assert d.bruchdehnung_xy_prozent == pytest.approx(9.3)
        assert d.biegemodul_xy_MPa == pytest.approx(2933.8)
        assert d.biegefestigkeit_xy_MPa == pytest.approx(76.0)
        assert d.charpy_ungekerbt_z_kJ_m2 == pytest.approx(15.4)

    def test_wo_weniger_als_drei_eintraege_vorliegen_bleibt_der_wert_leer(self):
        """Nylon: Biegemodul Z hat keinen Eintrag, Charpy gekerbt einen."""
        d = generisches_profil("Nylon").datenblatt
        assert d.biegemodul_z_MPa is None
        assert d.charpy_gekerbt_xy_kJ_m2 is None
        assert generisches_profil("PETG").datenblatt.charpy_ungekerbt_z_kJ_m2 is None

    def test_jeder_eingetragene_wert_hat_mindestens_drei_eintraege(self):
        from voxwerk.material.klassen import GENERISCHE_DATENBLATT

        for name, werte in GENERISCHE_DATENBLATT.items():
            for schluessel, (_median, n) in werte.items():
                assert n >= 3, (name, schluessel)

    @pytest.mark.parametrize("name", sorted(DATEIEN))
    def test_die_sechs_werte_sind_angenommen(self, name: str):
        from voxwerk.material.klassen import NICHT_IM_DATENBLATT
        from voxwerk.material.schaetzung import STREUUNG

        profil = generisches_profil(name)
        assert set(profil.angenommen) == set(NICHT_IM_DATENBLATT)
        assert profil.streuung.Zt == STREUUNG["Zt"]

    @pytest.mark.parametrize("name", sorted(DATEIEN))
    def test_die_herkunft_nennt_die_annahmen(self, name: str):
        text = generisches_profil(name).probenprofil
        assert "Annahme" in text and "Huber" in text and "Ticona" in text

    @pytest.mark.parametrize("name", sorted(DATEIEN))
    def test_die_datei_haelt_die_datenblattform(self, name: str):
        """In der Datei stehen nur die Datenblattwerte; nu12, G13, Xc, Zc und S entfallen."""
        import yaml

        daten = yaml.safe_load(
            (mitgelieferte_profile() / DATEIEN[name]).read_text(encoding="utf-8")
        )
        assert set(daten["steifigkeit"]) == {"E1_MPa", "E3_MPa"}
        assert set(daten["festigkeit"]) == {"Xt_MPa", "Zt_MPa"}
        assert "datenblatt" in daten
