# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Netzvereinfachung vor dem STEP-Export (Stufe A, `postprocess/vereinfachen.py`).

Gemessen am 0,8-mm-Ergebnis (140.000 Dreiecke, `docs/arbeitsstand.md`): Das
quadratische Verfahren von VTK (`decimate`) lässt bei 90 % Reduktion 0,036 mm
Abweichung (99 % der Fläche) bei dichtem Netz und 0,02 % Volumenänderung.
Die Tests prüfen den Vertrag: Die Abweichung hält die Schranke, das Netz bleibt
dicht, 0 heißt keine Vereinfachung.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")
pytest.importorskip("pyvista")

from voxwerk.postprocess.vereinfachen import (  # noqa: E402
    max_abweichung_mm,
    vereinfache,
)


def _kugel(unterteilungen: int = 4, radius: float = 20.0) -> trimesh.Trimesh:
    return trimesh.creation.icosphere(subdivisions=unterteilungen, radius=radius)


class TestMaxAbweichung:
    def test_gleiches_netz_hat_keine_abweichung(self) -> None:
        k = _kugel(3)
        assert max_abweichung_mm(k, k) < 1e-6

    def test_verschobenes_netz(self) -> None:
        k = _kugel(3)
        v = k.copy()
        v.apply_translation([0.0, 0.0, 0.5])
        assert 0.1 < max_abweichung_mm(k, v) <= 0.5 + 1e-6

    def test_ist_symmetrisch_in_der_aussage(self) -> None:
        a = _kugel(3)
        b = _kugel(3, radius=21.0)
        assert max_abweichung_mm(a, b) == pytest.approx(max_abweichung_mm(b, a), abs=0.05)


class TestVereinfache:
    def test_null_heisst_keine_vereinfachung(self) -> None:
        k = _kugel(4)
        r = vereinfache(k, 0.0, stichprobe=2000)
        assert r.netz is k
        assert r.dreiecke_vorher == r.dreiecke_nachher == len(k.faces)

    def test_die_schranke_wird_gehalten_und_das_netz_wird_kleiner(self) -> None:
        k = _kugel(4)
        r = vereinfache(k, 0.05, stichprobe=2000)
        assert r.dreiecke_nachher < 0.5 * r.dreiecke_vorher
        assert r.netz.is_watertight
        assert max_abweichung_mm(k, r.netz, 2000) <= 0.05 + 1e-9
        assert r.abweichung_mm <= 0.05 + 1e-9

    def test_das_volumen_bleibt_nahe(self) -> None:
        k = _kugel(4)
        r = vereinfache(k, 0.05, stichprobe=2000)
        assert r.netz.volume == pytest.approx(k.volume, rel=2e-3)

    def test_eine_engere_schranke_behaelt_mehr_dreiecke(self) -> None:
        k = _kugel(4)
        eng = vereinfache(k, 0.005, stichprobe=2000)
        weit = vereinfache(k, 0.2, stichprobe=2000)
        assert eng.dreiecke_nachher > weit.dreiecke_nachher

    def test_ein_unerreichbar_enges_ziel_gibt_das_original(self) -> None:
        k = _kugel(3)
        r = vereinfache(k, 1e-9, stichprobe=2000)
        assert r.dreiecke_nachher <= r.dreiecke_vorher
        assert r.abweichung_mm <= 1e-9 or r.netz is k

    def test_negative_schranke(self) -> None:
        with pytest.raises(ValueError, match="Abweichung"):
            vereinfache(_kugel(2), -0.1)

    def test_ein_offenes_netz_wird_gemeldet(self) -> None:
        k = _kugel(3)
        offen = trimesh.Trimesh(k.vertices, k.faces[:-4], process=False)
        with pytest.raises(ValueError, match="nicht wasserdicht"):
            vereinfache(offen, 0.05, stichprobe=2000)

    def test_eine_kiste_bleibt_eine_kiste(self) -> None:
        kiste = trimesh.creation.box(extents=(10, 10, 10)).subdivide().subdivide()
        r = vereinfache(kiste, 0.01, stichprobe=2000)
        assert r.dreiecke_nachher < len(kiste.faces)
        assert r.netz.volume == pytest.approx(1000.0, rel=1e-3)
        assert np.allclose(r.netz.bounds, kiste.bounds, atol=0.01)
