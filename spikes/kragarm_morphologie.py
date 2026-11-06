"""Erzeugt den zweiten, synthetischen Prüfkörper für den Morphologie-Spike.

Quader 60 x 20 x 30 mm bei 1 mm Voxelkante. Die äußeren 3 mm an beiden
Stirlingseiten sind geschützt, damit Lager und Last die Optimierung überstehen.
"""

from __future__ import annotations

import argparse
from pathlib import Path


def schreibe_kragarm(ordner: Path) -> Path:
    from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

    ordner.mkdir(parents=True, exist_ok=True)
    step = ordner / "bauteil.step"
    yaml = ordner / "konfig.yaml"
    if step.exists() or yaml.exists():
        raise FileExistsError(f"Im Ordner '{ordner}' liegt bereits ein Prüfkörper.")

    schreiber = STEPControl_Writer()
    schreiber.Transfer(BRepPrimAPI_MakeBox(60.0, 20.0, 30.0).Shape(), STEPControl_AsIs)
    if schreiber.Write(str(step)) != IFSelect_RetDone:
        raise RuntimeError(f"OpenCASCADE konnte '{step}' nicht schreiben.")

    yaml.write_text(
        """version: 1
bauraum:
  datei: bauteil.step
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45
  bruecken_laenge_mm: 10
  min_durchmesser_xy_mm: 3.0
  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
  richtung_wahl: flach
material: bambu_abs
voxelgroesse_mm: 1.0
ziel:
  gewichtsreduktion: {prozent: 50}
lager:
  - name: einspannung
    auswahl:
      ebene: {punkt_mm: [0, 10, 15], normale: [-1, 0, 0]}
kraefte:
  - name: endlast
    lastfall: 1
    auswahl:
      ebene: {punkt_mm: [60, 10, 15], normale: [1, 0, 0]}
    kraft_N: [0, 0, -100]
    moment_Nmm: [0, 0, 0]
geschuetzt:
  - name: lagerzone
    auswahl:
      quader: {unten_mm: [0, 0, 0], oben_mm: [3, 20, 30]}
  - name: lastzone
    auswahl:
      quader: {unten_mm: [57, 0, 0], oben_mm: [60, 20, 30]}
experte: {}
""",
        encoding="utf-8",
    )
    return yaml


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--ausgabe", type=Path, required=True)
    args = parser.parse_args()
    print(schreibe_kragarm(args.ausgabe))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
