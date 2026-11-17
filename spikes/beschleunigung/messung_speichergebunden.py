"""messung_speichergebunden.py

Messskript der Beschleunigungsreihe vom 17.11.2026 (Ergebnisse: docs/beschleunigung_und_speicher.md,
docs/arbeitsstand.md). Spike, kein Produktcode; Aufruf siehe Quelltext. Pfade auf Eingabedateien
(Checkpoints, Konfiguration test1_1mm.yaml) stammen aus dem Arbeitsordner der Sitzung und sind
anzupassen.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise, kein Produktcode

import sys, time, numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import aufbau as A
import voxwerk.manufacturing.ueberhang as U
from voxwerk.optimize.lauf import baue_entwurfskette
from voxwerk.manufacturing.ueberhang import Ueberhangfilter

nr = sys.argv[1] if len(sys.argv) > 1 else "0"
U.THREAD_SCHWELLE = 10**12  # seriell
auf = A.aufgabe(1.0)
kette = baue_entwurfskette(auf)
st = next(s for s in kette.stufen if isinstance(s, Ueberhangfilter))
n = st.n_aktiv
x = np.clip(A.zufallsentwurf(n), 0, 1)
rng = np.random.default_rng(1)
gs = [rng.standard_normal(n) for _ in range(3)]
st.forward(x)
st.backward_many(x, gs)
if len(sys.argv) > 2:  # warten bis alle bereit sind
    while time.time() < float(sys.argv[2]):
        time.sleep(0.05)
t = []
for _ in range(3):
    a = time.perf_counter()
    st.backward_many(x, gs)
    t.append(time.perf_counter() - a)
print(
    f"proz {nr}: backward_many seriell {sorted(t)[1]:.3f} s  {[round(v, 3) for v in t]}", flush=True
)
if nr == "0":
    # Aufrufaufwand: gleiche Arbeit als kleine Felder (Schicht ~ 92 KB) gegen ein grosses Feld
    f = np.random.rand(77, 153)
    g = np.random.rand(77, 153)
    o = np.empty_like(f)
    N = 20000
    a = time.perf_counter()
    for _ in range(N):
        np.add(f, g, out=o)
    klein = (time.perf_counter() - a) / N
    F = np.random.rand(N // 200, 77, 153)
    G = np.random.rand(N // 200, 77, 153)
    O = np.empty_like(F)
    a = time.perf_counter()
    np.add(F, G, out=O)
    gross = (time.perf_counter() - a) / (N // 200)
    print(
        f"np.add je Schicht-Feld: {klein * 1e6:.1f} us als Einzelaufruf, {gross * 1e6:.1f} us im Stapel (Aufrufaufwand {max(klein - gross, 0) * 1e6:.1f} us)",
        flush=True,
    )
