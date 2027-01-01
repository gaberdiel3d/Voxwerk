# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Vergebene Namen: „Kraft 1“, auf Englisch „Force 1“, statt „kraft1“ (Nutzer, 01.01.2027)."""

from __future__ import annotations

import pytest

from voxwerk.ui.ausrichtung import naechster_name
from voxwerk.ui.bearbeiten import neuer_zonenname, zonen_zu, zonenplatz
from voxwerk.ui.sprache import setze_sprache
from voxwerk.ui.uebersichtsnamen import VERGEBENE, anzeigename, neuer_name


@pytest.fixture(autouse=True)
def deutsch():
    setze_sprache("de")
    yield
    setze_sprache("de")


def test_wort_gross_leerzeichen_zahl() -> None:
    assert neuer_name("kraft", []) == "Kraft 1"
    assert neuer_name("feder", []) == "Federlager 1"
    setze_sprache("en")
    assert neuer_name("kraft", []) == "Force 1"
    assert neuer_name("lager", []) == "Fixture 1"


def test_jeder_name_ist_in_jeder_sprache_eindeutig() -> None:
    for sprache in ("de", "en"):
        setze_sprache(sprache)
        namen = [neuer_name(basis, []) for basis in VERGEBENE]
        assert len(set(namen)) == len(namen)
        assert all(n[0].isupper() and n.endswith(" 1") for n in namen)


@pytest.mark.parametrize("belegt", ["kraft1", "Kraft 1", "Force 1", "kraft 1"])
def test_alte_und_fremdsprachige_namen_zaehlen_mit(belegt: str) -> None:
    """Sonst stünden in der Übersicht zwei „Kraft 1“."""
    assert neuer_name("kraft", [belegt]) == "Kraft 2"
    setze_sprache("en")
    assert neuer_name("kraft", [belegt]) == "Force 2"


def test_mehrere_schutzbereiche_einer_nummer_belegen_sie() -> None:
    assert neuer_name("geschuetzt", ["Schutzbereich 1.1", "geschuetzt2_1"]) == "Schutzbereich 3"


def test_die_uebersicht_zeigt_sie_in_der_jetzigen_sprache() -> None:
    assert anzeigename("Force 2") == "Kraft 2"
    assert anzeigename("Protected region 1.2") == "Schutzbereich 1.2"
    setze_sprache("en")
    assert anzeigename("Kraft 2") == anzeigename("kraft2") == "Force 2"
    assert anzeigename("Motor 1") == "Motor 1"


def test_schutzbereiche_gehoeren_zu_ihrem_eintrag() -> None:
    assert neuer_zonenname("Kraft 1", 0, 1) == "Kraft 1 - Schutzbereich"
    assert neuer_zonenname("Kraft 1", 1, 2) == "Kraft 1 - Schutzbereich 2"
    setze_sprache("en")
    assert neuer_zonenname("Force 1", 1, 2) == "Force 1 - Protected region 2"
    zonen = (
        "Force 1 - Protected region 2",
        "Force 1 - Schutzbereich",
        "Force 1_zone3",
        "Force 10 - Protected region 1",
        "Force 1",
    )
    assert zonen_zu("Force 1", zonen) == zonen[:3]
    assert [zonenplatz("Force 1", z) for z in zonen[:3]] == [1, 0, 2]


def test_bauteillagen() -> None:
    assert naechster_name(["flach"]) == "Bauteillage 1"
    setze_sprache("en")
    englisch = naechster_name([])
    assert englisch.endswith(" 1") and "Bauteillage" not in englisch
    assert naechster_name(["Bauteillage 1", englisch.replace("1", "2")]).endswith(" 3")
