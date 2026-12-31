# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Kurven des Resonanzdiagramms gegen den Einmassenschwinger."""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.strength.resonanzbild import verstaerkung


def test_eine_masse_auf_einer_feder():
    """Alle Masse in einer Schwingung: die bekannte Formel der Schwingungsübertragung."""
    f, z = np.array([0.0, 50.0, 100.0, 300.0]), 0.05
    r = f / 100.0
    soll = np.sqrt((1 + (2 * z * r) ** 2) / ((1 - r**2) ** 2 + (2 * z * r) ** 2))
    v = verstaerkung(f, [100.0], np.array([[1.0, 0.0, 0.0]]), z)
    assert v[:, 0] == pytest.approx(soll)
    assert v[:, 1:] == pytest.approx(1.0)  # in dieser Richtung schwingt nichts


def test_gegen_die_bewegungsgleichung_zweier_massen():
    """Kette Lager-k-m-k-m, direkt gelöst mit derselben Dämpfung je Schwingung."""
    m, k = np.diag([2.0, 1.0]), np.array([[300.0, -100.0], [-100.0, 100.0]])
    wurzel = np.diag(1.0 / np.sqrt(np.diag(m)))
    w2, q = np.linalg.eigh(wurzel @ k @ wurzel)
    phi = wurzel @ q
    anteil = (phi.T @ m @ np.ones(2)) ** 2 / 3.0
    z = 0.03
    c = m @ phi @ np.diag(2 * z * np.sqrt(w2)) @ phi.T @ m
    for w in (3.0, 7.0, 14.0):
        # Relativbewegung bei Lagerbeschleunigung 1; Kraft am Lager aus Feder und Dämpfer.
        rel = np.linalg.solve(k - w**2 * m + 1j * w * c, -m @ np.ones(2))
        soll = abs(np.ones(2) @ ((k + 1j * w * c) @ rel)) / 3.0
        ist = verstaerkung(
            np.array([w / (2 * np.pi)]),
            np.sqrt(w2) / (2 * np.pi),
            np.column_stack([anteil, np.zeros(2), np.zeros(2)]),
            z,
        )
        assert ist[0, 0] == pytest.approx(soll)
