"""Spike D: Vom Dichtefeld zum druckbaren Netz.

Konzept, M0: "Spike D, Netz: Dichtefeld aus einem Beispiel, Isoflaeche per
Marching Cubes, Taubin-Glaettung, Bohrung als Zylinder per Boolean (manifold3d
oder OpenCASCADE) wieder einsetzen. Abnahme: Netz wasserdicht,
Bohrungsdurchmesser stimmt."

Testkoerper
-----------
Quader 40 x 24 x 12 mm mit einer durchgehenden Bohrung von 6 mm Durchmesser.
Voxelkante 1 mm, die Bohrung ist also nur sechs Voxel breit -- genau der Fall,
den das Konzept beschreibt: "Die Voxelisierung verfaelscht Bohrungsdurchmesser;
Bohrungen werden am Ende aus dem CAD wieder eingesetzt."

Das Dichtefeld traegt je Voxel den Anteil seines Volumens, der im Koerper liegt
(ueber 3x3x3 Stuetzstellen genaehert). Ein reines 0/1-Feld waere unrealistisch:
Ein SIMP-Ergebnis hat immer einen Graubereich am Rand, und Marching Cubes lebt
davon, zwischen den Werten zu interpolieren.

Geprueft werden der Reihe nach die Punkte, die das Konzept unter "Typische
Fehler" zur Nachbearbeitung auffuehrt:

- "Netz ohne Polster am Rand: die Flaeche ist nicht geschlossen"
- "Negatives Netzvolumen: Flaechen zeigen nach innen; Orientierung pruefen"
- Taubin glaettet mit weniger Schrumpfung als Laplace (im Konzept als [L])
- "Marching Cubes auf die Voxelzahl abgestimmt: das Netz wird zu klein"

Aufruf (PowerShell, in der Umgebung "so"):
    python spikes/spike_d_netz.py
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import trimesh
import trimesh.boolean
import trimesh.smoothing
from skimage.measure import marching_cubes

# Testkoerper in mm
QUADER = (40.0, 24.0, 12.0)
BOHRUNG_DURCHMESSER = 6.0
BOHRUNG_MITTE = (20.0, 12.0)
VOXELKANTE = 1.0
UNTERTEILUNG = 3  # Stuetzstellen je Achse und Voxel fuer den Volumenanteil
SCHWELLE = 0.5

# Der "exakte" Zylinder ist ein Vieleck. Bei 256 Seiten liegt der
# Flaechenfehler bei rund 1e-4, also 0,0003 mm beim Durchmesser.
ZYLINDER_SEITEN = 256
DURCHMESSER_TOLERANZ_MM = 0.01


@dataclass(frozen=True)
class Pruefpunkt:
    """Eine einzelne Pruefung mit Ergebnis."""

    name: str
    bestanden: bool
    auskunft: str


def baue_cad_koerper() -> trimesh.Trimesh:
    """Der exakte Koerper aus dem CAD: Quader mit durchgehender Bohrung."""
    quader = trimesh.creation.box(extents=QUADER)
    quader.apply_translation([QUADER[0] / 2, QUADER[1] / 2, QUADER[2] / 2])
    bohrung = trimesh.creation.cylinder(
        radius=BOHRUNG_DURCHMESSER / 2,
        height=QUADER[2] * 2,
        sections=ZYLINDER_SEITEN,
    )
    bohrung.apply_translation([BOHRUNG_MITTE[0], BOHRUNG_MITTE[1], QUADER[2] / 2])
    return trimesh.boolean.difference([quader, bohrung], engine="manifold")


def im_koerper(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Liegt ein Punkt im Testkoerper? Analytisch, ohne Netzabfrage.

    Der Testkoerper ist bewusst so einfach, dass sich das ausrechnen laesst:
    Quader minus durchgehender Zylinder. Das ist genauer als eine Abfrage am
    Dreiecksnetz und macht den Spike unabhaengig von `trimesh.contains`, das
    das Paket `rtree` braucht (siehe docs/befunde.md).
    """
    im_quader = (
        (x >= 0.0)
        & (x <= QUADER[0])
        & (y >= 0.0)
        & (y <= QUADER[1])
        & (z >= 0.0)
        & (z <= QUADER[2])
    )
    abstand2 = (x - BOHRUNG_MITTE[0]) ** 2 + (y - BOHRUNG_MITTE[1]) ** 2
    ausserhalb_bohrung = abstand2 >= (BOHRUNG_DURCHMESSER / 2) ** 2
    return im_quader & ausserhalb_bohrung


def baue_dichtefeld(h: float) -> np.ndarray:
    """Volumenanteil je Voxel, genaehert ueber UNTERTEILUNG^3 Stuetzstellen.

    Ein reines 0/1-Feld waere unrealistisch: Ein SIMP-Ergebnis hat am Rand
    immer einen Graubereich, und Marching Cubes lebt davon, zwischen den
    Werten zu interpolieren.
    """
    nx, ny, nz = (int(round(a / h)) for a in QUADER)
    versatz = (np.arange(UNTERTEILUNG) + 0.5) / UNTERTEILUNG * h
    gi, gj, gk = np.meshgrid(np.arange(nx) * h, np.arange(ny) * h, np.arange(nz) * h, indexing="ij")
    feld = np.zeros((nx, ny, nz), dtype=np.float64)
    for dx in versatz:
        for dy in versatz:
            for dz in versatz:
                feld += im_koerper(gi + dx, gj + dy, gk + dz).astype(np.float64)
    return feld / UNTERTEILUNG**3


def feld_zu_netz(feld: np.ndarray, h: float, schwelle: float) -> trimesh.Trimesh:
    """Isoflaeche per Marching Cubes, mit Polster und richtiger Lage.

    Das Polster ist Pflicht: Ohne eine Lage Nullen ringsum schneidet die
    Isoflaeche den Rand des Feldes an und das Netz ist nicht geschlossen
    (Konzept, "Typische Fehler").

    Marching Cubes interpoliert zwischen **Zellmittelpunkten**. Der Wert an
    Index (i, j, k) gehoert also zur Mitte des Voxels, nicht zu seiner Ecke;
    deshalb der Versatz um eine halbe Voxelkante.
    """
    gepolstert = np.pad(feld, pad_width=1, mode="constant", constant_values=0.0)
    ecken, dreiecke, _normalen, _werte = marching_cubes(
        gepolstert, level=schwelle, spacing=(h, h, h), gradient_direction="descent"
    )
    # Polster abziehen, dann von Zellmitte auf Koordinaten umrechnen.
    ecken = ecken - h + 0.5 * h
    netz = trimesh.Trimesh(vertices=ecken, faces=dreiecke, process=True)
    if netz.volume < 0:
        netz.invert()
    return netz


def lochdurchmesser(netz: trimesh.Trimesh, z: float) -> float | None:
    """Durchmesser der Bohrung aus einem Schnitt, ueber die Flaeche des Innenrings.

    Gemessen wird nicht die Breite an einer Stelle, sondern der flaechengleiche
    Durchmesser des Lochs. Das ist unempfindlich gegen die Treppenstufen des
    Voxelrandes und gegen einzelne Ausreisser.

    Die Verschachtelung (was ist Aussenrand, was ist Loch) wird mit shapely
    selbst bestimmt. `Path2D.polygons_full` von trimesh wuerde das auch tun,
    braucht dafuer aber das Paket `rtree`, das hier bewusst nicht installiert
    ist -- siehe docs/befunde.md.
    """
    from shapely.geometry import Polygon  # noqa: PLC0415

    schnitt = netz.section(plane_normal=[0, 0, 1], plane_origin=[0, 0, z])
    if schnitt is None:
        return None
    eben, _ = schnitt.to_2D()

    ringe = [
        Polygon(linie).buffer(0)
        for linie in eben.discrete
        if len(linie) >= 4 and np.allclose(linie[0], linie[-1])
    ]
    ringe = [r for r in ringe if not r.is_empty and r.area > 0.0]
    if len(ringe) < 2:
        return None

    aussen = max(ringe, key=lambda p: p.area)
    innen = [r for r in ringe if r is not aussen and aussen.contains(r.representative_point())]
    if not innen:
        return None
    loch = max(innen, key=lambda p: p.area)
    return 2.0 * math.sqrt(loch.area / math.pi)


def main() -> int:
    """Fuehrt Spike D aus."""
    print("Spike D: vom Dichtefeld zum druckbaren Netz")
    print("=" * 78)
    pruefungen: list[Pruefpunkt] = []

    cad = baue_cad_koerper()
    soll_volumen = float(cad.volume)
    print(
        f"CAD-Koerper: Quader {QUADER[0]}x{QUADER[1]}x{QUADER[2]} mm mit Bohrung "
        f"{BOHRUNG_DURCHMESSER} mm, Volumen {soll_volumen:.3f} mm^3, "
        f"wasserdicht {cad.is_watertight}"
    )
    d_cad = lochdurchmesser(cad, QUADER[2] / 2)
    print(f"Bohrung im CAD-Koerper gemessen: {d_cad:.4f} mm")
    print(f"Voxelkante {VOXELKANTE} mm, Schwelle {SCHWELLE}")
    print("-" * 78, flush=True)

    print("Dichtefeld aufbauen (Volumenanteil je Voxel) ...", flush=True)
    feld = baue_dichtefeld(VOXELKANTE)
    voxelvolumen = float(feld.sum()) * VOXELKANTE**3
    print(
        f"Feld {feld.shape}, Volumen aus dem Feld {voxelvolumen:.3f} mm^3 "
        f"(Abweichung zum CAD {voxelvolumen / soll_volumen - 1:+.3%})"
    )
    print("-" * 78, flush=True)

    # --- Isoflaeche ---
    roh = feld_zu_netz(feld, VOXELKANTE, SCHWELLE)
    pruefungen.append(
        Pruefpunkt(
            "Isoflaeche ist wasserdicht",
            bool(roh.is_watertight),
            f"{len(roh.vertices)} Ecken, {len(roh.faces)} Dreiecke",
        )
    )
    pruefungen.append(
        Pruefpunkt(
            "Volumen ist positiv (Flaechen zeigen nach aussen)",
            roh.volume > 0,
            f"Volumen {roh.volume:.3f} mm^3",
        )
    )
    pruefungen.append(
        Pruefpunkt(
            "Wicklung der Dreiecke ist einheitlich",
            bool(roh.is_winding_consistent),
            "",
        )
    )

    # Gegenprobe zum Polster: ohne Polster darf das Netz nicht geschlossen sein.
    ohne_polster_ecken, ohne_polster_dreiecke, _n, _w = marching_cubes(
        feld, level=SCHWELLE, spacing=(VOXELKANTE,) * 3, gradient_direction="descent"
    )
    ohne_polster = trimesh.Trimesh(ohne_polster_ecken, ohne_polster_dreiecke, process=True)
    pruefungen.append(
        Pruefpunkt(
            "ohne Polster ist das Netz offen (Gegenprobe)",
            not ohne_polster.is_watertight,
            "wie erwartet offen" if not ohne_polster.is_watertight else "unerwartet geschlossen",
        )
    )

    d_roh = lochdurchmesser(roh, QUADER[2] / 2)
    print(
        f"Bohrung nach Marching Cubes: {d_roh:.4f} mm "
        f"(Abweichung {d_roh - BOHRUNG_DURCHMESSER:+.4f} mm)"
    )

    # --- Glaettung: Taubin gegen Laplace ---
    taubin = roh.copy()
    trimesh.smoothing.filter_taubin(taubin, lamb=0.5, nu=0.53, iterations=10)
    laplace = roh.copy()
    # volume_constraint=False ist noetig, sonst ist der Vergleich wertlos:
    # trimesh rechnet das Volumen bei der Laplace-Glaettung sonst hinterher
    # wieder hoch, und die Schrumpfung, um die es hier geht, waere unsichtbar.
    trimesh.smoothing.filter_laplacian(laplace, lamb=0.5, iterations=10, volume_constraint=False)
    laplace_korrigiert = roh.copy()
    trimesh.smoothing.filter_laplacian(laplace_korrigiert, lamb=0.5, iterations=10)

    schrumpf_t = taubin.volume / roh.volume - 1.0
    schrumpf_l = laplace.volume / roh.volume - 1.0
    schrumpf_lk = laplace_korrigiert.volume / roh.volume - 1.0
    print(
        f"Glaettung, 10 Durchgaenge, Volumenaenderung: Taubin {schrumpf_t:+.3%}, "
        f"Laplace {schrumpf_l:+.3%}, Laplace mit Volumenkorrektur {schrumpf_lk:+.3%}"
    )
    pruefungen.append(
        Pruefpunkt(
            "Taubin schrumpft weniger als Laplace",
            abs(schrumpf_t) < abs(schrumpf_l),
            f"Taubin {schrumpf_t:+.3%} gegen Laplace {schrumpf_l:+.3%}",
        )
    )
    pruefungen.append(
        Pruefpunkt(
            "Netz nach Taubin noch wasserdicht",
            bool(taubin.is_watertight),
            "",
        )
    )
    d_glatt = lochdurchmesser(taubin, QUADER[2] / 2)
    print(
        f"Bohrung nach Taubin-Glaettung: {d_glatt:.4f} mm "
        f"(Abweichung {d_glatt - BOHRUNG_DURCHMESSER:+.4f} mm)"
    )
    print("-" * 78, flush=True)

    # --- Bohrung aus dem CAD wieder einsetzen ---
    # Konzept, "Nachbearbeitung": Ergebnis = (Netz vereinigt (CAD geschnitten
    # geschuetzte Bereiche)) geschnitten CAD. Ohne geschuetzte Zonen bleibt
    # davon der Schnitt mit dem CAD-Koerper uebrig; er holt Bohrungen,
    # Aussparungen und Aussenkanten exakt zurueck.
    endnetz = trimesh.boolean.intersection([taubin, cad], engine="manifold")
    pruefungen.append(
        Pruefpunkt(
            "Endnetz ist wasserdicht",
            bool(endnetz.is_watertight),
            f"{len(endnetz.vertices)} Ecken, {len(endnetz.faces)} Dreiecke",
        )
    )
    pruefungen.append(
        Pruefpunkt(
            "Endnetz hat genau einen Koerper",
            endnetz.body_count == 1,
            f"{endnetz.body_count} Koerper",
        )
    )
    d_ende = lochdurchmesser(endnetz, QUADER[2] / 2)
    abweichung = abs(d_ende - BOHRUNG_DURCHMESSER)
    print(
        f"Bohrung nach Boolean mit dem CAD: {d_ende:.4f} mm "
        f"(Abweichung {d_ende - BOHRUNG_DURCHMESSER:+.4f} mm)"
    )
    pruefungen.append(
        Pruefpunkt(
            "Bohrungsdurchmesser stimmt",
            abweichung <= DURCHMESSER_TOLERANZ_MM,
            f"{d_ende:.4f} mm gegen {BOHRUNG_DURCHMESSER} mm, "
            f"Toleranz {DURCHMESSER_TOLERANZ_MM} mm",
        )
    )
    pruefungen.append(
        Pruefpunkt(
            "Endnetz liegt im CAD-Koerper",
            endnetz.volume <= soll_volumen * 1.0001,
            f"{endnetz.volume:.3f} mm^3 gegen hoechstens {soll_volumen:.3f} mm^3",
        )
    )

    print("-" * 78)
    breite = max(len(p.name) for p in pruefungen)
    for p in pruefungen:
        print(f"[{'OK   ' if p.bestanden else 'FEHLT'}] {p.name.ljust(breite)}  {p.auskunft}")
    print("=" * 78)
    bestanden = all(p.bestanden for p in pruefungen)
    print("Spike D bestanden." if bestanden else "Spike D NICHT bestanden.")
    return 0 if bestanden else 1


if __name__ == "__main__":
    raise SystemExit(main())
