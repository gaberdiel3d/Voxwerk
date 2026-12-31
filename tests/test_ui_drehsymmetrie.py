# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Drehsymmetrie im Fenster: zwei Klicks, die Maske, die Liste und die Linien (31.12.2026)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
import trimesh
from test_ui_drehgriff import anwendung  # noqa: F401

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

from voxwerk.config.lesen import DrehsymmetrieAngabe, SymmetrieAngabe  # noqa: E402
from voxwerk.ui.qt import varianten  # noqa: E402

MITTE = np.array([50.0, 30.0, 0.0])


@pytest.fixture
def rad(anwendung, monkeypatch, tmp_path):  # noqa: F811
    """Scheibe mit Bohrung in der Mitte und einer am Rand (Richtung 90°)."""
    import shapely.geometry as sg

    from voxwerk.ui.qt.fenster import Hauptfenster

    form = sg.Point(0, 0).buffer(25, 32)
    form = form.difference(sg.Point(0, 0).buffer(5, 16)).difference(sg.Point(0, 17).buffer(3, 16))
    netz = trimesh.creation.extrude_polygon(form, 8.0)
    netz.apply_translation(MITTE)
    netz.export(tmp_path / "rad.stl")
    monkeypatch.setattr(
        qt.QFileDialog,
        "getOpenFileName",
        staticmethod(lambda *a, **k: (str(tmp_path / "rad.stl"), "")),
    )
    monkeypatch.setattr(
        qt.QInputDialog,
        "getItem",
        staticmethod(
            lambda _e, _t, _x, items, *a, **k: ("mm" if "mm" in items else items[0], True)
        ),
    )
    f = Hauptfenster()
    f._neu_aus_modell()
    yield f
    f.close()


@pytest.fixture
def gemeldet(monkeypatch):
    texte: list[str] = []
    for art in ("warning", "information"):
        monkeypatch.setattr(qt.QMessageBox, art, staticmethod(lambda *a: texte.append(a[2])))
    return texte


def _klicke(f, monkeypatch, ort_cad, normale=(0, 0, 1)):
    ort = f._system.punkt_hin(np.asarray(ort_cad, float))
    treffer = (ort, f._system.richtung_hin(np.asarray(normale, float)))
    monkeypatch.setattr(type(f), "_picke", lambda _s, *a: treffer)
    f._angeklickt()


def _facette(r):
    """Ein Punkt mitten auf der ersten Facette einer Bohrung mit 64 Ecken."""
    w = np.pi / 64
    return r * np.cos(w) * np.array([np.cos(w), np.sin(w), 0.0])


def _waehle(f, monkeypatch):
    f._markiermodus_symmetrie_dreh()
    _klicke(f, monkeypatch, MITTE + _facette(5) + (0, 0, 4), (-1, 0, 0))
    _klicke(f, monkeypatch, MITTE + (0, 17, 4) + _facette(3), (-1, 0, 0))
    return f._symmetriefenster


def _eintrag(f):
    f._arbeitsoberflaeche.aktualisiere()
    baum = f._arbeitsoberflaeche.baum
    for i in range(baum.topLevelItemCount()):
        for j in range(baum.topLevelItem(i).childCount()):
            kind = baum.topLevelItem(i).child(j)
            if kind.data(0, varianten.ROLLE_ALLGEMEIN) == "drehsymmetrie":
                assert baum.topLevelItem(i).text(0) == "Symmetrie"
                return kind
    return None


def _linien(f):
    return [n for n in f.ansicht.actors if n.startswith("drehsymmetrie_")]


def test_zwei_klicks_und_die_anzahl(rad, monkeypatch, gemeldet):
    w = _waehle(rad, monkeypatch)
    assert [k.text() for k in w.auswahlknoepfe] == ["✓ Bohrung", "✓ Bohrung"]
    w._anzahl.setValue(5)
    assert w._abschnitt.text() == "je Abschnitt 72°"
    assert w._winkel.value() == pytest.approx(90.0, abs=0.1)
    assert rad.ansicht.actors["drehsymmetrie_teilung"].mapper.dataset.n_lines == 8
    w.accept()
    d = rad.aktuelle_konfiguration().drehsymmetrie
    assert not gemeldet and (d.anzahl, d.gespiegelt) == (5, False)
    assert np.allclose(d.achse_punkt_mm[:2], MITTE[:2], atol=0.02)
    assert abs(d.achse_richtung[2]) == pytest.approx(1.0, abs=1e-6)
    # Es zählt die Mitte der Randbohrung, nicht der angeklickte Punkt auf ihrer Wand.
    assert np.allclose(d.nullpunkt_mm[:2], MITTE[:2] + (0, 17), atol=0.05)
    assert rad._markierung == "aus" and rad._symmetriefenster is None
    assert _eintrag(rad).text(0) == "Drehsymmetrie · 5 Teilungen"
    assert rad.gezeigt["drehsymmetrie"] == 5


def test_abbrechen_laesst_alles_wie_es_war(rad, monkeypatch, gemeldet):
    w = _waehle(rad, monkeypatch)
    assert _linien(rad)
    w.reject()
    assert rad.aktuelle_konfiguration().drehsymmetrie is None and _eintrag(rad) is None
    assert not _linien(rad)


def test_bearbeiten_und_loeschen_aus_der_liste(rad, monkeypatch, gemeldet):
    _waehle(rad, monkeypatch).accept()
    vorher = rad.konfiguration.drehsymmetrie
    rad._drehsymmetrie_festlegen()
    w = rad._symmetriefenster
    assert [k.text() for k in w.auswahlknoepfe] == ["✓ festgelegt"] * 2 and w._ok.isEnabled()
    assert np.array_equal(w.ergebnis.nullpunkt_mm, vorher.nullpunkt_mm)
    w._winkel.setValue(30.0)
    w._gespiegelt.setChecked(True)
    w.accept()
    d = rad.konfiguration.drehsymmetrie
    assert d.gespiegelt and d.winkel_grad == pytest.approx(30.0)
    assert np.linalg.norm(d.arm_mm) == pytest.approx(np.linalg.norm(vorher.arm_mm))
    eintrag = _eintrag(rad)
    assert "gespiegelt" in eintrag.toolTip(0)
    rad._arbeitsoberflaeche.baum.setCurrentItem(eintrag)
    rad._arbeitsoberflaeche._auswahl_loeschen()
    assert rad.konfiguration.drehsymmetrie is None and _eintrag(rad) is None
    assert not _linien(rad)


def test_nur_den_nullpunkt_neu_waehlen(rad, monkeypatch, gemeldet):
    w = _waehle(rad, monkeypatch)
    w.auswahlknoepfe[1].click()
    _klicke(rad, monkeypatch, MITTE + (12, 0, 8))  # ein Punkt auf der Oberseite
    assert w.auswahlknoepfe[1].text() == "✓ Punkt"
    assert w.ergebnis.winkel_grad == pytest.approx(0.0, abs=0.1)
    assert np.allclose(w.ergebnis.achse_punkt_mm[:2], MITTE[:2], atol=0.02)


def test_eine_ebene_flaeche_gibt_keine_drehachse(rad, monkeypatch, gemeldet):
    rad._markiermodus_symmetrie_dreh()
    _klicke(rad, monkeypatch, MITTE + (12, 0, 8))
    w = rad._symmetriefenster
    assert "keine Bohrung" in w._hinweis.text() and w.auswahlknoepfe[0].isChecked()
    assert not w._ok.isEnabled()


def test_dieselbe_bohrung_als_nullpunkt_nimmt_den_klick(rad, monkeypatch, gemeldet):
    rad._markiermodus_symmetrie_dreh()
    for _ in range(2):
        _klicke(rad, monkeypatch, MITTE + _facette(5) + (0, 0, 4), (-1, 0, 0))
    assert rad._symmetriefenster.ergebnis.winkel_grad == pytest.approx(180 / 64, abs=0.1)


def test_nicht_zusammen_mit_einer_ebene(rad, monkeypatch, gemeldet):
    _waehle(rad, monkeypatch).accept()
    rad._markiermodus_symmetrie_mitte()
    assert "gehen nicht zusammen" in gemeldet[0] and rad._markierung == "aus"
    ebene = SymmetrieAngabe("m", MITTE, np.array([1.0, 0, 0]))
    rad.konfiguration = replace(rad.konfiguration, drehsymmetrie=None, symmetrie=(ebene,))
    rad._markiermodus_symmetrie_dreh()
    assert len(gemeldet) == 2 and rad._symmetriefenster is None


@pytest.mark.parametrize("richtung", [(0, 0, 1), (0, 0, -1), (0, 1, 0), (1, 0, 0), (1, 1, 0)])
def test_der_winkel_laesst_sich_setzen_und_wieder_lesen(richtung):
    d = DrehsymmetrieAngabe(MITTE, np.array(richtung), MITTE + (3.0, 4.0, 5.0), 3, False)
    for grad in (0.0, 45.0, 200.0):
        assert d.mit_winkel(grad).winkel_grad == pytest.approx(grad, abs=1e-6)
    gleich = d.mit_winkel(d.winkel_grad)
    assert np.allclose(gleich.nullpunkt_mm, d.nullpunkt_mm)


@pytest.mark.parametrize("art, zahl", [("drehsymmetrie", 2), ("symmetrie", 1)])
def test_auch_an_der_gebauten_aufgabe_sind_die_linien_im_bild(anwendung, tmp_path, art, zahl):  # noqa: F811
    """Nach „Übernehmen“ zeichnet ein anderer Weg das Bild; dort fehlte auch die Symmetrieebene."""
    import test_symmetrie as sym
    import yaml

    from voxwerk.ui.qt.fenster import Hauptfenster

    (tmp_path / "materials").mkdir()
    (tmp_path / "materials" / "pruefmaterial.yaml").write_text(sym.MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(sym.LAENGE, sym.BREITE, sym.HOEHE))
    balken.apply_translation([sym.LAENGE / 2, sym.BREITE / 2, sym.HOEHE / 2])
    balken.export(tmp_path / "balken.stl")
    daten = yaml.safe_load(sym._text(sym.MITTE_Y if art == "symmetrie" else None))
    if art == "drehsymmetrie":
        daten[art] = {
            "achse_punkt_mm": [30, 10, 0],
            "achse_richtung": [0, 0, 1],
            "nullpunkt_mm": [55, 10, 3],
            "anzahl": 2,
            "gespiegelt": False,
        }
    (tmp_path / "k.yaml").write_text(yaml.safe_dump(daten), encoding="utf-8")
    f = Hauptfenster()
    try:
        f.oeffne(tmp_path / "k.yaml")
        assert f.aufbau is not None
        assert f.gezeigt[art] == zahl
        assert any(n.startswith(f"{art}_") for n in f.ansicht.actors)
    finally:
        f.close()
