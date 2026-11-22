# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Dünne Stellen in geschützten Zonen: getrennt ausweisen, nicht als Mangel zählen.

Eine geschützte Zone (Lagerring, Lasthülse) ist vom Nutzer so gewählt, nicht vom
Optimierer geformt. Eine dünne Stelle darin ist keine Beanstandung des Ergebnisses,
soll aber im Bericht stehen.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")
pytest.importorskip("shapely")

from voxwerk.manufacturing.mindestdurchmesser import (  # noqa: E402
    finde_duenne_stellen,
)

SCHICHT = 0.2


def _streifen() -> trimesh.Trimesh:
    """Zwei getrennte Streifen 20 x 1 x 6 mm (x = 0..20 und 60..80): bei d_min = 3 mm zu dünn."""
    a = trimesh.creation.box(extents=(20.0, 1.0, 6.0))
    a.apply_translation([10.0, 0.5, 3.0])
    b = trimesh.creation.box(extents=(20.0, 1.0, 6.0))
    b.apply_translation([70.0, 0.5, 3.0])
    return trimesh.util.concatenate([a, b])


def _alles(punkte: np.ndarray) -> np.ndarray:
    return np.ones(len(punkte), dtype=bool)


def _nichts(punkte: np.ndarray) -> np.ndarray:
    return np.zeros(len(punkte), dtype=bool)


def _linke_haelfte(punkte: np.ndarray) -> np.ndarray:
    return punkte[:, 0] < 40.0


class TestGetrennt:
    def test_ohne_test_bleibt_alles_wie_vorher(self) -> None:
        befund = finde_duenne_stellen(_streifen(), SCHICHT, 3.0)
        assert befund.stellen and not befund.stellen_geschuetzt
        assert not befund.in_ordnung

    def test_alles_geschuetzt_ist_in_ordnung(self) -> None:
        befund = finde_duenne_stellen(_streifen(), SCHICHT, 3.0, geschuetzt=_alles)
        assert befund.stellen == ()
        assert befund.in_ordnung
        assert befund.stellen_geschuetzt
        assert befund.flaeche_geschuetzt_mm2 > 0.0

    def test_nichts_geschuetzt_aendert_nichts(self) -> None:
        a = finde_duenne_stellen(_streifen(), SCHICHT, 3.0)
        b = finde_duenne_stellen(_streifen(), SCHICHT, 3.0, geschuetzt=_nichts)
        assert len(a.stellen) == len(b.stellen)
        assert b.stellen_geschuetzt == ()

    def test_summe_bleibt_gleich_und_anteil_zaehlt_nur_den_rest(self) -> None:
        voll = finde_duenne_stellen(_streifen(), SCHICHT, 3.0)
        teil = finde_duenne_stellen(_streifen(), SCHICHT, 3.0, geschuetzt=_linke_haelfte)
        assert len(teil.stellen) + len(teil.stellen_geschuetzt) == len(voll.stellen)
        assert teil.flaeche_mm2 + teil.flaeche_geschuetzt_mm2 == pytest.approx(voll.flaeche_mm2)
        assert 0.0 < teil.anteil < voll.anteil


class TestGeschuetztTest:
    def _aufgabe(self):
        from types import SimpleNamespace

        from voxwerk.core import Gitter

        gitter = Gitter(nelx=10, nely=10, nelz=10, h_mm=1.0, ursprung_mm=(0.0, 0.0, 0.0))
        fest = np.zeros(gitter.nel, dtype=bool)
        fest[5 + 10 * 5 + 100 * 5] = True  # Voxel (5, 5, 5)
        return SimpleNamespace(zonen=SimpleNamespace(fest=fest), gitter=gitter)

    def test_ohne_feste_voxel_gibt_es_keinen_test(self) -> None:
        from voxwerk.projekt import geschuetzt_test

        a = self._aufgabe()
        a.zonen.fest[:] = False
        assert geschuetzt_test(a) is None

    def test_voxel_und_ein_nachbarvoxel_gelten_als_geschuetzt(self) -> None:
        from voxwerk.projekt import geschuetzt_test

        test = geschuetzt_test(self._aufgabe())
        punkte = np.array(
            [[5.5, 5.5, 5.5], [6.5, 5.5, 5.5], [7.5, 5.5, 5.5], [-1.0, 0.0, 0.0], [5.5, 5.5, 99.0]]
        )
        assert test(punkte).tolist() == [True, True, False, False, False]
