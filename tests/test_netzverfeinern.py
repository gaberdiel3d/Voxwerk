# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Netz verfeinern: zu lange Kanten teilen, das Netz bleibt geschlossen (für die Spannungsfarbe).

Gemessen (09.11.2026): pyvistas `subdivide_adaptive` ließ an einem geschlossenen Netz von 83.210
Dreiecken 231.328 offene Kanten zurück (Risse, im Bild weiße Punkte). Diese Unterteilung teilt
jede zu lange Kante an **einem** gemeinsamen Mittelpunkt, also bleibt das Netz dicht.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.ui.netzverfeinern import verfeinere  # noqa: E402


def _kanten_max(knoten: np.ndarray, dreiecke: np.ndarray) -> float:
    a, b, c = (knoten[dreiecke[:, i]] for i in range(3))
    return float(
        max(
            np.linalg.norm(a - b, axis=1).max(),
            np.linalg.norm(b - c, axis=1).max(),
            np.linalg.norm(c - a, axis=1).max(),
        )
    )


def _offene_kanten(dreiecke: np.ndarray) -> int:
    kanten = np.sort(
        np.concatenate([dreiecke[:, [0, 1]], dreiecke[:, [1, 2]], dreiecke[:, [2, 0]]]), axis=1
    )
    _, zahl = np.unique(kanten, axis=0, return_counts=True)
    return int((zahl != 2).sum())


class TestVerfeinere:
    def test_keine_kante_bleibt_laenger_als_die_grenze(self) -> None:
        box = trimesh.creation.box(extents=(20.0, 10.0, 6.0))
        k, d = verfeinere(np.asarray(box.vertices), np.asarray(box.faces), 2.0)
        assert _kanten_max(k, d) <= 2.0 + 1e-9

    def test_das_netz_bleibt_geschlossen(self) -> None:
        box = trimesh.creation.box(extents=(20.0, 10.0, 6.0))
        assert _offene_kanten(np.asarray(box.faces)) == 0
        k, d = verfeinere(np.asarray(box.vertices), np.asarray(box.faces), 2.0)
        assert _offene_kanten(d) == 0

    def test_die_flaeche_und_das_volumen_bleiben(self) -> None:
        box = trimesh.creation.box(extents=(20.0, 10.0, 6.0))
        k, d = verfeinere(np.asarray(box.vertices), np.asarray(box.faces), 2.0)
        neu = trimesh.Trimesh(k, d, process=False)
        assert neu.area == pytest.approx(box.area, rel=1e-9)
        assert neu.volume == pytest.approx(box.volume, rel=1e-9)

    def test_ein_netz_unter_der_grenze_bleibt_unveraendert(self) -> None:
        box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
        k, d = verfeinere(np.asarray(box.vertices), np.asarray(box.faces), 5.0)
        assert len(d) == len(box.faces) and len(k) == len(box.vertices)

    def test_eine_kugel_bleibt_geschlossen_und_behaelt_ihr_volumen(self) -> None:
        kugel = trimesh.creation.icosphere(subdivisions=2, radius=10.0)
        k, d = verfeinere(np.asarray(kugel.vertices), np.asarray(kugel.faces), 1.5)
        assert _offene_kanten(d) == 0
        assert trimesh.Trimesh(k, d, process=False).volume == pytest.approx(kugel.volume, rel=1e-9)
        assert _kanten_max(k, d) <= 1.5 + 1e-9

    def test_die_obergrenze_der_dreiecke_wird_eingehalten(self) -> None:
        box = trimesh.creation.box(extents=(100.0, 100.0, 100.0))
        k, d = verfeinere(np.asarray(box.vertices), np.asarray(box.faces), 0.1, max_dreiecke=5000)
        assert len(d) <= 5000 * 4  # ein Durchgang darf überschreiten, danach wird abgebrochen
        assert _offene_kanten(d) == 0

    def test_die_ausrichtung_der_dreiecke_bleibt(self) -> None:
        """Die Normalen zeigen weiter nach außen: das Volumen ist positiv."""
        box = trimesh.creation.box(extents=(20.0, 10.0, 6.0))
        k, d = verfeinere(np.asarray(box.vertices), np.asarray(box.faces), 2.0)
        assert trimesh.Trimesh(k, d, process=False).volume > 0.0

    def test_falsche_grenze_wird_abgelehnt(self) -> None:
        box = trimesh.creation.box()
        with pytest.raises(ValueError, match="positiv"):
            verfeinere(np.asarray(box.vertices), np.asarray(box.faces), 0.0)
