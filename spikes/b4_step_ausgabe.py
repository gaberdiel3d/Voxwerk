"""B4-Machbarkeit: STEP-Ausgabe mit facettiertem Körper und exakten CAD-Körpern.

Fragen (docs/archiv/vorschlag_cad_offsetkoerper.md, Baustein B4):

1. Wie lange dauert es, aus einem Dreiecksnetz (optimierter Körper) einen
   facettierten B-Rep-Körper in OpenCASCADE zu bauen, und ist er gültig?
2. Lässt sich dieser Körper mit den exakten Zonenkörpern vereinigen (Fuse) und
   mit dem exakten STEP-Körper schneiden (Common), und wie lange dauert das?
3. Was schreibt STEP (Dateigröße, Wiederlesen, Anzahl Flächen)?

Aufruf (PowerShell):
    python spikes\\b4_step_ausgabe.py --netz <stl> --step "examples\\Test 1.step" `
        --konfig examples\\test1_kragarm.yaml --ausgabe <ordner> [--schritt 1|2|3|alle]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np


def facettierter_koerper(knoten: np.ndarray, dreiecke: np.ndarray, toleranz_mm: float = 1e-4):
    """Ein Körper aus lauter ebenen Dreiecksflächen (vernäht)."""
    from OCP.BRep import BRep_Builder
    from OCP.BRepBuilderAPI import (
        BRepBuilderAPI_MakeFace,
        BRepBuilderAPI_MakePolygon,
        BRepBuilderAPI_Sewing,
    )
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.gp import gp_Pnt
    from OCP.ShapeFix import ShapeFix_Shape
    from OCP.TopAbs import TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopoDS import TopoDS, TopoDS_Compound, TopoDS_Solid

    t0 = time.perf_counter()
    punkte = [gp_Pnt(float(x), float(y), float(z)) for x, y, z in knoten]
    baustein = BRep_Builder()
    huelle = TopoDS_Compound()
    baustein.MakeCompound(huelle)
    entartet = 0
    for a, b, c in dreiecke:
        poly = BRepBuilderAPI_MakePolygon(punkte[a], punkte[b], punkte[c], True)
        if not poly.IsDone():
            entartet += 1
            continue
        flaeche = BRepBuilderAPI_MakeFace(poly.Wire(), True)
        if flaeche.IsDone():
            baustein.Add(huelle, flaeche.Face())
        else:
            entartet += 1
    t_flaechen = time.perf_counter() - t0

    t0 = time.perf_counter()
    naht = BRepBuilderAPI_Sewing(toleranz_mm)
    naht.Add(huelle)
    naht.Perform()
    genaeht = naht.SewedShape()
    t_naht = time.perf_counter() - t0

    # Ein Koerper kann mehrere Schalen haben: die aeussere und die Hohlraeume.
    solid = TopoDS_Solid()
    baustein.MakeSolid(solid)
    explorer = TopExp_Explorer(genaeht, TopAbs_SHELL)
    schalen = 0
    while explorer.More():
        baustein.Add(solid, TopoDS.Shell(explorer.Current()))
        explorer.Next()
        schalen += 1
    if schalen == 0:
        raise RuntimeError("Vernähen ergab keine Schale.")
    roh = solid
    t0 = time.perf_counter()
    gueltig_roh = BRepCheck_Analyzer(roh).IsValid()
    # Duenne Dreiecke machen einzelne Flaechen ungueltig; ShapeFix repariert das.
    reparatur = ShapeFix_Shape(roh)
    reparatur.Perform()
    fertig = reparatur.Shape()
    return fertig, {
        "entartet": entartet,
        "flaechen_s": t_flaechen,
        "naht_s": t_naht,
        "gueltig_roh": gueltig_roh,
        "gueltig_repariert": BRepCheck_Analyzer(fertig).IsValid(),
        "fix_s": time.perf_counter() - t0,
        "schalen": schalen,
    }


def pruefe(form, name: str) -> float:
    from OCP.BRepCheck import BRepCheck_Analyzer
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps

    t0 = time.perf_counter()
    gueltig = BRepCheck_Analyzer(form).IsValid()
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(form, g)
    print(
        f"  {name}: gültig {gueltig}, Volumen {g.Mass():.2f} mm^3 "
        f"({time.perf_counter() - t0:.1f} s)"
    )
    return float(g.Mass())


def anzahl_flaechen(form) -> int:
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer

    n = 0
    e = TopExp_Explorer(form, TopAbs_FACE)
    while e.More():
        n += 1
        e.Next()
    return n


def schreibe_step(formen: list, pfad: Path) -> None:
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

    schreiber = STEPControl_Writer()
    for f in formen:
        schreiber.Transfer(f, STEPControl_AsIs)
    status = schreiber.Write(str(pfad))
    assert status == IFSelect_RetDone, status


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--netz", type=Path, required=True)
    p.add_argument("--step", type=Path, required=True)
    p.add_argument("--konfig", type=Path, required=True)
    p.add_argument("--ausgabe", type=Path, required=True)
    p.add_argument("--max-dreiecke", type=int, default=0, help="0 = alle")
    args = p.parse_args()
    args.ausgabe.mkdir(parents=True, exist_ok=True)

    import trimesh
    from b2_offsetkoerper import _hohlzylinder  # noqa: PLC0415
    from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Fuse
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    konf = lies_konfiguration(args.konfig)
    system = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).system

    netz = trimesh.load(str(args.netz), force="mesh")
    # Das Netz liegt im Druckkoordinatensystem; STEP gehoert ins CAD-System.
    cad_knoten = system.punkt_zurueck(np.asarray(netz.vertices))
    dreiecke = np.asarray(netz.faces)
    if args.max_dreiecke:
        dreiecke = dreiecke[: args.max_dreiecke]
    print(f"Netz: {len(netz.vertices)} Knoten, {len(dreiecke)} Dreiecke")

    print("Schritt 1: facettierter Körper")
    t0 = time.perf_counter()
    koerper, zeiten = facettierter_koerper(cad_knoten, dreiecke)
    print(
        f"  Flächen {zeiten['flaechen_s']:.1f} s, Vernähen {zeiten['naht_s']:.1f} s, "
        f"gültig roh {zeiten['gueltig_roh']}, repariert {zeiten['gueltig_repariert']} "
        f"({zeiten['fix_s']:.1f} s), Schalen {zeiten['schalen']}, "
        f"entartet {zeiten['entartet']}, gesamt {time.perf_counter() - t0:.1f} s; "
        f"{anzahl_flaechen(koerper)} Flächen"
    )
    v_facettiert = pruefe(koerper, "facettierter Körper")
    schreibe_step([koerper], args.ausgabe / "nur_facettiert.step")
    print(
        f"  STEP nur facettiert: "
        f"{(args.ausgabe / 'nur_facettiert.step').stat().st_size / 1e6:.1f} MB"
    )

    leser = STEPControl_Reader()
    assert leser.ReadFile(str(args.step)) == IFSelect_RetDone
    leser.TransferRoots()
    cad = leser.OneShape()

    zonen = []
    for g in konf.geschuetzt:
        if g.auswahl.art != "hohlzylinder":
            continue
        w = g.auswahl.werte
        zonen.append(
            _hohlzylinder(
                w["mittelpunkt_mm"],
                w["achse"],
                w["innen_radius_mm"],
                w["aussen_radius_mm"],
                w["laenge_mm"],
            )
        )

    print("Schritt 2: Vereinigung mit den exakten Zonenkörpern (Fuse)")
    t0 = time.perf_counter()
    summe = koerper
    for i, zone in enumerate(zonen):
        t = time.perf_counter()
        summe = BRepAlgoAPI_Fuse(summe, zone).Shape()
        print(f"  Zone {i}: Fuse {time.perf_counter() - t:.1f} s")
    print(f"  gesamt {time.perf_counter() - t0:.1f} s, {anzahl_flaechen(summe)} Flächen")
    pruefe(summe, "Körper + exakte Zonen")
    schreibe_step([summe], args.ausgabe / "vereinigt.step")
    print(f"  STEP vereinigt: {(args.ausgabe / 'vereinigt.step').stat().st_size / 1e6:.1f} MB")

    print("Schritt 3: Schnitt mit dem exakten CAD-Körper (Common)")
    t0 = time.perf_counter()
    gemeinsam = BRepAlgoAPI_Common(summe, cad).Shape()
    print(f"  Common {time.perf_counter() - t0:.1f} s, {anzahl_flaechen(gemeinsam)} Flächen")
    v_common = pruefe(gemeinsam, "Körper + Zonen, geschnitten mit CAD")
    schreibe_step([gemeinsam], args.ausgabe / "geschnitten.step")
    print(f"  STEP geschnitten: {(args.ausgabe / 'geschnitten.step').stat().st_size / 1e6:.1f} MB")

    # Gegenprobe: STEP wieder lesen
    leser2 = STEPControl_Reader()
    assert leser2.ReadFile(str(args.ausgabe / "geschnitten.step")) == IFSelect_RetDone
    leser2.TransferRoots()
    pruefe(leser2.OneShape(), "wieder gelesen")
    print(f"Volumen facettiert {v_facettiert:.1f}, nach Common {v_common:.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
