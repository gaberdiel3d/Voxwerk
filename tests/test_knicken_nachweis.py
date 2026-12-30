# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Knicken im ganzen Nachweis, im Urteil, im Bericht und in den Einstellungen."""

from __future__ import annotations

import re

import numpy as np
import pytest
import yaml
from test_kurzbericht import _angaben
from test_lagerkraefte import (  # noqa: F401 -- `ordner` ist eine Fixture
    E1,
    FEST,
    G13,
    RECHTS,
    B,
    H,
    L,
    _kraft,
    _nachweis,
    ordner,
)

from voxwerk import cli
from voxwerk.config.bibliothek import (
    Optimierungsvorgaben,
    optimierung_als_daten,
    optimierung_aus_daten,
    vergleiche_optimierung,
)
from voxwerk.projekt import _knickschritt
from voxwerk.report.bericht import Bericht, _knicken_in_bericht, als_html
from voxwerk.report.kurzbericht import baue_kurzbericht
from voxwerk.strength.knickbild import lies_knickformen, schreibe_knickformen
from voxwerk.ui import sprache
from voxwerk.validation.am_netz import Netznachweis
from voxwerk.validation.knicken import Knickbefund, Knickfall

DRUCK = _kraft(name="druck", kraft_N=[-2000, 0, 0], auswahl=RECHTS)
ZUG = _kraft(name="zug", kraft_N=[2000, 0, 0], auswahl=RECHTS, lastfall=2)


def _rechne(ordner, kraefte, feld=None, **weitere):  # noqa: F811
    return _nachweis(ordner, FEST, kraefte, zusatz={"knicken": True, "knickfeld": feld}, **weitere)


def test_ohne_auftrag_keine_rechnung(ordner):  # noqa: F811
    assert _nachweis(ordner, FEST, [DRUCK]).knicken is None


def test_balken_unter_druck_und_zug(ordner):  # noqa: F811
    """Druck knickt nach Euler, Zug nicht; das Feld hat je Lastfall eine Form."""
    feld: dict = {}
    e = _rechne(ordner, [DRUCK, ZUG], feld)
    druck, zug = e.knicken.faelle
    p = np.pi**2 * E1 * B * H**3 / 12 / (4 * L**2)
    p /= 1 + p / (5 / 6 * G13 * B * H)
    assert druck.faktor * 2000 == pytest.approx(p, rel=0.02)
    assert druck.ort_mm[0] == pytest.approx(L)
    assert zug.faktor is None and zug.ort_mm is None
    assert e.knicken.kleinster is druck
    assert feld["formen"].shape == (2, len(feld["knoten"]), 3)
    assert np.linalg.norm(feld["formen"][0], axis=1).max() == pytest.approx(1.0, abs=1e-6)
    assert not feld["formen"][1].any()


def test_nachweis_und_resonanz_bleiben_gleich(ordner):  # noqa: F811
    ohne = _nachweis(ordner, FEST, [DRUCK], zusatz={"resonanzen": 2})
    mit = _nachweis(ordner, FEST, [DRUCK], zusatz={"resonanzen": 2, "knicken": True})
    assert mit.auslastung_netz == ohne.auslastung_netz
    assert mit.verformungen == ohne.verformungen
    assert mit.resonanz.schwingungen == ohne.resonanz.schwingungen


def test_scheitert_es_bleibt_der_nachweis_stehen(ordner, monkeypatch):  # noqa: F811
    def wirf(*_a, **_k):
        raise RuntimeError("kein Ergebnis")

    monkeypatch.setattr("voxwerk.validation.knicken.rechne_knicken", wirf)
    feld: dict = {}
    e = _rechne(ordner, [DRUCK], feld)
    assert e.gelaufen and e.verformungen and not feld
    assert e.knicken.hinweis == "kein Ergebnis" and e.knicken.kleinster is None


# --- Urteil und Bericht ----------------------------------------------------------------------


def _befund(*faktoren) -> Knickbefund:
    return Knickbefund(
        tuple(
            Knickfall(str(i), f, None if f is None else (1.0, 2.0, 3.0))
            for i, f in enumerate(faktoren, start=1)
        )
    )


@pytest.mark.parametrize(
    ("befund", "zustand"),
    [
        (_befund(0.99, 5.0), "beanstandet"),
        (_befund(1.0, 5.0), "bestanden"),
        (_befund(2.5), "bestanden"),
        (_befund(None), "bestanden"),
        (Knickbefund(hinweis="Speicher"), "nicht_ausfuehrbar"),
    ],
)
def test_das_urteil_beanstandet_nur_unter_eins(befund, zustand):
    assert _knickschritt(befund).zustand == zustand


def _bericht(befund) -> str:
    b = Bericht(titel="Probe")
    _knicken_in_bericht(b, Netznachweis(knicken=befund))
    return als_html(b)


def test_der_bericht_nennt_faktor_und_abstand():
    text = _bericht(_befund(0.8, 2.5, 7.0, None))
    assert "Knickfaktor im Lastfall 1" in text and "über 100" in text
    assert text.count("knickt schon unter der angegebenen Last") == 1
    assert text.count("Wenig Abstand") == 1
    assert "Ort x 1,0, y 2,0, z 3,0 mm" in text
    b = Bericht(titel="Probe")
    _knicken_in_bericht(b, Netznachweis())
    assert not b.abschnitte
    assert "nicht gerechnet" in _bericht(Knickbefund(hinweis="Grund"))


def test_der_kurzbericht_nennt_den_kleinsten():
    text = als_html(baue_kurzbericht(_angaben(knicken=_befund(66.2, 9.5))))
    assert "kleinster Knickfaktor" in text and "9,50" in text and "66,2" not in text
    assert "über 100" in als_html(baue_kurzbericht(_angaben(knicken=_befund(None))))
    assert "Knickfaktor" not in als_html(baue_kurzbericht(_angaben()))


def test_auf_englisch_bleibt_nichts_deutsch():
    sprache.setze_sprache("en")
    try:
        text = _bericht(_befund(0.8, 2.5, None))
        kurz = als_html(baue_kurzbericht(_angaben(knicken=_befund(9.5))))
    finally:
        sprache.setze_sprache("de")
    assert "Buckling factor in load case 1" in text and "over 100" in text
    assert "lowest buckling factor" in kurz
    rumpf = re.sub(r"<style>.*?</style>", "", text, flags=re.S)
    assert not re.search(r"[äöüß]|[Kk]nick|Lastfall|Bauteil", rumpf)


# --- Datei, Einstellungen, Kommandozeile -----------------------------------------------------


def test_die_datei_gibt_dasselbe_zurueck(tmp_path):
    datei = tmp_path / "knicken.npz"
    formen = np.random.default_rng(0).normal(size=(2, 4, 3)).astype(np.float32)
    netz = (np.eye(4)[:, :3], [[0, 1, 2, 3]])
    schreibe_knickformen(datei, *netz, ["1", "1 (Gegenrichtung)"], [66.2, None], formen)
    feld = lies_knickformen(datei)
    assert feld.lastfaelle == ("1", "1 (Gegenrichtung)") and feld.faktoren == (66.2, None)
    np.testing.assert_array_equal(feld.formen, formen)
    with pytest.raises(ValueError, match="je Lastfall"):
        schreibe_knickformen(datei, *netz, ["1"], [66.2, None], formen)
    with pytest.raises(ValueError, match="gibt es nicht"):
        lies_knickformen(tmp_path / "fehlt.npz")


def _vorgaben(**felder) -> Optimierungsvorgaben:
    return Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True, **felder)


def test_knicken_und_frequenzgrenze_ueberstehen_die_datei():
    daten = optimierung_als_daten(_vorgaben())
    assert "knicken" not in daten and "resonanz_bis_Hz" not in daten
    voll = _vorgaben(resonanz_bis_Hz=500.0, knicken=True)
    daten = yaml.safe_load(yaml.safe_dump(optimierung_als_daten(voll)))
    assert optimierung_aus_daten(daten, "x") == voll
    felder = [a.feld for a in vergleiche_optimierung(voll, _vorgaben())]
    assert felder == ["Resonanzfrequenzen bis", "Knicken"]


@pytest.mark.parametrize(
    "felder",
    [
        {"resonanz_bis_Hz": -1.0},
        {"resonanz_bis_Hz": float("nan")},
        {"resonanz_bis_Hz": True},
        {"resonanz_bis_Hz": 500.0, "resonanzfrequenzen": 6},
        {"knicken": 1},
    ],
)
def test_unbrauchbare_angaben_werden_abgelehnt(felder):
    with pytest.raises(ValueError, match="resonanz_bis_Hz|knicken"):
        _vorgaben(**felder)


def test_die_kommandozeile_reicht_beides_weiter(tmp_path, monkeypatch):
    gerufen: list[dict] = []
    monkeypatch.setattr(cli, "rechne_projekt", lambda *_a, **k: gerufen.append(k) or 0)
    monkeypatch.setattr(cli, "_werte_in_den_lauf", lambda _args, _ordner: None)
    ziel = str(tmp_path / "x.yaml")
    cli.haupt(["rechne", ziel, "--still"])
    cli.haupt(["rechne", ziel, "--still", "--knicken", "--resonanz-bis", "500"])
    assert [(k["knicken"], k["resonanz_bis_Hz"]) for k in gerufen] == [(False, 0.0), (True, 500.0)]
