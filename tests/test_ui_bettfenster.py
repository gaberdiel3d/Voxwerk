# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Bettfläche wird mit einem Auswahlfeld gewählt wie alles andere (Nutzer, 01.01.2027)."""

from __future__ import annotations

import numpy as np
import pytest
from test_ui_drehgriff import anwendung  # noqa: F401
from test_ui_drehsymmetrie import AUSSEN, KNAUF, _klicke, knauf  # noqa: F401

pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")

UNTEN = (KNAUF + (10, 0, 0), (0, 0, -1))
OBEN = (KNAUF + (2, 0, 18), (0, 0, 1))
ABSATZ = (KNAUF + (15, 0, 10), (0, 0, 1))


@pytest.fixture
def f(knauf):  # noqa: F811
    knauf._markiermodus_bettflaeche()
    return knauf


def _lagen(f) -> dict[str, float]:
    """Name und Richtung der Normale in z (CAD)."""
    k = f.aktuelle_konfiguration()
    return {b.name: round(float(b.normale[2]), 3) for b in k.bettflaechen}


def _im_bild(f) -> list[str]:
    return [n for n in f.ansicht.actors if str(n).startswith("bettflaeche_Bau")]


def _lege_fest(f, monkeypatch, klick) -> None:
    _klicke(f, monkeypatch, *klick)
    f._bettfenster.accept()


def test_klick_zeigt_die_flaeche_und_ok_uebernimmt(f, monkeypatch):
    b = f._bettfenster
    assert b.isVisible() and b.auswahlknopf.text() == "Auswählen" and not b.ok.isEnabled()
    _klicke(f, monkeypatch, *UNTEN)
    assert b.auswahlknopf.text() == "✓ Fläche" and b.name.text() == "Bauteillage 1"
    assert _im_bild(f) == ["bettflaeche_Bauteillage 1"] and _lagen(f) == {}
    b.accept()
    assert _lagen(f) == {"Bauteillage 1": 1.0}
    assert f._gewaehlte_lage() == "Bauteillage 1"
    assert f._bettfenster is None and f._markierung == "aus"


def test_ein_neuer_klick_ersetzt_die_auswahl(f, monkeypatch):
    _klicke(f, monkeypatch, *UNTEN)
    _lege_fest(f, monkeypatch, OBEN)
    assert _lagen(f) == {"Bauteillage 1": -1.0}


def test_eine_vorhandene_lage_wird_geaendert_nicht_verdoppelt(f, monkeypatch):
    _lege_fest(f, monkeypatch, UNTEN)
    f._markiermodus_bettflaeche()
    b = f._bettfenster
    assert b.auswahlknopf.text() == "✓ festgelegt" and b.lage.currentData() == "Bauteillage 1"
    _klicke(f, monkeypatch, *OBEN)
    b.name.setText("kopfüber")
    f._veraltet = False
    b.accept()
    assert _lagen(f) == {"kopfüber": -1.0}
    assert f._gewaehlte_lage() == "kopfüber" and f._veraltet


def test_eine_weitere_lage_zum_vergleichen(f, monkeypatch):
    _lege_fest(f, monkeypatch, UNTEN)
    f._markiermodus_bettflaeche()
    b = f._bettfenster
    b.lage.setCurrentIndex(1)
    assert b.auswahlknopf.text() == "Auswählen" and b.name.text() == "Bauteillage 2"
    _lege_fest(f, monkeypatch, OBEN)
    assert _lagen(f) == {"Bauteillage 1": 1.0, "Bauteillage 2": -1.0}
    assert f._gewaehlte_lage() == "Bauteillage 1"  # das Programm wählt nie von sich aus


@pytest.mark.parametrize(
    ("klick", "satz"),
    [(ABSATZ, "ragt darunter hinaus"), ((AUSSEN, (0.5, -0.87, 0)), "nicht eben")],
)
def test_was_nicht_geht_steht_im_fenster(f, monkeypatch, klick, satz):
    _klicke(f, monkeypatch, *UNTEN)
    _klicke(f, monkeypatch, *klick)
    b = f._bettfenster
    assert satz in b._hinweis.text()
    assert b.ok.isEnabled() and b.ergebnis.normale[2] == pytest.approx(1.0)  # die alte bleibt


@pytest.mark.parametrize("weg", ["abbrechen", "knopf", "anderer modus"])
def test_ohne_ok_bleibt_nichts(f, monkeypatch, weg):
    _klicke(f, monkeypatch, *UNTEN)
    if weg == "abbrechen":
        f._bettfenster.reject()
    elif weg == "knopf":
        f._markiermodus_bettflaeche()
    else:
        f._markiermodus_lager()
    assert f._bettfenster is None and _lagen(f) == {} and _im_bild(f) == []


def test_name_leer_oder_vergeben(f, monkeypatch):
    _lege_fest(f, monkeypatch, UNTEN)
    f._markiermodus_bettflaeche()
    b = f._bettfenster
    b.lage.setCurrentIndex(1)
    _klicke(f, monkeypatch, *OBEN)
    for name in ("", "Bauteillage 1"):
        b.name.setText(name)
        assert not b.ok.isEnabled()
    b.name.setText("flach")
    assert b.ok.isEnabled()


def test_nur_passende_flaechen_leuchten(f, monkeypatch):
    for (ort, normale), leuchtet in ((ABSATZ, False), (UNTEN, True), (ABSATZ, False)):
        treffer = (
            f._system.punkt_hin(np.asarray(ort, float)),
            f._system.richtung_hin(np.asarray(normale, float)),
        )
        monkeypatch.setattr(type(f), "_picke", lambda _s, *a, t=treffer: t)
        f._zeige_flaeche_unter_zeiger()
        assert (f._hoverflaeche is not None) is leuchtet


def test_gesperrt_im_isotropen_modus(knauf):  # noqa: F811
    from dataclasses import replace

    knauf.konfiguration = replace(knauf.konfiguration, modus="isotrop")
    knauf._markiermodus_bettflaeche()
    assert knauf._bettfenster is None


def test_anderes_bauteil_schliesst_das_fenster(f, tmp_path):
    from test_ui_bezug import baue_knauf

    f._geaendert = False
    f.oeffne(baue_knauf(tmp_path / "zwei.step"))
    assert f._bettfenster is None
