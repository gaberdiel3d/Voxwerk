# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lose Teile am fertigen Netz benennen (02.12.2026).

Am U-Halter zerfiel das Ergebnis in drei Körper: Die Schutzringe zweier Lager standen lose neben
dem Bauteil, weil diese Lager bei den gegebenen Lasten nichts trugen. Die Meldung sagte nur
„3 losen Teilen ... zu hohe Gewichtsreduktion“ -- bei 60 % Reduktion war es genauso. Jetzt nennt
sie, welche Lager, Lastflächen und geschützten Bereiche in einem losen Teil liegen.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.postprocess.netz import lose_teile_hinweise  # noqa: E402


def _zwei_koerper():
    gross = trimesh.creation.box(extents=[40.0, 40.0, 10.0])
    klein = trimesh.creation.box(extents=[6.0, 6.0, 10.0])
    klein.apply_translation([60.0, 0.0, 0.0])
    return trimesh.util.concatenate([gross, klein])


def test_benennt_den_bereich_im_losen_teil():
    stellen = [
        ("lager1_zone2", np.array([60.0, 0.0, 0.0])),
        ("lager1_zone1", np.array([0.0, 0.0, 0.0])),
    ]
    (hinweis,) = lose_teile_hinweise(_zwei_koerper(), stellen)
    assert "lager1_zone2" in hinweis
    assert "lager1_zone1" not in hinweis, "liegt im Hauptteil"


def test_loses_teil_ohne_bereich_ohne_hinweis():
    assert lose_teile_hinweise(_zwei_koerper(), [("x", np.array([0.0, 0.0, 0.0]))]) == []


def test_ein_koerper_kein_hinweis():
    netz = trimesh.creation.box(extents=[10.0, 10.0, 10.0])
    assert lose_teile_hinweise(netz, [("x", np.array([0.0, 0.0, 0.0]))]) == []


def test_mehrere_bereiche_in_einem_teil_einmal_genannt():
    stellen = [
        ("lager2", np.array([60.0, 0.0, 0.0])),
        ("lager2_zone1", np.array([61.0, 1.0, 0.0])),
    ]
    (hinweis,) = lose_teile_hinweise(_zwei_koerper(), stellen)
    assert "lager2" in hinweis and "lager2_zone1" in hinweis
