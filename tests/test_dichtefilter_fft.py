# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Dichtefilter faltet über die FFT (17.11.2026, Optimierungsdurchsicht F3).

Gemessen (synthetisch, 216 bis 318.087 Elemente, Kerne 1x3x3 bis 21x21x21): `fftconvolve` ist ab
etwa 75 Abgriffen (3x5x5) schneller als `ndimage.convolve`, bei den Kernen der Läufe (179 bis 703
Abgriffe) 5- bis 11-mal; darunter ist die direkte Faltung schneller, aber um wenige Millisekunden.
Deshalb ohne Schwelle. Die Summationsreihenfolge ändert sich: nicht bitgleich, sondern auf
Rundungsniveau gleich (höchstens 1e-14 relativ gemessen).
"""

from __future__ import annotations

import numpy as np
import pytest
from scipy.ndimage import convolve

from voxwerk.core import Gitter, Zonen
from voxwerk.design.stufen import Dichtefilter

TOLERANZ = 1e-12


def _zonen(gitter: Gitter, rng: np.random.Generator, mit_fest_leer: bool) -> Zonen:
    nel = gitter.nel
    aktiv = np.ones(nel, dtype=bool)
    fest = np.zeros(nel, dtype=bool)
    leer = np.zeros(nel, dtype=bool)
    if mit_fest_leer:
        wuerfel = rng.random(nel)
        leer = wuerfel < 0.15
        fest = (wuerfel >= 0.15) & (wuerfel < 0.25)
        aktiv = ~(leer | fest)
    return Zonen(aktiv=aktiv, fest=fest, leer=leer)


@pytest.mark.parametrize("r_xy_mm", [1.5, 2.4, 4.0])
@pytest.mark.parametrize("mit_fest_leer", [False, True])
def test_falte_gleich_der_direkten_faltung(r_xy_mm: float, mit_fest_leer: bool) -> None:
    gitter = Gitter(13, 11, 7, h_mm=0.8)
    rng = np.random.default_rng(20261117)
    filt = Dichtefilter(gitter, _zonen(gitter, rng, mit_fest_leer), r_xy_mm=r_xy_mm)
    feld = rng.random((gitter.nelz, gitter.nely, gitter.nelx))
    ref = convolve(feld, filt.kern, mode="constant", cval=0.0)
    ist = filt._falte(feld)
    massstab = float(np.max(np.abs(ref)))
    assert float(np.max(np.abs(ist - ref))) / massstab < TOLERANZ


@pytest.mark.parametrize("mit_fest_leer", [False, True])
def test_forward_und_backward_gleich_der_direkten_faltung(mit_fest_leer: bool) -> None:
    gitter = Gitter(12, 9, 6, h_mm=1.0)
    rng = np.random.default_rng(7)
    zonen = _zonen(gitter, rng, mit_fest_leer)
    filt = Dichtefilter(gitter, zonen, r_xy_mm=3.0)
    x = rng.random(filt.n_aktiv)
    g = rng.standard_normal(filt.n_aktiv)

    def direkt(feld: np.ndarray) -> np.ndarray:
        return convolve(feld, filt.kern, mode="constant", cval=0.0)

    aktiv = zonen.aktiv.reshape(filt._form)
    nenner = np.where(direkt(aktiv.astype(float)) > 0.0, direkt(aktiv.astype(float)), 1.0)
    voll = np.zeros(gitter.nel)
    voll[zonen.aktiv] = x
    erwartet_vor = (direkt(voll.reshape(filt._form)) / nenner).ravel()[zonen.aktiv]
    voll[:] = 0.0
    voll[zonen.aktiv] = g
    erwartet_rueck = direkt(voll.reshape(filt._form) / nenner).ravel()[zonen.aktiv]

    assert np.max(np.abs(filt.forward(x) - erwartet_vor)) < TOLERANZ
    assert np.max(np.abs(filt.backward(x, g) - erwartet_rueck)) < TOLERANZ


def test_aktive_elemente_haben_einen_positiven_nenner() -> None:
    """Die FFT liefert ein Rauschen um 1e-17 statt exakter Nullen; bei aktiven Elementen darf
    der Nenner davon nie berührt werden (er enthält immer das eigene Gewicht)."""
    gitter = Gitter(15, 9, 5, h_mm=1.0)
    rng = np.random.default_rng(3)
    zonen = _zonen(gitter, rng, True)
    filt = Dichtefilter(gitter, zonen, r_xy_mm=2.0)
    nenner = filt._normierung.ravel()[zonen.aktiv]
    assert float(nenner.min()) > 0.5 * float(filt.kern.max())


@pytest.mark.parametrize("abm", [(13, 11, 7), (20, 5, 9), (6, 6, 6)])
@pytest.mark.parametrize("r_xy_mm", [1.5, 4.0])
def test_vorab_transformierter_kern_ist_bitgleich_zu_fftconvolve(abm, r_xy_mm) -> None:
    """Der Kern wird einmal transformiert statt je Faltung (10.12.2026): bitgleich, rund 30 %
    schneller (Kragarm 1 mm 17,3 -> 12,1 ms, Fontblock 0,65 mm 44,1 -> 29,4 ms je Faltung)."""
    from scipy.signal import fftconvolve

    gitter = Gitter(*abm, h_mm=0.8)
    rng = np.random.default_rng(11)
    filt = Dichtefilter(gitter, _zonen(gitter, rng, True), r_xy_mm=r_xy_mm)
    for _ in range(3):
        feld = rng.random((gitter.nelz, gitter.nely, gitter.nelx))
        assert np.array_equal(filt._falte(feld), fftconvolve(feld, filt.kern, mode="same"))
