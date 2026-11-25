# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wenige lose Lastknoten blockieren b1n nicht mehr; ihre Last wandert auf die übrigen (25.11.2026).

Gemessen am Wandwinkel2-Lauf (1,2 mm, 150 Iterationen): b1n schaltete in 100 Prüfungen nie ein,
weil im erodierten Entwurf 22 von 4.040 Lastknoten (0,54 %) an einer Kante der Kraftfläche an
keinem Material hingen. Das System war lösbar (die Auswertung gelang), die Prüfung war zu streng.
Der Kopfhalter-Fall (595 belastete Knoten ohne Anschluss) bleibt ein Abbruchgrund.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter
from voxwerk.optimize import Konstanten
from voxwerk.optimize.robust import (
    entlaste_lose_knoten,
    lastweg_ausreichend,
    lose_lastknoten,
)

SCHWELLE = 0.5


def _gitter() -> Gitter:
    return Gitter(8, 5, 4, h_mm=1.0)


def _lager(g: Gitter) -> np.ndarray:
    knoten = g.knotenkoordinaten()
    return g.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))


def _last(g: Gitter) -> np.ndarray:
    knoten = g.knotenkoordinaten()
    k = np.zeros(g.ndof)
    k[np.flatnonzero(knoten[:, 0] > g.nelx * g.h_mm - 1e-9) * 3 + 1] = -1.0
    return k


def _feld(g: Gitter) -> np.ndarray:
    return np.ones((g.nelz, g.nely, g.nelx))


def _mit_loser_kante() -> tuple[Gitter, np.ndarray]:
    """Voller Block, aber an der Kante y = 0, x = 8 fehlt das Material (eine Knotenreihe lose)."""
    g = _gitter()
    d = _feld(g)
    d[:, 0, 7] = 0.0
    return g, d


class TestLoseLastknoten:
    def test_ein_voller_block_hat_keine(self):
        g = _gitter()
        lose, belastet = lose_lastknoten(_feld(g).ravel(), g, _lager(g), [_last(g)], SCHWELLE)
        assert lose.size == 0
        assert belastet == 30

    def test_eine_fehlende_kante_macht_eine_knotenreihe_lose(self):
        g, d = _mit_loser_kante()
        lose, belastet = lose_lastknoten(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE)
        # Die Knotenreihe (x = 8, y = 0, z = 0..4) hat kein Material mehr an sich: 5 von 30
        assert lose.size == 5
        assert belastet == 30

    def test_eine_getrennte_scheibe_macht_alle_lose(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3:5] = 0.0
        lose, belastet = lose_lastknoten(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE)
        assert lose.size == belastet == 30

    def test_ohne_last_gibt_es_nichts(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3:5] = 0.0
        lose, belastet = lose_lastknoten(d.ravel(), g, _lager(g), [np.zeros(g.ndof)], SCHWELLE)
        assert lose.size == 0 and belastet == 0


class TestEntlasten:
    def test_die_resultierende_bleibt_und_die_losen_knoten_tragen_nichts(self):
        g = _gitter()
        last = _last(g)
        knoten = np.flatnonzero(last != 0.0) // 3
        lose = knoten[:4]
        neu = entlaste_lose_knoten([last], lose)[0]
        assert np.all(neu[lose * 3 + 1] == 0.0)
        assert neu[1::3].sum() == pytest.approx(last[1::3].sum(), rel=1e-12)
        assert np.count_nonzero(neu) == np.count_nonzero(last) - 4

    def test_ohne_lose_knoten_kommt_dasselbe_zurueck(self):
        g = _gitter()
        last = _last(g)
        neu = entlaste_lose_knoten([last], np.array([], dtype=np.int64))[0]
        assert np.array_equal(neu, last)

    def test_das_original_wird_nicht_veraendert(self):
        g = _gitter()
        last = _last(g)
        vorher = last.copy()
        entlaste_lose_knoten([last], (np.flatnonzero(last != 0.0) // 3)[:3])
        assert np.array_equal(last, vorher)

    def test_eine_komponente_ohne_nettolast_wird_nicht_skaliert(self):
        """Ein reines Moment (Summe null) lässt sich nicht nachskalieren."""
        g = _gitter()
        knoten = np.flatnonzero(_last(g) != 0.0) // 3
        k = np.zeros(g.ndof)
        k[knoten[:2] * 3 + 2] = [1.0, -1.0]
        neu = entlaste_lose_knoten([k], knoten[:1])[0]
        assert neu[knoten[0] * 3 + 2] == 0.0
        assert neu[knoten[1] * 3 + 2] == -1.0

    def test_alle_knoten_lose_wird_abgelehnt(self):
        g = _gitter()
        last = _last(g)
        alle = np.flatnonzero(last != 0.0) // 3
        with pytest.raises(ValueError, match="ganz"):
            entlaste_lose_knoten([last], alle)


class TestAusreichend:
    def test_ein_voller_block_genuegt(self):
        g = _gitter()
        assert lastweg_ausreichend(_feld(g).ravel(), g, _lager(g), [_last(g)], SCHWELLE, 0.02)

    def test_eine_getrennte_scheibe_genuegt_nicht(self):
        g = _gitter()
        d = _feld(g)
        d[:, :, 3:5] = 0.0
        assert not lastweg_ausreichend(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE, 0.02)

    def test_wenige_lose_knoten_genuegen_viele_nicht(self):
        # 40 x 40 x 1 Gitter: die Last auf der rechten Fläche hat 82 Knoten
        g = Gitter(40, 40, 1, h_mm=1.0)
        knoten = g.knotenkoordinaten()
        lager = g.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))
        last = np.zeros(g.ndof)
        last[np.flatnonzero(knoten[:, 0] > 40.0 - 1e-9) * 3 + 1] = -1.0
        d = np.ones((1, 40, 40))
        d[0, 0, 39] = 0.0  # ein Element am Eck fehlt: 2 von 82 Knoten (je eine Ebene) lose
        assert lastweg_ausreichend(d.ravel(), g, lager, [last], SCHWELLE, 0.05)
        assert not lastweg_ausreichend(d.ravel(), g, lager, [last], SCHWELLE, 0.02)
        d[0, 0:20, 39] = 0.0  # die halbe Kante weg: 40 von 82
        assert not lastweg_ausreichend(d.ravel(), g, lager, [last], SCHWELLE, 0.05)

    def test_anteil_null_ist_die_strenge_alte_regel(self):
        g, d = _mit_loser_kante()
        lose, _ = lose_lastknoten(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE)
        assert lose.size == 5
        assert not lastweg_ausreichend(d.ravel(), g, _lager(g), [_last(g)], SCHWELLE, 0.0)


class TestKonstante:
    def test_voreinstellung_zwei_prozent(self):
        assert Konstanten().umschalt_lose_anteil == 0.02

    @pytest.mark.parametrize("wert", [-0.1, 1.0, 1.5, float("nan")])
    def test_unsinnige_werte_werden_abgelehnt(self, wert):
        with pytest.raises(ValueError, match="loser"):
            Konstanten(umschalt_lose_anteil=wert)
