"""Das fertige Netz für den Nachweis vergröbern.

**Der Befund.** Beim 1-mm-Lauf am Bauteil aus `examples` scheiterte der
unabhängige Nachweis mit "netz.msh enthält keine Tetraeder". Gmsh meldete:

    Found two nearly self-intersecting facets (dihedral angle 4.99e-4)
    Error: Invalid boundary mesh (overlapping facets) on surface 1

Das STL war in Ordnung: wasserdicht, mannigfaltig, ein Körper, positives
Volumen. Aber `vernetze_tetraeder` übernimmt die Oberfläche **unverändert als
Haut**, und bei 243.626 Dreiecken von 0,64 mm Kantenlänge ist ein
Dreieckspaar, das fast aufeinanderliegt, kaum zu vermeiden.

Zwei andere Wege wurden erprobt und verworfen:

- Die Toleranz lockern (`Mesh.AngleToleranceFacetOverlap`) verschob das
  Problem: Gmsh brauchte danach über 25 Minuten.
- Die Oberfläche in Gmsh neu vernetzen (`ClassifySurfaces`) scheiterte an
  Sliver-Dreiecken (kleinster Gütewert 1e-11, "Wrong topology of boundary
  mesh for parametrization").

Die Haut gibt außerdem vor, wie fein das Tetraedernetz wirklich wird: Die
Elementgröße gilt nur im Inneren. Ein Netz von 0,64 mm an der Oberfläche
ergibt Millionen Tetraeder. Damit war die Entkopplung des Nachweisnetzes von
der Voxelkante (`NACHWEIS_MINDESTKANTE_MM`) nur die halbe Behebung.

**Die Lösung** ist, die Haut vor dem Füllen auf die Größe zu bringen, die der
Nachweis ohnehin hat: quadrische Vergröberung mit VTK, Volumenerhaltung an.
Gemessen am 1-mm-Entwurf:

| Dreiecke | wasserdicht | Volumen | Gmsh |
|---|---|---|---|
| 243.626 | ja | 140.082,2 | scheitert |
| 24.362 | ja | 140.067,1 (-0,011 %) | 101.455 Tetraeder, 8 s |
| 12.180 | ja | 140.077,9 (-0,003 %) | 74.877 Tetraeder, 6 s |

**Die Zielzahl** folgt aus der Fläche und der Nachweiskante: Ein Dreieck der
Kantenlänge L hat die Fläche (wurzel(3)/4) L^2. Für den 1-mm-Entwurf bei
L = 2 mm sind das 24.867. Der 3-mm-Entwurf liegt mit 23.646 darunter und
bleibt unberührt -- sein Nachweis verhält sich wie bisher.

**Das Original wird nie angefasst.** Vergröbert wird eine Kopie in einem
Arbeitsordner; das `ergebnis.stl` des Nutzers bleibt, wie es ist. Die
Vergröberung ändert die Geometrie, auf der nachgewiesen wird, um den hier
ausgewiesenen Betrag -- das steht im Ergebnis des Nachweises, damit es nicht
unbemerkt bleibt.

**Seit dem 01.11.2026 vernetzt fTetWild, nicht mehr Gmsh** -- und fTetWild
übernimmt die Haut nicht, sondern vernetzt sie neu. Gemessen am selben
1-mm-Entwurf, Kante 2 mm, PARDISO (je ein Nachweis):

| | Haut | fTetWild | Tetraeder | c (N*mm) | Auslastung | gesamt |
|---|---|---|---|---|---|---|
| mit (3 Läufe) | 24.866 | 127-132 s | 189.657-192.807 | 9,035-9,050 | 0,0552-0,0557 | 621-651 s |
| ohne (1 Lauf) | 243.626 | 133 s | 194.806 | 9,032 | 0,0562 | 612 s |

Die Vergröberung selbst kostet 27 bis 29 s. Ohne sie scheitert fTetWild nicht,
braucht nicht länger, und das Ergebnis liegt in der Streuung der Läufe (c) bzw.
knapp darüber (Auslastung +1,1 % gegen 0,9 % Spanne). Für fTetWild ist sie an
diesem Bauteil also **nicht nötig**; sie bleibt bis zur Entscheidung im Ablauf.
Gemessen ist das an einem Bauteil mit einem Lauf ohne Vergröberung.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

ZIELZAHL_TOLERANZ = 1.5
"""Ab dem Wievielfachen der Zielzahl vergröbert wird.

Ein Netz, das nur wenig feiner ist als nötig, bleibt unberührt: Vergröbern
ändert die Geometrie, und ein kleiner Überschuss rechtfertigt das nicht. Der
3-mm-Entwurf liegt bei 0,94 der Zielzahl und der 1-mm-Entwurf bei 9,8.
"""

VOLUMENGRENZE = 0.01
"""Wie weit das Volumen durch die Vergröberung abweichen darf (relativ).

Gemessen sind 0,011 Prozent. Ein Prozent ist die Schranke, ab der die
Geometrie, auf der nachgewiesen wird, nicht mehr die des Bauteils wäre.
"""

_FLAECHE_DREIECK = math.sqrt(3.0) / 4.0


def zieldreiecke(flaeche_mm2: float, kante_mm: float) -> int:
    """Wie viele Dreiecke die Oberfläche bei der gegebenen Kantenlänge hätte.

    Ein gleichseitiges Dreieck der Kantenlänge L hat die Fläche
    (wurzel(3)/4) L^2.

    Raises:
        ValueError: bei unbrauchbarer Fläche oder Kante.
    """
    if not math.isfinite(flaeche_mm2) or flaeche_mm2 <= 0.0:
        raise ValueError(
            f"Die Fläche muss positiv und endlich sein, angegeben ist {flaeche_mm2} mm^2."
        )
    if not math.isfinite(kante_mm) or kante_mm <= 0.0:
        raise ValueError(f"Die Kante muss positiv und endlich sein, angegeben ist {kante_mm} mm.")
    return max(1, round(flaeche_mm2 / (_FLAECHE_DREIECK * kante_mm * kante_mm)))


@dataclass(frozen=True)
class VergroebertesNetz:
    """Das Netz, mit dem der Nachweis vernetzt, und was dafür geändert wurde."""

    pfad: Path
    vergroebert: bool
    dreiecke_vorher: int
    dreiecke_nachher: int
    volumen_vorher: float
    volumen_nachher: float

    @property
    def volumenabweichung(self) -> float:
        """Relativ, positiv heißt: mehr Volumen als vorher."""
        return (self.volumen_nachher - self.volumen_vorher) / self.volumen_vorher

    def als_text(self) -> str:
        if not self.vergroebert:
            return f"Netz für den Nachweis unverändert: {self.dreiecke_vorher} Dreiecke."
        return (
            f"Netz für den Nachweis vergröbert: {self.dreiecke_vorher} auf "
            f"{self.dreiecke_nachher} Dreiecke, Volumen {self.volumenabweichung * 100:+.3f} %."
        )


def _lade(stl: Path):
    import trimesh

    netz = trimesh.load(str(stl), force="mesh")
    netz.merge_vertices()
    return netz


def vergroebere_fuer_nachweis(
    stl: Path | str, ziel: Path | str, kante_mm: float
) -> VergroebertesNetz:
    """Bringt die Oberfläche auf die Größe, die der Nachweis braucht.

    Args:
        stl: Das fertige Netz. Wird **nie verändert**.
        ziel: Wohin die vergröberte Kopie geschrieben wird, falls nötig.
        kante_mm: Die Tetraederkante des Nachweises.

    Returns:
        Bei einem Netz, das nicht mehr als `ZIELZAHL_TOLERANZ` mal so viele
        Dreiecke hat wie nötig, das Original unverändert (`pfad` ist dann
        `stl`). Sonst die vergröberte Kopie.

    Raises:
        FileNotFoundError: wenn die Datei fehlt.
        ValueError: wenn das Netz nicht wasserdicht ist -- ein Nachweis an einem
            offenen Netz wäre keiner.
        RuntimeError: wenn die Vergröberung das Netz öffnet oder das Volumen
            um mehr als `VOLUMENGRENZE` ändert.
    """
    quelle = Path(stl)
    if not quelle.is_file():
        raise FileNotFoundError(f"Die Datei '{quelle}' ist nicht vorhanden.")

    netz = _lade(quelle)
    if not netz.is_watertight:
        raise ValueError(
            f"Das Netz '{quelle.name}' ist nicht wasserdicht. Ein Tetraedernetz lässt sich "
            "nur in eine geschlossene Oberfläche füllen."
        )

    vorher = len(netz.faces)
    volumen_vorher = float(netz.volume)
    soll = zieldreiecke(float(netz.area), kante_mm)
    if vorher <= ZIELZAHL_TOLERANZ * soll:
        return VergroebertesNetz(quelle, False, vorher, vorher, volumen_vorher, volumen_vorher)

    ziel_pfad = Path(ziel)
    ziel_pfad.parent.mkdir(parents=True, exist_ok=True)
    _vtk_vergroebern(quelle, ziel_pfad, 1.0 - soll / vorher)

    grob = _lade(ziel_pfad)
    if not grob.is_watertight:
        raise RuntimeError(
            "Die Vergröberung hat das Netz geöffnet; ein Nachweis daran wäre keiner. "
            f"Vorher {vorher} Dreiecke, nachher {len(grob.faces)}."
        )
    volumen_nachher = float(grob.volume)
    abweichung = abs(volumen_nachher - volumen_vorher) / volumen_vorher
    if abweichung > VOLUMENGRENZE:
        raise RuntimeError(
            f"Die Vergröberung hat das Volumen um {abweichung * 100:.2f} % verändert "
            f"(erlaubt sind {VOLUMENGRENZE * 100:.0f} %); der Nachweis liefe auf einer anderen "
            "Geometrie als das Bauteil."
        )
    return VergroebertesNetz(
        ziel_pfad, True, vorher, len(grob.faces), volumen_vorher, volumen_nachher
    )


def _vtk_vergroebern(quelle: Path, ziel: Path, reduktion: float) -> None:
    """Quadrische Vergröberung mit VTK, Volumenerhaltung an.

    Direkt über `vtkmodules`, nicht über pyvista: Die Engine soll ohne die
    Oberfläche laufen.
    """
    from vtkmodules.vtkFiltersCore import (
        vtkCleanPolyData,
        vtkQuadricDecimation,
        vtkTriangleFilter,
    )
    from vtkmodules.vtkIOGeometry import vtkSTLReader, vtkSTLWriter

    leser = vtkSTLReader()
    leser.SetFileName(str(quelle))

    # Doppelte Punkte zusammenführen: Ein STL speichert jedes Dreieck einzeln,
    # ohne das wäre das Netz für die Vergröberung lauter lose Dreiecke.
    sauber = vtkCleanPolyData()
    sauber.SetInputConnection(leser.GetOutputPort())

    dreiecke = vtkTriangleFilter()
    dreiecke.SetInputConnection(sauber.GetOutputPort())

    verkleinern = vtkQuadricDecimation()
    verkleinern.SetInputConnection(dreiecke.GetOutputPort())
    verkleinern.SetTargetReduction(reduktion)
    verkleinern.SetVolumePreservation(True)

    schreiber = vtkSTLWriter()
    schreiber.SetInputConnection(verkleinern.GetOutputPort())
    schreiber.SetFileName(str(ziel))
    schreiber.SetFileTypeToBinary()
    schreiber.Write()
