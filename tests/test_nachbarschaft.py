# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Kantennachbarschaft eines Dreiecksnetzes.

**Der Anlass ist eine Messung.** Eine Flächensuche am Testteil kostete
1,25 s, und davon gingen **874 ms** allein in den Aufbau der
Nachbarschaft -- bei jedem Klick neu, mit einer Python-Schleife über
eine halbe Million Kanten. Der Nutzer meldete das als "hoprig", und
eine Hervorhebung beim Hovern war damit gar nicht zu machen.

Geprüft wird hier die **Gleichheit zur alten Fassung**: Dasselbe Netz
muss dieselben Nachbarn ergeben. Eine schnellere Rechnung, die etwas
anderes ausrechnet, ist keine Optimierung.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.ui.flaechen import Kantennachbarn, _kantennachbarn


def langsam(dreiecke: np.ndarray) -> dict[int, set[int]]:
    """Die Nachbarschaft, einfach hingeschrieben.

    Der Prüfstein: über alle Paare, ohne Kniff. Für kleine Netze
    langsam genug und offensichtlich richtig.
    """
    kanten: dict[tuple[int, int], list[int]] = {}
    for i, (a, b, c) in enumerate(dreiecke):
        for x, y in ((a, b), (b, c), (c, a)):
            kanten.setdefault((min(x, y), max(x, y)), []).append(i)
    nachbarn: dict[int, set[int]] = {}
    for teilt in kanten.values():
        for i in teilt:
            for j in teilt:
                if i != j:
                    nachbarn.setdefault(i, set()).add(j)
    return nachbarn


def als_mengen(n: Kantennachbarn, anzahl: int) -> dict[int, set[int]]:
    return {i: set(n.von(i).tolist()) for i in range(anzahl) if n.von(i).size}


class TestGegenDieEinfacheRechnung:
    def test_ein_quadrat_aus_zwei_dreiecken(self):
        dreiecke = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
        assert als_mengen(_kantennachbarn(dreiecke), 2) == langsam(dreiecke)

    def test_ein_wuerfelnetz(self):
        trimesh = pytest.importorskip("trimesh")
        netz = trimesh.creation.box(extents=(2.0, 3.0, 4.0))
        dreiecke = np.asarray(netz.faces, dtype=np.int64)
        assert als_mengen(_kantennachbarn(dreiecke), len(dreiecke)) == langsam(dreiecke)

    def test_eine_kugel(self):
        """Viele Dreiecke, jedes mit drei Nachbarn."""
        trimesh = pytest.importorskip("trimesh")
        netz = trimesh.creation.icosphere(subdivisions=2)
        dreiecke = np.asarray(netz.faces, dtype=np.int64)
        gefunden = als_mengen(_kantennachbarn(dreiecke), len(dreiecke))
        assert gefunden == langsam(dreiecke)
        assert all(len(v) == 3 for v in gefunden.values())

    def test_zufaellige_netze(self):
        """Nicht nur geschlossene Körper: auch Flicken mit freien Kanten."""
        zufall = np.random.default_rng(7)
        for _ in range(20):
            punkte = zufall.integers(0, 8, size=(12, 3))
            dreiecke = np.array([p for p in punkte if len(set(p.tolist())) == 3], dtype=np.int64)
            if not len(dreiecke):
                continue
            assert als_mengen(_kantennachbarn(dreiecke), len(dreiecke)) == langsam(dreiecke)


class TestDieForm:
    def test_ein_einzelnes_dreieck_hat_keine_nachbarn(self):
        n = _kantennachbarn(np.array([[0, 1, 2]], dtype=np.int64))
        assert n.von(0).size == 0

    def test_ein_leeres_netz_geht_auch(self):
        n = _kantennachbarn(np.zeros((0, 3), dtype=np.int64))
        assert n.start.shape == (1,)

    def test_die_nachbarn_kommen_als_feld(self):
        """`_wachse` rechnet damit vektorisiert weiter."""
        dreiecke = np.array([[0, 1, 2], [0, 2, 3]], dtype=np.int64)
        nachbarn = _kantennachbarn(dreiecke).von(0)
        assert isinstance(nachbarn, np.ndarray)
        assert nachbarn.tolist() == [1]

    def test_eine_kante_von_drei_dreiecken_zaehlt_alle_paare(self):
        """Nicht mannigfaltig, kommt in echten STL vor."""
        dreiecke = np.array([[0, 1, 2], [0, 1, 3], [0, 1, 4]], dtype=np.int64)
        gefunden = als_mengen(_kantennachbarn(dreiecke), 3)
        assert gefunden == langsam(dreiecke)


class TestDerAufbauIstSchnellGenug:
    def test_ein_grosses_netz_in_unter_einer_zehntelsekunde(self):
        """Gemessen vorher: 874 ms am Testteil mit 330.000 Dreiecken.

        Hier ein Zehntel davon, und die Schranke ist großzügig -- es geht
        um die Größenordnung, nicht um die Stelle hinter dem Komma.
        """
        import time

        trimesh = pytest.importorskip("trimesh")
        netz = trimesh.creation.icosphere(subdivisions=6)
        dreiecke = np.asarray(netz.faces, dtype=np.int64)
        assert len(dreiecke) > 30_000

        beginn = time.perf_counter()
        _kantennachbarn(dreiecke)
        assert time.perf_counter() - beginn < 0.1
