# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Punktmassen und Beschleunigungen (Nutzer, 21.12.2026; docs/konzept.md, "Lager und Lasten").

Maßstab ist die Fernkraft, die ein Nutzer von Hand ausrechnet.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
import yaml

from voxwerk.config import lies_konfiguration
from voxwerk.config.lesen import (
    ALLE_LASTFAELLE,
    BeschleunigungAngabe,
    FliehkraftAngabe,
    KraftAngabe,
    SchwerkraftAngabe,
    beschleunigungen_je_lastfall,
    gegenlastfaelle,
    wirkende_kraefte,
)
from voxwerk.config.schreiben import als_daten, schreibe_konfiguration
from voxwerk.fem.lasten import vielfache_lasten
from voxwerk.geometry_in.aufbau import baue_aufgabe

BEISPIEL = "examples/x_achse_test.yaml"
G = 9.80665
UNTEN = np.array([0.0, 0.0, -1.0])


@pytest.fixture(scope="module")
def grund():
    return replace(lies_konfiguration(BEISPIEL), voxelgroesse_mm=2.5)


@pytest.fixture(scope="module")
def motor(grund):
    a = grund.kraefte[0]
    return KraftAngabe(
        name="motor",
        lastfall=ALLE_LASTFAELLE,
        auswahl=a.auswahl,
        weitere_auswahlen=a.weitere_auswahlen,
        kraft_N=np.zeros(3),
        moment_Nmm=np.zeros(3),
        angriffspunkt_mm=np.array([10.0, 5.0, 25.0]),
        masse_g=60.0,
    )


def _b(wert_g=10.0, richtung=UNTEN, lastfall=1, gegenanteil=None, name="b"):
    return BeschleunigungAngabe(
        name=name,
        lastfall=lastfall,
        richtung=np.asarray(richtung, dtype=float),
        wert_g=wert_g,
        gegenanteil=gegenanteil,
    )


def _sw(lastfall=ALLE_LASTFAELLE):
    return SchwerkraftAngabe(lastfall=lastfall, richtung=UNTEN)


def _nur(grund, motor, *beschleunigungen, **weiteres):
    return replace(grund, kraefte=(motor,), beschleunigungen=beschleunigungen, **weiteres)


# --- Welche Lasten entstehen ------------------------------------------------------------------ #


def test_die_masse_wirkt_als_fernkraft(grund, motor):
    (k,) = wirkende_kraefte(_nur(grund, motor, _b()))
    np.testing.assert_allclose(k.kraft_N, [0.0, 0.0, -0.060 * 10 * G])
    np.testing.assert_allclose(k.angriffspunkt_mm, motor.angriffspunkt_mm)
    assert (k.lastfall, k.masse_g) == (1, None)


def test_sie_wirkt_in_jedem_lastfall_mit_beschleunigung(grund, motor):
    a = grund.kraefte[0]
    k = replace(
        grund,
        kraefte=(a, motor),
        beschleunigungen=(_b(lastfall=2, richtung=[1.0, 0.0, 0.0], wert_g=3.0),),
    )
    assert k.lastfaelle == (1, 2)
    assert [(x.name, x.lastfall) for x in wirkende_kraefte(k)] == [(a.name, 1), ("motor", 2)]
    alle = replace(k, schwerkraft=_sw())
    im = {x.lastfall: x.kraft_N for x in wirkende_kraefte(alle) if x.name == "motor"}
    np.testing.assert_allclose(im[1], [0, 0, -0.060 * G])
    np.testing.assert_allclose(im[2], [0.060 * 3 * G, 0, -0.060 * G])


def test_gegenrichtung_kehrt_die_beschleunigung_um_die_schwerkraft_nicht(grund, motor):
    k = _nur(grund, motor, _b(gegenanteil=0.5), schwerkraft=_sw())
    assert gegenlastfaelle(k) == {1: 2}
    a = beschleunigungen_je_lastfall(k)
    np.testing.assert_allclose(a[1][0] * a[1][1], [0, 0, -11 * G])
    np.testing.assert_allclose(a[2][0] * a[2][1], [0, 0, 4 * G], atol=1e-12)
    im = {x.lastfall: x.kraft_N for x in wirkende_kraefte(k)}
    np.testing.assert_allclose(im[2], [0, 0, 0.060 * 4 * G], atol=1e-12)


def test_nur_schwerkraft_mit_punktmasse_ist_ein_lastfall(grund, motor):
    k = _nur(grund, motor, schwerkraft=_sw())
    assert k.lastfaelle == (1,)
    np.testing.assert_allclose(wirkende_kraefte(k)[0].kraft_N, [0, 0, -0.060 * G])


def test_fliehkraft_auf_die_punktmasse(grund, motor):
    fl = FliehkraftAngabe(
        lastfall=1,
        achse_punkt_mm=np.array([0.0, 0.0, 99.0]),
        achse_richtung=np.array([0.0, 0.0, 1.0]),
        drehzahl_U_min=3000.0,
    )
    (k,) = wirkende_kraefte(_nur(grund, motor, fliehkraft=fl))
    w = 2 * np.pi * 3000 / 60
    # m in kg, r in m
    np.testing.assert_allclose(k.kraft_N, 0.060 * w**2 * np.array([0.010, 0.005, 0.0]), atol=1e-12)


def test_ohne_neue_angaben_bleibt_alles(grund):
    assert wirkende_kraefte(grund) == grund.kraefte
    sw = SchwerkraftAngabe(lastfall=2, richtung=UNTEN)
    a = beschleunigungen_je_lastfall(replace(grund, schwerkraft=sw))
    assert list(a) == [2] and a[2][0] is sw.richtung and a[2][1] == sw.beschleunigung_m_s2


# --- Voxelmodell ------------------------------------------------------------------------------ #


def test_aufbau_gleich_der_von_hand_gerechneten_fernkraft(grund, motor):
    fall = baue_aufgabe(_nur(grund, motor, _b())).aufgabe.lastfaelle[0]
    hand = replace(motor, lastfall=1, masse_g=None, kraft_N=np.array([0.0, 0.0, -0.060 * 10 * G]))
    sw = replace(_sw(1), beschleunigung_m_s2=10 * G)
    erwartet = baue_aufgabe(replace(grund, kraefte=(hand,), schwerkraft=sw)).aufgabe.lastfaelle[0]
    np.testing.assert_allclose(fall.kraft_N, erwartet.kraft_N, atol=1e-12)
    np.testing.assert_allclose(fall.einleitung_N, erwartet.einleitung_N, atol=1e-12)


def test_summe_und_moment_stimmen(grund, motor):
    aufbau = baue_aufgabe(_nur(grund, motor, _b(richtung=[1.0, 0.0, 0.0])))
    fall, system = aufbau.aufgabe.lastfaelle[0], aufbau.system
    f = fall.einleitung_N.reshape(-1, 3)
    x = aufbau.aufgabe.gitter.knotenkoordinaten()
    kraft = system.richtung_hin(np.array([0.060 * 10 * G, 0.0, 0.0]))
    np.testing.assert_allclose(f.sum(0), kraft, atol=1e-10)
    ort = system.punkt_hin(motor.angriffspunkt_mm)
    np.testing.assert_allclose(np.cross(x, f).sum(0), np.cross(ort, kraft), atol=1e-8)


def test_gegenrichtung_ohne_schwerkraft_ist_ein_vielfaches(grund, motor):
    hin, her = baue_aufgabe(_nur(grund, motor, _b(gegenanteil=0.5))).aufgabe.lastfaelle
    np.testing.assert_allclose(her.kraft_N, -0.5 * hin.kraft_N, atol=1e-12)
    assert her.gegen_zu == 1
    teil = np.linspace(0.1, 1.0, hin.volumenlast.shape[1])
    assert vielfache_lasten([hin.kraft_bei(teil), her.kraft_bei(teil)])[1] == (
        0,
        pytest.approx(-0.5),
    )


def test_ableitung_mit_masse_beschleunigung_und_gegenrichtung(grund, motor):
    """Nachgiebigkeit über beide Richtungen gegen den Differenzenquotienten."""
    from voxwerk.fem.operator import (
        erzeuge_operator,
        nachgiebigkeit_aus_loesungen,
        simp_skalierung,
    )
    from voxwerk.material import steifigkeit

    k = _nur(grund, motor, _b(wert_g=200.0, gegenanteil=0.5), schwerkraft=_sw())
    a = baue_aufgabe(replace(k, voxelgroesse_mm=4.0)).aufgabe
    op = erzeuge_operator(
        a.gitter, steifigkeit(a.material.steifigkeit), a.gesperrte_dofs, aktiv=~a.zonen.leer
    )
    rng = np.random.default_rng(3)
    rho = np.where(a.zonen.leer, 0.0, rng.uniform(0.4, 1.0, a.gitter.nel))

    def nachgiebigkeit(dichte):
        skalierung = simp_skalierung(dichte)
        lasten = [fall.kraft_bei(dichte) for fall in a.lastfaelle]
        u = [op.loese(skalierung, f) for f in lasten]
        volumen = [fall.volumenlast for fall in a.lastfaelle]
        return nachgiebigkeit_aus_loesungen(op, dichte, lasten, u, volumen=volumen)

    _, ableitung = nachgiebigkeit(rho)[:2]
    aktiv = np.flatnonzero(~a.zonen.leer)
    for e in rng.choice(aktiv, 5, replace=False):
        h = 1e-5
        plus, minus = rho.copy(), rho.copy()
        plus[e] += h
        minus[e] -= h
        assert ableitung[e] == pytest.approx(
            (nachgiebigkeit(plus)[0] - nachgiebigkeit(minus)[0]) / (2 * h), rel=1e-4
        )


# --- Lesen, Schreiben, Meldungen -------------------------------------------------------------- #


def _lies(tmp_path, grund, aendere):
    daten = als_daten(grund, tmp_path)
    aendere(daten)
    daten["bauraum"]["datei"] = str(grund.bauraum_datei)
    pfad = tmp_path / "k.yaml"
    pfad.write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
    return lies_konfiguration(pfad)


def test_schreiben_und_lesen(tmp_path, grund, motor):
    k = _nur(
        grund,
        motor,
        _b(gegenanteil=0.5, name="abfangen"),
        _b(lastfall=2, richtung=[1.0, 0, 0], name="quer"),
        schwerkraft=_sw(),
    )
    pfad = schreibe_konfiguration(tmp_path / "k.yaml", k)
    daten = yaml.safe_load(pfad.read_text(encoding="utf-8"))
    assert daten["punktmassen"][0]["masse_g"] == 60
    assert daten["schwerkraft"]["lastfall"] == "alle"
    assert "kraefte" not in daten or daten["kraefte"] == []
    neu = lies_konfiguration(pfad)
    assert neu.lastfaelle == (1, 2)
    assert als_daten(neu, tmp_path) == als_daten(k, tmp_path)
    assert neu.schwerkraft.lastfall == ALLE_LASTFAELLE
    np.testing.assert_allclose(neu.kraefte[0].angriffspunkt_mm, [10, 5, 25])


def test_alte_dateien_bekommen_keine_neuen_felder(grund):
    daten = als_daten(grund)
    assert "punktmassen" not in daten and "beschleunigungen" not in daten


def _punktmasse(daten, **weiteres):
    daten["punktmassen"] = [
        {
            "name": "motor",
            "masse_g": 60,
            "schwerpunkt_mm": [0, 0, 25],
            "auswahl": daten["kraefte"][0]["auswahl"],
            **weiteres,
        }
    ]


def _besch(**weiteres):
    return {"name": "b", "lastfall": 1, "richtung": [0, 0, -1], "wert_g": 5, **weiteres}


def _masse_null(d):
    _punktmasse(d, masse_g=0)
    d["beschleunigungen"] = [_besch()]


def _ohne_schwerpunkt(d):
    _punktmasse(d)
    del d["punktmassen"][0]["schwerpunkt_mm"]


def _ohne_wirkung(d):
    _punktmasse(d)


def _wert_negativ(d):
    d["beschleunigungen"] = [_besch(wert_g=-5)]


def _ohne_kraft(d):
    d["beschleunigungen"] = [_besch(lastfall=4)]


def _aufgehoben(d):
    _punktmasse(d)
    d["kraefte"] = []
    d["schwerkraft"] = {"lastfall": "alle", "richtung": [0, 0, -1]}
    d["beschleunigungen"] = [_besch(wert_g=1, richtung=[0, 0, 1])]


def _luecke(d):
    _punktmasse(d)
    d["beschleunigungen"] = [_besch(lastfall=5)]


def _doppelt(d):
    d["beschleunigungen"] = [_besch(), _besch()]


@pytest.mark.parametrize(
    ("aendere", "text"),
    [
        (_masse_null, "masse_g"),
        (_ohne_schwerpunkt, "schwerpunkt_mm"),
        (_ohne_wirkung, "keine Wirkung"),
        (_wert_negativ, "wert_g"),
        (_ohne_kraft, "weder eine Kraft noch"),
        (_aufgehoben, "heben sich"),
        (_luecke, "fortlaufend"),
        (_doppelt, "Doppelte Namen"),
    ],
)
def test_meldungen(tmp_path, grund, aendere, text):
    with pytest.raises(ValueError, match=text):
        _lies(tmp_path, grund, aendere)


# --- Netz und Zwischenspeicher ---------------------------------------------------------------- #


def test_am_netz_dieselben_summen():
    """Punktmasse und Bauteil am Netz: zusammen (m + Bauteilmasse) a, auch in Gegenrichtung."""
    from types import SimpleNamespace

    from test_nachweis_am_netz import TestDieRandbedingungen, _ebene

    from voxwerk.validation.am_netz import randbedingungen_am_netz
    from voxwerk.validation.tetraeder_fe import doflagen

    hilfe = TestDieRandbedingungen()
    basis = hilfe._basis()  # 20 x 10 x 10 mm
    k = hilfe._konfiguration()
    ort = np.array([30.0, 2.0, 7.0])
    k.kraefte = (
        KraftAngabe(
            name="motor",
            lastfall=ALLE_LASTFAELLE,
            auswahl=_ebene((20, 0, 0), (1, 0, 0)),
            kraft_N=np.zeros(3),
            moment_Nmm=np.zeros(3),
            angriffspunkt_mm=ort,
            masse_g=60.0,
        ),
    )
    k.beschleunigungen = (_b(gegenanteil=0.5),)
    k.schwerkraft = _sw()
    k.material = SimpleNamespace(dichte_t_mm3=1.24e-9)
    _, lasten = randbedingungen_am_netz(k, hilfe._system(), basis, toleranz_mm=0.3)
    assert sorted(lasten) == [1, 2]
    bauteil_kg = 2000.0 * 1.24e-6
    punkte = doflagen(basis)[::3]
    for nummer, g in ((1, 11.0), (2, -4.0)):
        f = lasten[nummer].reshape(-1, 3)
        np.testing.assert_allclose(f.sum(0), (0.060 + bauteil_kg) * g * G * UNTEN, atol=1e-9)
        moment = np.cross(ort, 0.060 * g * G * UNTEN) + np.cross(
            [10.0, 5.0, 5.0], bauteil_kg * g * G * UNTEN
        )
        np.testing.assert_allclose(np.cross(punkte, f).sum(0), moment, atol=1e-7)


def test_der_zwischenspeicher_unterscheidet_masse_und_beschleunigung(grund, motor):
    from voxwerk.validation.netzspeicher import schluessel_original

    a = baue_aufgabe(_nur(grund, motor, _b()))

    def schluessel(k):
        return schluessel_original(k, a.aufgabe, a.system, 1.0)

    werte = {
        schluessel(_nur(grund, motor, _b())),
        schluessel(_nur(grund, motor, _b(wert_g=5.0))),
        schluessel(_nur(grund, replace(motor, masse_g=61.0), _b())),
    }
    assert len(werte) == 3


class TestVerbindetStarr:
    """Der Haken wirkt nur auf die Resonanzfrequenzen (Nutzer, 22.12.2026)."""

    def test_uebersteht_die_datei_und_fehlt_ohne_haken(self, grund, motor, tmp_path):
        for starr in (False, True):
            massen = (*grund.kraefte, replace(motor, verbindet_starr=starr))
            k = replace(grund, kraefte=massen, beschleunigungen=(_b(),))
            (eintrag,) = als_daten(k)["punktmassen"]
            assert eintrag.get("verbindet_starr") == (True if starr else None)
            pfad = tmp_path / f"{starr}.yaml"
            schreibe_konfiguration(pfad, k)
            assert lies_konfiguration(pfad).kraefte[-1].verbindet_starr is starr

    @pytest.mark.parametrize("wert", ["ja", 1, None])
    def test_nur_wahrheitswerte(self, grund, motor, tmp_path, wert):
        pfad = tmp_path / "x.yaml"
        schreibe_konfiguration(pfad, replace(grund, kraefte=(*grund.kraefte, motor)))
        daten = yaml.safe_load(pfad.read_text(encoding="utf-8"))
        daten["punktmassen"][0]["verbindet_starr"] = wert
        pfad.write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
        with pytest.raises(ValueError, match="verbindet_starr.*true oder false"):
            lies_konfiguration(pfad)

    def test_ein_fertiger_lauf_bleibt_gueltig(self, grund, motor, tmp_path):
        """„Neu fertigstellen“ geht nach dem Setzen des Hakens ohne neue Optimierung."""
        from voxwerk.projekt import _aufgaben_hash

        werte = []
        for i, m in enumerate(
            (motor, replace(motor, verbindet_starr=True), replace(motor, masse_g=61.0))
        ):
            pfad = tmp_path / f"{i}.yaml"
            schreibe_konfiguration(pfad, replace(grund, kraefte=(*grund.kraefte, m)))
            werte.append(_aufgaben_hash(pfad))
        assert werte[0] == werte[1] != werte[2]
