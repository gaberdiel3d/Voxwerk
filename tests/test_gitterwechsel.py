"""Ein Dichtefeld von einem Voxelgitter auf ein anderes übertragen.

Der Baustein für Grob-zu-fein: Die Topologie wird auf einem groben
Gitter gefunden und auf dem feinen fertig gerechnet. Dazwischen muss
das Dichtefeld mitwandern -- sonst fängt jede Stufe wieder bei 0,5 an
und der Gewinn ist dahin.

Übertragen wird **nach Ort in Millimetern**, nicht nach Index: Die
beiden Gitter haben verschiedene Kantenlängen und im Allgemeinen auch
verschiedene Ursprünge und Elementzahlen. Ein Indexvergleich wäre nur
dann richtig, wenn das feine Gitter ein ganzzahliges Vielfaches wäre,
und selbst dann nur zufällig.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.core.problem import Gitter
from strukturoptimierer.design.gitterwechsel import uebertrage_dichte


def _gitter(n: int, h: float, ursprung=(0.0, 0.0, 0.0)) -> Gitter:
    return Gitter(n, n, n, h_mm=h, ursprung_mm=ursprung)


class TestDasselbeGitter:
    def test_gleiches_gitter_gibt_dasselbe_feld(self):
        g = _gitter(4, 1.0)
        rng = np.random.default_rng(0)
        dichte = rng.uniform(0.0, 1.0, g.nel)
        assert np.allclose(uebertrage_dichte(dichte, g, g), dichte)

    def test_ein_gleichmaessiges_feld_bleibt_gleichmaessig(self):
        grob = _gitter(2, 2.0)
        fein = _gitter(4, 1.0)
        aus = uebertrage_dichte(np.full(grob.nel, 0.37), grob, fein)
        assert np.allclose(aus, 0.37)


class TestVerfeinern:
    def test_die_laenge_passt_zum_zielgitter(self):
        grob = _gitter(2, 2.0)
        fein = _gitter(4, 1.0)
        aus = uebertrage_dichte(np.full(grob.nel, 0.5), grob, fein)
        assert aus.shape == (fein.nel,)

    def test_ein_block_material_landet_am_richtigen_ort(self):
        """Die halbe grobe Zelle bei kleinem x wird die halbe feine."""
        grob = Gitter(2, 1, 1, h_mm=2.0)
        fein = Gitter(4, 2, 2, h_mm=1.0)
        dichte = np.array([1.0, 0.0])  # links voll, rechts leer
        aus = uebertrage_dichte(dichte, grob, fein).reshape(2, 2, 4)
        assert np.allclose(aus[:, :, :2], 1.0), "links muss Material sein"
        assert np.allclose(aus[:, :, 2:], 0.0), "rechts muss leer sein"

    def test_werte_bleiben_im_bereich(self):
        grob = _gitter(3, 2.0)
        fein = _gitter(7, 0.9)
        rng = np.random.default_rng(1)
        aus = uebertrage_dichte(rng.uniform(0.0, 1.0, grob.nel), grob, fein)
        assert aus.min() >= 0.0
        assert aus.max() <= 1.0


class TestVergroebern:
    def test_auch_rueckwaerts(self):
        """Gebraucht fuer Vergleiche, und es darf nicht scheitern."""
        fein = _gitter(4, 1.0)
        grob = _gitter(2, 2.0)
        aus = uebertrage_dichte(np.full(fein.nel, 0.6), fein, grob)
        assert aus.shape == (grob.nel,)
        assert np.allclose(aus, 0.6)


class TestVerschobeneUrspruenge:
    def test_ein_versatz_wird_beachtet(self):
        """Nach Ort, nicht nach Index -- sonst waere das hier falsch."""
        grob = Gitter(2, 1, 1, h_mm=2.0, ursprung_mm=(10.0, 0.0, 0.0))
        fein = Gitter(4, 2, 2, h_mm=1.0, ursprung_mm=(10.0, 0.0, 0.0))
        aus = uebertrage_dichte(np.array([1.0, 0.0]), grob, fein).reshape(2, 2, 4)
        assert np.allclose(aus[:, :, :2], 1.0)
        assert np.allclose(aus[:, :, 2:], 0.0)

    def test_ausserhalb_des_quellgitters_wird_gehalten(self):
        """Ein feines Gitter, das weiter reicht, bekommt den Randwert.

        Null einzusetzen waere schlimmer: Das Teil bekaeme am Rand
        Loecher, die der grobe Entwurf nie hatte.
        """
        grob = Gitter(1, 1, 1, h_mm=2.0)
        fein = Gitter(4, 1, 1, h_mm=1.0)
        aus = uebertrage_dichte(np.array([0.8]), grob, fein)
        assert np.allclose(aus, 0.8)


class TestTrilineareInterpolation:
    def test_dasselbe_gitter_gibt_dasselbe_feld(self):
        g = _gitter(4, 1.0)
        rng = np.random.default_rng(3)
        dichte = rng.uniform(0.0, 1.0, g.nel)
        assert np.allclose(uebertrage_dichte(dichte, g, g, methode="trilinear"), dichte)

    def test_ein_gleichmaessiges_feld_bleibt_gleichmaessig(self):
        grob = _gitter(2, 2.0)
        fein = _gitter(4, 1.0)
        assert np.allclose(
            uebertrage_dichte(np.full(grob.nel, 0.37), grob, fein, methode="trilinear"),
            0.37,
        )

    def test_zwischenwerte_liegens_am_richtigen_ort(self):
        grob = Gitter(2, 1, 1, h_mm=2.0)
        fein = Gitter(4, 1, 1, h_mm=1.0)
        aus = uebertrage_dichte(np.array([1.0, 0.0]), grob, fein, methode="trilinear")
        assert np.allclose(aus, [1.0, 0.75, 0.25, 0.0])

    def test_eine_unbekannte_methode_wird_abgelehnt(self):
        g = _gitter(2, 1.0)
        with pytest.raises(ValueError, match="Methode"):
            uebertrage_dichte(np.ones(g.nel), g, g, methode="unbekannt")


class TestFehlerSindDeutsch:
    def test_eine_falsche_feldlaenge_wird_abgelehnt(self):
        grob = _gitter(2, 2.0)
        fein = _gitter(4, 1.0)
        with pytest.raises(ValueError, match="Elemente"):
            uebertrage_dichte(np.ones(5), grob, fein)

    def test_ein_leeres_feld_ebenso(self):
        grob = _gitter(2, 2.0)
        fein = _gitter(4, 1.0)
        with pytest.raises(ValueError, match="Elemente"):
            uebertrage_dichte(np.array([]), grob, fein)
