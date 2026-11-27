# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""STEP-Export eines fertigen Ergebnisses: exakte Zonen und exakte Außenflächen.

Der Export läuft **auf Wunsch**, nicht in jedem Lauf (Nutzer, 08.11.2026):
Er dauert etwa eine Minute bei 24.000 Dreiecken und schreibt eine große Datei
(55 MB bei 24.000 Dreiecken, gemessen). Er braucht aus dem Ergebnisordner nur
`ergebnis_optimiert.stl` (das optimierte Netz vor dem CAD-Einsetzen) und
`export_info.json`; die Bauteildatei liest er wieder aus dem Pfad dort.
Der Weg steht in `postprocess/cad_koerper.py`.

Der **STL-Export** ist davon getrennt: `ergebnis.stl` ist schon ein Netz aus
allen Teilen, zu **einem** Körper vereinigt.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import numpy as np

from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem
from voxwerk.report import ERGEBNIS_OPTIMIERT_STL, EXPORT_INFO_JSON

STEP_STANDARDNAME = "ergebnis.step"

AUFLOESUNG_STANDARD_MM = 0.05
"""Größte Abweichung der Netzvereinfachung vor dem Export, wenn der Nutzer nichts wählt.

Gemessen am 0,8-mm-Ergebnis: 0,036 mm (99 % der Fläche) und 0,079 mm (schlimmster Punkt)
bei 90 % weniger Dreiecken (`postprocess/vereinfachen.py`); unter der Fertigungsgenauigkeit
von FDM. 0 heißt volle Auflösung."""


def exportiere_ergebnis_step(
    ergebnisordner: str | Path,
    ziel: str | Path | None = None,
    melde: Callable[[str], None] = print,
    aufloesung_mm: float = AUFLOESUNG_STANDARD_MM,
    ebenen: bool = True,
) -> Path:
    """Schreibt das Ergebnis eines Laufs als STEP-Datei.

    Args:
        ergebnisordner: Der Ordner eines abgeschlossenen Laufs.
        ziel: Die STEP-Datei; ohne Angabe `ergebnis.step` im Ergebnisordner.
        melde: Für Zwischenstände.
        aufloesung_mm: Größte Abweichung der Netzvereinfachung in mm; 0 = volle
            Auflösung (langsamer, größere Datei).
        ebenen: Dreiecke in einer Ebene werden je **eine** CAD-Fläche (Voreinstellung).

    Returns:
        Der Pfad der geschriebenen Datei.

    Raises:
        FileNotFoundError: wenn der Ordner kein Ergebnis mit dem optimierten Netz hat
            oder die Bauteildatei nicht mehr da ist.
        ValueError: wenn kein gültiger Körper entsteht.
        RuntimeError: wenn OpenCASCADE fehlt.
    """
    import trimesh

    from voxwerk.postprocess.cad_koerper import (
        EXAKTE_ARTEN,
        exportiere_step,
        lies_step_koerper,
        zonenform,
    )

    ordner = Path(ergebnisordner)
    netzdatei = ordner / ERGEBNIS_OPTIMIERT_STL
    infodatei = ordner / EXPORT_INFO_JSON
    for datei, was in (
        (netzdatei, "das optimierte Netz"),
        (infodatei, "die Angaben zum Export"),
    ):
        if not datei.is_file():
            raise FileNotFoundError(
                f"Im Ordner '{ordner}' fehlt {was} ('{datei.name}'). Der STEP-Export braucht "
                "ein Ergebnis eines Laufs mit CAD-Einsetzen (STEP-Bauteil); ältere Ergebnisse "
                "haben die Datei nicht und lassen sich nur neu rechnen."
            )
    info = json.loads(infodatei.read_text(encoding="utf-8"))
    bauraum = Path(info["bauraum"])
    if not bauraum.is_file():
        raise FileNotFoundError(f"Die Bauteildatei '{bauraum}' gibt es nicht mehr.")
    if bauraum.suffix.lower() not in (".step", ".stp"):
        raise ValueError(
            f"Das Bauteil '{bauraum.name}' ist kein STEP. Der STEP-Export braucht den exakten "
            "Körper aus einer STEP-Datei."
        )

    system = Druckkoordinatensystem(
        np.asarray(info["drehmatrix"], dtype=np.float64),
        np.asarray(info["bettpunkt_cad_mm"], dtype=np.float64),
        info.get("lage", ""),
    )
    formen = [
        zonenform(g["name"], g["art"], g["werte"])
        for g in info["geschuetzt"]
        if g["art"] in EXAKTE_ARTEN  # eine Flächenschale bleibt beim Netz (kein exakter Körper)
    ]
    datei = Path(ziel) if ziel is not None else ordner / STEP_STANDARDNAME

    melde(f"STEP-Export nach '{datei}' ...")
    netz = trimesh.load(str(netzdatei), force="mesh")
    cad = lies_step_koerper(bauraum)
    kennzahlen = exportiere_step(
        netz, cad, formen, system, datei, melde, aufloesung_mm=aufloesung_mm, ebenen=ebenen
    )
    melde(
        f"  fertig in {kennzahlen['sekunden']:.0f} s: {kennzahlen['flaechen']:.0f} Flächen, "
        f"{kennzahlen['groesse_mb']:.1f} MB, Volumen {kennzahlen['volumen_mm3']:.1f} mm^3"
    )
    return datei
