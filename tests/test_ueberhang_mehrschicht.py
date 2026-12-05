# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Frei einstellbarer Überhangwinkel: Stütze über mehrere Schichten.

Konzept, Überhangfilter, „Winkel auf dem Würfelgitter“ (Nutzerentscheidung 30.11.2026): Die
Steigung t = tan θ wird durch den größten Bruch p/q ≤ t mit q ≤ Q_MAX ersetzt; über j Schichten
ist der ganzzahlige Radius r_j = ⌈j·p/q⌉ erlaubt (Kreisscheibe); je Fenster ein glattes Maximum
über die gedruckte Dichte der Schicht i−j, die Fenster in der Reihenfolge j = 1 … q glatt
minimiert, dann mit ρ. Herleitung und Gegenbeispiele: docs/vorschlag_ueberhangwinkel.md.

Geprüft wird gegen **Geometrie** (Treppen, die eine Regel durchlassen oder sperren muss), gegen
den Grenzwert der Rundung und gegen den Differenzenquotienten -- nicht gegen sich selbst.
"""

from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.manufacturing import Ueberhangfilter, unerreichbare_elemente, wirksamer_winkel
from voxwerk.manufacturing.ueberhang import (
    Q_MAX,
    diagonaler_winkel,
    fensterradien,
    fensterversaetze,
    steigungsbruch,
)


def grad(t: float) -> float:
    return math.degrees(math.atan(t))


def zonen_aus(g: Gitter, fest=None, leer=None) -> Zonen:
    f = np.zeros(g.nel, bool) if fest is None else np.asarray(fest, bool).ravel()
    e = np.zeros(g.nel, bool) if leer is None else np.asarray(leer, bool).ravel()
    return Zonen(aktiv=~(f | e), fest=f, leer=e)


# --------------------------------------------------------------------------- #
# Der Bruch und die Fenster
# --------------------------------------------------------------------------- #


class TestSteigungsbruch:
    @pytest.mark.parametrize(
        ("winkel", "bruch"),
        [
            (0.0, Fraction(0, 1)),
            (9.0, Fraction(0, 1)),  # unter atan(1/6) = 9,46 Grad bleibt nur senkrecht
            (9.5, Fraction(1, 6)),
            (30.0, Fraction(1, 2)),
            (40.0, Fraction(5, 6)),
            (45.0, Fraction(1, 1)),  # tan(45 Grad) = 0,999... darf nicht 5/6 ergeben
            (50.0, Fraction(7, 6)),
            (60.0, Fraction(5, 3)),
            (grad(math.sqrt(2.0)), Fraction(7, 5)),  # bisher darstellbar, jetzt 54,46 Grad
            (grad(2.0), Fraction(2, 1)),  # atan 2 = 63,435 Grad bleibt 2/1
            (63.4, Fraction(11, 6)),  # eine eingegebene 63,4 liegt knapp darunter
        ],
    )
    def test_bekannte_werte(self, winkel, bruch):
        assert steigungsbruch(winkel) == bruch

    def test_nie_ueber_der_eingabe_und_monoton(self):
        vorher = -1.0
        for winkel in np.arange(0.0, 85.0, 0.05):
            w = wirksamer_winkel(float(winkel))
            assert w <= winkel + 1e-9
            assert w >= vorher - 1e-12
            vorher = w

    def test_der_nenner_bleibt_unter_der_grenze(self):
        for winkel in np.arange(0.0, 85.0, 0.37):
            assert steigungsbruch(float(winkel)).denominator <= Q_MAX

    def test_kein_besserer_bruch_wird_ausgelassen(self):
        """Unabhängig nachgerechnet: alle p/q mit q <= Q_MAX durchprobiert."""
        for winkel in (12.0, 33.3, 47.0, 58.0, 71.0):
            t = math.tan(math.radians(winkel))
            alle = [Fraction(p, q) for q in range(1, Q_MAX + 1) for p in range(0, 30 * q)]
            assert steigungsbruch(winkel) == max(b for b in alle if b <= t)


class TestFenster:
    @pytest.mark.parametrize(
        ("winkel", "radien"),
        [
            (0.0, (0,)),
            (30.0, (1, 1)),
            (40.0, (1, 2, 3, 4, 5, 5)),
            (45.0, (1,)),
            (60.0, (2, 4, 5)),
            (grad(2.0), (2,)),
        ],
    )
    def test_radien_sind_aufgerundet(self, winkel, radien):
        assert fensterradien(winkel) == radien

    def test_bei_45_grad_der_heutige_stuetzbereich(self):
        (versaetze,) = fensterversaetze(45.0)
        assert {tuple(v) for v in versaetze} == {(0, 0), (0, 1), (0, -1), (1, 0), (-1, 0)}

    def test_die_scheiben_sind_ganzzahlig(self):
        """Nicht j*p/q + (q-1)/q: das lässt diagonal zu viel zu (Gegenbeispiel unten)."""
        for winkel in (30.0, 40.0, 60.0):
            for r, versaetze in zip(fensterradien(winkel), fensterversaetze(winkel), strict=True):
                abstand2 = (versaetze**2).sum(axis=1)
                assert abstand2.max() <= r * r
                n = sum(
                    1
                    for dy in range(-r, r + 1)
                    for dx in range(-r, r + 1)
                    if dy * dy + dx * dx <= r * r
                )
                assert len(versaetze) == n

    @pytest.mark.parametrize(("winkel", "erwartet"), [(30.0, 19.47), (45.0, 35.26), (60.0, 54.74)])
    def test_der_diagonale_winkel(self, winkel, erwartet):
        """Codex, Bericht Punkt 2, und von Hand: 30 Grad -> atan(1/2 / Wurzel 2), 45 Grad ->
        atan(1 / Wurzel 2) wie der Filter bisher, 60 Grad -> atan(2 / Wurzel 2)."""
        assert diagonaler_winkel(winkel) == pytest.approx(erwartet, abs=0.01)


# --------------------------------------------------------------------------- #
# Geometrie: Treppen, die durchgehen oder nicht
# --------------------------------------------------------------------------- #


def _treppe(versaetze_xy: list[tuple[int, int]], rand: int = 2):
    """Ein Voxel je Schicht, Schicht k an der Summe der ersten k Versätze (x, y)."""
    pos = np.cumsum([(0, 0), *versaetze_xy], axis=0)
    nz = len(pos)
    nx = int(pos[:, 0].max()) + 2 * rand + 1
    ny = int(pos[:, 1].max()) + 2 * rand + 1
    koerper = np.zeros((nz, ny, nx), bool)
    for k, (x, y) in enumerate(pos):
        koerper[k, y + rand, x + rand] = True
    return Gitter(nx, ny, nz, h_mm=1.0), koerper


class TestTreppen:
    def test_30_grad_axial_die_halbe_steigung_geht(self):
        g, k = _treppe([(1, 0), (0, 0)] * 6)
        assert not unerreichbare_elemente(g, k, 30.0).any()

    def test_30_grad_axial_45_grad_geht_nicht_dauerhaft(self):
        g, k = _treppe([(1, 0)] * 6)
        assert unerreichbare_elemente(g, k, 30.0).any()

    def test_heute_waere_30_grad_nur_senkrecht(self):
        """Vor dem 30.11.2026 wirkte 30 Grad wie 0 Grad; jetzt geht die halbe Steigung."""
        g, k = _treppe([(1, 0), (0, 0)] * 6)
        assert unerreichbare_elemente(g, k, 0.0).any()

    def test_das_ost_nord_gegenbeispiel_scheitert(self):
        """Codex: abwechselnd Ost und Nord, je zwei Schichten Abstand Wurzel 2 = 35,26 Grad."""
        g, k = _treppe([(1, 0), (0, 1)] * 6)
        assert unerreichbare_elemente(g, k, 30.0).any()

    def test_diagonal_mit_19_grad_geht(self):
        """Ost, senkrecht, Nord, senkrecht: Wurzel 2 auf vier Schichten (19,47 Grad)."""
        g, k = _treppe([(1, 0), (0, 0), (0, 1), (0, 0)] * 4)
        assert not unerreichbare_elemente(g, k, 30.0).any()

    def test_60_grad_fuenf_drittel_geht_zwei_je_schicht_nicht(self):
        g, k = _treppe([(2, 0), (2, 0), (1, 0)] * 4)
        assert not unerreichbare_elemente(g, k, 60.0).any()
        g, k = _treppe([(2, 0)] * 9)
        assert unerreichbare_elemente(g, k, 60.0).any()

    def test_bei_45_grad_wie_bisher(self):
        g, k = _treppe([(1, 0)] * 6)
        assert not unerreichbare_elemente(g, k, 45.0).any()
        g, k = _treppe([(1, 0), (0, 1)] * 3)
        assert not unerreichbare_elemente(g, k, 45.0).any()

    def test_eine_luecke_in_der_mitte_traegt_nicht(self):
        """Material zwei Schichten tiefer ersetzt die fehlende Schicht dazwischen nicht."""
        g, k = _treppe([(0, 0)] * 4)
        k[2] = False
        assert unerreichbare_elemente(g, k, 30.0).reshape(k.shape)[3].any()

    def test_das_bett_traegt_die_fenster_darunter(self):
        """Die Fenster, die unter die Bettschicht reichen, entfallen."""
        g, k = _treppe([(1, 0)])
        assert not unerreichbare_elemente(g, k, 30.0).any()


class TestFilterAnTreppen:
    def _gedruckt(self, g, k, winkel):
        z = zonen_aus(g)
        f = Ueberhangfilter(g, z, winkel_grad=winkel)
        return f.gedruckte_dichte(k.ravel().astype(float)[z.aktiv]).reshape(k.shape)

    def test_die_erlaubte_treppe_bleibt_stehen(self):
        g, k = _treppe([(1, 0), (0, 0)] * 5)
        xi = self._gedruckt(g, k, 30.0)
        assert xi[k].min() > 0.95

    def test_die_zu_steile_treppe_verschwindet_oben(self):
        g, k = _treppe([(1, 0)] * 6)
        xi = self._gedruckt(g, k, 30.0)
        assert xi[-1][k[-1]].max() < 0.05

    def test_45_grad_braucht_kein_zweites_fenster(self):
        z_g = Gitter(5, 5, 5, h_mm=1.0)
        f = Ueberhangfilter(z_g, zonen_aus(z_g), winkel_grad=45.0)
        assert len(f.fenster) == 1


# --------------------------------------------------------------------------- #
# Ableitungen
# --------------------------------------------------------------------------- #


def _differenzen(fun, x, h=1e-6):
    num = np.zeros_like(x)
    for k in range(x.size):
        auf, ab = x.copy(), x.copy()
        auf[k] += h
        ab[k] -= h
        num[k] = (fun(auf) - fun(ab)) / (2 * h)
    return num


def _filter_mit_zonen(winkel, form=(6, 4, 5), seed=3, schutz=True):
    nz, ny, nx = form
    g = Gitter(nx, ny, nz, h_mm=1.0)
    rng = np.random.default_rng(seed)
    fest = np.zeros(form, bool)
    leer = np.zeros(form, bool)
    fest[3, 1, 2] = True
    leer[2, 2, 3] = True
    z = zonen_aus(g, fest, leer)
    lastschutz = np.flatnonzero(z.aktiv)[[7, 30]] if schutz else None
    f = Ueberhangfilter(g, z, winkel_grad=winkel, lastschutz=lastschutz)
    return f, z, rng


class TestAbleitungen:
    @pytest.mark.parametrize("winkel", [30.0, 40.0, 60.0, 63.4])
    def test_backward_gegen_differenzenquotient(self, winkel):
        f, z, rng = _filter_mit_zonen(winkel)
        x = rng.uniform(0.2, 0.9, z.n_aktiv)
        w = rng.standard_normal(z.n_aktiv)
        analytisch = f.backward(x, w)
        numerisch = _differenzen(lambda v: float(w @ f.forward(v)), x)
        assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)

    def test_backward_many_gleich_einzeln(self):
        f, z, rng = _filter_mit_zonen(40.0)
        x = rng.uniform(0.1, 0.9, z.n_aktiv)
        ws = [rng.standard_normal(z.n_aktiv) for _ in range(3)]
        viele = f.backward_many(x, ws)
        for w, b in zip(ws, viele, strict=True):
            np.testing.assert_array_equal(b, f.backward(x, w))

    @pytest.mark.parametrize("winkel", [30.0, 60.0])
    def test_stuetzbedarf_gegen_differenzenquotient(self, winkel):
        f, z, rng = _filter_mit_zonen(winkel, schutz=False)
        x = rng.uniform(0.0, 1.0, z.n_aktiv)
        wert, analytisch = f.stuetzbedarf(x)
        assert wert > 0.0
        numerisch = _differenzen(lambda v: f.stuetzbedarf(v)[0], x)
        assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)

    def test_zonenstuetze_gegen_differenzenquotient(self):
        form = (5, 3, 6)
        g = Gitter(form[2], form[1], form[0], h_mm=1.0)
        fest = np.zeros(form, bool)
        fest[4, 1, 1:5] = True  # eine Zone oben, darunter Entwurfsraum
        z = zonen_aus(g, fest)
        f = Ueberhangfilter(g, z, winkel_grad=30.0)
        assert f.zonenstuetze_noetig
        rng = np.random.default_rng(5)
        rho = rng.uniform(0.0, 0.6, z.n_aktiv)
        wert, analytisch = f.zonenstuetze(rho)
        assert wert > 0.0
        numerisch = _differenzen(lambda v: f.zonenstuetze(v)[0], rho)
        assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)


# --------------------------------------------------------------------------- #
# Kennung und Hinweis
# --------------------------------------------------------------------------- #


class TestKennungUndHinweis:
    def test_die_regel_als_text(self):
        from voxwerk.manufacturing.ueberhang import ueberhangregel

        assert ueberhangregel(30.0) == "Schichten 2, Steigung 1/2"
        assert ueberhangregel(45.0) == "Schichten 1, Steigung 1/1"

    @pytest.mark.parametrize(
        ("winkel", "gleich"),
        [
            (0.0, True),
            (45.0, True),
            (grad(2.0), True),
            (63.5, True),  # 2/1, und bis 30.11.2026 der Abstand 2
            (63.4, False),  # jetzt 11/6, bis dahin Wurzel 2
            (grad(math.sqrt(2.0)), False),  # jetzt 7/5, bis dahin Wurzel 2
            (30.0, False),
            (60.0, False),
        ],
    )
    def test_welche_winkel_wie_vorher_rechnen(self, winkel, gleich):
        from voxwerk.manufacturing.ueberhang import regel_wie_vor_dem_30_11

        assert regel_wie_vor_dem_30_11(winkel) is gleich

    def test_der_hinweis_nennt_axial_und_diagonal(self):
        from voxwerk.manufacturing.ueberhang import winkelhinweis

        text = winkelhinweis(30.0)
        # von der Waagerechten (Nutzer, 05.12.2026): intern 30 / 26,6 / 19,5 Grad
        assert "60 Grad" in text and "axial 63.4 Grad" in text
        assert "diagonal 70.5 Grad" in text and "Stützbereich: 2" in text
        assert winkelhinweis(0.0) is None


class TestAlteLaeufe:
    """Konzept (30.11.2026): Gespeicherte Ergebnisse behalten ihre Filterregel; ein Fortsetzen
    oder Neufertigstellen mit anderer Regel wird gemeldet."""

    def test_ein_alter_lauf_bei_30_grad_wird_gemeldet(self):
        from voxwerk.projekt import _alte_ueberhangregel

        jetzt = {"ueberhangregel": "Schichten 2, Steigung 1/2"}
        (meldung,) = _alte_ueberhangregel({}, jetzt, 30.0)
        assert "vor dem 30.11.2026" in meldung and "Steigung 1/2" in meldung

    def test_bei_45_grad_rechnet_er_wie_vorher(self):
        from voxwerk.projekt import _alte_ueberhangregel

        assert _alte_ueberhangregel({}, {"ueberhangregel": "Schichten 1, Steigung 1/1"}, 45.0) == []

    def test_ein_neuer_lauf_traegt_die_regel_selbst(self):
        from voxwerk.projekt import _alte_ueberhangregel

        regel = {"ueberhangregel": "Schichten 2, Steigung 1/2"}
        assert _alte_ueberhangregel(regel, regel, 30.0) == []

    def test_ohne_filter_keine_meldung(self):
        from voxwerk.projekt import _alte_ueberhangregel

        assert _alte_ueberhangregel({}, {}, 30.0) == []
