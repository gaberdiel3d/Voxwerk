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
    flaeche_mm2: float = 0.0


@dataclass(frozen=True)
class Messung:
    """Das Ergebnis der Messung ueber alle Schichten.

    `durchmesser_mm` ist der kleinste Innenkreis **irgendeines** Merkmals. Das
    kann ein zu duenner Steg des Bauteils sein -- oder ein abgesprengter
    Kruemel. Das sind zwei verschiedene Maengel, und sie werden getrennt:
    `kruemel` und `tragend`, und `unter` fragt nur die tragenden ab.

    Warum die Unterscheidung noetig ist: Ein duenner, durchgehender Steg hat
    im Dichtefeld Werte um 0,5 herum. Die Binarisierung schneidet ihn dann in
    Bruchstuecke von einem oder zwei Voxeln -- nicht weil das Bauteil dort so
    duenn waere, sondern weil die Schwelle genau durch den Steg laeuft. Wer
    das nicht trennt, misst statt der Stegbreite die Voxelkante. Genau das ist
    bei der ersten Messreihe zu M2 passiert.
    """

    durchmesser_mm: float
    merkmale: tuple[Merkmal, ...]
    verfeinerung: int
    unsicherheit_mm: float
    kruemelgrenze_mm2: float = 0.0
    kruemelgrenze_mm: float = 0.0
    """Unterhalb dieses Innenkreises gilt ein Merkmal als Krümel.

    **Eine Flächengrenze allein begrenzt die Breite nicht.** Ein Band
    von 1 x 16 Voxeln hat sechzehn Voxel Fläche und 0,75 mm
    Durchmesser; es geht damit als tragend durch und zieht
    `durchmesser_tragend_mm` auf die Aufloesung herunter -- gemessen
    wird dann die Voxelkante statt der Stegbreite, genau der Fehler,
    vor dem diese Klasse warnt.

    Null heißt: nur die Fläche entscheidet, wie vor dem 24.10.2026.
    """

    @property
    def kruemel(self) -> tuple[Merkmal, ...]:
        """Merkmale unterhalb einer der beiden Grenzen -- loses Zeug.

        Flaeche **oder** Dicke: Beides sind Anzeichen dafuer, dass hier
        die Binarisierung ein Bruchstueck erzeugt hat und nicht das
        Bauteil duenn ist.
        """
        return tuple(
            sorted(
                (m for m in self.merkmale if self._ist_kruemel(m)),
                key=lambda m: m.flaeche_mm2,
            )
        )

    def _ist_kruemel(self, merkmal: Merkmal) -> bool:
        if merkmal.flaeche_mm2 < self.kruemelgrenze_mm2:
            return True
        return self.kruemelgrenze_mm > 0.0 and merkmal.durchmesser_mm < self.kruemelgrenze_mm

    @property
    def tragend(self) -> tuple[Merkmal, ...]:
        """Merkmale, die gross genug sind, um zum Bauteil zu gehoeren."""
        return tuple(m for m in self.merkmale if not self._ist_kruemel(m))

    @property
    def durchmesser_tragend_mm(self) -> float:
        """Kleinster Innenkreis unter den tragenden Merkmalen."""
        tragend = self.tragend
        if not tragend:
            raise ValueError(
                "Kein Merkmal liegt über der Krümelgrenze -- das Ergebnis besteht nur aus "
                "losen Bruchstücken. Prüfe Zielmasse und Mindestdurchmesser."
            )
        return min(m.durchmesser_mm for m in tragend)

    def unter(self, grenze_mm: float) -> tuple[Merkmal, ...]:
        """Tragende Merkmale unter der angegebenen Grenze, kleinste zuerst.

        Die Unsicherheit der Messung wird zugunsten des Bauteils
        beruecksichtigt: Gemeldet wird nur, was auch mit dem Messfehler noch
        zu klein ist. Kruemel bleiben aussen vor; sie stehen in `kruemel`.
        """
        zu_klein = [m for m in self.tragend if m.durchmesser_mm + self.unsicherheit_mm < grenze_mm]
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
    kruemelgrenze_mm2: float = 0.0,
    kruemelgrenze_mm: float = 0.0,
) -> Messung:
    """Misst die Mindestgroesse je Schicht am binarisierten Dichtefeld.

    Args:
        dichte: Volles Dichtefeld, Form (nel,) oder (nelz, nely, nelx).
        gitter: Das Voxelgitter.
        schwelle: Ab welcher Dichte ein Voxel als Material gilt.
        verfeinerung: Wie fein die Schicht vor der Distanztransformation
            abgetastet wird.
        kruemelgrenze_mm2: Ab welcher Flaeche ein Merkmal als tragend gilt.
            Ohne Angabe zaehlt jedes Merkmal als tragend. Ein brauchbarer Wert
            ist die Flaeche von vier Voxeln (`4 * h**2`): Weniger als vier
            Voxel in einer Schicht sind bei dieser Aufloesung kein Bauteil,
            sondern loses Zeug oder ein Bruchstueck der Binarisierung.
        kruemelgrenze_mm: Unterhalb dieses Innenkreises gilt ein Merkmal
            ebenfalls als Kruemel. Ein brauchbarer Wert ist die Voxelkante:
            Was duenner ist als ein Voxel, ist keine Messung, sondern
            Aufloesung.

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
            "Nach der Binarisierung ist kein Material übrig -- die Mindestgröße ist "
            "nicht messbar. Prüfe die Schwelle und das Ergebnis der Optimierung."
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
        zellen = np.bincount(marken.ravel(), minlength=anzahl + 1)[1:]
        for ort, anzahl_zellen in zip(orte, zellen, strict=True):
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
                    flaeche_mm2=float(anzahl_zellen) * fein * fein,
                )
            )

    if not merkmale:  # pragma: no cover - durch die Pruefung oben ausgeschlossen
        raise ValueError("Es wurde kein Merkmal gefunden.")
    return Messung(
        durchmesser_mm=min(m.durchmesser_mm for m in merkmale),
        merkmale=tuple(merkmale),
        verfeinerung=verfeinerung,
        unsicherheit_mm=fein,
        kruemelgrenze_mm2=float(kruemelgrenze_mm2),
        kruemelgrenze_mm=float(kruemelgrenze_mm),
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
