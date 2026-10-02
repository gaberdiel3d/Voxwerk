"""Prueft die Umgebung: Sind alle Bausteine da, laufen sie, und rechnen sie richtig?

Gehoert zu M0. Der Teil zu CalculiX ist zugleich der erste Schritt von Spike C
("Zuerst Name und Ort der CalculiX-Programmdatei in der conda-Umgebung ermitteln
und den Aufruf aus Python testen").

Hintergrund: Auf dem Zielrechner laeuft Smart App Control. Mehrere von conda-forge
gebaute Erweiterungsmodule werden davon blockiert und kommen deshalb aus PyPI.
Welche das sind und warum, steht in docs/umgebung.md. Die Spalte "Herkunft" unten
haelt das fest -- weicht sie vom Istzustand ab, ist die Umgebung nicht die
beschriebene.

Aufruf (PowerShell):
    conda activate so
    python spikes/umgebung_pruefen.py
"""

from __future__ import annotations

import importlib
import importlib.metadata as md
import os
import platform
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

CONDA = "conda-forge"
PYPI = "PyPI"

# (Importname, Verteilungsname, Anzeigename, erwartete Herkunft)
PAKETE: list[tuple[str, str, str, str]] = [
    ("numpy", "numpy", "numpy", CONDA),
    ("scipy", "scipy", "scipy", PYPI),  # conda-forge-Fassung wird von SAC blockiert
    ("yaml", "pyyaml", "pyyaml", CONDA),
    ("skimage", "scikit-image", "scikit-image", CONDA),
    ("trimesh", "trimesh", "trimesh", CONDA),
    ("shapely", "shapely", "shapely", CONDA),
    ("pymeshfix", "pymeshfix", "pymeshfix", CONDA),
    ("OCC", "pythonocc-core", "pythonocc-core", CONDA),
    ("gmsh", "gmsh", "python-gmsh", CONDA),
    ("pyamg", "pyamg", "pyamg", PYPI),  # conda-forge-Fassung wird von SAC blockiert
    ("matplotlib", "matplotlib", "matplotlib", PYPI),  # dto., wird von pyMOTO gebraucht
    ("pytest", "pytest", "pytest", CONDA),
    ("pymoto", "pyMOTO", "pyMOTO", PYPI),
    ("manifold3d", "manifold3d", "manifold3d", PYPI),
]


@dataclass(frozen=True)
class Befund:
    """Ergebnis einer einzelnen Pruefung."""

    name: str
    ok: bool
    auskunft: str


def herkunft_von(verteilungsname: str) -> str:
    """Stellt fest, ob ein Paket von conda oder von pip kommt.

    conda-Pakete tragen in ihren Metadaten eine INSTALLER-Datei mit 'conda';
    pip schreibt dort 'pip'.
    """
    try:
        verteilung = md.distribution(verteilungsname)
    except md.PackageNotFoundError:
        return "unbekannt"
    try:
        text = verteilung.read_text("INSTALLER")
    except Exception:  # noqa: BLE001
        return "unbekannt"
    if text is None:
        return "unbekannt"
    kennung = text.strip().lower()
    if kennung == "conda":
        return CONDA
    if kennung == "pip":
        return PYPI
    return kennung or "unbekannt"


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
    return "?"


def pruefe_pakete() -> list[Befund]:
    """Importiert jedes Paket einzeln und vergleicht die Herkunft mit der Erwartung."""
    befunde: list[Befund] = []
    for importname, verteilungsname, anzeigename, erwartet in PAKETE:
        try:
            modul = importlib.import_module(importname)
        except Exception as fehler:  # noqa: BLE001 - jede Importart soll gemeldet werden
            befunde.append(Befund(anzeigename, False, f"Import fehlgeschlagen: {fehler}"))
            continue
        ist = herkunft_von(verteilungsname)
        if ist == "unbekannt":
            # conda-Pakete ohne pip-Metadaten (z. B. pythonocc-core); nicht feststellbar.
            befunde.append(
                Befund(anzeigename, True, f"{version_von(modul)} (Herkunft nicht lesbar)")
            )
            continue
        passt = ist == erwartet
        hinweis = "" if passt else f"  [erwartet {erwartet} -- siehe docs/umgebung.md]"
        befunde.append(Befund(anzeigename, passt, f"{version_von(modul)} aus {ist}{hinweis}"))
    return befunde


def pruefe_rechnung() -> list[Befund]:
    """Rechnet kurz nach. Ein Import beweist noch nicht, dass BLAS und LAPACK laufen."""
    befunde: list[Befund] = []
    try:
        import numpy as np

        a = np.array([[4.0, 1.0], [1.0, 3.0]])
        eigenwerte = np.linalg.eigvalsh(a)
        erwartet = np.array([2.3819660112501051, 4.6180339887498949])
        abweichung = float(np.max(np.abs(eigenwerte - erwartet)))
        befunde.append(
            Befund("Rechnung: numpy LAPACK", abweichung < 1e-12, f"Abweichung {abweichung:.2e}")
        )
    except Exception as fehler:  # noqa: BLE001
        befunde.append(Befund("Rechnung: numpy LAPACK", False, str(fehler)))

    try:
        import numpy as np
        import scipy.sparse as sp
        import scipy.sparse.linalg as spl

        n = 200
        k = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n), format="csc")
        f = np.ones(n)
        u = spl.spsolve(k, f)
        rest = float(np.max(np.abs(k @ u - f)))
        befunde.append(
            Befund("Rechnung: scipy duenn besetzt", rest < 1e-9, f"Restfehler {rest:.2e}")
        )
    except Exception as fehler:  # noqa: BLE001
        befunde.append(Befund("Rechnung: scipy duenn besetzt", False, str(fehler)))

    try:
        import numpy as np
        import pyamg
        import scipy.sparse as sp

        n = 40
        k = pyamg.gallery.poisson((n, n), format="csr")
        f = np.ones(k.shape[0])
        loeser = pyamg.smoothed_aggregation_solver(k)
        u = loeser.solve(f, tol=1e-10)
        rest = float(np.linalg.norm(k @ u - f) / np.linalg.norm(f))
        _ = sp
        befunde.append(Befund("Rechnung: pyamg AMG", rest < 1e-8, f"Restfehler {rest:.2e}"))
    except Exception as fehler:  # noqa: BLE001
        befunde.append(Befund("Rechnung: pyamg AMG", False, str(fehler)))

    try:
        import pymoto

        # Nur nachsehen, ob die im Konzept genannten Bausteine vorhanden sind.
        fehlende = [
            name
            for name in ("AssembleGeneral", "MMA", "OverhangFilter", "DensityFilter")
            if not hasattr(pymoto, name)
        ]
        befunde.append(
            Befund(
                "pyMOTO: Bausteine",
                not fehlende,
                "AssembleGeneral, MMA, OverhangFilter, DensityFilter vorhanden"
                if not fehlende
                else f"fehlt: {', '.join(fehlende)}",
            )
        )
    except Exception as fehler:  # noqa: BLE001
        befunde.append(Befund("pyMOTO: Bausteine", False, str(fehler)))
    return befunde


def finde_programm(name: str) -> Path | None:
    """Sucht ein Programm zuerst im Suchpfad, dann in der aktiven conda-Umgebung.

    conda legt Programme unter <Umgebung>/Library/bin ab; das steht unter Windows
    nicht immer im Suchpfad.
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
                "CalculiX",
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
    if not ausgabe:
        befunde.append(
            Befund(
                "CalculiX: Aufruf",
                False,
                f"keine Ausgabe, Rueckgabewert {lauf.returncode} "
                "(typisch fuer eine Blockade durch Smart App Control)",
            )
        )
        return befunde
    befunde.append(Befund("CalculiX: Aufruf", True, ausgabe[0]))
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
    Test mit einem echten ccx-Lauf gehoert zu Spike C.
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
    print("=" * 78)
    print(f"Python      : {sys.version.split()[0]} ({platform.machine()})")
    print(f"Ausfuehrbar : {sys.executable}")
    print(f"CONDA_PREFIX: {os.environ.get('CONDA_PREFIX', '(nicht gesetzt)')}")
    print(f"System      : {platform.platform()}")
    print("=" * 78)

    pruefungen: list[Callable[[], list[Befund]]] = [
        pruefe_pakete,
        pruefe_rechnung,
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
        zeichen = "OK   " if b.ok else "FEHLT"
        print(f"[{zeichen}] {b.name.ljust(breite)}  {b.auskunft}")

    fehlend = [b for b in befunde if not b.ok]
    print("=" * 78)
    if fehlend:
        print(f"{len(fehlend)} von {len(befunde)} Pruefungen fehlgeschlagen.")
        return 1
    print(f"Alle {len(befunde)} Pruefungen bestanden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
