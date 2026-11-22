# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Neuverteilung von Knotenlasten ohne Materialanbindung (21.11.2026).

Greift eine Knotenlast an einem Knoten an, an dem kein Material hängt, wird sie auf tragende
Materialknoten in der Nähe umgelegt. Gesamtkraft und Gesamtmoment bleiben **exakt** erhalten;
geht das nicht (kein Material in Reichweite, Lastbild nicht darstellbar), bleibt es beim Fehler.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_zusammenhang import _aufgabe, _feld, _gitter  # noqa: E402

from voxwerk.core import Lastfall
from voxwerk.strength.pruefung import pruefe_festigkeit
from voxwerk.strength.spannungsbild import spannungsbild
from voxwerk.strength.zusammenhang import (
    LastknotenOhneMaterial,
    tragende_elemente,
    verteile_unangebundene_lasten,
)


def _summen(gitter, kraft: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    f = kraft.reshape(-1, 3)
    return f.sum(axis=0), np.cross(gitter.knotenkoordinaten(), f).sum(axis=0)


def _aufgabe_mit_last(punkte: dict[tuple[int, int, int], tuple[float, float, float]]):
    g = _gitter()
    aufgabe = _aufgabe(np.ones(g.nel, dtype=bool), last_x=5.0)
    kraft = np.zeros(g.ndof)
    for (i, j, k), vektor in punkte.items():
        kraft[3 * g.knotennummer(i, j, k) : 3 * g.knotennummer(i, j, k) + 3] = vektor
    return g, replace(aufgabe, lastfaelle=(Lastfall(1, kraft),))


def _block(g):
    return _feld(g, lambda x, y, z: x <= 5)


def _verteile(g, aufgabe):
    materiell = _block(g)
    tragend = tragende_elemente(g, materiell, aufgabe.gestuetzte_dofs)
    return verteile_unangebundene_lasten(aufgabe, materiell, tragend)


class TestErhaltung:
    def test_einzelkraft_behaelt_kraft_und_moment(self):
        g, aufgabe = _aufgabe_mit_last({(8, 3, 2): (0.0, 0.5, -4.0)})
        neu, anzahl = _verteile(g, aufgabe)
        vorher = _summen(g, aufgabe.lastfaelle[0].kraft_N)
        nachher = _summen(g, neu.lastfaelle[0].kraft_N)
        assert anzahl == (1,)
        np.testing.assert_allclose(nachher[0], vorher[0], atol=1e-12)
        np.testing.assert_allclose(nachher[1], vorher[1], atol=1e-10)

    def test_kraeftepaar_behaelt_das_moment(self):
        g, aufgabe = _aufgabe_mit_last({(8, 3, 2): (0, 0, 1.0), (9, 3, 2): (0, 0, -1.0)})
        neu, _ = _verteile(g, aufgabe)
        nachher = _summen(g, neu.lastfaelle[0].kraft_N)
        np.testing.assert_allclose(nachher[0], 0.0, atol=1e-12)
        np.testing.assert_allclose(nachher[1], [0.0, 1.0, 0.0], atol=1e-10)

    def test_nach_der_verteilung_greift_alles_am_material_an(self):
        g, aufgabe = _aufgabe_mit_last({(8, 3, 2): (0.0, 0.0, -4.0)})
        neu, _ = _verteile(g, aufgabe)
        belastet = np.any(neu.lastfaelle[0].kraft_N.reshape(-1, 3) != 0.0, axis=1)
        assert np.all(g.materielle_knoten(_block(g))[belastet])

    def test_angebundene_lasten_bleiben_unveraendert(self):
        g, aufgabe = _aufgabe_mit_last({(4, 3, 2): (0.0, 0.0, -4.0), (8, 3, 2): (0, 0, -1.0)})
        neu, _ = _verteile(g, aufgabe)
        knoten = g.knotennummer(4, 3, 2)
        assert neu.lastfaelle[0].kraft_N[3 * knoten + 2] == -4.0

    def test_ohne_fehlende_anbindung_bleibt_die_aufgabe_gleich(self):
        g, aufgabe = _aufgabe_mit_last({(4, 3, 2): (0.0, 0.0, -4.0)})
        neu, anzahl = _verteile(g, aufgabe)
        assert neu is aufgabe
        assert anzahl == (0,)

    def test_die_einleitung_wird_mit_verteilt(self):
        g, aufgabe = _aufgabe_mit_last({(8, 3, 2): (0.0, 0.0, -4.0)})
        kraft = aufgabe.lastfaelle[0].kraft_N
        statisch = Lastfall(1, kraft, einleitung_N=kraft)
        neu, _ = _verteile(g, replace(aufgabe, lastfaelle=(statisch,)))
        np.testing.assert_array_equal(neu.lastfaelle[0].einleitung_N, neu.lastfaelle[0].kraft_N)


class TestLager:
    def test_gestuetzte_freiheitsgrade_bekommen_keine_kraft(self):
        """Lager direkt am Block: Die Umlegung darf nichts in gesperrte Richtungen legen."""
        g, aufgabe = _aufgabe_mit_last({(8, 3, 2): (0.0, 0.0, -4.0)})
        knoten = g.knotenkoordinaten()
        nah = np.flatnonzero((np.abs(knoten[:, 0] - 6.0) < 1e-9) & (knoten[:, 1] < 3.5))
        aufgabe = replace(
            aufgabe, gesperrte_dofs=np.unique(np.concatenate([aufgabe.gesperrte_dofs, 3 * nah + 2]))
        )
        neu, _ = _verteile(g, aufgabe)
        assert not np.any(neu.lastfaelle[0].kraft_N[aufgabe.gesperrte_dofs])


class TestGrenzen:
    def test_ohne_material_in_reichweite_bleibt_der_fehler(self):
        g, aufgabe = _aufgabe_mit_last({(13, 3, 2): (0.0, 0.0, -4.0)})
        with pytest.raises(LastknotenOhneMaterial, match="Lastfall 1.*1 von 1 Lastknoten"):
            _verteile(g, aufgabe)

    def test_lose_teile_bleiben_ausserhalb_der_verteilung(self):
        """Ziel der Umlegung sind nur tragende Knoten, nie die eines losen Teils."""
        g, aufgabe = _aufgabe_mit_last({(8, 3, 2): (0.0, 0.0, -4.0)})
        blase = _feld(g, lambda x, y, z: (x == 8) & (y == 3) & (z == 2))
        materiell = _block(g) | blase
        tragend = tragende_elemente(g, materiell, aufgabe.gestuetzte_dofs)
        neu, _ = verteile_unangebundene_lasten(aufgabe, _block(g), tragend & _block(g))
        belastet = np.any(neu.lastfaelle[0].kraft_N.reshape(-1, 3) != 0.0, axis=1)
        assert not np.any(belastet & g.materielle_knoten(blase) & ~g.materielle_knoten(_block(g)))


class TestInDerPruefung:
    def test_pruefung_rechnet_und_meldet_die_umverteilung(self):
        g, aufgabe = _aufgabe_mit_last({(12, 3, 2): (0.0, 0.0, -4.0)})
        dichte = _feld(g, lambda x, y, z: x <= 9).astype(float)
        ergebnis = pruefe_festigkeit(aufgabe, dichte)
        assert ergebnis.umverteilte_lastknoten == 1
        assert ergebnis.nachgiebigkeit > 0.0

    def test_spannungsbild_rechnet(self):
        g, aufgabe = _aufgabe_mit_last({(12, 3, 2): (0.0, 0.0, -4.0)})
        bild = spannungsbild(aufgabe, _feld(g, lambda x, y, z: x <= 9).astype(float))
        assert bild.optimiert.max() > 0.0
