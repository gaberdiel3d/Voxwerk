"""messung_faltung_fft.py

Messskript der Beschleunigungsreihe vom 17.11.2026 (Ergebnisse: docs/beschleunigung_und_speicher.md,
docs/arbeitsstand.md). Spike, kein Produktcode; Aufruf siehe Quelltext. Pfade auf Eingabedateien
(Checkpoints, Konfiguration test1_1mm.yaml) stammen aus dem Arbeitsordner der Sitzung und sind
anzupassen.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise, kein Produktcode

import time, numpy as np
from scipy.ndimage import convolve
from scipy.signal import fftconvolve

rng = np.random.default_rng(1)


def med(f, n=5):
    t = []
    for _ in range(n):
        a = time.perf_counter()
        f()
        t.append(time.perf_counter() - a)
    return sorted(t)[len(t) // 2] * 1e3


gitter = [(6, 6, 6), (8, 10, 12), (10, 16, 20), (15, 20, 30), (15, 40, 78), (27, 77, 153)]
kerne = [
    (1, 3, 3),
    (3, 3, 3),
    (3, 5, 5),
    (3, 11, 11),
    (3, 21, 21),
    (3, 41, 41),
    (11, 11, 11),
    (21, 21, 21),
]
print(
    f"{'Gitter':>12} {'Kern':>10} {'Elemente':>9} {'direkt ms':>10} {'FFT ms':>8} {'Faktor':>7}  Abw."
)
for g in gitter:
    f = rng.random(g)
    for k in kerne:
        kern = rng.random(k)
        if kern.size * f.size > 4e9:
            continue
        d = convolve(f, kern, mode="constant", cval=0.0)
        s = fftconvolve(f, kern, mode="same")
        td = med(
            lambda: convolve(f, kern, mode="constant", cval=0.0),
            3 if kern.size * f.size > 5e8 else 7,
        )
        tf = med(lambda: fftconvolve(f, kern, mode="same"), 7)
        print(
            f"{str(g):>12} {str(k):>10} {f.size:>9} {td:>10.3f} {tf:>8.3f} {td / tf:>7.2f}  {np.max(np.abs(d - s)) / np.max(np.abs(d)):.1e}",
            flush=True,
        )
