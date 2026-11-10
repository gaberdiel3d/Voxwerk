"""Generische Profile der fünf Materialklassen (PLA, PETG, ABS, ASA, Nylon).

Nutzer, 10.11.2026: ein Profil je Klasse, ohne Glas- oder Kohlefasern, unter dem Klassennamen.
Die Absolutwerte (Dichte, E1, Xt) sind Mediane der Einträge ohne Faserzusatz aus filamentdb.app
(nur Herstellerdatenblatt-Werte). Z-Werte und die übrigen Werte folgen aus der Klasse.

Die Dateien in `materials/` sind aus `generisches_profil` erzeugt; der Test prüft, dass beide
übereinstimmen, damit die Zahlen nur an einer Stelle stehen.
"""

from __future__ import annotations

import pytest

from strukturoptimierer.config.lesen import mitgelieferte_profile
from strukturoptimierer.config.material import lies_profil
from strukturoptimierer.material.klassen import (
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
