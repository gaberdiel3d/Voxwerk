# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein Moment als Kräftepaar, exakt für jede Knotenmenge und jede Richtung.

Die frühere Formel f_i = a (m x r_i) mit a = |M| / Summe |r_senkrecht|^2 war nur bei Symmetrie
(oder ebener Knotenmenge) exakt (Fehler bis 13 %, siehe `docs/befunde.md`). Exakt gilt
f_i = w_i (omega x r_i) mit I omega = M und dem Trägheitstensor
I = Summe w_i (|r_i|^2 E - r_i r_i^T), r_i vom Schwerpunkt. Dann ist die Summe der Kräfte null und
Summe w_i r_i x f_i = M, ohne Voraussetzung an die Knotenmenge. Bei symmetrischen Mengen
ergibt es dasselbe wie die alte Formel.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.fem.lasten import kraeftepaar_feld, moment_als_kraeftepaar


def _wolke(n: int = 40, seed: int = 3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.normal(size=(n, 3)) * [4.0, 2.0, 1.0] + [10.0, -3.0, 7.0]


def _moment(x: np.ndarray, f: np.ndarray, gewichte=None) -> np.ndarray:
    w = np.ones(len(x)) if gewichte is None else gewichte
    c = (x * w[:, None]).sum(axis=0) / w.sum()
    return np.cross(x - c, f).sum(axis=0)


class TestExaktFuerJedeMenge:
    @pytest.mark.parametrize("moment", [[100.0, 0.0, 0.0], [0.0, -50.0, 20.0], [13.0, 71.0, -29.0]])
    def test_beliebige_wolke_beliebige_richtung(self, moment):
        x = _wolke()
        f = moment_als_kraeftepaar(x, moment)
        assert np.allclose(f.sum(axis=0), 0.0, atol=1e-10)
        assert np.allclose(_moment(x, f), moment, rtol=1e-12, atol=1e-9)

    def test_der_fall_der_frueher_3_7_prozent_daneben_lag(self):
        """Zylinderwand, einseitig verlängert (Test `test_raeumlich_unsymmetrische_...`)."""
        phi = np.linspace(0, 2 * np.pi, 16, endpoint=False)
        ring0 = np.stack([np.cos(phi), np.sin(phi), np.zeros_like(phi)], axis=1)
        ring2 = ring0 + [0, 0, 2.0]
        x = np.vstack([ring0, ring2[:8]])
        f = moment_als_kraeftepaar(x, [100.0, 0.0, 0.0])
        assert np.allclose(_moment(x, f), [100.0, 0.0, 0.0], atol=1e-9)

    def test_ein_nahezu_reines_y_moment_mit_kleinem_x_anteil(self):
        """Der Fall der Fernkraft: Hebelarm fast in x, Rest klein."""
        x = _wolke(60, seed=9)
        m = [-25.0, 2075.0, 0.0]
        f = moment_als_kraeftepaar(x, m)
        assert np.allclose(_moment(x, f), m, rtol=1e-12, atol=1e-8)


class TestDieAlteFormelBleibtImSymmetrischenFall:
    def test_ring_gibt_dasselbe_wie_vorher(self):
        phi = np.linspace(0, 2 * np.pi, 16, endpoint=False)
        x = np.stack([3 * np.cos(phi), 3 * np.sin(phi), np.zeros_like(phi)], axis=1)
        moment = np.array([0.0, 0.0, 100.0])
        relativ = x - x.mean(axis=0)
        alt = (np.linalg.norm(moment) / np.sum(relativ[:, :2] ** 2)) * np.cross(
            moment / np.linalg.norm(moment), relativ
        )
        assert np.allclose(moment_als_kraeftepaar(x, moment), alt, atol=1e-12)


class TestMitGewichten:
    """Auf Randflächen (Nachweis am Tetraedernetz) gehen Flächengewichte in I ein."""

    def test_gewichtetes_moment_ist_exakt(self):
        x = _wolke()
        w = np.random.default_rng(5).uniform(0.2, 3.0, size=len(x))
        mitte = (x * w[:, None]).sum(axis=0) / w.sum()
        m = np.array([30.0, -80.0, 15.0])
        dichte = kraeftepaar_feld(x, m, gewichte=w, mitte=mitte)  # Kraft je Gewichtseinheit
        f = dichte * w[:, None]
        assert np.allclose(f.sum(axis=0), 0.0, atol=1e-9)
        assert np.allclose(np.cross(x - mitte, f).sum(axis=0), m, rtol=1e-12, atol=1e-9)

    def test_gleiche_gewichte_geben_die_ungewichtete_loesung(self):
        x = _wolke()
        m = [5.0, 6.0, 7.0]
        assert np.allclose(
            kraeftepaar_feld(x, m, gewichte=np.full(len(x), 2.0)) * 2.0,
            moment_als_kraeftepaar(x, m),
        )


class TestGrenzfaelle:
    def test_alle_knoten_auf_der_momentenachse(self):
        auf_achse = np.stack([np.zeros(5), np.zeros(5), np.linspace(0, 4, 5)], axis=1)
        with pytest.raises(ValueError, match="Momentenachse"):
            moment_als_kraeftepaar(auf_achse, [0.0, 0.0, 10.0])

    def test_knoten_auf_einer_geraden_und_moment_quer_dazu_geht(self):
        gerade = np.stack([np.zeros(5), np.zeros(5), np.linspace(0, 4, 5)], axis=1)
        f = moment_als_kraeftepaar(gerade, [10.0, 0.0, 0.0])
        assert np.allclose(_moment(gerade, f), [10.0, 0.0, 0.0], atol=1e-10)

    def test_moment_null_gibt_nullkraefte(self):
        assert not np.any(moment_als_kraeftepaar(_wolke(), [0.0, 0.0, 0.0]))

    def test_ein_einzelner_knoten_wird_gemeldet(self):
        with pytest.raises(ValueError, match="Momentenachse|Ausdehnung"):
            moment_als_kraeftepaar(np.array([[1.0, 2.0, 3.0]]), [1.0, 0.0, 0.0])

    def test_unbrauchbare_gewichte_werden_gemeldet(self):
        x = _wolke(5)
        with pytest.raises(ValueError, match="Gewicht"):
            kraeftepaar_feld(x, [1.0, 0.0, 0.0], gewichte=np.array([1.0, 1.0, -1.0, 1.0, 1.0]))
