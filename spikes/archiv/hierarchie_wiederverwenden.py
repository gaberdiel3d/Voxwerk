"""Messspike: Hierarchie des Mehrgitters über mehrere Iterationen wiederverwenden?

Frage: Wie viele CG-Schritte braucht der Löser, wenn die Hierarchie aus einer früheren Iteration
(k zurück) als Vorkonditionierer für die Matrix der aktuellen Iteration dient, gegen eine frisch
gebaute? Und was kostet der Aufbau?

Läuft die echte Optimierung für Test 1 (Voxel 2 mm), hält die Skalierungen je Iteration fest und
vergleicht danach offline. Ergebnis: `docs/arbeitsstand.md`, Abschnitt "Mehrgitter-Hierarchie ...
gemessen, nicht gebaut".
"""

import copy
import sys
import time
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WURZEL / "src"))
from strukturoptimierer.config.lesen import lies_konfiguration  # noqa: E402
from strukturoptimierer.fem import mehrgitter as MG  # noqa: E402
from strukturoptimierer.fem.operator import FEOperator  # noqa: E402
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from strukturoptimierer.material import steifigkeit  # noqa: E402
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402

N_ITER = int(sys.argv[1]) if len(sys.argv) > 1 else 12

konfig = lies_konfiguration(WURZEL / "examples" / "test1_kragarm.yaml")
aufbau = baue_aufgabe(konfig)
aufgabe = aufbau.aufgabe
print("Elemente:", aufgabe.gitter.nel, "Freiheitsgrade:", aufgabe.gitter.ndof, flush=True)

# 1. Skalierungen der echten Optimierung festhalten
gesehen: list[np.ndarray] = []
original = FEOperator.faktorisieren


def mitschnitt(self, k, verfahren="automatisch", toleranz=None, skalierung=None):
    if skalierung is not None:
        gesehen.append(np.array(skalierung, dtype=np.float64))
    return original(self, k, verfahren=verfahren, toleranz=toleranz, skalierung=skalierung)


FEOperator.faktorisieren = mitschnitt
t0 = time.time()
fuehre_lauf_aus(aufgabe, konstanten=Konstanten(max_iterationen=N_ITER))
print(f"Lauf {time.time() - t0:.1f} s, {len(gesehen)} Faktorisierungen", flush=True)
FEOperator.faktorisieren = original

# 2. Offline: frisch gegen veraltet
op = FEOperator(aufgabe.gitter, steifigkeit(aufgabe.material.steifigkeit), aufgabe.gesperrte_dofs)
struktur = op.mehrgitterstruktur()
koordinaten = aufgabe.gitter.knotenkoordinaten()
b = np.asarray(aufgabe.lastfaelle[0].kraft_N, dtype=np.float64)

# Nur die Zustandslösungen (je Iteration eine Skalierung); die Reihenfolge der Faktorisierungen
# enthält danach weitere (Nachrechnung, Planer). Es zählen die ersten N_ITER.
folge = gesehen[:N_ITER]
matrizen = [op.zusammenbauen(s) for s in folge]


def loeser(i: int) -> tuple[MG.MehrgitterLoeser, float]:
    t = time.time()
    return MG.MehrgitterLoeser(
        matrizen[i], folge[i], struktur, koordinaten, toleranz=1e-4
    ), time.time() - t


frisch = []
bau_zeit = []
for i in range(len(folge)):
    s, tb = loeser(i)
    t = time.time()
    s.solve(b)
    frisch.append((s.iterationen, time.time() - t, s.verfahren_zuletzt))
    bau_zeit.append(tb)
    del s

print("\nFrisch gebaut (CG-Schritte, Lösezeit s, Verfahren) und Aufbauzeit s:")
for i, (f, tb) in enumerate(zip(frisch, bau_zeit, strict=True)):
    print(f"  Iteration {i:2d}: {f[0]:3d} Schritte, {f[1]:.2f} s, {f[2]}, Aufbau {tb:.2f} s")

print("\nVeraltete Hierarchie (aus Iteration i-k) fuer Matrix i:")
for lag in (1, 2, 3, 5):
    zeilen = []
    for i in range(lag, len(folge)):
        alt, _ = loeser(i - lag)
        neu = copy.copy(alt)
        neu._matrix = matrizen[i]
        neu._matrix_par = MG.parallelisiere(matrizen[i], MG.THREAD_SCHWELLE_LOESER)
        neu._amg = None
        neu.rueckfaelle = 0
        t = time.time()
        neu.solve(b)
        zeilen.append((neu.iterationen, time.time() - t, neu.verfahren_zuletzt))
        del alt, neu
    its = [z[0] for z in zeilen]
    ok = sum(1 for z in zeilen if z[2] == "mehrgitter")
    fr = [frisch[i][0] for i in range(lag, len(folge))]
    zeit_frisch = np.mean([frisch[i][1] for i in range(lag, len(folge))])
    print(
        f"  k = {lag}: Schritte im Mittel {np.mean(its):.1f} (frisch {np.mean(fr):.1f}), "
        f"Zeit {np.mean([z[1] for z in zeilen]):.2f} s (frisch {zeit_frisch:.2f} s), "
        f"Mehrgitter ohne Rückfall {ok}/{len(zeilen)}"
    )
print(f"\nAufbau im Mittel {np.mean(bau_zeit):.2f} s")
