# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Messen mit zwei Auswahlfeldern neben dem Bild (Nutzer, 01.01.2027)."""

from __future__ import annotations

import numpy as np
import pytest
from test_ui_drehgriff import anwendung  # noqa: F401
from test_ui_drehsymmetrie import AUSSEN, KNAUF, _klicke, knauf  # noqa: F401

pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

UNTEN = (KNAUF + (10, 0, 0), (0, 0, -1))
OBEN = (KNAUF + (2, 0, 18), (0, 0, 1))
ABSATZ = (KNAUF + (15, 0, 10), (0, 0, 1))
MANTEL = (AUSSEN, (0.5, -0.87, 0))


@pytest.fixture
def f(knauf):  # noqa: F811
    knauf._messmodus_umschalten()
    return knauf


def _felder(f) -> list[str]:
    return [k.text() for k in f._messfenster.auswahlknoepfe]


def _wartend(f) -> list[bool]:
    return [k.isChecked() for k in f._messfenster.auswahlknoepfe]


def _im_bild(f) -> list[str]:
    return [str(n) for n in f.ansicht.actors if str(n).startswith("messung_")]


def test_zwei_flaechen_geben_werte_und_abstand(f, monkeypatch):
    m = f._messfenster
    assert m.isVisible() and _felder(f) == ["Auswählen"] * 2 and _wartend(f) == [True, False]
    _klicke(f, monkeypatch, *UNTEN)
    assert _felder(f) == ["✓ Fläche", "Auswählen"] and _wartend(f) == [False, True]
    assert m.werte[0].text().startswith("Flächeninhalt: ") and m.abstand.text() == ""
    _klicke(f, monkeypatch, *ABSATZ)
    assert _felder(f) == ["✓ Fläche"] * 2 and _wartend(f) == [False, True]
    assert m.abstand.text() == "Abstand der Flächen: 10,00 mm"
    assert "messung_paar" in _im_bild(f)


def test_im_bild_stehen_nur_a_und_b(f, monkeypatch):
    texte = []
    echt = type(f.ansicht).add_point_labels

    def merke(ansicht, punkte, namen, *a, **k):
        texte.append((namen[0], np.asarray(punkte)[0]))
        return echt(ansicht, punkte, namen, *a, **k)

    monkeypatch.setattr(type(f.ansicht), "add_point_labels", merke)
    _klicke(f, monkeypatch, *UNTEN)
    texte.clear()
    _klicke(f, monkeypatch, *ABSATZ)
    assert [name for name, _ort in texte] == ["A", "B"]
    for (_name, ort), (klick, _n) in zip(texte, (UNTEN, ABSATZ), strict=True):
        assert np.allclose(ort, f._system.punkt_hin(np.asarray(klick, float)))


def test_eine_auswahl_laesst_sich_einzeln_ersetzen(f, monkeypatch):
    _klicke(f, monkeypatch, *UNTEN)
    _klicke(f, monkeypatch, *ABSATZ)
    _klicke(f, monkeypatch, *OBEN)
    f._messfenster.auswahlknoepfe[0].click()
    assert _wartend(f) == [True, False]
    _klicke(f, monkeypatch, *ABSATZ)
    assert f._messfenster.abstand.text() == "Abstand der Flächen: 8,00 mm"
    assert _wartend(f) == [False, True]


def test_a_bleibt_und_jeder_weitere_klick_ist_b(f, monkeypatch):
    for klick in (UNTEN, MANTEL, ABSATZ, OBEN):
        _klicke(f, monkeypatch, *klick)
    assert f._messfenster.abstand.text() == "Abstand der Flächen: 18,00 mm"
    _klicke(f, monkeypatch, *MANTEL)
    assert _felder(f) == ["✓ Fläche", "✓ Runde Außenfläche"]
    assert f._messfenster.werte[1].text() == "Durchmesser: 40,00 mm\nLänge: 10,00 mm"


def test_von_einer_ecke_aus(f, monkeypatch):
    ecke = np.array([27.0, 40 + np.sqrt(20**2 - 3**2), 10.0])  # Kerbe trifft Außenrand, oben
    _klicke(f, monkeypatch, ecke, (0, 0, 1))
    assert _felder(f) == ["✓ Ecke", "Auswählen"]
    _klicke(f, monkeypatch, *UNTEN)
    assert f._messfenster.abstand.text() == "Kleinster Abstand: 10,00 mm"


def test_mit_b_stehen_die_buchstaben_wo_gemessen_wird(f, monkeypatch):
    orte = {}
    echt = type(f.ansicht).add_point_labels

    def merke(ansicht, punkte, namen, *a, **k):
        orte[namen[0]] = np.asarray(punkte)[0]
        return echt(ansicht, punkte, namen, *a, **k)

    monkeypatch.setattr(type(f.ansicht), "add_point_labels", merke)
    _klicke(f, monkeypatch, *OBEN)
    _klicke(f, monkeypatch, KNAUF + (20, 0, 10), (0, 0, 1))  # die äußere Kante
    assert f._messfenster.abstand.text().endswith("Kleinster Abstand: 17,00 mm")
    assert np.linalg.norm(orte["A"] - orte["B"]) == pytest.approx(17.0, abs=0.01)


def test_schliessen_beendet_das_messen(f, monkeypatch):
    _klicke(f, monkeypatch, *UNTEN)
    f._messfenster.close()
    assert f._messmodus is None and f._messfenster is None and _im_bild(f) == []
    assert not f._knoepfe["messen.messen"].isChecked()


def test_der_knopf_schliesst_das_fenster(f):
    fenster = f._messfenster
    f._messmodus_umschalten()
    assert f._messmodus is None and f._messfenster is None and not fenster.isVisible()


def test_markieren_schliesst_das_messfenster(f):
    f._markiermodus_bettflaeche()
    assert f._messfenster is None and f._bettfenster is not None


def test_am_ergebnis_steht_der_grund_im_fenster(f, monkeypatch):
    f.ansicht.remove_actor("bauteil")
    _klicke(f, monkeypatch, *UNTEN)
    assert "nicht am Ergebnis" in f._messfenster.hinweis.text()
    assert _felder(f) == ["Auswählen"] * 2


def test_ein_klick_daneben_hebt_a_und_b_auf(f, monkeypatch):
    _klicke(f, monkeypatch, *UNTEN)
    _klicke(f, monkeypatch, *ABSATZ)
    monkeypatch.setattr(type(f), "_picke", lambda _s, *a: None)
    f._angeklickt()
    assert _felder(f) == ["Auswählen"] * 2 and _wartend(f) == [True, False]
    assert _im_bild(f) == []


def test_neue_ansicht_leert_die_felder(f, monkeypatch):
    _klicke(f, monkeypatch, *UNTEN)
    f._zeige_modell()
    assert _felder(f) == ["Auswählen"] * 2 and f._messfenster.isVisible()


def test_unter_dem_zeiger_leuchtet_was_der_klick_misst(f, monkeypatch):
    from voxwerk.ui.qt.szene import FARBFELD

    def zeige(ort, normale):
        treffer = (f._system.punkt_hin(np.asarray(ort, float)), np.asarray(normale, float))
        monkeypatch.setattr(type(f), "_picke", lambda _s, *a: treffer)
        f._zeige_flaeche_unter_zeiger()

    farben = f.ansicht.actors["bauteil"].mapper.dataset.cell_data
    vorher = farben[FARBFELD].copy()
    zeige(*UNTEN)
    assert np.any(farben[FARBFELD] != vorher)
    zeige(KNAUF + (20, 0, 10), (0, 0, 1))  # die obere Außenkante
    assert "kante_unter_zeiger" in f.ansicht.actors
    f._messfenster.close()
    assert "kante_unter_zeiger" not in f.ansicht.actors
    assert np.array_equal(farben[FARBFELD], vorher)


def test_englisch(f, monkeypatch):
    from voxwerk.ui import sprache

    f._messmodus_umschalten()
    vorher = sprache.sprache()
    try:
        sprache.setze_sprache("en")
        f._messmodus_umschalten()
        _klicke(f, monkeypatch, *UNTEN)
        _klicke(f, monkeypatch, *ABSATZ)
        m = f._messfenster
        assert m.windowTitle() == "Measure" and _felder(f) == ["✓ Face"] * 2
        assert m.werte[0].text().startswith("Area: ")
        assert m.abstand.text().startswith("Distance between the faces: 10")
    finally:
        sprache.setze_sprache(vorher)
