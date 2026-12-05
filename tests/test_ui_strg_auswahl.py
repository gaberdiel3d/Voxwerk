# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Mehrere Flächen mit Strg wählen und eine Definition auf alle legen (Nutzer, 16.11.2026).

Ersetzt den Knopf „Mehrfach“ (`test_ui_kraft_mehrere.py`). Der Ablauf in den Modi Lager, Kraft und
Geschützt: **Strg+Klick sammelt** eine Fläche oder Bohrung, ein **Klick ohne Strg** (oder der Knopf
erneut) legt die Definition auf alle gesammelten zugleich. Bei der Kraft verteilt sich die
eingegebene Gesamtkraft auf alle Stellen (`test_kraft_mehrere_flaechen.py`). Der Offset auf einer
ebenen Fläche ist symmetrisch, wenn man nichts anderes wählt; sonst gilt eine Richtung, die ein
Knopf umkehrt.

Offscreen-Qt wie `test_ui_fenster.py`.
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


OBEN = (np.array([30.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
RECHTS = (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0]))
LINKS = (np.array([0.0, 10.0, 5.0]), np.array([-1.0, 0.0, 0.0]))


def _klicke(fenster, monkeypatch, treffer, *, strg: bool = False) -> None:
    monkeypatch.setattr(type(fenster), "_picke", lambda _s: treffer)
    monkeypatch.setattr(type(fenster), "_strg_gedrueckt", lambda _s: strg)
    fenster._angeklickt()


def _text(monkeypatch, *antworten) -> None:
    """Die Antworten von `QInputDialog.getText` der Reihe nach."""
    folge = iter(antworten)
    monkeypatch.setattr(
        qt.QInputDialog, "getText", staticmethod(lambda *a, **k: (next(folge), True))
    )


class _Dialog:
    """Ersetzt `MarkierDialog`: nimmt an; Name, Betrag und Offset sind einstellbar."""

    art_der_last = None  # None: die Art des Modus
    offset = 0.0
    seite_name = "beidseitig"
    gesehen: list[dict] = []

    def __init__(self, art, vorschlag, fund=None, eltern=None, einheiten=None, anzahl=1):
        _Dialog.gesehen.append({"art": art, "fund": fund, "anzahl": anzahl})
        self._art = art

    def exec(self):
        return qt.QDialog.DialogCode.Accepted

    def name(self):
        return "auflage"

    def betrag_N(self):
        return 100.0 if self._art == "kraft" else None

    def richtung(self):
        return np.array([0.0, 0.0, -1.0]) if self._art == "kraft" else None

    def offset_mm(self):
        return _Dialog.offset

    def seite(self):
        return _Dialog.seite_name

    def unterart(self):
        return _Dialog.art_der_last or self._art


@pytest.fixture(autouse=True)
def _dialog(monkeypatch):
    import voxwerk.ui.qt.fenster as modul

    _Dialog.art_der_last, _Dialog.offset, _Dialog.seite_name = None, 0.0, "beidseitig"
    _Dialog.gesehen = []
    monkeypatch.setattr(modul, "MarkierDialog", _Dialog)


def _abbrechender_dialog():
    class Abbrechen(_Dialog):
        def exec(self):
            return qt.QDialog.DialogCode.Rejected

    return Abbrechen


class TestDieLeiste:
    def test_der_knopf_mehrfach_ist_weg(self):
        from voxwerk.ui.qt.leiste import GRUPPEN

        kennungen = [b.kennung for g in GRUPPEN for b in g.befehle]
        assert "markieren.kraft_mehrere" not in kennungen
        for noetig in ("markieren.lager", "markieren.kraft", "markieren.geschuetzt"):
            assert noetig in kennungen

    def test_es_gibt_keinen_mehrfachmodus_mehr(self, fenster):
        assert not hasattr(fenster, "_markiermodus_kraft_mehrere")


class TestSammeln:
    def test_strg_klick_sammelt_und_legt_nichts_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS, strg=True)
        assert len(f._sammlung) == 2
        assert f._neue == []
        assert _Dialog.gesehen == []  # kein Dialog beim Sammeln

    def test_ein_klick_ohne_strg_legt_die_kraft_auf_allen_stellen_an(
        self, mit_bauteil, monkeypatch
    ):
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS, strg=True)
        _klicke(f, monkeypatch, LINKS)  # ohne Strg: diese Stelle gehört dazu und schließt ab
        (eintrag,) = [e for e in f._neue if e[0] == "kraft"]
        assert eintrag[1] == "auflage" and len(eintrag[2]) == 3
        assert f._sammlung == []
        assert _Dialog.gesehen[-1]["anzahl"] == 3

    def test_ein_einzelner_klick_bleibt_eine_gewoehnliche_kraft(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN)
        (kraft,) = f.aktuelle_konfiguration().kraefte
        assert len(kraft.auswahlen) == 1 and kraft.weitere_auswahlen == ()
        assert _Dialog.gesehen[-1]["anzahl"] == 1

    def test_die_kraft_steht_mit_allen_auswahlen_in_der_konfiguration(
        self, mit_bauteil, monkeypatch
    ):
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        (kraft,) = f.aktuelle_konfiguration().kraefte
        assert len(kraft.auswahlen) == 2
        assert np.allclose(kraft.kraft_N, [0.0, 0.0, -100.0])
        assert np.allclose(kraft.auswahl.werte["normale"], [0, 0, 1])
        assert np.allclose(kraft.weitere_auswahlen[0].werte["normale"], [1, 0, 0])

    def test_erneutes_druecken_des_knopfs_schliesst_ab(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_lager()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS, strg=True)
        f._markiermodus_lager()  # derselbe Knopf noch einmal
        (lager,) = f.aktuelle_konfiguration().lager
        assert len(lager.auswahlen) == 2 and lager.richtungen == ("x", "y", "z")
        assert f._sammlung == [] and f._markierung == "aus"

    def test_ohne_klick_legt_das_ausschalten_nichts_an(self, mit_bauteil):
        f = mit_bauteil
        f._markiermodus_kraft()
        f._markiermodus_kraft()
        assert f._neue == [] and f._sammlung == []

    def test_ein_wechsel_in_einen_anderen_modus_schliesst_mit_der_alten_art_ab(
        self, mit_bauteil, monkeypatch
    ):
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS, strg=True)
        f._markiermodus_lager()
        assert len([e for e in f._neue if e[0] == "kraft"]) == 1
        assert [e for e in f._neue if e[0] == "lager"] == []

    def test_ein_abgebrochener_dialog_legt_nichts_an_und_leert_die_sammlung(
        self, mit_bauteil, monkeypatch
    ):
        import voxwerk.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _abbrechender_dialog())
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        assert f._neue == [] and f._sammlung == []

    def test_die_gesammelten_stellen_sind_im_bild(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        assert f.gezeigt.get("kraft", 0) > 0


class TestAlleModi:
    def test_lager_auf_mehreren_flaechen(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_lager()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, LINKS)
        (lager,) = f.aktuelle_konfiguration().lager
        assert len(lager.auswahlen) == 2

    def test_offset_auf_mehreren_ebenen_ergibt_je_eine_zone(self, mit_bauteil, monkeypatch):
        _Dialog.offset = 2.0
        f = mit_bauteil
        f._markiermodus_geschuetzt()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        zonen = f.aktuelle_konfiguration().geschuetzt
        assert [z.name for z in zonen] == ["auflage_1", "auflage_2"]

    def test_ein_offset_auf_einer_ebene_nutzt_die_gewaehlte_seite(self, mit_bauteil, monkeypatch):
        import voxwerk.ui.qt.fenster as modul

        gesehen: list[str] = []
        echt = modul.zone_aus_ebene

        def spion(system, fund, *, offset_mm, seite="beidseitig"):
            gesehen.append(seite)
            return echt(system, fund, offset_mm=offset_mm, seite=seite)

        monkeypatch.setattr(modul, "zone_aus_ebene", spion)
        _Dialog.offset, _Dialog.seite_name = 2.0, "ins Bauteil"
        f = mit_bauteil
        f._markiermodus_geschuetzt()
        _klicke(f, monkeypatch, OBEN)
        assert gesehen == ["ins Bauteil"]

    def test_kraft_mit_offset_legt_zonen_zu_jeder_stelle_an(self, mit_bauteil, monkeypatch):
        _Dialog.offset = 1.5
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        konfig = f.aktuelle_konfiguration()
        assert len(konfig.kraefte) == 1
        assert [z.name for z in konfig.geschuetzt] == ["auflage_zone1", "auflage_zone2"]


class TestLastarten:
    """Druck, Moment und Federlager bleiben erreichbar: als Art im Dialog von Kraft und Lager."""

    def test_ein_druck(self, mit_bauteil, monkeypatch):
        _Dialog.art_der_last = "druck"
        _text(monkeypatch, "2,5")
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        (kraft,) = f.aktuelle_konfiguration().kraefte
        assert kraft.name == "auflage" and kraft.druck_MPa == pytest.approx(2.5)
        assert not np.any(kraft.kraft_N) and len(kraft.auswahlen) == 2

    def test_ein_moment(self, mit_bauteil, monkeypatch):
        _Dialog.art_der_last = "moment"
        _text(monkeypatch, "0 150 -20")
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        (kraft,) = f.aktuelle_konfiguration().kraefte
        assert np.allclose(kraft.moment_Nmm, [0, 150, -20]) and not np.any(kraft.kraft_N)
        assert kraft.druck_MPa is None and len(kraft.auswahlen) == 2

    def test_ein_federlager(self, mit_bauteil, monkeypatch):
        _Dialog.art_der_last = "feder"
        _text(monkeypatch, "0 20 5")
        f = mit_bauteil
        f._markiermodus_lager()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        (feder,) = f.aktuelle_konfiguration().federn
        assert feder.name == "auflage" and len(feder.auswahlen) == 2
        assert np.allclose(feder.steifigkeit_N_mm, [0, 20, 5])

    @pytest.mark.parametrize(
        "art, modus, antwort",
        [
            ("druck", "kraft", "0"),
            ("druck", "kraft", "a"),
            ("druck", "kraft", "1 2"),
            ("moment", "kraft", "0 0 0"),
            ("moment", "kraft", "1 2"),
            ("feder", "lager", "-1 2 3"),
            ("feder", "lager", "0 0 0"),
        ],
    )
    def test_unbrauchbare_zahlen_werden_gemeldet_und_legen_nichts_an(
        self, mit_bauteil, monkeypatch, art, modus, antwort
    ):
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        _Dialog.art_der_last = art
        _text(monkeypatch, antwort)
        f = mit_bauteil
        getattr(f, f"_markiermodus_{modus}")()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        assert meldungen and f._neue == []

    def test_das_komma_bleibt_dezimalzeichen(self, mit_bauteil, monkeypatch):
        _Dialog.art_der_last = "feder"
        _text(monkeypatch, "0,5 0 1,25")
        f = mit_bauteil
        f._markiermodus_lager()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        (feder,) = f.aktuelle_konfiguration().federn
        assert np.allclose(feder.steifigkeit_N_mm, [0.5, 0.0, 1.25])


class TestDerDialog:
    """Der echte `MarkierDialog`: symmetrisch oder eine Richtung, die ein Knopf umkehrt."""

    @staticmethod
    def _ebenenfund():
        from voxwerk.ui.flaechen import Ebenenfund

        return Ebenenfund(
            normale=np.array([0.0, 0.0, 1.0]),
            achse1=np.array([1.0, 0.0, 0.0]),
            achse2=np.array([0.0, 1.0, 0.0]),
            mittelpunkt_mm=np.array([30.0, 10.0, 10.0]),
            halbe_kanten_mm=np.array([30.0, 10.0]),
            abweichung_mm=0.0,
            dreiecke=2,
        )

    def test_voreingestellt_ist_der_offset_symmetrisch(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("geschuetzt", "g1", self._ebenenfund())
        assert d.seite() == "beidseitig"
        assert d._symmetrisch.isChecked()
        assert not d._richtung_knopf.isEnabled()

    def test_ohne_haken_gilt_eine_richtung_und_der_knopf_kehrt_sie_um(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("geschuetzt", "g1", self._ebenenfund())
        d._symmetrisch.setChecked(False)
        assert d._richtung_knopf.isEnabled()
        erste = d.seite()
        assert erste in ("ins Bauteil", "nach außen")
        d._richtung_knopf.click()
        zweite = d.seite()
        assert zweite in ("ins Bauteil", "nach außen") and zweite != erste
        d._richtung_knopf.click()
        assert d.seite() == erste  # bei erneutem Drücken wieder die andere

    def test_wieder_symmetrisch_gilt_beidseitig(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("geschuetzt", "g1", self._ebenenfund())
        d._symmetrisch.setChecked(False)
        d._symmetrisch.setChecked(True)
        assert d.seite() == "beidseitig"

    def test_ohne_ebene_gibt_es_die_wahl_nicht(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("geschuetzt", "g1", None)
        assert d._symmetrisch is None and d.seite() == "beidseitig"

    def test_mehrere_stellen_stehen_im_kopf(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("kraft", "k1", anzahl=3)
        assert "3" in d._kopf.text()

    def test_kraft_und_lager_haben_eine_art(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        assert MarkierDialog("kraft", "k1").unterart() == "kraft"
        assert MarkierDialog("lager", "l1").unterart() == "lager"
        assert MarkierDialog("geschuetzt", "g1").unterart() == "geschuetzt"
        d = MarkierDialog("kraft", "k1")
        d._unterart.setCurrentIndex(1)
        assert d.unterart() == "druck"
        d._unterart.setCurrentIndex(2)
        assert d.unterart() == "moment"
        e = MarkierDialog("lager", "l1")
        e._unterart.setCurrentIndex(1)
        assert e.unterart() == "feder"


class TestStrgLoslassen:
    """Strg loslassen nach dem Sammeln öffnet das Fenster zur Definition (Nutzer, 16.11.2026)."""

    @staticmethod
    def _loslassen(fenster, taste=None) -> None:
        from PySide6 import QtCore, QtGui

        taste = QtCore.Qt.Key.Key_Control if taste is None else taste
        ereignis = QtGui.QKeyEvent(
            QtCore.QEvent.Type.KeyRelease, taste, QtCore.Qt.KeyboardModifier.NoModifier
        )
        qt.QApplication.sendEvent(fenster, ereignis)
        qt.QApplication.processEvents()

    def test_strg_loslassen_legt_die_gesammelten_stellen_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS, strg=True)
        assert f._neue == []
        self._loslassen(f)
        (eintrag,) = [e for e in f._neue if e[0] == "kraft"]
        assert len(eintrag[2]) == 2 and f._sammlung == []
        assert _Dialog.gesehen[-1]["anzahl"] == 2

    def test_es_gilt_die_art_des_aktiven_modus(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_lager()
        _klicke(f, monkeypatch, OBEN, strg=True)
        self._loslassen(f)
        assert len(f.aktuelle_konfiguration().lager) == 1

    def test_ohne_gesammelte_stellen_passiert_nichts(self, mit_bauteil):
        f = mit_bauteil
        f._markiermodus_kraft()
        self._loslassen(f)
        assert f._neue == [] and _Dialog.gesehen == []

    def test_eine_andere_taste_loest_nichts_aus(self, mit_bauteil, monkeypatch):
        from PySide6 import QtCore

        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        self._loslassen(f, QtCore.Qt.Key.Key_Shift)
        assert f._neue == [] and len(f._sammlung) == 1

    def test_ein_abgebrochener_dialog_leert_die_sammlung(self, mit_bauteil, monkeypatch):
        import voxwerk.ui.qt.fenster as modul

        monkeypatch.setattr(modul, "MarkierDialog", _abbrechender_dialog())
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        self._loslassen(f)
        assert f._neue == [] and f._sammlung == []


class TestKameraWaehrendDesSammelns:
    """Beim Sammeln mit Strg bleibt das Bauteil drehbar und verschiebbar (Nutzer, 16.11.2026)."""

    def test_die_sammlung_bleibt_beim_bewegen_der_kamera(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        f._kamera_home()
        f.ansicht.view_isometric()
        assert len(f._sammlung) == 1 and f._neue == []

    def test_strg_loslassen_waehrend_einer_kamerabewegung_wartet_auf_deren_ende(
        self, mit_bauteil, monkeypatch
    ):
        import time

        f = mit_bauteil
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        f._kamerastil._aktiv = "rechts"  # die Maus zieht gerade
        TestStrgLoslassen._loslassen(f)
        assert f._neue == [] and len(f._sammlung) == 1
        f._kamerastil._aktiv = None  # losgelassen
        time.sleep(0.3)
        qt.QApplication.processEvents()
        assert len([e for e in f._neue if e[0] == "kraft"]) == 1


class TestAbbruchBeiZahlenfrage:
    """Audit B35 (05.12.2026): Strg-Sammlung, dann Druck/Moment/Feder und bei der Zahlenfrage
    abbrechen -- die Sammelfarbe blieb als Geist auf dem Bauteil stehen."""

    @pytest.mark.parametrize(
        ("modus", "unterart"), [("kraft", "druck"), ("kraft", "moment"), ("lager", "feder")]
    )
    def test_die_farben_sind_wieder_wie_vorher(self, mit_bauteil, monkeypatch, modus, unterart):
        from voxwerk.ui.qt.szene import FARBFELD

        f = mit_bauteil
        getattr(f, f"_markiermodus_{modus}")()
        netz = f.ansicht.actors["bauteil"].mapper.dataset
        vorher = np.array(netz.cell_data[FARBFELD], copy=True)
        _Dialog.art_der_last = unterart
        monkeypatch.setattr(type(f), "_frage_nach_zahlen", lambda *_a, **_k: None)
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        netz = f.ansicht.actors["bauteil"].mapper.dataset
        assert f._neue == [] and f._sammlung == []
        np.testing.assert_array_equal(np.asarray(netz.cell_data[FARBFELD]), vorher)
