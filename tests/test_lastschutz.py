# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schutz der Lasteinleitung im Ueberhangfilter.

Befund (04.11.2026): Beim Beispielbauteil setzt der Ueberhangfilter bei
h = 1,5 und 1,75 mm die unterste Elementzeile ueber einem Hohlraum neben den
Lastknoten auf den Filterrest 0,004975. Die Last wird dann ueber Elemente mit
Steifigkeit rund 1e-7 eingeleitet; c des Volldesigns 2.732 statt rund 5,3.

Entscheidung des Nutzers (06.11.2026): Die aktiven Elemente an den Lastknoten
werden vom Filter ausgenommen. Am Stufenausgang gilt dort `xi_aus = rho_ein`;
alle anderen Elemente werden gefiltert wie ohne Schutz und sehen als Stuetze
die gefilterte Dichte der geschuetzten Elemente, wie bisher.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil
from voxwerk.optimize.lauf import (
    baue_entwurfskette,
    lastknoten_ohne_tragendes_material,
    lastschutz_der_aufgabe,
)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def _zonen(g: Gitter, fest: np.ndarray | None = None, leer: np.ndarray | None = None) -> Zonen:
    f = np.zeros(g.nel, dtype=bool) if fest is None else fest.ravel().astype(bool)
    e = np.zeros(g.nel, dtype=bool) if leer is None else leer.ravel().astype(bool)
    return Zonen(aktiv=~(f | e), fest=f, leer=e)


def _nummer(g: Gitter, z: int, y: int, x: int) -> int:
    return int(np.ravel_multi_index((z, y, x), (g.nelz, g.nely, g.nelx)))


def _differenzenquotient(f: Ueberhangfilter, x: np.ndarray, w: np.ndarray) -> np.ndarray:
    h = 1e-6
    numerisch = np.zeros_like(x)
    for k in range(x.size):
        auf, ab = x.copy(), x.copy()
        auf[k] += h
        ab[k] -= h
        numerisch[k] = float(w @ (f.forward(auf) - f.forward(ab))) / (2 * h)
    return numerisch


def _relativer_fehler(analytisch: np.ndarray, numerisch: np.ndarray) -> float:
    return float(np.abs(analytisch - numerisch).max() / np.abs(numerisch).max())


# --------------------------------------------------------------------------- #
# Die Stufe
# --------------------------------------------------------------------------- #


class TestStufe:
    def _schwebend(self):
        """Ein schwebendes Element ueber einem Hohlraum, darueber eine Saeule."""
        g = Gitter(5, 5, 5, h_mm=1.0)
        z = _zonen(g)
        feld = np.zeros((g.nelz, g.nely, g.nelx))
        feld[3:, 2, 2] = 0.9  # schwebt, darunter nichts
        feld[:, 0, 0] = 1.0  # eine stehende Saeule daneben
        return g, z, feld.ravel()[z.aktiv], _nummer(g, 3, 2, 2)

    def test_geschuetztes_element_reicht_den_eingang_durch(self):
        g, z, x, e = self._schwebend()
        ohne = Ueberhangfilter(g, z)
        mit = Ueberhangfilter(g, z, lastschutz=np.array([e]))
        aktiv_index = int(np.flatnonzero(np.flatnonzero(z.aktiv) == e)[0])

        assert ohne.forward(x)[aktiv_index] < 0.01, "ohne Schutz muss es wegfallen"
        assert mit.forward(x)[aktiv_index] == x[aktiv_index]

    def test_die_uebrigen_elemente_bleiben_wie_ohne_schutz(self):
        """Auch das Element darueber: Es sieht die gefilterte Dichte als Stuetze."""
        g, z, x, e = self._schwebend()
        ohne = Ueberhangfilter(g, z).gedruckte_dichte(x)
        mit = Ueberhangfilter(g, z, lastschutz=np.array([e])).gedruckte_dichte(x)
        andere = np.ones(g.nel, dtype=bool)
        andere[e] = False
        assert np.array_equal(mit[andere], ohne[andere])
        assert mit[_nummer(g, 4, 2, 2)] < 0.01

    @pytest.mark.parametrize("bruecke", [0.0, 3.0])
    def test_leere_menge_ist_bitgleich(self, bruecke):
        rng = np.random.default_rng(31)
        g = Gitter(6, 5, 4, h_mm=1.0)
        fest = rng.random(g.nel) < 0.1
        leer = ~fest & (rng.random(g.nel) < 0.1)
        z = _zonen(g, fest, leer)
        x = rng.uniform(0.1, 0.9, z.n_aktiv)
        gs = [rng.standard_normal(z.n_aktiv) for _ in range(2)]

        vorher = Ueberhangfilter(g, z, bruecken_laenge_mm=bruecke)
        for schutz in (None, np.array([], dtype=np.int64)):
            neu = Ueberhangfilter(g, z, bruecken_laenge_mm=bruecke, lastschutz=schutz)
            assert np.array_equal(neu.forward(x), vorher.forward(x))
            assert np.array_equal(neu.gedruckte_dichte(x), vorher.gedruckte_dichte(x))
            for a, b in zip(neu.backward_many(x, gs), vorher.backward_many(x, gs), strict=True):
                assert np.array_equal(a, b)

    def test_nicht_aktive_elemente_werden_abgelehnt(self):
        g = Gitter(4, 4, 4, h_mm=1.0)
        fest = np.zeros(g.nel, dtype=bool)
        fest[5] = True
        z = _zonen(g, fest=fest)
        with pytest.raises(ValueError, match="aktiv"):
            Ueberhangfilter(g, z, lastschutz=np.array([5]))

    @pytest.mark.parametrize("falsch", [[-1], [64], [1.5]])
    def test_unsinnige_nummern_werden_abgelehnt(self, falsch):
        g = Gitter(4, 4, 4, h_mm=1.0)
        with pytest.raises(ValueError, match="Lasteinleitung"):
            Ueberhangfilter(g, _zonen(g), lastschutz=np.array(falsch))


class TestGradient:
    """Pflichttest: jede Stufe hat einen Gradiententest -- hier mit Schutz."""

    def _aufbau(self, bruecke: float):
        rng = np.random.default_rng(41)
        g = Gitter(5, 4, 4, h_mm=1.0)
        fest = np.zeros((g.nelz, g.nely, g.nelx), dtype=bool)
        leer = np.zeros_like(fest)
        fest[1, 0, 0] = True
        leer[0:2, 1:3, 2:4] = True  # Hohlraum, darueber geschuetzte Elemente
        z = _zonen(g, fest, leer)
        schutz = np.array(
            [_nummer(g, 2, 1, 2), _nummer(g, 2, 2, 3), _nummer(g, 3, 3, 4), _nummer(g, 0, 0, 1)]
        )
        f = Ueberhangfilter(g, z, bruecken_laenge_mm=bruecke, lastschutz=schutz)
        x = rng.uniform(0.2, 0.8, z.n_aktiv)
        return rng, z, f, x

    @pytest.mark.parametrize("bruecke", [0.0, 3.0])
    def test_backward_gegen_differenzenquotient(self, bruecke):
        rng, z, f, x = self._aufbau(bruecke)
        w = rng.standard_normal(z.n_aktiv)
        analytisch = f.backward(x, w)
        numerisch = _differenzenquotient(f, x, w)
        assert _relativer_fehler(analytisch, numerisch) < 1e-6
        assert analytisch == pytest.approx(numerisch, rel=1e-5, abs=1e-8)

    @pytest.mark.parametrize("bruecke", [0.0, 3.0])
    def test_backward_many_gegen_differenzenquotient(self, bruecke):
        rng, z, f, x = self._aufbau(bruecke)
        ws = [rng.standard_normal(z.n_aktiv) for _ in range(3)]
        f.forward(x)
        zusammen = f.backward_many(x, ws)
        for w, analytisch in zip(ws, zusammen, strict=True):
            assert np.array_equal(analytisch, f.backward(x, w))
            numerisch = _differenzenquotient(f, x, w)
            assert _relativer_fehler(analytisch, numerisch) < 1e-6


# --------------------------------------------------------------------------- #
# Die Kette zur Aufgabe
# --------------------------------------------------------------------------- #


def _aufgabe_mit_hohlraum() -> Aufgabe:
    """Kragarm 6 x 3 x 5; rechts unten ein Hohlraum, die Last an seiner Decke.

    Die Elemente der Schicht 2 mit x = 4 und 5 haben unter sich nur Leere; bei
    45 Grad stuetzt sie nichts, und der Filter laesst den Rest 0,005 stehen.
    Die Lastknoten an der Hohlraumdecke haengen nur an ihnen.
    """
    g = Gitter(6, 3, 5, h_mm=1.0)
    leer = np.zeros((g.nelz, g.nely, g.nelx), dtype=bool)
    leer[0:2, :, 3:] = True
    fest = np.zeros_like(leer)
    fest[4, :, 0] = True
    zonen = _zonen(g, fest, leer)
    knoten = g.knotenkoordinaten()
    angriff = np.flatnonzero(
        (np.abs(knoten[:, 2] - 2.0) < 1e-9) & (knoten[:, 0] > 4.5) & (knoten[:, 0] < 6.5)
    )
    kraft = np.zeros(g.ndof)
    kraft[angriff * 3 + 2] = -10.0 / angriff.size
    return Aufgabe(
        gitter=g,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=zonen,
        gesperrte_dofs=g.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=1.5,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


class TestKette:
    def test_die_menge_kommt_aus_den_lastfaellen(self):
        a = _aufgabe_mit_hohlraum()
        g = a.gitter
        lastknoten = set()
        for fall in a.lastfaelle:
            lastknoten |= {int(k) for k in np.flatnonzero(fall.kraft_N) // 3}
        erwartet = [
            e
            for e, knoten in enumerate(g.elementknoten())
            if a.zonen.aktiv[e] and lastknoten & {int(k) for k in knoten}
        ]
        assert erwartet, "die Aufgabe muss geschuetzte Elemente haben"
        assert lastschutz_der_aufgabe(a).tolist() == erwartet

        filter_ = baue_entwurfskette(a).stufen[2]
        assert isinstance(filter_, Ueberhangfilter)
        assert filter_.lastschutz.tolist() == erwartet

    def test_mehrere_lastfaelle_werden_vereinigt(self):
        a = _aufgabe_mit_hohlraum()
        zweite = np.zeros(a.gitter.ndof)
        zweite[3 * a.gitter.nknoten - 1] = 1.0  # letzter Knoten, oben rechts hinten
        b = Aufgabe(
            gitter=a.gitter,
            material=a.material,
            zonen=a.zonen,
            gesperrte_dofs=a.gesperrte_dofs,
            lastfaelle=(a.lastfaelle[0], Lastfall(2, zweite)),
            drucker=a.drucker,
            ziel=a.ziel,
        )
        letztes = a.gitter.nel - 1
        assert letztes not in lastschutz_der_aufgabe(a)
        assert letztes in lastschutz_der_aufgabe(b)
        assert set(lastschutz_der_aufgabe(a)) < set(lastschutz_der_aufgabe(b))

    def test_ohne_schutz_gab_es_einen_treffer_mit_schutz_keinen(self):
        from voxwerk.design import Entwurfskette

        a = _aufgabe_mit_hohlraum()
        kette = baue_entwurfskette(a)
        s = kette.stufen
        ungeschuetzt = Entwurfskette(
            s[0],
            s[1],
            Ueberhangfilter(a.gitter, a.zonen, winkel_grad=45.0),
            s[3],
        )
        assert lastknoten_ohne_tragendes_material(a, ungeschuetzt), (
            "ohne Schutz muss die Aufgabe den Treffer zeigen, sonst prueft der Test nichts"
        )
        assert lastknoten_ohne_tragendes_material(a, kette) == {}
