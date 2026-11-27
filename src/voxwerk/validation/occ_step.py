# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""STEP-Einlesen mit OCP, einschließlich der CAD-Flächen.

**OCP ist seit dem 01.11.2026 der einzige STEP-Leser.** Das PyPI-Paket
`cadquery-ocp-novtk` bringt die Python-Bindungen an OpenCASCADE (OCCT) mit:
der Wrapper unter Apache-2.0, OCCT selbst unter LGPL-2.1 mit Ausnahme --
verkäuflich, siehe docs/stueckliste.md. Vorher gab es zwei Wege: pythonocc-core,
wenn es installiert war, sonst Gmsh als eigenes Programm. Gmsh steht unter
GPL-2+ und sperrte den Verkauf; beide Wege sind entfallen, ohne Rückfall.

Datei- und Funktionsname (`occ_step`, `lies_occ_step`) sind geblieben, damit
die Importe stabil bleiben: "OCC" steht hier für OpenCASCADE, nicht für das
Paket pythonocc.

**Die Dreiecke kommen unmittelbar aus der Triangulation** jeder Fläche
(`BRep_Tool.Triangulation`), nicht über eine STL-Datei je Fläche wie bis
zum 01.11.2026. Gemessen am Testteil derselbe Satz Dreiecke je Fläche und
derselbe Volumenbeitrag je Fläche, also dieselbe Umlaufrichtung
(tests/test_occ_step.py, `TestDieTriangulationGleichtDemStlWeg`); dazu ohne
Hilfsdateien und schneller: 42 gegen 17 ms für das ganze Einlesen des
Testteils (01.11.2026, Umgebung `so`, bestes von drei Läufen). Eine frühere
Schätzung "60-mal" aus dem Prüfauftrag hielt der Nachmessung nicht stand.
Anders als die STL hat jede Fläche eigene Knoten; `_lade_step` führt sie
zusammen.

**Was `netzfeinheit_mm` hier heißt:** der lineare Sehnenfehler von
`BRepMesh_IncrementalMesh`, dazu ein fester Winkelfehler von 0,5 rad. Bei Gmsh
war es die Kantenlänge. Ebene Flächen bleiben deshalb grob (ein Quader hat
12 Dreiecke), Rundungen werden nach Abweichung verfeinert.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

OCP_FEHLT = (
    "Zum Einlesen von STEP wird cadquery-ocp-novtk gebraucht "
    "(pip install cadquery-ocp-novtk). Es ist Teil der Gruppe 'export'; "
    'mit pip install -e ".[export]" kommt es mit.'
)

# Winkelfehler der Vernetzung in Radiant. Unverändert aus dem pythonocc-Pfad
# übernommen; die Volumenfehler in tests/test_occ_step.py sind damit gemessen.
WINKELFEHLER_RAD = 0.5


def _dreiecke_der_flaeche(flaeche: object) -> tuple[np.ndarray, np.ndarray]:
    """Knoten und Dreiecke einer schon vernetzten Fläche, im Raum des Bauteils.

    Die Umlaufrichtung folgt der Orientierung der Fläche im Körper: Bei
    `TopAbs_REVERSED` werden zwei Ecken getauscht -- so macht es auch der
    STL-Writer von OpenCASCADE. Ohne Triangulation gibt es leere Felder.
    """
    from OCP.BRep import BRep_Tool
    from OCP.TopAbs import TopAbs_REVERSED
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS

    ort = TopLoc_Location()
    netz = BRep_Tool.Triangulation_s(TopoDS.Face(flaeche), ort)
    if netz is None or netz.NbTriangles() == 0:
        return np.empty((0, 3), dtype=np.float64), np.empty((0, 3), dtype=np.int64)

    knoten = (netz.Node(i) for i in range(1, netz.NbNodes() + 1))
    punkte = np.array([(p.X(), p.Y(), p.Z()) for p in knoten], dtype=np.float64)
    if not ort.IsIdentity():
        # 3 x 4: Drehung samt Maßstab links, Verschiebung rechts.
        trsf = ort.Transformation()
        matrix = np.array([[trsf.Value(z, s) for s in range(1, 5)] for z in range(1, 4)])
        punkte = punkte @ matrix[:, :3].T + matrix[:, 3]

    dreiecke = (
        np.array([netz.Triangle(i).Get() for i in range(1, netz.NbTriangles() + 1)], dtype=np.int64)
        - 1
    )
    if flaeche.Orientation() == TopAbs_REVERSED:  # type: ignore[attr-defined]
        dreiecke = dreiecke[:, [0, 2, 1]]
    return punkte, dreiecke


def lies_occ_step(
    pfad: Path, netzfeinheit_mm: float | None
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float]:
    """Wie `lies_occ_step_mit_arten`, ohne die Flächenarten."""
    return lies_occ_step_mit_arten(pfad, netzfeinheit_mm)[:5]


def _flaechenart(flaeche: object) -> str:
    """Die Art einer CAD-Fläche: ebene, zylinder, kegel, kugel, torus oder freiform."""
    from OCP.BRepAdaptor import BRepAdaptor_Surface
    from OCP.GeomAbs import (
        GeomAbs_Cone,
        GeomAbs_Cylinder,
        GeomAbs_Plane,
        GeomAbs_Sphere,
        GeomAbs_Torus,
    )
    from OCP.TopoDS import TopoDS

    art = BRepAdaptor_Surface(TopoDS.Face(flaeche)).GetType()
    return {
        GeomAbs_Plane: "ebene",
        GeomAbs_Cylinder: "zylinder",
        GeomAbs_Cone: "kegel",
        GeomAbs_Sphere: "kugel",
        GeomAbs_Torus: "torus",
    }.get(art, "freiform")


def lies_occ_step_mit_arten(
    pfad: Path, netzfeinheit_mm: float | None
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float, np.ndarray]:
    """Liest STEP mit OCP und vernetzt jede CAD-Fläche einzeln.

    Args:
        pfad: Die STEP-Datei. OpenCASCADE rechnet beim Einlesen auf mm um.
        netzfeinheit_mm: Linearer Sehnenfehler der Vernetzung. Ohne Angabe ein
            Fünfzigstel der Raumdiagonale.

    Returns:
        Punkte (n, 3), Dreiecke (m, 3), je Dreieck die Nummer seiner CAD-Fläche
        (lückenlos ab 0, in der Reihenfolge der Flächen im Körper), das exakte
        Volumen aus dem CAD-Kern in mm³, die Raumdiagonale in mm und je
        Flächennummer die Art der Fläche (`_flaechenart`).

    Raises:
        RuntimeError: wenn OCP (cadquery-ocp-novtk) fehlt.
        ValueError: wenn die Datei nicht lesbar ist oder keine Dreiecke ergibt.
    """
    try:
        from OCP.Bnd import Bnd_Box
        from OCP.BRepBndLib import BRepBndLib
        from OCP.BRepGProp import BRepGProp
        from OCP.BRepMesh import BRepMesh_IncrementalMesh
        from OCP.GProp import GProp_GProps
        from OCP.IFSelect import IFSelect_RetDone
        from OCP.STEPControl import STEPControl_Reader
        from OCP.TopAbs import TopAbs_FACE
        from OCP.TopExp import TopExp_Explorer
    except ImportError as fehler:
        raise RuntimeError(OCP_FEHLT) from fehler

    leser = STEPControl_Reader()
    status = leser.ReadFile(str(pfad))
    if status != IFSelect_RetDone:
        raise ValueError(f"OCP kann '{pfad.name}' nicht lesen (Status {status}).")
    leser.TransferRoots()
    form = leser.OneShape()

    eigenschaften = GProp_GProps()
    BRepGProp.VolumeProperties_s(form, eigenschaften)
    quader = Bnd_Box()
    BRepBndLib.Add_s(form, quader)
    unten, oben = quader.CornerMin(), quader.CornerMax()
    diagonale = float(
        np.linalg.norm(np.array([oben.X() - unten.X(), oben.Y() - unten.Y(), oben.Z() - unten.Z()]))
    )
    if netzfeinheit_mm is None:
        netzfeinheit_mm = diagonale / 50.0

    punkte: list[np.ndarray] = []
    dreiecke: list[np.ndarray] = []
    nummern: list[np.ndarray] = []
    arten: list[str] = []
    versatz = 0
    nummer = 0
    explorer = TopExp_Explorer(form, TopAbs_FACE)
    while explorer.More():
        flaeche = explorer.Current()
        # Vor allem anderen weiter: Eine Fläche ohne Dreiecke springt per
        # `continue` aus dem Rumpf und darf den Explorer nicht festhalten.
        explorer.Next()
        BRepMesh_IncrementalMesh(flaeche, netzfeinheit_mm, False, WINKELFEHLER_RAD, False)
        teil_punkte, teil_dreiecke = _dreiecke_der_flaeche(flaeche)
        if len(teil_dreiecke) == 0:
            continue
        punkte.append(teil_punkte)
        dreiecke.append(teil_dreiecke + versatz)
        nummern.append(np.full(len(teil_dreiecke), nummer, dtype=np.int64))
        arten.append(_flaechenart(flaeche))
        versatz += len(teil_punkte)
        nummer += 1

    if not dreiecke:
        raise ValueError(f"Die Vernetzung von '{pfad.name}' ergab keine Dreiecke.")
    return (
        np.vstack(punkte),
        np.vstack(dreiecke),
        np.concatenate(nummern),
        float(eigenschaften.Mass()),
        diagonale,
        np.asarray(arten),
    )
