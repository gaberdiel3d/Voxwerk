"""messung_speicher_je_phase.py

Messskript der Beschleunigungsreihe vom 17.11.2026 (Ergebnisse: docs/beschleunigung_und_speicher.md,
docs/arbeitsstand.md). Spike, kein Produktcode; Aufruf siehe Quelltext. Pfade auf Eingabedateien
(Checkpoints, Konfiguration test1_1mm.yaml) stammen aus dem Arbeitsordner der Sitzung und sind
anzupassen.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise, kein Produktcode

import sys, time, gc, numpy as np, psutil

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import aufbau as A

proc = psutil.Process()


def rss(txt):
    m = proc.memory_info()
    print(
        f"{txt:55s} RSS {m.rss / 2**30:6.2f} GB   Spitze {m.peak_wset / 2**30:6.2f} GB", flush=True
    )


rss("Start (nach Importen)")
auf = A.aufgabe(1.0)
rss(f"Aufgabe ({auf.gitter.nel} Elemente)")
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale

kette = baue_entwurfskette(auf)
rss("Entwurfskette gebaut")
fun = baue_funktionale(auf, kette, mit_festigkeit=True, suche_grob=True, warmstart=True)
rss("Funktionale (Operator, Nichtnullmuster) gebaut")
op = fun.operator


def gb(a):
    return a.nbytes / 2**30


try:
    m = op._mit_lagern.muster
    print(
        f"  Nichtnullmuster: indices {gb(m.indices):.3f} + datamap {gb(m.datamap):.3f} + indptr {gb(m.indptr):.3f} GB, nnz {m.indices.size:,}"
    )
    s = op.mehrgitterstruktur()
    print(
        f"  Mehrgitter-Struktur (Uebertragungen, feste Teile): {s.speicher_bytes() / 2**30:.3f} GB"
    )
except Exception as e:
    print("  Detail nicht lesbar:", e)
x = A.zufallsentwurf(auf.zonen.n_aktiv)
x = np.clip(x, 0.0, 1.0)
w = fun.auswerten(x, strafexponent=3.0)
rss("nach 1. Auswertung (Zustand + Festigkeit + Adjungierte)")
try:
    print(
        f"  Matrix (feinste, CSR) im Loeser: werte {op._mit_lagern.muster.indices.size * 8 / 2**30:.3f} GB (float64)"
    )
except Exception:
    pass
w = fun.auswerten(x, strafexponent=3.0)
rss("nach 2. Auswertung")
gc.collect()
rss("nach gc.collect()")
