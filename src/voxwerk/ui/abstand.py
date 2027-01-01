# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der kürzeste Abstand zweier Formen aus Punkten, Strecken oder Dreiecken.

Eine Form ist ein Feld `(k, m, 3)`: `k` Elemente mit `m` Ecken (1 Punkt, 2 Strecke, 3 Dreieck).
Solange sich zwei Elemente nicht durchdringen, liegt ihre kürzeste Verbindung an einer Ecke des
einen oder im Inneren zweier Kanten; geprüft wird deshalb Ecke gegen Element und Kante gegen Kante.
Zwei Flächen oder Kanten eines Bauteils durchdringen sich nicht, sie berühren sich höchstens.

Nicht jedes Paar wird gerechnet: Der Abstand der nächsten Ecken ist eine obere Schranke, und ein
Paar, dessen Hüllkugeln weiter auseinanderliegen, kann ihn nicht unterbieten.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.distance import cdist
from trimesh.triangles import closest_point

JE_BLOCK = 1_000_000
"""So viele Paare werden auf einmal verglichen; begrenzt nur den Speicher."""

Verbindung = tuple[np.ndarray, np.ndarray]


def kuerzeste_verbindung(a: np.ndarray, b: np.ndarray) -> Verbindung:
    """Der Punkt auf `a` und der auf `b`, zwischen denen der Abstand am kleinsten ist."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    punkte_a = np.unique(a.reshape(-1, 3), axis=0)
    punkte_b = np.unique(b.reshape(-1, 3), axis=0)
    weite, zu = cKDTree(punkte_b).query(punkte_a)
    i = int(np.argmin(weite))
    beste = (punkte_a[i], punkte_b[zu[i]])
    beste = _verbessere(beste, punkte_a[:, None], b, _punkt_zu_element)
    von_b = _verbessere(beste[::-1], punkte_b[:, None], a, _punkt_zu_element)
    return _verbessere(von_b[::-1], _kanten(a), _kanten(b), _strecke_zu_strecke)


def _kanten(form: np.ndarray) -> np.ndarray:
    """Die Kanten der Elemente, Form `(k, 2, 3)`; ein Punkt hat keine."""
    if form.shape[1] == 1:
        return np.zeros((0, 2, 3))
    if form.shape[1] == 2:
        return form
    alle = np.concatenate([form[:, [0, 1]], form[:, [1, 2]], form[:, [2, 0]]])
    return np.unique(alle, axis=0)


def _kugeln(form: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mitte = form.mean(axis=1)
    return mitte, np.linalg.norm(form - mitte[:, None], axis=2).max(axis=1)


def _verbessere(
    beste: Verbindung,
    a: np.ndarray,
    b: np.ndarray,
    rechne: Callable[[np.ndarray, np.ndarray], Verbindung],
) -> Verbindung:
    """Die kürzere von `beste` und der kürzesten, die `rechne` für die Elementpaare findet."""
    grenze = float(np.linalg.norm(beste[0] - beste[1]))
    if not len(a) or not len(b) or grenze == 0.0:
        return beste
    (ma, ra), (mb, rb) = _kugeln(a), _kugeln(b)
    # Ohne die Obergrenze sucht der Baum auch für ferne Elemente genau; das kostete das Zehnfache.
    weit = (grenze + ra.max() + rb.max()) * (1.0 + 1e-9)
    nah = cKDTree(ma).query(mb, distance_upper_bound=weit)[0] - rb - ra.max() <= grenze
    b, mb, rb = b[nah], mb[nah], rb[nah]
    if not len(b):
        return beste
    nah = cKDTree(mb).query(ma, distance_upper_bound=weit)[0] - ra - rb.max() <= grenze
    a, ma, ra = a[nah], ma[nah], ra[nah]
    schritt = max(1, JE_BLOCK // len(b))
    for anfang in range(0, len(a), schritt):
        teil = slice(anfang, anfang + schritt)
        i, j = np.nonzero(cdist(ma[teil], mb) - ra[teil, None] - rb <= grenze)
        if not len(i):
            continue
        pa, pb = rechne(a[teil][i], b[j])
        weite = np.linalg.norm(pa - pb, axis=1)
        k = int(np.nanargmin(weite)) if np.isfinite(weite).any() else -1
        if k >= 0 and weite[k] < grenze:
            grenze, beste = float(weite[k]), (pa[k], pb[k])
    return beste


def _punkt_zu_element(punkte: np.ndarray, elemente: np.ndarray) -> Verbindung:
    p = punkte[:, 0]
    if elemente.shape[1] == 1:
        return p, elemente[:, 0]
    if elemente.shape[1] == 3:
        return p, closest_point(elemente, p)
    anfang, weg = elemente[:, 0], elemente[:, 1] - elemente[:, 0]
    lang = np.maximum(np.einsum("ij,ij->i", weg, weg), 1e-300)
    t = np.clip(np.einsum("ij,ij->i", p - anfang, weg) / lang, 0.0, 1.0)
    return p, anfang + t[:, None] * weg


def _strecke_zu_strecke(a: np.ndarray, b: np.ndarray) -> Verbindung:
    """Nur die Verbindung im Inneren beider Strecken, sonst `nan`; die Enden sind schon geprüft."""
    u, v, w = a[:, 1] - a[:, 0], b[:, 1] - b[:, 0], a[:, 0] - b[:, 0]
    uu, uv, vv, uw, vw = (
        np.einsum("ij,ij->i", x, y) for x, y in ((u, u), (u, v), (v, v), (u, w), (v, w))
    )
    nenner = uu * vv - uv * uv
    schief = nenner > 1e-12 * uu * vv  # parallele Strecken: kürzeste Verbindung an einem Ende
    nenner = np.where(schief, nenner, 1.0)
    s, t = (uv * vw - vv * uw) / nenner, (uu * vw - uv * uw) / nenner
    innen = schief & (s >= 0) & (s <= 1) & (t >= 0) & (t <= 1)
    s, t = np.where(innen, s, np.nan), np.where(innen, t, np.nan)
    return a[:, 0] + s[:, None] * u, b[:, 0] + t[:, None] * v
