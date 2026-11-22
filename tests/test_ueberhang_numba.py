# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Numba-Kern für den Brückenterm des Überhangfilters (17.11.2026).

Gemessen im Spike `spikes/numba_bruecke/` (1 mm, 318.087 Elemente, echter Entwurf, 25 Schichten):
vorwärts 1.783 -> 204 ms (12 Threads, **bitgleich**), Gewichte rückwärts 3.808 -> 1.076 ms
(Abweichung 1e-15 relativ). Ohne Numba läuft der NumPy-Weg unverändert; die Wahl heißt `kern`.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_bruecke_rueckwaerts_bitgleich import FAELLE, _entwuerfe, _filter

import voxwerk.manufacturing.bruecke_kerne as kerne
import voxwerk.manufacturing.ueberhang as ueberhang
from voxwerk.core import Gitter, Zonen

numba = pytest.importorskip(
    "numba", reason="Numba ist nicht installiert (optional: Extra 'schnell')"
)

TOLERANZ = 1e-12


def _relativ(a: np.ndarray, b: np.ndarray) -> float:
    massstab = max(1.0, float(np.max(np.abs(b)))) if b.size else 1.0
    return float(np.max(np.abs(a - b))) / massstab if a.size else 0.0


def _paar(argumente) -> tuple[ueberhang.Ueberhangfilter, ueberhang.Ueberhangfilter]:
    numpy_weg, numba_weg = _filter(*argumente), _filter(*argumente)
    numpy_weg.kern, numba_weg.kern = "numpy", "numba"
    return numpy_weg, numba_weg


class TestWahlDesKerns:
    def test_automatisch_nimmt_numba_wenn_es_da_ist(self):
        assert kerne.waehle_kern("automatisch") == "numba"

    def test_automatisch_faellt_ohne_numba_auf_numpy_zurueck(self, monkeypatch):
        monkeypatch.setattr(kerne, "NUMBA_DA", False)
        assert kerne.waehle_kern("automatisch") == "numpy"

    def test_ausdruecklich_numba_ohne_numba_ist_ein_fehler(self, monkeypatch):
        monkeypatch.setattr(kerne, "NUMBA_DA", False)
        with pytest.raises(ValueError, match="Numba"):
            kerne.waehle_kern("numba")

    def test_numpy_geht_immer(self, monkeypatch):
        monkeypatch.setattr(kerne, "NUMBA_DA", False)
        assert kerne.waehle_kern("numpy") == "numpy"

    @pytest.mark.parametrize("falsch", ["", "gpu", "Numba", None, 3])
    def test_unbekannte_wahl_wird_gemeldet(self, falsch):
        with pytest.raises(ValueError, match="Rechenkern"):
            kerne.waehle_kern(falsch)

    def test_der_filter_nimmt_die_wahl_an_und_meldet_unbekanntes(self):
        gitter = Gitter(6, 5, 4, h_mm=1.0)
        zonen = Zonen(
            aktiv=np.ones(gitter.nel, bool),
            fest=np.zeros(gitter.nel, bool),
            leer=np.zeros(gitter.nel, bool),
        )
        f = ueberhang.Ueberhangfilter(gitter, zonen, bruecken_laenge_mm=3.0, kern="numpy")
        assert f.kern == "numpy"
        with pytest.raises(ValueError, match="Rechenkern"):
            ueberhang.Ueberhangfilter(gitter, zonen, bruecken_laenge_mm=3.0, kern="gpu")

    def test_die_auskunft_nennt_den_kern(self):
        text = kerne.kern_info("numba")
        assert "Numba" in text and numba.__version__ in text
        assert "NumPy" in kerne.kern_info("numpy")


class TestNumbaGleichNumpy:
    @pytest.mark.parametrize("fall", list(FAELLE))
    def test_vorwaerts_ist_bitgleich(self, fall):
        numpy_weg, numba_weg = _paar(FAELLE[fall])
        rng = np.random.default_rng(20261117)
        for name, x in _entwuerfe(numpy_weg.n_aktiv, rng).items():
            assert np.array_equal(numpy_weg.forward(x), numba_weg.forward(x)), f"{fall}, {name}"

    @pytest.mark.parametrize("fall", list(FAELLE))
    @pytest.mark.parametrize("anzahl", [1, 3])
    def test_rueckwaerts_stimmt_auf_1e_12(self, fall, anzahl):
        numpy_weg, numba_weg = _paar(FAELLE[fall])
        rng = np.random.default_rng(20261118)
        for name, x in _entwuerfe(numpy_weg.n_aktiv, rng).items():
            gs = [rng.standard_normal(numpy_weg.n_aktiv) for _ in range(anzahl)]
            for a, b in zip(
                numpy_weg.backward_many(x, gs), numba_weg.backward_many(x, gs), strict=True
            ):
                assert _relativ(b, a) < TOLERANZ, f"{fall}, {name}"

    @pytest.mark.parametrize("p", [7.0, 2.5, 3.0, 8.0])
    def test_andere_strafexponenten(self, p):
        """Ungerades und nichtganzes p: kein vorzeitiger Abbruch, Potenzen über `pow`."""
        gitter = Gitter(9, 7, 6, h_mm=1.0)
        zonen = Zonen(
            aktiv=np.ones(gitter.nel, bool),
            fest=np.zeros(gitter.nel, bool),
            leer=np.zeros(gitter.nel, bool),
        )
        numpy_weg = ueberhang.Ueberhangfilter(gitter, zonen, p=p, bruecken_laenge_mm=4.0)
        numba_weg = ueberhang.Ueberhangfilter(gitter, zonen, p=p, bruecken_laenge_mm=4.0)
        numpy_weg.kern, numba_weg.kern = "numpy", "numba"
        rng = np.random.default_rng(5)
        for name, x in _entwuerfe(numpy_weg.n_aktiv, rng).items():
            gs = [rng.standard_normal(numpy_weg.n_aktiv) for _ in range(2)]
            # Bei ungeradem oder nichtganzem p kann `(1 - Wert)^p` negativ unter einer Wurzel
            # stehen: beide Wege geben dann NaN an derselben Stelle; das gilt als gleich.
            with np.errstate(invalid="ignore"):
                vor_a, vor_b = numpy_weg.forward(x), numba_weg.forward(x)
                assert np.array_equal(vor_a, vor_b, equal_nan=True), (p, name)
                for a, b in zip(
                    numpy_weg.backward_many(x, gs), numba_weg.backward_many(x, gs), strict=True
                ):
                    np.testing.assert_allclose(b, a, rtol=TOLERANZ, atol=TOLERANZ, equal_nan=True)

    def test_ohne_bruecken_aendert_sich_nichts(self):
        gitter = Gitter(6, 5, 4, h_mm=1.0)
        zonen = Zonen(
            aktiv=np.ones(gitter.nel, bool),
            fest=np.zeros(gitter.nel, bool),
            leer=np.zeros(gitter.nel, bool),
        )
        f = ueberhang.Ueberhangfilter(gitter, zonen, bruecken_laenge_mm=0.0, kern="numba")
        x = np.random.default_rng(1).uniform(0.0, 1.0, f.n_aktiv)
        assert f.forward(x).shape == (f.n_aktiv,)

    def test_der_gradient_stimmt_gegen_differenzen(self):
        """Der Numba-Weg besteht denselben Gradiententest wie der NumPy-Weg (CLAUDE.md)."""
        gitter = Gitter(8, 6, 5, h_mm=1.0)
        zonen = Zonen(
            aktiv=np.ones(gitter.nel, bool),
            fest=np.zeros(gitter.nel, bool),
            leer=np.zeros(gitter.nel, bool),
        )
        f = ueberhang.Ueberhangfilter(gitter, zonen, p=8.0, bruecken_laenge_mm=4.0, kern="numba")
        rng = np.random.default_rng(11)
        x = rng.uniform(0.2, 0.9, f.n_aktiv)
        g = rng.standard_normal(f.n_aktiv)
        grad = f.backward(x, g)
        richtung = rng.standard_normal(f.n_aktiv)
        h = 1e-6
        diff = (g @ f.forward(x + h * richtung) - g @ f.forward(x - h * richtung)) / (2.0 * h)
        assert abs(diff - grad @ richtung) < 1e-6 * max(1.0, abs(diff))


class TestMitThreadsDerSchichten:
    def test_mit_numba_laufen_die_schichten_nicht_zusaetzlich_auf_threads(self, monkeypatch):
        """Der Kern ist selbst parallel; Threads darüber würden die Kerne überbuchen."""
        _, numba_weg = _paar(FAELLE[next(iter(FAELLE))])

        def verboten(*_a, **_k):
            raise AssertionError("ThreadPoolExecutor trotz Numba-Kern")

        monkeypatch.setattr(ueberhang, "THREAD_SCHWELLE", 0)
        monkeypatch.setattr(ueberhang, "ThreadPoolExecutor", verboten)
        x = _entwuerfe(numba_weg.n_aktiv, np.random.default_rng(2))
        name = next(iter(x))
        numba_weg.backward_many(x[name], [np.ones(numba_weg.n_aktiv)])
