# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Grobmatrizen des Mehrgitters in 3x3-Blöcken: `A @ x` auf allen Threads (28.12.2026).

Jeder Knoten hat drei Freiheitsgrade, die Matrix also volle 3x3-Blöcke. Ein Spaltenindex je Block
statt je Eintrag verkleinert die Matrix in float32 von 8 auf 4,4 Byte je Eintrag; das Produkt hängt
an der Speicherbandbreite. Gemessen gegen die CSR-Matrix auf vier Threads (`fem/parallel.py`):

| Stufe | Halter1 0,7 mm | Fontblock 0,65 mm |
|---|---|---|
| 1 (rund 400.000 Zeilen) | 5,5 -> 2,5 ms | 7,9 -> 4,6 ms |
| 2 (rund 54.000) | 1,5 -> 0,2 ms | 2,7 -> 0,2 ms |
| 3 (rund 8.000) | 0,21 -> 0,07 ms | 0,34 -> 0,07 ms |

**Bitgleich** zur CSR-Matrix: je Zeile dieselben Summanden in derselben Reihenfolge (Spalten
aufsteigend); fehlende Einträge eines Blocks sind null und ändern keine Summe. Darum ohne
`fastmath`; mit zusammengezogenen Multiplikationen war es nicht schneller.
"""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp

try:
    from numba import njit, prange

    _NUMBA = True
except ImportError:  # pragma: no cover - hängt von der Umgebung ab
    _NUMBA = False

if _NUMBA:

    @njit(cache=True)
    def _naechster_block(indizes, a, ea, b, eb, c, ec):  # pragma: no cover - Numba
        """Die kleinste Knotenspalte an den Lesestellen der drei Zeilen."""
        block = np.int64(2**62)
        if a < ea:
            block = min(block, np.int64(indizes[a] // 3))
        if b < eb:
            block = min(block, np.int64(indizes[b] // 3))
        if c < ec:
            block = min(block, np.int64(indizes[c] // 3))
        return block

    @njit(parallel=True, cache=True)
    def _zaehle_bloecke(zeiger, indizes, zahl):  # pragma: no cover - Numba
        """zahl[n + 1] = Blöcke der Knotenzeile n (die drei Zeilen gemeinsam durchlaufen)"""
        for n in prange(zahl.size - 1):
            a, b, c = zeiger[3 * n], zeiger[3 * n + 1], zeiger[3 * n + 2]
            ea, eb, ec = b, c, zeiger[3 * n + 3]
            k = 0
            while a < ea or b < eb or c < ec:
                block = _naechster_block(indizes, a, ea, b, eb, c, ec)
                while a < ea and indizes[a] // 3 == block:
                    a += 1
                while b < eb and indizes[b] // 3 == block:
                    b += 1
                while c < ec and indizes[c] // 3 == block:
                    c += 1
                k += 1
            zahl[n + 1] = k

    @njit(parallel=True, cache=True)
    def _fuelle_bloecke(zeiger, indizes, daten, bzeiger, spalten, werte):  # pragma: no cover
        """werte[k, 3 * j + i] = Eintrag (i, j) des Blocks k"""
        for n in prange(bzeiger.size - 1):
            a, b, c = zeiger[3 * n], zeiger[3 * n + 1], zeiger[3 * n + 2]
            ea, eb, ec = b, c, zeiger[3 * n + 3]
            for k in range(bzeiger[n], bzeiger[n + 1]):
                block = _naechster_block(indizes, a, ea, b, eb, c, ec)
                spalten[k] = block
                for m in range(9):
                    werte[k, m] = 0.0
                while a < ea and indizes[a] // 3 == block:
                    werte[k, 3 * (indizes[a] - 3 * block)] = daten[a]
                    a += 1
                while b < eb and indizes[b] // 3 == block:
                    werte[k, 3 * (indizes[b] - 3 * block) + 1] = daten[b]
                    b += 1
                while c < ec and indizes[c] // 3 == block:
                    werte[k, 3 * (indizes[c] - 3 * block) + 2] = daten[c]
                    c += 1

    @njit(parallel=True, cache=True)
    def _blockprodukt(zeiger, spalten, w, x, y):  # pragma: no cover - Numba
        for n in prange(zeiger.size - 1):
            a = b = c = np.float32(0.0)
            for k in range(zeiger[n], zeiger[n + 1]):
                s = 3 * spalten[k]
                x0, x1, x2 = x[s], x[s + 1], x[s + 2]
                a += w[k, 0] * x0
                b += w[k, 1] * x0
                c += w[k, 2] * x0
                a += w[k, 3] * x1
                b += w[k, 4] * x1
                c += w[k, 5] * x1
                a += w[k, 6] * x2
                b += w[k, 7] * x2
                c += w[k, 8] * x2
            y[3 * n] = a
            y[3 * n + 1] = b
            y[3 * n + 2] = c


class Blockmatrix:
    """Eine quadratische CSR-Matrix mit drei Freiheitsgraden je Knoten als float32-Blöcke."""

    def __init__(self, a: sp.csr_matrix) -> None:
        if not _NUMBA:
            raise ValueError("Das Blockprodukt braucht Numba.")
        if a.shape[0] != a.shape[1] or a.shape[0] % 3:
            raise ValueError(
                "Die Blockmatrix braucht eine quadratische Matrix mit drei Freiheitsgraden je "
                f"Knoten, angegeben ist {a.shape}."
            )
        if not a.has_sorted_indices:
            a = a.sorted_indices()
        zeiger = np.zeros(a.shape[0] // 3 + 1, dtype=np.int64)
        _zaehle_bloecke(a.indptr, a.indices, zeiger)
        np.cumsum(zeiger, out=zeiger)
        self.indptr = zeiger
        self.indices = np.empty(int(zeiger[-1]), dtype=np.int32)
        self.data = np.empty((int(zeiger[-1]), 9), dtype=np.float32)
        """Die Blöcke, spaltenweise: Eintrag (i, j) an Stelle 3 j + i."""
        _fuelle_bloecke(a.indptr, a.indices, a.data, zeiger, self.indices, self.data)
        self.shape = a.shape
        self.dtype = np.dtype(np.float32)

    def mal(self, x: np.ndarray, aus: np.ndarray) -> np.ndarray:
        """`A @ x` in das Feld `aus`."""
        x = np.asarray(x, dtype=np.float32)
        if x.shape != (self.shape[0],) or aus.shape != x.shape:
            raise ValueError(
                f"Vektor und Ergebnisfeld müssen {self.shape[0]} Werte haben, angegeben sind "
                f"{x.shape} und {aus.shape}."
            )
        _blockprodukt(self.indptr, self.indices, self.data, x, aus)
        return aus

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        return self.mal(x, np.empty(self.shape[0], dtype=np.float32))
