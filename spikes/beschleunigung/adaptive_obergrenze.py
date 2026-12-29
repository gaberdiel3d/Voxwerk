"""Wie viel hängt am Fontblock überhaupt an der feinsten Stufe? (Obergrenze für Versuch 2)

Aufruf: python spikes/beschleunigung/adaptive_obergrenze.py ORDNER NUMMER
Misst einen CG-Schritt ganz und den Teil ab der ersten groben Stufe; der Rest ist alles, was ein
gemischtes Gitter höchstens sparen kann. Dazu die Bytes, die an der feinsten Stufe hängen.
"""

import sys
import time
from pathlib import Path

import numpy as np
from numba import njit, prange

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.operator import erzeuge_operator, simp_skalierung
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.material import steifigkeit


def median_ms(f, n: int = 25) -> float:
    zeiten = []
    for _ in range(n):
        t0 = time.perf_counter()
        f()
        zeiten.append(time.perf_counter() - t0)
    return 1e3 * float(np.median(zeiten))


def nbytes(a: object) -> int:
    """Bytes einer CSR-Matrix, auch in der Hülle von `fem/parallel.py`."""
    m = mg._als_csr(a)
    return m.data.nbytes + m.indices.nbytes + m.indptr.nbytes


@njit(parallel=True, cache=True)
def fein_aus_grob(grob, frei, nnx, nny, nnz, aus):
    """P x ohne Matrix: trilinear aus dem groben Gitter, null an gesperrten Freiheitsgraden."""
    gx, gy = nnx // 2 + 1, nny // 2 + 1
    for z in prange(nnz):
        for y in range(nny):
            for x in range(nnx):
                n = x + nnx * (y + nny * z)
                w = 1.0 / ((1 + (x & 1)) * (1 + (y & 1)) * (1 + (z & 1)))
                for r in range(3):
                    summe = np.float32(0.0)
                    for c in range(z // 2, (z + 1) // 2 + 1):
                        for b in range(y // 2, (y + 1) // 2 + 1):
                            for a in range(x // 2, (x + 1) // 2 + 1):
                                summe += grob[3 * (a + gx * (b + gy * c)) + r]
                    aus[3 * n + r] = summe * np.float32(w) * frei[3 * n + r]


@njit(parallel=True, cache=True)
def grob_aus_fein(fein, frei, nnx, nny, nnz, gx, gy, gz, aus):
    """P^T x ohne Matrix."""
    for c in prange(gz):
        for b in range(gy):
            for a in range(gx):
                s0 = s1 = s2 = np.float32(0.0)
                for z in range(max(0, 2 * c - 1), min(nnz, 2 * c + 2)):
                    for y in range(max(0, 2 * b - 1), min(nny, 2 * b + 2)):
                        for x in range(max(0, 2 * a - 1), min(nnx, 2 * a + 2)):
                            i = 3 * (x + nnx * (y + nny * z))
                            w = np.float32(1.0 / ((1 + (x & 1)) * (1 + (y & 1)) * (1 + (z & 1))))
                            s0 += w * fein[i] * frei[i]
                            s1 += w * fein[i + 1] * frei[i + 1]
                            s2 += w * fein[i + 2] * frei[i + 2]
                i = 3 * (a + gx * (b + gy * c))
                aus[i], aus[i + 1], aus[i + 2] = s0, s1, s2


ordner = Path(sys.argv[1])
a = baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml")).aufgabe
leer = np.asarray(a.zonen.leer)
op = erzeuge_operator(
    a.gitter, steifigkeit(a.material.steifigkeit), a.gesperrte_dofs, a.federn, aktiv=~leer
)
rho = np.load(ordner / f"dichte_{int(sys.argv[2]):03d}.npy").astype(np.float64)
s = simp_skalierung(rho)
k = op.zusammenbauen_matrixfrei(s)
loeser = mg.MehrgitterLoeser(k, s, op.mehrgitterstruktur(), op.knotenkoordinaten(), 1e-4)
f = np.asarray(a.lastfaelle[0].kraft_bei(rho), float)
loeser.solve(f)
h, felder = loeser._hierarchie, loeser._felder
r = np.random.default_rng(0).standard_normal(op.ndof).astype(np.float32)
r1 = np.asarray(h.restriktionen[0] @ r)
zyklus = median_ms(lambda: mg._stufe(h, 0, r, mg.TSCHEBYSCHOW_GRAD, 1, felder))
ab_eins = median_ms(lambda: mg._stufe(h, 1, r1, mg.TSCHEBYSCHOW_GRAD, 1, felder))
t0 = time.perf_counter()
loeser.solve(f)
schritt = 1e3 * (time.perf_counter() - t0) / loeser.iterationen
aus = np.empty(op.ndof, np.float32)
produkt = median_ms(lambda: h.matrizen[0].mal(r, aus))
print(f"CG-Schritt {schritt:.0f} ms, Zyklus {zyklus:.0f} ms, davon ab Stufe 1 {ab_eins:.0f} ms")
print(f"sechs f32-Produkte der feinsten Stufe {6 * produkt:.0f} ms")
print(f"höchstens sparbar: {100 * (1 - ab_eins / schritt):.0f} % eines Schritts")
struktur = op.mehrgitterstruktur()
p, q = mg._prolongationen_der(struktur)[0], mg._restriktionen_der(struktur)[0]
uebertragung = nbytes(p) + nbytes(q) + nbytes(h.prolongationen[0]) + nbytes(h.restriktionen[0])
vektoren = sum(v.nbytes for v in (felder[0].r, felder[0].d, felder[0].q, felder[0].x))
vektoren += loeser._r_zyklus.nbytes + loeser._z.nbytes + 5 * 8 * op.ndof
fest = k.speicher_bytes() + h.matrizen[0].speicher_bytes() + h.diagonalen_inv[0].nbytes
mb = 2.0**20
print(
    f"an der feinsten Stufe: Übertragungen {uebertragung / mb:.0f} MB, Vektoren "
    f"{vektoren / mb:.0f} MB, Felder {fest / mb:.0f} MB"
)

# Die beiden Übertragungen der feinsten Stufe: heute als Matrix, zum Vergleich ohne Matrix.
g = a.gitter
nn = (g.nelx + 1, g.nely + 1, g.nelz + 1)
grobe = tuple(mg._grob(n - 1) + 1 for n in nn)
frei = (np.asarray(k._fm) > 0).astype(np.float32)
x1 = np.random.default_rng(1).standard_normal(r1.size).astype(np.float32)
hoch, runter = np.empty(op.ndof, np.float32), np.empty(r1.size, np.float32)
fein_aus_grob(x1, frei, *nn, hoch)
grob_aus_fein(r, frei, *nn, *grobe, runter)
soll_hoch, soll_runter = h.prolongationen[0] @ x1, h.restriktionen[0] @ r
print(
    f"Probe ohne Matrix: P {np.abs(hoch - soll_hoch).max():.0e}, "
    f"P' {np.abs(runter - soll_runter).max():.0e}"
)
print(
    f"P: Matrix {median_ms(lambda: mg._mal(h.prolongationen[0], x1, hoch)):.1f} ms, ohne "
    f"{median_ms(lambda: fein_aus_grob(x1, frei, *nn, hoch)):.1f} ms;  P': Matrix "
    f"{median_ms(lambda: h.restriktionen[0] @ r):.1f} ms, ohne "
    f"{median_ms(lambda: grob_aus_fein(r, frei, *nn, *grobe, runter)):.1f} ms"
)
