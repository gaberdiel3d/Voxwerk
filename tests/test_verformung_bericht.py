# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Verformung und Lagerkräfte im Bericht und im Kurzbericht, deutsch und englisch."""

from __future__ import annotations

import re

import pytest
from test_kurzbericht import _angaben

from voxwerk.report.bericht import Bericht, _geltend, _verformung_in_bericht, als_html
from voxwerk.report.kurzbericht import baue_kurzbericht
from voxwerk.ui import sprache
from voxwerk.validation.am_netz import Netznachweis
from voxwerk.validation.lagerkraefte import SUMME_STIMMT_NICHT, Lagerkraft, Verformung

V = Verformung("1", 0.41, (111.7, 0.2, 14.0))
K = Lagerkraft(
    "1 (Gegenrichtung)",
    "rahmen (Auswahl 2)",
    (0.39, 0.28, -5.17),
    (-79.9, 363.7, 0.001),
    (8.0, -7.0, 7.0),
    laengs_N=5.17,
    quer_N=0.48,
)


def _bericht(**werte) -> Bericht:
    b = Bericht(titel="Probe")
    _verformung_in_bericht(b, Netznachweis(**{"verformungen": (V,), "lagerkraefte": (K,), **werte}))
    return b


def test_die_zahlen_stehen_im_bericht():
    text = als_html(_bericht())
    for teil in ("0,410 mm", "Ort x 111,7, y 0,2, z 14,0 mm", "5,19 N", "z -5,17 N", "372 N*mm"):
        assert teil in text
    assert "längs der Bohrung 5,17 N, quer dazu 0,480 N" in text
    assert "z 0 N*mm" in text  # gegen 364 nur Rundung des Lösers


def test_stimmt_die_summe_nicht_steht_die_meldung_da():
    text = als_html(_bericht(lagerkraefte=(), lagerkraft_hinweis=SUMME_STIMMT_NICHT))
    assert SUMME_STIMMT_NICHT in text and "Kraft auf das Lager" not in text


@pytest.mark.parametrize("nachweis", [None, Netznachweis(grund="abgewählt"), Netznachweis()])
def test_ohne_werte_gibt_es_den_abschnitt_nicht(nachweis):
    b = Bericht(titel="Probe")
    _verformung_in_bericht(b, nachweis)
    assert not b.abschnitte


def test_der_kurzbericht_nennt_nur_das_groesste():
    text = als_html(baue_kurzbericht(_angaben(verformung=V, lagerkraft=K)))
    assert "größte Verformung" in text and "größte Lagerkraft" in text
    assert "größte Verformung" not in als_html(baue_kurzbericht(_angaben()))


def test_auf_englisch_bleibt_nichts_deutsch():
    sprache.setze_sprache("en")
    try:
        text = als_html(_bericht(lagerkraft_geteilt=True))
        kurz = als_html(baue_kurzbericht(_angaben(verformung=V, lagerkraft=K)))
    finally:
        sprache.setze_sprache("de")
    assert "Force on fixture" in text and "opposite direction" in text and "selection 2" in text
    assert "largest deformation" in kurz and "Position x" in kurz
    rumpf = re.sub(r"<style>.*?</style>", "", text, flags=re.S)
    assert not re.search(r"[äöüß]|Lastfall|Lager\b|Verformung", rumpf)


@pytest.mark.parametrize(
    ("wert", "text"),
    [(0.0, "0"), (1234.0, "1.234"), (12.34, "12,3"), (0.01234, "0,0123"), (-5.166, "-5,17")],
)
def test_drei_geltende_ziffern(wert, text):
    assert _geltend(wert) == text
