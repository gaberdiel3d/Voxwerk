"""Was kostet EINE FE-Lösung auf einem angepassten Tetraedernetz?

Versuchszweig `versuch/tetraeder`. Die Frage dahinter: Lohnt es, die FE
auf einem körperangepassten Netz zu rechnen, während die Entwurfsvariablen
auf dem Voxelgitter bleiben (damit der Überhangfilter erhalten bleibt)?

Gemessen wird dasselbe Bauteil, derselbe Werkstoff, dieselbe Toleranz:

* Voxelgitter 1 mm (heute)
* Tetraeder P1 und P2 bei mehreren Elementgrößen

Je Fall: Freiheitsgrade, Zusammenbau, AMG-Aufbau, CG-Lösung. Keine
Randbedingungen des Nutzers -- eine Wand fest, eine Last an der
gegenüberliegenden. Es geht um die Kosten, nicht um das Bauteilverhalten.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]
STEP = WURZEL / "examples" / "Test 1.step"
TOLERANZ = 1e-4


def werkstoff():
    from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit

    return steifigkeit(
        OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
    )


def loese(k, b, moden, name):
    import pyamg

    t = time.perf_counter()
    h = pyamg.smoothed_aggregation_solver(k.tocsr(), B=moden)
    aufbau = time.perf_counter() - t
    verlauf: list[float] = []
    t = time.perf_counter()
    u = h.solve(b, tol=TOLERANZ, accel="cg", residuals=verlauf, maxiter=500)
    cg = time.perf_counter() - t
    rest = float(np.linalg.norm(k @ u - b) / np.linalg.norm(b))
    print(
        f"  {name:20s} AMG-Aufbau {aufbau:6.1f} s | CG {cg:6.1f} s "
        f"({len(verlauf) - 1} It.) | Rest {rest:.1e}",
        flush=True,
    )
    return aufbau + cg


def tetraeder(groesse: float, ordnung: int):
    from strukturoptimierer.fem.loeser import starrkoerpermoden
    from strukturoptimierer.validation.gmsh import _startbefehl, finde_gmsh, lies_msh_tetraeder
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        dof_richtungen,
        doflagen,
        steifigkeitsmatrix,
    )

    start = _startbefehl(finde_gmsh())
    with tempfile.TemporaryDirectory() as ordner:
        msh = Path(ordner) / "voll.msh"
        t = time.perf_counter()
        lauf = subprocess.run(
            [
                *start,
                str(STEP),
                "-3",
                "-format",
                "msh2",
                "-clmax",
                str(groesse),
                "-clmin",
                str(groesse * 0.5),
                "-nopopup",
                "-o",
                str(msh),
            ],
            capture_output=True,
            text=True,
            timeout=1800,
            check=False,
        )
        if lauf.returncode != 0 or not msh.exists():
            print(f"  Vernetzen gescheitert: {lauf.stderr[:100]}")
            return None
        knoten, tet = lies_msh_tetraeder(msh)
        vernetzen = time.perf_counter() - t

    basis = baue_basis(knoten, tet, ordnung)
    t = time.perf_counter()
    k = steifigkeitsmatrix(basis, werkstoff())
    zusammenbau = time.perf_counter() - t

    orte = doflagen(basis)
    fest = np.flatnonzero(orte[:, 0] <= orte[:, 0].min() + 1e-6)
    last = np.flatnonzero(orte[:, 0] >= orte[:, 0].max() - 1e-6)
    b = np.zeros(basis.N)
    b[last[dof_richtungen(basis)[last] == 2]] = -1.0
    b[fest] = 0.0
    # Zeilen UND Spalten der festen Freiheitsgrade nullen, Eins auf die
    # Diagonale -- dieselbe Form wie im Voxelmodell, und symmetrisch.
    import scipy.sparse as sp

    maske = np.ones(basis.N)
    maske[fest] = 0.0
    d = sp.diags(maske)
    k = (d @ k @ d + sp.diags(1.0 - maske)).tocsr()

    moden = starrkoerpermoden(orte[::3])
    print(
        f"\nTetraeder {groesse:.1f} mm, P{ordnung}: {len(tet)} Elemente, "
        f"{basis.N} Freiheitsgrade (vernetzt in {vernetzen:.0f} s, Matrix {zusammenbau:.1f} s)",
        flush=True,
    )
    return loese(k, b, moden, f"Tet {groesse:.1f} mm P{ordnung}")


def voxel(h: float):
    from dataclasses import replace

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.fem.loeser import starrkoerpermoden
    from strukturoptimierer.fem.operator import FEOperator, simp_skalierung
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    konf = replace(lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=h)
    aufgabe = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe
    op = FEOperator(aufgabe.gitter, werkstoff(), aufgabe.gesperrte_dofs)
    t = time.perf_counter()
    k = op.zusammenbauen(simp_skalierung(np.full(op.nel, 0.5)))
    zusammenbau = time.perf_counter() - t
    print(
        f"\nVoxel {h:.1f} mm: {op.nel} Elemente, {op.ndof} Freiheitsgrade "
        f"(Matrix {zusammenbau:.1f} s)",
        flush=True,
    )
    b = aufgabe.lastfaelle[0].kraft_N
    return loese(k, b, starrkoerpermoden(aufgabe.gitter.knotenkoordinaten()), f"Voxel {h:.1f} mm")


def main() -> int:
    print(f"Toleranz {TOLERANZ:g}, ein Faden je Lösung wie im Programm")
    ergebnis = {"Voxel 1 mm": voxel(1.0)}
    for groesse, ordnung in ((3.0, 1), (2.0, 1), (3.0, 2), (2.0, 2), (1.5, 2)):
        ergebnis[f"Tet {groesse} mm P{ordnung}"] = tetraeder(groesse, ordnung)
    print("\n=== Zusammenfassung: AMG-Aufbau + CG ===")
    for name, wert in ergebnis.items():
        print(f"  {name:20s} {wert if wert is None else round(wert, 1)} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
