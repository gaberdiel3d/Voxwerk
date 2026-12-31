# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Kräfte, deren Richtung sich verstellt (`drehbereich`; Nutzer, 30.12.2026).

Maßstab ist die Aufgabe, in der ein Nutzer jede Stellung von Hand als Lastfall anlegt.
"""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest
import yaml
from test_lagerkraefte import (  # noqa: F401  (ordner ist eine Fixture)
    FEST,
    _kraft,
    _nachweis,
    ordner,
)
from test_ui_bearbeiten import anwendung  # noqa: F401  (Fixture)

from voxwerk.config.lesen import (
    BeschleunigungAngabe,
    SchwerkraftAngabe,
    lastfallname,
    lastfehler,
    lies_konfiguration,
    stellungen,
    wirkende_kraefte,
)
from voxwerk.config.schreiben import als_daten
from voxwerk.core.drehbereich import Drehbereich, drehmatrix, gedrehte_last, pruefe_drehbereich
from voxwerk.fem.lasten import lastsummen, summe_der_loesungen
from voxwerk.geometry_in.aufbau import baue_aufgabe

BEISPIEL = "examples/x_achse_test.yaml"


@pytest.fixture(scope="module")
def konfiguration():
    return replace(lies_konfiguration(BEISPIEL), voxelgroesse_mm=2.5)


def _nur(k, bereich, kraft_N=(0.0, 0.0, -100.0), **felder):
    """Nur die erste Kraft, mit Drehbereich um die X-Achse, wenn nichts anderes dasteht."""
    a = replace(k.kraefte[0], kraft_N=np.array(kraft_N), drehbereich=bereich, **felder)
    return replace(k, kraefte=(a,))


class TestBereich:
    @pytest.mark.parametrize(
        ("von", "bis", "erwartet"),
        [
            (-60, 60, [-60, -30, 0, 30, 60]),
            (0, 20, [0, 20]),
            (0, 100, [0, 25, 50, 75, 100]),
            (0, 360, [30 * i for i in range(12)]),
        ],
    )
    def test_stellungen(self, von, bis, erwartet):
        assert Drehbereich(von, bis).stellungen() == pytest.approx(erwartet)

    @pytest.mark.parametrize(
        ("werte", "muster"),
        [
            ((30, 30), "kleineren zu einem"),
            ((0, 361), "ganze Umdrehung"),
            ((0, math.inf), "endliche"),
            ((0, 10, "u"), "Drehachse"),
        ],
    )
    def test_unbrauchbar(self, werte, muster):
        with pytest.raises(ValueError, match=muster):
            Drehbereich(*werte)

    def test_rechtsherum(self):
        np.testing.assert_allclose(drehmatrix([0, 0, 2.0], 90) @ [1, 0, 0], [0, 1, 0], atol=1e-15)

    def test_zwischen_zwei_stellungen_fehlen_hoechstens_vier_prozent(self):
        """Die Begründung für 30 Grad: Anteile der Nachbarn an der Kraft genau dazwischen."""
        nachbarn = np.array([[1, 0], [math.cos(math.pi / 6), math.sin(math.pi / 6)]]).T
        mitte = [math.cos(math.pi / 12), math.sin(math.pi / 12)]
        assert np.linalg.solve(nachbarn, mitte).sum() == pytest.approx(1.0353, abs=1e-4)


class TestAchse:
    def test_ohne_achse_der_auswahl(self, konfiguration):
        a = replace(
            konfiguration.kraefte[0],
            auswahl=replace(konfiguration.kraefte[0].auswahl, art="markerdatei", werte={}),
            weitere_auswahlen=(),
            drehbereich=Drehbereich(0, 30),
        )
        with pytest.raises(ValueError, match="Wähle X, Y oder Z"):
            pruefe_drehbereich(a)

    def test_kraft_auf_der_achse(self, konfiguration):
        with pytest.raises(ValueError, match="genau auf ihrer Drehachse"):
            pruefe_drehbereich(_nur(konfiguration, Drehbereich(0, 30, "z")).kraefte[0])

    def test_ein_druck_dreht_sich_nicht(self, konfiguration):
        k = _nur(konfiguration, Drehbereich(0, 30, "x"), (0, 0, 0), druck_MPa=1.0)
        with pytest.raises(ValueError, match="kein Druck"):
            pruefe_drehbereich(k.kraefte[0])

    def test_der_angriffspunkt_wandert_mit(self, ordner):  # noqa: F811
        """Eine Fernkraft dreht sich als Ganzes um die Mitte ihrer Fläche."""
        _nachweis(ordner, FEST, [_kraft(kraft_N=[0, 0, -20])])
        a = lies_konfiguration(ordner / "lauf.yaml").kraefte[0]
        mitte = a.auswahl.werte["punkt_mm"]
        a = replace(a, angriffspunkt_mm=mitte + [0, 0, 50.0], drehbereich=Drehbereich(0, 90))
        felder = gedrehte_last(a, 90.0)  # um +x: z wird zu -y
        np.testing.assert_allclose(felder["kraft_N"], [0, 20, 0], atol=1e-12)
        np.testing.assert_allclose(felder["angriffspunkt_mm"], mitte + [0, -50.0, 0], atol=1e-12)


class TestLastfaelle:
    def test_ohne_drehbereich_bleibt_alles_wie_es_war(self, konfiguration):
        assert stellungen(konfiguration) == ()
        assert wirkende_kraefte(konfiguration) == konfiguration.kraefte

    def test_nummern_und_namen(self, konfiguration):
        a, b, c = konfiguration.kraefte
        gedreht = replace(a, drehbereich=Drehbereich(-30, 30, "x"))
        k = replace(konfiguration, kraefte=(gedreht, b, replace(c, gegenanteil=1.0)))
        assert [(s.nummer, s.ursprung, s.grad) for s in stellungen(k)] == [
            (1, 1, -30.0),
            (5, 1, 0.0),
            (6, 1, 30.0),
        ]
        assert [lastfallname(k, n) for n in range(1, 7)] == [
            "1 (-30°)",
            "2",
            "3",
            "3 (Gegenrichtung)",
            "1 (0°)",
            "1 (30°)",
        ]

    def test_der_aufbau_ist_der_von_hand_angelegte(self, konfiguration):
        """Schwerkraft und eine feste zweite Last gelten in jeder Stellung unverändert."""
        sw = SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -1.0]))
        fest = replace(konfiguration.kraefte[2], lastfall=1)
        k = _nur(konfiguration, Drehbereich(0, 60, "x"))
        k = replace(k, kraefte=(*k.kraefte, fest), schwerkraft=sw)
        faelle = baue_aufgabe(k).aufgabe.lastfaelle
        assert [f.bezeichnung for f in faelle] == ["1 (0°)", "1 (30°)", "1 (60°)"]
        assert [f.stellung_zu for f in faelle] == [1, 1, 1]
        for f, grad in zip(faelle, (0, 30, 60), strict=True):
            w = math.radians(grad)
            hand = _nur(konfiguration, None, 100 * np.array([0, math.sin(w), -math.cos(w)]))
            hand = replace(hand, kraefte=(*hand.kraefte, fest), schwerkraft=sw)
            erwartet = baue_aufgabe(hand).aufgabe.lastfaelle[0]
            np.testing.assert_allclose(f.kraft_N, erwartet.kraft_N, atol=1e-11)

    def test_eine_beschleunigung_wirkt_in_jeder_stellung(self, konfiguration):
        from voxwerk.config.lesen import beschleunigungen_je_lastfall

        stoss = BeschleunigungAngabe("stoss", 1, np.array([1.0, 0.0, 0.0]), 2.0)
        k = replace(_nur(konfiguration, Drehbereich(0, 60, "x")), beschleunigungen=(stoss,))
        assert sorted(beschleunigungen_je_lastfall(k)) == [1, 2, 3]

    def test_was_nicht_zusammenpasst(self, konfiguration):
        a, b, _ = konfiguration.kraefte
        gedreht = replace(a, drehbereich=Drehbereich(0, 60, "x"))
        andere = replace(gedreht, name="b", drehbereich=Drehbereich(0, 90, "x"))
        beide = replace(b, lastfall=1, gegenanteil=1.0)
        assert "verschiedene Drehbereiche" in lastfehler(
            replace(konfiguration, kraefte=(gedreht, andere))
        )
        assert "in beide Richtungen" in lastfehler(replace(konfiguration, kraefte=(gedreht, beide)))
        assert lastfehler(replace(konfiguration, kraefte=(gedreht, b))) is None

    def test_schreiben_und_lesen(self, konfiguration, tmp_path):
        roh = als_daten(_nur(konfiguration, Drehbereich(-15, 40.5, "x")))
        roh["bauraum"]["datei"] = str(konfiguration.bauraum_datei)
        datei = tmp_path / "k.yaml"
        datei.write_text(yaml.safe_dump(roh, allow_unicode=True), encoding="utf-8")
        assert lies_konfiguration(datei).kraefte[0].drehbereich == Drehbereich(-15, 40.5, "x")
        roh["kraefte"][0]["drehbereich"]["bis_grad"] = -20
        datei.write_text(yaml.safe_dump(roh, allow_unicode=True), encoding="utf-8")
        with pytest.raises(ValueError, match="drehbereich"):
            lies_konfiguration(datei)
        assert all("drehbereich" not in e for e in als_daten(konfiguration)["kraefte"])


class TestLastsummen:
    def _lasten(self):
        rng = np.random.default_rng(4)
        fest, a, b, fremd = rng.standard_normal((4, 60))
        winkel = np.radians([0, 30, 60, 90, 120])
        return [fest + math.cos(w) * a + math.sin(w) * b for w in winkel], fremd

    def test_drei_loesungen_genuegen(self):
        lasten, fremd = self._lasten()
        summen = lastsummen([*lasten, fremd, -0.5 * lasten[0]])
        assert sum(s is None for s in summen) == 4 and summen[5] is None
        eigene = {i: f for i, f in enumerate(lasten) if summen[i] is None}
        for summe, f in zip(summen, [*lasten, None, -0.5 * lasten[0]], strict=True):
            if summe is not None:
                np.testing.assert_allclose(summe_der_loesungen(summe, eigene), f, atol=1e-12)

    def test_unabhaengige_lasten_bleiben_einzeln(self):
        f = np.random.default_rng(1).standard_normal((4, 30))
        assert lastsummen(list(f)) == [None] * 4
        fast = 0.5 * f[0] + 0.3 * f[1]
        fast[3] += 1e-6
        assert lastsummen([f[0], f[1], fast]) == [None] * 3

    def test_am_voxelmodell_und_am_netz(self, ordner, monkeypatch):  # noqa: F811
        """Zusammengesetzt und einzeln gelöst ergeben dasselbe."""
        import voxwerk.validation.tetraeder_fe as tet

        kraft = _kraft(
            kraft_N=[0, 0, -20], drehbereich={"von_grad": 0, "bis_grad": 120, "achse": "x"}
        )
        zusammen = _nachweis(ordner, FEST, [kraft])
        monkeypatch.setattr(tet, "lastsummen", lambda fs: [None] * len(fs))
        einzeln = _nachweis(ordner, FEST, [kraft])
        assert [v.lastfall for v in zusammen.verformungen] == [
            f"1 ({g}°)" for g in (0, 30, 60, 90, 120)
        ]
        for a, b in zip(zusammen.verformungen, einzeln.verformungen, strict=True):
            assert a.groesste_mm == pytest.approx(b.groesste_mm, rel=1e-5)
        for a, b in zip(zusammen.lagerkraefte, einzeln.lagerkraefte, strict=True):
            np.testing.assert_allclose(a.kraft_N, b.kraft_N, atol=1e-3)
        assert zusammen.nachgiebigkeit_netz == pytest.approx(einzeln.nachgiebigkeit_netz, rel=1e-5)


def _zeilen(k):
    from voxwerk.ui.lasten import zeilen_aus, zusatztexte

    return [t for z in zeilen_aus(k) if z.ist_kraft for t in zusatztexte(z.quelle)]


def test_die_texte_nennen_den_bereich(konfiguration):
    from voxwerk.projekt import lastgroesse

    k = _nur(konfiguration, Drehbereich(-45, 60, "x"))
    assert "dreht sich von -45° bis 60°" in lastgroesse(k.kraefte[0])
    assert _zeilen(k) == ["dreht sich von -45,0° bis 60,0°"]


class TestImDialog:
    def _dialog(self, unterart="kraft", gegenanteil=None, **zusatz):
        from voxwerk.ui.qt.markierdialog import MarkierDialog, Vorbelegung

        vor = Vorbelegung(
            betrag_N=10.0,
            richtung=(0.0, 0.0, -1.0),
            offset_mm=0.0,
            werte=() if unterart == "kraft" else (1.0,),
            gegenanteil=gegenanteil,
            zusatz=zusatz,
        )
        return MarkierDialog("kraft", "last", None, vorbelegung=vor, unterart=unterart)

    def test_hin_und_zurueck(self, anwendung):  # noqa: F811
        assert self._dialog().zusatzfelder()["drehbereich"] is None
        bereich = Drehbereich(-12.34, 60.0, "y")
        assert self._dialog(drehbereich=bereich).zusatzfelder()["drehbereich"] == bereich

    def test_entweder_beide_richtungen_oder_verstellbar(self, anwendung):  # noqa: F811
        d = self._dialog(gegenanteil=1.0)
        d._drehfelder.knopf.setChecked(True)
        assert d.gegenanteil() is None and d.zusatzfelder()["drehbereich"] is not None
        d._gegen.setChecked(True)
        assert d.gegenanteil() == 1.0 and d.zusatzfelder()["drehbereich"] is None

    def test_verkehrte_winkel_werden_gemeldet(self, anwendung):  # noqa: F811
        d = self._dialog(drehbereich=Drehbereich(0, 30))
        d._drehfelder._felder[1].setValue(-10)
        assert "kleineren zu einem" in d._fehlende_zahl()
        assert d.zusatzfelder()["drehbereich"] is None

    def test_nur_eine_kraft_ist_verstellbar(self, anwendung):  # noqa: F811
        assert self._dialog("druck")._drehfelder is None


def test_ein_pfeil_je_stellung(konfiguration):
    """Blass neben dem vollen Pfeil; nach dem Löschen des Bereichs sind sie wieder weg."""
    pytest.importorskip("pyvista")
    import pyvista as pv

    from voxwerk.ui.qt.szene import _zeichne_kraftpfeile

    k = _nur(konfiguration, Drehbereich(-60, 60, "x"))
    aufbau = baue_aufgabe(k)
    punkte = np.asarray(aufbau.geometrie.netz.vertices)
    ansicht = pv.Plotter(off_screen=True)
    _zeichne_kraftpfeile(ansicht, aufbau.system, punkte, k, 1.5)
    namen = [n for n in ansicht.actors if "stellung" in n]
    assert len(namen) == 5 * len(k.kraefte[0].auswahlen)
    _zeichne_kraftpfeile(ansicht, aufbau.system, punkte, _nur(konfiguration, None), 1.5)
    assert not [n for n in ansicht.actors if "stellung" in n]
    ansicht.close()
