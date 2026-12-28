# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eigengewicht: gesperrte Zeilen der Volumenlast ohne Umweg über das Listenformat (22.12.2026)."""

from __future__ import annotations

import time

import numpy as np

from voxwerk.core.problem import Gitter
from voxwerk.fem.lasten import ohne_zeilen, volumenlast_matrix


def _matrix(gitter: Gitter):
    werte = np.random.default_rng(0).normal(size=(gitter.nel, 8, 3))
    return volumenlast_matrix(gitter.elementknoten(), gitter.ndof, werte)


def test_gleich_wie_das_nullen_im_listenformat():
    gitter = Gitter(6, 5, 4, 1.0)
    v = _matrix(gitter)
    zeilen = np.unique(np.random.default_rng(1).integers(0, gitter.ndof, 60))
    alt = v.tolil()
    alt[zeilen, :] = 0.0
    alt = alt.tocsr()
    vorher = v.copy()
    neu = ohne_zeilen(v, zeilen)
    assert (neu != alt).nnz == 0
    assert neu.nnz == alt.nnz  # keine gespeicherten Nullen
    assert (v != vorher).nnz == 0  # die Eingabe bleibt


def test_ohne_gesperrte_zeilen_bleibt_die_matrix():
    v = _matrix(Gitter(3, 3, 3, 1.0))
    assert (ohne_zeilen(v, np.array([], dtype=np.int64)) != v).nnz == 0


def test_bleibt_auch_bei_vielen_elementen_kurz():
    """Vorher 6,6 s, jetzt 0,02 s; die Grenze lässt einem langsamen Rechner viel Luft."""
    gitter = Gitter(60, 40, 32, 1.0)
    v = _matrix(gitter)
    beginn = time.perf_counter()
    ohne_zeilen(v, np.arange(2000))
    assert time.perf_counter() - beginn < 2.0
