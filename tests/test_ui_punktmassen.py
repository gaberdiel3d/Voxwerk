# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Punktmassen und Beschleunigungen im Fenster (Nutzer, 21.12.2026)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_ui_drehgriff import OBEN, _klicke, anwendung, fenster  # noqa: F401
from test_ui_einwirkungen import _dialog, _gedrueckt, _setze_kraft

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

from voxwerk.config.lesen import ALLE_LASTFAELLE, BeschleunigungAngabe  # noqa: E402
from voxwerk.ui import lasten  # noqa: E402
from voxwerk.ui.einheiten import GRAMM_IN_T  # noqa: E402


def _setze_masse(f, monkeypatch, gramm=60.0, abstand=None) -> list:
    gesehen: list = []

    def tun(dialog, _bild):
        gesehen.append(
            (dialog.windowTitle(), dialog.name(), dialog._abstand is not None, dialog._gegen)
        )
        dialog._masse.setze_intern(gramm * GRAMM_IN_T)
        if abstand is not None:
            dialog._abstand.setze_intern(abstand)

    f._markiermodus_punktmasse()
    _klicke(f, monkeypatch, OBEN, tun)
    f._markiermodus_punktmasse()
    return gesehen


def _beschleunige(f, monkeypatch, wert=10.0, name=None, tun=lambda _d: None) -> list:
    from voxwerk.ui.qt import lastdetails

    gesehen: list = []

    def ausfuehren(self):
        gesehen.append((self._lastfall.maximum(), self._lastfall.value()))
        if wert is not None:
            self._wert.setValue(wert)
        tun(self)
        return qt.QDialog.DialogCode.Accepted

    monkeypatch.setattr(lastdetails.BeschleunigungDialog, "exec", ausfuehren)
    f._beschleunigung_festlegen(name)
    return gesehen


class TestPunktmasse:
    def test_der_knopf_legt_eine_masse_an(self, fenster, monkeypatch):  # noqa: F811
        fenster._markiermodus_punktmasse()
        assert _gedrueckt(fenster) == {"markieren.punktmasse"}
        fenster._markiermodus_punktmasse()
        ((titel, name, abstand, _),) = _setze_masse(fenster, monkeypatch, abstand=20.0)
        assert (titel, name, abstand) == ("Punktmasse", "punktmasse1", True)
        (masse,) = fenster.aktuelle_konfiguration().kraefte
        assert masse.masse_g == pytest.approx(60.0) and masse.lastfall == ALLE_LASTFAELLE
        bezug = fenster._massenbezug(masse.auswahlen)
        np.testing.assert_allclose(
            masse.angriffspunkt_mm, bezug["flaechenmitte_mm"] + 20.0 * bezug["normale"], atol=0.02
        )

    def test_die_mitte_liegt_auf_der_flaeche(self, fenster, monkeypatch):  # noqa: F811
        _setze_masse(fenster, monkeypatch)
        (masse,) = fenster.aktuelle_konfiguration().kraefte
        bezug = fenster._massenbezug(masse.auswahlen)
        np.testing.assert_allclose(np.linalg.norm(bezug["normale"]), 1.0)
        np.testing.assert_allclose(masse.angriffspunkt_mm, bezug["flaechenmitte_mm"], atol=0.02)

    def test_bei_mehreren_stellen_steht_da_dass_sich_die_masse_verteilt(self, anwendung):  # noqa: F811
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        for unterart, wort in (("punktmasse", "verteilt sich"), ("druck", "Definition")):
            dialog = MarkierDialog("kraft", "x", anzahl=4, unterart=unterart)
            assert wort in dialog._kopf.text()

    def test_masse_null_wird_erklaert(self, fenster, monkeypatch):  # noqa: F811
        texte: list = []

        def tun(dialog, _bild):
            texte.append(dialog._fehlende_zahl())
            dialog._masse.setze_intern(5 * GRAMM_IN_T)
            texte.append(dialog._fehlende_zahl())

        fenster._markiermodus_punktmasse()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert "größer als null" in texte[0] and texte[1] is None

    def test_neben_einer_kraft_zaehlt_sie_nicht_als_lastfall(self, fenster, monkeypatch):  # noqa: F811
        _setze_masse(fenster, monkeypatch)
        _setze_kraft(fenster, monkeypatch)
        k = fenster.aktuelle_konfiguration()
        assert k.lastfaelle == (1,) and [x.lastfall for x in k.kraefte] == [0, 1]


class TestBeschleunigung:
    def test_mit_masse_allein_entsteht_lastfall_eins(self, fenster, monkeypatch):  # noqa: F811
        _setze_masse(fenster, monkeypatch)
        assert _beschleunige(fenster, monkeypatch) == [(1, 1)]
        k = fenster.aktuelle_konfiguration()
        (b,) = k.beschleunigungen
        assert (b.name, b.wert_g, b.lastfall, b.gegenanteil) == ("beschleunigung1", 10.0, 1, None)
        np.testing.assert_allclose(b.richtung, [0.0, 0.0, -1.0])
        assert k.lastfaelle == (1,)

    def test_neben_einer_kraft_auch_ein_neuer_lastfall(self, fenster, monkeypatch):  # noqa: F811
        _setze_kraft(fenster, monkeypatch)
        gesehen = _beschleunige(fenster, monkeypatch, tun=lambda d: d._lastfall.setValue(2))
        assert gesehen == [(2, 1)] and fenster.aktuelle_konfiguration().lastfaelle == (1, 2)

    def test_aendern_ersetzt_statt_zu_verdoppeln(self, fenster, monkeypatch):  # noqa: F811
        _setze_masse(fenster, monkeypatch)
        _beschleunige(fenster, monkeypatch)
        _beschleunige(
            fenster, monkeypatch, 12.0, "beschleunigung1", lambda d: d._name.setText("abfangen")
        )
        (b,) = fenster.aktuelle_konfiguration().beschleunigungen
        assert (b.name, b.wert_g) == ("abfangen", 12.0)

    def test_einheit_und_gegenrichtung(self, anwendung):  # noqa: F811
        from voxwerk.ui.qt.lastdetails import BeschleunigungDialog

        dialog = BeschleunigungDialog(None, 0)
        dialog._einheit.setCurrentIndex(1)
        dialog._wert.setValue(98.0665)
        dialog._gegen.setChecked(True)
        dialog._gegenprozent.setValue(50.0)
        assert dialog._gegenwert.value() == pytest.approx(49.033, abs=1e-3)
        dialog._einheit.setCurrentIndex(0)
        angabe = dialog.ergebnis()
        assert angabe.wert_g == pytest.approx(10.0, abs=1e-3)
        assert angabe.gegenanteil == pytest.approx(0.5)
        dialog._gegenwert.setValue(2.0)
        assert dialog._gegenprozent.value() == pytest.approx(20.0, abs=0.1)

    def test_schwerkraft_schlaegt_alle_vor(self, fenster, monkeypatch):  # noqa: F811
        _setze_masse(fenster, monkeypatch)
        _beschleunige(fenster, monkeypatch)
        _dialog(monkeypatch, "SchwerkraftDialog")
        fenster._schwerkraft_festlegen()
        assert fenster.aktuelle_konfiguration().schwerkraft.lastfall == ALLE_LASTFAELLE


class TestUebersicht:
    def _gruppen(self, f):
        a = f._arbeitsoberflaeche
        a.aktualisiere()
        return a, [
            a.baum.topLevelItem(i).child(j)
            for i in range(a.baum.topLevelItemCount())
            for j in range(a.baum.topLevelItem(i).childCount())
        ]

    def test_beide_stehen_im_baum_und_lassen_sich_loeschen(self, fenster, monkeypatch):  # noqa: F811
        from voxwerk.ui.qt.varianten import BESCHLEUNIGUNG, ROLLE_ALLGEMEIN

        _setze_masse(fenster, monkeypatch)
        _beschleunige(fenster, monkeypatch)
        a, eintraege = self._gruppen(fenster)
        namen = [e.text(0) for e in eintraege]
        assert "punktmasse1" in namen and "beschleunigung1" in namen
        (b,) = [e for e in eintraege if e.data(0, ROLLE_ALLGEMEIN)]
        assert b.data(0, ROLLE_ALLGEMEIN) == BESCHLEUNIGUNG + "beschleunigung1"
        assert "10 g" in b.toolTip(0)
        a.baum.setCurrentItem(b)
        a._auswahl_loeschen()
        k = fenster.aktuelle_konfiguration()
        assert k.beschleunigungen == () and len(k.kraefte) == 1

    def test_eigenschaften_aendern_die_masse(self, fenster, monkeypatch):  # noqa: F811
        _setze_masse(fenster, monkeypatch)
        a, eintraege = self._gruppen(fenster)
        a.baum.setCurrentItem(next(e for e in eintraege if e.text(0) == "punktmasse1"))
        a.masse.setze_intern(80 * GRAMM_IN_T)
        a._eigenschaften_uebernehmen()
        (masse,) = fenster.aktuelle_konfiguration().kraefte
        assert masse.masse_g == pytest.approx(80.0) and masse.lastfall == ALLE_LASTFAELLE

    def test_die_liste_laesst_massen_in_ruhe(self, fenster, monkeypatch):  # noqa: F811
        from voxwerk.ui.qt.lastendialog import LastenDialog

        _setze_masse(fenster, monkeypatch)
        _beschleunige(fenster, monkeypatch)
        k = fenster.aktuelle_konfiguration()
        dialog = LastenDialog(k, fenster, fenster._einheiten)
        neu = lasten.uebernimm(k, dialog.gelesene_zeilen())
        assert neu.kraefte[0].masse_g == 60.0 and neu.kraefte[0].lastfall == ALLE_LASTFAELLE
        assert dialog._lastfaelle() == [1]


class TestBild:
    def test_kugel_linie_und_pfeil(self, fenster, monkeypatch):  # noqa: F811
        import pyvista as pv

        from voxwerk.ui.qt import szene

        _setze_masse(fenster, monkeypatch, abstand=20.0)
        _beschleunige(fenster, monkeypatch)
        k = fenster.aktuelle_konfiguration()
        punkte, dreiecke = fenster._gedrehtes_netz()
        bild = pv.Plotter(off_screen=True)
        szene._zeichne_punktmassen(bild, fenster._system, punkte, dreiecke, k, 0.5, None)
        szene._zeichne_beschleunigungen(bild, fenster._system, punkte, k)
        assert set(bild.actors) == {"punktmasse_0", "punktmasse_0_linie_0", "beschleunigung_0"}
        # Der Pfeil steht vor dem Bauteil und zeigt darauf: nach unten, also darüber.
        pfeil = bild.actors["beschleunigung_0"].bounds
        assert pfeil[4] > punkte[:, 2].max()
        assert pfeil[4] > bild.actors["punktmasse_0"].bounds[5]  # auch frei von der Kugel
        leer = replace(k, kraefte=(), beschleunigungen=())
        szene._zeichne_punktmassen(bild, fenster._system, punkte, dreiecke, leer, 0.5, None)
        szene._zeichne_beschleunigungen(bild, fenster._system, punkte, leer)
        assert not bild.actors


def _angabe(**weiteres):
    werte = dict(
        name="b", lastfall=1, richtung=np.array([0.0, 0, -2]), wert_g=10.0, gegenanteil=None
    )
    return BeschleunigungAngabe(**(werte | weiteres))


@pytest.mark.parametrize(
    ("weiteres", "text"),
    [
        ({"name": " "}, "Namen"),
        ({"wert_g": 0.0}, "größer als null"),
        ({"richtung": np.zeros(3)}, "nicht null"),
        ({"gegenanteil": 0.0}, "Gegenrichtung"),
        ({"lastfall": 3}, "fortlaufend"),
    ],
)
def test_meldungen_beim_uebernehmen(fenster, weiteres, text):  # noqa: F811
    with pytest.raises(ValueError, match=text):
        lasten.mit_beschleunigung(fenster.konfiguration, None, _angabe(**weiteres))


def test_kurzbericht_nennt_masse_und_beschleunigung(fenster, monkeypatch):  # noqa: F811
    from voxwerk.projekt import lastzeilen

    _setze_masse(fenster, monkeypatch)
    k = lasten.mit_beschleunigung(
        fenster.aktuelle_konfiguration(), None, _angabe(name="abfangen", gegenanteil=0.5)
    )
    assert lastzeilen(k) == (
        "punktmasse1: Punktmasse 60 g",
        "abfangen (Lastfall 1): Beschleunigung 10 g, in Gegenrichtung 50 %",
    )


def test_was_fehlt_nennt_die_fehlende_beschleunigung(fenster, monkeypatch):  # noqa: F811
    from voxwerk.ui.entwurf import was_fehlt

    _setze_masse(fenster, monkeypatch)
    vorher = was_fehlt(fenster.aktuelle_konfiguration())
    _beschleunige(fenster, monkeypatch)
    nachher = was_fehlt(fenster.aktuelle_konfiguration())
    assert len(vorher) == len(nachher) + 1


class TestVerbindetStarr:
    def test_der_haken_im_dialog(self, fenster, monkeypatch):  # noqa: F811
        def setze(dialog, _bild):
            dialog._masse.setze_intern(60.0 * GRAMM_IN_T)
            assert not dialog._starr.isChecked()
            dialog._starr.setChecked(True)

        fenster._markiermodus_punktmasse()
        _klicke(fenster, monkeypatch, OBEN, setze)
        (masse,) = fenster.aktuelle_konfiguration().kraefte
        assert masse.verbindet_starr

    def test_der_haken_in_den_eigenschaften(self, fenster, monkeypatch):  # noqa: F811
        _setze_masse(fenster, monkeypatch)
        (masse,) = fenster.aktuelle_konfiguration().kraefte
        assert not masse.verbindet_starr
        a, eintraege = TestUebersicht()._gruppen(fenster)
        a.baum.setCurrentItem(next(e for e in eintraege if e.text(0) == "punktmasse1"))
        a.starr.setChecked(True)
        a._eigenschaften_uebernehmen()
        (masse,) = fenster.aktuelle_konfiguration().kraefte
        assert masse.verbindet_starr
        a.baum.setCurrentItem(None)
        _, eintraege = TestUebersicht()._gruppen(fenster)
        a.baum.setCurrentItem(next(e for e in eintraege if e.text(0) == "punktmasse1"))
        assert a.starr.isChecked()

    def test_beim_bearbeiten_steht_der_haken_vom_letzten_mal(self, anwendung):  # noqa: F811
        from voxwerk.ui.qt.markierdialog import MarkierDialog, Vorbelegung

        vor = Vorbelegung(None, None, 0.0, werte=(60.0, 1.0, 2.0, 3.0), verbindet_starr=True)
        dialog = MarkierDialog("kraft", "motor", unterart="punktmasse", vorbelegung=vor)
        assert dialog.verbindet_starr()
        dialog._starr.setChecked(False)
        assert not dialog.verbindet_starr()
