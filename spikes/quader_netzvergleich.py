"""Quader mit bekannter Lösung: Gmsh gegen fTetWild, ideal gegen Programmregel.

Frage: Warum rechnet fTetWild am Bauteil 2,7 bis 4,6 % weicher als Gmsh? Liegt es am
Netz oder an der Art, wie Lager und Last auf das Netz gelegt werden (alle Knoten im Band
der Voxelkante um die Lagerfläche; alle Randfacetten im Band um die Lastfläche)?

Ein Kragbalken 60 x 10 x 10 mm, eingespannt bei x = 0, mit der Querkraft F in y auf der
Stirnfläche x = L. Bezug ist ein feines strukturiertes Netz mit derselben Randbedingung;
dazu die Balkentheorie (Biegung + Schub) zur Orientierung, nicht als Bezug (die volle
Einspannung hält die Querkontraktion fest und macht den Balken etwas steifer).

Randbedingungsvarianten (Toleranz = Abstand von der Fläche, bis zu dem Knoten und
Facetten dazugehören):

    ideal     1e-3 mm   -- nur die Ebene
    band0.1   0,1 mm    -- fängt Knoten ab, die die fTetWild-Hülle leicht verschiebt
    projekt   1,0 mm    -- die Regel des Programms (Toleranz = Voxelkante)

Zwei Modi, weil pytetwild und PARDISO in getrennten Umgebungen liegen:

    python spikes/quader_netzvergleich.py netze   <ordner> <h_mm>...   (fTetWild-Umgebung)
    python spikes/quader_netzvergleich.py bewerte <ordner> <h_mm>...   (PARDISO-Umgebung)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

LAENGE, BREITE, HOEHE = 60.0, 10.0, 10.0
KRAFT_N = -100.0
E_MODUL, QUERKONTRAKTION = 210_000.0, 0.3
VARIANTEN = {"ideal": 1e-3, "band0.1": 0.1, "projekt": 1.0}


def _kante(h: float) -> str:
    return f"{h:g}".replace(".", "_")


def netze(ordner: Path, groessen: list[float]) -> None:
    import pytetwild
    import trimesh

    ordner.mkdir(parents=True, exist_ok=True)
    for h in groessen:
        quader = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
        quader.apply_translation((LAENGE / 2.0, BREITE / 2.0, HOEHE / 2.0))
        punkte, flaechen = trimesh.remesh.subdivide_to_size(
            quader.vertices, quader.faces, max_edge=h
        )
        haut = trimesh.Trimesh(punkte, flaechen, process=True)
        haut.export(ordner / f"haut_{_kante(h)}.stl")
        knoten, tets = pytetwild.tetrahedralize(
            np.asarray(haut.vertices, dtype=np.float64),
            np.asarray(haut.faces, dtype=np.int64),
            edge_length_abs=h,
            optimize=True,
            simplify=False,
            quiet=True,
        )
        np.savez(ordner / f"ftet_{_kante(h)}.npz", knoten=knoten, tets=tets)
        print(f"h = {h:g}: Haut {len(haut.faces)} Dreiecke, fTetWild {len(tets)} Tetraeder")


def _steifigkeit() -> np.ndarray:
    lam = E_MODUL * QUERKONTRAKTION / ((1 + QUERKONTRAKTION) * (1 - 2 * QUERKONTRAKTION))
    mu = E_MODUL / (2 * (1 + QUERKONTRAKTION))
    c = np.zeros((6, 6))
    c[:3, :3] = lam
    c[np.arange(3), np.arange(3)] = lam + 2 * mu
    c[np.arange(3, 6), np.arange(3, 6)] = mu
    return c


class _Ebene:
    """Auswahlobjekt wie im Programm: `abstand(punkte)` zur Ebene x = x0."""

    def __init__(self, x0: float) -> None:
        self.x0 = x0

    def abstand(self, punkte: np.ndarray) -> np.ndarray:
        return np.abs(np.asarray(punkte)[:, 0] - self.x0)


def _positiv_orientiert(knoten: np.ndarray, tets: np.ndarray) -> np.ndarray:
    tets = np.array(tets, dtype=np.int64)
    a, b, c = (knoten[tets[:, i]] - knoten[tets[:, 0]] for i in (1, 2, 3))
    negativ = np.einsum("ij,ij->i", a, np.cross(b, c)) < 0.0
    tets[negativ, 1], tets[negativ, 2] = tets[negativ, 2].copy(), tets[negativ, 1].copy()
    return tets


def _rechne(knoten: np.ndarray, tets: np.ndarray, toleranz: float) -> dict:
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        doflagen,
        flaechenlast_aus_auswahl,
        loese_tetraeder,
        randfacetten_nahe,
    )

    basis = baue_basis(knoten, _positiv_orientiert(knoten, tets), ordnung=2)
    orte = doflagen(basis)[::3]
    lager = _Ebene(0.0)
    last = _Ebene(LAENGE)
    treffer = np.flatnonzero(lager.abstand(orte) <= toleranz)
    gesperrt = np.sort(np.concatenate([3 * treffer + r for r in range(3)]))
    facetten = randfacetten_nahe(basis, last.abstand, toleranz)
    kraft = flaechenlast_aus_auswahl(basis, facetten, kraft_N=(0.0, KRAFT_N, 0.0))
    erg = loese_tetraeder(basis, _steifigkeit(), gesperrt, kraft, loeser="pardiso")
    return {
        "c": erg.nachgiebigkeit,
        "tets": int(len(tets)),
        "dof": int(basis.N),
        "gesperrte_knoten": int(treffer.size),
        "lastfacetten": int(facetten.size),
        "x_min": float(knoten[:, 0].min()),
        "x_max": float(knoten[:, 0].max()),
    }


def _balkentheorie() -> float:
    """c = F * w mit Biegung und Schub (Timoshenko, Kappa 5/6) am Rechteckquerschnitt."""
    traegheit = BREITE * HOEHE**3 / 12.0
    schub_modul = E_MODUL / (2 * (1 + QUERKONTRAKTION))
    w = abs(KRAFT_N) * LAENGE**3 / (3 * E_MODUL * traegheit)
    w += abs(KRAFT_N) * LAENGE / ((5.0 / 6.0) * schub_modul * BREITE * HOEHE)
    return abs(KRAFT_N) * w


def bewerte(ordner: Path, groessen: list[float]) -> None:
    from strukturoptimierer.validation.gmsh import lies_msh_tetraeder, vernetze_tetraeder
    from strukturoptimierer.validation.tetraeder_fe import quadernetz

    ergebnisse: dict[str, dict] = {"theorie_c": {"wert": _balkentheorie()}}
    print(f"Balkentheorie (Biegung + Schub): c = {_balkentheorie():.4f} N*mm")

    k_ref, t_ref = quadernetz((LAENGE, BREITE, HOEHE), (50, 8, 8))
    bezug = {name: _rechne(k_ref, t_ref, tol) for name, tol in VARIANTEN.items()}
    ergebnisse["bezug_strukturiert"] = bezug
    for name, zeile in bezug.items():
        print(
            f"Bezug (strukturiert, {zeile['tets']} Tetraeder) {name:8s}: c = {zeile['c']:.4f}, "
            f"gesperrte Knoten {zeile['gesperrte_knoten']}"
        )

    for h in groessen:
        haut = ordner / f"haut_{_kante(h)}.stl"
        msh = vernetze_tetraeder(haut, ordner / f"gmsh_{_kante(h)}.msh", h)
        netze_h = {"gmsh": lies_msh_tetraeder(msh)}
        ftet = np.load(ordner / f"ftet_{_kante(h)}.npz")
        netze_h["fTetWild"] = (ftet["knoten"], ftet["tets"])
        for mesher, (knoten, tets) in netze_h.items():
            for name, tol in VARIANTEN.items():
                zeile = _rechne(knoten, tets, tol)
                zeile["verhaeltnis_zum_bezug"] = zeile["c"] / bezug[name]["c"]
                ergebnisse[f"h{h:g}_{mesher}_{name}"] = zeile
                print(
                    f"h {h:4g}  {mesher:8s} {name:8s}: c = {zeile['c']:9.4f}  "
                    f"/Bezug {zeile['verhaeltnis_zum_bezug']:.4f}  "
                    f"Tetraeder {zeile['tets']:6d}  "
                    f"gesperrte Knoten {zeile['gesperrte_knoten']:5d}  "
                    f"Lastfacetten {zeile['lastfacetten']:4d}  "
                    f"x {zeile['x_min']:+.4f}..{zeile['x_max']:.4f}",
                    flush=True,
                )
    (ordner / "ergebnis.json").write_text(json.dumps(ergebnisse, indent=1), encoding="utf-8")


def main() -> int:
    modus, ordner = sys.argv[1], Path(sys.argv[2])
    groessen = [float(h) for h in sys.argv[3:]]
    if modus == "netze":
        netze(ordner, groessen)
    elif modus == "bewerte":
        bewerte(ordner, groessen)
    else:
        raise SystemExit(f"Unbekannter Modus '{modus}'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
