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


def test_messen_laesst_sich_ein_und_ausschalten(fenster) -> None:
    fenster._messen_haken.setChecked(True)
    fenster._messen_haken.setChecked(False)
    assert not fenster._messen_haken.isChecked()
