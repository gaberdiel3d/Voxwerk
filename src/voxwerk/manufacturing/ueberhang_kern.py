# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Numba-Kern fuer Gleichung (14) des Ueberhangfilters (01.12.2026).

**Warum.** Der NumPy-Weg (`Ueberhangfilter._smax_rueckwaerts`) legt je Fenster einen Stapel aus
allen Versaetzen an -- bei 60 Grad bis zu 143 Felder je Schicht -- und rechnet darauf Quotient und
Potenzkette. Gemessen am Fontblock (30.11.2026): Rueckweg 3,7 s je Aufruf bei 60 Grad, 0,2 s bei
45 Grad. Der Kern rechnet je Zelle in einem Zug und legt keinen Stapel an.

**Dieselben Operationen in derselben Reihenfolge** wie der NumPy-Weg, je Zelle:

1. Quelle c: Terme t_k = xi(c + v_k) + shift (ausserhalb des Gitters nur shift), M = max |t_k|,
   S = Summe (t_k/M)^P in Versatzreihenfolge, Vorfaktor M^(P/q-1) S^(1/q-1) (null, wo M = 0),
   Gewicht ((g P) / q) * Vorfaktor.
2. Ziel s: fuer k in Versatzreihenfolge, c = s - v_k im Gitter:
   lam(s) += Gewicht(c) * (t/M(c))^(P-1), mit t = xi(s) + shift.

Die ganzzahligen Potenzen laufen ueber dieselbe binaere Kette wie `_hoch_mehrere` (Quadrate von
unten, gesetzte Bits von unten nach oben aufmultipliziert). Damit ist das Ergebnis bitgleich,
solange `pow` fuer den Vorfaktor bei NumPy und Numba dasselbe gibt; die Tests pruefen 1e-13.
Jede Zielzelle wird von genau einem Faden geschrieben: Das Ergebnis haengt nicht von der Zahl
der Faeden ab.
"""

from __future__ import annotations

import numpy as np

from voxwerk.core.rechenkern import NUMBA_DA

if NUMBA_DA:
    from numba import njit, prange

    @njit(cache=True, inline="always")
    def _hoch(u, n, e):  # pragma: no cover - laeuft kompiliert
        """u^e; mit n > 0 ueber die Kette aus `_hoch_mehrere`, sonst `pow`."""
        if n <= 0:
            return u**e
        quadrat = u
        erster = 0.0
        ergebnis = 0.0
        hat_erster = False
        hat_ergebnis = False
        while n:
            if n & 1:
                if not hat_erster:
                    erster = quadrat
                    hat_erster = True
                elif not hat_ergebnis:
                    ergebnis = erster * quadrat
                    hat_ergebnis = True
                else:
                    ergebnis = ergebnis * quadrat
            n >>= 1
            if n:
                quadrat = quadrat * quadrat
        return ergebnis if hat_ergebnis else erster

    @njit(parallel=True, cache=True)
    def _smax_rueckwaerts_kern(
        unten, dy, dx, shift, p, q, n_p, n_p1, e_teiler, e_summe, ableitungen, aus
    ):  # pragma: no cover - laeuft kompiliert
        ny, nx = unten.shape
        n_v = dy.size
        n_a = ableitungen.shape[0]
        teiler = np.empty((ny, nx))
        gewicht = np.empty((n_a, ny, nx))
        p_1 = p - 1.0
        # 1) Je Quelle: groesster Betrag, normierte Summe, Vorfaktor, Gewicht.
        for y in prange(ny):
            for x in range(nx):
                m = 0.0
                for k in range(n_v):
                    yy = y + dy[k]
                    xx = x + dx[k]
                    t = shift
                    if 0 <= yy < ny and 0 <= xx < nx:
                        t = unten[yy, xx] + shift
                    if abs(t) > m:
                        m = abs(t)
                gilt = m > 0.0
                tm = m if gilt else 1.0
                summe = 0.0
                for k in range(n_v):
                    yy = y + dy[k]
                    xx = x + dx[k]
                    t = shift
                    if 0 <= yy < ny and 0 <= xx < nx:
                        t = unten[yy, xx] + shift
                    summe = summe + _hoch(t / tm, n_p, p)
                vorfaktor = 0.0
                if gilt:
                    vorfaktor = tm**e_teiler * summe**e_summe
                teiler[y, x] = tm
                for a in range(n_a):
                    gewicht[a, y, x] = ableitungen[a, y, x] * p / q * vorfaktor
        # 2) Je Ziel: einsammeln in Versatzreihenfolge.
        for y in prange(ny):
            for x in range(nx):
                t = unten[y, x] + shift
                for a in range(n_a):
                    aus[a, y, x] = 0.0
                for k in range(n_v):
                    cy = y - dy[k]
                    cx = x - dx[k]
                    if 0 <= cy < ny and 0 <= cx < nx:
                        anteil = _hoch(t / teiler[cy, cx], n_p1, p_1)
                        for a in range(n_a):
                            aus[a, y, x] = aus[a, y, x] + gewicht[a, cy, cx] * anteil


def ganzer_exponent(exponent: float, groesster: int) -> int:
    """Der Exponent als ganze Zahl fuer die Kette, oder 0 fuer `pow` (wie `_hoch_mehrere`)."""
    n = int(exponent)
    return n if n == exponent and 2 <= n <= groesster else 0


def smax_rueckwaerts(
    unten: np.ndarray,
    versaetze: np.ndarray,
    shift: float,
    p: float,
    q: float,
    ableitungen: list[np.ndarray],
    groesster_exponent: int,
) -> list[np.ndarray]:
    """Gleichung (14) eines Fensters fuer alle Ableitungen; Herleitung im Modulkopf."""
    feld = np.ascontiguousarray(unten, dtype=np.float64)
    v = np.ascontiguousarray(versaetze, dtype=np.int64).reshape(-1, 2)
    stapel = np.ascontiguousarray(np.stack(ableitungen), dtype=np.float64)
    aus = np.empty_like(stapel)
    _smax_rueckwaerts_kern(
        feld,
        np.ascontiguousarray(v[:, 0]),
        np.ascontiguousarray(v[:, 1]),
        float(shift),
        float(p),
        float(q),
        ganzer_exponent(p, groesster_exponent),
        ganzer_exponent(p - 1.0, groesster_exponent),
        p / q - 1.0,
        1.0 / q - 1.0,
        stapel,
        aus,
    )
    return list(aus)
