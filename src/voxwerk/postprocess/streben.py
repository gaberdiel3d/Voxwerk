# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Streben unter Startinseln (Nutzerentscheidung 01.12.2026, Konzept „Nachbearbeitung“).

**Warum.** Am Fontblock (lauf_002 bis lauf_004) hingen nach dem Glätten 25 bis 35 Startinseln in der
Luft: Gebiete einer Schicht, die die Schicht darunter nirgends berühren. Ein Slicer braucht dort
Stützmaterial, auch im Modus „Ohne Stützen“. Liegt im Kegel des Überhangwinkels darunter Bauteil-
material, wird die Insel mit einer geraden Strebe aus Bauteilmaterial damit verbunden; die Strebe
ist selbst unter dem Überhangwinkel druckbar. Zum Bett wird nie verbunden -- das wäre Stützmaterial,
das man nicht mehr entfernen kann. Diese Inseln bleiben und stehen im Bericht.

**Die Regel** (auf dem geglätteten, geschwellten Voxelfeld, Schicht = Voxellage):

1. Startinsel: zusammenhängendes Gebiet (8er-Nachbarschaft) der Schicht k ohne Material der Schicht
   k-1 in der Reichweite ⌈tan θ⌉ Voxel (Quadrat, also auch diagonal; mindestens ein Voxel).
2. Suche im Kegel nach unten: In Schicht j zählt Material mit seitlichem Abstand zur Insel höchstens
   (k - j) · tan θ Voxel. Ziel ist die höchste Schicht mit Treffer, dort der nächste Punkt.
3. Strebe: Mittellinie gerade vom nächsten Inselpunkt zum Ziel, je Schicht höchstens tan θ Voxel
   seitlich; Querschnitt eine Scheibe mit der Mindestdicke, ab `STREBE_LANG_MM` Länge die doppelte.
4. Kein Ziel vor dem Bett: keine Strebe (`ueber_dem_bett`). Ein leerer Bereich im Weg: keine Strebe
   (`blockiert`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import ndimage

from voxwerk.core import Gitter

STREBE_LANG_MM = 10.0
"""Ab dieser Länge bekommt eine Strebe die doppelte Mindestdicke (Nutzerentscheidung 01.12.2026):
Eine 1,8 mm dünne Strebe über 20 mm druckt sich, ist aber wackelig. [A]"""


@dataclass(frozen=True)
class Strebe:
    """Eine Strebe von einer Startinsel zum Material darunter."""

    schicht: int
    """Schicht der Startinsel."""
    ort_mm: tuple[float, float, float]
    """Mitte der Startinsel (Druckkoordinaten)."""
    laenge_mm: float
    durchmesser_mm: float
    voxel: int
    """So viele Voxel kamen dazu."""


@dataclass(frozen=True)
class Strebenbefund:
    """Was die Verbindung der Startinseln ergab."""

    streben: tuple[Strebe, ...]
    ueber_dem_bett: int
    """Startinseln ohne Material im Kegel darunter: Sie brauchen eine Stütze im Slicer."""
    blockiert: int
    """Startinseln, deren Strebe durch einen leeren Bereich ginge: ebenfalls Stütze im Slicer."""

    @property
    def fuer_den_slicer(self) -> int:
        """Startinseln, die eine Stütze im Slicer brauchen."""
        return self.ueber_dem_bett + self.blockiert


def _scheibe(
    ny: int, nx: int, py: float, px: float, radius: float
) -> tuple[slice, slice, np.ndarray]:
    """Die Zellen einer Scheibe um (py, px) mit Radius in Voxeln, als Ausschnitt und Maske."""
    y0, y1 = max(0, math.floor(py - radius)), min(ny, math.ceil(py + radius) + 1)
    x0, x1 = max(0, math.floor(px - radius)), min(nx, math.ceil(px + radius) + 1)
    yy, xx = np.mgrid[y0:y1, x0:x1]
    return slice(y0, y1), slice(x0, x1), (yy - py) ** 2 + (xx - px) ** 2 <= radius**2 + 1e-9


def _suche_ziel(b, k, bett, abstand, tan, radius, quadrat):
    """Das Ziel (Schicht, y, x) einer Strebe von der Insel in Schicht k, oder `None` (nur Bett).

    In Schicht j zählt eine Stelle, die im Kegel liegt (Abstand zur Insel höchstens
    (k - j - 1) tan θ) **und** an der der ganze Strebenquerschnitt auf getragenem Grund steht: die
    Scheibe mit `radius` passt in das um die Reichweite erweiterte Material von Schicht j. Sonst
    hinge der Fuß der Strebe über die Materialkante hinaus. Gesucht von oben nach unten; in
    der ersten Schicht mit Treffer der Punkt mit dem kleinsten Abstand zur Insel.
    """
    r = math.ceil(radius)
    yy, xx = np.mgrid[-r : r + 1, -r : r + 1]
    scheibe = yy**2 + xx**2 <= radius**2 + 1e-9
    for j in range(k - 2, bett - 1, -1):
        # Die Mittellinie erreicht das Ziel in Schicht j + 1, also k - j - 1 Schritte.
        im_kegel = abstand <= (k - j - 1) * tan + 1e-9
        if not (b[j] & im_kegel).any():
            continue
        grund = ndimage.binary_dilation(b[j], structure=quadrat)
        traegt = ndimage.binary_erosion(grund, structure=scheibe) & b[j] & im_kegel
        if traegt.any():
            ty, tx = np.unravel_index(np.argmin(np.where(traegt, abstand, np.inf)), abstand.shape)
            return j, int(ty), int(tx)
    return None


def _laenge(ziel, k: int, naechste: np.ndarray, h: float) -> float:
    """Länge der Strebe von der Insel (Schicht k) zum Ziel, in mm."""
    j, ty, tx = ziel
    qy, qx = int(naechste[0, ty, tx]), int(naechste[1, ty, tx])
    return math.hypot((k - 1 - j) * h, math.hypot(ty - qy, tx - qx) * h)


def verbinde_startinseln(
    feld: np.ndarray,
    gitter: Gitter,
    schwelle: float,
    leer: np.ndarray,
    winkel_grad: float,
    d_min_mm: float,
) -> tuple[np.ndarray, Strebenbefund]:
    """Startinseln mit Material darunter verbinden; Regel im Modulkopf.

    Args:
        feld: Das geglättete Dichtefeld, Form (nel,).
        gitter: Das Voxelgitter (Druckkoordinaten, z = Druckrichtung).
        schwelle: Die Schwelle, bei der das Netz entsteht.
        leer: Leere Elemente (nel,): Dort entsteht keine Strebe.
        winkel_grad: Der wirksame Überhangwinkel ab der Druckrichtung.
        d_min_mm: Die wirksame Mindestdicke.

    Returns:
        Das Feld mit den Streben (Dichte 1 in den Strebenzellen) und der Befund. Ohne Startinsel mit
        Ziel ist das Feld unverändert (eine Kopie).

    Raises:
        ValueError: bei unsinnigem Winkel oder unsinniger Mindestdicke.
    """
    if not (0.0 < winkel_grad < 90.0):
        raise ValueError(
            "Der Überhangwinkel für die Streben muss zwischen 0 und 90 Grad liegen "
            f"(ausschließlich), angegeben ist {winkel_grad}."
        )
    if not (math.isfinite(d_min_mm) and d_min_mm > 0.0):
        raise ValueError(
            f"Die Mindestdicke für die Streben muss positiv sein, angegeben ist {d_min_mm}."
        )

    form = (gitter.nelz, gitter.nely, gitter.nelx)
    werte = np.asarray(feld, dtype=np.float64).reshape(form)
    b = werte > schwelle
    leer3 = np.asarray(leer, dtype=bool).reshape(form)
    nz, ny, nx = form
    h = gitter.h_mm
    tan = math.tan(math.radians(winkel_grad))
    reichweite = max(1, math.ceil(tan - 1e-9))
    quadrat = np.ones((2 * reichweite + 1, 2 * reichweite + 1), dtype=bool)
    acht = np.ones((3, 3), dtype=bool)
    mitten = gitter.elementmittelpunkte().reshape(nz, ny, nx, 3)

    belegt = b.reshape(nz, -1).any(axis=1)
    if not belegt.any():
        return werte.ravel().copy(), Strebenbefund((), 0, 0)
    bett = int(np.argmax(belegt))

    dazu = np.zeros(form, dtype=bool)
    streben: list[Strebe] = []
    ueber_bett = blockiert = 0
    for k in range(bett + 1, nz):
        if not b[k].any():
            continue
        marken, anzahl = ndimage.label(b[k], structure=acht)
        if anzahl == 0:
            continue
        stuetze = ndimage.binary_dilation(b[k - 1], structure=quadrat)
        getragen = set(np.unique(marken[stuetze & b[k]]).tolist())
        for marke in range(1, anzahl + 1):
            if marke in getragen:
                continue
            insel = marken == marke
            abstand, naechste = ndimage.distance_transform_edt(~insel, return_indices=True)
            durchmesser = d_min_mm
            ziel = _suche_ziel(b, k, bett, abstand, tan, 0.5 * durchmesser / h, quadrat)
            if ziel is not None:
                laenge = _laenge(ziel, k, naechste, h)
                if laenge > STREBE_LANG_MM:
                    # Lang: doppelt dick, und das Ziel neu suchen -- der breitere Fuß muss tragen.
                    durchmesser = 2.0 * d_min_mm
                    ziel = _suche_ziel(b, k, bett, abstand, tan, 0.5 * durchmesser / h, quadrat)
                    laenge = _laenge(ziel, k, naechste, h) if ziel is not None else 0.0
            if ziel is None:
                ueber_bett += 1
                continue
            j, ty, tx = ziel
            qy, qx = int(naechste[0, ty, tx]), int(naechste[1, ty, tx])
            radius = 0.5 * durchmesser / h
            zellen = np.zeros(form, dtype=bool)
            schichten = k - j - 1
            for lage in range(j + 1, k):
                anteil = (k - lage) / schichten
                py, px = qy + (ty - qy) * anteil, qx + (tx - qx) * anteil
                sy, sx, maske = _scheibe(ny, nx, py, px, radius)
                zellen[lage, sy, sx] |= maske
            if (zellen & leer3).any():
                blockiert += 1
                continue
            neu = zellen & ~b & ~dazu
            dazu |= zellen
            iy, ix = np.argwhere(insel).mean(axis=0)
            ort = mitten[k, int(round(iy)), int(round(ix))]
            streben.append(
                Strebe(
                    schicht=k,
                    ort_mm=(float(ort[0]), float(ort[1]), float(ort[2])),
                    laenge_mm=laenge,
                    durchmesser_mm=durchmesser,
                    voxel=int(neu.sum()),
                )
            )

    ergebnis = werte.copy()
    ergebnis[dazu] = np.maximum(ergebnis[dazu], 1.0)
    return ergebnis.ravel(), Strebenbefund(tuple(streben), ueber_bett, blockiert)
