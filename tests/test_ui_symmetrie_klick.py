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


def _name(monkeypatch, name="mitte"):
    monkeypatch.setattr(qt.QInputDialog, "getText", staticmethod(lambda *a, **k: (name, True)))


def _eintraege(fenster):
    return [e for e in fenster._neue if e[0] == "symmetrie"]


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


class TestZweiFlaechen:
    def test_zwei_parallele_flaechen_ergeben_die_mitte(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_mitte()
        _name(monkeypatch)
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 5.0]), np.array([-1.0, 0.0, 0.0])))
        assert _eintraege(f) == [] and len(f._symmetrie_gemerkt) == 1
        _klicke(f, monkeypatch, (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0])))
        (eintrag,) = _eintraege(f)
        assert eintrag[1] == "mitte"
        assert eintrag[2][0] == pytest.approx(30.0)
        assert np.allclose(np.abs(eintrag[3]), [1, 0, 0])
        assert f._symmetrie_gemerkt == []

    def test_nicht_parallele_flaechen_werden_gemeldet_und_verworfen(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_mitte()
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 5.0]), np.array([-1.0, 0.0, 0.0])))
        _klicke(f, monkeypatch, (np.array([30.0, 20.0, 5.0]), np.array([0.0, 1.0, 0.0])))
        assert _eintraege(f) == []
        assert meldungen and "parallel" in meldungen[0]
        assert f._symmetrie_gemerkt == []

    def test_ein_wechsel_des_modus_verwirft_den_ersten_klick(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_mitte()
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 5.0]), np.array([-1.0, 0.0, 0.0])))
        assert len(f._symmetrie_gemerkt) == 1
        f._markiermodus_symmetrie_linie()
        assert f._symmetrie_gemerkt == []


class TestZweiPunkte:
    def test_senkrecht_in_der_mitte(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_senkrecht()
        _name(monkeypatch, "quer")
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        _klicke(f, monkeypatch, (np.array([60.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        (eintrag,) = _eintraege(f)
        assert np.allclose(eintrag[2], [30.0, 10.0, 10.0])
        assert np.allclose(eintrag[3], [1.0, 0.0, 0.0])

    def test_durch_die_linie_mit_winkel(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_linie()
        _name(monkeypatch, "drehbar")
        monkeypatch.setattr(
            qt.QInputDialog, "getDouble", staticmethod(lambda *a, **k: (90.0, True))
        )
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        _klicke(f, monkeypatch, (np.array([60.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        (eintrag,) = _eintraege(f)
        # Linie entlang x, Winkel 90: Normale z
        assert np.allclose(np.abs(eintrag[3]), [0, 0, 1])

    def test_ein_abgebrochener_winkeldialog_legt_nichts_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_linie()
        monkeypatch.setattr(
            qt.QInputDialog, "getDouble", staticmethod(lambda *a, **k: (0.0, False))
        )
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        _klicke(f, monkeypatch, (np.array([60.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        assert _eintraege(f) == []

    def test_zwei_gleiche_punkte_werden_gemeldet(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_senkrecht()
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        punkt = (np.array([5.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
        _klicke(f, monkeypatch, punkt)
        _klicke(f, monkeypatch, punkt)
        assert _eintraege(f) == [] and meldungen and "aufeinander" in meldungen[0]


class TestInDerKonfiguration:
    def test_die_ebene_steht_in_der_aktuellen_konfiguration(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_senkrecht()
        _name(monkeypatch, "quer")
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        _klicke(f, monkeypatch, (np.array([60.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        k = f.aktuelle_konfiguration()
        assert [s.name for s in k.symmetrie] == ["quer"]
        assert np.allclose(k.symmetrie[0].punkt_mm, [30.0, 10.0, 10.0])

    def test_sie_wird_im_bild_gezeigt(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_senkrecht()
        _name(monkeypatch, "quer")
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        _klicke(f, monkeypatch, (np.array([60.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        assert f.gezeigt.get("symmetrie") == 1
        assert "symmetrie_quer" in f.ansicht.actors

    def test_die_scheibe_nimmt_keinen_klick_weg(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_symmetrie_senkrecht()
        _name(monkeypatch, "quer")
        _klicke(f, monkeypatch, (np.array([0.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        _klicke(f, monkeypatch, (np.array([60.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])))
        assert f.ansicht.actors["symmetrie_quer"].GetPickable() == 0
