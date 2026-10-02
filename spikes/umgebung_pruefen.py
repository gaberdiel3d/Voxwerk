"""Prueft die Umgebung: Sind alle Bausteine da, und lassen sie sich aufrufen?

Gehoert zu M0. Der Teil zu CalculiX ist zugleich der erste Schritt von Spike C
("Zuerst Name und Ort der CalculiX-Programmdatei in der conda-Umgebung ermitteln
und den Aufruf aus Python testen").

Aufruf (PowerShell, in der aktivierten Umgebung "so"):
    python spikes/umgebung_pruefen.py
"""

from __future__ import annotations

import importlib
import os
import platform
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# (Importname, Anzeigename, woher das Paket kommt)
PAKETE: list[tuple[str, str, str]] = [
    ("numpy", "numpy", "conda-forge"),
    ("scipy", "scipy", "conda-forge"),
    ("yaml", "pyyaml", "conda-forge"),
    ("skimage", "scikit-image", "conda-forge"),
    ("trimesh", "trimesh", "conda-forge"),
    ("shapely", "shapely", "conda-forge"),
    ("pymeshfix", "pymeshfix", "conda-forge"),
    ("OCC", "pythonocc-core", "conda-forge"),
    ("gmsh", "python-gmsh", "conda-forge"),
    ("pyamg", "pyamg", "conda-forge"),
    ("pytest", "pytest", "conda-forge"),
    ("pymoto", "pyMOTO", "PyPI"),
    ("manifold3d", "manifold3d", "PyPI"),
]


@dataclass(frozen=True)
class Befund:
    """Ergebnis einer einzelnen Pruefung."""

    name: str
    ok: bool
    auskunft: str


def version_von(modul: object) -> str:
    """Liest die Versionsangabe eines Moduls, egal unter welchem Namen sie steht."""
    for attribut in ("__version__", "version", "VERSION"):
        wert = getattr(modul, attribut, None)
        if isinstance(wert, str):
            return wert
        if callable(wert):
            try:
                ergebnis = wert()
            except Exception:  # noqa: BLE001 - reine Auskunft, Fehler sind hier egal
                continue
            if isinstance(ergebnis, str):
                return ergebnis
    return "Version unbekannt"


def pruefe_pakete() -> list[Befund]:
    """Importiert jedes Paket einzeln und meldet Version oder Fehler."""
    befunde: list[Befund] = []
    for importname, anzeigename, herkunft in PAKETE:
        try:
            modul = importlib.import_module(importname)
        except Exception as fehler:  # noqa: BLE001 - jede Importart soll gemeldet werden
            befunde.append(
                Befund(f"{anzeigename} ({herkunft})", False, f"Import fehlgeschlagen: {fehler}")
            )
            continue
        befunde.append(Befund(f"{anzeigename} ({herkunft})", True, version_von(modul)))
    return befunde


def finde_programm(name: str) -> Path | None:
    """Sucht ein Programm zuerst in der aktiven Umgebung, dann im Suchpfad.

    conda legt Programme unter <Umgebung>/Library/bin oder <Umgebung>/bin ab;
    unter Windows steht nicht beides im Suchpfad.
    """
    gefunden = shutil.which(name)
    if gefunden is not None:
        return Path(gefunden)

    umgebung = os.environ.get("CONDA_PREFIX")
    if umgebung is None:
        return None
    wurzel = Path(umgebung)
    for ordner in (wurzel / "Library" / "bin", wurzel / "bin", wurzel / "Scripts", wurzel):
        for endung in (".exe", ""):
            kandidat = ordner / f"{name}{endung}"
            if kandidat.is_file():
                return kandidat
    return None


def pruefe_calculix() -> list[Befund]:
    """Findet ccx und ruft es auf. Aufruf per Argumentliste, nie als Befehlstext."""
    pfad = finde_programm("ccx")
    if pfad is None:
        return [
            Befund(
                "CalculiX (ccx)",
                False,
                "Programmdatei nicht gefunden (weder im Suchpfad noch unter CONDA_PREFIX)",
            )
        ]

    befunde = [Befund("CalculiX: Ort", True, str(pfad))]
    try:
        lauf = subprocess.run(  # noqa: S603 - fester Pfad, Argumentliste, keine Shell
            [str(pfad), "-v"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except Exception as fehler:  # noqa: BLE001
        befunde.append(Befund("CalculiX: Aufruf", False, f"Aufruf fehlgeschlagen: {fehler}"))
        return befunde

    ausgabe = (lauf.stdout + lauf.stderr).strip().splitlines()
    erste_zeile = ausgabe[0] if ausgabe else "(keine Ausgabe)"
    befunde.append(Befund("CalculiX: Aufruf", bool(ausgabe), erste_zeile))
    return befunde


def pruefe_gmsh() -> list[Befund]:
    """Prueft das Python-Modul von Gmsh, nicht nur das Programm."""
    try:
        import gmsh  # noqa: PLC0415 - absichtlich hier, damit ein Fehlen gemeldet wird
    except Exception as fehler:  # noqa: BLE001
        return [Befund("Gmsh: Python-Modul", False, f"Import fehlgeschlagen: {fehler}")]

    try:
        gmsh.initialize()
        fassung = gmsh.option.getString("General.Version")
        gmsh.finalize()
    except Exception as fehler:  # noqa: BLE001
        return [Befund("Gmsh: initialize()", False, f"fehlgeschlagen: {fehler}")]
    return [Befund("Gmsh: Python-Modul", True, f"Version {fassung}, initialize() laeuft")]


def pruefe_occ() -> list[Befund]:
    """Prueft, ob der STEP-Leser von OpenCASCADE erreichbar ist."""
    try:
        from OCC.Core.STEPControl import STEPControl_Reader  # noqa: PLC0415
    except Exception as fehler:  # noqa: BLE001
        return [Befund("OpenCASCADE: STEP-Leser", False, f"Import fehlgeschlagen: {fehler}")]
    _ = STEPControl_Reader()
    return [Befund("OpenCASCADE: STEP-Leser", True, "STEPControl_Reader erzeugbar")]


def pruefe_pfad_mit_leerzeichen() -> list[Befund]:
    """Konzept, 'Typische Fehler': Aufruf mit Leerzeichen und Umlauten im Pfad.

    Hier nur der halbe Test (Datei anlegen und wiederfinden); der vollstaendige
    Test mit ccx-Lauf gehoert zu Spike C.
    """
    import tempfile  # noqa: PLC0415

    try:
        with tempfile.TemporaryDirectory() as basis:
            ordner = Path(basis) / "Ordner mit Leerzeichen und Umlaut ae oe ue"
            ordner.mkdir()
            datei = ordner / "probe.inp"
            datei.write_text("*HEADING\nProbe\n", encoding="utf-8")
            gelesen = datei.read_text(encoding="utf-8")
        ok = gelesen.startswith("*HEADING")
    except Exception as fehler:  # noqa: BLE001
        return [Befund("Pfad mit Leerzeichen", False, str(fehler))]
    return [Befund("Pfad mit Leerzeichen", ok, "Datei angelegt und gelesen")]


def main() -> int:
    """Fuehrt alle Pruefungen aus und gibt 0 zurueck, wenn nichts fehlt."""
    print("Strukturoptimierer - Umgebungspruefung")
    print("=" * 72)
    print(f"Python      : {sys.version.split()[0]} ({platform.machine()})")
    print(f"Ausfuehrbar : {sys.executable}")
    print(f"CONDA_PREFIX: {os.environ.get('CONDA_PREFIX', '(nicht gesetzt)')}")
    print(f"System      : {platform.platform()}")
    print("=" * 72)

    pruefungen: list[Callable[[], list[Befund]]] = [
        pruefe_pakete,
        pruefe_calculix,
        pruefe_gmsh,
        pruefe_occ,
        pruefe_pfad_mit_leerzeichen,
    ]
    befunde: list[Befund] = []
    for pruefung in pruefungen:
        befunde.extend(pruefung())

    breite = max(len(b.name) for b in befunde)
    for b in befunde:
        zeichen = "OK  " if b.ok else "FEHLT"
        print(f"[{zeichen}] {b.name.ljust(breite)}  {b.auskunft}")

    fehlend = [b for b in befunde if not b.ok]
    print("=" * 72)
    if fehlend:
        print(f"{len(fehlend)} von {len(befunde)} Pruefungen fehlgeschlagen.")
        return 1
    print(f"Alle {len(befunde)} Pruefungen bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
