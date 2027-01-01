# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Senkungen im Fenster: ein gemeinsamer Schutzbereich, und Bohrungen lassen sich verlängern
(Nutzer, 30.12.2026). Das Bauteil ist ein Klotz mit Sechskant, 45-Grad-Fase und Bohrung."""

from __future__ import annotations

import math

import numpy as np
import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("OCP")

SW = 7.2
W30 = math.radians(30.0)


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture(scope="module")
def klotz(tmp_path_factory):
    """40 x 40 x 20 mm; von oben Fase bis z = 19, Sechskant bis 16, Bohrung 4,5 mm durch."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    from voxwerk.postprocess.cad_koerper import _vielflaechner, schreibe_step

    def prisma(z0, r0, z1, r1):
        from scipy.spatial import ConvexHull

        w = np.arange(6) * np.pi / 3
        ring = np.column_stack([np.cos(w), np.sin(w)])
        p = np.vstack(
            [np.column_stack([20 + r * ring, np.full(6, z)]) for z, r in ((z0, r0), (z1, r1))]
        )
        h = ConvexHull(p)
        d = h.simplices.copy()
        a, b, c = (p[d[:, i]] for i in range(3))
        um = np.einsum("ij,ij->i", np.cross(b - a, c - a), h.equations[:, :3]) < 0
        d[um] = d[um][:, ::-1]
        return _vielflaechner(p, d)

    r = SW / math.sqrt(3.0)
    form = BRepPrimAPI_MakeBox(40.0, 40.0, 20.0).Shape()
    bohrer = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(20, 20, -1), gp_Dir(0, 0, 1)), 2.25, 30.0)
    schlag = 1.0 / math.cos(math.pi / 6)
    for werkzeug in (prisma(16, r, 19, r), prisma(19, r, 20, r + schlag), bohrer.Shape()):
        form = BRepAlgoAPI_Cut(form, werkzeug).Shape()
    pfad = tmp_path_factory.mktemp("klotz") / "klotz.step"
    schreibe_step(form, pfad)
    return pfad


@pytest.fixture
def fenster(anwendung, klotz, monkeypatch):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    monkeypatch.setattr(
        qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(klotz), ""))
    )
    monkeypatch.setattr(
        qt.QInputDialog,
        "getItem",
        staticmethod(lambda _e, _t, _x, items, *a, **k: (items[0], True)),
    )
    f._neu_aus_modell()
    yield f
    f.close()


def _orte():
    """Ein Punkt je Fläche (CAD): sechs Wände, sechs Fasen, Boden."""
    aus = []
    for i in range(6):
        e = np.array([math.cos(W30 + i * math.pi / 3), math.sin(W30 + i * math.pi / 3), 0.0])
        mitte = np.array([20.0, 20.0, 0.0])
        aus.append((mitte + SW / 2 * e + [0, 0, 17.5], -e))
        aus.append((mitte + (SW / 2 + 0.5) * e + [0, 0, 19.5], (-e + [0, 0, 1]) / math.sqrt(2)))
    aus.append((np.array([20.0 + 2.9, 20.0, 16.0]), np.array([0.0, 0.0, 1.0])))
    return aus


BOHRUNG = (np.array([22.25, 20.0, 8.0]), np.array([-1.0, 0.0, 0.0]))


def _lege_an(fenster, monkeypatch, art, orte, *, offset=2.0, weiter=(0.0, 0.0), name="mutter"):
    """Über den echten Dialog, ohne ihn zu zeigen."""
    from voxwerk.ui.qt.markierdialog import MarkierDialog

    gesehen = {}

    def exec_(dialog):
        dialog._name.setText(name)
        dialog._offset.setze_intern(offset)
        for feld, wert in zip(dialog._laengsfelder, weiter, strict=False):
            feld.setze_intern(wert)
        gesehen["felder"] = len(dialog._laengsfelder)
        gesehen["seite"] = dialog._symmetrisch is not None
        gesehen["verlaengerung"] = dialog.verlaengerung()
        return qt.QDialog.DialogCode.Accepted

    monkeypatch.setattr(MarkierDialog, "exec", exec_)
    if art is None:
        return gesehen
    s = fenster._system
    stellen = [fenster._stelle_aus_klick(s.punkt_hin(o), s.richtung_hin(n), art) for o, n in orte]
    fenster._markierung, fenster._unterart = art, art
    fenster._lege_an(art, stellen)
    return gesehen


def test_dreizehn_flaechen_ergeben_einen_bereich(fenster, monkeypatch):
    gesehen = _lege_an(fenster, monkeypatch, "geschuetzt", _orte())
    zonen = fenster.aktuelle_konfiguration().geschuetzt
    assert [(z.name, z.auswahl.art) for z in zonen] == [("mutter", "vertiefung")]
    assert gesehen == {"felder": 2, "seite": False, "verlaengerung": (0.0, 0.0)}
    zone = zonen[0].auswahl.erzeuge("z", np.eye(3), np.zeros(3))
    e = np.array([math.cos(W30), math.sin(W30), 0.0])
    m = np.array([20.0, 20.0, 0.0])
    punkte = [m + (SW / 2 + 1.98) * e + [0, 0, 17], m + (SW / 2 + 2.02) * e + [0, 0, 17]]
    punkte += [m + [4, 0, 14.05], m + [4, 0, 13.95]]
    assert zone.enthaelt(np.array(punkte)).tolist() == [True, False, True, False]
    fenster._zeige_markierungen()
    assert "zone_0" in fenster.ansicht.actors


def test_was_nicht_dazugehoert_bleibt_einzeln(fenster, monkeypatch):
    """Mitgewählt: die Oberseite des Klotzes (grenzt an die Fase) und die Unterseite."""
    oben = (np.array([5.0, 5.0, 20.0]), np.array([0.0, 0.0, 1.0]))
    unten = (np.array([5.0, 5.0, 0.0]), np.array([0.0, 0.0, -1.0]))
    _lege_an(fenster, monkeypatch, "geschuetzt", [*_orte(), oben, unten])
    zonen = fenster.aktuelle_konfiguration().geschuetzt
    assert [z.auswahl.art for z in zonen] == ["vertiefung", "quader", "quader"]
    assert [z.name for z in zonen] == ["mutter.1", "mutter.14", "mutter.15"]


def test_vier_aussenseiten_bleiben_vier_bereiche(fenster, monkeypatch):
    seiten = [([0, 20, 5], [-1, 0, 0]), ([40, 20, 5], [1, 0, 0])]
    seiten += [([20, 0, 5], [0, -1, 0]), ([20, 40, 5], [0, 1, 0])]
    orte = [(np.array(o, float), np.array(n, float)) for o, n in seiten]
    gesehen = _lege_an(fenster, monkeypatch, "geschuetzt", orte)
    assert [z.auswahl.art for z in fenster.aktuelle_konfiguration().geschuetzt] == ["quader"] * 4
    assert gesehen["felder"] == 0 and gesehen["seite"]


def test_eine_bohrung_verlaengern_und_wieder_aendern(fenster, monkeypatch):
    gesehen = _lege_an(fenster, monkeypatch, "lager", [BOHRUNG], weiter=(0.0, 3.0), name="lager1")
    assert gesehen["felder"] == 2
    assert "'lager1 - Schutzbereich'" in fenster.statusBar().currentMessage()
    fenster._vorgemerktes_uebernehmen()
    k = fenster.konfiguration
    assert [z.name for z in k.geschuetzt] == ["lager1 - Schutzbereich"]
    zone = k.geschuetzt[0].auswahl
    assert zone.art == "vertiefung"
    probe = np.array([[20.0, 24.2, -2.9], [20.0, 24.2, -3.1], [20.0, 24.2, 15.9]])
    drin = zone.erzeuge("z", np.eye(3), np.zeros(3)).enthaelt(probe)
    assert drin.tolist() == [True, False, True]

    # Aus der Liste geöffnet stehen die Werte wieder da und lassen sich ändern.
    from voxwerk.ui.bearbeiten import Treffer

    dialoge = _lege_an(fenster, monkeypatch, None, [], offset=1.5, weiter=(1.0, 0.5), name="lager1")
    fenster._bearbeite(Treffer("lager", "lager1", ("lager1 - Schutzbereich",)))
    werte = fenster.konfiguration.geschuetzt[0].auswahl.werte
    assert dialoge["felder"] == 2
    assert (werte["offset_mm"], werte["verlaengern_vor_mm"], werte["verlaengern_zurueck_mm"]) == (
        1.5,
        1.0,
        0.5,
    )


def test_ohne_verlaengerung_bleibt_der_hohlzylinder(fenster, monkeypatch):
    _lege_an(fenster, monkeypatch, "geschuetzt", [BOHRUNG])
    assert fenster.aktuelle_konfiguration().geschuetzt[0].auswahl.art == "hohlzylinder"
    fenster._vorgemerktes_uebernehmen()
    from voxwerk.ui.bearbeiten import Treffer

    _lege_an(fenster, monkeypatch, None, [], offset=2.0, weiter=(2.0, 0.0))
    fenster._bearbeite(Treffer("geschuetzt", "mutter"))
    zone = fenster.konfiguration.geschuetzt[0].auswahl
    assert zone.art == "vertiefung" and zone.werte["verlaengern_vor_mm"] == 2.0


def test_den_gemeinsamen_bereich_wieder_oeffnen(fenster, monkeypatch):
    _lege_an(fenster, monkeypatch, "geschuetzt", _orte())
    fenster._vorgemerktes_uebernehmen()
    from voxwerk.ui.bearbeiten import Treffer

    _lege_an(fenster, monkeypatch, None, [], offset=3.0, weiter=(0.0, 1.0))
    fenster._bearbeite(Treffer("geschuetzt", "mutter"))
    werte = fenster.konfiguration.geschuetzt[0].auswahl.werte
    assert (werte["offset_mm"], werte["verlaengern_zurueck_mm"]) == (3.0, 1.0)


def test_schraege_fasen_sind_ebene_flaechen(fenster):
    """Vier der sechs galten als um 0,177 mm gewölbt: Die Mitte ihres achsparallelen Kastens liegt
    nicht auf der Fläche, wenn sie schräg steht und kein Rechteck ist."""
    from voxwerk.ui.flaechen import Ebenenfund

    s = fenster._system
    for ort, normale in _orte()[1:12:2]:
        fund = fenster._flaechenfund(s.punkt_hin(ort))
        assert isinstance(fund, Ebenenfund)
        assert abs((np.asarray(fund.mittelpunkt_mm) - s.punkt_hin(ort)) @ normale) < 1e-6


def test_ohne_offset_stehen_keine_felder_zum_verlaengern_da(anwendung):
    """Vor dem ersten Anzeigen meldet Qt jede Zeile als unsichtbar; das Ausblenden fiel weg."""
    from voxwerk.ui.qt.markierdialog import MarkierDialog, Rahmen

    d = MarkierDialog("lager", "loch", None, rahmen=Rahmen(laengsachse="x"))
    d.show()
    try:
        assert [f.isVisible() for f in d._laengsfelder] == [False, False]
        d._offset.setValue(2.0)
        assert [f.isVisible() for f in d._laengsfelder] == [True, True]
        d._offset.setValue(0.0)
        assert [f.isVisible() for f in d._laengsfelder] == [False, False]
    finally:
        d.close()


@pytest.mark.parametrize("achse", [[0.0, 0.0, 1.0], [0.0, 0.6, -0.8]])
def test_die_enden_liegen_in_der_reihenfolge_der_felder(achse):
    """Seite 1 gehört zum ersten Feld, auch bei einer schrägen Bohrung mit umgekehrter Achse."""
    from types import SimpleNamespace

    from voxwerk.ui.bereiche import enden, zone_aus_fund
    from voxwerk.ui.flaechen import Zylinderfund

    system = SimpleNamespace(
        punkt_zurueck=np.asarray, richtung_zurueck=np.asarray, punkt_hin=np.asarray
    )
    mitte = np.array([5.0, 6.0, 7.0])
    fund = Zylinderfund(
        achse=np.array(achse),
        mittelpunkt_mm=mitte,
        radius_mm=3.0,
        laenge_mm=10.0,
        loch=True,
        abweichung_mm=0.0,
        dreiecke=40,
    )
    a, b = enden(zone_aus_fund(system, fund, 2.0, "beidseitig"))
    hin = (a - b) / np.linalg.norm(a - b)
    assert hin[2] > 0.0 and np.allclose(0.5 * (a + b), mitte)
    a2, b2 = enden(zone_aus_fund(system, fund, 2.0, "beidseitig", (4.0, 0.0)))
    np.testing.assert_allclose(a2, a + 4.0 * hin, atol=1e-6)
    np.testing.assert_allclose(b2, b, atol=1e-6)


def test_seite_1_und_2_stehen_im_bild_solange_der_dialog_offen_ist(fenster, monkeypatch):
    from voxwerk.ui.qt.markierbild import ENDMARKEN
    from voxwerk.ui.qt.markierdialog import MarkierDialog

    gesehen = []

    def marken():
        return [n for n in fenster.ansicht.actors if str(n).startswith(ENDMARKEN)]

    def exec_(dialog):
        dialog._offset.setze_intern(2.0)
        gesehen.append(bool(marken()))
        dialog._offset.setze_intern(0.0)
        gesehen.append(bool(marken()))
        dialog._offset.setze_intern(2.0)
        return qt.QDialog.DialogCode.Accepted

    monkeypatch.setattr(MarkierDialog, "exec", exec_)
    s = fenster._system
    ort, normale = BOHRUNG
    fenster._markierung = fenster._unterart = "lager"
    stelle = fenster._stelle_aus_klick(s.punkt_hin(ort), s.richtung_hin(normale), "lager")
    fenster._lege_an("lager", [stelle])
    assert gesehen == [True, False]
    assert not marken()
