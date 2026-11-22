# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""MTOP: Volumenmittelung, adjungierte Rueckabbildung und Gradienten."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from mtop import Volumenabbildung, baue_mtop_funktionale

from tests.test_warmstart_fortsetzen import _kragarm
from voxwerk.core import Gitter, Lastfall, Zonen


def _grobe_aufgabe():
    fein = _kragarm(nelx=16, nely=8, nelz=8)
    grob = Gitter(8, 4, 4, h_mm=2.0)
    knoten = grob.knotenkoordinaten()
    kraft = np.zeros(grob.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > 16.0 - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -100.0 / angriff.size
    return fein, replace(
        fein,
        gitter=grob,
        zonen=Zonen(
            aktiv=np.ones(grob.nel, dtype=bool),
            fest=np.zeros(grob.nel, dtype=bool),
            leer=np.zeros(grob.nel, dtype=bool),
        ),
        gesperrte_dofs=grob.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
    )


class TestVolumenabbildung:
    def test_ein_konstantes_feld_bleibt_konstant(self):
        fein = Gitter(5, 4, 4, h_mm=1.0, ursprung_mm=(-1.0, 0.0, 2.0))
        grob = Gitter(2, 2, 2, h_mm=2.0, ursprung_mm=(0.0, 0.0, 2.0))
        abbildung = Volumenabbildung(fein, grob)
        assert np.allclose(abbildung.vorwaerts(np.full(fein.nel, 0.37)), 0.37)
        assert np.allclose(abbildung.matrix.sum(axis=1), 1.0)

    def test_ausserhalb_des_feinen_gitters_gilt_leer(self):
        fein = Gitter(2, 2, 2, h_mm=1.0)
        ganz_ausserhalb = Volumenabbildung(
            fein, Gitter(3, 1, 1, h_mm=2.0, ursprung_mm=(-2.0, 0.0, 0.0))
        )
        teilweise = Volumenabbildung(fein, Gitter(2, 1, 1, h_mm=2.0, ursprung_mm=(-1.0, 0.0, 0.0)))
        assert np.allclose(ganz_ausserhalb.vorwaerts(np.ones(fein.nel)), [0.0, 1.0, 0.0])
        assert np.allclose(teilweise.vorwaerts(np.ones(fein.nel)), [0.5, 0.5])

    def test_achs_ausgerichtete_bloecke_werden_gemittelt(self):
        fein = Gitter(4, 4, 4, h_mm=1.0)
        grob = Gitter(2, 2, 2, h_mm=2.0)
        rng = np.random.default_rng(10)
        dichte = rng.uniform(0.0, 1.0, fein.nel)
        erwartet = dichte.reshape(2, 2, 2, 2, 2, 2).mean(axis=(1, 3, 5)).ravel()
        assert np.allclose(Volumenabbildung(fein, grob).vorwaerts(dichte), erwartet)

    def test_rueckwaerts_ist_die_exakte_transponierte(self):
        fein = Gitter(5, 4, 4, h_mm=1.0, ursprung_mm=(-1.0, 0.0, 2.0))
        grob = Gitter(2, 2, 2, h_mm=2.0, ursprung_mm=(0.0, 0.0, 2.0))
        abbildung = Volumenabbildung(fein, grob)
        rng = np.random.default_rng(11)
        dichte = rng.uniform(0.0, 1.0, fein.nel)
        adjungiert = rng.uniform(-1.0, 1.0, grob.nel)
        links = np.dot(abbildung.vorwaerts(dichte), adjungiert)
        rechts = np.dot(dichte, abbildung.rueckwaerts(adjungiert))
        assert np.isclose(links, rechts, rtol=1e-13, atol=1e-13)

    def test_eine_falsche_feldlaenge_wird_abgelehnt(self):
        fein = Gitter(4, 4, 4, h_mm=1.0)
        grob = Gitter(2, 2, 2, h_mm=2.0)
        with pytest.raises(ValueError, match="Elemente"):
            Volumenabbildung(fein, grob).vorwaerts(np.ones(3))


class TestMTOPFunktionale:
    def test_entwurf_und_fe_verwenden_ihre_eigenen_gitter(self):
        fein, grob = _grobe_aufgabe()
        funktionale = baue_mtop_funktionale(fein, grob)
        assert funktionale.n_aktiv == fein.zonen.n_aktiv
        assert funktionale.operator.gitter == grob.gitter
        assert funktionale.abbildung.fein == fein.gitter

    def test_gradienten_stimmen_mit_differenzenquotienten(self):
        fein, grob = _grobe_aufgabe()
        funktionale = baue_mtop_funktionale(fein, grob, mit_festigkeit=True)
        rng = np.random.default_rng(12)
        x = rng.uniform(0.2, 0.8, fein.zonen.n_aktiv)
        werte = funktionale.auswerten(x, strafexponent=3.0, nachfuehren=False)
        schritt = 1e-6
        for index in (3, 41, 97):
            plus = x.copy()
            minus = x.copy()
            plus[index] += schritt
            minus[index] -= schritt
            oben = funktionale.auswerten(plus, 3.0, nachfuehren=False)
            unten = funktionale.auswerten(minus, 3.0, nachfuehren=False)
            for analytisch, a, b in (
                (werte.d_nachgiebigkeit[index], oben.nachgiebigkeit, unten.nachgiebigkeit),
                (werte.d_festigkeit[0][index], oben.festigkeit[0].wert, unten.festigkeit[0].wert),
                (werte.d_volumenanteil[index], oben.volumenanteil, unten.volumenanteil),
            ):
                quotient = (a - b) / (2.0 * schritt)
                assert np.isclose(analytisch, quotient, rtol=2e-4, atol=2e-6), (
                    index,
                    analytisch,
                    quotient,
                )
