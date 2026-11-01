"""Welche Lagerregel macht das Ergebnis vom Netz unabhängig?

Verglichen werden Regeln, mit denen das Lager (Zylinderauswahl) auf ein Tetraedernetz gelegt
wird. Die Matrix wird je Netz einmal gebildet, die Regeln unterscheiden sich nur in den
gesperrten Freiheitsgraden und in der Lastfläche.

    alle     alle P2-Knoten im Band um die Auswahl (Regel des Programms, Toleranz 1 mm)
    rand     nur Knoten auf dem Rand im Band
    facette  alle Knoten der Randfacetten, deren Mittelpunkt im Band liegt

Die Last nimmt jeweils die Randfacetten im selben Band. Maßstab einer guten Regel: Gmsh und
fTetWild liegen eng beieinander, und c ändert sich mit der Netzgröße wenig. Die weiteren
Bänder der Facettenregel zeigen, dass c ab 0,75 mm um 0,9 bis 2,7 % abweicht (Bauteil, Netz
3 mm; Gmsh 8,383/8,377/8,264/8,244/8,227, fTetWild 9,059/9,040/8,963/8,878/8,797 bei
0,3/0,5/0,75/1,0/1,5 mm).

Aufruf (Umgebung mit pypardiso):
    python spikes/rand_regel_vergleich.py <ausgabe.json> <name=netz.npz>...
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]

# (Name, Art, Toleranz in mm)
REGELN = [
    ("alle_1.0", "alle", 1.0),
    ("rand_1.0", "rand", 1.0),
    ("rand_0.5", "rand", 0.5),
    ("rand_0.3", "rand", 0.3),
    ("facette_0.5", "facette", 0.5),
    ("facette_0.3", "facette", 0.3),
    ("facette_0.75", "facette", 0.75),
    ("facette_1.0", "facette", 1.0),
    ("facette_1.5", "facette", 1.5),
]


def main() -> int:
    import pypardiso

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl, baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.validation import am_netz as an
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        doflagen,
        flaechenlast_aus_auswahl,
        randfacetten_nahe,
        steifigkeitsmatrix,
    )

    ziel = Path(sys.argv[1])
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)
    lager = [_flaechenauswahl(a.auswahl, a.name, aufbau.system, "Das Lager") for a in konf.lager]
    kraefte = [
        (a, _flaechenauswahl(a.auswahl, a.name, aufbau.system, "Die Kraft")) for a in konf.kraefte
    ]

    ergebnisse: dict[str, dict] = {}
    for angabe in sys.argv[2:]:
        name, _, pfad = angabe.partition("=")
        daten = np.load(pfad)
        knoten = np.asarray(daten["knoten"], dtype=np.float64)
        tets = np.array(daten["tets"], dtype=np.int64)
        a, b, d = (knoten[tets[:, i]] - knoten[tets[:, 0]] for i in (1, 2, 3))
        negativ = np.einsum("ij,ij->i", a, np.cross(b, d)) < 0.0
        tets[negativ, 1], tets[negativ, 2] = tets[negativ, 2].copy(), tets[negativ, 1].copy()
        basis = baue_basis(knoten, tets, ordnung=an.ORDNUNG)
        punkte = doflagen(basis)[::3]
        randknoten = np.unique(basis.get_dofs(basis.mesh.boundary_facets()).all() // 3)
        k = steifigkeitsmatrix(basis, c).tocsr()

        for regel, art, tol in REGELN:
            t0 = time.perf_counter()
            knoten_fest: list[np.ndarray] = []
            for auswahl in lager:
                if art == "alle":
                    treffer = np.flatnonzero(auswahl.abstand(punkte) <= tol)
                elif art == "rand":
                    nah = auswahl.abstand(punkte[randknoten]) <= tol
                    treffer = randknoten[nah]
                else:
                    facetten = randfacetten_nahe(basis, auswahl.abstand, tol)
                    treffer = np.unique(basis.get_dofs(facetten).all() // 3)
                knoten_fest.append(treffer)
            fest = np.unique(np.concatenate(knoten_fest))
            gesperrt = np.sort(np.concatenate([3 * fest + r for r in range(3)]))
            kraft = np.zeros(basis.N)
            for ang, auswahl in kraefte:
                facetten = randfacetten_nahe(basis, auswahl.abstand, tol)
                kraft += flaechenlast_aus_auswahl(
                    basis,
                    facetten,
                    kraft_N=aufbau.system.richtung_hin(ang.kraft_N),
                    moment_Nmm=aufbau.system.richtung_hin(ang.moment_Nmm),
                    verteilung=ang.verteilung,
                    achse=getattr(auswahl, "achse", None),
                )
            frei = np.setdiff1d(np.arange(basis.N), gesperrt)
            u = np.zeros(basis.N)
            u[frei] = pypardiso.spsolve(k[frei][:, frei], kraft[frei])
            zeile = {
                "c": float(kraft @ u),
                "gesperrte_knoten": int(fest.size),
                "sekunden": time.perf_counter() - t0,
            }
            ergebnisse[f"{name}_{regel}"] = zeile
            print(
                f"{name:9s} {regel:12s}: c = {zeile['c']:.4f}  gesperrte Knoten "
                f"{zeile['gesperrte_knoten']:5d}  ({zeile['sekunden']:.0f} s)",
                flush=True,
            )
            ziel.write_text(json.dumps(ergebnisse, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
