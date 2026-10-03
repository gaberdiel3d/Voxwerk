"""Mindestgroesse am binarisierten Dichtefeld messen.

Konzept, M2, Abnahme: "Mindestgroesse am binarisierten Ergebnis gemessen,
Verhaeltnis von Filterradius zu Voxelkante ermittelt (die Faustregel
'dreifach' wird geprueft)."

Gemessen wird so, wie es das Konzept fuer M7 am fertigen Netz vorsieht:
"Mindestdurchmesser je Schicht per 2D-Distanztransformation: Merkmale, deren
groesster Innenkreis unter dem Mindestdurchmesser liegt, werden mit Ort
gemeldet." Hier laeuft dieselbe Messung schon auf dem Voxelgitter.

Je Druckschicht (Ebene z = const) wird fuer jedes zusammenhaengende Merkmal
der groesste Innenkreis bestimmt; sein Durchmesser ist die Groesse des
Merkmals. Massgeblich ist das kleinste Merkmal.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from strukturoptimierer.core.problem import Gitter

# Standardschwelle der Binarisierung. Sie passt zu eta = 0,5 der Projektion.
SCHWELLE = 0.5

# Die Distanztransformation tastet Zellmittelpunkte ab. Liegt der Mittelpunkt
# des groessten Innenkreises zwischen zwei Mittelpunkten, wird er nicht
# getroffen. Deshalb wird die Schicht vor der Messung verfeinert; der Fehler
# sinkt auf hoechstens eine Voxelkante geteilt durch diesen Faktor und zeigt
# immer nach unten -- gemessen wird also eher zu klein als zu gross.
VERFEINERUNG = 4


@dataclass(frozen=True)
class Merkmal:
    """Ein zusammenhaengendes Materialgebiet in einer Druckschicht."""

    schicht: int
    durchmesser_mm: float
    ort_mm: tuple[float, float, float]


@dataclass(frozen=True)
class Messung:
    """Das Ergebnis der Messung ueber alle Schichten."""

    durchmesser_mm: float
    merkmale: tuple[Merkmal, ...]
    verfeinerung: int
    unsicherheit_mm: float

    def unter(self, grenze_mm: float) -> tuple[Merkmal, ...]:
        """Alle Merkmale unter der angegebenen Grenze, kleinste zuerst.

        Die Unsicherheit der Messung wird dabei zugunsten des Bauteils
        beruecksichtigt: Gemeldet wird nur, was auch unter Beruecksichtigung
        des Messfehlers zu klein ist.
        """
        zu_klein = [m for m in self.merkmale if m.durchmesser_mm + self.unsicherheit_mm < grenze_mm]
        return tuple(sorted(zu_klein, key=lambda m: m.durchmesser_mm))


def binarisiere(dichte: np.ndarray, schwelle: float = SCHWELLE) -> np.ndarray:
    """Dichtefeld zu Material ja/nein."""
    if not 0.0 < schwelle < 1.0:
        raise ValueError(f"Die Schwelle muss zwischen 0 und 1 liegen, angegeben ist {schwelle}.")
    return np.asarray(dichte, dtype=np.float64) >= schwelle


def miss_mindestgroesse(
    dichte: np.ndarray,
    gitter: Gitter,
    schwelle: float = SCHWELLE,
    verfeinerung: int = VERFEINERUNG,
) -> Messung:
    """Misst die Mindestgroesse je Schicht am binarisierten Dichtefeld.

    Args:
        dichte: Volles Dichtefeld, Form (nel,) oder (nelz, nely, nelx).
        gitter: Das Voxelgitter.
        schwelle: Ab welcher Dichte ein Voxel als Material gilt.
        verfeinerung: Wie fein die Schicht vor der Distanztransformation
            abgetastet wird.

    Returns:
        Die Messung mit dem kleinsten Durchmesser und allen Merkmalen.

    Raises:
        ValueError: wenn nach der Binarisierung kein Material uebrig ist.
            Dann gibt es nichts zu messen; ein Ersatzwert waere irrefuehrend.
    """
    from scipy.ndimage import (  # noqa: PLC0415
        distance_transform_edt,
        label,
        maximum_position,
    )

    if verfeinerung < 1:
        raise ValueError(f"Die Verfeinerung muss mindestens 1 sein, angegeben ist {verfeinerung}.")
    fest = binarisiere(dichte, schwelle)
    if fest.ndim == 1:
        if fest.size != gitter.nel:
            raise ValueError(
                f"Das Dichtefeld hat {fest.size} Werte, das Gitter {gitter.nel} Elemente."
            )
        fest = fest.reshape(gitter.nelz, gitter.nely, gitter.nelx)
    elif fest.shape != (gitter.nelz, gitter.nely, gitter.nelx):
        raise ValueError(
            f"Das Dichtefeld hat die Form {fest.shape}, erwartet wird "
            f"{(gitter.nelz, gitter.nely, gitter.nelx)}."
        )
    if not fest.any():
        raise ValueError(
            "Nach der Binarisierung ist kein Material uebrig -- die Mindestgroesse ist "
            "nicht messbar. Pruefe die Schwelle und das Ergebnis der Optimierung."
        )

    h = gitter.h_mm
    fein = h / verfeinerung
    nachbarn = np.ones((3, 3), dtype=bool)  # auch ueber Ecken zusammenhaengend
    merkmale: list[Merkmal] = []

    for z in range(gitter.nelz):
        schicht = fest[z]
        if not schicht.any():
            continue
        if verfeinerung > 1:
            schicht = np.repeat(np.repeat(schicht, verfeinerung, axis=0), verfeinerung, axis=1)

        # Ausserhalb der Schicht ist kein Material; die Polsterung sorgt
        # dafuer, dass der Rand richtig als Grenze zaehlt.
        gepolstert = np.pad(schicht, 1, constant_values=False)
        abstand = distance_transform_edt(gepolstert, sampling=fein)[1:-1, 1:-1]
        # Der Abstand geht bis zum Mittelpunkt der naechsten leeren Zelle;
        # die Grenzflaeche liegt eine halbe Zelle davor.
        radius = abstand - 0.5 * fein

        marken, anzahl = label(schicht, structure=nachbarn)
        if anzahl == 0:
            continue
        nummern = list(range(1, anzahl + 1))
        orte = maximum_position(radius, labels=marken, index=nummern)
        for ort in orte:
            iy, ix = int(ort[0]), int(ort[1])
            merkmale.append(
                Merkmal(
                    schicht=z,
                    durchmesser_mm=float(max(2.0 * radius[iy, ix], 0.0)),
                    ort_mm=(
                        float(gitter.ursprung_mm[0] + (ix + 0.5) * fein),
                        float(gitter.ursprung_mm[1] + (iy + 0.5) * fein),
                        float(gitter.ursprung_mm[2] + (z + 0.5) * h),
                    ),
                )
            )

    if not merkmale:  # pragma: no cover - durch die Pruefung oben ausgeschlossen
        raise ValueError("Es wurde kein Merkmal gefunden.")
    return Messung(
        durchmesser_mm=min(m.durchmesser_mm for m in merkmale),
        merkmale=tuple(merkmale),
        verfeinerung=verfeinerung,
        unsicherheit_mm=fein,
    )


def faustregel_voxelkante(min_durchmesser_mm: float, h_mm: float) -> float:
    """Wie viele Voxelkanten passen in den Mindestdurchmesser?

    Konzept, "Voxelisierung": Die Faustregel verlangt h <= d_min / 3, also
    mindestens drei Elementkanten je Mindestdurchmesser. M2 prueft sie nach.
    """
    if not math.isfinite(h_mm) or h_mm <= 0.0:
        raise ValueError(f"Die Voxelkante muss positiv sein, angegeben ist {h_mm}.")
    if not math.isfinite(min_durchmesser_mm) or min_durchmesser_mm <= 0.0:
        raise ValueError(
            f"Der Mindestdurchmesser muss positiv sein, angegeben ist {min_durchmesser_mm}."
        )
    return min_durchmesser_mm / h_mm
