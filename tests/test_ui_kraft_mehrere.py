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
    _art(monkeypatch, "Kraft")  # Vorgabe der Tests: Die Sammlung wird zur Kraft
    return fenster


OBEN = (np.array([30.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
RECHTS = (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0]))


def _art(monkeypatch, name: str) -> None:
    """Was der Nutzer im Dialog "Mehrere Stellen" wählt."""
    monkeypatch.setattr(qt.QInputDialog, "getItem", staticmethod(lambda *a, **k: (name, True)))


def _text(monkeypatch, *antworten):
    """Die Antworten von `QInputDialog.getText` der Reihe nach (zuerst der Name)."""
    folge = iter(antworten)
    monkeypatch.setattr(
        qt.QInputDialog, "getText", staticmethod(lambda *a, **k: (next(folge), True))
    )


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
        from hilfen_ui import befehl_zu

        from strukturoptimierer.ui.qt.leiste import SYMBOLE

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


def _sammle(f, monkeypatch):
    f._markiermodus_kraft_mehrere()
    _klicke(f, monkeypatch, OBEN)
    _klicke(f, monkeypatch, RECHTS)


class TestWasAusDenStellenWird:
    def test_ein_druck(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _art(monkeypatch, "Druck")
        _text(monkeypatch, "pressung", "2,5")
        _sammle(f, monkeypatch)
        f._markiermodus_kraft_mehrere()
        (kraft,) = f.aktuelle_konfiguration().kraefte
        assert kraft.name == "pressung" and kraft.druck_MPa == pytest.approx(2.5)
        assert not np.any(kraft.kraft_N) and len(kraft.auswahlen) == 2

    def test_ein_moment(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _art(monkeypatch, "Moment")
        _text(monkeypatch, "dreh", "0 150 -20")
        _sammle(f, monkeypatch)
        f._markiermodus_kraft_mehrere()
        (kraft,) = f.aktuelle_konfiguration().kraefte
        assert np.allclose(kraft.moment_Nmm, [0, 150, -20]) and not np.any(kraft.kraft_N)
        assert kraft.druck_MPa is None and len(kraft.auswahlen) == 2

    def test_ein_lager(self, mit_bauteil, monkeypatch):
        import strukturoptimierer.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _FesterDialog)
        f = mit_bauteil
        _art(monkeypatch, "Lager")
        _sammle(f, monkeypatch)
        f._markiermodus_kraft_mehrere()
        (lager,) = f.aktuelle_konfiguration().lager
        assert lager.name == "auflage" and len(lager.auswahlen) == 2
        assert lager.richtungen == ("x", "y", "z")

    def test_ein_federlager(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _art(monkeypatch, "Federlager")
        _text(monkeypatch, "gummi", "0 20 5")
        _sammle(f, monkeypatch)
        f._markiermodus_kraft_mehrere()
        (feder,) = f.aktuelle_konfiguration().federn
        assert feder.name == "gummi" and len(feder.auswahlen) == 2
        assert np.allclose(feder.steifigkeit_N_mm, [0, 20, 5])

    @pytest.mark.parametrize(
        "art, antwort",
        [
            ("Druck", "0"),
            ("Druck", "a"),
            ("Druck", "1 2"),
            ("Moment", "0 0 0"),
            ("Moment", "1 2"),
            ("Federlager", "-1 2 3"),
            ("Federlager", "0 0 0"),
        ],
    )
    def test_unbrauchbare_zahlen_werden_gemeldet_und_legen_nichts_an(
        self, mit_bauteil, monkeypatch, art, antwort
    ):
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        f = mit_bauteil
        _art(monkeypatch, art)
        _text(monkeypatch, "x", antwort)
        _sammle(f, monkeypatch)
        f._markiermodus_kraft_mehrere()
        assert meldungen and f._neue == []
        konfig = f.aktuelle_konfiguration()
        assert konfig.kraefte == () and konfig.federn == ()

    def test_abbruch_bei_der_art_legt_nichts_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        monkeypatch.setattr(
            qt.QInputDialog, "getItem", staticmethod(lambda *a, **k: ("Kraft", False))
        )
        _sammle(f, monkeypatch)
        f._markiermodus_kraft_mehrere()
        assert f._neue == [] and f._kraft_sammlung == []

    def test_abbruch_beim_namen_legt_nichts_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _art(monkeypatch, "Druck")
        monkeypatch.setattr(qt.QInputDialog, "getText", staticmethod(lambda *a, **k: ("", False)))
        _sammle(f, monkeypatch)
        f._markiermodus_kraft_mehrere()
        assert f._neue == []

    def test_das_komma_bleibt_dezimalzeichen(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _art(monkeypatch, "Federlager")
        _text(monkeypatch, "f", "0,5 0 1,25")
        _sammle(f, monkeypatch)
        f._markiermodus_kraft_mehrere()
        (feder,) = f.aktuelle_konfiguration().federn
        assert np.allclose(feder.steifigkeit_N_mm, [0.5, 0.0, 1.25])
