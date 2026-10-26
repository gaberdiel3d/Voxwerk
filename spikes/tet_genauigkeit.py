"""Wie genau sind Voxel-Hexaeder, P1- und P2-Tetraeder -- je Rechenaufwand?

Versuchszweig `versuch/tetraeder`. Die Kosten einer Lösung sind gemessen
(`tet_loesung_kosten.py`); ohne die Genauigkeit sagen sie nichts. P1 ist
15- bis 50-mal billiger als das Voxelgitter, aber für Spannungen
bekanntermaßen ungenau.

Gemessen wird an einem **Quader als Kragbalken** mit Eigengewicht als
Volumenlast. Dort sind Voxelgitter und Tetraedernetz geometrisch beide
exakt -- verglichen wird also die Elementart, nicht die Randtreppe. Die
Randtreppe, der eigentliche Vorteil des angepassten Netzes, wird damit
**nicht** mitgemessen und gehört in einen eigenen Versuch am echten Teil.

Beobachtet werden zwei Größen, genau die, die das Programm benutzt:

* die Nachgiebigkeit (Energie)
* die Spannung sigma_xx **am Elementmittelpunkt**, höchster Wert in einer
  Scheibe um die Balkenmitte. Das Konzept legt die Spannung an den
  Mittelpunkt; ein grobes Element liegt dort weit unter der Oberfläche
  und unterschätzt die Randspannung -- genau der Fehler, der für eine
  Festigkeitsbedingung zählt.

Bezug ist das feinste Tetraedernetz mit quadratischen Ansätzen, gegengeprüft
mit dem feinsten Voxelgitter.

Eine Volumenlast und keine Flächenlast, weil sie für alle Elementarten
konsistent aufzubringen ist (Voxel: Volumen/8 je Knoten, Tetraeder: skfem).
Gleiche Knotenkräfte auf quadratischen Elementen waren schon einmal um
14 Prozent falsch.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import scipy.sparse as sp

L, B, H = 60.0, 12.0, 12.0
E, NU = 3000.0, 0.35
G_Z = -1.0  # N/mm^3, Volumenlast in z
TOLERANZ = 1e-9


def c_matrix() -> np.ndarray:
    """Isotrop, Voigt (xx, yy, zz, yz, xz, xy), technische Scherung."""
    lam = E * NU / ((1 + NU) * (1 - 2 * NU))
    mu = E / (2 * (1 + NU))
    c = np.zeros((6, 6))
    c[:3, :3] = lam
    c[0, 0] = c[1, 1] = c[2, 2] = lam + 2 * mu
    c[3, 3] = c[4, 4] = c[5, 5] = mu
    return c


def loese(k, b, orte, name):
    import pyamg

    from strukturoptimierer.fem.loeser import starrkoerpermoden

    moden = starrkoerpermoden(orte)
    h = pyamg.smoothed_aggregation_solver(k.tocsr(), B=moden)
    u = h.solve(b, tol=TOLERANZ, accel="cg", maxiter=2000)
    rest = float(np.linalg.norm(k @ u - b) / np.linalg.norm(b))
    assert rest < 1e-6, f"{name}: Residuum {rest:.1e}"
    return u


def scheibe(mitten: np.ndarray, breite: float) -> np.ndarray:
    return np.abs(mitten[:, 0] - L / 2) <= breite


def hexaeder(h: float):
    from strukturoptimierer.core.problem import Gitter
    from strukturoptimierer.fem.operator import FEOperator
    from strukturoptimierer.strength.spannung import elementspannungen

    nx, ny, nz = round(L / h), round(B / h), round(H / h)
    g = Gitter(nx, ny, nz, h_mm=h)
    kn = g.knotenkoordinaten()
    fest = np.flatnonzero(kn[:, 0] <= 1e-9)
    op = FEOperator(g, c_matrix(), g.freiheitsgrade(fest))
    k = op.zusammenbauen(np.ones(op.nel))

    f = np.zeros(op.ndof)
    ke = g.elementknoten()
    np.add.at(f, 3 * ke.ravel() + 2, G_Z * h**3 / 8.0)
    f[op.gesperrte_dofs] = 0.0

    t = time.perf_counter()
    u = loese(k, f, kn, f"Hex {h}")
    dauer = time.perf_counter() - t
    sigma = elementspannungen(op, u)[:, 0]
    sel = scheibe(g.elementmittelpunkte(), max(h, 1.0))
    return op.ndof, float(f @ u), float(np.max(np.abs(sigma[sel]))), dauer


def tetraeder(groesse: float, ordnung: int):
    from skfem import LinearForm

    from strukturoptimierer.validation.gmsh import _startbefehl, finde_gmsh, lies_msh_tetraeder
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        doflagen,
        steifigkeitsmatrix,
        tetspannungen,
    )

    with tempfile.TemporaryDirectory() as ordner:
        geo = Path(ordner) / "balken.geo"
        geo.write_text(
            f'SetFactory("OpenCASCADE");\nBox(1) = {{0, 0, 0, {L}, {B}, {H}}};\n',
            encoding="utf-8",
        )
        msh = Path(ordner) / "balken.msh"
        lauf = subprocess.run(
            [
                *_startbefehl(finde_gmsh()),
                str(geo),
                "-3",
                "-format",
                "msh2",
                "-clmin",
                str(groesse),
                "-clmax",
                str(groesse),
                "-nopopup",
                "-o",
                str(msh),
            ],
            capture_output=True,
            text=True,
            timeout=900,
            check=False,
        )
        if lauf.returncode != 0 or not msh.exists():
            raise RuntimeError(f"gmsh: {lauf.stderr[:150]}")
        knoten, tet = lies_msh_tetraeder(msh)

    basis = baue_basis(knoten, tet, ordnung)
    k = steifigkeitsmatrix(basis, c_matrix())

    @LinearForm
    def last(v, _):
        return G_Z * v.value[2]

    f = last.assemble(basis)
    orte = doflagen(basis)
    fest = np.flatnonzero(orte[:, 0] <= 1e-6)
    maske = np.ones(basis.N)
    maske[fest] = 0.0
    d = sp.diags(maske)
    k = (d @ k @ d + sp.diags(1.0 - maske)).tocsr()
    f = f * maske

    t = time.perf_counter()
    u = loese(k, f, orte[::3], f"Tet {groesse} P{ordnung}")
    dauer = time.perf_counter() - t
    sigma = tetspannungen(basis, u, c_matrix())[:, 0]
    mitten = knoten[tet].mean(axis=1)
    sel = scheibe(mitten, max(groesse, 1.0))
    return basis.N, float(f @ u), float(np.max(np.abs(sigma[sel]))), dauer


def main() -> int:
    ergebnisse: list[tuple[str, int, float, float, float]] = []

    def melde(name, wert):
        n, c, s, d = wert
        ergebnisse.append((name, n, c, s, d))
        print(
            f"  {name:16s} {n:9d} dof  c = {c:.6f}  sigma_xx = {s:8.3f}  Lösung {d:5.1f} s",
            flush=True,
        )

    print(f"Balken {L} x {B} x {H} mm, E = {E}, nu = {NU}, Volumenlast {G_Z} N/mm^3\n")
    for h in (4.0, 3.0, 2.0, 1.5, 1.0, 0.75, 0.5):
        melde(f"Hex  {h} mm", hexaeder(h))
    for g in (4.0, 3.0, 2.0, 1.5):
        melde(f"Tet P1 {g} mm", tetraeder(g, 1))
    for g in (6.0, 4.0, 3.0, 2.0, 1.5, 1.0):
        melde(f"Tet P2 {g} mm", tetraeder(g, 2))

    bezug = next(e for e in ergebnisse if e[0] == "Tet P2 1.0 mm")
    gegen = next(e for e in ergebnisse if e[0] == "Hex  0.5 mm")
    print(f"\nBezug Tet P2 1,0 mm: c = {bezug[2]:.6f}, sigma = {bezug[3]:.3f}")
    print(
        f"Gegenprobe Hex 0,5 mm: c abweichend {(gegen[2] - bezug[2]) / bezug[2] * 100:+.2f} %, "
        f"sigma {(gegen[3] - bezug[3]) / bezug[3] * 100:+.2f} %\n"
    )
    print(f"{'Fall':16s} {'dof':>9s} {'Lösung':>8s} {'Fehler c':>10s} {'Fehler sigma':>13s}")
    for name, n, c, s, d in ergebnisse:
        print(
            f"{name:16s} {n:9d} {d:7.1f}s {(c - bezug[2]) / bezug[2] * 100:+9.2f}% "
            f"{(s - bezug[3]) / bezug[3] * 100:+12.2f}%"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
