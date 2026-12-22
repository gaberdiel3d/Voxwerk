# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Resonanzfrequenzen im Fenster: Haken, Liste und Bewegung (Offscreen-Qt)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from test_ui_verformung import _eintraege, _lauf, _waehle, anwendung, fenster  # noqa: F401

from voxwerk.config.bibliothek import Optimierungsvorgaben
from voxwerk.strength.resonanzbild import schreibe_schwingungen
from voxwerk.ui import sprache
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
