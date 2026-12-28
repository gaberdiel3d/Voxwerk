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

## C-Feinkern

Dasselbe Produkt rechnet, wo es geht, der C-Kern mit AVX2 (`fem/feinkern.py`, 19.12.2026); der
Numba-Kern hier bleibt der Ersatz und der Vergleich. Gewählt wird beim Bau der Matrix.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import scipy.sparse as sp

from voxwerk.fem import feinkern
from voxwerk.fem.schraeg import Sperren, gesperrter_anteil, sperrdiagonale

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

    def _produkt_quelle(
        x, y, ke, s, fm, nx, ny, nz, bcdiag, knoten, block, null
    ):  # pragma: no cover
        """Das Produkt fuer die Knoten der Liste (Herleitung oben; feste Summenreihenfolge).

        Die Maskierung `x * fm` geschieht beim Einsammeln (dieselben Werte wie das fruehere Feld
        `xm`); das spart ein eigenes, einfaedig gerechnetes Feld mit allen Freiheitsgraden.
        `null` ist die Null im Zahlentyp von `x`: Die Summen laufen in diesem Typ (float32 im
        Vorkonditionierer, `MatrixfreieMatrix.einfach`).
        """
        nnx = nx + 1
        nny = ny + 1
        nl = knoten.size
        nbloecke = (nl + block - 1) // block
        for b in prange(nbloecke):
            ue = np.empty(24, dtype=x.dtype)
            k0 = b * block
            k1 = min(nl, k0 + block)
            for kk in range(k0, k1):
                n = knoten[kk]
                ix = n % nnx
                t = n // nnx
                iy = t % nny
                iz = t // nny
                a0 = null
                a1 = null
                a2 = null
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
                                ue[3 * m] = x[3 * nm] * fm[3 * nm]
                                ue[3 * m + 1] = x[3 * nm + 1] * fm[3 * nm + 1]
                                ue[3 * m + 2] = x[3 * nm + 2] * fm[3 * nm + 2]
                            r0 = 3 * ((1 - cx) + 2 * (1 - cy) + 4 * (1 - cz))
                            b0 = null
                            b1 = null
                            b2 = null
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

    _produkt = njit(parallel=True, cache=True)(_produkt_quelle)
    """Doppelte Genauigkeit ohne fastmath: bitgleich und unabhängig von der Threadzahl."""

    _produkt_einfach = njit(parallel=True, fastmath=True, cache=True)(_produkt_quelle)
    """Einfache Genauigkeit für den Vorkonditionierer. `fastmath` lässt den Übersetzer die Summen
    umordnen und in Vektorbefehle legen; die Reihenfolge steht beim Übersetzen fest, das Ergebnis
    bleibt also unabhängig von der Threadzahl. Gemessen am Fontblock-Gitter (80 x 156 x 79,
    12 Threads, 13.12.2026): 39,9 ms je Produkt in float64, 46,5 ms in float32 ohne, 32,6 ms mit
    fastmath."""

    @njit(parallel=True, cache=True)
    def _tote_knoten(x, y, bcdiag, knoten):  # pragma: no cover - Numba
        """y = bcdiag * x an den Knoten der Liste (tote Knoten: nur gesperrte Freiheitsgrade)."""
        for kk in prange(knoten.size):
            i0 = 3 * knoten[kk]
            y[i0] = bcdiag * x[i0]
            y[i0 + 1] = bcdiag * x[i0 + 1]
            y[i0 + 2] = bcdiag * x[i0 + 2]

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


def lebende_knoten(abmessungen: tuple[int, int, int], im_system: np.ndarray) -> np.ndarray | None:
    """Die Knoten mit mindestens einem Element im System (aufsteigend), oder None, wenn alle.

    Nur ueber diese muss das Produkt gehen: An den uebrigen haengt kein Element, ihre
    Freiheitsgrade sind tot (gesperrt) und ihr Ergebnis ist `bcdiag * x`.
    """
    nx, ny, nz = (int(a) for a in abmessungen)
    maske = np.asarray(im_system, dtype=bool).reshape(nz, ny, nx)
    if maske.all():
        return None
    knoten = np.zeros((nz + 1, ny + 1, nx + 1), dtype=bool)
    for cz in (0, 1):
        for cy in (0, 1):
            for cx in (0, 1):
                knoten[cz : cz + nz, cy : cy + ny, cx : cx + nx] |= maske
    return np.flatnonzero(knoten.ravel()).astype(np.int64)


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
        lebende_knoten: Siehe `lebende_knoten`; mit ihr geht das Produkt nur über diese Knoten
            (25.11.2026, Wandwinkel2: 43 % der Knoten). Alle anderen müssen nur tote
            Freiheitsgrade haben (Freimaske null), sonst ist es ein Fehler. None: alle Knoten.
        schraeg: Schräge Sperren (`fem/schraeg.py`) oder None. Das Produkt ist dann
            Π K Π x + B Q x mit B = `sperrdiagonale`; die Freiheitsgrade der Sperrknoten sind in
            `freimaske` frei.
        schraeg_bloecke: Die Diagonalblöcke K_nn an den Sperrknoten, Form (m, 3, 3); nur mit
            `schraeg`.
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
        lebende_knoten: np.ndarray | None = None,
        schraeg: Sperren | None = None,
        schraeg_bloecke: np.ndarray | None = None,
    ) -> None:
        if not NUMBA_DA:
            raise ValueError(
                "Der matrixfreie Feinoperator braucht Numba. Installation: "
                'pip install "voxwerk[schnell]".'
            )
        self._nx, self._ny, self._nz = (int(a) for a in abmessungen)
        self._ke = np.ascontiguousarray(elementmatrix, dtype=np.float64)
        self._s = np.ascontiguousarray(skalierung, dtype=np.float64)
        self._fm = np.ascontiguousarray(freimaske, dtype=np.float64)
        self._bcdiag = float(bcdiag)
        self._feder_dofs = feder_dofs
        self._feder_k = feder_k
        if (schraeg is None) != (schraeg_bloecke is None):
            raise ValueError("Schräge Sperren und ihre Diagonalblöcke gehören zusammen.")
        self._schraeg = schraeg
        self._schraeg_bloecke = schraeg_bloecke
        self._schraeg_b = None if schraeg_bloecke is None else sperrdiagonale(schraeg_bloecke)
        self._zu_csr = zu_csr
        ndof = 3 * (self._nx + 1) * (self._ny + 1) * (self._nz + 1)
        self.shape = (ndof, ndof)
        self.dtype = np.dtype(np.float64)
        self._diag: np.ndarray | None = None
        self._kern = feinkern.waehle()
        self.lebende_knoten = None
        self._liste = np.arange(ndof // 3, dtype=np.int64)
        self._tote = np.zeros(0, dtype=np.int64)
        if lebende_knoten is not None:
            liste = np.ascontiguousarray(lebende_knoten, dtype=np.int64)
            if liste.size and (liste.min() < 0 or liste.max() >= ndof // 3):
                # Der C-Kern liest mit rohen Zeigern: Ein Knoten außerhalb wäre ein Speicherfehler.
                raise ValueError(
                    "Die Liste der lebenden Knoten enthält Knoten außerhalb des Gitters."
                )
            tot = np.ones(ndof // 3, dtype=bool)
            tot[liste] = False
            if np.any(self._fm.reshape(-1, 3)[tot] != 0.0):
                raise ValueError(
                    "Ein Knoten ohne Element hat einen freien Freiheitsgrad; er müsste tot sein. "
                    "Das Produkt über die lebenden Knoten allein wäre dann falsch."
                )
            self.lebende_knoten = liste
            self._liste = liste
            self._tote = np.flatnonzero(tot).astype(np.int64)

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        return self.mal(x, np.empty(self.shape[0], dtype=np.float64))

    def mal(self, x: np.ndarray, aus: np.ndarray) -> np.ndarray:
        """`K @ x` in das Feld `aus` (float64, zusammenhängend, nicht `x`)."""
        wert = np.ascontiguousarray(x, dtype=np.float64)
        if wert.shape != (self.shape[0],):
            raise ValueError(
                f"Der Vektor muss die Form ({self.shape[0]},) haben, angegeben ist {wert.shape}."
            )
        y = aus
        if self._schraeg is not None:
            # Π x an Ort und Stelle: nur die Sperrknoten ändern sich, danach werden sie
            # zurückgesetzt (bitgleich). Eine Kopie des ganzen Vektors kostete am U-Halter 1,2 mm
            # 1,8 s je Lösung (12.12.2026).
            if not (wert.flags.c_contiguous and wert.flags.writeable):
                wert = wert.copy()
            knoten = self._schraeg[0]
            bloecke = wert.reshape(-1, 3)
            urspruenglich = bloecke[knoten]
            qx = np.einsum("mij,mj->mi", self._schraeg[1], urspruenglich)
            bloecke[knoten] = urspruenglich - qx
        # Tote Knoten (Freimaske null): `bcdiag * x`; die lebenden schreibt der Kern.
        if self._tote.size:
            _tote_knoten(wert, y, self._bcdiag, self._tote)
        with numba.parallel_chunksize(1):
            if self._kern.art == "c":
                feinkern.produkt_c(
                    self._kern,
                    wert,
                    y,
                    self._ke,
                    self._s,
                    self._fm,
                    self._nx,
                    self._ny,
                    self._nz,
                    self._bcdiag,
                    self._liste,
                    KNOTEN_BLOCK,
                )
            else:
                _produkt(
                    wert,
                    y,
                    self._ke,
                    self._s,
                    self._fm,
                    self._nx,
                    self._ny,
                    self._nz,
                    self._bcdiag,
                    self._liste,
                    KNOTEN_BLOCK,
                    0.0,
                )
        if self._feder_dofs.size:
            y[self._feder_dofs] += self._feder_k * wert[self._feder_dofs]
        if self._schraeg is not None:
            bloecke[knoten] = urspruenglich
            # Π (K Π x) + b Q x an den Sperrknoten
            y.reshape(-1, 3)[knoten] += self._schraeg_b[:, None] * qx - gesperrter_anteil(
                y, self._schraeg
            )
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
            if self._schraeg is not None:
                knoten, q = self._schraeg
                pi = np.eye(3)[None] - q
                block = pi @ self._schraeg_bloecke @ pi + self._schraeg_b[:, None, None] * q
                d.reshape(-1, 3)[knoten] = np.diagonal(block, axis1=1, axis2=2)
            self._diag = d
        return self._diag.copy()

    def sperrdaten(self) -> tuple[Sperren, np.ndarray] | None:
        """Die schrägen Sperren und ihre Knotenblöcke K_nn für `mehrgitter.sperrschranke`.

        None ohne schräge Sperren, und wenn eine Feder an einem Sperrknoten sitzt: Die Feder wirkt
        im Produkt auf Π x, dafür gilt die Schranke nicht ohne Weiteres.
        """
        if self._schraeg is None or self._schraeg_bloecke is None:
            return None
        knoten = self._schraeg[0]
        if self._feder_dofs.size and np.isin(self._feder_dofs // 3, knoten).any():
            return None
        return self._schraeg, self._schraeg_bloecke

    def einfach(self) -> EinfacheMatrixfreie:
        """Derselbe Operator in einfacher Genauigkeit für den Vorkonditionierer.

        Auch mit schrägen Sperren (Bolzenlager): Π K Π + B Q an den Sperrknoten rechnet dann
        ebenfalls in float32 (`EinfacheMatrixfreie`); CG und Residuum bleiben in float64.
        """
        return EinfacheMatrixfreie(self)

    def tocsr(self) -> sp.csr_matrix:
        """Dieselbe Matrix als CSR (für AMG); kostet einen Zusammenbau."""
        return self._zu_csr()

    def speicher_bytes(self) -> int:
        """Die Felder dieser Hülle (Skalierung, Masken, Diagonale)."""
        summe = int(self._s.nbytes + self._fm.nbytes + self._ke.nbytes)
        if self._diag is not None:
            summe += int(self._diag.nbytes)
        return summe


class EinfacheMatrixfreie:
    """`K x` in float32: der Feinoperator des Vorkonditionierers (`MatrixfreieMatrix.einfach`).

    Teilt Gitter, Knotenlisten und Federstellen mit dem Operator in doppelter Genauigkeit;
    Elementmatrix, Skalierung, Freimaske und Federsteifigkeiten liegen als float32-Kopie vor.
    Gelöst wird weiter gegen den Operator in doppelter Genauigkeit (CG, Residuum); dieser hier
    rechnet nur die Näherung M^-1 r, deren Fehler CG ausgleicht. Schräge Sperren wie in
    `MatrixfreieMatrix.__matmul__`, mit float32-Kopien der Projektoren und der Sperrdiagonale.
    """

    matrixfrei = True
    format = "matrixfrei"

    def __init__(self, doppelt: MatrixfreieMatrix) -> None:
        self._d = doppelt
        self._ke = doppelt._ke.astype(np.float32)
        self._s = doppelt._s.astype(np.float32)
        self._fm = doppelt._fm.astype(np.float32)
        self._bcdiag = np.float32(doppelt._bcdiag)
        self._feder_k = doppelt._feder_k.astype(np.float32)
        self._q = None if doppelt._schraeg is None else doppelt._schraeg[1].astype(np.float32)
        self._b = None if doppelt._schraeg_b is None else doppelt._schraeg_b.astype(np.float32)
        self.shape = doppelt.shape
        self.dtype = np.dtype(np.float32)

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        return self.mal(x, np.empty(self.shape[0], dtype=np.float32))

    def mal(self, x: np.ndarray, aus: np.ndarray) -> np.ndarray:
        """`K @ x` in das Feld `aus` (float32, zusammenhängend, nicht `x`)."""
        wert = np.ascontiguousarray(x, dtype=np.float32)
        if wert.shape != (self.shape[0],):
            raise ValueError(
                f"Der Vektor muss die Form ({self.shape[0]},) haben, angegeben ist {wert.shape}."
            )
        d = self._d
        y = aus
        if self._q is not None:
            # Π x an Ort und Stelle, danach zurück (wie in doppelter Genauigkeit).
            if not wert.flags.writeable:
                wert = wert.copy()
            knoten = d._schraeg[0]
            bloecke = wert.reshape(-1, 3)
            urspruenglich = bloecke[knoten]
            qx = np.einsum("mij,mj->mi", self._q, urspruenglich)
            bloecke[knoten] = urspruenglich - qx
        if d._tote.size:
            _tote_knoten(wert, y, self._bcdiag, d._tote)
        with numba.parallel_chunksize(1):
            if d._kern.art == "c":
                feinkern.produkt_c(
                    d._kern,
                    wert,
                    y,
                    self._ke,
                    self._s,
                    self._fm,
                    d._nx,
                    d._ny,
                    d._nz,
                    self._bcdiag,
                    d._liste,
                    KNOTEN_BLOCK,
                )
            else:
                _produkt_einfach(
                    wert,
                    y,
                    self._ke,
                    self._s,
                    self._fm,
                    d._nx,
                    d._ny,
                    d._nz,
                    self._bcdiag,
                    d._liste,
                    KNOTEN_BLOCK,
                    np.float32(0.0),
                )
        if d._feder_dofs.size:
            y[d._feder_dofs] += self._feder_k * wert[d._feder_dofs]
        if self._q is not None:
            bloecke[knoten] = urspruenglich
            yb = y.reshape(-1, 3)
            yb[knoten] += self._b[:, None] * qx - np.einsum("mij,mj->mi", self._q, yb[knoten])
        return y

    def speicher_bytes(self) -> int:
        """Die float32-Kopien (Skalierung, Freimaske, Elementmatrix, Federn, Sperren)."""
        sperren = 0 if self._q is None else self._q.nbytes + self._b.nbytes
        return int(
            self._s.nbytes + self._fm.nbytes + self._ke.nbytes + self._feder_k.nbytes + sperren
        )
