"""spike_gitterfolge.py

Messskript der Beschleunigungsreihe vom 17.11.2026 (Ergebnisse: docs/beschleunigung_und_speicher.md,
docs/arbeitsstand.md). Spike, kein Produktcode; Aufruf siehe Quelltext. Pfade auf Eingabedateien
(Checkpoints, Konfiguration test1_1mm.yaml) stammen aus dem Arbeitsordner der Sitzung und sind
anzupassen.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise, kein Produktcode

import sys, time, json
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates

opt = Path(__file__).parent
from voxwerk.config.lesen import lies_konfiguration
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.optimize.schleife import lies_checkpoint
from voxwerk.projekt import rechne_projekt

grob_k = r"E:\Projekte\strukturoptimierer\examples\test1_kragarm.yaml"
fein_k = str(opt / "test1_1mm.yaml")
aus = opt / "lauf_1mm_gitterfolge"
START = int(sys.argv[1]) if len(sys.argv) > 1 else 100
N = int(sys.argv[2]) if len(sys.argv) > 2 else 40

ag = baue_aufgabe(lies_konfiguration(grob_k)).aufgabe
af = baue_aufgabe(lies_konfiguration(fein_k)).aufgabe
gg, gf = ag.gitter, af.gitter
print(
    "grob",
    gg.nelx,
    gg.nely,
    gg.nelz,
    gg.h_mm,
    tuple(gg.ursprung_mm),
    "fein",
    gf.nelx,
    gf.nely,
    gf.nelz,
    gf.h_mm,
    tuple(gf.ursprung_mm),
    flush=True,
)

cg = np.load(opt / "lauf_150_f3" / "checkpoint.npz", allow_pickle=True)
cf = dict(np.load(opt / "lauf_1mm_5it" / "checkpoint.npz", allow_pickle=True))
xg = np.zeros(gg.nel)
xg[ag.zonen.aktiv] = cg["x"]
xg = xg.reshape(gg.nelz, gg.nely, gg.nelx)

# Mittelpunkte der feinen Elemente in Indizes des groben Gitters
ix, iy, iz = np.meshgrid(np.arange(gf.nelx), np.arange(gf.nely), np.arange(gf.nelz), indexing="ij")


def koord(i, g_f, k):
    return (gf.ursprung_mm[k] + (i + 0.5) * gf.h_mm - gg.ursprung_mm[k]) / gg.h_mm - 0.5


cz, cy, cx = koord(iz, gf, 2), koord(iy, gf, 1), koord(ix, gf, 0)
xf = map_coordinates(xg, [cz, cy, cx], order=1, mode="nearest")  # Form (nx, ny, nz) wegen ij
xf = np.transpose(xf, (2, 1, 0))  # -> (nz, ny, nx)
xf = xf.ravel()[af.zonen.aktiv]
print(
    "x fein: n",
    xf.size,
    "Mittel",
    round(float(xf.mean()), 4),
    "grob Mittel",
    round(float(cg["x"].mean()), 4),
    flush=True,
)

neu = {k: v for k, v in cf.items() if not (k.startswith("warm") or k.startswith("opt_"))}
neu["x"] = xf
neu["iteration"] = np.int64(START)
for k in (
    "umschaltung_iteration",
    "umschaltung_grauanteil",
    "umschaltung_grauanteil_zuletzt",
    "umschaltung_pruefungen",
    "umschaltung_kleinster_grauanteil",
):
    neu[k] = cg[k]
neu["umschaltung_schranke_dil"] = np.float64(np.nan)
neu["umschaltung_aufrufe"] = np.int64(0)
aus.mkdir(exist_ok=True)
np.savez(aus / "checkpoint.npz", **neu)

stand = lies_checkpoint(aus / "checkpoint.npz")
t0 = time.perf_counter()
code = rechne_projekt(
    fein_k,
    str(aus),
    iterationen=START + N,
    keine_nachrechnung=True,
    kein_nachweis=True,
    kein_original=True,
    ueberschreiben=True,
    fortsetzung=stand,
    melde=print,
    je_iteration=lambda z: print(
        f"  {z.iteration:4d} c={z.nachgiebigkeit:.4f} V={z.volumenanteil:.4f} grau={z.grauanteil:.3f} {z.sekunden:.1f}s",
        flush=True,
    ),
)
print("GESAMT", round(time.perf_counter() - t0, 1), "s, Code", code)
