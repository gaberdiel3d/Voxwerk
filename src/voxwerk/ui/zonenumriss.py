# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Umrisse von Schutzzonen für die Ansicht: Linien statt gefüllter Würfel.

Nutzer (09.11.2026): Der Offset-Körper soll "nur durch Outlines" gezeigt werden, mit
"Verbindungslinien von Zylinderkopf zu Zylinderboden". Ein Hohlzylinder wird deshalb als vier
Kreise (innen und außen, Kopf und Boden) mit Längslinien dazwischen gezeichnet, ein Quader als
seine zwölf Kanten.

Reiner NumPy-Teil, ohne Qt; `ui/qt/szene.py` macht daraus pyvista-Linien.
"""

from __future__ import annotations

import numpy as np

from voxwerk.geometry_in.auswahl import (
    Flaechenschale,
    Flaechenstueck,
    Hohlkegel,
    Hohlzylinder,
    Kegel,
    Quader,
    Zylinder,
)
from voxwerk.geometry_in.vertiefung import Vertiefung

KREISSEGMENTE = 48
"""Stücke je Kreis. [A] -- gewählt, glatt genug für Radien bis einige Zentimeter."""

LAENGSLINIEN = 8
"""Linien vom Kopf zum Boden je Radius (gleichmäßig um den Umfang)."""


KNICK_RAD = np.radians(20.0)
"""Ab diesem Knick zwischen zwei Flächen einer Vertiefung steht eine Linie; die Teilstücke einer
Rundung (7,5 Grad) bekommen keine."""


def _querachsen(achse: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Zwei Einheitsvektoren senkrecht zur Achse und zueinander."""
    a = np.asarray(achse, dtype=np.float64)
    hilfe = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(a, hilfe)
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    return u, v


def _mantel(
    mitte: np.ndarray, achse: np.ndarray, laenge: float, radien: list[tuple[float, float]]
) -> tuple[np.ndarray, np.ndarray]:
    """Je Radienpaar (Anfang, Ende) zwei Kreise und Längslinien dazwischen.

    Die eine Stelle für Zylinder, Hohlzylinder, Kegel und Hohlkegel (Lektion 27): Ein Zylinder
    hat an beiden Enden denselben Radius, ein Kegel nicht. "Anfang" liegt bei
    `mitte - achse * laenge / 2`.
    """
    u, v = _querachsen(achse)
    halb = laenge / 2.0
    winkel = np.linspace(0.0, 2.0 * np.pi, KREISSEGMENTE, endpoint=False)
    rund = np.outer(np.cos(winkel), u) + np.outer(np.sin(winkel), v)
    punkte: list[np.ndarray] = []
    linien: list[tuple[int, int]] = []
    for r_anfang, r_ende in radien:
        ringe = []
        for seite, radius in ((-halb, r_anfang), (halb, r_ende)):
            start = sum(len(p) for p in punkte)
            punkte.append(mitte + seite * achse + radius * rund)
            ringe.append(start)
            for i in range(KREISSEGMENTE):
                linien.append((start + i, start + (i + 1) % KREISSEGMENTE))
        schritt = KREISSEGMENTE // LAENGSLINIEN
        for i in range(0, KREISSEGMENTE, schritt):
            linien.append((ringe[0] + i, ringe[1] + i))
    return np.vstack(punkte), np.array(linien, dtype=np.int64)


def _quader(q: Quader) -> tuple[np.ndarray, np.ndarray]:
    vorzeichen = np.array(
        [[sx, sy, sz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], dtype=np.float64
    )
    ecken = q.mittelpunkt_mm + (vorzeichen * q.halbe_kanten_mm) @ q.achsen
    linien = [
        (i, j)
        for i in range(8)
        for j in range(i + 1, 8)
        if int(np.count_nonzero(vorzeichen[i] != vorzeichen[j])) == 1
    ]
    return ecken, np.array(linien, dtype=np.int64)


def _randkanten(dreiecke: np.ndarray) -> np.ndarray:
    """Die Kanten, die nur zu einem Dreieck gehören: der Rand eines Flächenstücks, (m, 2)."""
    kanten = np.sort(
        np.concatenate([dreiecke[:, [0, 1]], dreiecke[:, [1, 2]], dreiecke[:, [2, 0]]])
    )
    einzeln, anzahl = np.unique(kanten, axis=0, return_counts=True)
    return einzeln[anzahl == 1]


def eckpunkte_unter(auswahl: Flaechenschale) -> np.ndarray:
    """Die Eckpunkte der Schale, um ihre Dicke gegen die Normale ins Material verschoben.

    Verschoben wird entlang der Eckpunkt-Normalen (Mittel der anliegenden Dreiecke); für die
    Anzeige genügt das, gerechnet wird mit dem Abstand (`Flaechenschale.enthaelt`).
    """
    normalen = np.asarray(auswahl._netz.vertex_normals, dtype=np.float64)  # type: ignore[attr-defined]
    return auswahl.eckpunkte_mm - auswahl.dicke_mm * normalen


def _flaechenrand(auswahl) -> tuple[np.ndarray, np.ndarray]:
    """Rand eines Flächenstücks; bei einer Schale dazu derselbe Rand um die Dicke darunter."""
    rand = _randkanten(np.asarray(auswahl.dreiecke))
    if not isinstance(auswahl, Flaechenschale):
        return auswahl.eckpunkte_mm, rand
    n = len(auswahl.eckpunkte_mm)
    punkte = np.vstack([auswahl.eckpunkte_mm, eckpunkte_unter(auswahl)])
    return punkte, np.vstack([rand, rand + n])


def _huellenkanten(auswahl: Vertiefung) -> tuple[np.ndarray, np.ndarray]:
    """Die Kanten der Abschnitte, an denen zwei Flächen deutlich abknicken."""
    from trimesh import Trimesh

    punkte, linien, start = [], [], 0
    for ecken, dreiecke in auswahl.huellen():
        netz = Trimesh(ecken, dreiecke, process=False)
        knick = netz.face_adjacency_angles > KNICK_RAD
        linien.append(np.asarray(netz.face_adjacency_edges)[knick] + start)
        punkte.append(ecken)
        start += len(ecken)
    return np.vstack(punkte), np.vstack(linien).astype(np.int64)


def umriss_linien(auswahl) -> tuple[np.ndarray, np.ndarray] | None:
    """Punkte ``(n, 3)`` und Linien ``(m, 2)`` (Punktindizes) des Umrisses einer Zone.

    Returns:
        ``None`` für eine Auswahl, die sich nicht als Umriss zeichnen lässt; der Aufrufer
        fällt dann auf die Voxeldarstellung zurück.
    """
    if isinstance(auswahl, Hohlzylinder):
        r_i, r_a = auswahl.innen_radius_mm, auswahl.aussen_radius_mm
        return _mantel(
            auswahl.mittelpunkt_mm, auswahl.achse, auswahl.laenge_mm, [(r_i, r_i), (r_a, r_a)]
        )
    if isinstance(auswahl, Hohlkegel):
        return _mantel(
            auswahl.mittelpunkt_mm,
            auswahl.achse,
            auswahl.laenge_mm,
            [
                (auswahl.innen_radius_anfang_mm, auswahl.innen_radius_ende_mm),
                (auswahl.aussen_radius_anfang_mm, auswahl.aussen_radius_ende_mm),
            ],
        )
    if isinstance(auswahl, Quader):
        return _quader(auswahl)
    if isinstance(auswahl, Zylinder):
        r = auswahl.radius_mm
        return _mantel(auswahl.mittelpunkt_mm, auswahl.achse, auswahl.laenge_mm, [(r, r)])
    if isinstance(auswahl, Kegel):
        return _mantel(
            auswahl.mittelpunkt_mm,
            auswahl.achse,
            auswahl.laenge_mm,
            [(auswahl.radius_anfang_mm, auswahl.radius_ende_mm)],
        )
    if isinstance(auswahl, Flaechenstueck | Flaechenschale):
        return _flaechenrand(auswahl)
    if isinstance(auswahl, Vertiefung):
        return _huellenkanten(auswahl)
    return None


def zonen_als_umriss(auswahlen) -> list[tuple[np.ndarray, np.ndarray]] | None:
    """Die Umrisse aller Zonen -- oder ``None``, wenn die Voxeldarstellung gelten soll.

    ``None`` heißt: keine Zone angegeben oder mindestens eine nicht als Umriss zeichenbar. Dann
    bleibt es bei den Voxeln für **alle**; halb Linien, halb Würfel wäre schwer zu lesen.
    """
    auswahlen = list(auswahlen)
    if not auswahlen:
        return None
    umrisse = [umriss_linien(a) for a in auswahlen]
    if any(u is None for u in umrisse):
        return None
    return umrisse  # type: ignore[return-value]


ZONENTOLERANZ_MM = 0.2
"""So weit wird um jedes Dreieck gesucht, ob es zu einer Zone gehört. Gemessen am Fontblock
(lauf_004, Zylinder lager1_zone1, 02.12.2026): Die Dreiecke der Zylinderwand liegen bis +0,15 mm
außerhalb des Außenradius (2485 von rund 8100 zwischen +0,05 und +0,15 mm); mit 0,05 mm fielen sie
heraus und erschienen als goldene Streifen auf dem grauen Zylinder. Jenseits von +0,15 mm liegen
kaum noch Wanddreiecke (116 bis +0,3 mm). Kleiner als jede Wandstärke. [A]"""


def dreiecke_in_zonen(knoten: np.ndarray, dreiecke: np.ndarray, zonen) -> np.ndarray:
    """Welche Dreiecke liegen in einer der Zonen (Volumenauswahlen)? ``(m,)`` bool.

    Das Ergebnisnetz trägt keine Kennzeichnung der eingefügten Zonenkörper; sie wird hier aus der
    Lage bestimmt. Ein Dreieck gehört dazu, wenn sein Mittelpunkt, um `ZONENTOLERANZ_MM` entlang
    der Normalen nach innen oder außen verschoben, in einer Zone liegt: Eine Fläche **auf** der
    Zonenwand liegt rechnerisch auf der Grenze, mit der Verschiebung eindeutig davor oder darin.
    """
    k = np.asarray(knoten, dtype=np.float64)
    d = np.asarray(dreiecke, dtype=np.int64)
    zonen = list(zonen)
    if not zonen or len(d) == 0:
        return np.zeros(len(d), dtype=bool)
    a, b, c = k[d[:, 0]], k[d[:, 1]], k[d[:, 2]]
    mitte = (a + b + c) / 3.0
    normale = np.cross(b - a, c - a)
    laenge = np.linalg.norm(normale, axis=1)
    normale = np.divide(
        normale, laenge[:, None], out=np.zeros_like(normale), where=laenge[:, None] > 0
    )
    treffer = np.zeros(len(d), dtype=bool)
    for zone in zonen:
        for vorzeichen in (-1.0, 1.0):
            treffer |= np.asarray(
                zone.enthaelt(mitte + vorzeichen * ZONENTOLERANZ_MM * normale), dtype=bool
            )
    return treffer
