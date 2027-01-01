# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der kürzeste Abstand zweier Formen aus Punkten, Strecken oder Dreiecken (`ui/abstand.py`)."""

from __future__ import annotations

import time

import numpy as np
import pytest

from voxwerk.ui.abstand import kuerzeste_verbindung


def _proben(form: np.ndarray, n: int = 60) -> np.ndarray:
    """Ein dichtes Raster von Punkten auf jedem Element."""
    if form.shape[1] == 2:
        t = np.linspace(0, 1, n)[:, None]
        return np.concatenate([(1 - t) * e[0] + t * e[1] for e in form])
    u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n))
    u, v = u[u + v <= 1 + 1e-12], v[u + v <= 1 + 1e-12]
    return np.concatenate(
        [a + np.outer(u, b - a) + np.outer(v, c - a) for a, b, c in form],
    )


@pytest.mark.parametrize("ecken_a", [2, 3])
@pytest.mark.parametrize("ecken_b", [2, 3])
def test_gegen_dichtes_abtasten(ecken_a, ecken_b):
    from scipy.spatial import cKDTree

    zufall = np.random.default_rng(3)
    for _ in range(8):
        a = zufall.uniform(0, 1, (5, ecken_a, 3))
        b = zufall.uniform(0, 1, (6, ecken_b, 3)) + [1.05, 0.0, 0.0]
        pa, pb = kuerzeste_verbindung(a, b)
        ist = np.linalg.norm(pa - pb)
        grob = cKDTree(_proben(a)).query(_proben(b))[0].min()
        assert ist <= grob + 1e-12 and grob - ist < 0.02
        assert np.linalg.norm(_proben(a) - pa, axis=1).min() < 0.02  # liegt wirklich auf `a`
        assert np.linalg.norm(_proben(b) - pb, axis=1).min() < 0.02


def test_windschiefe_strecken_treffen_sich_in_der_mitte():
    a = np.array([[[-5.0, 0, 0], [5, 0, 0]]])
    b = np.array([[[1.0, -4, 3], [1, 4, 3]]])
    pa, pb = kuerzeste_verbindung(a, b)
    assert np.allclose(pa, [1, 0, 0]) and np.allclose(pb, [1, 0, 3])


def test_grosse_netze_bleiben_schnell():
    """Zwei gewölbte Flächen mit je 20000 Dreiecken; ein Klick darf nicht stocken."""

    def schale(mitte_x):
        w, z = np.meshgrid(np.linspace(0, np.pi, 101), np.linspace(0, 10, 101), indexing="ij")
        p = np.stack([mitte_x + 5 * np.cos(w), 5 * np.sin(w), z], axis=-1)
        a, b, c, d = p[:-1, :-1], p[1:, :-1], p[1:, 1:], p[:-1, 1:]
        haelften = ((a, b, c), (a, c, d))
        return np.concatenate([np.stack(t, axis=2).reshape(-1, 3, 3) for t in haelften])

    start = time.perf_counter()
    pa, pb = kuerzeste_verbindung(schale(0.0), schale(13.0))
    assert np.linalg.norm(pa - pb) == pytest.approx(3.0, abs=1e-9)
    assert time.perf_counter() - start < 2.0
