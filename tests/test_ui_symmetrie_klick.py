# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die drei Symmetrie-Knöpfe im 3D-Fenster: zwei Klicks ergeben eine Ebene.

Offscreen-Qt wie `test_ui_fenster.py`. Die Rechnung steht in `geometry_in/symmetrieebene.py`
(geprüft in `test_symmetrieebene.py`); hier wird geprüft, dass die Klicks sie richtig füttern, dass
das Ergebnis als Symmetrieebene der Konfiguration ankommt und dass die Leiste die Knöpfe hat.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


@pytest.fixture
def mit_bauteil(fenster, tmp_path: Path, monkeypatch):
    netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
    netz.apply_translation([30.0, 10.0, 5.0])
    pfad = tmp_path / "bauteil.stl"
    netz.export(pfad)
    monkeypatch.setattr(
        qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(pfad), ""))
    )
    monkeypatch.setattr(
        qt.QInputDialog,
        "getItem",
        staticmethod(
            lambda _e, _t, _x, items, *a, **k: ("mm" if "mm" in items else items[0], True)
        ),
    )
    fenster._neu_aus_modell()
    return fenster


def _klicke(fenster, monkeypatch, treffer):
    """Ein Klick auf `treffer` = (Punkt, Normale) im Druckkoordinatensystem."""
    monkeypatch.setattr(type(fenster), "_picke", lambda _s: treffer)
    fenster._angeklickt()


def _ok(fenster, name="mitte"):
    fenster._symmetriefenster._name.setText(name)
    assert fenster._symmetriefenster._ok.isEnabled()
    fenster._symmetriefenster.accept()


def _eintraege(fenster):
    return fenster.aktuelle_konfiguration().symmetrie


class TestDieLeiste:
    def test_die_drei_knoepfe_sind_da(self):
        from voxwerk.ui.qt.leiste import alle_befehle

        kennungen = {b.kennung for b in alle_befehle()}
        assert {"symmetrie.mitte", "symmetrie.senkrecht", "symmetrie.linie"} <= kennungen

    def test_sie_rasten_ein_und_haben_ein_symbol(self):
        from hilfen_ui import befehl_zu

        from voxwerk.ui.qt.leiste import SYMBOLE

        for k in ("symmetrie.mitte", "symmetrie.senkrecht", "symmetrie.linie"):
            b = befehl_zu(k)
            assert b.schaltet and b.symbol in SYMBOLE

    def test_nur_ein_modus_ist_aktiv(self, fenster):
        fenster._markiermodus_symmetrie_mitte()
        assert fenster._knoepfe["symmetrie.mitte"].isChecked()
        fenster._markiermodus_lager()
        assert not fenster._knoepfe["symmetrie.mitte"].isChecked()
        assert fenster._knoepfe["markieren.lager"].isChecked()
        fenster._markiermodus_symmetrie_linie()
        assert not fenster._knoepfe["markieren.lager"].isChecked()
        assert fenster._knoepfe["symmetrie.linie"].isChecked()
        assert fenster._knoepfe["symmetrie"].isChecked()

    def test_wahl_im_menue_schaltet_ein_und_wieder_aus(self, fenster):
        wahl = fenster._knoepfe["symmetrie.senkrecht"]
        assert not wahl.isEnabled()  # ohne Bauteil gesperrt
        wahl.setEnabled(True)
        wahl.trigger()
        assert fenster._markierung == "symmetrie.senkrecht" and wahl.isChecked()
        wahl.trigger()
        assert fenster._markierung == "aus" and not wahl.isChecked()
        assert not fenster._knoepfe["symmetrie"].isChecked()


LINKS = (np.array([0.0, 10.0, 5.0]), np.array([-1.0, 0.0, 0.0]))
RECHTS = (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0]))
SEITE = (np.array([30.0, 20.0, 5.0]), np.array([0.0, 1.0, 0.0]))
OBEN_A = (np.array([0.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
OBEN_B = (np.array([60.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))


def _felder(fenster):
    return [(k.text(), k.isChecked()) for k in fenster._symmetriefenster.auswahlknoepfe]


class TestAuswahlfelder:
    def test_die_felder_zeigen_was_gewaehlt_ist_und_was_fehlt(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_mitte()
        w = f._symmetriefenster
        assert _felder(f) == [("Auswählen", True), ("Auswählen", False)]
        assert not w.isModal() and not w._ok.isEnabled()
        _klicke(f, monkeypatch, LINKS)
        assert _felder(f) == [("✓ Fläche", False), ("Auswählen", True)]
        assert "gewaehlt_symmetrie-labels" in f.ansicht.actors
        assert _eintraege(f) == () and not w._ok.isEnabled()
        _klicke(f, monkeypatch, RECHTS)
        assert _felder(f) == [("✓ Fläche", False), ("✓ Fläche", False)]
        assert "symmetrie_Symmetrie 1" in f.ansicht.actors  # schon vor OK im Bild
        assert not [n for n in f.ansicht.actors if n.startswith("gewaehlt_")]
        _klicke(f, monkeypatch, SEITE)  # kein Feld wartet: nichts ändert sich
        assert w.ergebnis is not None
        _ok(f)
        (ebene,) = _eintraege(f)
        assert ebene.name == "mitte" and ebene.punkt_mm[0] == pytest.approx(30.0)
        assert np.allclose(np.abs(ebene.normale), [1, 0, 0])
        assert f._symmetriefenster is None and f._markierung == "aus"

    def test_ein_feld_neu_waehlen(self, mit_bauteil, monkeypatch):
        """Nicht parallele Flächen: Der Grund steht im Fenster, eine Auswahl wird ersetzt."""
        f = mit_bauteil
        f._markiermodus_symmetrie_mitte()
        _klicke(f, monkeypatch, LINKS)
        _klicke(f, monkeypatch, SEITE)
        w = f._symmetriefenster
        assert "parallel" in w._hinweis.text() and not w._ok.isEnabled()
        w.auswahlknoepfe[1].click()
        assert _felder(f)[1][1]
        _klicke(f, monkeypatch, RECHTS)
        assert w._ok.isEnabled() and w.ergebnis.punkt_mm[0] == pytest.approx(30.0)

    @pytest.mark.parametrize("wie", ["abbrechen", "modus", "knopf"])
    def test_ohne_ok_bleibt_nichts(self, mit_bauteil, monkeypatch, wie):
        f = mit_bauteil
        f._markiermodus_symmetrie_mitte()
        _klicke(f, monkeypatch, LINKS)
        _klicke(f, monkeypatch, RECHTS)
        if wie == "abbrechen":
            f._symmetriefenster.reject()
        elif wie == "modus":
            f._markiermodus_lager()
        else:
            f._markiermodus_symmetrie_mitte()
        assert f._symmetriefenster is None and _eintraege(f) == ()
        assert f._markierung == ("lager" if wie == "modus" else "aus")
        assert not [n for n in f.ansicht.actors if n.startswith(("symmetrie_", "gewaehlt_"))]

    def test_ein_wechsel_der_symmetrieart_faengt_neu_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_mitte()
        _klicke(f, monkeypatch, LINKS)
        f._markiermodus_symmetrie_linie()
        assert f._symmetriefenster.art == "symmetrie.linie"
        assert _felder(f) == [("Auswählen", True), ("Auswählen", False)]

    def test_name_leer_oder_vergeben(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        for name in ("mitte", "mitte"):
            f._markiermodus_symmetrie_mitte()
            _klicke(f, monkeypatch, LINKS)
            _klicke(f, monkeypatch, RECHTS)
            w = f._symmetriefenster
            w._name.setText(name)
            if w._ok.isEnabled():
                w.accept()
        assert "Namen" in w._hinweis.text() and len(_eintraege(f)) == 1
        w._name.setText(" ")
        assert not w._ok.isEnabled()


class TestZweiPunkte:
    def _zwei(self, f, monkeypatch, a=OBEN_A, b=OBEN_B):
        _klicke(f, monkeypatch, a)
        _klicke(f, monkeypatch, b)

    def test_senkrecht_in_der_mitte(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_senkrecht()
        self._zwei(f, monkeypatch)
        assert _felder(f)[0][0] == "✓ Punkt"
        _ok(f, "quer")
        (ebene,) = _eintraege(f)
        assert ebene.name == "quer"
        assert np.allclose(ebene.punkt_mm, [30.0, 10.0, 10.0])
        assert np.allclose(ebene.normale, [1.0, 0.0, 0.0])
        assert f.gezeigt.get("symmetrie") == 1
        assert f.ansicht.actors["symmetrie_quer"].GetPickable() == 0

    def test_durch_die_linie_mit_winkel(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_linie()
        self._zwei(f, monkeypatch)
        f._symmetriefenster._winkel.setValue(90.0)
        _ok(f)
        # Linie entlang x, Winkel 90: Normale z
        assert np.allclose(np.abs(_eintraege(f)[0].normale), [0, 0, 1])

    def test_zwei_gleiche_punkte_werden_gemeldet(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_senkrecht()
        self._zwei(f, monkeypatch, OBEN_A, OBEN_A)
        w = f._symmetriefenster
        assert "aufeinander" in w._hinweis.text() and not w._ok.isEnabled()
