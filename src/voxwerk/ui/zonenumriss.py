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

from voxwerk.geometry_in.auswahl import Hohlzylinder, Quader, Zylinder

KREISSEGMENTE = 48
"""Stücke je Kreis. [A] -- gewählt, glatt genug für Radien bis einige Zentimeter."""

LAENGSLINIEN = 8
"""Linien vom Kopf zum Boden je Radius (gleichmäßig um den Umfang)."""


def _querachsen(achse: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Zwei Einheitsvektoren senkrecht zur Achse und zueinander."""
    a = np.asarray(achse, dtype=np.float64)
    hilfe = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(a, hilfe)
    u /= np.linalg.norm(u)
    v = np.cross(a, u)
    return u, v


def _hohlzylinder(z: Hohlzylinder) -> tuple[np.ndarray, np.ndarray]:
    u, v = _querachsen(z.achse)
    halb = z.laenge_mm / 2.0
    winkel = np.linspace(0.0, 2.0 * np.pi, KREISSEGMENTE, endpoint=False)
    punkte: list[np.ndarray] = []
    linien: list[tuple[int, int]] = []
    for radius in (z.innen_radius_mm, z.aussen_radius_mm):
        ringe = []
        for seite in (-halb, halb):
            kreis = (
                z.mittelpunkt_mm
                + seite * z.achse
                + radius * (np.outer(np.cos(winkel), u) + np.outer(np.sin(winkel), v))
            )
            start = sum(len(p) for p in punkte)
            punkte.append(kreis)
            ringe.append(start)
            for i in range(KREISSEGMENTE):
                linien.append((start + i, start + (i + 1) % KREISSEGMENTE))
        schritt = KREISSEGMENTE // LAENGSLINIEN
        for i in range(0, KREISSEGMENTE, schritt):
            linien.append((ringe[0] + i, ringe[1] + i))
    return np.vstack(punkte), np.array(linien, dtype=np.int64)


def _zylinderflaeche(z: Zylinder) -> tuple[np.ndarray, np.ndarray]:
    """Die Mantelfläche einer Bohrung (Lager, Kraft): zwei Kreise und Längslinien."""
    u, v = _querachsen(z.achse)
    halb = z.laenge_mm / 2.0
    winkel = np.linspace(0.0, 2.0 * np.pi, KREISSEGMENTE, endpoint=False)
    ringe = []
    punkte = []
    linien: list[tuple[int, int]] = []
    for seite in (-halb, halb):
        kreis = (
            z.mittelpunkt_mm
            + seite * z.achse
            + z.radius_mm * (np.outer(np.cos(winkel), u) + np.outer(np.sin(winkel), v))
        )
        start = sum(len(p) for p in punkte)
        punkte.append(kreis)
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


def umriss_linien(auswahl) -> tuple[np.ndarray, np.ndarray] | None:
    """Punkte ``(n, 3)`` und Linien ``(m, 2)`` (Punktindizes) des Umrisses einer Zone.

    Returns:
        ``None`` für eine Auswahl, die sich nicht als Umriss zeichnen lässt; der Aufrufer
        fällt dann auf die Voxeldarstellung zurück.
    """
    if isinstance(auswahl, Hohlzylinder):
        return _hohlzylinder(auswahl)
    if isinstance(auswahl, Quader):
        return _quader(auswahl)
    if isinstance(auswahl, Zylinder):
        return _zylinderflaeche(auswahl)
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


ZONENTOLERANZ_MM = 0.05
"""So weit wird um jedes Dreieck gesucht, ob es zu einer Zone gehört. [A] -- gewählt, nicht
gemessen; größer als der Rechenfehler an der Zonenwand, kleiner als jede Wandstärke."""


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
