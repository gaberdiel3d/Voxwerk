# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Matrix-Vektor-Produkt mit Zeilenblöcken auf mehreren Threads.

**Warum Threads und keine Prozesse:** scipy gibt beim Matrix-Vektor-Produkt der
CSR-Matrix die GIL frei; die Blöcke rechnen also wirklich gleichzeitig, ohne
die Matrix zu kopieren und ohne neue Abhängigkeit.

**Warum bitgleich:** Jede Zeile des Produkts ist eine Summe in derselben
Reihenfolge wie im seriellen Produkt; ein Zeilenblock rechnet nur andere Zeilen.
Gemessen und geprüft (`tests/test_fem_parallel.py`): gleiche Bits wie `a @ x`.

**Gemessen** (Archivspike `spikes/archiv/loeser_feinabstimmung.py`, Variante thr,
1 mm): 1,76- bis 1,82-faches Produkt mit 3 bis 6 Threads (Bandbreite begrenzt,
mehr als 4 bringt nichts), 8,0 bis 13,8 % der Iteration. Die Blöcke sind
Ansichten auf `data` und `indices` der Matrix, kein zusätzlicher Speicher
außer den kleinen Zeigerfeldern.

**Konstanten (Programmkonstanten, im Konzept und im Bericht):**
`THREADS = 4`, `THREAD_SCHWELLE = 100 000` Zeilen. Unter der Schwelle kostet
das Verteilen mehr, als es spart; kleine Stufen des Mehrgitters bleiben seriell.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from functools import cache

import numpy as np
import scipy.sparse as sp

THREADS: int = 4
"""Zeilenblöcke und Arbeiter; gemessen: 3 bis 6 gleich gut, 4 gewählt."""

THREAD_SCHWELLE: int = 100_000
"""Erst ab so vielen Zeilen lohnt das Verteilen (Messung im Archivspike)."""


@cache
def _arbeiter() -> ThreadPoolExecutor:
    """Die Arbeiter-Threads, einmal angelegt und über alle Löser geteilt.

    Ein Pool je Iteration würde Threads je Aufruf starten. Der Pool trägt keine
    Daten; jeder Aufruf bringt seine eigenen Blöcke und sein eigenes Ergebnis mit.
    """
    return ThreadPoolExecutor(max_workers=THREADS, thread_name_prefix="matvec")


class ParallelCsr:
    """`A @ x` für eine CSR-Matrix, zeilenblockweise auf Threads.

    Bietet das, was die Mehrgitter-Bausteine von der Matrix brauchen: `@`,
    `shape`, `dtype`, `diagonal` sowie `data`, `indices` und `indptr` für die
    Speicherzählung.
    """

    def __init__(self, a: sp.csr_matrix, teile: int = THREADS) -> None:
        if teile < 1:
            raise ValueError(f"Die Zahl der Teile muss mindestens 1 sein, angegeben ist {teile}.")
        a = a if sp.issparse(a) and a.format == "csr" else sp.csr_matrix(a)
        n = a.shape[0]
        self.grenzen = np.linspace(0, n, teile + 1).astype(np.int64)
        # Ansichten auf data/indices statt Kopien: `a[r0:r1]` kopiert.
        self.bloecke: list[sp.csr_matrix] = []
        for i in range(teile):
            r0, r1 = int(self.grenzen[i]), int(self.grenzen[i + 1])
            p0, p1 = int(a.indptr[r0]), int(a.indptr[r1])
            block = sp.csr_matrix((r1 - r0, a.shape[1]), dtype=a.dtype)
            # Zuweisung statt Konstruktor: Der Konstruktor kopiert auch mit
            # copy=False (gemessen); so bleiben es Ansichten auf die Matrix.
            block.data = a.data[p0:p1]
            block.indices = a.indices[p0:p1]
            block.indptr = (a.indptr[r0 : r1 + 1] - p0).astype(a.indptr.dtype, copy=False)
            self.bloecke.append(block)
        self.shape = a.shape
        self.dtype = a.dtype
        self._a = a

    @property
    def data(self) -> np.ndarray:
        return self._a.data

    @property
    def indices(self) -> np.ndarray:
        return self._a.indices

    @property
    def indptr(self) -> np.ndarray:
        return self._a.indptr

    def diagonal(self) -> np.ndarray:
        return self._a.diagonal()

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        return self.mal(x, np.empty(self.shape[0], dtype=np.result_type(self.dtype, x.dtype)))

    def mal(self, x: np.ndarray, aus: np.ndarray) -> np.ndarray:
        """`A @ x` in das Feld `aus`."""

        def arbeit(i: int) -> None:
            aus[self.grenzen[i] : self.grenzen[i + 1]] = self.bloecke[i] @ x

        # `list` holt Ausnahmen aus den Threads an die Aufrufstelle.
        list(_arbeiter().map(arbeit, range(len(self.bloecke))))
        return aus


def parallelisiere(
    a: sp.csr_matrix, schwelle: int = THREAD_SCHWELLE
) -> sp.csr_matrix | ParallelCsr:
    """Hüllt `a` ein, wenn sie mehr als `schwelle` Zeilen hat; sonst unverändert.

    Eine Matrix, die keine CSR-Matrix ist (der matrixfreie Feinoperator, `fem/matrixfrei.py`),
    bringt ihre eigenen Threads mit und bleibt unverändert.
    """
    if not sp.issparse(a):
        return a
    if a.shape[0] > schwelle:
        return ParallelCsr(a)
    return a
