"""Nutzt eine Iteration mehrere Kerne? CPU-Zeit gegen Wanduhrzeit.

Ist CPU-Zeit / Wanduhrzeit etwa 1, rechnet die Iteration auf einem Kern; bei 6
physischen Kernen (12 Threads) wären bis zu 6 bis 12 möglich. Gemessen wird je
Phase der Iteration, damit klar ist, welcher Teil seriell bleibt.

Aufruf: python spikes/kernauslastung.py
"""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

import numpy as np

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.optimize.lauf import baue_funktionale


def gemessen(name: str, f):
    c0, w0 = time.process_time(), time.perf_counter()
    r = f()
    c, w = time.process_time() - c0, time.perf_counter() - w0
    print(f"{name:32s} wand {w:7.2f} s  cpu {c:7.2f} s  Faktor {c / w:5.2f}", flush=True)
    return r


def main() -> None:
    wurzel = Path.cwd()
    konf = replace(
        lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufgabe = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe
    fkt = gemessen("baue_funktionale", lambda: baue_funktionale(aufgabe))
    x = np.asarray(np.load(wurzel / "ergebnisse" / "amg_150_frisch_checkpoint.npz")["x"])
    for n in (1, 2):
        gemessen(f"auswerten #{n}", lambda: fkt.auswerten(x, 3.0))


if __name__ == "__main__":
    main()
