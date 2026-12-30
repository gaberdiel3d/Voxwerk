# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Resonanzfrequenzen: Einstellungen, Ergebnisdatei, Bericht und Nachweis (ohne Fenster)."""

from __future__ import annotations

import re
from dataclasses import replace

import numpy as np
import pytest
import yaml
from test_kurzbericht import _angaben

from voxwerk import cli
from voxwerk.config.bibliothek import (
    Optimierungsvorgaben,
    optimierung_als_daten,
    optimierung_aus_daten,
    vergleiche_optimierung,
)
from voxwerk.report.bericht import Bericht, _resonanz_in_bericht, als_html
from voxwerk.report.kurzbericht import baue_kurzbericht
from voxwerk.strength.resonanzbild import lies_schwingungen, schreibe_schwingungen
from voxwerk.ui import sprache
from voxwerk.validation.am_netz import Netznachweis
from voxwerk.validation.resonanz import FREI_BEWEGLICH, Resonanzbefund, Schwingung

BEFUND = Resonanzbefund(
    schwingungen=(
        Schwingung(50.84, (0.001, 0.02, 0.81)),
        Schwingung(1238.6, (0.0, 0.7, 0.0)),
    ),
    bauteilmasse_g=32.14,
    punktmasse_g=60.0,
    bolzen_beidseitig=True,
)


# --- Einstellungen ---------------------------------------------------------------------------


def _vorgaben(anzahl) -> Optimierungsvorgaben:
    return Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True, resonanzfrequenzen=anzahl)


def test_ohne_angabe_wird_nichts_gerechnet_und_nichts_geschrieben():
    """Projekte ohne Resonanzfrequenzen bleiben auch für ältere Programme lesbar."""
    o = Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True)
    assert o.resonanzfrequenzen == 0
    assert "resonanzfrequenzen" not in optimierung_als_daten(o)
    assert optimierung_aus_daten(optimierung_als_daten(o), "x").resonanzfrequenzen == 0


def test_die_anzahl_uebersteht_die_datei():
    daten = yaml.safe_load(yaml.safe_dump(optimierung_als_daten(_vorgaben(8))))
    assert optimierung_aus_daten(daten, "x") == _vorgaben(8)
    unterschied = vergleiche_optimierung(_vorgaben(8), _vorgaben(0))
    assert [a.feld for a in unterschied] == ["Resonanzfrequenzen"]


@pytest.mark.parametrize("anzahl", [-1, 21, 2.5, True, "6", None])
def test_unbrauchbare_anzahl_wird_abgelehnt(anzahl):
    with pytest.raises(ValueError, match="resonanzfrequenzen"):
        _vorgaben(anzahl)


def test_die_kommandozeile_reicht_die_anzahl_weiter(tmp_path, monkeypatch):
    gerufen: list[dict] = []
    monkeypatch.setattr(cli, "rechne_projekt", lambda *_a, **k: gerufen.append(k) or 0)
    monkeypatch.setattr(cli, "_werte_in_den_lauf", lambda _args, _ordner: None)
    cli.haupt(["rechne", str(tmp_path / "x.yaml"), "--still"])
    cli.haupt(["rechne", str(tmp_path / "x.yaml"), "--still", "--resonanzfrequenzen", "4"])
    assert [k["resonanzen"] for k in gerufen] == [0, 4]


# --- Ergebnisdatei ---------------------------------------------------------------------------


def test_die_datei_gibt_dasselbe_zurueck(tmp_path):
    datei = tmp_path / "resonanz.npz"
    formen = np.random.default_rng(0).normal(size=(2, 4, 3)).astype(np.float32)
    schreibe_schwingungen(
        datei, np.eye(4)[:, :3], [[0, 1, 2, 3]], [50.8, 1238.6], np.full((2, 3), 0.1), formen
    )
    feld = lies_schwingungen(datei)
    assert feld.frequenzen_Hz == (50.8, 1238.6)
    np.testing.assert_array_equal(feld.formen, formen)
    with pytest.raises(ValueError, match="je Frequenz"):
        schreibe_schwingungen(
            datei, np.eye(4)[:, :3], [[0, 1, 2, 3]], [50.8], np.zeros((2, 3)), formen
        )


def test_fehlende_und_kaputte_datei(tmp_path):
    with pytest.raises(ValueError, match="gibt es nicht"):
        lies_schwingungen(tmp_path / "fehlt.npz")
    (tmp_path / "kaputt.npz").write_bytes(b"kein Archiv")
    with pytest.raises(ValueError, match="nicht lesbar"):
        lies_schwingungen(tmp_path / "kaputt.npz")


# --- Bericht ---------------------------------------------------------------------------------


def _bericht(befund) -> Bericht:
    b = Bericht(titel="Probe")
    _resonanz_in_bericht(b, Netznachweis(resonanz=befund))
    return b


def test_die_zahlen_stehen_im_bericht():
    text = als_html(_bericht(BEFUND))
    assert "50,8 Hz" in text and "1.238,6 Hz" in text
    assert "Massenanteil x 0 %, y 2 %, z 81 %" in text
    assert "92,1 g" in text and "Bauteil 32,1 g, Punktmassen 60,0 g" in text
    assert "liegt ringsum an" in text


def test_scheitert_die_rechnung_steht_der_grund_da():
    text = als_html(_bericht(Resonanzbefund(hinweis=FREI_BEWEGLICH)))
    assert "nicht gerechnet" in text and "als Ganzes bewegen" in text
    assert "Schwingung 1" not in text


@pytest.mark.parametrize(
    "nachweis", [None, Netznachweis(), Netznachweis(grund="abgewählt", resonanz=BEFUND)]
)
def test_nicht_verlangt_heisst_kein_abschnitt(nachweis):
    b = Bericht(titel="Probe")
    _resonanz_in_bericht(b, nachweis)
    assert not b.abschnitte


def test_der_kurzbericht_nennt_die_niedrigste():
    text = als_html(baue_kurzbericht(_angaben(resonanz=BEFUND)))
    assert "niedrigste Resonanzfrequenz" in text and "50,8 Hz" in text and "1.238,6" not in text
    ohne = als_html(baue_kurzbericht(_angaben(resonanz=Resonanzbefund(hinweis=FREI_BEWEGLICH))))
    assert "als Ganzes bewegen" in ohne
    assert "Resonanzfrequenz" not in als_html(baue_kurzbericht(_angaben()))


def test_auf_englisch_bleibt_nichts_deutsch():
    sprache.setze_sprache("en")
    try:
        text = als_html(_bericht(BEFUND))
        grund = als_html(_bericht(Resonanzbefund(hinweis=FREI_BEWEGLICH)))
        kurz = als_html(baue_kurzbericht(_angaben(resonanz=BEFUND)))
    finally:
        sprache.setze_sprache("de")
    assert "Vibration 1" in text and "Mass share x 0 %" in text and "Bolt bearing" in text
    assert "move as a whole" in grund and "lowest resonance frequency" in kurz
    rumpf = re.sub(r"<style>.*?</style>", "", text + grund, flags=re.S)
    assert not re.search(r"[äöüß]|Schwing|Resonanz|Masse\b|Bauteil", rumpf)


@pytest.mark.parametrize("starr", [True, False])
def test_der_bericht_sagt_wie_die_punktmasse_wirkt(starr):
    namen = {"starr": ("motor", "akku")} if starr else {"nur_gewicht": ("motor", "akku")}
    b = _bericht(replace(BEFUND, **namen))
    zeilen = {z.name: z.wert for a in b.abschnitte for z in a.zeilen}
    da, weg = "Punktmasse verbindet starr", "Punktmasse wiegt nur"
    if not starr:
        da, weg = weg, da
    assert zeilen[da] == "motor, akku" and weg not in zeilen
