# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Messbefehl `voxwerk feinkern-test`: C-Feinkern gegen Numba auf dem Rechner des Nutzers.

## Wozu

Der C-Kern (`fem/feinkern.py`) ist nur auf einem Prozessor gemessen (AMD Zen 2, 19.12.2026). Wie
viel er auf Intel oder neueren AMD-Prozessoren bringt, zeigt nur ein echter Rechner; dieser
Befehl misst es in wenigen Sekunden und gibt eine Zeile zum Weitergeben aus.

## Was gemessen wird

Dasselbe Gitter wie im Spike: Fontblock-Größe 80 x 156 x 79 Elemente, zufällige Elementmatrix
(symmetrisch), etwa die Hälfte der Elemente leer in Kugeln, ein paar gesperrte Freiheitsgrade.
Je Kern und Zahlentyp ein Aufruf zum Aufwärmen, dann der Median aus `wiederholungen` Produkten.
Die Abweichung ist die größte Differenz zum Numba-Ergebnis an den lebenden Knoten, bezogen auf
dessen größten Betrag. Das Gitter ist mit festem Keim erzeugt, auf jedem Rechner gleich.
"""

from __future__ import annotations

import platform
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from voxwerk.fem import feinkern

ABMESSUNGEN = (80, 156, 79)
"""Fontblock-Gitter des Spikes (Arbeitsstand 18. und 19.12.2026)."""

LEERANTEIL = 0.52
WIEDERHOLUNGEN = 20
KEIM = 0


@dataclass(frozen=True)
class Messung:
    """Ergebnis von `messe`; Zeiten in ms je Produkt (Median)."""

    prozessor: str
    llvm_name: str
    avx2_fma: bool
    threads: int
    kern: str
    abmessungen: tuple[int, int, int]
    lebende_knoten: int
    numba_f64_ms: float
    numba_f32_ms: float
    c_f64_ms: float | None
    c_f32_ms: float | None
    abweichung_f64: float | None
    abweichung_f32: float | None


def prozessorname() -> str:
    """Der Handelsname des Prozessors, so gut das Betriebssystem ihn verrät."""
    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
            ) as schluessel:
                return str(winreg.QueryValueEx(schluessel, "ProcessorNameString")[0]).strip()
        except OSError:
            pass
    elif sys.platform.startswith("linux"):
        try:
            for zeile in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
                if zeile.startswith("model name"):
                    return zeile.split(":", 1)[1].strip()
        except OSError:
            pass
    elif sys.platform == "darwin":
        try:
            ergebnis = subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                capture_output=True,
                text=True,
                check=True,
            )
            return ergebnis.stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            pass
    return platform.processor() or platform.machine()


def testgitter(
    abmessungen: tuple[int, int, int] = ABMESSUNGEN, keim: int = KEIM
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Elementmatrix, Skalierung, Freimaske, Eingang und Liste der lebenden Knoten."""
    from voxwerk.fem.matrixfrei import lebende_knoten

    nx, ny, nz = abmessungen
    rng = np.random.default_rng(keim)
    a = rng.standard_normal((24, 24))
    ke = a @ a.T
    s = rng.uniform(0.001, 1.0, nx * ny * nz)
    gz, gy, gx = np.meshgrid(np.arange(nz), np.arange(ny), np.arange(nx), indexing="ij")
    leer = np.zeros((nz, ny, nx), dtype=bool)
    groesste = max(abmessungen)
    while leer.mean() < LEERANTEIL:
        mitte = rng.uniform([0, 0, 0], [nz, ny, nx])
        radius = rng.uniform(0.05, 0.2) * groesste
        leer |= (gz - mitte[0]) ** 2 + (gy - mitte[1]) ** 2 + (gx - mitte[2]) ** 2 < radius**2
    leer.ravel()[0] = False  # mindestens ein Element bleibt
    s[leer.ravel()] = 0.0
    nn = (nx + 1) * (ny + 1) * (nz + 1)
    liste = lebende_knoten(abmessungen, s != 0.0)
    if liste is None:
        liste = np.arange(nn, dtype=np.int64)
    fm = np.zeros(3 * nn)
    fm.reshape(-1, 3)[liste] = 1.0
    fm[rng.choice(3 * liste, min(300, liste.size))] = 0.0
    x = rng.standard_normal(3 * nn)
    return ke, s, fm, x, liste


def _median_ms(aufruf: Callable[[], None], wiederholungen: int) -> float:
    aufruf()
    zeiten = []
    for _ in range(wiederholungen):
        start = time.perf_counter()
        aufruf()
        zeiten.append(time.perf_counter() - start)
    return float(np.median(zeiten) * 1e3)


def messe(
    abmessungen: tuple[int, int, int] = ABMESSUNGEN,
    wiederholungen: int = WIEDERHOLUNGEN,
    keim: int = KEIM,
) -> Messung:
    """C-Kern und Numba-Kern auf dem Testgitter, in float64 und float32.

    Raises:
        ValueError: ohne Numba (dann gibt es keinen der beiden Kerne zu messen).
    """
    if not feinkern.NUMBA_DA:
        raise ValueError(
            'Der Feinkern-Test braucht Numba. Installation: pip install "voxwerk[schnell]".'
        )
    if wiederholungen < 1:
        raise ValueError(f"Wiederholungen müssen mindestens 1 sein, angegeben {wiederholungen}.")
    import llvmlite.binding as llvm
    import numba

    from voxwerk.fem import matrixfrei as mf

    nx, ny, nz = abmessungen
    ke, s, fm, x, liste = testgitter(abmessungen, keim)
    kern = feinkern.waehle()
    lebend = np.zeros(x.size, dtype=bool)
    lebend.reshape(-1, 3)[liste] = True
    zeiten: dict[str, float] = {}
    abweichungen: dict[str, float] = {}
    for name, typ in (("f64", np.float64), ("f32", np.float32)):
        xx, kk, ss, ff = (np.ascontiguousarray(f, dtype=typ) for f in (x, ke, s, fm))
        y_n = np.empty(x.size, dtype=typ)
        numba_kern = mf._produkt if typ is np.float64 else mf._produkt_einfach

        def numba_aufruf(xx=xx, kk=kk, ss=ss, ff=ff, y=y_n, numba_kern=numba_kern, typ=typ) -> None:
            with numba.parallel_chunksize(1):
                numba_kern(xx, y, kk, ss, ff, nx, ny, nz, typ(1.0), liste, mf.KNOTEN_BLOCK, typ(0))

        zeiten[f"numba_{name}"] = _median_ms(numba_aufruf, wiederholungen)
        if kern.art != "c":
            continue
        y_c = np.empty(x.size, dtype=typ)

        def c_aufruf(xx=xx, kk=kk, ss=ss, ff=ff, y=y_c) -> None:
            with numba.parallel_chunksize(1):
                feinkern.produkt_c(kern, xx, y, kk, ss, ff, nx, ny, nz, 1.0, liste, mf.KNOTEN_BLOCK)

        zeiten[f"c_{name}"] = _median_ms(c_aufruf, wiederholungen)
        bezug = np.abs(y_n[lebend].astype(np.float64)).max()
        differenz = np.abs(y_c[lebend].astype(np.float64) - y_n[lebend].astype(np.float64))
        abweichungen[name] = float(differenz.max() / bezug)
    merkmale = llvm.get_host_cpu_features()
    return Messung(
        prozessor=prozessorname(),
        llvm_name=str(llvm.get_host_cpu_name()),
        avx2_fma=bool(merkmale.get("avx2", False) and merkmale.get("fma", False)),
        threads=int(numba.get_num_threads()),
        kern=feinkern.feinkern_info(),
        abmessungen=(nx, ny, nz),
        lebende_knoten=int(liste.size),
        numba_f64_ms=zeiten["numba_f64"],
        numba_f32_ms=zeiten["numba_f32"],
        c_f64_ms=zeiten.get("c_f64"),
        c_f32_ms=zeiten.get("c_f32"),
        abweichung_f64=abweichungen.get("f64"),
        abweichung_f32=abweichungen.get("f32"),
    )


def als_text(m: Messung) -> list[str]:
    """Die Zeilen für die Konsole; die letzte ist die Zusammenfassung zum Weitergeben."""
    from voxwerk.ui.sprache import uebersetze

    nx, ny, nz = m.abmessungen
    ja_nein = "ja" if m.avx2_fma else "nein"
    zeilen = [
        f"Prozessor: {m.prozessor} ({m.llvm_name}), AVX2/FMA: {ja_nein}, {m.threads} Threads",
        f"Feinkern: {m.kern}",
        f"Gitter {nx} x {ny} x {nz}, {m.lebende_knoten} lebende Knoten",
        f"Numba: {m.numba_f64_ms:.2f} ms (float64), {m.numba_f32_ms:.2f} ms (float32)",
    ]
    if m.c_f64_ms is not None and m.c_f32_ms is not None:
        f64 = m.numba_f64_ms / m.c_f64_ms
        f32 = m.numba_f32_ms / m.c_f32_ms
        zeilen += [
            f"C: {m.c_f64_ms:.2f} ms (float64), {m.c_f32_ms:.2f} ms (float32)",
            f"Abweichung zu Numba: {m.abweichung_f64:.1e} (float64), "
            f"{m.abweichung_f32:.1e} (float32)",
            f"Ergebnis: {m.prozessor} | {m.llvm_name} | {m.threads} Threads | "
            f"C {f64:.2f}x (float64), {f32:.2f}x (float32)",
        ]
    else:
        zeilen.append(f"Ergebnis: {m.prozessor} | {m.llvm_name} | {m.threads} Threads | {m.kern}")
    return [uebersetze(z) for z in zeilen]
