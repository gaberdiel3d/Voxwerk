# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der C-Feinkern unter Intel SDE: Wahl und Ergebnis auf vorgespielten Intel-Prozessoren.

Intel SDE (Software Development Emulator, 10.17, Intel Simplified Software License, nur
Entwicklung) spielt die CPUID eines Prozessors vor und bricht bei jedem Befehl ab, den er nicht
kennt (chip-check). Arbeitsstand 19.12.2026.

Unter Windows lässt sich ein Prozessor ohne AVX2 nur mit `-chip_check_image feinkern.dll`
prüfen: Die Microsoft-Laufzeit (VCRUNTIME140 `memmove`) nimmt sonst schon bei `print(1)` den
AVX-Weg des echten Prozessors und SDE bricht ab, bevor Voxwerk läuft. Gegenprobe: den C-Kern auf
`-snb` erzwingen, dann schlägt SDE in feinkern.dll an.

Aufruf (Git Bash, eigener Numba-Cache je Prozessor):
    MSYS_NO_PATHCONV=1 NUMBA_CACHE_DIR=<leerer Ordner> PYTHONPATH=src \\
        sde.exe -hsw [-chip_check_image feinkern.dll] -- python spikes/feinkern_sde.py
"""

from __future__ import annotations

import time

import llvmlite.binding as llvm
import numpy as np
from numba import parallel_chunksize

from voxwerk.fem import feinkern
from voxwerk.fem import matrixfrei as mf
from voxwerk.fem.feinkern_messung import testgitter


def haupt() -> None:
    start = time.perf_counter()
    merkmale = llvm.get_host_cpu_features()
    print(
        "LLVM:",
        llvm.get_host_cpu_name(),
        "avx2",
        merkmale.get("avx2"),
        "fma",
        merkmale.get("fma"),
        "avx512f",
        merkmale.get("avx512f"),
    )
    kern = feinkern.waehle()
    print("Feinkern:", feinkern.feinkern_info())
    fehler = 0
    for abm in ((13, 9, 8), (21, 6, 11)):
        ke, s, fm, x, liste = testgitter(abm)
        rng = np.random.default_rng(1)
        for knoten in (liste, rng.permutation(liste)):
            for typ, numba_kern, grenze in (
                (np.float64, mf._produkt, 1e-12),
                (np.float32, mf._produkt_einfach, 1e-5),
            ):
                xx, kk, ss, ff = (np.ascontiguousarray(v, dtype=typ) for v in (x, ke, s, fm))
                y_n = np.empty(x.size, typ)
                y_c = np.empty(x.size, typ)
                with parallel_chunksize(1):
                    numba_kern(xx, y_n, kk, ss, ff, *abm, typ(1.5), knoten, 64, typ(0))
                    if kern.art == "c":
                        feinkern.produkt_c(kern, xx, y_c, kk, ss, ff, *abm, 1.5, knoten, 64)
                if kern.art != "c":
                    continue
                lebend = np.zeros(x.size, dtype=bool)
                lebend.reshape(-1, 3)[knoten] = True
                bezug = np.abs(y_n[lebend]).max()
                abw = np.abs(y_c[lebend].astype(float) - y_n[lebend]).max() / bezug
                fehler += abw > grenze
                print(f"  {abm} {typ.__name__:8s} rel. Abw. {abw:.1e}")
    dauer = time.perf_counter() - start
    print("ERGEBNIS", "ok" if fehler == 0 else f"{fehler} Fehler", f"{dauer:.0f} s")


if __name__ == "__main__":
    haupt()
