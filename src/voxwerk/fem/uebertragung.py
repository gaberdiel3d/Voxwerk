# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Übertragung zwischen feinster und erster grober Mehrgitterstufe ohne Matrix (29.12.2026).

Die Prolongation ist M Π P0: P0 trilinear (`mehrgitter.prolongation`), Π der Projektor der
schrägen Sperren (`fem/schraeg.py`), M die Maske der Lager. Die Gewichte von P0 sind nur 1, 1/2,
1/4 und 1/8 und folgen aus der Lage des Knotens. Als Matrix brauchte sie samt der Transponierten
und den float32-Fassungen am Fontblock 0,65 mm (3,05 Mio. Freiheitsgrade) 376 MB, ohne Matrix
1 Byte je Freiheitsgrad.

**Bitgleich** zum Produkt mit der Matrix: dieselben Summanden in derselben Reihenfolge (Spalten
aufsteigend); die Gewichte sind Zweierpotenzen, ihr Produkt rundet nicht. Darum ohne `fastmath`.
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

    @njit(parallel=True, cache=True)
    def _fein_aus_grob(  # pragma: no cover - Numba
        grob, frei, nummer, pi, nnx, nny, nnz, gewicht, null, aus
    ):
        """aus = M Π P0 grob. `null` und `gewicht` legen den Zahlentyp der Summen fest."""
        gx, gy = nnx // 2 + 1, nny // 2 + 1
        schraeg = nummer.size > 0
        for z in prange(nnz):
            for y in range(nny):
                for x in range(nnx):
                    n = x + nnx * (y + nny * z)
                    w = gewicht[(x & 1) + (y & 1) + (z & 1)]
                    s0 = s1 = s2 = null
                    q = nummer[n] if schraeg else -1
                    for c in range(z // 2, (z + 1) // 2 + 1):
                        for b in range(y // 2, (y + 1) // 2 + 1):
                            for a in range(x // 2, (x + 1) // 2 + 1):
                                i = 3 * (a + gx * (b + gy * c))
                                if q < 0:
                                    s0 += grob[i]
                                    s1 += grob[i + 1]
                                    s2 += grob[i + 2]
                                else:
                                    for r in range(3):
                                        s0 += pi[q, 0, r] * grob[i + r]
                                        s1 += pi[q, 1, r] * grob[i + r]
                                        s2 += pi[q, 2, r] * grob[i + r]
                    aus[3 * n] = s0 * w * frei[3 * n]
                    aus[3 * n + 1] = s1 * w * frei[3 * n + 1]
                    aus[3 * n + 2] = s2 * w * frei[3 * n + 2]

    @njit(parallel=True, cache=True)
    def _grob_aus_fein(  # pragma: no cover - Numba
        fein, frei, nummer, pi, nnx, nny, nnz, gewicht, null, aus
    ):
        """aus = P0^T Π M fein."""
        gx, gy, gz = nnx // 2 + 1, nny // 2 + 1, nnz // 2 + 1
        schraeg = nummer.size > 0
        for c in prange(gz):
            for b in range(gy):
                for a in range(gx):
                    s0 = s1 = s2 = null
                    for z in range(max(0, 2 * c - 1), min(nnz, 2 * c + 2)):
                        for y in range(max(0, 2 * b - 1), min(nny, 2 * b + 2)):
                            for x in range(max(0, 2 * a - 1), min(nnx, 2 * a + 2)):
                                n = x + nnx * (y + nny * z)
                                i = 3 * n
                                w = gewicht[(x & 1) + (y & 1) + (z & 1)]
                                q = nummer[n] if schraeg else -1
                                if q < 0:
                                    s0 += w * fein[i] * frei[i]
                                    s1 += w * fein[i + 1] * frei[i + 1]
                                    s2 += w * fein[i + 2] * frei[i + 2]
                                else:
                                    for r in range(3):
                                        v = w * fein[i + r] * frei[i + r]
                                        s0 += pi[q, r, 0] * v
                                        s1 += pi[q, r, 1] * v
                                        s2 += pi[q, r, 2] * v
                    i = 3 * (a + gx * (b + gy * c))
                    aus[i], aus[i + 1], aus[i + 2] = s0, s1, s2


def _pruefe(x: np.ndarray, aus: np.ndarray, form: tuple[int, int]) -> None:
    if x.shape != (form[1],) or aus.shape != (form[0],):
        raise ValueError(
            f"Vektor und Ergebnisfeld müssen {form[1]} und {form[0]} Werte haben, angegeben sind "
            f"{x.shape} und {aus.shape}."
        )
    if x.dtype != aus.dtype or x.dtype not in (np.float32, np.float64):
        raise ValueError(
            "Vektor und Ergebnisfeld brauchen denselben Zahlentyp float32 oder float64, "
            f"angegeben sind {x.dtype} und {aus.dtype}."
        )


class Uebertragung:
    """Die Prolongation M Π P0 der feinsten Stufe; `T` ist die Restriktion."""

    def __init__(
        self,
        abmessungen: tuple[int, int, int],
        gesperrt: np.ndarray,
        schraeg: tuple[np.ndarray, np.ndarray] | None,
    ) -> None:
        """
        Args:
            abmessungen: (nelx, nely, nelz) des feinen Gitters.
            gesperrt: bool je feinem Freiheitsgrad, die Lager.
            schraeg: Schräge Sperren (Knoten, Projektoren Q) oder None.
        """
        if not _NUMBA:
            raise ValueError("Die Übertragung ohne Matrix braucht Numba.")
        self._nn = tuple(int(n) + 1 for n in abmessungen)
        self._gn = tuple(n // 2 + 1 for n in self._nn)
        self.shape = (3 * int(np.prod(self._nn)), 3 * int(np.prod(self._gn)))
        gesperrt = np.asarray(gesperrt, dtype=bool)
        if gesperrt.shape != (self.shape[0],):
            raise ValueError(
                f"Die Sperrmaske muss die Form ({self.shape[0]},) haben, angegeben ist "
                f"{gesperrt.shape}."
            )
        self._frei = (~gesperrt).view(np.uint8)
        # Je Knoten die Nummer seiner schrägen Sperre oder -1; ohne Sperren leer.
        self._nummer = np.empty(0, dtype=np.int32)
        self._pi = np.empty((0, 3, 3))
        self._knoten = np.empty(0, dtype=np.int64)
        if schraeg is not None and np.asarray(schraeg[0]).size:
            self._knoten = np.asarray(schraeg[0], dtype=np.int64)
            self._pi = np.eye(3)[None] - np.asarray(schraeg[1], dtype=np.float64)
            self._nummer = np.full(self.shape[0] // 3, -1, dtype=np.int32)
            self._nummer[self._knoten] = np.arange(self._knoten.size)

    @property
    def T(self) -> Restriktion:  # noqa: N802 - Name wie bei scipy
        return Restriktion(self)

    def _werte(self, typ: np.dtype) -> tuple[np.ndarray, np.ndarray, np.generic]:
        """Projektoren, Gewichte nach Zahl der ungeraden Richtungen und die Null, in `typ`."""
        gewicht = np.array([1.0, 0.5, 0.25, 0.125], dtype=typ)
        return self._pi.astype(typ, copy=False), gewicht, typ.type(0.0)

    def mal(self, x: np.ndarray, aus: np.ndarray) -> np.ndarray:
        """Grob nach fein, in das Feld `aus`."""
        _pruefe(x, aus, self.shape)
        pi, gewicht, null = self._werte(x.dtype)
        _fein_aus_grob(x, self._frei, self._nummer, pi, *self._nn, gewicht, null, aus)
        return aus

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        return self.mal(x, np.empty(self.shape[0], dtype=x.dtype))

    def tote_grobfreiheitsgrade(self) -> np.ndarray:
        """bool je Grob-Freiheitsgrad: seine Spalte ist leer (nur gesperrte Feinknoten)."""
        betrag = self._frei.astype(np.float64)
        betrag.reshape(-1, 3)[self._knoten] = np.abs(self._pi).sum(axis=1)
        leer = np.empty(0, dtype=np.int32)
        summe = np.empty(self.shape[1])
        pi, gewicht, null = self._werte(summe.dtype)
        _grob_aus_fein(betrag, self._frei, leer, pi, *self._nn, gewicht, null, summe)
        return summe == 0.0

    def zeilen(self, dofs: np.ndarray) -> sp.csr_matrix:
        """Die Zeilen `dofs` als Matrix, ohne gespeicherte Nullen, Spalten aufsteigend."""
        dofs = np.asarray(dofs, dtype=np.int64)
        knoten, richtung = dofs // 3, dofs % 3
        nnx, nny, _ = self._nn
        lage = (knoten % nnx, (knoten // nnx) % nny, knoten // (nnx * nny))
        block = np.eye(3)[richtung]
        if self._nummer.size:
            nummer = self._nummer[knoten]
            an = nummer >= 0
            block[an] = self._pi[nummer[an], richtung[an]]
        block *= self._frei[dofs][:, None]
        # Je Zeile acht Plätze (z, y, x aufsteigend); bei gerader Lage ist der zweite leer.
        spalten = np.zeros((dofs.size, 8), dtype=np.int64)
        werte = np.ones((dofs.size, 8))
        for platz in range(8):
            versatz = (platz & 1, (platz >> 1) & 1, platz >> 2)
            schritt = 1
            for p, v, g in zip(lage, versatz, self._gn, strict=True):
                spalten[:, platz] += schritt * (p // 2 + v)
                werte[:, platz] *= np.where(p % 2 == 1, 0.5, 1.0 - v)
                schritt *= g
        daten = werte[:, :, None] * block[:, None, :]
        da = daten != 0.0
        zeiger = np.concatenate([[0], np.cumsum(da.sum(axis=(1, 2)))])
        indizes = (3 * spalten[:, :, None] + np.arange(3))[da]
        return sp.csr_matrix((daten[da], indizes, zeiger), shape=(dofs.size, self.shape[1]))

    def tocsr(self) -> sp.csr_matrix:
        """Die ganze Matrix (für Tests und Messungen; sie zu vermeiden ist der Zweck)."""
        return self.zeilen(np.arange(self.shape[0]))

    def speicher_bytes(self) -> int:
        felder = (self._frei, self._nummer, self._pi, self._knoten)
        return sum(int(f.nbytes) for f in felder)


class Restriktion:
    """Die Transponierte einer `Uebertragung`; sie hält nichts Eigenes."""

    def __init__(self, prolongation: Uebertragung) -> None:
        self.T = prolongation
        self.shape = prolongation.shape[::-1]

    def mal(self, x: np.ndarray, aus: np.ndarray) -> np.ndarray:
        """Fein nach grob, in das Feld `aus`."""
        _pruefe(x, aus, self.shape)
        p = self.T
        pi, gewicht, null = p._werte(x.dtype)
        _grob_aus_fein(x, p._frei, p._nummer, pi, *p._nn, gewicht, null, aus)
        return aus

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        return self.mal(x, np.empty(self.shape[0], dtype=x.dtype))

    def tocsr(self) -> sp.csr_matrix:
        return self.T.tocsr().T.tocsr()

    def speicher_bytes(self) -> int:
        return 0
