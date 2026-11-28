"""Gegenprobe des Netznachweises mit CalculiX: dasselbe Tetraedernetz, dieselben Randbedingungen.

Konzept, M3: "Kragbalken in CalculiX gegen das eigene FE"; der Bericht nennt den Nachweis am Netz
"nicht geeicht". Hier wird das Tetraedernetz eines echten Laufs (Haut `ergebnis.stl`, fTetWild wie
im Produkt) einmal mit unserem Löser (scikit-fem, quadratische Tetraeder) und einmal mit CalculiX
(C3D10) gerechnet -- mit **denselben** gesperrten Freiheitsgraden und **denselben** Knotenlasten
(der konsistent integrierte Lastvektor aus `randbedingungen_am_netz`). Verglichen werden
Nachgiebigkeit, Verschiebungen und die Spannung je Element (Mittel über die Integrationspunkte;
bei C3D10 gibt CalculiX sie an den vier Integrationspunkten aus).

Was das prüft: Löser, Ansatzfunktionen, Materialmatrix (Engineering Constants gegen unsere
Voigt-Matrix) und Spannungsberechnung unabhängig voneinander. Was es **nicht** prüft: Vernetzung,
Haut und Auswertevorschrift (dafür ist ein Fall mit bekannter Lösung nötig).

Aufruf (PowerShell, Umgebung "so"):
    python spikes/nachweis_calculix_gegenprobe.py <welle.yaml> <ergebnis.stl> [kante_mm]
"""

from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.material import engineering_constants, steifigkeit  # noqa: E402
from voxwerk.validation.am_netz import (  # noqa: E402
    ORDNUNG,
    RAND_TOLERANZ_MM,
    _lies_haut,
    randbedingungen_am_netz,
)
from voxwerk.validation.calculix import lies_dat_block, rufe_ccx  # noqa: E402
from voxwerk.validation.ftetwild import vernetze_tetraeder_ftetwild  # noqa: E402
from voxwerk.validation.netz_vergroebern import vergroebere_fuer_nachweis  # noqa: E402
from voxwerk.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    exakter_quadraturgrad,
    loese_tetraeder_mehrere,
    tetspannungen,
)

# C3D10: Ecken 1-4, dann die Kantenmitten 1-2, 2-3, 1-3, 1-4, 2-4, 3-4 (CalculiX-Handbuch).
KANTEN_C3D10 = ((0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3))
# CalculiX gibt Spannungen als xx, yy, zz, xy, xz, yz aus; unsere Voigt-Reihenfolge ist
# xx, yy, zz, yz, xz, xy.
CCX_NACH_VOIGT = (0, 1, 2, 5, 4, 3)


def knoten_und_elemente(basis):
    """Knoten (je Ort einer) und C3D10-Elemente, dazu je Knoten die Nummern der drei dofs."""
    orte = basis.doflocs.T  # (N, 3), je dof sein Ort
    richtung = np.tile(np.arange(3), basis.N // 3)
    x_dofs = np.flatnonzero(richtung == 0)
    # dofs eines Knotens liegen bei skfem hintereinander (x, y, z); geprüft, nicht angenommen
    assert np.allclose(orte[x_dofs], orte[x_dofs + 1]) and np.allclose(
        orte[x_dofs], orte[x_dofs + 2]
    )
    knoten = orte[x_dofs]
    baum = cKDTree(knoten)
    t = basis.mesh.t.T  # (n, 4) Eckknoten des Netzes
    ecken = basis.mesh.p.T[t]  # (n, 4, 3)
    punkte = [ecken[:, i] for i in range(4)] + [
        0.5 * (ecken[:, a] + ecken[:, b]) for a, b in KANTEN_C3D10
    ]
    elemente = np.stack([baum.query(p)[1] for p in punkte], axis=1)  # (n, 10)
    abstand = np.max([baum.query(p)[0] for p in punkte])
    return knoten, elemente, x_dofs, abstand


def schreibe_inp(ziel, knoten, elemente, kennwerte, gesperrt, last):
    e1, e2, e3, nu12, nu13, nu23, g12, g13, g23 = engineering_constants(kennwerte)
    z = ["*HEADING", "Voxwerk: Gegenprobe Netznachweis", "*NODE"]
    z += [f"{i + 1}, {x:.10f}, {y:.10f}, {w:.10f}" for i, (x, y, w) in enumerate(knoten)]
    z.append("*ELEMENT, TYPE=C3D10, ELSET=EALL")
    z += [f"{e + 1}, " + ", ".join(str(k + 1) for k in el) for e, el in enumerate(elemente)]
    z += [
        "*MATERIAL, NAME=WERKSTOFF",
        "*ELASTIC, TYPE=ENGINEERING CONSTANTS",
        f"{e1}, {e2}, {e3}, {nu12}, {nu13}, {nu23}, {g12}, {g13}",
        f"{g23}",
        "*SOLID SECTION, ELSET=EALL, MATERIAL=WERKSTOFF",
        "*NSET, NSET=NALL, GENERATE",
        f"1, {len(knoten)}, 1",
        "*STEP",
        "*STATIC",
        "*BOUNDARY",
    ]
    z += [f"{k + 1}, {r + 1}, {r + 1}, 0.0" for k, r in gesperrt]
    z.append("*CLOAD")
    z += [f"{k + 1}, {r + 1}, {f:.12e}" for k, r, f in last]
    z += ["*NODE PRINT, NSET=NALL", "U", "*EL PRINT, ELSET=EALL", "S", "*END STEP", ""]
    ziel.write_text("\n".join(z), encoding="utf-8")


def main() -> None:
    kfg, stl = Path(sys.argv[1]), Path(sys.argv[2])
    kante = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
    k = lies_konfiguration(kfg)
    aufbau = baue_aufgabe(k)
    with tempfile.TemporaryDirectory() as ordner:
        haut = vergroebere_fuer_nachweis(stl, Path(ordner) / "haut.stl", kante)
        hk, hf = _lies_haut(haut.pfad)
    knoten_t, tet = vernetze_tetraeder_ftetwild(hk, hf, kante)
    basis = baue_basis(knoten_t, tet, ordnung=ORDNUNG, quadraturgrad=exakter_quadraturgrad(ORDNUNG))
    gesperrt, lasten = randbedingungen_am_netz(k, aufbau.system, basis, RAND_TOLERANZ_MM)
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)
    nummer = sorted(lasten)[0]
    f = np.asarray(lasten[nummer], dtype=np.float64)
    t0 = time.perf_counter()
    eigen = loese_tetraeder_mehrere(basis, c, gesperrt, [f], loeser="superlu")[0]
    t_eigen = time.perf_counter() - t0
    s_eigen = tetspannungen(basis, eigen.verschiebung, c)
    print(f"Netz: {len(tet)} Tetraeder, {basis.N} Freiheitsgrade, Kante {kante} mm")

    knoten, elemente, x_dofs, abstand = knoten_und_elemente(basis)
    print(f"Zuordnung der Kantenmitten: größter Abstand {abstand:.2e} mm")
    dof_zu_knoten = np.empty(basis.N, dtype=np.int64)
    dof_zu_knoten[x_dofs] = np.arange(len(x_dofs))
    dof_zu_knoten[x_dofs + 1] = np.arange(len(x_dofs))
    dof_zu_knoten[x_dofs + 2] = np.arange(len(x_dofs))
    gesp = [(int(dof_zu_knoten[d]), int(d % 3)) for d in np.asarray(gesperrt)]
    belegt = np.flatnonzero(f != 0.0)
    last = [(int(dof_zu_knoten[d]), int(d % 3), float(f[d])) for d in belegt]

    with tempfile.TemporaryDirectory(prefix="ccx_nachweis_") as ordner:
        inp = Path(ordner) / "nachweis.inp"
        schreibe_inp(inp, knoten, elemente, aufbau.aufgabe.material.steifigkeit, gesp, last)
        t0 = time.perf_counter()
        lauf = rufe_ccx(inp, zeitgrenze_s=3600.0)
        t_ccx = time.perf_counter() - t0
        if not lauf.erfolgreich:
            print(lauf.ausgabe[-2000:])
            raise SystemExit("CalculiX gescheitert")
        u_zeilen = lies_dat_block(lauf.dat, "displacements")
        s_zeilen = lies_dat_block(lauf.dat, "stresses")
    u_ccx = np.zeros(basis.N)
    for zeile in u_zeilen:
        kn = int(zeile[0]) - 1
        u_ccx[x_dofs[kn] : x_dofs[kn] + 3] = zeile[1:4]
    s = np.zeros((len(tet), 6))
    n = np.zeros(len(tet))
    for zeile in s_zeilen:
        el = int(zeile[0]) - 1
        s[el] += np.asarray(zeile[2:8])[list(CCX_NACH_VOIGT)]
        n[el] += 1
    s_ccx = s / n[:, None]

    c_eigen, c_ccx = float(f @ eigen.verschiebung), float(f @ u_ccx)
    du = np.linalg.norm(u_ccx - eigen.verschiebung) / np.linalg.norm(eigen.verschiebung)
    skala = np.max(np.abs(s_eigen))
    ds = np.abs(s_ccx - s_eigen).max() / skala
    vm = lambda s: np.sqrt(  # noqa: E731
        0.5 * ((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2)
        + 3.0 * (s[:, 3] ** 2 + s[:, 4] ** 2 + s[:, 5] ** 2)
    )
    print(
        f"Nachgiebigkeit: eigen {c_eigen:.6f}, CalculiX {c_ccx:.6f} N*mm ({(c_ccx / c_eigen - 1):+.2e})"
    )
    print(f"Verschiebung: relative Abweichung (2-Norm) {du:.2e}")
    print(f"Spannung je Element: größte Abweichung {ds:.2e} des größten Werts ({skala:.3f} MPa)")
    print(f"von Mises max: eigen {vm(s_eigen).max():.4f}, CalculiX {vm(s_ccx).max():.4f} MPa")
    print(f"Integrationspunkte je Element bei CalculiX: {np.unique(n)}")
    print(f"Zeit: eigen {t_eigen:.1f} s, CalculiX {t_ccx:.1f} s")


if __name__ == "__main__":
    main()
