# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lesbare Namen in der Projektübersicht (Nutzer, 27.12.2026)."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from voxwerk.config.lesen import AuswahlAngabe
from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.lasten import Zeile
from voxwerk.ui.sprache import setze_sprache
from voxwerk.ui.uebersichtsnamen import anzeigename, beschriftung, zonenname

EBENE = AuswahlAngabe("ebene", {"normale": (0.0, 0.0, 1.0), "punkt_mm": (0.0, 0.0, 0.0)})


@pytest.fixture(autouse=True)
def deutsch():
    vorher = zahlen.einstellung()
    setze_sprache("de")
    zahlen.setze_einstellung(zahlen.KOMMA)
    yield
    setze_sprache("de")
    zahlen.setze_einstellung(vorher)


def _zeile(art: str, name: str, **werte) -> Zeile:
    quelle = SimpleNamespace(auswahl=EBENE, auswahlen=(EBENE,))
    return Zeile(art=art, name=name, beschreibung="", quelle=quelle, **werte)


def _text(zeile: Zeile, wahl: eh.Einheitenwahl = eh.METRISCH) -> str:
    return beschriftung(zeile, wahl)


@pytest.mark.parametrize(
    ("name", "erwartet"),
    [
        ("kraft4", "Kraft 4"),
        ("lager1", "Lager 1"),
        ("feder2", "Federlager 2"),
        ("geschuetzt3", "Schutzbereich 3"),
        ("beschleunigung1", "Beschleunigung 1"),
        ("motor", "motor"),
        ("motor1", "motor1"),
        ("kraft4b", "kraft4b"),
        ("Kraft 4", "Kraft 4"),
    ],
)
def test_nur_vergebene_namen_werden_lesbar_eigene_bleiben(name: str, erwartet: str) -> None:
    assert anzeigename(name) == erwartet


def test_lasten_tragen_ihren_wert() -> None:
    kraft = _zeile("kraft", "kraft4", kraft_N=np.array([0.0, 150.0, -200.0]))
    assert _text(kraft) == "Kraft 4 · 250 N"
    assert _text(replace(kraft, name="motor")) == "motor · 250 N"
    assert _text(_zeile("kraft", "druck1", druck_MPa=0.5)) == "Druck 1 · 0,5 MPa"
    torsion = _zeile("kraft", "torsion1", torsion_Nmm=-1500.0)
    assert _text(torsion) == "Torsion 1 · -1500 N·mm"
    masse = _zeile("kraft", "punktmasse1", masse_g=80.0)
    assert _text(masse) == "Punktmasse 1 · 80 g"


def test_mehrere_werte_in_einer_last() -> None:
    kraft = _zeile(
        "kraft", "kraft1", kraft_N=np.array([10.0, 0, 0]), moment_Nmm=np.array([0, 30.0, 40.0])
    )
    assert _text(kraft) == "Kraft 1 · 10 N + 50 N·mm"


def test_die_einheit_folgt_der_einstellung() -> None:
    kraft = _zeile("kraft", "kraft1", kraft_N=np.array([2500.0, 0, 0]))
    assert _text(kraft, replace(eh.METRISCH, kraft="kN")) == "Kraft 1 · 2,5 kN"


def test_grosse_werte_ohne_zehnerpotenz() -> None:
    kraft = _zeile("kraft", "kraft1", kraft_N=np.array([12345678.0, 0, 0]))
    assert "e+" not in _text(kraft)


def test_lager_nennen_ihre_vorwahl() -> None:
    assert _text(_zeile("lager", "lager1")) == "Lager 1 · Fest verschraubt"
    gleitet = _zeile("lager", "lager1", richtungen=("z",))
    assert _text(gleitet) == "Lager 1 · Gleitet auf der Fläche"
    assert _text(_zeile("lager", "lager1", richtungen=("x",))) == "Lager 1 · Eigene Richtungen"
    setze_sprache("en")
    assert _text(_zeile("lager", "lager1")) == "Fixture 1 · Bolted tight"


def test_eintraege_ohne_wert_haben_kein_trennzeichen() -> None:
    assert _text(_zeile("symmetrie", "symmetrie1")) == "Symmetrie 1"


def test_schutzbereiche_unter_ihrem_lager() -> None:
    zone = _zeile("geschuetzt", "lager1_zone2", offset_mm=2.5)
    zone.quelle.auswahl = AuswahlAngabe("hohlzylinder", {})
    assert zonenname(zone, "lager1", eh.METRISCH) == "Schutzbereich 2 · 2,5 mm"
    assert zonenname(replace(zone, name="lager1_zone"), "lager1", eh.METRISCH) == (
        "Schutzbereich · 2,5 mm"
    )


def test_ein_radius_wird_nicht_als_dicke_ausgegeben() -> None:
    zone = _zeile("geschuetzt", "geschuetzt1", offset_mm=8.0)
    zone.quelle.auswahl = AuswahlAngabe("zylinder", {})
    assert _text(zone) == "Schutzbereich 1"
