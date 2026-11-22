# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Netz verfeinern: zu lange Kanten teilen, das Netz bleibt geschlossen.

Für die Spannungsansicht: Große ebene Dreiecke (CAD-Flächen) würden die Farbe in Streifen und
Keilen über die Fläche ziehen, wenn nur ihre Ecken einen Wert tragen. Hier werden sie unterteilt.

pyvistas `subdivide_adaptive` taugt dafür nicht -- gemessen (09.11.2026) ließ es an einem
geschlossenen Netz von 83.210 Dreiecken 231.328 offene Kanten zurück (Risse, im Bild weiße
Punkte). Diese Unterteilung teilt jede Kante, die länger als die Grenze ist, an **einem**
gemeinsamen Mittelpunkt (je Kante einer, egal von wie vielen Dreiecken sie geteilt wird); die
Dreiecke werden je nach Zahl ihrer geteilten Kanten (1, 2 oder 3) neu verbunden. Das Netz bleibt
dicht, die Fläche und das Volumen ändern sich nicht (die Mittelpunkte liegen auf den Kanten).

Reiner NumPy-Teil, ohne Qt und ohne pyvista.
"""

from __future__ import annotations

import numpy as np

MAX_DURCHGAENGE = 12
"""Jeder Durchgang halbiert die zu langen Kanten; zwölf reichen für ein Verhältnis von 4096."""


def _teile_dreiecke(dreiecke: np.ndarray, teilung: np.ndarray, mitte: np.ndarray) -> np.ndarray:
    """Verbindet die Dreiecke neu, je nachdem welche ihrer drei Kanten geteilt sind.

    Args:
        dreiecke: ``(n, 3)`` Punktindizes.
        teilung: ``(n, 3)`` bool, ob Kante 0 (a-b), 1 (b-c), 2 (c-a) geteilt ist.
        mitte: ``(n, 3)`` Index des Mittelpunkts je Kante (nur wo geteilt gültig).
    """
    anzahl = teilung.sum(axis=1)
    ergebnis: list[np.ndarray] = []

    ungeteilt = anzahl == 0
    ergebnis.append(dreiecke[ungeteilt])

    # drei geteilte Kanten: vier Dreiecke
    sel = anzahl == 3
    if sel.any():
        a, b, c = dreiecke[sel].T
        m0, m1, m2 = mitte[sel].T
        ergebnis.append(np.column_stack([a, m0, m2]))
        ergebnis.append(np.column_stack([m0, b, m1]))
        ergebnis.append(np.column_stack([m2, m1, c]))
        ergebnis.append(np.column_stack([m0, m1, m2]))

    # eine geteilte Kante: zwei Dreiecke. Drehen, bis die geteilte Kante Kante 0 ist.
    for drehung in range(3):
        geteilt = np.zeros(3, dtype=bool)
        geteilt[drehung] = True
        sel = (anzahl == 1) & (teilung == geteilt).all(axis=1)
        if not sel.any():
            continue
        v = np.roll(dreiecke[sel], -drehung, axis=1)
        a, b, c = v.T
        m = mitte[sel][:, drehung]
        ergebnis.append(np.column_stack([a, m, c]))
        ergebnis.append(np.column_stack([m, b, c]))

    # zwei geteilte Kanten: drei Dreiecke. Drehen, bis Kante 0 und 1 geteilt sind (Ecke b).
    for drehung in range(3):
        geteilt = np.ones(3, dtype=bool)
        geteilt[(drehung + 2) % 3] = False  # die ungeteilte Kante rückt auf Platz 2
        sel = (anzahl == 2) & (teilung == geteilt).all(axis=1)
        if not sel.any():
            continue
        v = np.roll(dreiecke[sel], -drehung, axis=1)
        a, b, c = v.T
        m0 = mitte[sel][:, drehung]
        m1 = mitte[sel][:, (drehung + 1) % 3]
        ergebnis.append(np.column_stack([m0, b, m1]))
        ergebnis.append(np.column_stack([a, m0, m1]))
        ergebnis.append(np.column_stack([a, m1, c]))

    return np.vstack(ergebnis) if ergebnis else dreiecke


def verfeinere(
    knoten: np.ndarray,
    dreiecke: np.ndarray,
    max_kante_mm: float,
    max_dreiecke: int = 600_000,
) -> tuple[np.ndarray, np.ndarray]:
    """Teilt alle Kanten, die länger als `max_kante_mm` sind, bis keine mehr zu lang ist.

    Args:
        knoten: ``(n, 3)`` Punkte.
        dreiecke: ``(m, 3)`` Punktindizes.
        max_kante_mm: Größte erlaubte Kantenlänge.
        max_dreiecke: Ab dieser Zahl wird nach dem laufenden Durchgang abgebrochen, damit ein
            feines Gitter an einem großen Bauteil nicht den Speicher füllt. Ein Durchgang kann
            die Zahl überschreiten (höchstens auf das Vierfache).

    Returns:
        ``(neue Knoten, neue Dreiecke)``; das Netz bleibt geschlossen, wenn es das vorher war.

    Raises:
        ValueError: bei nicht positiver Grenze.
    """
    if not np.isfinite(max_kante_mm) or max_kante_mm <= 0.0:
        raise ValueError(f"Die größte Kantenlänge muss positiv sein, angegeben ist {max_kante_mm}.")
    punkte = np.asarray(knoten, dtype=np.float64)
    tris = np.asarray(dreiecke, dtype=np.int64)

    for _ in range(MAX_DURCHGAENGE):
        if len(tris) >= max_dreiecke:
            break
        kanten = np.stack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]], axis=1)  # (m,3,2)
        laenge = np.linalg.norm(punkte[kanten[..., 0]] - punkte[kanten[..., 1]], axis=2)
        zu_lang = laenge > max_kante_mm
        if not zu_lang.any():
            break
        je_kante = np.sort(kanten[zu_lang], axis=1)  # (k,2), ungerichtet
        eindeutig, rueck = np.unique(je_kante, axis=0, return_inverse=True)
        rueck = np.asarray(rueck).reshape(-1)
        neue_punkte = 0.5 * (punkte[eindeutig[:, 0]] + punkte[eindeutig[:, 1]])
        erster = len(punkte)
        punkte = np.vstack([punkte, neue_punkte])
        mitte = np.zeros(zu_lang.shape, dtype=np.int64)
        mitte[zu_lang] = erster + rueck
        tris = _teile_dreiecke(tris, zu_lang, mitte)
    return punkte, tris
