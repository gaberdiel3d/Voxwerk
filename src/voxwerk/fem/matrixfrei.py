# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Matrixfreier Feinoperator: `K x` je Knoten aus den angrenzenden Elementen (Testliste S5).

## Wozu

Auf der feinsten Stufe des Mehrgitters liegt die meiste Arbeit: Tschebyschow-Glättung,
Residuum und CG rechnen dort je Schritt rund sieben Matrix-Vektor-Produkte, und die CSR-Matrix
(bei 1 mm 78 Mio. Nichtnullen, dazu `datamap` und der Zusammenbau je Iteration) ist der größte
Speicherposten. Ein Produkt aus den Elementmatrizen braucht nur `K_e,0` (24 × 24), die
Skalierung je Element und die Gitterform: Die Matrix wird nie gebaut.

## Herleitung (die einzige Stelle)

Für Knoten n = (ix, iy, iz) liegen die Elemente an ihm bei (ix-1+cx, iy-1+cy, iz-1+cz) mit
cx, cy, cz in {0, 1}; der Knoten hat im Element den lokalen Platz l = (1-cx) + 2 (1-cy) +
4 (1-cz) (Reihenfolge der lokalen Knoten, x am schnellsten). Die drei Zeilen des Knotens im
Produkt sind

    y[3n + d] = sum_e s_e · sum_j K_e,0[3l + d, j] · u_e[j]     (d = 0, 1, 2),

wobei u_e die 24 Verschiebungen des Elements sind. **Je Knoten gerechnet statt je Element**:
Jeder Knoten schreibt nur seine drei Zeilen, es gibt keinen Schreibkonflikt, und die
Summenreihenfolge (Ecken, dann Spalten) ist fest, das Ergebnis also **unabhängig von der
Threadzahl** (bitgleich, getestet). Elemente mit Skalierung 0 (leere Zonen, Testliste S4) werden
übersprungen.

Randbedingungen wie im Zusammenbau (`fem/zusammenbau.py`, Schritt 5): Gesperrte und tote
Freiheitsgrade haben Zeile und Spalte null und `bcdiagval` auf der Diagonalen; dazu wird der
Eingang vor dem Produkt an diesen Stellen genullt (`xm`) und der Ausgang dort durch
`bcdiagval · x` ersetzt. Federn kommen als `k x` an den Federfreiheitsgraden dazu.

Gegenüber CSR ist das Ergebnis nicht bitgleich (andere Summenreihenfolge), die Abweichung liegt
bei 1e-16 relativ (Test 1e-12).

## Gemessen

Spike `spikes/beschleunigung/messung_matrixfrei.py`: 18,5 ms gegen 40 ms je Produkt (318.087
Elemente, 12 Threads, CSR mit Zeilenblock-Threads). Weitere Zahlen im Arbeitsstand.

Numba ist optional (Extra `schnell`); ohne Numba bleibt es bei CSR.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import scipy.sparse as sp

try:
    import numba
    from numba import njit, prange

    NUMBA_DA = True
except ImportError:  # pragma: no cover - hängt von der Umgebung ab
    numba = None
    NUMBA_DA = False

KNOTEN_BLOCK = 2048
"""Knoten je Arbeitspaket. Programmkonstante: kleiner verteilt die ungleiche Last aus leeren Zonen
besser, größer spart Verwaltung; die Pakete werden einzeln vergeben (`parallel_chunksize(1)`)."""

if NUMBA_DA:

    @njit(parallel=True, cache=True)
    def _produkt(xm, x, y, ke, s, fm, nx, ny, nz, bcdiag, block):  # pragma: no cover - Numba
        nnx = nx + 1
        nny = ny + 1
        nn = nnx * nny * (nz + 1)
        nbloecke = (nn + block - 1) // block
        for b in prange(nbloecke):
            ue = np.empty(24)
            n0 = b * block
            n1 = min(nn, n0 + block)
            for n in range(n0, n1):
                ix = n % nnx
                t = n // nnx
                iy = t % nny
                iz = t // nny
                a0 = 0.0
                a1 = 0.0
                a2 = 0.0
                for cz in range(2):
                    ez = iz - 1 + cz
                    if ez < 0 or ez >= nz:
                        continue
                    for cy in range(2):
                        ey = iy - 1 + cy
                        if ey < 0 or ey >= ny:
                            continue
                        for cx in range(2):
                            ex = ix - 1 + cx
                            if ex < 0 or ex >= nx:
                                continue
                            se = s[ex + nx * (ey + ny * ez)]
                            if se == 0.0:
                                continue
                            for m in range(8):
                                nm = (ex + (m & 1)) + nnx * (
                                    (ey + ((m >> 1) & 1)) + nny * (ez + (m >> 2))
                                )
                                ue[3 * m] = xm[3 * nm]
                                ue[3 * m + 1] = xm[3 * nm + 1]
                                ue[3 * m + 2] = xm[3 * nm + 2]
                            r0 = 3 * ((1 - cx) + 2 * (1 - cy) + 4 * (1 - cz))
                            b0 = 0.0
                            b1 = 0.0
                            b2 = 0.0
                            for j in range(24):
                                u = ue[j]
                                b0 += ke[r0, j] * u
                                b1 += ke[r0 + 1, j] * u
                                b2 += ke[r0 + 2, j] * u
                            a0 += se * b0
                            a1 += se * b1
                            a2 += se * b2
                i0 = 3 * n
                y[i0] = a0 if fm[i0] != 0.0 else bcdiag * x[i0]
                y[i0 + 1] = a1 if fm[i0 + 1] != 0.0 else bcdiag * x[i0 + 1]
                y[i0 + 2] = a2 if fm[i0 + 2] != 0.0 else bcdiag * x[i0 + 2]

    @njit(parallel=True, cache=True)
    def _diagonale(d, ke, s, fm, nx, ny, nz, bcdiag, block):  # pragma: no cover - Numba
        nnx = nx + 1
        nny = ny + 1
        nn = nnx * nny * (nz + 1)
        nbloecke = (nn + block - 1) // block
        for b in prange(nbloecke):
            n0 = b * block
            n1 = min(nn, n0 + block)
            for n in range(n0, n1):
                ix = n % nnx
                t = n // nnx
                iy = t % nny
                iz = t // nny
                a0 = 0.0
                a1 = 0.0
                a2 = 0.0
                for cz in range(2):
                    ez = iz - 1 + cz
                    if ez < 0 or ez >= nz:
                        continue
                    for cy in range(2):
                        ey = iy - 1 + cy
                        if ey < 0 or ey >= ny:
                            continue
                        for cx in range(2):
                            ex = ix - 1 + cx
                            if ex < 0 or ex >= nx:
                                continue
                            se = s[ex + nx * (ey + ny * ez)]
                            if se == 0.0:
                                continue
                            r0 = 3 * ((1 - cx) + 2 * (1 - cy) + 4 * (1 - cz))
                            a0 += se * ke[r0, r0]
                            a1 += se * ke[r0 + 1, r0 + 1]
                            a2 += se * ke[r0 + 2, r0 + 2]
                i0 = 3 * n
                d[i0] = a0 if fm[i0] != 0.0 else bcdiag
                d[i0 + 1] = a1 if fm[i0 + 1] != 0.0 else bcdiag
                d[i0 + 2] = a2 if fm[i0 + 2] != 0.0 else bcdiag


def freimaske(ndof: int, gesperrt: np.ndarray) -> np.ndarray:
    """1,0 an freien, 0,0 an gesperrten Freiheitsgraden, Form (ndof,)."""
    fm = np.ones(ndof, dtype=np.float64)
    fm[gesperrt] = 0.0
    return fm


class MatrixfreieMatrix:
    """`K x` ohne Matrix; bietet, was die Mehrgitter-Bausteine von der feinsten Matrix brauchen.

    Das sind `@`, `shape`, `dtype`, `diagonal` und `tocsr` (für den Rückfall auf AMG). Gebaut
    wird sie von `FEOperator.zusammenbauen_matrixfrei`.

    Args:
        abmessungen: Elementzahlen (nelx, nely, nelz).
        elementmatrix: K_e,0, Form (24, 24).
        skalierung: Skalierung je Element **mit Null an leeren Elementen**, Form (nel,).
        freimaske: Siehe `freimaske`; gesperrte und tote Freiheitsgrade sind 0.
        bcdiag: Wert auf der Diagonalen gesperrter Freiheitsgrade (größter Eintrag von K_e,0).
        feder_dofs: Freiheitsgrade mit Feder, Form (m,), aufsteigend; leer ohne Federn.
        feder_k: Federsteifigkeiten dazu, Form (m,).
        zu_csr: Baut bei Bedarf die CSR-Matrix derselben Matrix (Rückfall auf AMG).
    """

    matrixfrei = True
    format = "matrixfrei"

    def __init__(
        self,
        abmessungen: tuple[int, int, int],
        elementmatrix: np.ndarray,
        skalierung: np.ndarray,
        freimaske: np.ndarray,
        bcdiag: float,
        feder_dofs: np.ndarray,
        feder_k: np.ndarray,
        zu_csr: Callable[[], sp.csr_matrix],
    ) -> None:
        if not NUMBA_DA:
            raise ValueError(
                "Der matrixfreie Feinoperator braucht Numba. Installation: "
                'pip install "voxwerk[schnell]".'
            )
        self._nx, self._ny, self._nz = (int(a) for a in abmessungen)
        self._ke = np.ascontiguousarray(elementmatrix, dtype=np.float64)
        self._s = np.ascontiguousarray(skalierung, dtype=np.float64)
        self._fm = freimaske
        self._bcdiag = float(bcdiag)
        self._feder_dofs = feder_dofs
        self._feder_k = feder_k
        self._zu_csr = zu_csr
        ndof = 3 * (self._nx + 1) * (self._ny + 1) * (self._nz + 1)
        self.shape = (ndof, ndof)
        self.dtype = np.dtype(np.float64)
        self._diag: np.ndarray | None = None

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        wert = np.asarray(x, dtype=np.float64)
        if wert.shape != (self.shape[0],):
            raise ValueError(
                f"Der Vektor muss die Form ({self.shape[0]},) haben, angegeben ist {wert.shape}."
            )
        y = np.empty(self.shape[0])
        with numba.parallel_chunksize(1):
            _produkt(
                wert * self._fm,
                wert,
                y,
                self._ke,
                self._s,
                self._fm,
                self._nx,
                self._ny,
                self._nz,
                self._bcdiag,
                KNOTEN_BLOCK,
            )
        if self._feder_dofs.size:
            y[self._feder_dofs] += self._feder_k * wert[self._feder_dofs]
        return y

    def diagonal(self) -> np.ndarray:
        """Die Diagonale, einmal gerechnet (Skalierung und Randbedingungen sind fest)."""
        if self._diag is None:
            d = np.empty(self.shape[0])
            with numba.parallel_chunksize(1):
                _diagonale(
                    d,
                    self._ke,
                    self._s,
                    self._fm,
                    self._nx,
                    self._ny,
                    self._nz,
                    self._bcdiag,
                    KNOTEN_BLOCK,
                )
            if self._feder_dofs.size:
                d[self._feder_dofs] += self._feder_k
            self._diag = d
        return self._diag.copy()

    def tocsr(self) -> sp.csr_matrix:
        """Dieselbe Matrix als CSR (für AMG); kostet einen Zusammenbau."""
        return self._zu_csr()

    def speicher_bytes(self) -> int:
        """Die Felder dieser Hülle (Skalierung, Masken, Diagonale)."""
        summe = int(self._s.nbytes + self._fm.nbytes + self._ke.nbytes)
        if self._diag is not None:
            summe += int(self._diag.nbytes)
        return summe
