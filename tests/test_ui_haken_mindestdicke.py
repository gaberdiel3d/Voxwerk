# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Haken Mindestdicke in Fenster und Prüfansicht (14.11.2026).

Aus = keine Forderung: Die Felder sind gesperrt, die Voxelempfehlung entfällt, das Fenster gibt
den Haken beim Speichern weiter, und die Prüfansicht zeigt statt eines Mindestdurchmessers
"aus" (der Filter rechnet dann mit der Rechenuntergrenze).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

pytest.importorskip("trimesh", reason="trimesh ist nicht installiert")
qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")

from voxwerk.config.lesen import lies_konfiguration  # noqa: E402

WURZEL = Path(__file__).resolve().parents[1]
BEISPIEL = WURZEL / "examples" / "test1_kragarm.yaml"


@pytest.fixture(scope="module")
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


def _lade(fenster, mindestdicke_aktiv=True, wert=None):
    k = lies_konfiguration(BEISPIEL)
    d = replace(
        k.drucker,
        mindestdicke_aktiv=mindestdicke_aktiv,
        **(
            {}
            if wert is None
            else {"min_durchmesser_xy_mm": wert, "wandzahl": None, "wandbreite_mm": None}
        ),
    )
    k = replace(k, drucker=d)
    fenster.pfad = BEISPIEL
    fenster.konfiguration = k
    fenster._fuelle_felder()
    fenster._vorgaben_geaendert()
    return k


class TestImFenster:
    def test_der_haken_steht_standardmaessig_an(self, fenster):
        _lade(fenster)
        assert fenster._dicke_an.isChecked()
        assert fenster._durchmesser.isEnabled()

    def test_aus_sperrt_die_felder(self, fenster):
        _lade(fenster, mindestdicke_aktiv=False)
        assert not fenster._dicke_an.isChecked()
        for feld in (fenster._wandzahl, fenster._wandbreite, fenster._durchmesser):
            assert not feld.isEnabled()

    def test_an_gibt_die_felder_wieder_frei(self, fenster):
        _lade(fenster, mindestdicke_aktiv=False)
        fenster._dicke_an.setChecked(True)
        assert fenster._durchmesser.isEnabled()

    def test_das_fenster_gibt_den_haken_weiter(self, fenster):
        _lade(fenster, mindestdicke_aktiv=False)
        assert fenster._drucker_vorgaben().mindestdicke_aktiv is False
        fenster._dicke_an.setChecked(True)
        assert fenster._drucker_vorgaben().mindestdicke_aktiv is True

    def test_aus_mit_wert_null_aus_der_datei_laesst_sich_laden(self, fenster):
        _lade(fenster, mindestdicke_aktiv=False, wert=0.0)
        vorgaben = fenster._drucker_vorgaben()
        assert vorgaben.mindestdicke_aktiv is False
        assert vorgaben.geforderter_mindestdurchmesser_mm is None

    def test_aus_zeigt_keine_voxelempfehlung(self, fenster):
        _lade(fenster, mindestdicke_aktiv=False, wert=0.0)
        fenster._zeige_voxel()
        assert "empfohlen" not in fenster._voxeltext.text()

    def test_an_zeigt_die_voxelempfehlung(self, fenster):
        _lade(fenster)
        fenster._zeige_voxel()
        assert "empfohlen" in fenster._voxeltext.text()

    def test_aus_zeigt_keine_mindestdicke_warnung(self, fenster):
        _lade(fenster, mindestdicke_aktiv=False, wert=0.0)
        fenster._zeige_warnungen()
        text = (
            fenster._warnfeld.toPlainText()
            if hasattr(fenster._warnfeld, "toPlainText")
            else fenster._warnfeld.text()
        )
        assert "umfasst nur" not in text and "löst erst" not in text


class TestInDerPruefansicht:
    def _bericht(self, mindestdicke_aktiv, wert):
        from test_ui_pruefansicht import aufgabe

        from voxwerk.core import DruckerVorgaben
        from voxwerk.ui.pruefansicht import pruefansicht

        a = aufgabe()
        d = DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=wert,
            mindestdicke_aktiv=mindestdicke_aktiv,
        )
        a = replace(a, drucker=d)
        return {z.name: z.wert for ab in pruefansicht(a).abschnitte for z in ab.zeilen}

    def test_an_zeigt_den_mindestdurchmesser_und_die_voxelgroesse(self):
        werte = self._bericht(True, 3.0)
        assert werte["Mindestdicke Druck d_druck"].endswith("mm")
        assert "größte sinnvolle Voxelgröße" in werte

    def test_aus_ohne_wert_bricht_nicht_ab_und_sagt_aus(self):
        werte = self._bericht(False, 0.0)
        assert werte["Mindestdicke Druck d_druck"] == "aus"
        assert "Rechenuntergrenze d_rechnen" in werte
        assert "größte sinnvolle Voxelgröße" not in werte

    def test_aus_mit_stehengebliebenem_wert_gilt_trotzdem_als_aus(self):
        werte = self._bericht(False, 3.0)
        assert werte["Mindestdicke Druck d_druck"] == "aus"
