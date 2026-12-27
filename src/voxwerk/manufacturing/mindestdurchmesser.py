# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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
from collections.abc import Callable
from dataclasses import dataclass
from typing import NamedTuple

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
    def kruemel(self):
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

    def _ist_kruemel(self, merkmal) -> bool:
        if merkmal.flaeche_mm2 < self.kruemelgrenze_mm2:
            return True
        return self.kruemelgrenze_mm > 0.0 and merkmal.durchmesser_mm < self.kruemelgrenze_mm

    @property
    def tragend(self) -> tuple[Schichtmerkmal, ...]:
        """Merkmale, die gross genug sind, um zum Bauteil zu gehoeren."""
        return tuple(m for m in self.merkmale if not self._ist_kruemel(m))

    @property
    def durchmesser_tragend_mm(self) -> float:
        """Kleinster Innenkreis unter den tragenden Merkmalen."""
        tragend = self.tragend
        if not tragend:
            raise ValueError(
                "Kein Merkmal liegt über der Krümelgrenze -- das Netz besteht nur aus "
                "losen Bruchstücken."
            )
        return min(m.durchmesser_mm for m in tragend)

    def unter(self, grenze_mm: float) -> tuple[Schichtmerkmal, ...]:
        """Tragende Merkmale unter der Grenze, kleinste zuerst.

        Das Konzept verlangt, sie "mit Ort" zu melden -- deshalb traegt jedes
        Merkmal seine Lage mit.
        """
        zu_klein = [m for m in self.tragend if m.durchmesser_mm < grenze_mm]
        return tuple(sorted(zu_klein, key=lambda m: m.durchmesser_mm))


INNENKREIS_GENAUIGKEIT_ANTEIL = 1.0 / 20.0
"""Toleranz der Innenkreissuche in `miss_am_netz`, als Anteil der Schichthöhe (0,2 mm: 0,01 mm).

Bis zum 29.11.2026 ein Tausendstel (0,0002 mm); am Fontblock kostete das 19,5 s für 604
Innenkreise, mit 0,01 mm 3,0 s. Die Messung ist Auskunft (kleinster tragender Durchmesser,
Krümel); die Prüfung "zu dünn" (`finde_dünne_stellen`) hängt nicht daran. [A] -- 0,01 mm
ist eine halbe Hundertstel unter dem, was der Bericht nennt (zwei Nachkommastellen)."""


class Schichtschnitt(NamedTuple):
    """Ein Schnitt durch das Netz in der Mitte einer Druckschicht (`schichtschnitte`)."""

    schicht: int
    z_mm: float
    polygone: list
    """Die Flächen des Schnitts (shapely), in der Ebene."""
    nach_3d: np.ndarray
    """Die Abbildung der Ebene zurück in den Raum (4 x 4)."""


SCHNITT_VERSATZ_MM = 1e-4
"""Die Schnitthöhe liegt so viel über der Schichtmitte. Runde CAD-Maße treffen die Schichtmitte
sonst genau (Fontblock: Bohrungsunterkante bei z = 7,5 mm), und der Schnitt durch eine Tangente
lieferte nur die halbe Fläche (71 statt 120 mm²; Messung 02.12.2026). Der Versatz macht den Fall nur
seltener; vollständig wird die Fläche durch `schnittflaechen`. [A]"""

SPLITTER_MM2 = 1e-6
"""Kleinere Stücke eines zerlegten Umrisses sind Rundung und fallen weg. [A]"""


def schnittflaechen(pfad) -> list:
    """Die Flächen (shapely) eines ebenen Schnitts (`Path2D`), auch wenn sich ein Umriss berührt.

    An der Tangente einer Bohrung berührt sich ein Umriss selbst (eine Acht). trimesh behält davon
    nur das größte Stück; am Fontblock fehlten so 49 mm² bei z = 7,5001 mm, und die Schicht darüber
    galt als Insel in der Luft (27.12.2026). Hier bleibt jedes Stück. Innen liegt, was von einer
    ungeraden Zahl von Umrissen umschlossen ist; Löcher bleiben damit Löcher.
    """
    import shapely

    umrisse = [
        shapely.Polygon(u) for u in pfad.discrete if len(u) >= 4 and np.allclose(u[0], u[-1])
    ]
    if all(u.is_valid for u in umrisse):
        return list(pfad.polygons_full)
    flaeche = shapely.Polygon()
    for umriss in umrisse:
        flaeche = flaeche.symmetric_difference(shapely.make_valid(umriss))
    return [
        teil
        for teil in shapely.get_parts(flaeche)
        if teil.geom_type == "Polygon" and teil.area > SPLITTER_MM2
    ]


def schichtschnitte(netz, schichthoehe_mm: float) -> list[Schichtschnitt]:
    """Das Netz einmal in Schichten geschnitten, fuer `miss_am_netz` und `finde_duenne_stellen`.

    Beide brauchen dieselben Schnitte; jede schnitt bis zum 29.11.2026 selbst (Fontblock:
    3,5 s je Durchgang). Geschnitten wird die Schichtmitte, nicht die Grenze: Ein Schnitt genau
    auf einer waagerechten Flaeche des Netzes liefert kein Polygon. Schichten ohne Material
    fehlen in der Liste.

    Raises:
        ValueError: wenn die Schichthoehe nicht positiv ist oder das Netz keine Dreiecke hat.
    """
    if not math.isfinite(schichthoehe_mm) or schichthoehe_mm <= 0.0:
        raise ValueError(f"Die Schichthöhe muss positiv sein, angegeben ist {schichthoehe_mm}.")
    if len(netz.faces) == 0:
        raise ValueError("Das Netz hat keine Dreiecke -- da ist nichts zu messen.")
    unten, oben = float(netz.bounds[0][2]), float(netz.bounds[1][2])
    anzahl = max(1, int(math.floor((oben - unten) / schichthoehe_mm)))
    schnitte: list[Schichtschnitt] = []
    for i in range(anzahl):
        z = unten + (i + 0.5) * schichthoehe_mm + SCHNITT_VERSATZ_MM
        schnitt = netz.section(plane_origin=[0.0, 0.0, z], plane_normal=[0.0, 0.0, 1.0])
        if schnitt is None:
            continue
        eben, nach_3d = schnitt.to_2D()
        schnitte.append(Schichtschnitt(i, z, schnittflaechen(eben), np.asarray(nach_3d)))
    return schnitte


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
    kruemelgrenze_mm: float = 0.0,
    genauigkeit_mm: float = 0.0,
    schnitte: list[Schichtschnitt] | None = None,
) -> Schichtmessung:
    """Misst den kleinsten Innenkreis je Druckschicht am fertigen Netz.

    Args:
        netz: Das fertige Bauteil als `trimesh.Trimesh`, in Millimetern, mit
            z als Druckrichtung.
        schichthoehe_mm: Die Schichthoehe des Druckers.
        kruemelgrenze_mm2: Ab welcher Flaeche ein Merkmal als tragend gilt.
        kruemelgrenze_mm: Ab welchem Innenkreis ein Merkmal als tragend gilt.
            Eine Flaechengrenze allein laesst ein ein Voxel breites Band
            durchgehen.
            Ohne Angabe zaehlt jedes Merkmal als tragend.
        genauigkeit_mm: Toleranz der Innenkreissuche. Ohne Angabe
            `INNENKREIS_GENAUIGKEIT_ANTEIL` der Schichthoehe.
        schnitte: Die Schnitte aus `schichtschnitte`, wenn schon gerechnet.

    Raises:
        ValueError: wenn die Schichthoehe nicht positiv ist oder kein einziger
            Schnitt Material trifft.
    """
    if not math.isfinite(schichthoehe_mm) or schichthoehe_mm <= 0.0:
        raise ValueError(f"Die Schichthöhe muss positiv sein, angegeben ist {schichthoehe_mm}.")
    if len(netz.faces) == 0:
        raise ValueError("Das Netz hat keine Dreiecke -- da ist nichts zu messen.")
    toleranz = (
        genauigkeit_mm if genauigkeit_mm > 0.0 else schichthoehe_mm * INNENKREIS_GENAUIGKEIT_ANTEIL
    )
    if schnitte is None:
        schnitte = schichtschnitte(netz, schichthoehe_mm)
    merkmale: list[Schichtmerkmal] = []

    for i, z, polygone, nach_3d in schnitte:
        for polygon in polygone:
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
        kruemelgrenze_mm=float(kruemelgrenze_mm),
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
# Bei 32 Segmenten weicht die Restflaeche an Gestalten mit geschlossener
# Loesung um 0,04 Prozent ab -- das ist die Vieleck-Naeherung der Boegen.
OEFFNUNG_SEGMENTE = 32

# **Runde Ecken, nicht spitze -- das ist die Definition, keine Einstellung.**
# Die Oeffnung ist die Vereinigung aller Scheiben mit Halbmesser R, die ganz im
# Koerper liegen; sie entsteht als Erosion und dann Dilatation. An einer
# **konvexen** Ecke des Koerpers treffen sich die nach innen versetzten Kanten
# in einem Punkt -- da sind rund und spitz gleich. An einer **einspringenden**
# Ecke laufen sie auseinander: Der Rand der Erosion ist dort ein Kreisbogen mit
# Halbmesser R um die Ecke. Das leistet `round`, und `mitre` leistet es nicht.
#
# Hier stand bis zum 13.10.2026 `mitre` mit Grenze 8, mit der Begruendung, dass
# dann an einer ausreichend dicken Wand **nichts** stehen bleibt. Das Ziel war
# richtig gedacht und das Mittel falsch. Nachgerechnet gegen Gestalten mit
# geschlossener Loesung (R = 3 mm, 64 Segmente), Restflaeche in mm^2:
#
#   Gestalt                          erwartet      rund     spitz
#   Rechteck 40 x 20                   7,7257    7,7285    0,0000
#   Rechteck 8 x 8                     7,7257    7,7285    0,0000
#   Scheibe r = 5                      0,0000    0,0003    0,0000
#   Streifen 40 x 5,9                236,0000  236,0000  236,0000
#   L-Profil, Schenkel 20 mm           9,6571    9,6606    0,0000
#
# `mitre` laesst den **richtigen** Eckenrest verschwinden und erzeugt dafuer an
# anderer Stelle einen falschen: Am Testteil entfernte die Erosion damit einen
# Punkt, der 3,219 mm vom Rand weg war, obwohl mit 2,997 mm erodiert wurde. Das
# darf eine Erosion nicht. Einzelheiten in `befunde.md`, "Der erste Lauf mit
# dem neuen Befehl".
OEFFNUNG_ECKEN = "round"

# **Der Eckenrest ist keine Stoerung, sondern die Einheit der Schranke.** An
# einer rechtwinkligen Ecke erreicht keine Scheibe mit Halbmesser R, die ganz
# im Koerper liegt, das Eckquadrat vollstaendig; es bleiben `(1 - pi/4) * R^2`
# stehen. Das ist richtig und nicht zu vermeiden -- eine scharfe Ecke **ist**
# schmaler als d_min. Jedes aus einem Dreiecksnetz geschnittene Polygon hat
# davon unzaehlige, und ohne Schranke stehen sie alle im Bericht.
#
# Die Voreinstellung ist deshalb der Rest eines **ganzen** rechtwinkligen
# Endes, also vier Ecken. Eine einzelne Ecke liegt damit um den Faktor vier
# darunter und wird nicht gemeldet, eine echte Engstelle liegt darueber. Die
# Zahl ist hergeleitet und nicht geraten -- und sie ist genau die 1,93 mm^2,
# die in der alten Begruendung fuer die spitzen Ecken als Stoerung auftauchte
# (vier Ecken bei R = 1,5 mm).
#
# **Es bleibt eine Meldeschranke und ist keine Aussage ueber Richtigkeit.** Wer
# jede Ecke sehen will, setzt `mindestflaeche_mm2` klein.
ECKENREST_ANTEIL = 1.0 - math.pi / 4.0


@dataclass(frozen=True)
class DuenneStelle:
    """Ein Gebiet einer Schicht, das duenner ist als der Mindestdurchmesser."""

    schicht: int
    z_mm: float
    flaeche_mm2: float
    ort_mm: tuple[float, float, float]


@dataclass(frozen=True)
class Duennebefund:
    """Was die Suche ueber das ganze Netz sagt.

    **Warum die geschnittene Flaeche mitkommt und nicht nur die Stellen.** Die
    Zahl der Meldungen waechst mit der Zahl der Schnitte: Am Testteil waren es
    932 bei 0,2 mm Schichthoehe, 177 bei 1,0 mm und 85 bei 2,0 mm. Eine
    absolute Anzahl sagt damit etwas ueber die Abtastung und nichts ueber das
    Bauteil. Der **Anteil** der zu duennen Flaeche an der geschnittenen Flaeche
    haengt nicht an der Schichthoehe und gehoert deshalb in den Bericht.
    """

    stellen: tuple[DuenneStelle, ...]
    schichten: int
    schnitt_flaeche_mm2: float
    min_durchmesser_mm: float
    mindestflaeche_mm2: float
    stellen_geschuetzt: tuple[DuenneStelle, ...] = ()
    """Dünne Stellen **in geschützten Zonen**: vom Nutzer so gewählt, nicht vom
    Optimierer geformt. Sie zählen nicht zu `stellen`, `anteil` und `in_ordnung`,
    stehen aber im Bericht."""

    stellen_kante: tuple[DuenneStelle, ...] = ()
    """Anfangs- und Endkanten (Nutzerentscheidung 01.12.2026, Regel bei `_Kantenregel`): die ersten
    Schichten einer Unterseite unter dem Überhangwinkel oder die letzten einer Oberseite. Sie zählen
    nicht zu `stellen`, `anteil` und `in_ordnung`, stehen aber als Hinweis im Bericht."""

    @property
    def flaeche_kante_mm2(self) -> float:
        """Dünne Fläche an Anfangs- und Endkanten, über alle Schichten summiert."""
        return sum(s.flaeche_mm2 for s in self.stellen_kante)

    @property
    def flaeche_geschuetzt_mm2(self) -> float:
        """Dünne Fläche in geschützten Zonen, über alle Schichten summiert."""
        return sum(s.flaeche_mm2 for s in self.stellen_geschuetzt)

    @property
    def in_ordnung(self) -> bool:
        """Keine gemeldete Stelle."""
        return not self.stellen

    @property
    def flaeche_mm2(self) -> float:
        """Gemeldete zu duenne Flaeche, ueber alle Schichten summiert."""
        return sum(s.flaeche_mm2 for s in self.stellen)

    @property
    def anteil(self) -> float:
        """Gemeldete Flaeche an der geschnittenen Flaeche.

        Null heisst: Keine Stelle liegt ueber der Meldeschranke.
        """
        if self.schnitt_flaeche_mm2 <= 0.0:
            return 0.0
        return self.flaeche_mm2 / self.schnitt_flaeche_mm2


def finde_duenne_stellen(
    netz,
    schichthoehe_mm: float,
    min_durchmesser_mm: float,
    mindestflaeche_mm2: float | None = None,
    geschuetzt: Callable[[np.ndarray], np.ndarray] | None = None,
    schnitte: list[Schichtschnitt] | None = None,
    kantenwinkel_grad: float | None = None,
) -> Duennebefund:
    """Sucht je Schicht die Gebiete, die duenner sind als der Mindestdurchmesser.

    **Warum das nicht dasselbe ist wie `miss_am_netz`.** Dort wird je
    Zusammenhangsgebiet der groesste Innenkreis bestimmt -- so steht es im
    Konzept. Das beschreibt die Groesse eines Merkmals, findet aber keine
    duenne Stelle **an** einem dicken Koerper: Ein L-Profil mit 20 x 5 mm
    Schenkel und einem nur 3 mm breiten zweiten Schenkel meldet einen
    Innenkreis von 5,05 mm, obwohl 3 mm die eigentliche Engstelle sind. Und
    genau so sehen Optimierungsergebnisse aus -- duenne Streben an dicken
    Knoten, alles ein Zusammenhangsgebiet.

    Gesucht wird mit der **morphologischen Oeffnung**: Was eine Scheibe vom
    Durchmesser d_min beim Darueberrollen nicht erreicht, ist duenner als
    d_min. Nachgemessen an einem 40 mm langen Streifen bei d_min = 3 mm: Ab
    einer Breite von 3,0 mm wird **nichts** gemeldet, bei 2,9 mm dagegen
    116 mm^2 -- die Trennung ist exakt, nicht nur deutlich. Warum die Ecken
    rund sein muessen und was die Schranke damit zu tun hat, steht bei
    `OEFFNUNG_ECKEN` und `ECKENREST_ANTEIL`.

    Args:
        netz: Das fertige Bauteil als `trimesh.Trimesh`, z ist Druckrichtung.
        schichthoehe_mm: Die Schichthoehe des Druckers.
        min_durchmesser_mm: Der geforderte kleinste Durchmesser.
        mindestflaeche_mm2: Ab welcher Flaeche eine Stelle gemeldet wird. Ohne
            Angabe der Rest eines ganzen rechtwinkligen Endes,
            `4 * (1 - pi/4) * R^2` -- siehe `ECKENREST_ANTEIL`.
        geschuetzt: Optional. Nimmt Punkte `(n, 3)` in mm (Druckkoordinaten) und
            gibt je Punkt zurueck, ob er in einer geschuetzten Zone liegt. Dort
            gefundene Stellen kommen in `stellen_geschuetzt` und zaehlen nicht
            als Mangel.
        schnitte: Die Schnitte aus `schichtschnitte`, wenn schon gerechnet.
        kantenwinkel_grad: Der wirksame Überhangwinkel (ab der Druckrichtung) für die
            Kantenregel (`_Kantenregel`). Ohne Angabe gibt es keine Kantenregel: jede Stelle zählt.

    Returns:
        Der Befund: die Stellen, groesste zuerst, dazu die geschnittene Flaeche
        fuer den Anteil. `in_ordnung` heisst: Das Bauteil haelt den
        Mindestdurchmesser ueberall ein, soweit die Schranke reicht.

    Raises:
        ValueError: bei unsinnigen Vorgaben.
    """
    import numpy as _np

    if not math.isfinite(min_durchmesser_mm) or min_durchmesser_mm <= 0.0:
        raise ValueError(
            f"Der Mindestdurchmesser muss positiv sein, angegeben ist {min_durchmesser_mm}."
        )
    if not math.isfinite(schichthoehe_mm) or schichthoehe_mm <= 0.0:
        raise ValueError(f"Die Schichthöhe muss positiv sein, angegeben ist {schichthoehe_mm}.")
    if len(netz.faces) == 0:
        raise ValueError("Das Netz hat keine Dreiecke -- da ist nichts zu messen.")

    halbmesser = 0.5 * min_durchmesser_mm * (1.0 - OEFFNUNG_TOLERANZ)
    if mindestflaeche_mm2 is None:
        grenze = 4.0 * ECKENREST_ANTEIL * halbmesser**2
    elif not math.isfinite(mindestflaeche_mm2) or mindestflaeche_mm2 < 0.0:
        raise ValueError(
            f"Die Mindestfläche darf nicht negativ sein, angegeben ist {mindestflaeche_mm2}."
        )
    else:
        grenze = float(mindestflaeche_mm2)
    form = {"quad_segs": OEFFNUNG_SEGMENTE, "join_style": OEFFNUNG_ECKEN}
    if kantenwinkel_grad is not None and not (0.0 < kantenwinkel_grad < 90.0):
        raise ValueError(
            "Der Winkel der Kantenregel muss zwischen 0 und 90 Grad liegen (ausschließlich), "
            f"angegeben ist {kantenwinkel_grad}."
        )
    # Je Schicht Material und dünner Rest in **gemeinsamen** Koordinaten (Druck-x, Druck-y);
    # `to_2D` legt jede Schicht in ein eigenes ebenes System. Nur für die Kantenregel.
    material: dict[int, object] = {}
    duenn: dict[int, object] = {}
    kandidaten: list[tuple[DuenneStelle, object]] = []

    stellen: list[DuenneStelle] = []
    stellen_gesch: list[DuenneStelle] = []
    geschnitten = 0.0
    schichten = 0

    if schnitte is None:
        schnitte = schichtschnitte(netz, schichthoehe_mm)
    for i, z, polygone, nach_3d in schnitte:
        getroffen = False
        for polygon in polygone:
            if polygon.is_empty or polygon.area <= 0.0:
                continue
            getroffen = True
            geschnitten += float(polygon.area)
            geoeffnet = polygon.buffer(-halbmesser, **form).buffer(halbmesser, **form)
            rest = polygon.difference(geoeffnet)
            if kantenwinkel_grad is not None:
                _sammle(material, i, _global(polygon, nach_3d))
                # Nur Teilstücke über der Meldeschranke, wie bei den Meldungen unten: Die vier
                # Eckreste eines breiten Rechtecks ergeben zusammen genau die Schranke und dürfen
                # einen breiten Querschnitt nicht zu einem dünnen machen.
                for teil in getattr(rest, "geoms", [rest]):
                    if not teil.is_empty and teil.area >= grenze:
                        _sammle(duenn, i, _global(teil, nach_3d))
            if rest.is_empty:
                continue
            for teil in getattr(rest, "geoms", [rest]):
                if teil.is_empty or teil.area < grenze:
                    continue
                mitte = teil.representative_point()
                ort = nach_3d @ _np.array([mitte.x, mitte.y, 0.0, 1.0])
                stelle = DuenneStelle(
                    schicht=i,
                    z_mm=z,
                    flaeche_mm2=float(teil.area),
                    ort_mm=(float(ort[0]), float(ort[1]), float(ort[2])),
                )
                if geschuetzt is not None and bool(
                    geschuetzt(_np.array([stelle.ort_mm], dtype=_np.float64))[0]
                ):
                    stellen_gesch.append(stelle)
                elif kantenwinkel_grad is not None:
                    kandidaten.append((stelle, _global(teil, nach_3d)))
                else:
                    stellen.append(stelle)
        schichten += int(getroffen)

    stellen_kante: list[DuenneStelle] = []
    if kantenwinkel_grad is not None:
        tan = math.tan(math.radians(kantenwinkel_grad))
        regel = _Kantenregel(
            material=material,
            duenn=duenn,
            reichweite_mm=schichthoehe_mm * tan * (1.0 + OEFFNUNG_TOLERANZ),
            hoechstens_schichten=int(math.floor(min_durchmesser_mm / tan / schichthoehe_mm)) + 1,
            grenze_mm2=grenze,
        )
        for stelle, flaeche in kandidaten:
            if regel.ist_kante(stelle.schicht, flaeche):
                stellen_kante.append(stelle)
            else:
                stellen.append(stelle)

    return Duennebefund(
        stellen=tuple(sorted(stellen, key=lambda s: -s.flaeche_mm2)),
        schichten=schichten,
        schnitt_flaeche_mm2=geschnitten,
        min_durchmesser_mm=float(min_durchmesser_mm),
        mindestflaeche_mm2=grenze,
        stellen_geschuetzt=tuple(sorted(stellen_gesch, key=lambda t: -t.flaeche_mm2)),
        stellen_kante=tuple(sorted(stellen_kante, key=lambda t: -t.flaeche_mm2)),
    )


def _global(geometrie, nach_3d: np.ndarray):
    """Ein ebenes Gebiet einer Schicht in Druck-x und Druck-y (die Schnittebene ist waagerecht).

    **Gültig gemacht** (`make_valid`): Schnittpolygone eines Dreiecksnetzes können sich selbst
    berühren; die Messung je Polygon verträgt das, Vereinigung und Schnitt zwischen Schichten nicht
    (GEOS „side location conflict“ im Lauf aus `tests/test_cli.py`).
    """
    import shapely
    from shapely import affinity

    m = np.asarray(nach_3d)
    gedreht = affinity.affine_transform(
        geometrie, [m[0, 0], m[0, 1], m[1, 0], m[1, 1], m[0, 3], m[1, 3]]
    )
    return gedreht if gedreht.is_valid else shapely.make_valid(gedreht)


def _sammle(ablage: dict[int, object], schicht: int, geometrie) -> None:
    alt = ablage.get(schicht)
    ablage[schicht] = geometrie if alt is None else alt.union(geometrie)


@dataclass(frozen=True)
class _Kantenregel:
    """Ob eine dünne Stelle eine Anfangs- oder Endkante ist (Nutzerentscheidung 01.12.2026).

    **Warum.** Eine Unterseite unter dem Überhangwinkel beginnt mit einer Kante. Ein waagerechter
    Schnitt knapp darüber ist schmaler als d_min, gleich wie dick die Wand weiter oben wird; am
    Fontblock (lauf_002) waren das 70 % der gemeldeten Fläche (`docs/arbeitsstand.md`).

    **Die Regel.** Die Stelle wird Schicht für Schicht nach unten und nach oben verfolgt. Von einer
    Schicht zur nächsten darf sie um `reichweite_mm` = h_s · tan(Winkel) zur Seite wandern -- so
    weit, wie eine Wand unter dem Überhangwinkel je Schicht wandert. In der Nachbarschicht zählt das
    Material in dieser Reichweite: Ist es kleiner als die Meldeschranke, liegt dort **Luft**; ist
    sein dünner Teil kleiner als die Meldeschranke, ist die Stelle in einem **breiten Querschnitt**
    angekommen; sonst geht die Verfolgung mit dem dünnen Teil weiter. Unter Schicht 0 liegt das
    **Bett**.

    Anfangskante: unten Luft, oben breit; Endkante: unten breit, oben Luft. In beiden Fällen darf
    die dünne Säule höchstens `hoechstens_schichten` Schichten hoch sein, d_min / tan(Winkel) plus
    eine Schicht: So hoch ist eine Keilspitze unter genau dem Überhangwinkel dünner als d_min. Alles
    andere bleibt ein Mangel -- auch auf dem Bett, auch eine Stelle mit Luft auf beiden Seiten, und
    eine schräge dünne Rippe, deren Verfolgung länger dünn bleibt (Gegenbeispiel aus der Prüfung).
    """

    material: dict[int, object]
    duenn: dict[int, object]
    reichweite_mm: float
    hoechstens_schichten: int
    grenze_mm2: float

    def _verfolge(self, schicht: int, flaeche, richtung: int) -> tuple[str, int]:
        """("luft" | "breit" | "bett" | "weiter", Zahl der dünnen Schichten auf dem Weg)."""
        aktuell = flaeche
        schritte = 0
        j = schicht
        while True:
            j += richtung
            if j < 0:
                return "bett", schritte
            nah = aktuell.buffer(self.reichweite_mm)
            mat = self.material.get(j)
            dort = nah.intersection(mat) if mat is not None else None
            if dort is None or dort.area < self.grenze_mm2:
                return "luft", schritte
            rest = self.duenn.get(j)
            weiter = nah.intersection(rest) if rest is not None else None
            if weiter is None or weiter.area < self.grenze_mm2:
                return "breit", schritte
            schritte += 1
            if schritte >= self.hoechstens_schichten:
                return "weiter", schritte
            aktuell = weiter

    def ist_kante(self, schicht: int, flaeche) -> bool:
        """Anfangs- oder Endkante nach der Regel oben; sonst ein Mangel."""
        unten, n_unten = self._verfolge(schicht, flaeche, -1)
        if unten in ("bett", "weiter"):
            return False
        oben, n_oben = self._verfolge(schicht, flaeche, +1)
        if 1 + n_unten + n_oben > self.hoechstens_schichten:
            return False
        return (unten, oben) in (("luft", "breit"), ("breit", "luft"))
