# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der C-Feinkern: das matrixfreie Produkt `K x` mit AVX2 (fem/feinkern.c), Numba als Ersatz.

## Wozu

Der Numba-Kern (`matrixfrei._produkt_quelle`) kommt ohne Vektorbefehle aus; sieben Varianten
brachten Numba nicht dazu (Arbeitsstand 18.12.2026). In C mit AVX2-Intrinsics ist dasselbe Produkt
am Fontblock-Gitter 2,8-mal (float64) und 3,7-mal (float32) so schnell, die Optimierung dort 35 %
kürzer (Arbeitsstand 19.12.2026). Rechenweg und Herleitung: `fem/matrixfrei.py`.

## Wer verteilt

Numba: `_verteile` geht mit `prange` über die Knotenblöcke und ruft je Block die C-Funktion über
ihre Adresse (`_rufe`, ein Numba-Intrinsic). Die Adresse ist ein Argument, keine Konstante im
übersetzten Code; deshalb liegt `_verteile` im Numba-Cache. Ein eigener Thread-Pool in C
(OpenMP) wartete aktiv und nahm Numbas übrigen Schleifen Rechenzeit weg.

## Wann welcher Kern

Der C-Kern rechnet, wenn alles zutrifft: Numba ist da, der Prozessor ist x86-64 mit AVX2 und FMA
(laut LLVM, das auch prüft, ob das Betriebssystem die Vektorregister sichert), die Bibliothek liegt
neben diesem Modul und lädt (Smart App Control kann eine unsignierte DLL sperren), und ihre
Fassung passt. Sonst rechnet der Numba-Kern, und `feinkern_info` nennt den Grund; das Protokoll
zeigt ihn.

`VOXWERK_FEINKERN` legt den Kern fest: `numba` erzwingt Numba, `c` verlangt den C-Kern und bricht
mit einer Meldung ab, wenn er nicht geht. Nicht gesetzt: automatisch wie oben.

Das Ergebnis ist unabhängig von der Threadzahl (feste Reihenfolge je Knoten), gegenüber Numba aber
nicht bitgleich: Gemessen 3,5e-16 relativ in float64 und 1,2e-7 in float32.
"""

from __future__ import annotations

import ctypes
import functools
import os
import platform
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

try:
    import llvmlite.binding as _llvm
    from llvmlite import ir as _ir
    from numba import njit, prange, types
    from numba.extending import intrinsic

    NUMBA_DA = True
except ImportError:  # pragma: no cover - hängt von der Umgebung ab
    NUMBA_DA = False

FASSUNG = 1
"""Fassung der Schnittstelle; muss `feinkern_fassung()` in feinkern.c entsprechen."""

UMGEBUNGSVARIABLE = "VOXWERK_FEINKERN"
WAHLEN = ("c", "numba")


@dataclass(frozen=True)
class Feinkern:
    """Der gewählte Kern: `art` "c" mit den Adressen der Blockfunktionen, oder "numba" mit Grund."""

    art: str
    grund: str
    adresse_f64: int = 0
    adresse_f32: int = 0


def bibliothek() -> Path:
    """Der Pfad der Bibliothek für dieses Betriebssystem (gebaut von scripts/feinkern_bauen.py)."""
    name = "feinkern.dll" if sys.platform == "win32" else "libfeinkern.so"
    return Path(__file__).resolve().parent / name


def _hat_avx2_fma() -> bool:
    merkmale = _llvm.get_host_cpu_features()
    return bool(merkmale.get("avx2", False) and merkmale.get("fma", False))


_GELADEN: list[ctypes.CDLL] = []
"""Hält die geladene Bibliothek, solange das Programm läuft (die Adressen zeigen hinein)."""


def _lade_c() -> Feinkern:
    """Den C-Kern, oder "numba" mit dem Grund, warum nicht."""
    if not NUMBA_DA:
        return Feinkern("numba", "Numba fehlt")
    if platform.machine().lower() not in ("amd64", "x86_64"):
        return Feinkern("numba", "kein x86-64-Prozessor")
    if not _hat_avx2_fma():
        return Feinkern("numba", "Prozessor ohne AVX2/FMA")
    pfad = bibliothek()
    if not pfad.is_file():
        return Feinkern("numba", "Bibliothek fehlt")
    try:
        geladen = ctypes.CDLL(str(pfad))
    except OSError:
        # Smart App Control sperrt unsignierte DLLs; dann bleibt Numba.
        return Feinkern("numba", "Bibliothek vom System gesperrt")
    try:
        fassung = geladen.feinkern_fassung
        f64 = geladen.feinkern_block_f64
        f32 = geladen.feinkern_block_f32
    except AttributeError:
        return Feinkern("numba", "Bibliothek passt nicht zum Programm")
    fassung.restype = ctypes.c_int64
    fassung.argtypes = []
    if fassung() != FASSUNG:
        return Feinkern("numba", "Bibliothek passt nicht zum Programm")
    _GELADEN.append(geladen)
    return Feinkern(
        "c",
        "",
        int(ctypes.cast(f64, ctypes.c_void_p).value or 0),
        int(ctypes.cast(f32, ctypes.c_void_p).value or 0),
    )


@functools.cache
def waehle() -> Feinkern:
    """Der Kern für diesen Prozess (einmal bestimmt; siehe Modulbeschreibung).

    Raises:
        ValueError: bei unbekanntem Wert von VOXWERK_FEINKERN, oder wenn er "c" verlangt und der
            C-Kern nicht geht.
    """
    wahl = os.environ.get(UMGEBUNGSVARIABLE, "").strip().lower()
    if wahl and wahl not in WAHLEN:
        raise ValueError(
            f"{UMGEBUNGSVARIABLE}={wahl} ist unbekannt; erlaubt sind {', '.join(WAHLEN)} "
            "oder nicht gesetzt (automatisch)."
        )
    if wahl == "numba":
        return Feinkern("numba", f"eingestellt mit {UMGEBUNGSVARIABLE}=numba")
    kern = _lade_c()
    if wahl == "c" and kern.art != "c":
        raise ValueError(
            f"{UMGEBUNGSVARIABLE}=c verlangt den C-Feinkern, er geht hier nicht: {kern.grund}."
        )
    return kern


def feinkern_info() -> str:
    """Der Satz für das Protokoll."""
    kern = waehle()
    if kern.art == "c":
        return "C mit AVX2"
    return f"Numba ({kern.grund})"


if NUMBA_DA:

    @intrinsic
    def _rufe(typingctx, adresse, x, y, ke, s, fm, nx, ny, nz, bcdiag, knoten, k0, k1):
        """Ruft die C-Blockfunktion an `adresse` mit den Datenzeigern der Felder."""
        sig = types.void(adresse, x, y, ke, s, fm, nx, ny, nz, bcdiag, knoten, k0, k1)

        def codegen(context, builder, signatur, args):
            def zeiger(i):
                return context.make_array(signatur.args[i])(context, builder, args[i]).data

            felder = [zeiger(i) for i in (1, 2, 3, 4, 5)]
            liste = zeiger(10)
            i64 = _ir.IntType(64)
            ganz = [
                builder.sext(args[i], i64) if args[i].type.width < 64 else args[i]
                for i in (6, 7, 8, 11, 12)
            ]
            fnty = _ir.FunctionType(
                _ir.VoidType(),
                [f.type for f in felder] + [i64, i64, i64, args[9].type, liste.type, i64, i64],
            )
            ziel = builder.inttoptr(args[0], fnty.as_pointer())
            builder.call(ziel, [*felder, *ganz[:3], args[9], liste, *ganz[3:]])
            return context.get_dummy_value()

        return sig, codegen

    @njit(parallel=True, cache=True)
    def _verteile(adresse, x, y, ke, s, fm, nx, ny, nz, bcdiag, knoten, block):  # pragma: no cover
        nl = knoten.size
        nbloecke = (nl + block - 1) // block
        for b in prange(nbloecke):
            k0 = b * block
            k1 = min(nl, k0 + block)
            _rufe(adresse, x, y, ke, s, fm, nx, ny, nz, bcdiag, knoten, k0, k1)


def produkt_c(
    kern: Feinkern,
    x: np.ndarray,
    y: np.ndarray,
    ke: np.ndarray,
    s: np.ndarray,
    fm: np.ndarray,
    nx: int,
    ny: int,
    nz: int,
    bcdiag: float,
    knoten: np.ndarray,
    block: int,
) -> None:
    """Das Produkt der Knoten `knoten` in `y`, mit dem C-Kern (dieselbe Schnittstelle wie Numba).

    Der Zahlentyp folgt `x` (float64 oder float32); alle Felder müssen ihn haben und
    zusammenhängend sein, die Blockfunktion liest rohe Zeiger.
    """
    if kern.art != "c":
        raise ValueError(f"Der C-Feinkern ist nicht geladen: {kern.grund}.")
    typ = x.dtype
    if typ not in (np.float64, np.float32):
        raise ValueError(f"Der C-Feinkern rechnet in float64 oder float32, nicht in {typ}.")
    for name, feld in (("x", x), ("y", y), ("ke", ke), ("s", s), ("fm", fm)):
        if feld.dtype != typ or not feld.flags.c_contiguous:
            raise ValueError(f"Feld {name}: verlangt zusammenhängend in {typ}.")
    if knoten.dtype != np.int64 or not knoten.flags.c_contiguous:
        raise ValueError("Die Knotenliste muss zusammenhängend in int64 sein.")
    ndof = 3 * (nx + 1) * (ny + 1) * (nz + 1)
    if x.shape != (ndof,) or y.shape != (ndof,) or fm.shape != (ndof,):
        raise ValueError(f"x, y und fm müssen {ndof} Werte haben (Gitter {nx} x {ny} x {nz}).")
    if s.shape != (nx * ny * nz,):
        raise ValueError(f"Die Skalierung muss {nx * ny * nz} Werte haben, hat {s.shape}.")
    if ke.shape != (24, 24):
        raise ValueError(f"Die Elementmatrix muss 24 x 24 sein, ist {ke.shape}.")
    if not y.flags.writeable:
        raise ValueError("Das Ergebnisfeld y ist schreibgeschützt.")
    doppelt = typ == np.float64
    _verteile(
        np.int64(kern.adresse_f64 if doppelt else kern.adresse_f32),
        x,
        y,
        ke,
        s,
        fm,
        np.int64(nx),
        np.int64(ny),
        np.int64(nz),
        np.float64(bcdiag) if doppelt else np.float32(bcdiag),
        knoten,
        np.int64(block),
    )
