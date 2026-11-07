"""Referenznachweis mit fTetWild statt Gmsh vernetzen.

Modi:
  python spikes/ftetwild_vergleich.py haut <stl> <kante> <ordner>
  python spikes/ftetwild_vergleich.py netz <haut.stl> <kante> <ordner>
  python spikes/ftetwild_vergleich.py daten <ordner>

Danach: `loeser_vergleich.py pardiso <ordner>` und `bewerte` verwenden.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def _messung(ordner: Path, name: str, **werte) -> None:
    (ordner / f"{name}.json").write_text(json.dumps(werte, indent=2), encoding="utf-8")
    print(f"{name}: {json.dumps(werte)}", flush=True)


def haut(stl: Path, kante: float, ordner: Path) -> None:
    from strukturoptimierer.validation.netz_vergroebern import vergroebere_fuer_nachweis

    ordner.mkdir(parents=True, exist_ok=True)
    ergebnis = vergroebere_fuer_nachweis(stl, ordner / "haut.stl", kante)
    _messung(
        ordner,
        "haut",
        pfad=str(ergebnis.pfad),
        dreiecke_vorher=ergebnis.dreiecke_vorher,
        dreiecke_nachher=ergebnis.dreiecke_nachher,
        volumenabweichung=ergebnis.volumenabweichung,
    )


def netz(stl: Path, kante: float, ordner: Path) -> None:
    import psutil
    import pytetwild
    import trimesh

    ordner.mkdir(parents=True, exist_ok=True)
    beginn = time.perf_counter()
    netz = trimesh.load(str(stl), force="mesh")
    knoten, tets = pytetwild.tetrahedralize(
        np.asarray(netz.vertices, dtype=np.float64),
        np.asarray(netz.faces, dtype=np.int64),
        edge_length_abs=kante,
        optimize=True,
        simplify=False,
        quiet=True,
    )
    np.savez(ordner / "netz.npz", knoten=knoten, tets=tets)
    a = knoten[tets[:, 1]] - knoten[tets[:, 0]]
    b = knoten[tets[:, 2]] - knoten[tets[:, 0]]
    c = knoten[tets[:, 3]] - knoten[tets[:, 0]]
    volumen = np.abs(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6.0
    laengen = []
    flaechen = np.zeros(len(tets))
    for i in range(4):
        for j in range(i + 1, 4):
            laengen.append(np.linalg.norm(knoten[tets[:, i]] - knoten[tets[:, j]], axis=1))
    for i, j, k in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)):
        flaechen += (
            np.linalg.norm(
                np.cross(
                    knoten[tets[:, j]] - knoten[tets[:, i]],
                    knoten[tets[:, k]] - knoten[tets[:, i]],
                ),
                axis=1,
            )
            / 2.0
        )
    laengen = np.max(laengen, axis=0)
    guete = 36.0 * volumen / (np.sqrt(6.0) * flaechen * laengen)
    _messung(
        ordner,
        "ftetwild",
        knoten=len(knoten),
        tetraeder=len(tets),
        volumen_netz=float(volumen.sum()),
        volumen_haut=float(netz.volume),
        volumenabweichung=float(volumen.sum() / netz.volume - 1.0),
        min_volumen=float(volumen.min()),
        degenerierte=int(np.count_nonzero(volumen <= 1e-12)),
        guete_quantile=np.quantile(guete, [0.0, 0.01, 0.5, 1.0]).tolist(),
        kanten_quantile=np.quantile(laengen, [0.0, 0.1, 0.5, 0.9, 1.0]).tolist(),
        sekunden=time.perf_counter() - beginn,
        spitze_mb=float(psutil.Process().memory_info().peak_wset) / 1e6,
    )


def daten(ordner: Path) -> None:
    from dataclasses import replace

    import scipy.sparse as sp

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.validation import am_netz as an
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, steifigkeitsmatrix

    beginn = time.perf_counter()
    netz = np.load(ordner / "netz.npz")
    knoten, tets = netz["knoten"], netz["tets"]
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    h = aufbau.aufgabe.gitter.h_mm
    basis = baue_basis(knoten, tets, 2)
    gesperrt, lasten = an.randbedingungen_am_netz(konf, aufbau.system, basis, h)
    if len(lasten) != 1:
        raise ValueError("Der Vergleich erwartet genau einen Lastfall.")
    kraft = lasten[min(lasten)]
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)
    matrix = steifigkeitsmatrix(basis, c).tocsr()
    frei = np.setdiff1d(np.arange(basis.N), gesperrt)
    a = matrix[frei][:, frei]
    sp.save_npz(ordner / "matrix.npz", a)
    np.save(ordner / "rechte_seite.npy", kraft[frei])
    np.savez(
        ordner / "modell.npz",
        knoten=knoten,
        tets=tets,
        kraft=kraft,
        frei=frei,
        kante=2.0,
    )
    _messung(
        ordner,
        "datensatz",
        tetraeder=len(tets),
        freiheitsgrade=int(basis.N),
        frei=int(len(frei)),
        nichtnullen=int(a.nnz),
        sekunden=time.perf_counter() - beginn,
    )


def main() -> int:
    modus = sys.argv[1]
    if modus == "haut":
        haut(Path(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]))
    elif modus == "netz":
        netz(Path(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]))
    elif modus == "daten":
        daten(Path(sys.argv[2]))
    else:
        raise ValueError(f"Unbekannter Modus '{modus}'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
