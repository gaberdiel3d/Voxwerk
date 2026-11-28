# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Splitter unter der Kruemelgrenze werden aus dem fertigen Netz entfernt (25.11.2026).

Der Anlass: Das Wandwinkel2-Ergebnis (1,2 mm Voxel) bestand aus einem Koerper von 190.300 mm^3
und zehn Splittern von zusammen 1,8 mm^3 (0,001 %), alle kleiner als eine Voxelkante. Die
Netzpruefung zaehlte "11 lose Teile" und beanstandete das ganze Ergebnis. Die Mindestdickenpruefung
ignorierte dieselben Brocken schon als Kruemel; hier gilt dieselbe Grenze.

Was die Tests festhalten: Nur Koerper **unter** der Grenze gehen, nie der Hauptkoerper, nie ein
Hohlraum (negatives Volumen); die Zahl und das Volumen des Entfernten sind bekannt.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.postprocess.netz import (  # noqa: E402
    KRUEMEL_VOXEL,
    NAHTREST_DICKE_MM,
    entferne_nahtreste,
    entferne_splitter,
    pruefe_netz,
)


def _quader(kante: float, ort) -> trimesh.Trimesh:
    k = trimesh.creation.box(extents=(kante, kante, kante))
    k.apply_translation(ort)
    return k


def _netz(*teile):
    return trimesh.util.concatenate(list(teile))


class TestEntferneSplitter:
    def test_ein_splitter_unter_der_grenze_geht(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(0.5, (30, 0, 0)))
        neu, anzahl, volumen = entferne_splitter(netz, grenze_mm3=1.0)
        assert anzahl == 1
        assert volumen == pytest.approx(0.125)
        assert neu.body_count == 1
        assert neu.volume == pytest.approx(1000.0)

    def test_ein_koerper_ueber_der_grenze_bleibt(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(2.0, (30, 0, 0)))
        neu, anzahl, _ = entferne_splitter(netz, grenze_mm3=1.0)
        assert anzahl == 0
        assert neu.body_count == 2

    def test_der_hauptkoerper_geht_nie_auch_wenn_alles_klein_ist(self):
        netz = _netz(_quader(0.5, (0, 0, 0)), _quader(0.4, (30, 0, 0)))
        neu, anzahl, _ = entferne_splitter(netz, grenze_mm3=100.0)
        assert neu.body_count == 1
        assert neu.volume == pytest.approx(0.125)  # der groessere der beiden
        assert anzahl == 1

    def test_ein_hohlraum_bleibt(self):
        """Eine Schale mit negativem Volumen ist ein geschlossener Hohlraum, kein Splitter."""
        aussen = _quader(10.0, (0, 0, 0))
        innen = _quader(0.8, (0, 0, 0))
        innen.invert()
        netz = _netz(aussen, innen)
        neu, anzahl, _ = entferne_splitter(netz, grenze_mm3=5.0)
        assert anzahl == 0
        assert len(neu.faces) == len(netz.faces)

    def test_ein_netz_aus_einem_koerper_bleibt_dasselbe_objekt(self):
        netz = _quader(10.0, (0, 0, 0))
        neu, anzahl, volumen = entferne_splitter(netz, grenze_mm3=5.0)
        assert neu is netz and anzahl == 0 and volumen == 0.0

    def test_die_pruefung_beanstandet_danach_nichts_mehr(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(0.5, (30, 0, 0)), _quader(0.3, (0, 30, 0)))
        assert not pruefe_netz(netz).in_ordnung
        neu, _, _ = entferne_splitter(netz, grenze_mm3=1.0)
        assert pruefe_netz(neu).in_ordnung

    def test_negative_grenze_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Grenze"):
            entferne_splitter(_quader(1.0, (0, 0, 0)), grenze_mm3=-1.0)

    def test_die_grenze_ist_vier_voxelvolumen(self):
        assert KRUEMEL_VOXEL == 4.0
        assert np.isfinite(KRUEMEL_VOXEL)


class TestLoseKoerperOhneAnker:
    """Ein loser Körper, an dem kein Lager, keine Last und keine geschützte Zone hängt, trägt
    nichts -- er geht unabhängig von seiner Größe (Fontblock, 28.11.2026: 1,7 mm³ am Bett, knapp
    über der Krümelgrenze von 1,1 mm³, und das Ergebnis galt als „2 lose Teile“).

    Hängt dagegen ein Anker daran, bleibt er und wird beanstandet: Dann trägt er Last, ohne mit
    dem Bauteil verbunden zu sein -- ein echter Fehler des Ergebnisses.
    """

    def test_ein_loser_koerper_ohne_anker_geht_auch_ueber_der_grenze(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(3.0, (20, 0, 0)))
        anker = np.array([[0.0, 0.0, 0.0]])  # nur im Hauptkörper
        neu, weg, weg_mm3 = entferne_splitter(netz, 1.0, anker=anker, reichweite_mm=0.5)
        assert weg == 1 and weg_mm3 == pytest.approx(27.0)
        assert neu.body_count == 1

    def test_ein_loser_koerper_mit_anker_bleibt(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(3.0, (20, 0, 0)))
        anker = np.array([[0.0, 0.0, 0.0], [20.0, 0.0, 1.4]])  # einer im losen Körper
        neu, weg, _ = entferne_splitter(netz, 1.0, anker=anker, reichweite_mm=0.5)
        assert weg == 0 and neu.body_count == 2

    def test_ein_anker_knapp_neben_der_oberflaeche_zaehlt(self):
        """Lagerknoten liegen auf dem Gitter, die Oberfläche ist geglättet: innerhalb der
        Reichweite zählt er noch."""
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(3.0, (20, 0, 0)))
        anker = np.array([[20.0, 0.0, 1.8]])  # 0,3 mm über der Oberkante
        _, weg, _ = entferne_splitter(netz, 1.0, anker=anker, reichweite_mm=0.5)
        assert weg == 0

    def test_ohne_anker_gilt_nur_die_groessengrenze(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(3.0, (20, 0, 0)))
        _, weg, _ = entferne_splitter(netz, 1.0)
        assert weg == 0

    def test_der_hauptkoerper_bleibt_auch_ohne_anker(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(3.0, (20, 0, 0)))
        neu, weg, _ = entferne_splitter(netz, 1.0, anker=np.empty((0, 3)), reichweite_mm=0.5)
        assert weg == 1 and neu.volume == pytest.approx(1000.0)


def _hohlraum(kanten, ort) -> trimesh.Trimesh:
    """Eine nach innen gekehrte Schale: ein geschlossener Hohlraum im Bauteil."""
    h = trimesh.creation.box(extents=kanten)
    h.apply_translation(ort)
    h.invert()
    return h


class TestEntferneNahtreste:
    """Flache Hohlraeume ohne Dicke aus dem Wiedereinsetzen werden entfernt (27.11.2026).

    Der Anlass: Wandwinkel2 mit Bohrungsring und Senkungsschale (beide geschuetzt, 2 mm). Die
    beiden exakten Koerper stossen in der Ebene des Bohrungsendes aneinander; am Innenrand liegen
    die Sehnen der Bohrungswand und der Kegelschale nicht aufeinander, und der Boolean liess je
    Senkung eine flache Schale von 0,2 x 0,1 x 0 mm stehen (Volumen -2,5e-8 mm^3). Die
    Netzpruefung meldete "2 geschlossene Hohlraeume" und beanstandete das Bauteil.
    """

    def test_ein_flacher_hohlraum_geht(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _hohlraum((0.2, 0.1, 1e-7), (1.0, 1.0, 1.0)))
        assert not pruefe_netz(netz).in_ordnung
        neu, anzahl = entferne_nahtreste(netz)
        assert anzahl == 1
        assert neu.body_count == 1
        assert neu.volume == pytest.approx(1000.0)
        assert pruefe_netz(neu).in_ordnung

    def test_ein_echter_hohlraum_bleibt(self):
        """Auch ein kleiner, aber dicker Hohlraum ist ein Hohlraum und wird weiter gemeldet."""
        netz = _netz(_quader(10.0, (0, 0, 0)), _hohlraum((0.1, 0.1, 0.1), (1.0, 1.0, 1.0)))
        neu, anzahl = entferne_nahtreste(netz)
        assert anzahl == 0
        assert len(neu.faces) == len(netz.faces)
        assert not pruefe_netz(neu).in_ordnung

    def test_nur_der_flache_von_zweien_geht(self):
        netz = _netz(
            _quader(10.0, (0, 0, 0)),
            _hohlraum((0.2, 0.1, 1e-7), (1.0, 1.0, 1.0)),
            _hohlraum((0.8, 0.8, 0.8), (-2.0, -2.0, -2.0)),
        )
        neu, anzahl = entferne_nahtreste(netz)
        assert anzahl == 1
        assert neu.volume == pytest.approx(1000.0 - 0.512)

    def test_ein_flacher_loser_koerper_ist_kein_nahtrest(self):
        """Lose Koerper (positives Volumen) gehoeren zu `entferne_splitter`, nicht hierher."""
        flach = _quader(1.0, (30, 0, 0))
        flach.apply_scale((1.0, 1.0, 1e-7))
        netz = _netz(_quader(10.0, (0, 0, 0)), flach)
        neu, anzahl = entferne_nahtreste(netz)
        assert anzahl == 0
        assert neu.body_count == 2

    def test_ein_netz_aus_einem_koerper_bleibt_dasselbe_objekt(self):
        netz = _quader(10.0, (0, 0, 0))
        neu, anzahl = entferne_nahtreste(netz)
        assert neu is netz and anzahl == 0

    def test_die_grenze_ist_ein_mikrometer_mittlere_dicke(self):
        """Volumen durch Flaeche: bei einer Kugel r/3, die Grenze entspricht r = 3 µm."""
        assert NAHTREST_DICKE_MM == 1e-3
