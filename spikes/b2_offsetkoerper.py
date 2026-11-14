"""B2/B3-Machbarkeit: exakte CAD-Körper der geschützten Zonen aus dem STEP.

Frage (docs/archiv/vorschlag_cad_offsetkoerper.md): Lassen sich die geschützten Zonen
(Hohlzylinder um Löcher) exakt aus dem STEP-Körper ausschneiden, als Netz fein
facettieren und mit dem optimierten Netz zu einem **dichten** Netz vereinigen?

Gemessen wird, je Schritt: Zeit, Volumen gegen die Rechnung, Dichtheit.

* Schritt 1: Zonenkörper in OpenCASCADE (Hohlzylinder) und Common mit dem STEP.
* Schritt 2: Facettieren mit Sehnenfehler `--tol`, Netz zusammenführen.
* Schritt 3: Option A: (optimiertes Netz - eingerückte Zone) vereinigt mit dem
  exakten Körper (Überlappung `--inset` mm, damit die Flächen nicht aufeinander liegen).
* Vergleich mit dem heutigen Weg (`setze_cad_wieder_ein` mit Voxelzonen), wenn
  `--heute` ein Netz nennt.

Aufruf (PowerShell):
    python spikes\b2_offsetkoerper.py --step "examples\\Test 1.step" `
        --netz <ergebnis_optimiert.stl> `
        --konfig examples\\test1_kragarm.yaml [--tol 0.01] [--inset 0.05]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np


def _hohlzylinder(mitte, achse, r_innen, r_aussen, laenge):
    """Ein Hohlzylinder als OCP-Körper; Achse und Mitte in mm (CAD-System)."""
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    a = np.asarray(achse, dtype=np.float64)
    a = a / np.linalg.norm(a)
    start = np.asarray(mitte, dtype=np.float64) - a * laenge / 2.0
    system = gp_Ax2(gp_Pnt(*start), gp_Dir(*a))
    aussen = BRepPrimAPI_MakeCylinder(system, r_aussen, laenge).Shape()
    if r_innen <= 0.0:
        return aussen
    innen = BRepPrimAPI_MakeCylinder(system, r_innen, laenge).Shape()
    return BRepAlgoAPI_Cut(aussen, innen).Shape()


def _volumen(form) -> float:
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(form, g)
    return float(g.Mass())


def _facettiere(form, tol_mm: float):
    """Ein trimesh-Netz aus dem Körper; gemeinsame Kanten werden verschweißt."""
    import trimesh
    from OCP.BRep import BRep_Tool
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS

    BRepMesh_IncrementalMesh(form, tol_mm, False, 0.2, False)
    punkte, dreiecke = [], []
    versatz = 0
    explorer = TopExp_Explorer(form, TopAbs_FACE)
    while explorer.More():
        flaeche = TopoDS.Face(explorer.Current())
        explorer.Next()
        ort = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(flaeche, ort)
        if tri is None:
            continue
        trsf = ort.Transformation()
        p = np.array(
            [
                [q.X(), q.Y(), q.Z()]
                for q in (tri.Node(i).Transformed(trsf) for i in range(1, tri.NbNodes() + 1))
            ]
        )
        t = np.array(
            [
                [
                    tri.Triangle(i).Value(1) - 1,
                    tri.Triangle(i).Value(2) - 1,
                    tri.Triangle(i).Value(3) - 1,
                ]
                for i in range(1, tri.NbTriangles() + 1)
            ]
        )
        if flaeche.Orientation() == TopAbs_REVERSED:
            t = t[:, ::-1]
        punkte.append(p)
        dreiecke.append(t + versatz)
        versatz += len(p)
    netz = trimesh.Trimesh(np.vstack(punkte), np.vstack(dreiecke), process=False)
    netz.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=6)
    netz.update_faces(netz.nondegenerate_faces())
    netz.remove_unreferenced_vertices()
    return netz


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--step", type=Path, required=True)
    p.add_argument(
        "--netz", type=Path, required=True, help="optimiertes Netz im Druckkoordinatensystem"
    )
    p.add_argument("--konfig", type=Path, required=True)
    p.add_argument("--tol", type=float, default=0.01)
    p.add_argument("--inset", type=float, default=0.05)
    p.add_argument("--ausgabe", type=Path, default=None)
    args = p.parse_args()

    import trimesh
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.postprocess.boolean import setze_cad_wieder_ein

    konf = lies_konfiguration(args.konfig)
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    system = aufbau.system

    leser = STEPControl_Reader()
    assert leser.ReadFile(str(args.step)) == IFSelect_RetDone
    leser.TransferRoots()
    koerper = leser.OneShape()
    print(f"STEP-Volumen {_volumen(koerper):.3f} mm^3", flush=True)

    # Zonen aus der Konfiguration: hier nur die Hohlzylinder (Beispielteil).
    zonen = []
    for g in konf.geschuetzt:
        a = g.auswahl
        if a.art != "hohlzylinder":
            print(f"  uebersprungen (nur Hohlzylinder im Spike): {g.name} ({a.art})")
            continue
        w = a.werte
        zonen.append(
            (
                g.name,
                _hohlzylinder(
                    w["mittelpunkt_mm"],
                    w["achse"],
                    w["innen_radius_mm"],
                    w["aussen_radius_mm"],
                    w["laenge_mm"],
                ),
                w,
            )
        )
    print(f"{len(zonen)} Zonen", flush=True)

    t0 = time.perf_counter()
    exakt = []
    for name, zone, w in zonen:
        t = time.perf_counter()
        common = BRepAlgoAPI_Common(koerper, zone)
        form = common.Shape()
        v = _volumen(form)
        rechnung = np.pi * (w["aussen_radius_mm"] ** 2 - w["innen_radius_mm"] ** 2) * w["laenge_mm"]
        print(
            f"  {name}: Common {time.perf_counter() - t:.2f} s, Volumen {v:.3f} mm^3 "
            f"(Hohlzylinder ganz: {rechnung:.3f})",
            flush=True,
        )
        exakt.append((name, form, zone))
    print(f"Schritt 1 gesamt {time.perf_counter() - t0:.2f} s", flush=True)

    t0 = time.perf_counter()
    netze = []
    for name, form, _zone in exakt:
        n = _facettiere(form, args.tol)
        print(
            f"  {name}: {len(n.faces)} Dreiecke, dicht {n.is_watertight}, Volumen {n.volume:.3f}",
            flush=True,
        )
        netze.append(system.netz_hin(n))
    print(
        f"Schritt 2 (Facettieren, tol {args.tol} mm) {time.perf_counter() - t0:.2f} s", flush=True
    )

    opt = trimesh.load(str(args.netz), force="mesh")
    print(
        f"optimiertes Netz: {len(opt.faces)} Dreiecke, dicht {opt.is_watertight}, "
        f"V {opt.volume:.1f}"
    )

    # Option A: eingerueckte Zone abziehen, exakten Koerper dazu.
    t0 = time.perf_counter()
    ergebnis = opt
    for (name, _f, _zone), exakt_netz, (_n, _z, w) in zip(exakt, netze, zonen, strict=True):
        wand = _zone_eingerueckt(w, args.inset, args.tol, system)
        ergebnis = (
            trimesh.boolean.difference([ergebnis, wand], engine="manifold") if wand else ergebnis
        )
        ergebnis = trimesh.boolean.union([ergebnis, exakt_netz], engine="manifold")
        print(f"  {name}: dicht {ergebnis.is_watertight}, V {ergebnis.volume:.1f}", flush=True)
    print(f"Schritt 3 (Option A) {time.perf_counter() - t0:.2f} s, dicht {ergebnis.is_watertight}")

    cad = system.netz_hin(_facettiere(koerper, args.tol))
    ergebnis = trimesh.boolean.intersection([ergebnis, cad], engine="manifold")
    print(f"A nach Schnitt mit CAD: dicht {ergebnis.is_watertight}, V {ergebnis.volume:.1f}")
    heute = setze_cad_wieder_ein(opt, cad, _voxelzonen(aufbau))
    print(f"heute (Voxelzonen): dicht {heute.is_watertight}, V {heute.volume:.1f}")
    for (name, _f, _z), zn in zip(exakt, netze, strict=True):
        for bez, m in (("A", ergebnis), ("heute", heute)):
            innen = trimesh.boolean.intersection([m, zn], engine="manifold").volume
            print(f"  Zone {name}: {bez} fuellt {100 * innen / zn.volume:.2f} % der exakten Zone")
    for name, a_, b_ in (("A ohne heute", ergebnis, heute), ("heute ohne A", heute, ergebnis)):
        d = trimesh.boolean.difference([a_, b_], engine="manifold")
        print(f"  {name}: V {d.volume:.2f} mm^3, Teile {len(d.split(only_watertight=False))}")
    if args.ausgabe:
        args.ausgabe.mkdir(parents=True, exist_ok=True)
        ergebnis.export(str(args.ausgabe / "optionA.stl"))
        heute.export(str(args.ausgabe / "heute.stl"))
    return 0


def _zone_eingerueckt(w: dict, inset_mm: float, tol_mm: float, system):
    """Die Zone als Netz, innen und aussen um `inset_mm` verkleinert (Dicke schrumpft)."""
    form = _hohlzylinder(
        w["mittelpunkt_mm"],
        w["achse"],
        w["innen_radius_mm"] + inset_mm,
        w["aussen_radius_mm"] - inset_mm,
        w["laenge_mm"] - 2 * inset_mm,
    )
    return system.netz_hin(_facettiere(form, tol_mm))


def _voxelzonen(aufbau):
    from strukturoptimierer.postprocess.fertigstellen import zonennetz

    a = aufbau.aufgabe
    return zonennetz(a, np.ones(a.gitter.nel))


if __name__ == "__main__":
    raise SystemExit(main())
