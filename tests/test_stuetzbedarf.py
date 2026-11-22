# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Stützbedarf am festen Entwurf und Sensitivität bis zur Entwurfsvariablen."""

from dataclasses import replace

import numpy as np
import pytest
from test_mindestgroesse_b1n import aufgabe, robust_zu, umgeschaltet

from voxwerk.core import Gitter, Zonen
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.optimize import Konstanten
from voxwerk.optimize.lauf import lastschutz_der_aufgabe
from voxwerk.optimize.optimierer import MmaOptimierer
from voxwerk.optimize.schleife import optimiere


def kennwert(feld, winkel=0, laenge=0, fest=None):
    nz, ny, nx = feld.shape
    fest = np.zeros(feld.size, dtype=bool) if fest is None else fest.ravel()
    zonen = Zonen(aktiv=~fest, fest=fest, leer=np.zeros(feld.size, dtype=bool))
    modell = Ueberhangfilter(
        Gitter(nx, ny, nz, h_mm=1), zonen, winkel_grad=winkel, bruecken_laenge_mm=laenge
    )
    return modell.stuetzbedarf(feld.ravel()[zonen.aktiv])


def test_zweiseitige_bruecke_und_einseitiger_ueberhang():
    feld = np.array([[[1, 0, 0, 0, 1]], [[1, 1, 1, 1, 1]]], dtype=float)
    assert kennwert(feld, laenge=4)[0] == pytest.approx(0, abs=1e-5)
    assert kennwert(feld, laenge=3)[0] > 0.59
    feld[0, 0, 4] = 0
    assert kennwert(feld, laenge=4)[0] > 0.79


def test_winkel_und_nur_die_unterseite_braucht_kontakt():
    feld = np.array([[[1, 0]], [[0, 1]], [[0, 1]], [[0, 1]]], dtype=float)
    assert kennwert(feld, winkel=45)[0] == pytest.approx(0)
    assert kennwert(feld, winkel=0)[0] == pytest.approx(0.5)


def test_feste_unterseite_gibt_ableitung_an_die_lage_darunter():
    feld = np.array([[[0.6, 0.5]], [[1.0, 0.5]]])
    fest = np.zeros_like(feld, dtype=bool)
    fest[1, 0, 0] = True
    wert, grad = kennwert(feld, fest=fest)
    assert wert == pytest.approx(0.4**2 / 2)
    np.testing.assert_allclose(grad, [-0.4, 0, 0])


@pytest.mark.parametrize("b1n", [False, True])
def test_gradient_bis_zur_lastflaeche_und_schutzzone(b1n):
    a = aufgabe(bruecke=3)
    fest = np.zeros(a.gitter.nel, dtype=bool)
    fest[-1] = True
    leer = np.zeros_like(fest)
    leer[a.gitter.nelx] = True
    a = replace(
        a,
        zonen=Zonen(aktiv=~(fest | leer), fest=fest, leer=leer),
        drucker=replace(a.drucker, stuetzmodus="minimieren"),
    )
    f, r = robust_zu(a, Konstanten(), beta=4.0)
    umgeschaltet(r)
    auswertung = r if b1n else f
    rng = np.random.default_rng(281)
    x = rng.uniform(0.1, 0.9, a.zonen.n_aktiv)
    x += np.linspace(-0.09, 0.09, len(x))
    w = auswertung.auswerten(x, 3, nachfuehren=False)
    assert w.stuetzbedarf > 0.0
    richtungen = [rng.normal(size=len(x))]
    # Störung ausschließlich an aktiven Lastelementen.
    last = np.isin(np.flatnonzero(a.zonen.aktiv), lastschutz_der_aufgabe(a))
    richtungen.append(last * rng.normal(size=len(x)))
    for richtung in richtungen:
        assert np.linalg.norm(richtung) > 0
        dx = 1e-6 * richtung
        plus = auswertung.auswerten(x + dx, 3, nachfuehren=False).stuetzbedarf
        minus = auswertung.auswerten(x - dx, 3, nachfuehren=False).stuetzbedarf
        assert w.d_stuetzbedarf @ richtung == pytest.approx(
            (plus - minus) / 2e-6, rel=1e-5, abs=1e-9
        )
    assert f.auswerten(x, 3).stuetzbedarf == pytest.approx(w.stuetzbedarf)


def test_mma_erhaelt_zielfunktion_und_ableitung_des_stuetzbedarfs(monkeypatch):
    a = aufgabe(bruecke=3)
    a = replace(a, drucker=replace(a.drucker, stuetzmodus="minimieren"))
    k = Konstanten(max_iterationen=1, stuetzgewicht=2.5)
    f, _ = robust_zu(a, k, beta=k.beta_start)
    x = np.linspace(0.1, 0.9, f.n_aktiv)
    w = f.auswerten(x, 1)
    assert w.stuetzbedarf > 0
    assert np.linalg.norm(w.d_stuetzbedarf) > 0
    schritt = MmaOptimierer.schritt

    def pruefe(self, start, ziel, d_ziel, g, dg):
        assert ziel == pytest.approx(1 + 2.5 * w.stuetzbedarf)
        np.testing.assert_allclose(
            d_ziel, w.d_nachgiebigkeit / w.nachgiebigkeit + 2.5 * w.d_stuetzbedarf
        )
        return schritt(self, start, ziel, d_ziel, g, dg)

    monkeypatch.setattr(MmaOptimierer, "schritt", pruefe)
    ergebnis = optimiere(f, a.ziel.verbleibender_anteil, konstanten=k, start=x)
    assert ergebnis.stuetzgewicht == 2.5
    assert ergebnis.protokoll[0].stuetzbedarf == pytest.approx(w.stuetzbedarf)
    assert ergebnis.stuetzbedarf == pytest.approx(f.auswerten(ergebnis.x, 1).stuetzbedarf)


@pytest.mark.parametrize("winkel", [45, 90])
def test_modus_2_erhaelt_die_geometrie_und_das_zielvolumen(winkel):
    a = aufgabe(bruecke=3)
    k = Konstanten()
    x = np.linspace(0.2, 0.8, a.zonen.n_aktiv)
    auswertungen = []
    for modus in ("minimieren", "unbeschraenkt", "ohne"):
        drucker = replace(a.drucker, stuetzmodus=modus, ueberhangwinkel_grad=winkel)
        f, _ = robust_zu(replace(a, drucker=drucker), k)
        auswertungen.append(f.auswerten(x, 3))
    weich, frei, strikt = auswertungen
    np.testing.assert_array_equal(weich.dichte, frei.dichte)
    np.testing.assert_array_equal(weich.d_volumenanteil, frei.d_volumenanteil)
    assert weich.volumenanteil == frei.volumenanteil
    assert frei.stuetzbedarf is None and strikt.stuetzbedarf is None
    if winkel == 90:
        np.testing.assert_array_equal(strikt.dichte, frei.dichte)
        assert weich.stuetzbedarf == 0
        assert not weich.d_stuetzbedarf.any()
    else:
        assert np.any(strikt.dichte != frei.dichte)
        assert weich.stuetzbedarf > 0
