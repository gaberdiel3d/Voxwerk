# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Ansicht „Verformung“ im Fenster (Offscreen-Qt wie `test_ui_spannung.py`)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
trimesh = pytest.importorskip("trimesh")

from voxwerk.strength.verformungsbild import (  # noqa: E402
    ANTEIL_DIAGONALE,
    lies_verformung,
    schreibe_verformung,
)
from voxwerk.ui import sprache  # noqa: E402
from voxwerk.validation.tetraeder_fe import quadernetz  # noqa: E402


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, tmp_path: Path):
    from PySide6.QtCore import QSettings

    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    f._zeige_bericht = lambda datei: None
    f._kamera_einpassen = lambda: None
    yield f
    f.close()


def _lauf(ordner: Path, mit_verformung: bool = True) -> Path:
    """Ein Balken, der sich in zwei Lastfällen verschieden stark nach unten biegt."""
    ordner.mkdir(parents=True, exist_ok=True)
    haut = trimesh.creation.box(extents=(40, 10, 10))
    haut.apply_translation([20, 5, 5])
    haut.export(str(ordner / "ergebnis.stl"))
    if mit_verformung:
        knoten, tets = quadernetz((40, 10, 10), (8, 2, 2))
        u = np.zeros((2, len(knoten), 3))
        u[0, :, 2] = -0.01 * (knoten[:, 0] / 40) ** 2
        u[1] = -5.0 * u[0]
        schreibe_verformung(
            ordner / "verformung.npz", knoten, tets, ("1", "1 (Gegenrichtung)"), u, (0.01, 0.05)
        )
    return ordner


def _eintraege(f) -> list[str]:
    return [f._ansichtswahl.itemData(i) for i in range(f._ansichtswahl.count())]


def _waehle(f, name: str) -> None:
    f._ansichtswahl.setCurrentIndex(f._ansichtswahl.findData(name))


@pytest.fixture
def geladen(fenster, tmp_path):
    fenster._zeige_ergebnis(_lauf(tmp_path / "lauf"))
    fenster.aufbau = SimpleNamespace(system=None, geometrie=None)
    _waehle(fenster, "Verformung")
    return fenster


def test_alte_laeufe_haben_die_ansicht_nicht(fenster, tmp_path):
    fenster._zeige_ergebnis(_lauf(tmp_path / "neu"))
    assert "Verformung" in _eintraege(fenster)
    fenster._zeige_ergebnis(_lauf(tmp_path / "alt", mit_verformung=False))
    assert "Verformung" not in _eintraege(fenster)


def test_zuerst_der_lastfall_mit_der_groessten_verformung(geladen):
    assert geladen._verformung_lastfall.currentData() == "1 (Gegenrichtung)"
    assert geladen.gezeigt["skala_max"] == pytest.approx(0.05)
    diagonale = np.sqrt(40**2 + 10**2 + 10**2)
    assert geladen.gezeigt["ueberhoehung"] * 0.05 == pytest.approx(ANTEIL_DIAGONALE * diagonale)


def test_die_bedienung_ist_nur_in_dieser_ansicht_da(geladen):
    assert not geladen._verformungswahl.isHidden()
    assert not geladen._farbskala.isHidden()
    geladen._ergebnis_vergessen()
    assert geladen._verformungswahl.isHidden()
    assert "Verformung" not in _eintraege(geladen)


def test_die_skala_bleibt_bei_echten_millimetern(geladen):
    wahl = geladen._ueberhoehung_art
    wahl.setCurrentIndex(wahl.findData("eigen"))
    geladen._ueberhoehung_wert.setValue(25.0)
    assert not geladen._ueberhoehung_wert.isHidden()
    assert geladen.gezeigt["ueberhoehung"] == 25.0
    assert geladen._farbskala.maximum == pytest.approx(0.05)
    assert "25-fach" in geladen._farbskala.titel
    netz = geladen.ansicht.renderer.actors["verformung"].mapper.dataset
    assert netz.points[:, 2].max() == pytest.approx(10 + 25 * 0.05, abs=1e-3)
    wahl.setCurrentIndex(wahl.findData("echt"))
    assert "echter Größe" in geladen._farbskala.titel


def test_ein_anderer_lastfall_zeichnet_neu_und_laesst_die_kamera(geladen):
    geladen.ansicht.camera_position = [(100, 90, 80), (20, 5, 5), (0, 0, 1)]
    vorher = np.array(list(geladen.ansicht.camera_position)[0])
    geladen._verformung_lastfall.setCurrentIndex(0)
    assert geladen.gezeigt["skala_max"] == pytest.approx(0.01)
    assert np.allclose(np.array(list(geladen.ansicht.camera_position)[0]), vorher)


def test_der_sprachwechsel_nimmt_skala_und_auswahl_mit(geladen):
    sprache.setze_sprache("en")
    try:
        geladen._uebersetzer.anwenden()
        geladen.aufbau = None  # der Ersatz hat kein Gitter für die Zusammenfassung
        geladen._beschrifte_neu()
        assert "Deformation" in geladen._farbskala.titel
        assert geladen._verformung_lastfall.currentText() == "1 (opposite direction)"
    finally:
        sprache.setze_sprache("de")
        geladen._uebersetzer.anwenden()


def test_kleine_werte_haben_unterscheidbare_marken():
    from voxwerk.ui.qt.farbskala import beschriftung

    assert beschriftung(0.01, 0.05) == "0,010"
    assert beschriftung(0.2, 0.9) == "0,20"
    assert beschriftung(12.0, 60.0) == "12,0"


def test_die_datei_ist_lesbar(tmp_path):
    assert lies_verformung(_lauf(tmp_path) / "verformung.npz").lastfaelle[0] == "1"
