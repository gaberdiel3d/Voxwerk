"""Volumenlasten (Fliehkraft, Schwerkraft) hängen von der Dichte ab (13.11.2026).

Vorher wirkte die Last des vollen Entwurfsraums fest, auch auf Knoten, an denen im Entwurf kein
Material mehr steht. Diese Knoten haben nur die Reststeifigkeit E_min; die kleine Kraft erzeugte
dort eine riesige Verschiebung und beherrschte die Nachgiebigkeit (gemessen am Beispiel
`x achse lastarten`: 2,5e4 statt 9 N mm). Jetzt gilt f(rho) = f_fest + V rho mit der Elementlast V
je Element bei Dichte 1. Ableitung: dc/drho_e = -s'(rho_e) u_e^T K_e u_e + 2 V_e^T u.
"""

from __future__ import annotations

import numpy as np
import pytest
import scipy.sparse as sp
from hilfen import volle_volumenlast
from test_festigkeit_sensitivitaet import PROFIL

from strukturoptimierer.core import Gitter, Lastfall
from strukturoptimierer.core.problem import Zonen
from strukturoptimierer.fem.lasten import (
    fliehkraft_elementlasten,
    schwerkraft_elementlasten,
    volumenlast_matrix,
)
from strukturoptimierer.fem.operator import (
    FEOperator,
    nachgiebigkeit_aus_loesungen,
    simp_skalierung,
)
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit
from strukturoptimierer.strength.bedingung import Festigkeitsbedingung
from strukturoptimierer.strength.sensitivitaet import festigkeit_und_ableitung

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
C = steifigkeit(PLA)
RHO = 1.24e-9
E_MIN = 1e-9
P = 3.0


def _aufbau(seed: int = 4):
    g = Gitter(5, 3, 3, h_mm=2.0)
    knoten = g.knotenkoordinaten()
    gesperrt = g.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
    op = FEOperator(g, C, gesperrt)
    materiell = np.ones(g.nel, dtype=bool)
    je_element = fliehkraft_elementlasten(
        knoten,
        g.elementknoten(),
        materiell,
        g.elementvolumen_mm3,
        RHO * 1e6,  # stark überhöht, damit die Last gut messbar ist
        (0.0, 0.0, 0.0),
        (0.0, 1.0, 0.0),
        900.0,
    )
    v = volumenlast_matrix(g.elementknoten(), g.ndof, je_element).tolil()
    v[gesperrt, :] = 0.0
    v = v.tocsr()
    fest = np.zeros(g.ndof)
    spitze = np.flatnonzero(knoten[:, 0] > 5 * 2.0 - 1e-9)
    fest[3 * spitze + 2] = -5.0 / spitze.size
    dichte = np.random.default_rng(seed).uniform(0.3, 1.0, g.nel)
    return g, op, v, fest, dichte


def _knotenlast_von_hand(g: Gitter, je_element: np.ndarray) -> np.ndarray:
    """Die Elementlasten bei Dichte eins auf die Knoten addiert, ohne `volumenlast_matrix`."""
    f = np.zeros((g.nknoten, 3))
    np.add.at(f, g.elementknoten(), je_element)
    return f.ravel()


class TestElementlasten:
    def test_fliehkraft_summiert_sich_zur_knotenlast(self):
        g = Gitter(4, 3, 2, h_mm=1.5)
        maske = np.random.default_rng(1).random(g.nel) > 0.3
        args = (RHO, (1.0, 2.0, 0.5), (0.2, 1.0, 0.3), 700.0)
        je = fliehkraft_elementlasten(
            g.knotenkoordinaten(), g.elementknoten(), maske, g.elementvolumen_mm3, *args
        )
        voll = volle_volumenlast(g.elementknoten(), g.ndof, je)
        assert np.allclose(voll, _knotenlast_von_hand(g, je))

    def test_schwerkraft_summiert_sich_zur_knotenlast(self):
        g = Gitter(4, 3, 2, h_mm=1.5)
        maske = np.random.default_rng(2).random(g.nel) > 0.3
        je = schwerkraft_elementlasten(
            g.elementknoten(), maske, g.elementvolumen_mm3, RHO, (0, 1, -1), 9.80665
        )
        voll = volle_volumenlast(g.elementknoten(), g.ndof, je)
        assert np.allclose(voll, _knotenlast_von_hand(g, je))

    def test_ein_nicht_materielles_element_traegt_nichts(self):
        g = Gitter(3, 2, 2, h_mm=1.0)
        maske = np.ones(g.nel, dtype=bool)
        maske[2] = False
        je = schwerkraft_elementlasten(
            g.elementknoten(), maske, g.elementvolumen_mm3, RHO, (0, 0, -1), 9.80665
        )
        assert not np.any(je[2])


class TestKraftBeiDichte:
    def _lastfall(self):
        g, _, v, fest, _ = _aufbau()
        gesamt = fest + v @ np.ones(g.nel)
        return g, v, fest, Lastfall(1, gesamt, einleitung_N=fest, volumenlast=v)

    def test_bei_dichte_eins_ist_es_die_volle_last(self):
        g, _, _, lf = self._lastfall()
        assert np.allclose(lf.kraft_bei(np.ones(g.nel)), lf.kraft_N)

    def test_bei_dichte_null_bleibt_nur_die_feste_last(self):
        g, _, fest, lf = self._lastfall()
        assert np.allclose(lf.kraft_bei(np.zeros(g.nel)), fest)

    def test_die_last_ist_linear_in_der_dichte(self):
        g, _, _, lf = self._lastfall()
        a = np.random.default_rng(0).random(g.nel)
        b = np.random.default_rng(1).random(g.nel)
        assert np.allclose(
            lf.kraft_bei(a + b) + lf.kraft_bei(0 * a), lf.kraft_bei(a) + lf.kraft_bei(b)
        )

    def test_ohne_volumenlast_gilt_kraft_n_unveraendert(self):
        f = np.arange(6.0) + 1.0
        assert np.array_equal(Lastfall(1, f).kraft_bei(np.zeros(2)), f)

    def test_knoten_ohne_material_tragen_keine_last(self):
        """Der gemessene Fehler: Last auf Knoten, an denen kein Material hängt."""
        g, _, fest, lf = self._lastfall()
        rho = np.ones(g.nel)
        rho[: g.nel // 2] = 0.0
        mit_material = np.zeros(g.nknoten, bool)
        mit_material[g.elementknoten()[rho > 0].ravel()] = True
        f = lf.kraft_bei(rho).reshape(-1, 3)
        assert np.allclose(f[~mit_material], fest.reshape(-1, 3)[~mit_material])

    def test_falsche_laenge_der_dichte_wird_gemeldet(self):
        _, _, _, lf = self._lastfall()
        with pytest.raises(ValueError, match="Dichte"):
            lf.kraft_bei(np.ones(3))

    def test_falsche_form_der_volumenlast_wird_gemeldet(self):
        with pytest.raises(ValueError, match="Volumenlast"):
            Lastfall(1, np.ones(6), volumenlast=sp.csr_matrix(np.ones((3, 2))))


class TestGradientNachgiebigkeit:
    def _c(self, op, v, fest, dichte):
        s = simp_skalierung(dichte, e_min=E_MIN, strafexponent=P)
        f = fest + v @ dichte
        u = op.loese(s, f, verfahren="direkt")
        return float(f @ u), f, u

    def test_gradient_gegen_differenzenquotient(self):
        g, op, v, fest, dichte = _aufbau()
        _, f, u = self._c(op, v, fest, dichte)
        _, genau = nachgiebigkeit_aus_loesungen(
            op, dichte, [f], [u], e_min=E_MIN, strafexponent=P, volumen=[v]
        )
        h = 1e-7
        fd = np.zeros(g.nel)
        for e in range(g.nel):
            plus, minus = dichte.copy(), dichte.copy()
            plus[e] += h
            minus[e] -= h
            fd[e] = (self._c(op, v, fest, plus)[0] - self._c(op, v, fest, minus)[0]) / (2 * h)
        assert np.abs(genau - fd).max() / np.abs(fd).max() < 1e-5

    def test_ohne_den_lastterm_waere_der_gradient_falsch(self):
        """Der Zusatzterm trägt nennenswert bei (sonst prüfte der Test nichts)."""
        _, op, v, fest, dichte = _aufbau()
        _, f, u = self._c(op, v, fest, dichte)
        _, mit = nachgiebigkeit_aus_loesungen(
            op, dichte, [f], [u], e_min=E_MIN, strafexponent=P, volumen=[v]
        )
        _, ohne = nachgiebigkeit_aus_loesungen(op, dichte, [f], [u], e_min=E_MIN, strafexponent=P)
        assert np.abs(mit - ohne).max() > 0.05 * np.abs(mit).max()

    def test_ein_lastfall_ohne_volumenlast_in_der_liste(self):
        g, op, v, fest, dichte = _aufbau()
        _, f, u = self._c(op, v, fest, dichte)
        _, a = nachgiebigkeit_aus_loesungen(
            op, dichte, [f, fest], [u, u], e_min=E_MIN, strafexponent=P, volumen=[v, None]
        )
        assert a.shape == (g.nel,) and np.all(np.isfinite(a))


class TestGradientFestigkeit:
    def _bedingung(self, g):
        zonen = Zonen(
            aktiv=np.ones(g.nel, bool), fest=np.zeros(g.nel, bool), leer=np.zeros(g.nel, bool)
        )
        return Festigkeitsbedingung(zonen=zonen, ausgenommen=np.zeros(g.nel, bool), profil=PROFIL)

    def _wert(self, op, bed, v, fest, dichte, **mehr):
        return festigkeit_und_ableitung(
            op,
            dichte,
            [fest + v @ dichte],
            [bed],
            e_min=E_MIN,
            strafexponent=P,
            nachfuehren=False,
            verfahren="direkt",
            **mehr,
        )

    def test_gradient_gegen_differenzenquotient(self):
        g, op, v, fest, dichte = _aufbau()
        bed = self._bedingung(g)
        werte, ab = self._wert(op, bed, v, fest, dichte, volumen=[v])
        h = 1e-7
        fd = np.zeros(g.nel)
        for e in range(g.nel):
            plus, minus = dichte.copy(), dichte.copy()
            plus[e] += h
            minus[e] -= h
            fd[e] = (
                self._wert(op, bed, v, fest, plus)[0][0].wert
                - self._wert(op, bed, v, fest, minus)[0][0].wert
            ) / (2 * h)
        assert np.abs(ab[0] - fd).max() / np.abs(fd).max() < 1e-5
        assert werte[0].wert > 0.0


class TestDurchDieGanzeKette:
    """Die Ableitung nach den Entwurfsvariablen x, mit Filter und Projektion, gegen Differenzen."""

    def _funktionale(self):
        from strukturoptimierer.design import (
            Dichtefilter,
            Entwurfskette,
            HeavisideProjektion,
            Zonenmaske,
        )
        from strukturoptimierer.optimize import Funktionale

        g, op, v, fest, _ = _aufbau()
        zonen = Zonen(
            aktiv=np.ones(g.nel, bool), fest=np.zeros(g.nel, bool), leer=np.zeros(g.nel, bool)
        )
        kette = Entwurfskette(
            Dichtefilter(g, zonen, r_xy_mm=3.0), HeavisideProjektion(beta=2.0), Zonenmaske(zonen)
        )
        lastfall = Lastfall(1, fest + v @ np.ones(g.nel), einleitung_N=fest, volumenlast=v)
        return g, Funktionale(zonen, kette, op, [lastfall], verfahren="direkt")

    def test_gradient_der_nachgiebigkeit_gegen_differenzenquotient(self):
        g, f = self._funktionale()
        x = np.random.default_rng(8).uniform(0.3, 0.9, g.nel)
        genau = f.auswerten(x, strafexponent=3.0).d_nachgiebigkeit
        h = 1e-6
        fd = np.zeros(g.nel)
        for e in range(g.nel):
            plus, minus = x.copy(), x.copy()
            plus[e] += h
            minus[e] -= h
            fd[e] = (
                f.auswerten(plus, strafexponent=3.0).nachgiebigkeit
                - f.auswerten(minus, strafexponent=3.0).nachgiebigkeit
            ) / (2 * h)
        assert np.abs(genau - fd).max() / np.abs(fd).max() < 1e-5
