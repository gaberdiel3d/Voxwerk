"""Stufe B (Machbarkeit): Wie viel eines optimierten Netzes ist eben oder zylindrisch?

Frage (docs/roadmap_v1.md, Punkt 1.2): Lohnt es, Ebenen und Zylinder im Netz zu erkennen und
als exakte CAD-Flächen zu setzen? Das hängt davon ab, wie groß der Anteil der Oberfläche ist, der
nach einer Optimierung überhaupt eben oder zylindrisch ist (Freiformflächen bleiben Dreiecke).

Gemessen wird am Netz (trimesh) des Ergebnisses:

* **Ebenen:** Zusammenhangsgebiete aus Dreiecken, deren Nachbarn um höchstens `--winkel` Grad
  abweichen; je Gebiet die Ausgleichsebene und die größte Abweichung der Knoten von ihr.
* **Zylinder:** unter den übrigen Dreiecken Gebiete mit größeren Nachbarwinkeln, deren Normalen
  in einer Ebene liegen (kleinster Singulärwert); je Gebiet Achse, Radius und Restfehler.

Aufruf (PowerShell):
    python spikes\\b_ebenen_zylinder.py <netz.stl> [--winkel 1.0] [--tol 0.02] [--flaeche 10]
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import trimesh
from scipy.sparse.csgraph import connected_components


def gebiete(netz, grenze_grad: float, maske: np.ndarray | None = None) -> np.ndarray:
    """Zusammenhangsgebiete der Dreiecke; benachbart heißt: Kante geteilt, Winkel unter Grenze."""
    adj = netz.face_adjacency
    winkel = np.degrees(netz.face_adjacency_angles)
    ok = winkel < grenze_grad
    if maske is not None:
        ok &= maske[adj[:, 0]] & maske[adj[:, 1]]
    n = len(netz.faces)
    g = sp.coo_matrix((np.ones(ok.sum()), (adj[ok, 0], adj[ok, 1])), shape=(n, n))
    _, etiketten = connected_components(g, directed=False)
    return etiketten


def ebene_pruefen(netz, ids: np.ndarray):
    """Ausgleichsebene eines Gebiets: (Normale, Punkt, größte Knotenabweichung in mm)."""
    knoten = np.unique(netz.faces[ids])
    p = netz.vertices[knoten]
    mitte = p.mean(axis=0)
    _, _, vt = np.linalg.svd(p - mitte, full_matrices=False)
    n = vt[-1]
    return n, mitte, float(np.abs((p - mitte) @ n).max())


def zylinder_pruefen(netz, ids: np.ndarray):
    """Ein Gebiet auf Zylinder prüfen.

    Returns:
        (Achse, Radius, Restfehler in mm, Öffnungswinkel in Grad) oder None.
    """
    nrm = netz.face_normals[ids]
    flaeche = netz.area_faces[ids]
    _, s, vt = np.linalg.svd(nrm * np.sqrt(flaeche)[:, None], full_matrices=False)
    if s[-1] / max(s[0], 1e-12) > 0.05:  # Normalen liegen nicht in einer Ebene
        return None
    achse = vt[-1]
    knoten = np.unique(netz.faces[ids])
    p = netz.vertices[knoten]
    # in die Ebene senkrecht zur Achse projizieren, Kreis ausgleichen
    e1 = np.cross(achse, [1.0, 0.0, 0.0])
    if np.linalg.norm(e1) < 1e-6:
        e1 = np.cross(achse, [0.0, 1.0, 0.0])
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(achse, e1)
    xy = np.stack([(p - p.mean(axis=0)) @ e1, (p - p.mean(axis=0)) @ e2], axis=1)
    a = np.hstack([2 * xy, np.ones((len(xy), 1))])
    b = (xy**2).sum(axis=1)
    lsg, *_ = np.linalg.lstsq(a, b, rcond=None)
    mx, my, c = lsg
    r = float(np.sqrt(max(c + mx * mx + my * my, 0.0)))
    rest = float(np.abs(np.hypot(xy[:, 0] - mx, xy[:, 1] - my) - r).max())
    winkel = np.degrees(np.arctan2(xy[:, 1] - my, xy[:, 0] - mx))
    spanne = float(np.ptp(np.unwrap(np.radians(winkel))) * 180 / np.pi)
    return achse, r, rest, min(spanne, 360.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("netz", type=Path)
    ap.add_argument("--winkel", type=float, default=1.0)
    ap.add_argument("--tol", type=float, default=0.02)
    ap.add_argument("--flaeche", type=float, default=10.0)
    ap.add_argument("--zylinderwinkel", type=float, default=12.0)
    args = ap.parse_args()

    netz = trimesh.load(str(args.netz), force="mesh")
    flaeche_gesamt = float(netz.area)
    print(f"Netz: {len(netz.faces)} Dreiecke, Fläche {flaeche_gesamt:.0f} mm^2", flush=True)

    t = time.perf_counter()
    et = gebiete(netz, args.winkel)
    zaehler = np.bincount(et)
    eben = np.zeros(len(netz.faces), dtype=bool)
    n_eben, a_eben, dreiecke_eben = 0, 0.0, 0
    for g in np.flatnonzero(zaehler >= 2):
        ids = np.flatnonzero(et == g)
        a = float(netz.area_faces[ids].sum())
        if a < args.flaeche:
            continue
        _, _, abw = ebene_pruefen(netz, ids)
        if abw <= args.tol:
            eben[ids] = True
            n_eben += 1
            a_eben += a
            dreiecke_eben += len(ids)
    print(
        f"Ebenen (Nachbarwinkel < {args.winkel} Grad, Abweichung <= {args.tol} mm, "
        f">= {args.flaeche} mm^2): "
        f"{n_eben} Gebiete, {dreiecke_eben} Dreiecke "
        f"({100 * dreiecke_eben / len(netz.faces):.1f} %), "
        f"Fläche {a_eben:.0f} mm^2 ({100 * a_eben / flaeche_gesamt:.1f} %), "
        f"{time.perf_counter() - t:.1f} s",
        flush=True,
    )

    t = time.perf_counter()
    rest = ~eben
    et2 = gebiete(netz, args.zylinderwinkel, rest)
    n_zyl, a_zyl, d_zyl = 0, 0.0, 0
    radien = []
    zyl = np.zeros(len(netz.faces), dtype=bool)
    for g in np.unique(et2[rest]):
        ids = np.flatnonzero((et2 == g) & rest)
        if len(ids) < 8:
            continue
        a = float(netz.area_faces[ids].sum())
        if a < args.flaeche:
            continue
        erg = zylinder_pruefen(netz, ids)
        if erg is None:
            continue
        achse, r, fehler, spanne = erg
        if fehler <= args.tol and spanne >= 30.0 and 0.3 <= r <= 200.0:
            zyl[ids] = True
            n_zyl += 1
            a_zyl += a
            d_zyl += len(ids)
            radien.append(round(r, 2))
    print(
        f"Zylinder (Nachbarwinkel < {args.zylinderwinkel} Grad, Restfehler <= {args.tol} mm, "
        "Öffnung >= 30 Grad): "
        f"{n_zyl} Gebiete, {d_zyl} Dreiecke "
        f"({100 * d_zyl / len(netz.faces):.1f} %), "
        f"Fläche {a_zyl:.0f} mm^2 ({100 * a_zyl / flaeche_gesamt:.1f} %), "
        f"{time.perf_counter() - t:.1f} s",
        flush=True,
    )
    print(f"  Radien: {sorted(radien)[:30]}")
    rest_dreiecke = len(netz.faces) - dreiecke_eben - d_zyl
    anteil = 100 * rest_dreiecke / len(netz.faces)
    print(f"Freiform (bleibt Dreiecke): {rest_dreiecke} Dreiecke ({anteil:.1f} %)")
    # Flächenzahl der STEP-Datei, wenn jedes erkannte Gebiet eine Fläche würde
    neu = rest_dreiecke + n_eben + n_zyl
    print(
        f"Flächenzahl im STEP (grob): {neu} statt {len(netz.faces)} "
        f"({100 * neu / len(netz.faces):.1f} %)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
