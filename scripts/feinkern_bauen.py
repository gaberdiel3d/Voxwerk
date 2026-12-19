# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Baut den C-Feinkern (src/voxwerk/fem/feinkern.c) für Windows und Linux.

Ergebnis neben der Quelle, nicht in Git (.gitignore):
    src/voxwerk/fem/feinkern.dll      Windows x86-64, gcc aus conda-forge (m2w64-gcc), statisch
    src/voxwerk/fem/libfeinkern.so    Linux x86-64, gcc in WSL

Ohne die Bibliotheken rechnet das Programm mit dem Numba-Kern (fem/feinkern.py); der Installer
(scripts/installer_bauen.ps1) ruft dieses Skript und packt beide ein.

Compiler für Windows, einmal einrichten (PowerShell):
    conda env create -f installer/feinkern_bau.yml
Gesucht wird: --gcc, sonst x86_64-w64-mingw32-gcc im PATH, sonst die conda-Umgebung
`feinkern-bau` unter ~/miniforge3. Linux: `wsl gcc` (Ubuntu: sudo apt install gcc).

Aufruf:
    python scripts/feinkern_bauen.py [--nur windows|linux] [--gcc PFAD]
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
ORDNER = PROJEKT / "src" / "voxwerk" / "fem"
QUELLE = ORDNER / "feinkern.c"
WINDOWS = ORDNER / "feinkern.dll"
LINUX = ORDNER / "libfeinkern.so"

# Gemeinsam: AVX2 und FMA nur über die Intrinsics im Code (fp-contract aus, damit gcc keine
# weiteren Multiplikationen und Additionen zusammenlegt), keine fast-math-Umordnung.
SCHALTER = ["-O3", "-mavx2", "-mfma", "-ffp-contract=off", "-std=c11", "-Wall", "-Werror"]


def _windows_gcc(angabe: str | None) -> Path:
    if angabe:
        pfad = Path(angabe)
        if not pfad.is_file():
            raise SystemExit(f"Der angegebene Compiler fehlt: {pfad}")
        return pfad
    im_pfad = shutil.which("x86_64-w64-mingw32-gcc")
    if im_pfad:
        return Path(im_pfad)
    umgebung = (
        Path.home()
        / "miniforge3"
        / "envs"
        / "feinkern-bau"
        / "Library"
        / "bin"
        / "x86_64-w64-mingw32-gcc.exe"
    )
    if umgebung.is_file():
        return umgebung
    raise SystemExit(
        "Kein Compiler für Windows gefunden. Einrichten: conda env create -f "
        "installer/feinkern_bau.yml -- oder --gcc PFAD angeben."
    )


def baue_windows(gcc: Path) -> None:
    # -static: die DLL hängt nur an KERNEL32 und der UCRT (keine libgcc/libwinpthread daneben).
    befehl = [str(gcc), *SCHALTER, "-shared", "-static", "-s", "-o", str(WINDOWS), str(QUELLE)]
    # Der Compiler findet seine Hilfsprogramme (cc1, as, ld) über den PATH der Umgebung.
    umgebung = dict(os.environ)
    umgebung["PATH"] = str(gcc.parent) + os.pathsep + umgebung.get("PATH", "")
    subprocess.run(befehl, check=True, env=umgebung)
    print(f"Windows: {WINDOWS} ({WINDOWS.stat().st_size} Bytes)")


def _wsl_pfad(pfad: Path) -> str:
    ergebnis = subprocess.run(
        ["wsl", "-e", "wslpath", "-a", pfad.as_posix()],
        check=True,
        capture_output=True,
        text=True,
    )
    return ergebnis.stdout.strip()


def baue_linux() -> None:
    if shutil.which("wsl") is None and sys.platform == "win32":
        raise SystemExit("Für Linux fehlt WSL (wsl --install, dann sudo apt install gcc).")
    if sys.platform == "win32":
        quelle, ziel = _wsl_pfad(QUELLE), _wsl_pfad(LINUX)
        vorne = ["wsl", "-e"]
    else:
        quelle, ziel = str(QUELLE), str(LINUX)
        vorne = []
    befehl = [
        *vorne,
        "gcc",
        *SCHALTER,
        "-fPIC",
        "-shared",
        "-fvisibility=hidden",
        "-static-libgcc",
        "-s",
        "-o",
        ziel,
        quelle,
    ]
    subprocess.run(befehl, check=True)
    print(f"Linux:   {LINUX} ({LINUX.stat().st_size} Bytes)")


def haupt() -> None:
    teile = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    teile.add_argument("--nur", choices=["windows", "linux"])
    teile.add_argument("--gcc", help="Pfad zu x86_64-w64-mingw32-gcc (Windows)")
    args = teile.parse_args()
    if args.nur in (None, "windows"):
        baue_windows(_windows_gcc(args.gcc))
    if args.nur in (None, "linux"):
        baue_linux()


if __name__ == "__main__":
    haupt()
