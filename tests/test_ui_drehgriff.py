# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Drehen im Bild, während der Markierdialog offen ist (Nutzer, 21.12.2026).

„Wenn man das Offset festlegt, sollte man es direkt drehen können“, Vorbild ist Move in SolidCraft:
Der Dialog bleibt neben dem Bild stehen, die Zone und der Kraftpfeil sind schon zu sehen, und an
Ringen dreht man sie. Feld und Bild zeigen dabei immer dasselbe.

Hier läuft der **echte** `MarkierDialog` samt seiner Ereignisschleife; was der Nutzer darin tut,
kommt über einen Zeitgeber. Das Ziehen wird über Punkte in der Ringebene nachgestellt (die
Umrechnung der Mausposition macht VTK).
"""

from __future__ import annotations

import gc
import weakref
from pathlib import Path

import numpy as np
import pytest
import trimesh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
from PySide6 import QtCore, QtGui  # noqa: E402

from voxwerk.ui import drehgriff as dg  # noqa: E402
from voxwerk.ui.lasten import drehung_von  # noqa: E402

OBEN = (np.array([30.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
RECHTS = (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0]))


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, monkeypatch, tmp_path: Path):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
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
    f._neu_aus_modell()
    yield f
    f.close()


def _klicke(fenster, monkeypatch, treffer, tun=None, *, strg: bool = False, ok: bool = True):
    """Ein Klick; geht der Dialog auf, läuft `tun(dialog, bild)` darin, dann OK oder Abbrechen."""
    monkeypatch.setattr(type(fenster), "_picke", lambda _s, *a: treffer)
    monkeypatch.setattr(type(fenster), "_strg_gedrueckt", lambda _s: strg)
    fehler: list[BaseException] = []
    gelaufen: list[bool] = []

    def im_dialog() -> None:
        bild = fenster._markierbild
        assert bild is not None
        dialog = bild.dialog
        gelaufen.append(True)
        try:
            if tun is not None:
                tun(dialog, bild)
        except BaseException as grund:  # sonst hinge die Schleife des Dialogs
            fehler.append(grund)
            dialog.reject()
            return
        if ok:
            dialog._annehmen()
        else:
            dialog.reject()

    if not strg:
        QtCore.QTimer.singleShot(0, im_dialog)
    fenster._angeklickt()
    if fehler:
        raise fehler[0]
    if not strg:
        assert gelaufen, "der Dialog ging nicht auf"


def _zonen(fenster) -> list:
    return [g.auswahl for g in fenster.aktuelle_konfiguration().geschuetzt]


def _ziehe(bild, kennung, grad: float, *, raster: bool = False, los: bool = True) -> None:
    if kennung[0] == "kraft":
        bild.dialog._ringknopf.setChecked(True)  # „Kraft im Bild drehen“
    ring = bild.ringe.ring(kennung)
    assert bild.ringe.druecke(kennung, dg.ringpunkt(ring, 0.0))
    for teil in (0.5, 1.0):
        bild.ringe.ziehe(dg.ringpunkt(ring, teil * grad), raster=raster)
    if los:
        bild.ringe.lasse_los()


class TestOffsetBeimFestlegen:
    def test_zone_und_ring_stehen_schon_im_bild(self, fenster, monkeypatch):
        def tun(dialog, bild):
            assert "zone_0" in fenster.ansicht.actors
            assert bild.ringe.kennungen() == [("zone", 0)]
            assert dialog._bereichsmaske.isRowVisible(dialog._drehung)
            assert dialog._drehung.value() == pytest.approx(drehung_von(_zonen(fenster)[0]))

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert not [n for n in fenster.ansicht.actors if str(n).startswith("drehring")]

    def test_der_offset_zeichnet_die_zone_sofort_neu(self, fenster, monkeypatch):
        def tun(dialog, bild):
            dialog._offset.setValue(5.0)
            assert _zonen(fenster)[0].werte["kanten_mm"][2] == pytest.approx(10.0)

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_ziehen_dreht_zone_und_feld(self, fenster, monkeypatch):
        gemerkt = {}

        def tun(dialog, bild):
            start = drehung_von(_zonen(fenster)[0])
            _ziehe(bild, ("zone", 0), 40.0)
            gemerkt["soll"] = dg.halbkreis(start + 40.0)
            assert dialog._drehung.value() == pytest.approx(gemerkt["soll"], abs=0.051)
            assert drehung_von(_zonen(fenster)[0]) == pytest.approx(gemerkt["soll"])

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert drehung_von(_zonen(fenster)[0]) == pytest.approx(gemerkt["soll"])

    def test_waehrend_des_ziehens_laeuft_das_feld_mit(self, fenster, monkeypatch):
        def tun(dialog, bild):
            start = drehung_von(_zonen(fenster)[0])
            _ziehe(bild, ("zone", 0), 25.0, los=False)
            assert dialog._drehung.value() == pytest.approx(dg.halbkreis(start + 25.0), abs=0.051)
            bild.ringe.lasse_los()

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_strg_rastet_in_15_grad_ein(self, fenster, monkeypatch):
        def tun(dialog, bild):
            dialog._drehung.setValue(4.0)
            _ziehe(bild, ("zone", 0), 40.0, raster=True)

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert drehung_von(_zonen(fenster)[0]) == pytest.approx(45.0)

    def test_eintippen_und_danach_der_offset_die_drehung_bleibt(self, fenster, monkeypatch):
        def tun(dialog, bild):
            dialog._drehung.setValue(30.0)
            assert drehung_von(_zonen(fenster)[0]) == pytest.approx(30.0)
            dialog._offset.setValue(1.5)

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, tun)
        (zone,) = _zonen(fenster)
        assert drehung_von(zone) == pytest.approx(30.0)
        assert zone.werte["kanten_mm"][2] == pytest.approx(3.0)

    def test_abbrechen_laesst_nichts_zurueck(self, fenster, monkeypatch):
        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, lambda _d, b: _ziehe(b, ("zone", 0), 40.0), ok=False)
        assert fenster._neue == [] and _zonen(fenster) == []
        assert "zone_0" not in fenster.ansicht.actors

    def test_ohne_drehen_entsteht_dieselbe_zone_wie_bisher(self, fenster, monkeypatch):
        from voxwerk.ui.bereiche import zone_aus_fund

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN)
        (zone,) = _zonen(fenster)
        fund = fenster._flaechenfund(OBEN[0])
        erwartet = zone_aus_fund(fenster._system, fund, 3.0, "beidseitig")
        np.testing.assert_array_equal(zone.werte["achsen"], erwartet.werte["achsen"])

    def test_mehrere_stellen_haben_je_einen_ring(self, fenster, monkeypatch):
        winkel = {}

        def tun(dialog, bild):
            assert bild.ringe.kennungen() == [("zone", 0), ("zone", 1)]
            assert not dialog._bereichsmaske.isRowVisible(dialog._drehung)
            winkel["erste"] = drehung_von(_zonen(fenster)[0])
            winkel["zweite"] = drehung_von(_zonen(fenster)[1])
            _ziehe(bild, ("zone", 1), 30.0)

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, strg=True)
        _klicke(fenster, monkeypatch, RECHTS, tun)
        erste, zweite = _zonen(fenster)
        assert drehung_von(erste) == pytest.approx(winkel["erste"])
        assert drehung_von(zweite) == pytest.approx(dg.halbkreis(winkel["zweite"] + 30.0))


def test_die_kamera_bleibt_waehrend_der_dialog_offen_ist(fenster, monkeypatch):
    def lage():
        return np.array([np.asarray(teil) for teil in fenster.ansicht.camera_position])

    # Nach dem Laden passt das Fenster den Ausschnitt noch einmal selbst ein (`_kamera_einpassen`).
    qt.QApplication.processEvents()
    vorher = lage()

    def tun(dialog, bild):
        dialog._offset.setValue(8.0)
        _ziehe(bild, ("zone", 0), 40.0)

    fenster._markiermodus_geschuetzt()
    _klicke(fenster, monkeypatch, OBEN, tun)
    np.testing.assert_allclose(lage(), vorher)


class TestKraftBeimFestlegen:
    def test_der_naechste_zug_zaehlt_vom_gemerkten_winkel(self, fenster, monkeypatch):
        def tun(dialog, bild):
            _ziehe(bild, ("kraft", 0), 30.0)
            assert bild.ringe.ring(("kraft", 0)).start_grad == pytest.approx(30.0)
            _ziehe(bild, ("kraft", 1), 20.0)
            _ziehe(bild, ("kraft", 0), 15.0)
            assert dialog.kraftwinkel()[1] == pytest.approx((45.0, 20.0, 0.0))

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)

        def spaeter(dialog, bild):  # beim Bearbeiten stehen dieselben Winkel da
            assert dialog.kraftwinkel()[1] == pytest.approx((45.0, 20.0, 0.0))
            for k in range(3):
                dialog.setze_gezogenes(("kraft", k), 0.0)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, spaeter)
        (kraft,) = fenster.aktuelle_konfiguration().kraefte
        np.testing.assert_allclose(kraft.kraft_N, [0.0, 0.0, -100.0], atol=1e-9)

    def test_ohne_gemerktes_folgen_die_winkel_aus_der_richtung(self, fenster, monkeypatch):
        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, lambda _d, b: _ziehe(b, ("kraft", 1), 30.0))
        fenster._markiermodus_kraft()
        fenster._kraftwinkel.clear()  # wie nach dem Öffnen einer Datei

        def tun(dialog, bild):
            assert dialog.kraftwinkel()[1] == pytest.approx((0.0, 30.0, 0.0), abs=1e-6)

        _klicke(fenster, monkeypatch, OBEN, tun)

    @pytest.mark.parametrize("kennung", [("kraft", 0), ("zone", 0)])
    def test_doppelklick_oeffnet_ein_feld_fuer_den_winkel(self, fenster, monkeypatch, kennung):
        from voxwerk.ui.qt import drehgriff as qd

        monkeypatch.setattr(qd.Ringgriffe, "_getroffen", lambda _s: kennung)

        def tun(dialog, bild):
            dialog._offset.setValue(2.0)
            dialog._ringknopf.setChecked(kennung[0] == "kraft")
            iren = fenster.ansicht.iren.interactor
            for wiederholt in (0, 1):
                iren.SetEventInformation(50, 50, 0, 0, chr(0), wiederholt, None)
                iren.LeftButtonPressEvent()
                iren.LeftButtonReleaseEvent()
            feld = bild.winkelfeld
            assert feld is not None and feld.isVisible()
            feld.zahl.lineEdit().setText("25")
            feld.fertig()
            assert bild.ringe.ring(kennung).start_grad == pytest.approx(25.0)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_die_kugel_hat_vorrang_vor_einem_ring_der_sie_kreuzt(self, fenster, monkeypatch):
        """Im echten Fenster griff man statt des grünen den blauen Ring, der darüber lief."""
        from voxwerk.ui.qt import drehgriff as qd

        def bildpunkte(_ansicht, punkte):  # das Testfenster ist nie sichtbar und 0 x 0 Pixel groß
            return np.asarray(punkte) @ np.array([[40.0, 5.0], [7.0, 40.0], [20.0, 25.0]]) + 500.0

        monkeypatch.setattr(qd, "bildpunkte", bildpunkte)

        def tun(dialog, bild):
            dialog._ringknopf.setChecked(True)
            iren = fenster.ansicht.iren.interactor
            for k in range(3):
                ort = dg.ringpunkt(bild.ringe.ring(("kraft", k)), 0.0)
                x, y = bildpunkte(fenster.ansicht, np.array([ort]))[0]
                iren.SetEventInformation(round(x), round(y), 0, 0, chr(0), 0, None)
                # Ein anderer Ring läuft genau durch die Kugel und läge dem Zeiger näher.
                monkeypatch.setattr(dg, "abstand_zum_linienzug", lambda *_a: 0.0)
                assert bild.ringe._getroffen() == ("kraft", k)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_esc_im_winkelfeld_aendert_nichts(self, fenster, monkeypatch):
        from PySide6 import QtCore, QtTest

        def tun(dialog, bild):
            dialog._ringknopf.setChecked(True)
            bild._winkel_eingeben(("kraft", 0))
            feld = bild.winkelfeld
            feld.zahl.lineEdit().setText("25")
            QtTest.QTest.keyClick(feld.zahl, QtCore.Qt.Key.Key_Escape)
            assert bild.ringe.ring(("kraft", 0)).start_grad == 0.0
            assert dialog.isVisible()

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_der_vorschlag_steht_im_cad_auch_bei_gekippter_lage(self, anwendung):
        """Der Fund steht im Druckkoordinatensystem; ohne Umrechnung war die Kraft falsch."""
        from types import SimpleNamespace

        from voxwerk.ui.qt.markierdialog import _vorschlagsrichtung

        r = dg.drehmatrix([1.0, 0.0, 0.0], 90.0)  # CAD -> Druck
        fund = SimpleNamespace(normale=r @ np.array([0.0, 1.0, 0.0]))
        assert _vorschlagsrichtung(fund, lambda v: r.T @ v) == pytest.approx((0.0, -1.0, 0.0))

    def test_die_ringe_kommen_erst_mit_dem_knopf(self, fenster, monkeypatch):
        """Alle Ringe zugleich waren undurchsichtig (Nutzer, 31.12.2026): nie beide Sorten."""

        def tun(dialog, bild):
            assert "kraftpfeil_0_0" in fenster.ansicht.actors
            assert bild.ringe.kennungen() == []
            dialog._offset.setValue(2.0)
            assert bild.ringe.kennungen() == [("zone", 0)]
            dialog._ringknopf.setChecked(True)
            # Alle drei, auch der um die Achse der Kraft (Nutzer: „die grüne sieht man nicht“).
            assert bild.ringe.kennungen() == [("kraft", 0), ("kraft", 1), ("kraft", 2)]
            dialog._ringknopf.setChecked(False)
            assert bild.ringe.kennungen() == [("zone", 0)]

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_ziehen_dreht_die_kraft(self, fenster, monkeypatch):
        def tun(dialog, bild):
            _ziehe(bild, ("kraft", 0), 30.0)
            # Fx, Fy, Fz laufen mit, der Betrag bleibt (Frage des Nutzers, 21.12.2026).
            felder = [f.value() for f in dialog._komponenten]
            soll = 100.0 * dg.drehe([0, 0, -1.0], [1.0, 0, 0], 30.0)
            np.testing.assert_allclose(felder, soll, atol=0.0051)
            assert dialog._betrag.value() == pytest.approx(100.0)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)
        (kraft,) = fenster.aktuelle_konfiguration().kraefte
        # Genauer als die drei Stellen der Felder: Es gilt der gezogene Winkel selbst.
        soll = 100.0 * dg.drehe([0.0, 0.0, -1.0], [1.0, 0.0, 0.0], 30.0)
        np.testing.assert_allclose(kraft.kraft_N, soll, atol=1e-9)

    def test_ein_feld_von_hand_gilt_danach_wieder(self, fenster, monkeypatch):
        def tun(dialog, bild):
            _ziehe(bild, ("kraft", 0), 30.0)
            for feld, wert in zip(dialog._komponenten, (100.0, 0.0, 0.0), strict=True):
                feld.setValue(wert)

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)
        (kraft,) = fenster.aktuelle_konfiguration().kraefte
        np.testing.assert_allclose(kraft.kraft_N, [100.0, 0.0, 0.0], atol=1e-9)

    def test_mit_offset_kommt_der_ring_der_zone_dazu(self, fenster, monkeypatch):
        def tun(dialog, bild):
            assert ("zone", 0) not in bild.ringe.kennungen()
            dialog._offset.setValue(2.0)
            assert ("zone", 0) in bild.ringe.kennungen()
            dialog._offset.setValue(0.0)
            assert ("zone", 0) not in bild.ringe.kennungen()

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_druck_hat_keine_ringe_fuer_die_richtung(self, fenster, monkeypatch):
        def tun(dialog, bild):
            assert dialog._ringknopf is None
            assert bild.ringe.kennungen() == []
            dialog._druck.setze_intern(1.0)

        fenster._markiermodus_druck()
        _klicke(fenster, monkeypatch, OBEN, tun)

    def test_eine_nullkraft_beim_tippen_stoert_nicht(self, fenster, monkeypatch):
        def tun(dialog, bild):
            dialog._ringknopf.setChecked(True)
            dialog._komponenten[2].setValue(0.0)
            assert ("kraft", 0) not in bild.ringe.kennungen()
            dialog._komponenten[0].setValue(1.0)
            assert ("kraft", 1) in bild.ringe.kennungen()

        fenster._markiermodus_kraft()
        _klicke(fenster, monkeypatch, OBEN, tun)


class TestBearbeiten:
    def _angelegt(self, fenster, monkeypatch, modus: str, tun=None) -> None:
        getattr(fenster, f"_markiermodus_{modus}")()
        _klicke(fenster, monkeypatch, OBEN, tun)
        getattr(fenster, f"_markiermodus_{modus}")()

    def test_eine_vorhandene_zone_drehen(self, fenster, monkeypatch):
        self._angelegt(fenster, monkeypatch, "geschuetzt")

        def tun(dialog, bild):
            dialog._drehung.setValue(-20.0)
            assert drehung_von(_zonen(fenster)[0]) == pytest.approx(-20.0)

        _klicke(fenster, monkeypatch, OBEN, tun)
        assert drehung_von(_zonen(fenster)[0]) == pytest.approx(-20.0)

    def test_ein_neuer_offset_behaelt_die_drehung(self, fenster, monkeypatch):
        self._angelegt(fenster, monkeypatch, "geschuetzt", lambda d, _b: d._drehung.setValue(35.0))
        _klicke(fenster, monkeypatch, OBEN, lambda d, _b: d._offset.setValue(1.0))
        (zone,) = _zonen(fenster)
        assert drehung_von(zone) == pytest.approx(35.0)
        assert zone.werte["kanten_mm"][2] == pytest.approx(2.0)

    def test_eine_vorhandene_kraft_drehen(self, fenster, monkeypatch):
        self._angelegt(fenster, monkeypatch, "kraft")
        _klicke(fenster, monkeypatch, OBEN, lambda _d, b: _ziehe(b, ("kraft", 1), 90.0))
        (kraft,) = fenster.aktuelle_konfiguration().kraefte
        np.testing.assert_allclose(kraft.kraft_N, [-100.0, 0.0, 0.0], atol=1e-9)

    def test_abbrechen_stellt_alles_genau_wieder_her(self, fenster, monkeypatch):
        self._angelegt(fenster, monkeypatch, "geschuetzt")
        (vorher,) = _zonen(fenster)
        _klicke(fenster, monkeypatch, OBEN, lambda _d, b: _ziehe(b, ("zone", 0), 40.0), ok=False)
        (nachher,) = _zonen(fenster)
        np.testing.assert_array_equal(nachher.werte["achsen"], vorher.werte["achsen"])


class TestNurDasBildIstBedienbar:
    def test_leiste_und_kuerzel_sind_gesperrt_das_bild_nicht(self, fenster, monkeypatch):
        druck = QtGui.QMouseEvent(
            QtCore.QEvent.Type.MouseButtonPress,
            QtCore.QPointF(1, 1),
            QtCore.QPointF(1, 1),
            QtCore.Qt.MouseButton.LeftButton,
            QtCore.Qt.MouseButton.LeftButton,
            QtCore.Qt.KeyboardModifier.NoModifier,
        )
        knopf = next(iter(fenster._knoepfe.values()))

        def tun(dialog, bild):
            assert not dialog.isModal()
            assert fenster.eventFilter(knopf, druck)
            assert not fenster.eventFilter(fenster.ansicht, druck)
            assert not fenster.eventFilter(dialog._offset, druck)
            kuerzel = QtGui.QShortcutEvent(QtGui.QKeySequence("Ctrl+S"), 1, False)
            assert fenster.eventFilter(QtGui.QAction(fenster), kuerzel)

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, tun)
        assert not fenster.eventFilter(knopf, druck)

    def test_ein_klick_ins_bild_markiert_nichts_weiter(self, fenster, monkeypatch):
        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, lambda _d, _b: fenster._angeklickt())
        assert len(fenster._neue) == 1

    def test_das_fenster_schliesst_nicht_unter_dem_dialog_weg(self, fenster, monkeypatch):
        def tun(dialog, bild):
            ereignis = QtGui.QCloseEvent()
            fenster.closeEvent(ereignis)
            assert not ereignis.isAccepted()

        fenster._markiermodus_geschuetzt()
        _klicke(fenster, monkeypatch, OBEN, tun)


def test_ein_doppelklick_links_laesst_den_kamerastil_stehen(fenster):
    """pyvista setzte danach seinen Trackball-Stil ein: links drehte das Bild (auch in 0.10.0)."""
    iren = fenster.ansicht.iren
    iren.interactor.SetEventInformation(200, 200, 0, 0, chr(0), 0, None)
    for _ in range(2):
        iren.interactor.LeftButtonPressEvent()
        iren.interactor.LeftButtonReleaseEvent()
    assert iren.interactor.GetInteractorStyle() is fenster._kamerastil


def test_der_knopf_drehen_ist_weg():
    from voxwerk.ui.qt.leiste import alle_befehle

    assert "markieren.drehen" not in [b.kennung for b in alle_befehle()]


def test_kein_kreis_haelt_die_ringe_fest(fenster, monkeypatch):
    refs = []
    fenster._markiermodus_geschuetzt()
    gc.collect()
    gc.disable()
    try:
        _klicke(
            fenster,
            monkeypatch,
            OBEN,
            lambda _d, b: refs.extend([weakref.ref(b), weakref.ref(b.ringe)]),
        )
        assert [r() for r in refs] == [None, None]
    finally:
        gc.enable()
