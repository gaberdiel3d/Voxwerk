# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Verformungsgrenze von der Eingabe bis zum Urteil (Nutzer, 23.12.2026).

Die Bedingung selbst prüft `test_verformungsbedingung.py`. Hier: Datei, Gradient durch die ganze
Entwurfskette (vor und nach der Umschaltung auf b1n), Lauf, Vorabprüfung, Empfehlung, Nachweis am
Netz, Urteil, Bericht, Weiterrechnen und Fenster.
"""

from __future__ import annotations

import re
from dataclasses import replace

import numpy as np
import pytest
from test_config_schreiben import BEISPIEL, hin_und_zurueck
from test_kurzbericht import _angaben
from test_lagerkraefte import (  # noqa: F401  (ordner ist eine Fixture)
    E1,
    FEST,
    B,
    H,
    L,
    _kraft,
    _nachweis,
    ordner,
)
from test_mindestgroesse_b1n import SCHNELL, umgeschaltet
from test_mindestgroesse_b1n import aufgabe as platte
from test_weiterrechnen import TestImFenster as _Fenster
from test_weiterrechnen import TestImProjekt as _Projekt
from test_weiterrechnen import _empfehlung, anwendung, fenster  # noqa: F401  (Fixtures)

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.core import Lastfall
from voxwerk.core.problem import Zielvorgabe
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale, fuehre_lauf_aus
from voxwerk.optimize.nachrechnung import (
    VERFORMUNG_SICHERHEIT,
    Verformungsempfehlung,
    empfehle_bei_verformung,
    lies_verformungsempfehlung,
    pruefe_verformungsziel,
    verformung_vollstaendig_gefuellt,
)
from voxwerk.optimize.robust import RobusteFormulierung
from voxwerk.optimize.schleife import Konstanten, zulaessigkeit
from voxwerk.projekt import _verformungsschritt
from voxwerk.report.bericht import Bericht, _verformung_in_bericht, als_html
from voxwerk.report.kurzbericht import baue_kurzbericht
from voxwerk.ui import sprache
from voxwerk.urteil import Gesamturteil, schreibe_status
from voxwerk.validation.am_netz import Netznachweis
from voxwerk.validation.lagerkraefte import Verformung


def _mit_grenze(grenze_mm: float, reduktion: float = 60.0, **zusatz):
    """Der Kragarm mit zwei Lastfällen; der zweite ist die halbe Gegenrichtung des ersten."""
    a = platte(**zusatz)
    kraft = np.asarray(a.lastfaelle[0].kraft_N)
    quer = np.roll(kraft, 1)
    return replace(
        a,
        lastfaelle=(Lastfall(1, kraft), Lastfall(2, -0.5 * kraft), Lastfall(3, 0.3 * quer)),
        ziel=Zielvorgabe(reduktion, verformung_mm=grenze_mm),
    )


# --- Datei -------------------------------------------------------------------------------------


def test_die_grenze_uebersteht_die_datei(tmp_path):
    k = lies_konfiguration(BEISPIEL)
    assert k.ziel.verformung_mm is None
    ziel = replace(k.ziel, verformung_mm=0.2, verformung_im_lauf_mm=0.143)
    neu = hin_und_zurueck(replace(k, ziel=ziel), tmp_path).ziel
    assert neu == ziel
    vorgabe = neu.zu_zielvorgabe(1.0)
    assert (vorgabe.verformung_mm, vorgabe.verformung_rechenwert_mm) == (0.2, 0.143)


def test_ohne_grenze_steht_nichts_in_der_datei(tmp_path):
    hin_und_zurueck(lies_konfiguration(BEISPIEL), tmp_path)
    assert "verformung" not in (tmp_path / "lauf.yaml").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "felder",
    [
        {"verformung_mm": 0.0},
        {"verformung_mm": float("inf")},
        {"verformung_im_lauf_mm": 0.1},
        {"verformung_mm": 0.1, "verformung_im_lauf_mm": 0.2},
    ],
)
def test_unbrauchbare_grenzen(felder):
    with pytest.raises(ValueError, match="Verformungsgrenze"):
        Zielvorgabe(50.0, **felder)


# --- Gradient und Lauf -------------------------------------------------------------------------


@pytest.mark.parametrize("robust", [False, True])
def test_gradient_durch_die_ganze_kette(robust):
    a = _mit_grenze(0.05)
    f = baue_funktionale(a, baue_entwurfskette(a, beta_start=4.0), verfahren="direkt")
    formulierung = f
    if robust:
        formulierung = RobusteFormulierung(f, a.ziel.verbleibender_anteil, Konstanten())
        umgeschaltet(formulierung)
    rng = np.random.default_rng(11)
    x = np.clip(0.75 + 0.15 * rng.standard_normal(a.zonen.n_aktiv), 0.1, 0.95)
    formulierung.auswerten(x, 3.0, nachfuehren=True)
    w0 = formulierung.auswerten(x, 3.0, nachfuehren=False)
    assert len(w0.verformung) == len(w0.d_verformung) == 3
    assert w0.verformung[1].wert == pytest.approx(0.5 * w0.verformung[0].wert)
    h = 1e-6
    for _ in range(2):
        d = rng.standard_normal(x.size)
        auf = formulierung.auswerten(x + h * d, 3.0, nachfuehren=False)
        ab = formulierung.auswerten(x - h * d, 3.0, nachfuehren=False)
        for k in range(3):
            quotient = (auf.verformung[k].wert - ab.verformung[k].wert) / (2 * h)
            assert float(w0.d_verformung[k] @ d) == pytest.approx(quotient, rel=1e-5)


@pytest.fixture(scope="module")
def rechne():
    """Zwei Lastfälle; der mit der größeren Verformung zählt in der Nachgiebigkeit kaum."""
    a = platte()
    kraft = np.asarray(a.lastfaelle[0].kraft_N)
    faelle = (Lastfall(1, kraft, gewicht=0.02), Lastfall(2, np.roll(kraft, 1), gewicht=0.98))

    def lauf(grenze_mm: float):
        aufgabe = replace(
            a, lastfaelle=faelle, ziel=Zielvorgabe(60.0, verformung_mm=float(grenze_mm))
        )
        return zulaessigkeit(
            fuehre_lauf_aus(
                aufgabe,
                konstanten=Konstanten(max_iterationen=100, **SCHNELL),
                verfahren="direkt",
                mindestgroesse_robust=False,
            )
        )

    return lauf


@pytest.fixture(scope="module")
def frei_mm(rechne) -> float:
    """Sehr weite Grenze: Die Bedingung ist nie aktiv, gemessen wird trotzdem."""
    return rechne(100.0).verformung_mm


def test_der_lauf_haelt_die_grenze_ein(rechne, frei_mm):
    z = rechne(0.93 * frei_mm)
    assert z.verformung_grenze_mm == pytest.approx(0.93 * frei_mm)
    assert z.verformung_eingehalten and z.masse_eingehalten and z.zulaessig
    assert z.verformung_mm < 0.95 * frei_mm


def test_unerreichbar_geht_die_bestellte_reduktion_vor(rechne, frei_mm):
    """Ohne `VERFORMUNG_GEWICHT` nahm der Lauf hier 12 % mehr Masse."""
    z = rechne(0.7 * frei_mm)
    assert z.verformung_eingehalten is False
    assert z.masse_eingehalten
    assert z.verformung_mm < frei_mm


# --- Vorabprüfung ------------------------------------------------------------------------------


def test_eine_unerreichbare_grenze_bricht_vor_dem_lauf_ab():
    a = _mit_grenze(1.0)
    voll = verformung_vollstaendig_gefuellt(a)
    assert pruefe_verformungsziel(a) == ""
    weit_weg = replace(a, ziel=replace(a.ziel, verformung_mm=0.8 * voll))
    with pytest.raises(ValueError, match="nicht erreichbar"):
        pruefe_verformungsziel(weit_weg)
    # Knapp daneben entscheidet das Netz: Das Voxelmodell kann nachgiebiger sein (Halter1).
    knapp = replace(a, ziel=replace(a.ziel, verformung_mm=0.9 * voll))
    assert "wahrscheinlich nicht erreichbar" in pruefe_verformungsziel(knapp)
    assert pruefe_verformungsziel(replace(a, ziel=Zielvorgabe(60.0))) == ""


# --- Empfehlung --------------------------------------------------------------------------------


class TestEmpfehlung:
    def test_eingehalten_oder_ohne_grenze_gibt_es_keine(self):
        a = _mit_grenze(0.2, 40.0)
        assert empfehle_bei_verformung(a, 0.2, 0.15, True) is None
        ohne = replace(a, ziel=Zielvorgabe(40.0))
        assert empfehle_bei_verformung(ohne, 9.0, 0.15, True) is None

    def test_das_netz_ist_nachgiebiger_als_der_lauf(self):
        """Die Messung am Motorhalter: 0,2 im Lauf, 0,279 am Netz."""
        e = empfehle_bei_verformung(_mit_grenze(0.2, 40.0), 0.279, 0.2, True)
        assert e.im_lauf_mm == pytest.approx(0.2 / (0.279 / 0.2) * VERFORMUNG_SICHERHEIT)
        assert e.reduktion_empfohlen == 40
        assert "strenger" in e.text() and "0,279 mm" in e.text()
        assert "Rundung" not in e.text()

    def test_bei_grossem_unterschied_nennt_der_text_die_rundung(self):
        """Motorhalter, 1 mm Voxel: 0,133 im Lauf, 0,635 am Netz."""
        e = empfehle_bei_verformung(_mit_grenze(0.2, 40.0), 0.635, 0.133, True)
        assert "kleinere Rundung" in e.text()
        sprache.setze_sprache("en")
        try:
            assert not re.search(r"[äöüß]|Rundung|Bauteil", sprache.uebersetze(e.text()))
        finally:
            sprache.setze_sprache("de")

    def test_nie_strenger_als_das_volle_bauteil(self):
        """Motorhalter, 30.12.2026: verlangt wären 0,092, voll gefüllt sind es 0,114."""
        e = Verformungsempfehlung(0.444, 0.35, 0.0918, 50.0, 50, "motor", "Grad")
        neu = e.nicht_unter(0.114 / 0.35)
        assert neu.im_lauf_mm == pytest.approx(1.1 * 0.114)
        assert neu.reduktion_empfohlen < 50 and "kleinere Rundung" in neu.text()
        assert e.nicht_unter(0.1) == e

    def test_geht_es_nicht_strenger_hilft_nur_material(self):
        """Halter1, 30.12.2026: 0,588 am Netz, erlaubt 0,54, voll gefüllt 0,512 Grad."""
        e = Verformungsempfehlung(0.588, 0.54, 0.472, 40.0, 40, "kraft1", "Grad")
        neu = e.nicht_unter(0.512 / 0.54)
        assert neu.strenge == 1.0 and neu.reduktion_empfohlen < 40
        assert "strenger" not in neu.text() and "Empfohlen sind" in neu.text()

    def test_hielt_schon_der_lauf_nicht_braucht_es_material(self):
        e = empfehle_bei_verformung(_mit_grenze(0.2, 40.0), 0.3, 0.3, False)
        assert e.reduktion_empfohlen < 40
        assert e.im_lauf_mm == pytest.approx(0.2)
        assert "Empfohlen sind" in e.text()

    def test_im_status_hin_und_zurueck(self, tmp_path):
        e = Verformungsempfehlung(0.279, 0.2, 0.14, 40.0, 40)
        schreibe_status(tmp_path / "status.json", Gesamturteil(), None, e.als_json())
        assert lies_verformungsempfehlung(tmp_path) == e
        schreibe_status(tmp_path / "status.json", Gesamturteil())
        assert lies_verformungsempfehlung(tmp_path) is None


# --- Nachweis, Urteil, Bericht -----------------------------------------------------------------


def test_am_netz_zaehlen_die_lastflaechen(ordner):  # noqa: F811
    """Einzellast in der Mitte der Oberseite: Am freien Ende ist die Verformung größer."""
    ecken = [[30.0, 0.0, H], [50.0, 0.0, H], [50.0, B, H], [30.0, B, H]]
    mitte = {"flaechenstueck": {"eckpunkte_mm": ecken, "dreiecke": [[0, 1, 2], [0, 2, 3]]}}
    kraft = [_kraft(auswahl=mitte, kraft_N=[0, 0, -20])]
    ziel = {"gewichtsreduktion": {"prozent": 50}, "verformung_mm": 0.5}
    e = _nachweis(ordner, FEST, kraft, ziel=ziel)
    v = e.verformung_an_lasten
    assert v.an_lasten_mm < 0.8 * v.groesste_mm
    assert v.ort_mm[0] == pytest.approx(L) and 30.0 <= v.ort_lasten_mm[0] <= 50.0
    biegung = 20 * 50.0**3 / (3 * E1 * B * H**3 / 12)
    assert v.an_lasten_mm == pytest.approx(biegung, rel=0.35)
    assert _nachweis(ordner, FEST, kraft).verformung_an_lasten is None


V = Verformung("2", 0.41, (111.7, 0.2, 14.0), 0.28, (1.0, 2.0, 3.0))


@pytest.mark.parametrize(
    ("nachweis", "grenze", "zustand"),
    [
        (Netznachweis(verformungen=(V,)), 0.28, "bestanden"),
        (Netznachweis(verformungen=(V,)), 0.2, "beanstandet"),
        (Netznachweis(grund="abgewählt"), 0.2, "nicht_ausfuehrbar"),
    ],
)
def test_das_urteil(nachweis, grenze, zustand):
    schritt = _verformungsschritt(nachweis, grenze)
    assert schritt.zustand == zustand
    if zustand == "beanstandet":
        assert "0,280 mm im Lastfall 2, erlaubt sind 0,200 mm" in schritt.grund


def _bericht(grenze: float | None) -> str:
    b = Bericht(titel="Probe")
    _verformung_in_bericht(b, Netznachweis(verformungen=(V,)), grenze)
    return als_html(b)


def test_der_bericht_nennt_die_grenze():
    assert "Grenze 0,200 mm: nicht eingehalten" in _bericht(0.2)
    assert "nicht eingehalten" not in _bericht(0.3)
    assert "Lastflächen" not in _bericht(None)
    kurz = _angaben(verformung=V, verformungsgrenze_mm=0.2, verformung_an_lasten=V)
    assert "Verformung an den Lastflächen" in als_html(baue_kurzbericht(kurz))


def test_auf_englisch_bleibt_nichts_deutsch():
    kurz = _angaben(verformung=V, verformungsgrenze_mm=0.2, verformung_an_lasten=V)
    empfehlung = empfehle_bei_verformung(_mit_grenze(0.2, 40.0), 0.3, 0.3, False)
    sprache.setze_sprache("en")
    try:
        texte = [
            _bericht(0.2),
            als_html(baue_kurzbericht(kurz)),
            sprache.uebersetze(empfehlung.text()),
        ]
    finally:
        sprache.setze_sprache("de")
    assert "Limit 0.200 mm: not met" in texte[0] and "not met" in texte[1]
    for text in (texte[0], texte[2]):
        rumpf = re.sub(r"<style>.*?</style>", "", text, flags=re.S)
        assert not re.search(r"[äöüß]|Lastfall|Verformung|erlaubt", rumpf)


# --- Weiterrechnen und Fenster -----------------------------------------------------------------


class TestWeiterrechnen:
    """Ab einem Lauf ohne Grenze mit Grenze weiter: Der Stand passt, die Normierung beginnt neu."""

    eigene_ordner = _Projekt.eigene_ordner
    projekt = _Projekt.projekt
    _weiter = _Projekt._weiter

    def test_mit_neuer_grenze_weiter(self, projekt):
        import json

        zeilen: list[str] = []
        neu = self._weiter(
            projekt,
            ("prozent: 50", "prozent: 40"),
            ("ziel:\n", "ziel:\n  verformung_mm: 900.0\n"),
            melde=zeilen.append,
        )
        assert any("höchstens 900 mm" in z for z in zeilen)
        schritte = json.loads((neu / "status.json").read_text(encoding="utf-8"))
        assert "Verformungsgrenze lässt sich nur mit dem Nachweis" in json.dumps(
            schritte, ensure_ascii=False
        )
        with np.load(neu / "checkpoint.npz") as stand:
            assert stand["normierungen"].size >= 1


class TestImFenster:
    offen = _Fenster.offen
    _antwort = _Fenster._antwort

    @pytest.fixture(autouse=True)
    def _ohne_hilfsrechnung(self, monkeypatch):
        """Der Haken rechnet sonst im eigenen Faden, und das Fenster fragt beim Schließen nach."""
        from voxwerk.ui.qt.fenster import Hauptfenster

        monkeypatch.setattr(Hauptfenster, "_volle_verformung_rechnen", lambda *_a: None)

    def test_haken_und_wert_gehen_in_die_konfiguration(self, offen):
        f, _ = offen
        f._nachweis_an.setChecked(True)
        assert not f._verformung_an.isChecked() and not f._verformung_mm.isEnabled()
        assert f.aktuelle_konfiguration().ziel.verformung_mm is None
        f._verformung_an.setChecked(True)
        assert f._verformung_mm.isEnabled()
        f._verformung_mm.setze_intern(0.15)
        assert f.aktuelle_konfiguration().ziel.verformung_mm == pytest.approx(0.15)
        f._nachweis_an.setChecked(False)
        assert not f._verformung_an.isEnabled()
        assert f.aktuelle_konfiguration().ziel.verformung_mm is None

    def test_beim_oeffnen_steht_sie_im_feld(self, offen):
        f, _ = offen
        k = f.aktuelle_konfiguration()
        f.konfiguration = replace(k, ziel=replace(k.ziel, verformung_mm=0.123))
        f._fuelle_felder()
        assert f._verformung_an.isChecked()
        assert f._verformung_mm.intern() == pytest.approx(0.123)

    def test_weiter_rechnet_strenger_und_das_projekt_behaelt_die_grenze(self, offen, monkeypatch):
        f, lauf = offen
        f._nachweis_an.setChecked(True)
        f._verformung_an.setChecked(True)
        f._verformung_mm.setze_intern(0.2)
        e = Verformungsempfehlung(0.279, 0.2, 0.143, 40.0, 40)
        schreibe_status(lauf / "status.json", Gesamturteil(), None, e.als_json())
        gezeigt = self._antwort(monkeypatch, weiter=True, wert=40)
        gelesen: list = []
        monkeypatch.setattr(
            f,
            "_starte_laufwerk",
            lambda **_k: gelesen.append(lies_konfiguration(f._letzter_lauf["datei"]).ziel),
        )
        f._frage_nach_empfehlung(lauf)
        assert gezeigt[0].windowTitle() == "Verformungsgrenze überschritten"
        assert "Ab diesem Ergebnis weiterrechnen?" in gezeigt[0]._text.text()
        (ziel,) = gelesen
        assert (ziel.verformung_mm, ziel.verformung_im_lauf_mm) == pytest.approx((0.2, 0.143))
        assert f.aktuelle_konfiguration().ziel.verformung_im_lauf_mm is None
        assert f._strenge is None

    def test_haelt_auch_die_festigkeit_nicht_geht_sie_vor(self, offen, monkeypatch):
        f, lauf = offen
        e = Verformungsempfehlung(0.279, 0.2, 0.143, 40.0, 40)
        schreibe_status(
            lauf / "status.json", Gesamturteil(), _empfehlung().als_json(), e.als_json()
        )
        gezeigt = self._antwort(monkeypatch, weiter=False)
        f._frage_nach_empfehlung(lauf)
        assert [d.windowTitle() for d in gezeigt] == ["Festigkeit hält nicht"]
