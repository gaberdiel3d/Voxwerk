"""Mindestdurchmesser am fertigen Netz messen, Schicht fuer Schicht.

Konzept, "Nachbearbeitung": "Netzpruefung (wasserdicht, Mindestdurchmesser je
Schicht per 2D-Distanztransformation: Merkmale, deren groesster Innenkreis
unter dem Mindestdurchmesser liegt, werden mit Ort gemeldet)."

**Warum das genauer ist als die Messung am Voxelgitter.** In `design/`
misst die Engine schon waehrend der Optimierung, dort aber auf dem
Voxelgitter: Die Distanztransformation tastet Zellmittelpunkte ab, und der
Fehler betraegt bis zu einer Voxelkante geteilt durch die Verfeinerung. Hier
liegt ein echtes Polygon vor, und `shapely` rechnet den groessten Innenkreis
exakt. Am Rechteck 10 x 4 mm kommt genau 4,0 mm heraus.

Gemessen wird in der **Schichtebene**, also senkrecht zur Druckrichtung z.
Das ist die Richtung, in der ein zu duenner Steg beim Drucken scheitert: Er
besteht dann aus zu wenigen Extrusionsbahnen und haelt nicht.

Die Schichtmitten werden geschnitten, nicht die Schichtgrenzen. Ein Schnitt
genau auf einer waagerechten Flaeche des Netzes trifft diese Flaeche
vollflaechig und liefert kein brauchbares Polygon.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Schichtmerkmal:
    """Ein zusammenhaengendes Materialgebiet in einer Druckschicht."""

    schicht: int
    z_mm: float
    durchmesser_mm: float
    ort_mm: tuple[float, float, float]
    flaeche_mm2: float


@dataclass(frozen=True)
class Schichtmessung:
    """Das Ergebnis ueber alle Schichten.

    Wie bei der Messung am Voxelgitter werden zwei verschiedene Maengel
    getrennt: zu duenne Stege (`tragend`) und abgesprengte Bruchstuecke
    (`kruemel`). Wer sie in eine Zahl wirft, misst am Ende die Aufloesung
    statt der Stegbreite.
    """

    durchmesser_mm: float
    merkmale: tuple[Schichtmerkmal, ...]
    schichthoehe_mm: float
    kruemelgrenze_mm2: float = 0.0

    @property
    def anzahl_schichten(self) -> int:
        """Zahl der Schichten, in denen Material gefunden wurde."""
        return len({m.schicht for m in self.merkmale})

    @property
    def kruemel(self) -> tuple[Schichtmerkmal, ...]:
        """Merkmale unterhalb der Kruemelgrenze -- loses Zeug, kein Bauteil."""
        return tuple(
            sorted(
                (m for m in self.merkmale if m.flaeche_mm2 < self.kruemelgrenze_mm2),
                key=lambda m: m.flaeche_mm2,
            )
        )

    @property
    def tragend(self) -> tuple[Schichtmerkmal, ...]:
        """Merkmale, die gross genug sind, um zum Bauteil zu gehoeren."""
        return tuple(m for m in self.merkmale if m.flaeche_mm2 >= self.kruemelgrenze_mm2)

    @property
    def durchmesser_tragend_mm(self) -> float:
        """Kleinster Innenkreis unter den tragenden Merkmalen."""
        tragend = self.tragend
        if not tragend:
            raise ValueError(
                "Kein Merkmal liegt ueber der Kruemelgrenze -- das Netz besteht nur aus "
                "losen Bruchstuecken."
            )
        return min(m.durchmesser_mm for m in tragend)

    def unter(self, grenze_mm: float) -> tuple[Schichtmerkmal, ...]:
        """Tragende Merkmale unter der Grenze, kleinste zuerst.

        Das Konzept verlangt, sie "mit Ort" zu melden -- deshalb traegt jedes
        Merkmal seine Lage mit.
        """
        zu_klein = [m for m in self.tragend if m.durchmesser_mm < grenze_mm]
        return tuple(sorted(zu_klein, key=lambda m: m.durchmesser_mm))


def _innenkreis(polygon, genauigkeit_mm: float):
    """Mittelpunkt und Radius des groessten Innenkreises eines Polygons."""
    import shapely

    strecke = shapely.maximum_inscribed_circle(polygon, tolerance=genauigkeit_mm)
    mitte = strecke.coords[0]
    return (float(mitte[0]), float(mitte[1])), float(strecke.length)


def miss_am_netz(
    netz,
    schichthoehe_mm: float,
    kruemelgrenze_mm2: float = 0.0,
    genauigkeit_mm: float = 0.0,
) -> Schichtmessung:
    """Misst den kleinsten Innenkreis je Druckschicht am fertigen Netz.

    Args:
        netz: Das fertige Bauteil als `trimesh.Trimesh`, in Millimetern, mit
            z als Druckrichtung.
        schichthoehe_mm: Die Schichthoehe des Druckers.
        kruemelgrenze_mm2: Ab welcher Flaeche ein Merkmal als tragend gilt.
            Ohne Angabe zaehlt jedes Merkmal als tragend.
        genauigkeit_mm: Toleranz der Innenkreissuche. Ohne Angabe ein
            Tausendstel der Schichthoehe.

    Raises:
        ValueError: wenn die Schichthoehe nicht positiv ist oder kein einziger
            Schnitt Material trifft.
    """
    if not math.isfinite(schichthoehe_mm) or schichthoehe_mm <= 0.0:
        raise ValueError(f"Die Schichthoehe muss positiv sein, angegeben ist {schichthoehe_mm}.")
    if len(netz.faces) == 0:
        raise ValueError("Das Netz hat keine Dreiecke -- da ist nichts zu messen.")
    toleranz = genauigkeit_mm if genauigkeit_mm > 0.0 else schichthoehe_mm / 1000.0

    unten, oben = float(netz.bounds[0][2]), float(netz.bounds[1][2])
    anzahl = max(1, int(math.floor((oben - unten) / schichthoehe_mm)))
    merkmale: list[Schichtmerkmal] = []

    for i in range(anzahl):
        # Die Schichtmitte schneiden, nicht die Grenze: Ein Schnitt genau auf
        # einer waagerechten Flaeche des Netzes liefert kein Polygon.
        z = unten + (i + 0.5) * schichthoehe_mm
        schnitt = netz.section(plane_origin=[0.0, 0.0, z], plane_normal=[0.0, 0.0, 1.0])
        if schnitt is None:
            continue
        eben, nach_3d = schnitt.to_2D()
        for polygon in eben.polygons_full:
            if polygon.is_empty or polygon.area <= 0.0:
                continue
            (x, y), radius = _innenkreis(polygon, toleranz)
            ort = nach_3d @ np.array([x, y, 0.0, 1.0])
            merkmale.append(
                Schichtmerkmal(
                    schicht=i,
                    z_mm=z,
                    durchmesser_mm=2.0 * radius,
                    ort_mm=(float(ort[0]), float(ort[1]), float(ort[2])),
                    flaeche_mm2=float(polygon.area),
                )
            )

    if not merkmale:
        raise ValueError(
            "Kein Schnitt durch das Netz hat Material getroffen. Liegt die Druckrichtung "
            "wirklich auf z, und ist das Netz geschlossen?"
        )
    return Schichtmessung(
        durchmesser_mm=min(m.durchmesser_mm for m in merkmale),
        merkmale=tuple(merkmale),
        schichthoehe_mm=float(schichthoehe_mm),
        kruemelgrenze_mm2=float(kruemelgrenze_mm2),
    )


# --------------------------------------------------------------------------- #
# Zu duenne Stellen finden
# --------------------------------------------------------------------------- #

# Die Oeffnung mit einer Scheibe vom Halbmesser d/2 verwirft auch eine Wand von
# **genau** d_min: Die Erosion schrumpft sie auf eine Linie ohne Flaeche, und
# die Aufweitung holt nichts zurueck. Deshalb wird um ein Tausendstel weniger
# erodiert.
OEFFNUNG_TOLERANZ = 1e-3

# Wie fein die Scheibe als Vieleck angenaehert wird (Segmente je Viertelkreis).
OEFFNUNG_SEGMENTE = 32

# **Scharfe statt runder Ecken beim Aufweiten.** Mit runden Ecken laesst die
# Oeffnung auch an einem dicken Koerper etwas stehen -- an einem 40 mm langen
# Streifen von 3 mm Breite waren das 1,9 mm^2 an den abgerundeten Enden, und
# das bei einer Wand, die das Mass genau einhaelt. Es braeuchte dann eine
# Flaechenschranke, um echte Engstellen von diesen Resten zu trennen, und die
# waere geraten. Mit scharfen Ecken bleibt in genau denselben Faellen
# **nichts** stehen:
#
#   Streifenbreite   runde Ecken   scharfe Ecken
#            4,0 mm     1,93 mm^2       0,00 mm^2
#            3,0 mm     1,93 mm^2       0,00 mm^2
#            2,9 mm   116,00 mm^2     116,00 mm^2
#            2,0 mm    80,00 mm^2      80,00 mm^2
#
# Die Trennung ist damit exakt statt nur deutlich.
OEFFNUNG_ECKEN = "mitre"
OEFFNUNG_ECKENGRENZE = 8.0

# Nur noch gegen Rundungsreste: Ein aus einem Dreiecksnetz geschnittenes
# Polygon hat viele fast gerade Ecken, an denen Splitter von Bruchteilen eines
# Quadratmillimeters entstehen koennen.
SPLITTERANTEIL = 1e-3


@dataclass(frozen=True)
class DuenneStelle:
    """Ein Gebiet einer Schicht, das duenner ist als der Mindestdurchmesser."""

    schicht: int
    z_mm: float
    flaeche_mm2: float
    ort_mm: tuple[float, float, float]


def finde_duenne_stellen(
    netz,
    schichthoehe_mm: float,
    min_durchmesser_mm: float,
    mindestflaeche_mm2: float | None = None,
) -> tuple[DuenneStelle, ...]:
    """Sucht je Schicht die Gebiete, die duenner sind als der Mindestdurchmesser.

    **Warum das nicht dasselbe ist wie `miss_am_netz`.** Dort wird je
    Zusammenhangsgebiet der groesste Innenkreis bestimmt -- so steht es im
    Konzept. Das beschreibt die Groesse eines Merkmals, findet aber keine
    duenne Stelle **an** einem dicken Koerper: Ein L-Profil mit 20 x 5 mm
    Schenkel und einem nur 3 mm breiten zweiten Schenkel meldet einen
    Innenkreis von 5,05 mm, obwohl 3 mm die eigentliche Engstelle sind. Und
    genau so sehen Optimierungsergebnisse aus -- duenne Streben an dicken
    Knoten, alles ein Zusammenhangsgebiet.

    Gesucht wird deshalb mit der **morphologischen Oeffnung**: Was eine
    Scheibe vom Durchmesser d_min beim Darueberrollen nicht erreicht, ist
    duenner als d_min. Nachgemessen an einem 40 mm langen Streifen bei
    d_min = 3 mm: Ab einer Breite von 3,0 mm bleibt **nichts** stehen, bei
    2,9 mm dagegen 116 mm^2 -- die Trennung ist exakt, nicht nur deutlich.
    Warum dafuer scharfe Ecken noetig sind, steht bei `OEFFNUNG_ECKEN`.

    Args:
        netz: Das fertige Bauteil als `trimesh.Trimesh`, z ist Druckrichtung.
        schichthoehe_mm: Die Schichthoehe des Druckers.
        min_durchmesser_mm: Der geforderte kleinste Durchmesser.
        mindestflaeche_mm2: Ab welcher Flaeche ein Rest gemeldet wird. Ohne
            Angabe ein Tausendstel von d_min^2 -- das faengt nur
            Rundungssplitter ab, denn mit scharfen Ecken bleibt an einer
            ausreichend dicken Wand gar nichts stehen.

    Returns:
        Die zu duennen Stellen, groesste zuerst. Leer heisst: Das Bauteil
        haelt den Mindestdurchmesser ueberall ein.
    """
    import numpy as _np

    if not math.isfinite(min_durchmesser_mm) or min_durchmesser_mm <= 0.0:
        raise ValueError(
            f"Der Mindestdurchmesser muss positiv sein, angegeben ist {min_durchmesser_mm}."
        )
    if not math.isfinite(schichthoehe_mm) or schichthoehe_mm <= 0.0:
        raise ValueError(f"Die Schichthoehe muss positiv sein, angegeben ist {schichthoehe_mm}.")
    if len(netz.faces) == 0:
        raise ValueError("Das Netz hat keine Dreiecke -- da ist nichts zu messen.")

    grenze = (
        mindestflaeche_mm2
        if mindestflaeche_mm2 is not None
        else SPLITTERANTEIL * min_durchmesser_mm**2
    )
    halbmesser = 0.5 * min_durchmesser_mm * (1.0 - OEFFNUNG_TOLERANZ)
    form = {
        "quad_segs": OEFFNUNG_SEGMENTE,
        "join_style": OEFFNUNG_ECKEN,
        "mitre_limit": OEFFNUNG_ECKENGRENZE,
    }

    unten, oben = float(netz.bounds[0][2]), float(netz.bounds[1][2])
    anzahl = max(1, int(math.floor((oben - unten) / schichthoehe_mm)))
    stellen: list[DuenneStelle] = []

    for i in range(anzahl):
        z = unten + (i + 0.5) * schichthoehe_mm
        schnitt = netz.section(plane_origin=[0.0, 0.0, z], plane_normal=[0.0, 0.0, 1.0])
        if schnitt is None:
            continue
        eben, nach_3d = schnitt.to_2D()
        for polygon in eben.polygons_full:
            if polygon.is_empty or polygon.area <= 0.0:
                continue
            geoeffnet = polygon.buffer(-halbmesser, **form).buffer(halbmesser, **form)
            rest = polygon.difference(geoeffnet)
            if rest.is_empty:
                continue
            teile = getattr(rest, "geoms", [rest])
            for teil in teile:
                if teil.is_empty or teil.area < grenze:
                    continue
                mitte = teil.representative_point()
                ort = nach_3d @ _np.array([mitte.x, mitte.y, 0.0, 1.0])
                stellen.append(
                    DuenneStelle(
                        schicht=i,
                        z_mm=z,
                        flaeche_mm2=float(teil.area),
                        ort_mm=(float(ort[0]), float(ort[1]), float(ort[2])),
                    )
                )
    return tuple(sorted(stellen, key=lambda s: -s.flaeche_mm2))
