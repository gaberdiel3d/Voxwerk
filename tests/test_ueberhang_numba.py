# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Numba-Kern des Rueckwegs im Ueberhangfilter (01.12.2026).

Gleichung (14) je Fenster: Der NumPy-Weg legt einen Stapel aus allen Versaetzen an (bei 60 Grad bis
zu 143 Felder je Schicht) und rechnet darauf die Potenzkette. Der Kern rechnet je Zelle in einem
Zug, mit **denselben** Operationen in derselben Reihenfolge (Quotient t/M, Quadratkette, Summe in
Versatzreihenfolge, Einsammeln je Ziel in Versatzreihenfolge). Er ist deshalb bitgleich, solange
`pow` bei NumPy und Numba dasselbe liefert (Vorfaktor M^(P/q-1) S^(1/q-1)); geprueft wird hier auf
1e-13 relativ, getrennt davon die Bitgleichheit auf diesem Rechner.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.manufacturing import Ueberhangfilter

numba = pytest.importorskip("numba", reason="Numba ist nicht installiert (Extra 'schnell')")

WINKEL = [0.0, 30.0, 45.0, 54.7, 60.0, 63.4, 75.0]


def _aufgabe(form=(9, 7, 8), seed=5):
    nz, ny, nx = form
    g = Gitter(nx, ny, nz, h_mm=1.0)
    fest = np.zeros(form, bool)
    leer = np.zeros(form, bool)
    fest[5, 3, 4] = True
    fest[6, 1:3, 2] = True
    leer[3, 2, 5] = True
    leer[0, :, 0] = True
    z = Zonen(aktiv=~(fest | leer).ravel(), fest=fest.ravel(), leer=leer.ravel())
    rng = np.random.default_rng(seed)
    return g, z, rng


def _paar(winkel, **kw):
    g, z, rng = _aufgabe()
    schutz = np.flatnonzero(z.aktiv)[[11, 40]]
    a = Ueberhangfilter(g, z, winkel_grad=winkel, lastschutz=schutz, kern="numpy", **kw)
    b = Ueberhangfilter(g, z, winkel_grad=winkel, lastschutz=schutz, kern="numba", **kw)
    return a, b, z, rng


def _gleich(a: np.ndarray, b: np.ndarray, rel: float = 1e-13) -> None:
    grenze = rel * max(1.0, float(np.max(np.abs(a))))
    assert np.max(np.abs(a - b)) <= grenze


class TestRueckweg:
    @pytest.mark.parametrize("winkel", WINKEL)
    def test_backward_many_wie_numpy(self, winkel):
        a, b, z, rng = _paar(winkel)
        # Auch sehr kleine Dichten: dort greift die Normierung auf den groessten Term.
        x = rng.uniform(0.0, 1.0, z.n_aktiv) ** 3
        x[::7] = 1e-9
        ws = [rng.standard_normal(z.n_aktiv) for _ in range(3)]
        for ga, gb in zip(a.backward_many(x, ws), b.backward_many(x, ws), strict=True):
            _gleich(ga, gb)

    @pytest.mark.parametrize("winkel", [30.0, 60.0])
    def test_mit_shift_wie_numpy(self, winkel):
        a, b, z, rng = _paar(winkel, shift=1e-3)
        x = rng.uniform(0.1, 0.9, z.n_aktiv)
        w = rng.standard_normal(z.n_aktiv)
        _gleich(a.backward(x, w), b.backward(x, w))

    def test_bett_als_schicht_wie_numpy(self):
        a, b, z, rng = _paar(45.0, bett_als_schicht=True)
        x = rng.uniform(0.1, 0.9, z.n_aktiv)
        w = rng.standard_normal(z.n_aktiv)
        _gleich(a.backward(x, w), b.backward(x, w))

    def test_alles_null(self):
        a, b, z, _ = _paar(60.0)
        x = np.zeros(z.n_aktiv)
        w = np.ones(z.n_aktiv)
        _gleich(a.backward(x, w), b.backward(x, w))
        assert np.all(np.isfinite(b.backward(x, w)))

    @pytest.mark.parametrize("winkel", [30.0, 60.0])
    def test_bitgleich_auf_diesem_rechner(self, winkel):
        """Dieselben Operationen in derselben Reihenfolge; nur `pow` koennte abweichen."""
        a, b, z, rng = _paar(winkel)
        x = rng.uniform(0.0, 1.0, z.n_aktiv)
        w = rng.standard_normal(z.n_aktiv)
        assert np.array_equal(a.backward(x, w), b.backward(x, w))


class TestNutzer:
    @pytest.mark.parametrize("winkel", [30.0, 60.0])
    def test_stuetzbedarf_wie_numpy(self, winkel):
        a, b, z, rng = _paar(winkel)
        x = rng.uniform(0.0, 1.0, z.n_aktiv)
        wa, ga = a.stuetzbedarf(x)
        wb, gb = b.stuetzbedarf(x)
        assert wa == wb
        _gleich(ga, gb)

    @pytest.mark.parametrize("winkel", [30.0, 60.0])
    def test_zonenstuetze_wie_numpy(self, winkel):
        a, b, z, rng = _paar(winkel)
        rho = rng.uniform(0.0, 0.3, z.n_aktiv)
        wa, ga = a.zonenstuetze(rho)
        wb, gb = b.zonenstuetze(rho)
        assert wa == wb
        _gleich(ga, gb)

    def test_vorwaerts_unberuehrt(self):
        a, b, z, rng = _paar(60.0)
        x = rng.uniform(0.0, 1.0, z.n_aktiv)
        assert np.array_equal(a.forward(x), b.forward(x))


class TestWahl:
    def test_unbekannter_kern(self):
        g, z, _ = _aufgabe()
        with pytest.raises(ValueError, match="unbekannt"):
            Ueberhangfilter(g, z, winkel_grad=30.0, kern="fortran")

    def test_automatisch_nimmt_numba(self):
        g, z, _ = _aufgabe()
        assert Ueberhangfilter(g, z, winkel_grad=30.0).kern == "numba"
