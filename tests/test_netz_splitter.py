# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Splitter unter der Kruemelgrenze werden aus dem fertigen Netz entfernt (25.11.2026).

Der Anlass: Das Wandwinkel2-Ergebnis (1,2 mm Voxel) bestand aus einem Koerper von 190.300 mm^3
und zehn Splittern von zusammen 1,8 mm^3 (0,001 %), alle kleiner als eine Voxelkante. Die
Netzpruefung zaehlte "11 lose Teile" und beanstandete das ganze Ergebnis. Die Mindestdickenpruefung
ignorierte dieselben Brocken schon als Kruemel; hier gilt dieselbe Grenze.

Was die Tests festhalten: Nur Koerper **unter** der Grenze gehen, nie der Hauptkoerper, nie ein
Hohlraum (negatives Volumen); die Zahl und das Volumen des Entfernten sind bekannt.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.postprocess.netz import (  # noqa: E402
    KRUEMEL_VOXEL,
    entferne_splitter,
    pruefe_netz,
)


def _quader(kante: float, ort) -> trimesh.Trimesh:
    k = trimesh.creation.box(extents=(kante, kante, kante))
    k.apply_translation(ort)
    return k


def _netz(*teile):
    return trimesh.util.concatenate(list(teile))


class TestEntferneSplitter:
    def test_ein_splitter_unter_der_grenze_geht(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(0.5, (30, 0, 0)))
        neu, anzahl, volumen = entferne_splitter(netz, grenze_mm3=1.0)
        assert anzahl == 1
        assert volumen == pytest.approx(0.125)
        assert neu.body_count == 1
        assert neu.volume == pytest.approx(1000.0)

    def test_ein_koerper_ueber_der_grenze_bleibt(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(2.0, (30, 0, 0)))
        neu, anzahl, _ = entferne_splitter(netz, grenze_mm3=1.0)
        assert anzahl == 0
        assert neu.body_count == 2

    def test_der_hauptkoerper_geht_nie_auch_wenn_alles_klein_ist(self):
        netz = _netz(_quader(0.5, (0, 0, 0)), _quader(0.4, (30, 0, 0)))
        neu, anzahl, _ = entferne_splitter(netz, grenze_mm3=100.0)
        assert neu.body_count == 1
        assert neu.volume == pytest.approx(0.125)  # der groessere der beiden
        assert anzahl == 1

    def test_ein_hohlraum_bleibt(self):
        """Eine Schale mit negativem Volumen ist ein geschlossener Hohlraum, kein Splitter."""
        aussen = _quader(10.0, (0, 0, 0))
        innen = _quader(0.8, (0, 0, 0))
        innen.invert()
        netz = _netz(aussen, innen)
        neu, anzahl, _ = entferne_splitter(netz, grenze_mm3=5.0)
        assert anzahl == 0
        assert len(neu.faces) == len(netz.faces)

    def test_ein_netz_aus_einem_koerper_bleibt_dasselbe_objekt(self):
        netz = _quader(10.0, (0, 0, 0))
        neu, anzahl, volumen = entferne_splitter(netz, grenze_mm3=5.0)
        assert neu is netz and anzahl == 0 and volumen == 0.0

    def test_die_pruefung_beanstandet_danach_nichts_mehr(self):
        netz = _netz(_quader(10.0, (0, 0, 0)), _quader(0.5, (30, 0, 0)), _quader(0.3, (0, 30, 0)))
        assert not pruefe_netz(netz).in_ordnung
        neu, _, _ = entferne_splitter(netz, grenze_mm3=1.0)
        assert pruefe_netz(neu).in_ordnung

    def test_negative_grenze_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Grenze"):
            entferne_splitter(_quader(1.0, (0, 0, 0)), grenze_mm3=-1.0)

    def test_die_grenze_ist_vier_voxelvolumen(self):
        assert KRUEMEL_VOXEL == 4.0
        assert np.isfinite(KRUEMEL_VOXEL)
