# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Resonanzfrequenzen im Fenster: Haken, Liste und Bewegung (Offscreen-Qt)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PySide6 import QtCore, QtGui
from test_ui_verformung import _eintraege, _lauf, _waehle, anwendung, fenster  # noqa: F401

from voxwerk.config.bibliothek import Optimierungsvorgaben
from voxwerk.strength.knickbild import schreibe_knickformen
from voxwerk.strength.resonanzbild import schreibe_schwingungen
from voxwerk.ui import sprache
from voxwerk.ui.qt.resonanzdiagramm import achsenschritt
from voxwerk.validation.tetraeder_fe import quadernetz

NAME = "Resonanzfrequenzen"


def _mit_schwingungen(ordner: Path) -> Path:
    _lauf(ordner)
    knoten, tets = quadernetz((40, 10, 10), (8, 2, 2))
    formen = np.zeros((2, len(knoten), 3))
    formen[0, :, 2] = (knoten[:, 0] / 40) ** 2
    formen[1, :, 1] = (knoten[:, 0] / 40) ** 2
    schreibe_schwingungen(
        ordner / "resonanz.npz",
        knoten,
        tets,
        [50.84, 1238.6],
        np.array([[0.0, 0.0, 0.81], [0.0, 0.7, 0.0]]),
        formen,
    )
    return ordner


@pytest.fixture
def geladen(fenster, tmp_path):  # noqa: F811
    fenster._zeige_ergebnis(_mit_schwingungen(tmp_path / "lauf"))
    fenster.aufbau = SimpleNamespace(system=None, geometrie=None)
    _waehle(fenster, NAME)
    return fenster


def _hoehe(f) -> float:
    return float(f.ansicht.renderer.actors["schwingung"].mapper.dataset.points[:, 2].max())


def test_nur_laeufe_mit_rechnung_haben_die_ansicht(fenster, tmp_path):  # noqa: F811
    fenster._zeige_ergebnis(_lauf(tmp_path / "ohne"))
    assert NAME not in _eintraege(fenster)
    fenster._zeige_ergebnis(_mit_schwingungen(tmp_path / "mit"))
    assert NAME in _eintraege(fenster)
    fenster._zeige_ergebnis(_lauf(tmp_path / "ohne"))
    assert NAME not in _eintraege(fenster)


def test_die_liste_zeigt_hertz_und_massenanteile(geladen):
    liste = geladen._resonanztafel.liste
    texte = [[liste.item(z, s).text() for s in range(5)] for z in range(liste.rowCount())]
    assert texte == [["1", "50,8", "0", "0", "81"], ["2", "1.238,6", "0", "70", "0"]]
    assert not geladen._resonanztafel.isHidden() and geladen._farbskala.isHidden()


def test_das_bauteil_schwingt_um_die_ruhelage(geladen):
    diagonale = np.sqrt(40**2 + 10**2 + 10**2)
    assert geladen._schwinger.laeuft
    geladen._schwingungsbild.zeige(1.0)
    assert _hoehe(geladen) == pytest.approx(10 + 0.05 * diagonale, abs=1e-3)
    geladen._schwingungsbild.zeige(0.0)
    assert _hoehe(geladen) == pytest.approx(10.0, abs=1e-6)


def test_anhalten_zeigt_den_groessten_ausschlag_und_der_schieber_wirkt(geladen):
    tafel = geladen._resonanztafel
    tafel.knopf.click()
    assert not geladen._schwinger.laeuft and tafel.knopf.text() == "Abspielen"
    tafel.schieber.setValue(10)
    diagonale = np.sqrt(40**2 + 10**2 + 10**2)
    assert _hoehe(geladen) == pytest.approx(10 + 0.10 * diagonale, abs=1e-3)
    tafel.knopf.click()
    assert geladen._schwinger.laeuft and tafel.knopf.text() == "Anhalten"


def test_eine_andere_zeile_zeigt_die_andere_bewegung(geladen):
    tafel = geladen._resonanztafel
    tafel.knopf.click()
    tafel.liste.setCurrentCell(1, 0)
    punkte = geladen.ansicht.renderer.actors["schwingung"].mapper.dataset.points
    assert punkte[:, 2].max() == pytest.approx(10.0, abs=1e-6)
    assert punkte[:, 1].max() > 12.0


def test_das_diagramm_und_die_liste_gehoeren_zusammen(geladen):
    tafel = geladen._resonanztafel
    diagramm = tafel.diagramm
    assert "Motor mit 3.050 U/min" in tafel.aussage.text()
    for nummer, hz in ((1, 1238.6), (0, 50.84)):
        ort = QtCore.QPointF(diagramm.stelle_px(hz) + 2.0, 100.0)
        links = QtCore.Qt.MouseButton.LeftButton
        diagramm.mousePressEvent(
            QtGui.QMouseEvent(
                QtCore.QEvent.Type.MouseButtonPress,
                ort,
                ort,
                links,
                links,
                QtCore.Qt.KeyboardModifier.NoModifier,
            )
        )
        assert tafel.nummer == nummer and diagramm._nummer == nummer
    assert not diagramm.grab().isNull()


@pytest.mark.parametrize(("ende", "schritt"), [(1294.0, 200.0), (90.0, 20.0), (0.8, 0.2)])
def test_die_achse_hat_runde_marken(ende, schritt):
    assert achsenschritt(ende) == pytest.approx(schritt)


def test_beim_verlassen_steht_die_bewegung(geladen):
    _waehle(geladen, "Verformung")
    assert not geladen._schwinger.laeuft and geladen._resonanztafel.isHidden()
    _waehle(geladen, NAME)
    assert geladen._schwinger.laeuft
    geladen._ergebnis_vergessen()
    assert not geladen._schwinger.laeuft and geladen._resonanztafel.isHidden()
    assert NAME not in _eintraege(geladen)


def test_zeichnet_etwas_anderes_hoert_die_bewegung_auf(geladen):
    geladen.ansicht.clear()
    assert geladen._schwingung_weiter(0.5) is False


def test_der_haken_braucht_den_nachweis(fenster):  # noqa: F811
    assert not fenster._resonanz_an.isChecked()
    assert fenster._resonanz_an.isEnabled() and not fenster._resonanz_anzahl.isEnabled()
    fenster._resonanz_an.setChecked(True)
    assert fenster._resonanz_anzahl.isEnabled() and fenster._resonanz_anzahl.value() == 6
    fenster._nachweis_an.setChecked(False)
    assert not fenster._resonanz_an.isEnabled() and not fenster._resonanz_anzahl.isEnabled()


def test_haken_und_anzahl_gehen_in_die_vorgaben_und_zurueck(fenster):  # noqa: F811
    assert fenster._optimierung_aus_fenster().resonanzfrequenzen == 0
    fenster._setze_optimierung(
        Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True, resonanzfrequenzen=9)
    )
    assert fenster._resonanz_an.isChecked() and fenster._resonanz_anzahl.value() == 9
    assert fenster._optimierung_aus_fenster().resonanzfrequenzen == 9
    fenster._setze_optimierung(Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True))
    assert not fenster._resonanz_an.isChecked() and fenster._resonanz_anzahl.value() == 6


def test_die_zeile_steht_unter_pruefungen(fenster):  # noqa: F811
    assert fenster._arbeitsoberflaeche._gruppe(None, fenster._resonanz_zeile, "") == "Prüfungen"


def test_sprachwechsel(geladen):
    sprache.setze_sprache("en")
    try:
        geladen._uebersetzer.anwenden()
        geladen.aufbau = None
        geladen._beschrifte_neu()
        assert geladen._ansichtswahl.currentText() == "Resonance frequencies"
        assert geladen._resonanztafel.knopf.text() == "Stop"
        assert geladen._resonanztafel.liste.item(1, 1).text() == "1,238.6"
    finally:
        sprache.setze_sprache("de")
        geladen._uebersetzer.anwenden()


# --- Alle bis zu einer Frequenz --------------------------------------------------------------


def test_die_auswahl_wechselt_zwischen_anzahl_und_grenze(fenster):  # noqa: F811
    fenster._resonanz_an.setChecked(True)
    assert fenster._resonanz_bis.isHidden() and not fenster._resonanz_anzahl.isHidden()
    fenster._resonanz_art.setCurrentIndex(1)
    assert not fenster._resonanz_bis.isHidden() and fenster._resonanz_anzahl.isHidden()
    fenster._resonanz_bis.setValue(300)
    o = fenster._optimierung_aus_fenster()
    assert (o.resonanzfrequenzen, o.resonanz_bis_Hz) == (0, 300.0)
    fenster._setze_optimierung(Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True))
    assert not fenster._resonanz_an.isChecked() and fenster._resonanz_art.currentIndex() == 0
    fenster._setze_optimierung(o)
    assert fenster._resonanz_an.isChecked() and fenster._resonanz_bis.value() == 300.0


# --- Knicken ---------------------------------------------------------------------------------


@pytest.fixture
def geknickt(fenster, tmp_path):  # noqa: F811
    ordner = _lauf(tmp_path / "lauf")
    knoten, tets = quadernetz((40, 10, 10), (8, 2, 2))
    formen = np.zeros((3, len(knoten), 3))
    formen[0, :, 1] = formen[1, :, 2] = (knoten[:, 0] / 40) ** 2
    schreibe_knickformen(
        ordner / "knicken.npz", knoten, tets, ["1", "2", "3"], [66.2, 2.5, None], formen
    )
    fenster._zeige_ergebnis(ordner)
    fenster.aufbau = SimpleNamespace(system=None, geometrie=None)
    _waehle(fenster, "Knicken")
    return fenster


def test_die_knickliste_beginnt_mit_dem_kleinsten_faktor(geknickt):
    tafel = geknickt._knicktafel
    texte = [[tafel.liste.item(z, s).text() for s in range(2)] for z in range(3)]
    assert texte == [["1", "66,2"], ["2", "2,50"], ["3", "über 100"]]
    assert tafel.nummer == 1 and not tafel.isHidden() and geknickt._resonanztafel.isHidden()
    assert "2,50-Fachen" in tafel.aussage.text() and "Wenig Abstand" in tafel.aussage.text()
    assert geknickt._schwinger.laeuft
    geknickt._schwingungsbild.zeige(1.0)
    assert _hoehe(geknickt) > 12.0


def test_ohne_knickform_steht_das_bauteil_still(geknickt):
    geknickt._knicktafel.liste.setCurrentCell(2, 0)
    geknickt._schwingungsbild.zeige(1.0)
    assert _hoehe(geknickt) == pytest.approx(10.0, abs=1e-6)
    assert "mehr als dem 100-Fachen" in geknickt._knicktafel.aussage.text()


def test_die_ansicht_knicken_verschwindet_mit_dem_ergebnis(geknickt):
    geknickt._ergebnis_vergessen()
    assert "Knicken" not in _eintraege(geknickt) and geknickt._knicktafel.isHidden()
    assert not geknickt._schwinger.laeuft


def test_der_haken_knicken(fenster):  # noqa: F811
    assert not fenster._optimierung_aus_fenster().knicken
    fenster._knicken_an.setChecked(True)
    o = fenster._optimierung_aus_fenster()
    assert o.knicken
    fenster._nachweis_an.setChecked(False)
    assert not fenster._knicken_an.isEnabled()
    fenster._setze_optimierung(Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True))
    assert not fenster._knicken_an.isChecked()
    assert fenster._arbeitsoberflaeche._gruppe(None, fenster._knicken_an, "") == "Prüfungen"
