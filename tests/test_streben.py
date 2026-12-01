# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Streben unter Startinseln (Nutzerentscheidung 01.12.2026).

Eine Startinsel ist ein Gebiet einer Schicht, das die Schicht darunter auch in der Reichweite des
Ueberhangwinkels nicht beruehrt. Sie bekommt eine gerade Strebe aus Bauteilmaterial zum naechsten
Material im Kegel des Ueberhangwinkels nach unten -- nie zum Bett (das waere Stuetzmaterial, das man
nicht entfernen kann), nie durch einen leeren Bereich.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from voxwerk.core import Gitter
from voxwerk.postprocess.streben import STREBE_LANG_MM, verbinde_startinseln

H = 0.5
SCHWELLE = 0.5
D_MIN = 1.5


def _feld(nz=30, ny=21, nx=21):
    return np.zeros((nz, ny, nx)), Gitter(nx, ny, nz, h_mm=H)


def _rufe(f, g, leer=None, winkel=45.0, d_min=D_MIN):
    leer = np.zeros(f.size, bool) if leer is None else leer.ravel()
    neu, befund = verbinde_startinseln(f.ravel(), g, SCHWELLE, leer, winkel, d_min)
    return neu.reshape(f.shape), befund


def _sockel(f):
    """Ein breiter Block auf dem Bett in der Ecke: so liegt Schicht 0 fest."""
    f[0:3, 0:3, 0:3] = 1.0


def _gestuetzt(b):
    """Jede Materialzelle oberhalb der untersten Schicht hat in der Schicht darunter Material in
    ihrer 3x3-Nachbarschaft (45 Grad, Voxel = Schicht)."""
    from scipy import ndimage

    unten = np.argmax(b.reshape(b.shape[0], -1).any(axis=1))
    for k in range(unten + 1, b.shape[0]):
        stuetze = ndimage.binary_dilation(b[k - 1], np.ones((3, 3), bool))
        if (b[k] & ~stuetze).any():
            return False
    return True


class TestStreben:
    def test_insel_ueber_platte_bekommt_senkrechte_strebe(self):
        f, g = _feld()
        f[0:6, 5:16, 5:16] = 1.0  # Block auf dem Bett
        f[14, 10, 10] = 1.0  # Spitze in der Luft
        neu, befund = _rufe(f, g)
        assert len(befund.streben) == 1 and befund.ueber_dem_bett == 0
        b = neu > SCHWELLE
        assert b[6:14, 10, 10].all(), "die Strebe fuellt den Weg bis zur Platte"
        assert _gestuetzt(b)
        assert befund.streben[0].durchmesser_mm >= D_MIN

    def test_insel_ueber_dem_bett_bleibt(self):
        f, g = _feld()
        _sockel(f)
        f[14, 10, 15] = 1.0
        neu, befund = _rufe(f, g)
        assert not befund.streben and befund.ueber_dem_bett == 1
        assert np.array_equal(neu, f)

    def test_material_seitlich_im_kegel_gibt_schraege_strebe(self):
        """Material liegt nicht senkrecht darunter, aber im 45-Grad-Kegel."""
        f, g = _feld()
        f[0:6, 2:6, 2:6] = 1.0  # Block auf dem Bett, seitlich unter der Insel
        f[12, 10, 10] = 1.0  # Insel, 6 Schichten ueber dem Block, seitlich versetzt
        neu, befund = _rufe(f, g)
        assert len(befund.streben) == 1
        b = neu > SCHWELLE
        assert _gestuetzt(b), "die schraege Strebe ist selbst unter 45 Grad druckbar"
        assert not b[6:12, 10, 10].all(), "nicht senkrecht, sondern schraeg"

    def test_flacher_als_der_winkel_keine_strebe(self):
        """Material zu weit seitlich (ausserhalb des Kegels) und darunter nur Bett."""
        f, g = _feld()
        _sockel(f)
        f[10:12, 0:3, 15:21] = 1.0  # Material weit weg, nur 2 Schichten tiefer
        f[13, 18, 3] = 1.0
        _, befund = _rufe(f, g)
        assert not befund.streben

    def test_leerer_bereich_im_weg(self):
        f, g = _feld()
        f[0:6, 5:16, 5:16] = 1.0
        f[14, 10, 10] = 1.0
        leer = np.zeros(f.shape, bool)
        leer[8:10, 8:13, 8:13] = True  # Bohrung zwischen Insel und Platte
        neu, befund = _rufe(f, g, leer=leer)
        assert not befund.streben and befund.blockiert == 1
        assert np.array_equal(neu, f)

    def test_lange_strebe_doppelt_dick(self):
        f, g = _feld(nz=40)
        f[0:6, 5:16, 5:16] = 1.0
        f[36, 10, 10] = 1.0  # 30 Schichten = 15 mm ueber der Platte
        _, befund = _rufe(f, g)
        (strebe,) = befund.streben
        assert strebe.laenge_mm > STREBE_LANG_MM
        assert strebe.durchmesser_mm == pytest.approx(2 * D_MIN)

    def test_kurze_strebe_einfach_dick(self):
        f, g = _feld()
        f[0:6, 5:16, 5:16] = 1.0
        f[10, 10, 10] = 1.0
        _, befund = _rufe(f, g)
        (strebe,) = befund.streben
        assert strebe.laenge_mm <= STREBE_LANG_MM
        assert strebe.durchmesser_mm == pytest.approx(D_MIN)

    def test_schraege_flaeche_ist_keine_insel(self):
        """Eine Unterseite unter 45 Grad, auch diagonal: keine Strebe."""
        f, g = _feld()
        _sockel(f)
        for k in range(3, 15):
            f[k, : k + 1, : k + 1] = 1.0  # waechst je Schicht um eins in x und y (diagonal)
        neu, befund = _rufe(f, g)
        assert not befund.streben and befund.ueber_dem_bett == 0
        assert np.array_equal(neu, f)

    def test_ohne_inseln_unveraendert(self):
        f, g = _feld()
        f[0:10, 5:10, 5:10] = 1.0
        neu, befund = _rufe(f, g)
        assert np.array_equal(neu, f) and not befund.streben

    @pytest.mark.parametrize("winkel", [0.0, 90.0, math.nan])
    def test_unsinniger_winkel(self, winkel):
        f, g = _feld()
        with pytest.raises(ValueError, match="Überhangwinkel"):
            _rufe(f, g, winkel=winkel)

    def test_unsinnige_mindestdicke(self):
        f, g = _feld()
        with pytest.raises(ValueError, match="Mindestdicke"):
            _rufe(f, g, d_min=0.0)
