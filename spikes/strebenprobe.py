# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Strebenprobe (01.12.2026, Prüfung durch Codex): Wie dick ist eine Strebe nach Glättung und Netz?

Zwei Klötze, dazwischen eine Strebe -- senkrecht, 45 Grad entlang x, 45 Grad diagonal --, in
mehreren Lagen zum Raster. Gezeichnet mit dem Nenndurchmesser (Mindestdicke plus ein Voxel) und mit
dem kalibrierten (`zeichenradius`), dann dieselbe Glättung (`glaette_feld`) und dasselbe Netz
(`zu_netz`) wie im Programm. Gemessen: kleinster Inkreisdurchmesser des Strebenquerschnitts in den
Druckschichten (0,2 mm) der mittleren Strebenhälfte.

Aufruf: python spikes/strebenprobe.py
"""

from __future__ import annotations

import numpy as np
from shapely import affinity
from shapely.ops import polylabel, unary_union

from voxwerk.core import Gitter
from voxwerk.manufacturing.mindestdurchmesser import schichtschnitte
from voxwerk.postprocess.netz import FELDGLAETTUNG_VOXEL, glaette_feld, zu_netz
from voxwerk.postprocess.streben import Strebe, zeichenradius, zeichne_streben

H = 0.65
D_MIN = 1.95  # wirksame Mindestdicke am Fontblock (3 Voxel)
D_NENN = D_MIN + H
SCHWELLE = 0.48


def _inkreis(poly) -> float:
    teile = list(getattr(poly, "geoms", [poly]))
    groesster = max(teile, key=lambda p: p.area)
    mitte = polylabel(groesster, tolerance=0.01)
    return 2.0 * groesster.exterior.distance(mitte) if groesster.area > 0 else 0.0


def probe(richtung: tuple[float, float], versatz: float, durchmesser: float) -> float:
    nz, ny, nx = 40, 40, 40
    g = Gitter(nx, ny, nz, h_mm=H)
    f = np.zeros((nz, ny, nx))
    f[0:6, 2:38, 2:38] = 1.0
    f[34:40, 2:38, 2:38] = 1.0
    dy, dx = richtung
    unten = (6.0, 12.0 + versatz, 12.0 + versatz)
    oben = (34.0, 12.0 + versatz + 28.0 * dy, 12.0 + versatz + 28.0 * dx)
    strebe = Strebe(0, (0.0, 0.0, 0.0), 0.0, durchmesser, oben, unten)
    roh = zeichne_streben(f.ravel(), g, (strebe,), np.zeros(f.size, bool), durchmesser)
    glatt = glaette_feld(roh, g, FELDGLAETTUNG_VOXEL, auflage=False)
    netz = zu_netz(glatt, g, SCHWELLE)
    z0, z1 = 6 * H + 7 * H, 34 * H - 7 * H  # mittlere Strebenhälfte
    kleinster = np.inf
    for _, z, polys, m in schichtschnitte(netz, 0.2):
        if not z0 <= z <= z1:
            continue
        flaeche = unary_union(
            [
                affinity.affine_transform(p, [m[0, 0], m[0, 1], m[1, 0], m[1, 1], m[0, 3], m[1, 3]])
                for p in polys
            ]
        )
        kleinster = min(kleinster, _inkreis(flaeche))
    return float(kleinster)


if __name__ == "__main__":
    kalibriert = 2.0 * H * zeichenradius(0.5 * D_NENN / H, FELDGLAETTUNG_VOXEL, SCHWELLE)
    print(
        f"Ziel {D_NENN:.2f} mm (Mindestdicke {D_MIN} + 1 Voxel), kalibriert gezeichnet "
        f"{kalibriert:.2f} mm"
    )
    for name, richtung in (
        ("senkrecht", (0.0, 0.0)),
        ("45 Grad x", (0.0, 1.0)),
        ("45 Grad diagonal", (0.7071, 0.7071)),
    ):
        for versatz in (0.0, 0.25, 0.5):
            nenn = probe(richtung, versatz, D_NENN)
            kal = probe(richtung, versatz, kalibriert)
            print(
                f"{name:17s} Versatz {versatz:.2f}: kleinster Inkreis nenn {nenn:.2f} mm, "
                f"kalibriert {kal:.2f} mm"
            )
