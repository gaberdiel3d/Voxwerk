"""auswertung_abbruch.py

Messskript der Beschleunigungsreihe vom 17.11.2026 (Ergebnisse: docs/beschleunigung_und_speicher.md,
docs/arbeitsstand.md). Spike, kein Produktcode; Aufruf siehe Quelltext. Pfade auf Eingabedateien
(Checkpoints, Konfiguration test1_1mm.yaml) stammen aus dem Arbeitsordner der Sitzung und sind
anzupassen.
"""

# ruff: noqa -- Spike mit dichter Rechenschreibweise, kein Produktcode

import json, sys, numpy as np

for name in sys.argv[1:]:
    z = [json.loads(l) for l in open(rf"{name}\verlauf.jsonl", encoding="utf-8") if l.strip()]
    c = np.array([r["nachgiebigkeit"] for r in z])
    v = np.array([r["volumenanteil"] for r in z])
    dx = np.array([r["aenderung"] for r in z])
    rms = np.array([r["aenderung_rms"] for r in z])
    s = np.array([r["sekunden"] for r in z])
    grau = np.array([r["grauanteil"] for r in z])
    ph = [r["phase"] for r in z]
    n = len(c)
    cf = c[-1]
    print(
        f"== {name}: {n} Iterationen, c_end {cf:.4f}, V_end {v[-1]:.4f}, Summe {s.sum():.0f} s, b1n ab {ph.index('b1n') if 'b1n' in ph else None}"
    )
    for tol in (0.05, 0.02, 0.01, 0.005):
        ok = np.abs(c - cf) / cf <= tol
        # erste Iteration, ab der c dauerhaft innerhalb tol bleibt
        i = next((k for k in range(n) if ok[k:].all()), None)
        print(
            f"  c dauerhaft innerhalb {tol * 100:.1f} %: ab Iteration {i}  (Zeit bis dahin {s[: i + 1].sum():.0f} s von {s.sum():.0f} s)"
            if i is not None
            else f"  c dauerhaft innerhalb {tol * 100:.1f} %: nie"
        )
    for it in (50, 75, 100, 125, 149):
        if it < n:
            print(
                f"  Iteration {it}: c {c[it]:.3f}, V {v[it]:.4f}, dx {dx[it]:.4f}, rms {rms[it]:.4f}, grau {grau[it]:.3f}"
            )
    # aenderung_rms in den letzten Zehnern
    print(
        "  rms-Mittel je 25 Iterationen:",
        [round(float(rms[k : k + 25].mean()), 4) for k in range(0, n, 25)],
    )
