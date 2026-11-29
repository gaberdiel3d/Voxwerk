# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Glättung des Dichtefelds vor Marching Cubes (Entscheidung des Nutzers, 28.11.2026).

Konzept, Nachbearbeitung: "Schwelle, Glättung des Feldes, Marching Cubes, Taubin-Glättung".
Das fast binäre Feld gab an schrägen Flächen Stufen und an Streben Riefen; Taubin allein glättet
die nicht weg, weil es das Volumen hält. Ein Gauß-Filter über 1,5 Voxelkanten vor der Isofläche
rundet Übergänge und Stufen; die Schwelle wird danach wie bisher auf das Zielvolumen gesucht.
Gemessen am Fontblock (`docs/arbeitsstand.md`, 28.11.2026).
"""

from __future__ import annotations

import inspect

import numpy as np
import pytest

from voxwerk.core.problem import Gitter
from voxwerk.postprocess.netz import (
    AUFLAGE_BAND,
    FELDGLAETTUNG_VOXEL,
    glaette_feld,
    schwelle_fuer_volumen,
    zu_netz,
)


def kugel(n: int = 24, radius: float = 7.0) -> tuple[np.ndarray, Gitter]:
    g = Gitter(n, n, n, 1.0)
    mitten = g.elementmittelpunkte()
    feld = (np.linalg.norm(mitten - n / 2.0, axis=1) <= radius).astype(np.float64)
    return feld, g


class TestDieGlaettungDesFelds:
    def test_der_wert_steht_fest(self):
        assert FELDGLAETTUNG_VOXEL == 1.5

    def test_null_laesst_das_feld_unberuehrt(self):
        feld, g = kugel()
        aus = glaette_feld(feld, g, 0.0)
        assert np.array_equal(aus, feld)
        assert aus is not feld

    def test_sie_gibt_die_form_nel_zurueck(self):
        feld, g = kugel()
        assert glaette_feld(feld, g).shape == (g.nel,)

    def test_sie_haelt_die_werte_zwischen_null_und_eins(self):
        feld, g = kugel()
        aus = glaette_feld(feld, g)
        assert aus.min() >= 0.0 and aus.max() <= 1.0

    def test_ueber_dem_auflageband_ist_es_ein_gauss_filter(self):
        """Ab `AUFLAGE_BAND` Filterbreiten über der untersten Materialschicht gilt der gewöhnliche
        Gauß-Filter (unten als Fortsetzung ins Bett)."""
        from scipy import ndimage

        feld, g = kugel(n=36)
        roh = feld.reshape(g.nelz, g.nely, g.nelx)
        unten = int(np.argmax(np.any(roh >= 0.5, axis=(1, 2))))
        ab = unten + int(np.ceil(AUFLAGE_BAND * FELDGLAETTUNG_VOXEL))
        erwartet = ndimage.gaussian_filter(roh[unten:], FELDGLAETTUNG_VOXEL, mode="nearest")
        glatt = glaette_feld(feld, g).reshape(roh.shape)
        assert np.allclose(glatt[ab:], np.clip(erwartet[ab - unten :], 0.0, 1.0))

    @pytest.mark.parametrize("falsch", [-0.5, float("nan"), float("inf")])
    def test_unbrauchbare_werte_brechen_ab(self, falsch):
        feld, g = kugel()
        with pytest.raises(ValueError, match="Glättung des Dichtefelds"):
            glaette_feld(feld, g, falsch)

    def test_das_netz_wird_runder(self):
        """Voxelisierte Kugel bei gleichem Volumen: Die Eckpunkte streuen weniger um den Radius."""
        feld, g = kugel()
        ziel = 4.0 / 3.0 * np.pi * 7.0**3

        def streuung(f):
            s = schwelle_fuer_volumen(f, g, ziel)
            netz = zu_netz(f, g, s)
            r = np.linalg.norm(netz.vertices - 12.0, axis=1)
            r = r[netz.vertices[:, 2] > 12.0 - 6.0]  # unten ist plan abgeschnitten
            return float(np.std(r))

        roh = streuung(feld)
        glatt = streuung(glaette_feld(feld, g))
        assert glatt < 0.6 * roh


class TestDieAuflageBleibtFlach:
    """Gemessen 28.11.2026: Rundum geglättet hob sich die Auflage vom Bett (Welle: tiefster Punkt
    0,3 mm über dem Bett), die ersten Schichten wurden Überhang (Welle 0 auf 3, Wippe 1 auf 3
    Brücken, alle in Schicht 1 bis 3). Die Auflageschicht bleibt deshalb ungeglättet, darüber wird
    die Glättung über `AUFLAGE_BAND` Filterbreiten eingeblendet (Welle danach 0, Wippe 1)."""

    @staticmethod
    def quader(ab_schicht: int) -> tuple[np.ndarray, Gitter]:
        g = Gitter(20, 20, 14, 1.0)
        m = g.elementmittelpunkte()
        feld = (
            (np.abs(m[:, 0] - 10.0) < 6.0)
            & (np.abs(m[:, 1] - 10.0) < 6.0)
            & (m[:, 2] > ab_schicht)
            & (m[:, 2] < ab_schicht + 8.0)
        ).astype(np.float64)
        return feld, g

    @pytest.mark.parametrize("ab_schicht", [0, 3])
    def test_die_unterste_schicht_bleibt_wie_sie_war(self, ab_schicht):
        feld, g = self.quader(ab_schicht)
        glatt = glaette_feld(feld, g).reshape(g.nelz, g.nely, g.nelx)
        roh = feld.reshape(g.nelz, g.nely, g.nelx)
        assert np.array_equal(glatt[: ab_schicht + 1], roh[: ab_schicht + 1])

    def test_darueber_wird_eingeblendet(self):
        feld, g = self.quader(0)
        glatt = glaette_feld(feld, g).reshape(g.nelz, g.nely, g.nelx)
        roh = feld.reshape(g.nelz, g.nely, g.nelx)
        abweichung = [float(np.abs(glatt[k] - roh[k]).max()) for k in range(4)]
        assert abweichung[0] == 0.0
        assert 0.0 < abweichung[1] < abweichung[3]

    @pytest.mark.parametrize("ab_schicht", [0, 3])
    def test_das_netz_steht_flach_auf_dem_bett(self, ab_schicht):
        feld, g = self.quader(ab_schicht)
        glatt = glaette_feld(feld, g)
        ziel = float(feld.sum())  # Voxelvolumen 1 mm^3
        s = schwelle_fuer_volumen(glatt, g, ziel)
        netz = zu_netz(glatt, g, s)
        assert netz.bounds[0][2] == pytest.approx(float(ab_schicht), abs=1e-6)


class TestDieSchwelleGehoertZumFeld:
    """Durchsicht 28.11.2026: Festigkeitsprüfung, Spannungsbild und Abdeckung schnitten das
    **rohe** Feld mit der Schwelle des **geglätteten** -- am Fontblock 5,2 %, an der Wippe 6,5 %
    der Elemente verschieden vom Netz. Die Fertigstellung gibt deshalb das Feld zurück, aus dem
    das Netz entstand (geglättet, Hohlräume gefüllt), und der Lauf prüft daran."""

    def test_die_fertigstellung_nennt_ihr_feld(self):
        from tests.test_fertigstellen import aufgabe, verlaufendes_feld
        from voxwerk.postprocess.fertigstellen import fertiges_netz

        a = aufgabe()
        roh = verlaufendes_feld(a)
        f = fertiges_netz(roh, a)
        assert f.feld is not None and f.feld.shape == (a.gitter.nel,)
        assert np.allclose(f.feld, glaette_feld(roh, a.gitter))

    def test_der_lauf_prueft_am_feld_des_netzes(self, tmp_path, monkeypatch):
        from test_glaettung_einstellbar import TestImLauf as Vorlage

        from voxwerk import projekt as modul
        from voxwerk.cli import haupt

        for name in ("VOXWERK_BIBLIOTHEK", "VOXWERK_PROFILE", "VOXWERK_ARBEIT"):
            monkeypatch.setenv(name, str(tmp_path / name.lower()))
        datei = Vorlage._projekt(Vorlage(), tmp_path, "experte: {}")
        gesehen: dict = {}
        echt_netz, echt_fest, echt_bild = (
            modul.fertiges_netz,
            modul.pruefe_festigkeit,
            modul.spannungsbild,
        )

        def netz(*a, **k):
            gesehen["fertig"] = echt_netz(*a, **k)
            return gesehen["fertig"]

        def fest(aufgabe, dichte, *a, **k):
            gesehen["festigkeit"] = np.array(dichte, copy=True)
            return echt_fest(aufgabe, dichte, *a, **k)

        def bild(aufgabe, dichte, *a, **k):
            gesehen["bild"] = np.array(dichte, copy=True)
            return echt_bild(aufgabe, dichte, *a, **k)

        monkeypatch.setattr(modul, "fertiges_netz", netz)
        monkeypatch.setattr(modul, "pruefe_festigkeit", fest)
        monkeypatch.setattr(modul, "spannungsbild", bild)
        haupt(["rechne", str(datei), "--still"])
        feld = gesehen["fertig"].feld
        assert np.array_equal(gesehen["festigkeit"], feld)
        assert np.array_equal(gesehen["bild"], feld)


class TestImFertigstellen:
    def test_die_voreinstellung_ist_die_konstante(self):
        from voxwerk.postprocess.fertigstellen import fertiges_netz

        standard = inspect.signature(fertiges_netz).parameters["feldglaettung_voxel"].default
        assert standard == FELDGLAETTUNG_VOXEL

    def test_fertiges_netz_glaettet_das_feld_vorher(self, monkeypatch):
        from tests.test_fertigstellen import aufgabe, verlaufendes_feld
        from voxwerk.postprocess import fertigstellen

        gesehen: list[float] = []
        echt = fertigstellen.glaette_feld

        def merken(dichte, gitter, sigma_voxel, *, auflage):
            gesehen.append(sigma_voxel)
            return echt(dichte, gitter, sigma_voxel, auflage=auflage)

        monkeypatch.setattr(fertigstellen, "glaette_feld", merken)
        a = aufgabe()
        fertigstellen.fertiges_netz(verlaufendes_feld(a), a)
        assert gesehen == [FELDGLAETTUNG_VOXEL]


def test_ohne_druckbett_wird_das_ganze_feld_gleich_geglaettet():
    """Isotrop gibt es kein Bett und keine Auflage (Nutzer, 29.11.2026)."""
    from scipy import ndimage

    from voxwerk.core import Gitter

    g = Gitter(6, 5, 7, h_mm=1.0)
    feld = np.random.default_rng(2).random(g.nel)
    erwartet = ndimage.gaussian_filter(feld.reshape(7, 5, 6), 1.5, mode="nearest")
    aus = glaette_feld(feld, g, 1.5, auflage=False)
    np.testing.assert_allclose(aus, np.clip(erwartet, 0.0, 1.0).ravel())
    assert not np.allclose(aus, glaette_feld(feld, g, 1.5))
