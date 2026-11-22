# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Netzvereinfachung vor dem STEP-Export: weniger Dreiecke bei begrenzter Abweichung.

Warum: Ein Dreiecksnetz wird im STEP-Export zu einem B-Rep mit einer Fläche je
Dreieck. Vernähen und Boolean wachsen stärker als linear mit der Dreieckszahl;
am 0,8-mm-Ergebnis (140.000 Dreiecke) dauerte der Export 228 s bei 290 MB
(`docs/arbeitsstand.md`). Das Netz ist viel feiner, als ein CAD-Körper braucht.

**Verfahren:** quadratische Fehlermetrik (`vtkQuadricDecimation`, über
`pyvista.PolyData.decimate`) mit Volumenerhaltung. Gemessen am 0,8-mm-Ergebnis
gegen `decimate_pro` (Kanten vereinfachen, ohne Fehlermetrik):

| Reduktion | Dreiecke | Abweichung p99 / max | Volumen | dicht |
|---|---|---|---|---|
| 50 % | 69.986 | 0,002 / 0,004 mm | +0,00 % | ja |
| 75 % | 34.992 | 0,012 / 0,024 mm | +0,00 % | ja |
| 90 % | 13.996 | 0,036 / 0,079 mm | +0,02 % | ja |

(`decimate_pro` bei 90 %: 0,342 / 0,738 mm, nicht dicht -- deshalb nicht gewählt.)
Eine Sekunde je Aufruf bei 140.000 Dreiecken.

**Die Schranke** ist die größte Abweichung in mm (`max_abweichung_mm`:
Stichprobe von Punkten beider Netze gegen das jeweils andere, Startwert
`STICHPROBE`, fester Samen). Gesucht wird per Halbierung die größte Reduktion,
die sie hält und das Netz dicht lässt. Ohne Angabe oder mit 0 bleibt das Netz,
wie es ist.

**Grenze der Aussage [A]:** Die Abweichung ist an einer Stichprobe gemessen, nicht
an jedem Punkt; sie ist die verbindliche Zahl im Bericht des Exports, aber kein
Beweis für den schlimmsten Punkt.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

STICHPROBE: int = 20_000
"""Punkte je Netz für die Abweichung; fester Samen, also wiederholbar."""

HALBIERUNGEN: int = 7
"""Schritte der Suche nach der größten zulässigen Reduktion (Auflösung ~ 1 %)."""

GROESSTE_REDUKTION: float = 0.97
"""Obergrenze der Reduktion (Anteil entfernter Dreiecke); darüber verlässt VTK die Form."""


@dataclass(frozen=True)
class Vereinfachung:
    """Das vereinfachte Netz und was dabei gemessen wurde."""

    netz: object
    dreiecke_vorher: int
    dreiecke_nachher: int
    abweichung_mm: float
    """Größte gemessene Abweichung zum Original (beide Richtungen), 0 ohne Vereinfachung."""

    reduktion: float
    """Anteil entfernter Dreiecke, 0 ohne Vereinfachung."""


def max_abweichung_mm(a, b, stichprobe: int = STICHPROBE) -> float:
    """Größte Abweichung zwischen zwei Netzen, gemessen an Stichproben beider.

    Punkte auf `a` gegen die Oberfläche von `b` und umgekehrt; der größere der
    beiden Höchstwerte.
    """
    import trimesh

    worst = 0.0
    for quelle, ziel in ((a, b), (b, a)):
        punkte, _ = trimesh.sample.sample_surface(quelle, stichprobe, seed=0)
        abstand = trimesh.proximity.closest_point(ziel, punkte)[1]
        worst = max(worst, float(abstand.max()))
    return worst


def _decimate(netz, reduktion: float):
    import pyvista as pv
    import trimesh

    flaechen = np.hstack(
        [np.full((len(netz.faces), 1), 3, dtype=np.int64), np.asarray(netz.faces)]
    ).ravel()
    poly = pv.PolyData(np.asarray(netz.vertices, dtype=np.float64), flaechen)
    kleiner = poly.decimate(reduktion, volume_preservation=True)
    dreiecke = np.asarray(kleiner.faces).reshape(-1, 4)[:, 1:]
    return trimesh.Trimesh(np.asarray(kleiner.points), dreiecke, process=False)


def vereinfache(netz, max_abweichung: float | None, stichprobe: int = STICHPROBE) -> Vereinfachung:
    """Vereinfacht `netz`, solange die Abweichung `max_abweichung` (mm) hält.

    Args:
        netz: Ein dichtes Dreiecksnetz (trimesh).
        max_abweichung: Die größte zulässige Abweichung in mm. ``None`` oder 0:
            keine Vereinfachung.
        stichprobe: Punkte je Netz für die Messung der Abweichung.

    Raises:
        ValueError: bei negativer Schranke oder undichtem Netz.
    """
    if max_abweichung is not None and (not np.isfinite(max_abweichung) or max_abweichung < 0.0):
        raise ValueError(
            f"Die größte zulässige Abweichung muss ab 0 mm sein, angegeben ist {max_abweichung}."
        )
    n = len(netz.faces)
    unveraendert = Vereinfachung(netz, n, n, 0.0, 0.0)
    if not max_abweichung:
        return unveraendert
    if not netz.is_watertight:
        raise ValueError(
            "Das Netz ist nicht wasserdicht; es lässt sich nicht verlässlich vereinfachen."
        )

    beste = unveraendert
    unten, oben = 0.0, GROESSTE_REDUKTION
    for _ in range(HALBIERUNGEN):
        mitte = 0.5 * (unten + oben)
        kandidat = _decimate(netz, mitte)
        abweichung = (
            max_abweichung_mm(netz, kandidat, stichprobe) if kandidat.is_watertight else np.inf
        )
        if abweichung <= max_abweichung:
            beste = Vereinfachung(kandidat, n, len(kandidat.faces), abweichung, mitte)
            unten = mitte
        else:
            oben = mitte
    return beste
