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

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.material import steifigkeit  # noqa: E402
from voxwerk.validation.am_netz import (  # noqa: E402
    ORDNUNG,
    RAND_TOLERANZ_MM,
    _lies_haut,
    randbedingungen_am_netz,
)
from voxwerk.validation.calculix import (  # noqa: E402
    CcxLast,
    CcxModell,
    c3d10_aus_basis,
    rechne_modell,
)
from voxwerk.validation.ftetwild import vernetze_tetraeder_ftetwild  # noqa: E402
from voxwerk.validation.netz_vergroebern import vergroebere_fuer_nachweis  # noqa: E402
from voxwerk.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    exakter_quadraturgrad,
    loese_tetraeder_mehrere,
    tetspannungen,
)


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

    knoten, elemente, x_dofs = c3d10_aus_basis(basis)
    if not np.array_equal(x_dofs, 3 * np.arange(knoten.shape[0])):
        raise SystemExit("Die Freiheitsgrade liegen nicht je Knoten hintereinander.")
    gesperrt = np.asarray(gesperrt, dtype=np.int64)
    modell = CcxModell(
        knoten=knoten,
        elemente=elemente,
        kennwerte=aufbau.aufgabe.material.steifigkeit,
        bindungen=(gesperrt // 3, np.eye(3)[gesperrt % 3]),
    )
    ccx = rechne_modell(modell, [CcxLast(knotenkraft=f.reshape(-1, 3))])[0]
    t_ccx = ccx.zeit_s
    u_ccx = ccx.verschiebung.ravel()
    s_ccx = ccx.spannung

    c_eigen, c_ccx = float(f @ eigen.verschiebung), float(f @ u_ccx)
    du = np.linalg.norm(u_ccx - eigen.verschiebung) / np.linalg.norm(eigen.verschiebung)
    skala = np.max(np.abs(s_eigen))
    ds = np.abs(s_ccx - s_eigen).max() / skala
    vm = lambda s: np.sqrt(  # noqa: E731
        0.5 * ((s[:, 0] - s[:, 1]) ** 2 + (s[:, 1] - s[:, 2]) ** 2 + (s[:, 2] - s[:, 0]) ** 2)
        + 3.0 * (s[:, 3] ** 2 + s[:, 4] ** 2 + s[:, 5] ** 2)
    )
    rel = c_ccx / c_eigen - 1
    print(f"Nachgiebigkeit: eigen {c_eigen:.6f}, CalculiX {c_ccx:.6f} N*mm ({rel:+.2e})")
    print(f"Verschiebung: relative Abweichung (2-Norm) {du:.2e}")
    print(f"Spannung je Element: größte Abweichung {ds:.2e} des größten Werts ({skala:.3f} MPa)")
    print(f"von Mises max: eigen {vm(s_eigen).max():.4f}, CalculiX {vm(s_ccx).max():.4f} MPa")
    print(f"Zeit: eigen {t_eigen:.1f} s, CalculiX {t_ccx:.1f} s")


if __name__ == "__main__":
    main()
