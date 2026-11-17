"""aufbau.py

Messskript der Beschleunigungsreihe vom 17.11.2026 (Ergebnisse: docs/beschleunigung_und_speicher.md,
docs/arbeitsstand.md). Spike, kein Produktcode; Aufruf siehe Quelltext. Pfade auf Eingabedateien
(Checkpoints, Konfiguration test1_1mm.yaml) stammen aus dem Arbeitsordner der Sitzung und sind
anzupassen.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise, kein Produktcode

from __future__ import annotations

import statistics
import time
from pathlib import Path

import numpy as np

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale

BEISPIEL = Path(r"E:\Projekte\strukturoptimierer\examples\test1_kragarm.yaml")


def aufgabe(voxel_mm: float | None = None, yaml: Path = BEISPIEL):
    konf = lies_konfiguration(yaml)
    if voxel_mm is not None:
        import dataclasses

        konf = dataclasses.replace(konf, voxelgroesse_mm=voxel_mm)
    aufbau = baue_aufgabe(konf)
    return aufbau.aufgabe


def funktionale(auf, mit_festigkeit=True):
    kette = baue_entwurfskette(auf)
    return baue_funktionale(
        auf, kette, mit_festigkeit=mit_festigkeit, suche_grob=True, warmstart=True
    )


def miss(fn, n=7, vorlauf=1):
    for _ in range(vorlauf):
        fn()
    zeiten = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        zeiten.append(time.perf_counter() - t)
    return statistics.median(zeiten), min(zeiten), max(zeiten)


def zeile(name, werte):
    med, lo, hi = werte
    print(f"{name:55s} Median {med * 1e3:9.2f} ms  (min {lo * 1e3:8.2f}, max {hi * 1e3:8.2f})")


def zufallsentwurf(n, keim=0):
    return np.random.default_rng(keim).uniform(0.05, 0.95, n)
