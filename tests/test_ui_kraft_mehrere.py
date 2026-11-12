"""Der Knopf "Kraft mehrfach": mehrere Flächen oder Bohrungen sammeln, dann eine Kraft festlegen.

Offscreen-Qt wie `test_ui_fenster.py`. Die Verteilung selbst prüft `test_kraft_mehrere_flaechen.py`;
hier geht es um das Sammeln der Klicks und das Anlegen der Kraft.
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
    from strukturoptimierer.ui.qt.fenster import Hauptfenster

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
    monkeypatch.setattr(qt.QInputDialog, "getItem", staticmethod(lambda *a, **k: ("mm", True)))
    fenster._neu_aus_modell()
    return fenster


OBEN = (np.array([30.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
RECHTS = (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0]))


def _klicke(fenster, monkeypatch, treffer):
    monkeypatch.setattr(type(fenster), "_picke", lambda _s: treffer)
    fenster._angeklickt()


class _FesterDialog:
    """Ersetzt `MarkierDialog`: nimmt an und liefert 100 N nach unten."""

    def __init__(self, *args, **kwargs):
        pass

    def exec(self):
        return qt.QDialog.DialogCode.Accepted

    def name(self):
        return "auflage"

    def betrag_N(self):
        return 100.0

    def richtung(self):
        return np.array([0.0, 0.0, -1.0])


def _abbrechender_dialog():
    class Abbrechen(_FesterDialog):
        def exec(self):
            return qt.QDialog.DialogCode.Rejected

    return Abbrechen


class TestDieLeiste:
    def test_der_knopf_ist_da_und_rastet_ein(self):
        from strukturoptimierer.ui.qt.leiste import SYMBOLE, befehl_zu

        b = befehl_zu("markieren.kraft_mehrere")
        assert b.schaltet and b.symbol in SYMBOLE

    def test_er_gehoert_zu_den_markierarten(self, fenster):
        fenster._markiermodus_kraft_mehrere()
        assert fenster._knoepfe["markieren.kraft_mehrere"].isChecked()
        fenster._markiermodus_lager()
        assert not fenster._knoepfe["markieren.kraft_mehrere"].isChecked()


class TestSammeln:
    def test_jeder_klick_wird_gesammelt_und_legt_noch_nichts_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_kraft_mehrere()
        _klicke(f, monkeypatch, OBEN)
        _klicke(f, monkeypatch, RECHTS)
        assert len(f._kraft_sammlung) == 2
        assert [e for e in f._neue if e[0] == "kraft"] == []

    def test_erneutes_druecken_legt_eine_kraft_auf_allen_stellen_an(self, mit_bauteil, monkeypatch):
        import strukturoptimierer.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _FesterDialog)
        f = mit_bauteil
        f._markiermodus_kraft_mehrere()
        _klicke(f, monkeypatch, OBEN)
        _klicke(f, monkeypatch, RECHTS)
        f._markiermodus_kraft_mehrere()  # abschliessen
        (eintrag,) = [e for e in f._neue if e[0] == "kraft"]
        assert eintrag[1] == "auflage" and len(eintrag[2]) == 2
        assert f._kraft_sammlung == [] and f._markierung == "aus"

    def test_die_kraft_steht_mit_allen_auswahlen_in_der_konfiguration(
        self, mit_bauteil, monkeypatch
    ):
        import strukturoptimierer.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _FesterDialog)
        f = mit_bauteil
        f._markiermodus_kraft_mehrere()
        _klicke(f, monkeypatch, OBEN)
        _klicke(f, monkeypatch, RECHTS)
        f._markiermodus_kraft_mehrere()
        (kraft,) = f.aktuelle_konfiguration().kraefte
        assert len(kraft.auswahlen) == 2
        assert np.allclose(kraft.kraft_N, [0.0, 0.0, -100.0])
        assert np.allclose(kraft.auswahl.werte["normale"], [0, 0, 1])
        assert np.allclose(kraft.weitere_auswahlen[0].werte["normale"], [1, 0, 0])

    def test_ein_abgebrochener_dialog_legt_nichts_an(self, mit_bauteil, monkeypatch):
        import strukturoptimierer.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _abbrechender_dialog())
        f = mit_bauteil
        f._markiermodus_kraft_mehrere()
        _klicke(f, monkeypatch, OBEN)
        f._markiermodus_kraft_mehrere()
        assert [e for e in f._neue if e[0] == "kraft"] == [] and f._kraft_sammlung == []

    def test_ohne_klick_legt_das_ausschalten_nichts_an(self, mit_bauteil):
        f = mit_bauteil
        f._markiermodus_kraft_mehrere()
        f._markiermodus_kraft_mehrere()
        assert f._neue == []

    def test_eine_einzelne_gesammelte_stelle_ergibt_eine_gewoehnliche_kraft(
        self, mit_bauteil, monkeypatch
    ):
        import strukturoptimierer.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _FesterDialog)
        f = mit_bauteil
        f._markiermodus_kraft_mehrere()
        _klicke(f, monkeypatch, OBEN)
        f._markiermodus_kraft_mehrere()
        (kraft,) = f.aktuelle_konfiguration().kraefte
        assert len(kraft.auswahlen) == 1 and kraft.weitere_auswahlen == ()

    def test_ein_wechsel_in_einen_anderen_modus_schliesst_ebenfalls_ab(
        self, mit_bauteil, monkeypatch
    ):
        import strukturoptimierer.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _FesterDialog)
        f = mit_bauteil
        f._markiermodus_kraft_mehrere()
        _klicke(f, monkeypatch, OBEN)
        _klicke(f, monkeypatch, RECHTS)
        f._markiermodus_lager()
        assert len([e for e in f._neue if e[0] == "kraft"]) == 1

    def test_die_gesammelten_stellen_sind_im_bild(self, mit_bauteil, monkeypatch):
        import strukturoptimierer.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _FesterDialog)
        f = mit_bauteil
        f._markiermodus_kraft_mehrere()
        _klicke(f, monkeypatch, OBEN)
        _klicke(f, monkeypatch, RECHTS)
        f._markiermodus_kraft_mehrere()
        assert f.gezeigt.get("kraft", 0) > 0
