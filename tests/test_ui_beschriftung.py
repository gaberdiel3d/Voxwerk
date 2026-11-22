# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Beschriftung am Körper und Messwerkzeug (Roadmap Abschnitt 7 Punkt 5, 21.11.2026)."""

from __future__ import annotations

from pathlib import Path

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

BEISPIEL = Path(__file__).resolve().parents[1] / "examples" / "winkel_test.yaml"


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster(BEISPIEL)
    yield f
    f.close()


def _namen(fenster) -> set[str]:
    """Namen im Bild; die Beschriftung heißt dort `beschriftung-labels` (pyvista)."""
    return {n.removesuffix("-labels") for n in fenster.ansicht.renderer.actors}


def test_beschriftung_ist_zuerst_aus(fenster) -> None:
    assert not fenster._beschriftung_haken.isChecked()
    assert "beschriftung" not in _namen(fenster)


def test_haken_zeigt_und_entfernt_die_namen(fenster) -> None:
    fenster._beschriftung_haken.setChecked(True)
    assert "beschriftung" in _namen(fenster)
    fenster._beschriftung_haken.setChecked(False)
    assert "beschriftung" not in _namen(fenster)


def test_beschriftung_bleibt_beim_wechsel_der_ansicht(fenster) -> None:
    fenster._beschriftung_haken.setChecked(True)
    for nummer in (1, 0):
        fenster._ansichtswahl.setCurrentIndex(nummer)
        assert "beschriftung" in _namen(fenster)


def test_messen_ist_ein_knopf_in_der_leiste_und_kein_haken_oben(fenster) -> None:
    assert "messen.messen" in fenster._knoepfe
    assert "messen.merkmal" not in fenster._knoepfe
    assert not hasattr(fenster, "_messen_haken")


def test_messen_wird_umgeschaltet_und_wieder_abgeschaltet(fenster) -> None:
    fenster._messmodus_umschalten()
    assert fenster._messmodus == "Messen"
    assert fenster._knoepfe["messen.messen"].isChecked()
    fenster._messmodus_umschalten()  # ein zweiter Druck schaltet ab
    assert fenster._messmodus is None
    assert not fenster._knoepfe["messen.messen"].isChecked()


def _klicke_auf(fenster, ort) -> None:
    fenster._picke = lambda aktoren=("bauteil",), ort=ort: (tuple(ort), (0.0, 0.0, 1.0))
    fenster._angeklickt()


def test_klick_zeigt_eine_messung_und_ausschalten_leert_sie(fenster) -> None:
    fenster._messmodus_umschalten()
    mitte = fenster._gedrehtes_netz()[0].mean(axis=0)
    _klicke_auf(fenster, tuple(mitte))
    assert "messung_text_0-labels" in set(fenster.ansicht.renderer.actors)
    fenster._messmodus_umschalten()
    assert not any(n.startswith("messung_") for n in fenster.ansicht.renderer.actors)


def test_messen_laesst_die_kalibrierpunkte_in_ruhe(fenster) -> None:
    """`_messpunkte` gehört der Kalibrierung der Rechenzeit; das Messen darf sie nicht anfassen.

    Gefunden am 21.11.2026: Die erste Fassung des Messens benutzte denselben Namen und setzte die
    Liste beim Umschalten zurück.
    """
    gemerkt = ["Kalibrierpunkt"]
    fenster._messpunkte = gemerkt
    fenster._messmodus_umschalten()
    fenster._ansichtswahl.setCurrentIndex(1)
    fenster._messmodus_umschalten()
    assert fenster._messpunkte is gemerkt
    assert fenster._messpunkte == ["Kalibrierpunkt"]


def test_markieren_schaltet_das_messen_ab(fenster) -> None:
    fenster._messmodus_umschalten()
    fenster._setze_markierung("lager")
    assert fenster._messmodus is None
    assert not fenster._knoepfe["messen.messen"].isChecked()
