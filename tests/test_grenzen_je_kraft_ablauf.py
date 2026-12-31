# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Grenzen je Kraft von der Datei bis zum Bericht und im Fenster (30.12.2026).

Die Bedingung der Optimierung prüft `test_grenzen_je_kraft.py`.
"""

from __future__ import annotations

import math
import re
from dataclasses import replace

import numpy as np
import pytest
from test_config_schreiben import BEISPIEL, hin_und_zurueck
from test_kurzbericht import _angaben
from test_lagerkraefte import (  # noqa: F401  (ordner ist eine Fixture)
    E1,
    E3,
    FEST,
    RECHTS,
    B,
    H,
    L,
    _kraft,
    _nachweis,
    ordner,
)
from test_mindestgroesse_b1n import SCHNELL
from test_mindestgroesse_b1n import aufgabe as platte
from test_ui_bearbeiten import anwendung  # noqa: F401  (Fixture)

from voxwerk.analyse.ablauf import analyse_schluessel
from voxwerk.config.lesen import lies_konfiguration
from voxwerk.core import Lastfall
from voxwerk.core.bewegung import Kraftgrenze
from voxwerk.core.problem import Zielvorgabe
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.optimize.lauf import fuehre_lauf_aus
from voxwerk.optimize.nachrechnung import (
    Verformungsempfehlung,
    empfehle_bei_verformung,
    grenzanteil_vollstaendig_gefuellt,
    pruefe_verformungsziel,
)
from voxwerk.optimize.schleife import Konstanten, zulaessigkeit
from voxwerk.projekt import _aufgaben_hash, _verformungsschritt
from voxwerk.report.bericht import Bericht, _verformung_in_bericht, als_html
from voxwerk.report.kurzbericht import baue_kurzbericht
from voxwerk.ui import sprache
from voxwerk.validation.am_netz import Netznachweis
from voxwerk.validation.kraftgrenzen import Grenzbefund, schlimmste_je_grenze
from voxwerk.validation.lagerkraefte import Verformung

F = 20.0
WINKEL = math.degrees(F * L**2 / (2 * E1 * B * H**3 / 12))
"""Neigung am freien Ende des Kragbalkens (Balkentheorie)."""


def _mit(k, **felder):
    return replace(k, kraefte=(replace(k.kraefte[0], **felder), *k.kraefte[1:]))


class TestDatei:
    def test_hin_und_zurueck(self, tmp_path):
        k = lies_konfiguration(BEISPIEL)
        neu = _mit(k, verschiebung_mm=0.4, verschiebung_richtung="z", verdrehung_grad=0.7)
        neu = replace(neu, ziel=replace(neu.ziel, grenzen_im_lauf=0.8))
        gelesen = hin_und_zurueck(neu, tmp_path)
        kraft = gelesen.kraefte[0]
        assert (kraft.verschiebung_mm, kraft.verschiebung_richtung) == (0.4, "z")
        assert kraft.verdrehung_grad == 0.7 and gelesen.ziel.grenzen_im_lauf == 0.8

    def test_ohne_grenzen_bleibt_die_datei_wie_vorher(self, tmp_path):
        hin_und_zurueck(lies_konfiguration(BEISPIEL), tmp_path)
        text = (tmp_path / "lauf.yaml").read_text(encoding="utf-8")
        assert "verschiebung" not in text and "verdrehung" not in text

    @pytest.mark.parametrize(
        ("werte", "muster"),
        [
            ({"verschiebung_mm": 0.0}, "verschiebung_mm"),
            ({"verdrehung_grad": -1.0}, "verdrehung_grad"),
            ({"verschiebung_richtung": "x"}, "ohne 'verschiebung_mm'"),
            ({"verschiebung_mm": 1.0, "verschiebung_richtung": "quer"}, "muss eines von"),
        ],
    )
    def test_unbrauchbare_angaben(self, ordner, werte, muster):  # noqa: F811
        with pytest.raises(ValueError, match=muster):
            _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -F], **werte)])

    def test_ein_moment_hat_keine_kraftrichtung(self, ordner):  # noqa: F811
        moment = _kraft(
            kraft_N=[0, 0, 0],
            moment_Nmm=[0, 100, 0],
            verschiebung_mm=1.0,
            verschiebung_richtung="kraft",
        )
        with pytest.raises(ValueError, match="reines Moment"):
            _nachweis(ordner, FEST, [moment])

    def test_analyse_und_weiterrechnen_bleiben_gueltig(self, tmp_path):
        """Die Grenzen gehören zum Ziel: Lasten und Spannungen ändern sie nicht."""
        k = lies_konfiguration(BEISPIEL)
        mit = _mit(k, verdrehung_grad=0.7)
        assert analyse_schluessel(k) == analyse_schluessel(mit)
        hashes = []
        for i, fall in enumerate((k, mit)):
            (tmp_path / str(i)).mkdir()
            hin_und_zurueck(fall, tmp_path / str(i))
            datei = tmp_path / str(i) / "lauf.yaml"
            daten = datei.read_text(encoding="utf-8")
            datei.write_text(re.sub(r"  datei: .*", "  datei: x.stl", daten), encoding="utf-8")
            hashes.append((_aufgaben_hash(datei, ohne_ziel=True), _aufgaben_hash(datei)))
        assert hashes[0][0] == hashes[1][0] and hashes[0][1] != hashes[1][1]


class TestAmNetz:
    @pytest.mark.parametrize("bett", [(0, 0, 1), (1, 0, 0)], ids=["liegend", "stehend"])
    def test_die_neigung_folgt_der_balkentheorie(self, ordner, bett):  # noqa: F811
        """Achsen gelten im CAD-System, gleich wie das Bauteil im Drucker liegt."""
        kraft = _kraft(
            kraft_N=[0, 0, -F],
            verschiebung_mm=5.0,
            verschiebung_richtung="z",
            verdrehung_grad=1.0,
        )
        e = _nachweis(ordner, FEST, [kraft], bett=bett)
        weg, winkel = e.grenzbefunde
        assert (weg.art, winkel.art) == ("verschiebung", "verdrehung")
        assert winkel.erreicht == pytest.approx(WINKEL * E1 / (E3 if bett[0] else E1), rel=0.02)
        assert weg.erreicht == pytest.approx(e.verformungen[0].groesste_mm, rel=0.02)

    def test_quer_zur_kraft_bewegt_sich_fast_nichts(self, ordner):  # noqa: F811
        kraft = _kraft(kraft_N=[0, 0, -F], verschiebung_mm=5.0, verschiebung_richtung="y")
        (b,) = _nachweis(ordner, FEST, [kraft]).grenzbefunde
        assert b.erreicht < 0.02 * F * L**3 / (3 * E1 * B * H**3 / 12)

    def test_kraftrichtung_zaehlt_nur_in_ihrem_lastfall(self, ordner):  # noqa: F811
        kraefte = [
            _kraft(kraft_N=[0, 0, -F], verschiebung_mm=5.0, verschiebung_richtung="kraft"),
            _kraft("andere", 2, RECHTS, kraft_N=[0, 5, 0]),
        ]
        e = _nachweis(ordner, FEST, kraefte)
        assert [(b.kraft, b.lastfall) for b in e.grenzbefunde] == [("last", "1")]

    def test_die_gemeinsame_grenze_gilt_fuer_die_uebrigen(self, ordner):  # noqa: F811
        """Die Kraft am freien Ende hat ihre eigene; gemeinsam zählt nur die kurze Fläche."""
        ecken = [[5.0, 0.0, H], [15.0, 0.0, H], [15.0, B, H], [5.0, B, H]]
        nahe = {"flaechenstueck": {"eckpunkte_mm": ecken, "dreiecke": [[0, 1, 2], [0, 2, 3]]}}
        kraefte = [
            _kraft(kraft_N=[0, 0, -F], verschiebung_mm=5.0),
            _kraft("nahe", 1, nahe, kraft_N=[0, 0, -1]),
        ]
        ziel = {"gewichtsreduktion": {"prozent": 50}, "verformung_mm": 0.5}
        e = _nachweis(ordner, FEST, kraefte, ziel=ziel)
        assert e.verformung_an_lasten.an_lasten_mm < 0.1 * e.verformungen[0].groesste_mm
        assert e.engste_grenze(0.5).kraft == "last"
        assert e.engste_grenze(1e-3).kraft == ""


class TestVorDemLauf:
    def _aufgabe(self, ordner, **felder):  # noqa: F811
        _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -F], **felder)])
        return baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml")).aufgabe

    def test_zu_eng_schon_am_vollen_bauteil(self, ordner):  # noqa: F811
        aufgabe = self._aufgabe(ordner, verdrehung_grad=0.5 * WINKEL)
        assert aufgabe.begrenzt_verformung and aufgabe.ziel.verformung_mm is None
        with pytest.raises(ValueError, match="verdreht sich 'last' um .* nicht erreichbar"):
            pruefe_verformungsziel(aufgabe)

    def test_knapp_zu_eng_ist_nur_ein_hinweis(self, ordner):  # noqa: F811
        """Das Voxelmodell kann nachgiebiger sein als das Netz, an dem die Grenze zählt."""
        weit = self._aufgabe(ordner, verdrehung_grad=3 * WINKEL)
        voll = grenzanteil_vollstaendig_gefuellt(weit, weit.kraftgrenzen, None) * 3 * WINKEL
        hinweis = pruefe_verformungsziel(self._aufgabe(ordner, verdrehung_grad=0.9 * voll))
        assert "'last'" in hinweis and "wahrscheinlich nicht erreichbar" in hinweis

    def test_weit_genug(self, ordner):  # noqa: F811
        assert pruefe_verformungsziel(self._aufgabe(ordner, verdrehung_grad=3 * WINKEL)) == ""


DREHT = Grenzbefund("motor", "1", "verdrehung", "alle", 0.5, 0.35)
WEG = Grenzbefund("motor", "2", "verschiebung", "kraft", 0.2, 0.3)
V = Verformung("1", 0.41, (1.0, 2.0, 3.0))


class TestUrteilUndBericht:
    def test_das_urteil_nennt_die_engste_grenze(self):
        schritt = _verformungsschritt(Netznachweis(verformungen=(V,), grenzbefunde=(WEG, DREHT)), 9)
        assert schritt.zustand == "beanstandet"
        assert "'motor' verdreht sich um 0,500° im Lastfall 1, erlaubt sind 0,350°" in schritt.grund
        gut = Netznachweis(verformungen=(V,), grenzbefunde=(WEG,))
        assert _verformungsschritt(gut, None).zustand == "bestanden"

    def test_je_grenze_zaehlt_der_schlimmste_lastfall(self):
        milder = replace(DREHT, lastfall="3", erreicht=0.1)
        assert schlimmste_je_grenze([milder, WEG, DREHT]) == (DREHT, WEG)

    def _texte(self) -> list[str]:
        b = Bericht(titel="Probe")
        _verformung_in_bericht(b, Netznachweis(verformungen=(V,), grenzbefunde=(DREHT, WEG)))
        kurz = baue_kurzbericht(_angaben(verformung=V, grenzbefunde=(DREHT, WEG)))
        return [als_html(b), als_html(kurz)]

    def test_der_bericht_nennt_jede_grenze(self):
        for text in self._texte():
            assert "Grenze 0,350°: nicht eingehalten; im Lastfall 1" in text
            assert "Grenze 0,300 mm: eingehalten; im Lastfall 2, gemessen in Kraftrichtung" in text

    def test_auf_englisch(self):
        aufgabe = type("A", (), {})()
        aufgabe.ziel = type("Z", (), {"verformung_mm": None, "gewichtsreduktion_prozent": 40.0})()
        e = empfehle_bei_verformung(aufgabe, 0.5, 0.35, True, 0.35, "motor", "Grad")
        schritt = _verformungsschritt(Netznachweis(verformungen=(V,), grenzbefunde=(DREHT,)), None)
        sprache.setze_sprache("en")
        try:
            texte = [
                self._texte()[0],
                sprache.uebersetze(e.text()),
                sprache.uebersetze(replace(e, einheit="mm").text()),
                sprache.uebersetze(schritt.grund),
                *(sprache.uebersetze(b.meldung()) for b in (DREHT, WEG)),
            ]
        finally:
            sprache.setze_sprache("de")
        for text in texte:
            rumpf = re.sub(r"<style>.*?</style>", "", text, flags=re.S)
            assert not re.search(r"[äöüß]|Lastfall|Grad\b|erlaubt|Grenze|sich", rumpf), rumpf

    def test_die_empfehlung_uebersteht_den_status(self):
        e = Verformungsempfehlung(0.5, 0.35, 0.23, 50.0, 50, "motor", "Grad")
        assert Verformungsempfehlung.aus_json(e.als_json()) == e
        assert e.strenge == pytest.approx(0.23 / 0.35)
        assert "'motor' verdreht sich" in e.text() and "(mit 0,23 Grad)" in e.text()


class TestStrenge:
    def test_mit_eigenen_grenzen_gilt_der_faktor_fuer_alle(self):
        ziel = lies_konfiguration(BEISPIEL).ziel
        neu = replace(ziel, verformung_mm=0.5).mit_strenge(0.8, True)
        assert neu.grenzen_im_lauf == 0.8 and neu.verformung_im_lauf_mm is None
        assert neu.mit_strenge(None, True).grenzen_im_lauf is None

    def test_nur_mit_der_gemeinsamen_bleibt_es_beim_alten_feld(self):
        ziel = replace(lies_konfiguration(BEISPIEL).ziel, verformung_mm=0.5)
        neu = ziel.mit_strenge(0.8, False)
        assert neu.verformung_im_lauf_mm == pytest.approx(0.4) and neu.grenzen_im_lauf is None


class TestImDialog:
    def _dialog(self, unterart="kraft", **grenzen):
        from voxwerk.ui.qt.markierdialog import MarkierDialog, Vorbelegung

        werte = (1.0, 0.0, 0.0) if unterart == "moment" else ()
        vor = Vorbelegung(
            betrag_N=10.0,
            richtung=(0.0, 0.0, -1.0),
            offset_mm=0.0,
            werte=werte,
            zusatz=grenzen,
        )
        return MarkierDialog("kraft", "last", None, vorbelegung=vor, unterart=unterart)

    def _knoepfe(self, d) -> dict:
        return {k.property("richtung"): k for k in d._grenzfelder._richtungen.buttons()}

    def test_ohne_haken_keine_grenze(self, anwendung):  # noqa: F811
        aus = self._dialog().zusatzfelder()
        assert aus["verschiebung_mm"] is None and aus["verdrehung_grad"] is None

    def test_alle_richtungen_ist_die_vorgabe(self, anwendung):  # noqa: F811
        d = self._dialog()
        d._grenzfelder._weg_an.setChecked(True)
        assert self._knoepfe(d)["alle"].isChecked()
        assert d.zusatzfelder()["verschiebung_richtung"] == "alle"
        self._knoepfe(d)["y"].click()
        assert d.zusatzfelder()["verschiebung_richtung"] == "y"
        self._knoepfe(d)["alle"].click()
        assert d.zusatzfelder()["verschiebung_richtung"] == "alle"

    def test_gespeicherte_werte_stehen_wieder_da(self, anwendung):  # noqa: F811
        werte = {
            "verschiebung_mm": 0.3,
            "verschiebung_richtung": "kraft",
            "verdrehung_grad": 0.123,
        }
        assert {**werte, "drehbereich": None} == self._dialog(**werte).zusatzfelder()

    def test_ein_moment_hat_keinen_knopf_fuer_die_kraftrichtung(self, anwendung):  # noqa: F811
        assert "kraft" not in self._knoepfe(self._dialog("moment"))

    def test_ein_lager_hat_keine_grenzen(self, anwendung):  # noqa: F811
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        assert MarkierDialog("lager", "fest", None).zusatzfelder() == {}


def test_die_flaeche_der_kraft_ist_gemeint(ordner):  # noqa: F811
    """Auch bei einer Bolzenpressung oder teils gesperrten Knoten zählt die ganze Auswahl."""
    _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -F], verdrehung_grad=1.0, auswahl=RECHTS)])
    (g,) = baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml")).aufgabe.kraftgrenzen
    assert g.orte_mm[:, 0].min() >= L - 2.5 and len(g.knoten) == 50  # eine Elementlage


class TestImLauf:
    """Die Optimierung senkt die begrenzte Bewegung bei gleicher Masse, nicht nur der Nachweis."""

    @pytest.fixture(scope="class")
    def rechne(self):
        """Zwei Lastfälle wie in `test_verformungsgrenze.py`: Der erste zählt in der
        Nachgiebigkeit kaum, seine Bewegung sinkt also nur durch die Grenze."""
        a = platte()
        linie = np.asarray(a.lastfaelle[0].kraft_N).reshape(-1, 3)
        # Die Vorlage belastet eine Kante; für eine Verdrehung braucht es eine Fläche.
        orte = a.gitter.knotenkoordinaten()
        an_der_linie = orte[np.any(linie != 0.0, axis=1)]
        abstand = np.linalg.norm(orte[:, None] - an_der_linie[None], axis=2).min(axis=1)
        knoten = np.flatnonzero(abstand < 1.5 * a.gitter.h_mm)
        kraft = np.zeros_like(linie)
        kraft[knoten] = linie.sum(axis=0) / knoten.size
        kraft = kraft.ravel()
        faelle = (Lastfall(1, kraft, gewicht=0.02), Lastfall(2, np.roll(kraft, 1), gewicht=0.98))

        def lauf(**grenzen):
            g = Kraftgrenze("last", knoten, orte[knoten], np.ones(knoten.size), **grenzen)
            aufgabe = replace(a, lastfaelle=faelle, ziel=Zielvorgabe(60.0), kraftgrenzen=(g,))
            ergebnis = fuehre_lauf_aus(
                aufgabe,
                konstanten=Konstanten(max_iterationen=100, **SCHNELL),
                verfahren="direkt",
                mindestgroesse_robust=False,
            )
            return zulaessigkeit(ergebnis)

        return lauf

    @pytest.mark.parametrize("art", ["verdrehung_grad", "verschiebung_mm"])
    def test_die_grenze_wird_eingehalten(self, rechne, art):
        weit = 100.0 if art == "verschiebung_mm" else 45.0
        frei = rechne(**{art: weit}).grenzausnutzung * weit
        z = rechne(**{art: 0.93 * frei})
        assert z.verformung_eingehalten and z.masse_eingehalten and z.zulaessig
        assert z.grenzausnutzung > 0.9  # aktiv, nicht übererfüllt
