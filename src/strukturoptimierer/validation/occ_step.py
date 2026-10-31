"""Optionaler STEP-Import mit pythonocc, einschliesslich CAD-Flaechen."""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np


def lies_occ_step(
    pfad: Path, netzfeinheit_mm: float | None
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float, float]:
    """Liest STEP mit pythonocc und vernetzt jede CAD-Flaeche einzeln."""
    from OCC.Core.Bnd import Bnd_Box
    from OCC.Core.BRepBndLib import brepbndlib_Add
    from OCC.Core.BRepGProp import brepgprop_VolumeProperties
    from OCC.Core.BRepMesh import BRepMesh_IncrementalMesh
    from OCC.Core.GProp import GProp_GProps
    from OCC.Core.STEPControl import STEPControl_Reader
    from OCC.Core.StlAPI import StlAPI_Writer
    from OCC.Core.TopAbs import TopAbs_FACE
    from OCC.Core.TopExp import TopExp_Explorer

    reader = STEPControl_Reader()
    status = reader.ReadFile(str(pfad))
    if status != 1:
        raise ValueError(f"pythonocc kann '{pfad.name}' nicht lesen (Status {status}).")
    reader.TransferRoots()
    shape = reader.OneShape()
    props = GProp_GProps()
    brepgprop_VolumeProperties(shape, props)
    box = Bnd_Box()
    brepbndlib_Add(shape, box)
    xmin, ymin, zmin, xmax, ymax, zmax = box.Get()
    diagonale = float(np.linalg.norm(np.array([xmax - xmin, ymax - ymin, zmax - zmin])))
    if netzfeinheit_mm is None:
        netzfeinheit_mm = diagonale / 50.0

    punkte: list[np.ndarray] = []
    dreiecke: list[np.ndarray] = []
    flaechennummer: list[int] = []
    nummer = 0
    with tempfile.TemporaryDirectory(prefix="so_occ_step_") as ordner:
        explorer = TopExp_Explorer(shape, TopAbs_FACE)
        while explorer.More():
            nummer += 1
            face = explorer.Current()
            # Vor allem anderen weiter: Eine Fläche ohne Dreiecke springt per
            # `continue` aus dem Rumpf und darf den Explorer nicht festhalten.
            explorer.Next()
            BRepMesh_IncrementalMesh(face, netzfeinheit_mm, False, 0.5, False)
            datei = Path(ordner) / f"flaeche_{nummer}.stl"
            writer = StlAPI_Writer()
            writer.ASCIIMode = False
            if not writer.Write(face, str(datei)):
                raise ValueError(
                    f"pythonocc konnte Fläche {nummer} von '{pfad.name}' nicht vernetzen."
                )
            import trimesh

            teil = trimesh.load_mesh(datei, process=False)
            if len(teil.faces) == 0:
                continue
            versatz = len(punkte)
            punkte.extend(teil.vertices)
            dreiecke.extend(teil.faces + versatz)
            flaechennummer.extend([nummer] * len(teil.faces))

    if not dreiecke:
        raise ValueError(f"Die Vernetzung von '{pfad.name}' ergab keine Dreiecke.")
    return (
        np.asarray(punkte, dtype=np.float64),
        np.asarray(dreiecke, dtype=np.int64),
        np.asarray(flaechennummer, dtype=np.int64),
        float(props.Mass()),
        diagonale,
    )
