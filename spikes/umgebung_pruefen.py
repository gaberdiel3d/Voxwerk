"""Prueft die Umgebung: Sind alle Bausteine da, laufen sie, und rechnen sie richtig?

Gehoert zu M0.

Hintergrund: Auf dem Zielrechner laeuft Smart App Control und blockiert
Binaerdateien ohne Reputation. Mehrere Pakete kommen deshalb aus PyPI statt aus
conda-forge, und seine Bewertung kann sich aendern -- am 03.10.2026 kippte eine
Datei, die am Vortag noch lief. Diese Pruefung ist deshalb kein einmaliger
Abnahmetest, sondern etwas, das man vor jeder laengeren Sitzung laufen laesst.

Welche Bausteine **noetig** und welche **wuenschenswert** sind, steht in der
Tabelle unten. Fehlt ein wuenschenswerter, meldet die Pruefung das, gilt aber
nicht als fehlgeschlagen -- der Nachweis ueber CalculiX ist die zusaetzliche
Gegenprobe, nicht der Normalweg.

Aufruf (PowerShell):
    conda activate so
    python spikes/umgebung_pruefen.py
"""

from __future__ import annotations

import importlib
import importlib.metadata as md
import os
import platform
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _hilfen import ccx_benutzbar, finde_programm  # noqa: E402

CONDA = "conda-forge"
PYPI = "PyPI"

# (Importname, Verteilungsname, Anzeigename, erwartete Herkunft)
# Grundregel: Was Binaerdateien mitbringt, kommt aus PyPI.
PAKETE: list[tuple[str, str, str, str]] = [
    ("numpy", "numpy", "numpy", CONDA),
    ("scipy", "scipy", "scipy", PYPI),
    ("yaml", "pyyaml", "pyyaml", CONDA),
    ("skimage", "scikit-image", "scikit-image", CONDA),
    ("trimesh", "trimesh", "trimesh", CONDA),
    ("shapely", "shapely", "shapely", CONDA),
    ("rtree", "rtree", "rtree", CONDA),
    ("pyamg", "pyamg", "pyamg", PYPI),
    ("matplotlib", "matplotlib", "matplotlib", PYPI),
    ("pytest", "pytest", "pytest", CONDA),
    ("pymoto", "pyMOTO", "pyMOTO", PYPI),
    ("manifold3d", "manifold3d", "manifold3d", PYPI),
    ("gmsh", "gmsh", "gmsh", PYPI),
    ("skfem", "scikit-fem", "scikit-fem", PYPI),
    # fTetWild, Tetraedernetz des Nachweises (seit 01.11.2026, ersetzt dort Gmsh).
    ("pytetwild", "pytetwild", "pytetwild", PYPI),
    # Werkzeug, kein Baustein der Engine -- aber es bringt eine eigene
    # Programmdatei mit, und die conda-Fassung wurde am 04.10.2026 von
    # Smart App Control blockiert.
    ("ruff", "ruff", "ruff", PYPI),
]


@dataclass(frozen=True)
class Befund:
    """Ergebnis einer einzelnen Pruefung."""

    name: str
    ok: bool
    auskunft: str
    noetig: bool = True

    @property
    def zaehlt_als_fehler(self) -> bool:
        """Nur was noetig ist, laesst die Pruefung scheitern."""
        return self.noetig and not self.ok


def herkunft_von(verteilungsname: str) -> str:
    """Stellt fest, ob ein Paket von conda oder von pip kommt."""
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
    return {"conda": CONDA, "pip": PYPI}.get(kennung, kennung or "unbekannt")


def version_von(modul: object) -> str:
    """Liest die Versionsangabe eines Moduls, egal unter welchem Namen sie steht."""
    for attribut in ("__version__", "version", "VERSION"):
        wert = getattr(modul, attribut, None)
        if isinstance(wert, str):
            return wert
        if callable(wert):
            try:
                ergebnis = wert()
            except Exception:  # noqa: BLE001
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
        except Exception as fehler:  # noqa: BLE001
            befunde.append(Befund(anzeigename, False, f"Import fehlgeschlagen: {fehler}"))
            continue
        ist = herkunft_von(verteilungsname)
        if ist == "unbekannt":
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

        eigenwerte = np.linalg.eigvalsh(np.array([[4.0, 1.0], [1.0, 3.0]]))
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
        rest = float(np.max(np.abs(k @ spl.spsolve(k, f) - f)))
        befunde.append(
            Befund("Rechnung: scipy duenn besetzt", rest < 1e-9, f"Restfehler {rest:.2e}")
        )
    except Exception as fehler:  # noqa: BLE001
        befunde.append(Befund("Rechnung: scipy duenn besetzt", False, str(fehler)))

    try:
        import numpy as np
        import pyamg

        k = pyamg.gallery.poisson((40, 40), format="csr")
        f = np.ones(k.shape[0])
        u = pyamg.smoothed_aggregation_solver(k).solve(f, tol=1e-10)
        rest = float(np.linalg.norm(k @ u - f) / np.linalg.norm(f))
        befunde.append(Befund("Rechnung: pyamg AMG", rest < 1e-8, f"Restfehler {rest:.2e}"))
    except Exception as fehler:  # noqa: BLE001
        befunde.append(Befund("Rechnung: pyamg AMG", False, str(fehler)))

    try:
        import pymoto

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


def pruefe_skfem() -> list[Befund]:
    """Rechnet mit scikit-fem einen Wuerfel unter Zug -- der Nachweisrechner."""
    try:
        import numpy as np
        from skfem import Basis, BilinearForm, ElementTetP2, ElementVector, MeshTet
        from skfem.helpers import sym_grad
    except Exception as fehler:  # noqa: BLE001
        return [Befund("scikit-fem: Aufbau", False, f"Import fehlgeschlagen: {fehler}")]

    try:
        netz = MeshTet.init_tensor(*(np.linspace(0.0, 1.0, 3),) * 3)
        basis = Basis(netz, ElementVector(ElementTetP2()))

        @BilinearForm
        def form(u, v, w):
            return np.einsum("ij...,ij...->...", sym_grad(u), sym_grad(v))

        k = form.assemble(basis)
    except Exception as fehler:  # noqa: BLE001
        return [Befund("scikit-fem: Aufbau", False, f"{type(fehler).__name__}: {fehler}")]
    symmetrisch = abs(k - k.T).max() < 1e-12 * abs(k).max()
    return [
        Befund(
            "scikit-fem: Aufbau",
            symmetrisch and k.shape[0] == basis.N,
            f"{netz.t.shape[1]} Tetraeder P2, {basis.N} Freiheitsgrade, Matrix symmetrisch",
        )
    ]


def pruefe_gmsh() -> list[Befund]:
    """Gmsh deckt Vernetzung und STEP-Leser ab (pythonocc wird nicht mehr gebraucht).

    Geprueft wird das **Programm**, nicht das Python-Modul: Seit dem
    04.10.2026 ruft die Engine Gmsh als eigenen Prozess auf, damit die GPL
    nicht auf das Programm abfaerbt. Ob das Modul daneben noch installiert
    ist, spielt fuer sie keine Rolle mehr.
    """
    import math

    from strukturoptimierer.validation.gmsh import (
        finde_gmsh,
        gmsh_benutzbar,
        lies_msh_tetraeder,
        lies_step_kenndaten,
        rufe_gmsh,
        vernetze_tetraeder,
    )

    grund = gmsh_benutzbar()
    if grund is not None:
        return [Befund("Gmsh: Programm", False, grund)]

    befunde = [Befund("Gmsh: Programm", True, f"gefunden unter {finde_gmsh()}")]
    try:
        with tempfile.TemporaryDirectory(prefix="so_pruefung_") as ordner:
            pfad = Path(ordner)
            step = pfad / "probe.step"
            skript = pfad / "probe.geo"
            skript.write_text(
                "\n".join(
                    [
                        'SetFactory("OpenCASCADE");',
                        "Cylinder(1) = {0,0,0, 0,0,10, 3};",
                        f'Save "{step.as_posix()}";',
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            rufe_gmsh([str(skript), "-0", "-v", "0"], pfad)

            # STEP wieder lesen; das Volumen muss exakt stimmen.
            kenndaten = lies_step_kenndaten(step)
            exakt = math.pi * 9 * 10
            befunde.append(
                Befund(
                    "Gmsh: STEP lesen",
                    abs(kenndaten.volumen_mm3 / exakt - 1.0) < 1e-9,
                    f"Volumen {kenndaten.volumen_mm3:.4f} mm^3, Abweichung "
                    f"{kenndaten.volumen_mm3 / exakt - 1:+.2e}",
                )
            )

            # Vernetzen: Oberflaeche und daraus Tetraeder.
            stl = pfad / "probe.stl"
            flaeche = pfad / "flaeche.geo"
            flaeche.write_text(
                "\n".join(
                    [
                        'SetFactory("OpenCASCADE");',
                        f'Merge "{step.as_posix()}";',
                        "Mesh.MeshSizeMax = 2.0;",
                        "Mesh 2;",
                        f'Save "{stl.as_posix()}";',
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            rufe_gmsh([str(flaeche), "-0", "-v", "0"], pfad)
            msh = pfad / "probe.msh"
            vernetze_tetraeder(stl, msh, elementgroesse_mm=2.0)
            _knoten, tetraeder = lies_msh_tetraeder(msh)
            befunde.append(
                Befund("Gmsh: Vernetzung", len(tetraeder) > 0, f"{len(tetraeder)} Tetraeder")
            )
    except Exception as fehler:  # noqa: BLE001
        befunde.append(Befund("Gmsh: Aufruf", False, f"{type(fehler).__name__}: {fehler}"))
    return befunde


def pruefe_calculix() -> list[Befund]:
    """CalculiX ist die zusaetzliche Gegenprobe, nicht der Normalweg.

    Fehlt es oder ist es blockiert, laeuft der Nachweis trotzdem -- ueber
    scikit-fem. Deshalb zaehlt dieser Punkt nicht als Fehler.
    """
    pfad = finde_programm("ccx")
    if pfad is None:
        return [
            Befund(
                "CalculiX (zusaetzlich)",
                False,
                "nicht gefunden -- der Nachweis laeuft ueber scikit-fem",
                noetig=False,
            )
        ]
    grund = ccx_benutzbar()
    if grund is not None:
        return [
            Befund(
                "CalculiX (zusaetzlich)",
                False,
                f"{grund}; der Nachweis laeuft ueber scikit-fem",
                noetig=False,
            )
        ]
    return [Befund("CalculiX (zusaetzlich)", True, f"laeuft, {pfad}", noetig=False)]


def pruefe_pfad_mit_leerzeichen() -> list[Befund]:
    """Konzept, "Typische Fehler": Aufruf mit Leerzeichen und Umlauten im Pfad."""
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
    """Fuehrt alle Pruefungen aus und gibt 0 zurueck, wenn nichts Noetiges fehlt."""
    print("Strukturoptimierer - Umgebungspruefung")
    print("=" * 82)
    print(f"Python      : {sys.version.split()[0]} ({platform.machine()})")
    print(f"Ausfuehrbar : {sys.executable}")
    print(f"CONDA_PREFIX: {os.environ.get('CONDA_PREFIX', '(nicht gesetzt)')}")
    print(f"System      : {platform.platform()}")
    print("=" * 82)

    pruefungen: list[Callable[[], list[Befund]]] = [
        pruefe_pakete,
        pruefe_rechnung,
        pruefe_skfem,
        pruefe_gmsh,
        pruefe_calculix,
        pruefe_pfad_mit_leerzeichen,
    ]
    befunde: list[Befund] = []
    for pruefung in pruefungen:
        befunde.extend(pruefung())

    breite = max(len(b.name) for b in befunde)
    for b in befunde:
        if b.ok:
            zeichen = "OK   "
        elif b.noetig:
            zeichen = "FEHLT"
        else:
            zeichen = "fehlt"
        print(f"[{zeichen}] {b.name.ljust(breite)}  {b.auskunft}")

    fehler = [b for b in befunde if b.zaehlt_als_fehler]
    nebensaechlich = [b for b in befunde if not b.ok and not b.noetig]
    print("=" * 82)
    if nebensaechlich:
        print(f"{len(nebensaechlich)} wuenschenswerte(r) Baustein(e) fehlen (klein geschrieben).")
    if fehler:
        print(f"{len(fehler)} von {len(befunde)} Pruefungen fehlgeschlagen.")
        return 1
    print(f"Alle noetigen Pruefungen bestanden ({len(befunde)} insgesamt).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
