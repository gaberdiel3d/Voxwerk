"""Welches Mass fuer "kleine Aenderung von x" taugt als Abbruchkriterium?

**Warum die Frage so und nicht anders gestellt ist.** Das Konzept sagt
(Abschnitt "Rechengenauigkeit", mit [A] als Annahme gekennzeichnet):
"Abbruchtoleranz 1e-3 fuer die **Aenderung der Entwurfsvariablen**", und M2
soll sie abstimmen. Es sagt **nicht** "Maximum der Aenderung". Die
Implementierung hat das Maximum gewaehlt, und genau das ist unerreichbar:
Einzelne Randelemente springen immer (Fehler 26). Am Testteil stand bei
Iteration 149 `max|dx| = 0,1696`, waehrend die Nachgiebigkeit ueber sechs
Iterationen nur um 0,034 Prozent schwankte.

Ein anderes **Mass derselben Groesse** bleibt damit innerhalb des Konzepts --
kein Abweichen, nur eine Abstimmung, die M2 ohnehin vorgesehen hat. Gemessen
werden deshalb mehrere Masse fuer `|dx|` je Iteration:

    max, Wurzel aus dem Mittel der Quadrate, Mittel, 99-Prozent-Quantil,
    Anteil der Elemente mit |dx| > 0,01

**Der zweite Fehler, der behoben wird.** Der erste Durchgang hat die Guete
eines Haltepunkts an `max|drho|` gemessen -- also an genau der Groesse, von
der er zeigen wollte, dass sie von Einzelelementen bestimmt wird. Gemessen
wird jetzt, was zaehlt:

    Anteil der Elemente, deren **Binarisierung** sich noch aendert
        (das ist das gedruckte Bauteil),
    Anteil mit |drho| > 0,1,
    relative Abweichung der Nachgiebigkeit,
    Grauanteil.

**Wie die Daten entstehen.** Der Lauf wird in Abschnitten von **einer**
Iteration gefahren und zwischen den Abschnitten fortgesetzt. Das ist seit dem
13.10.2026 bitgenau, also dieselbe Bahn wie ein durchgehender Lauf -- nur
dass jeder Zwischenentwurf greifbar ist. Damit laesst sich jedes Kriterium
hinterher ohne weitere Rechnung bewerten.

Aufruf (unbedingt mit -u, sonst erscheint die Ausgabe erst am Ende):

    python -u spikes/aenderungsmass.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from beta_ende import FAELLE, baue  # noqa: E402

from strukturoptimierer.design.mindestgroesse import binarisiere  # noqa: E402
from strukturoptimierer.optimize import Konstanten, fuehre_lauf_aus  # noqa: E402

# **Die Faelle kommen aus `beta_ende.py` und sind nicht selbst gestellt.** Der
# erste Durchgang dieses Spikes benutzte drei ad-hoc-Quader, deren
# Filterradius 17 bis 51 Prozent der kleinsten Kante in der Schichtebene
# einnahm -- bei einer dokumentierten Grenze von etwa 17 Prozent. Gemessen
# wurde damit der Filter am Anschlag und nicht die gestellte Frage; das ist
# Fehler 59. Die etablierten Faelle sind bemasst und ihre Bemassung ist
# begruendet (Feld `warum`).

MASSE = ("max", "rms", "mittel", "q99", "anteil>0,01")


def masse_von(dx: np.ndarray) -> dict[str, float]:
    """Fuenf Masse fuer dieselbe Groesse: die Aenderung der Entwurfsvariablen."""
    a = np.abs(dx)
    return {
        "max": float(a.max()),
        "rms": float(np.sqrt(np.mean(a**2))),
        "mittel": float(a.mean()),
        "q99": float(np.quantile(a, 0.99)),
        "anteil>0,01": float(np.mean(a > 0.01)),
    }


def fahre_einzeln(aufgabe, grenze: int):
    """Faehrt den Lauf Iteration fuer Iteration und sichert alles unterwegs."""
    konstanten = Konstanten(max_iterationen=grenze)
    stand = None
    x_vorher = None
    reihen: list[dict] = []
    dichten: list[np.ndarray] = []
    for i in range(1, grenze + 1):
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=i),
            start=None if stand is None else stand[0],
            erste_iteration=0 if stand is None else stand[1],
            bezug=None if stand is None else stand[2],
            optimiererzustand=None if stand is None else stand[3],
        )
        e = lauf.ergebnis
        zeile = {"iteration": i - 1, "c": e.nachgiebigkeit, "grau": e.grauanteil}
        if x_vorher is not None:
            zeile.update(masse_von(e.x - x_vorher))
        reihen.append(zeile)
        dichten.append(e.dichte.copy())
        x_vorher = e.x.copy()
        stand = (e.x, i, e.bezug, e.optimiererzustand)
    return konstanten, reihen, dichten


def spanne(werte) -> float:
    klein = min(werte)
    return (max(werte) / klein - 1.0) if klein > 0.0 else float("inf")


def guete(feld: np.ndarray, ende: np.ndarray) -> dict[str, float]:
    """Wie weit ist dieser Entwurf vom endgueltigen weg -- in Groessen, die zaehlen."""
    return {
        "binaer_anders": float(np.mean(binarisiere(feld) != binarisiere(ende))),
        "anteil>0,1": float(np.mean(np.abs(feld - ende) > 0.1)),
    }


def main(argv=None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("--iterationen", type=int, default=150)
    args = zerleger.parse_args(argv)
    arbeit = Path(__file__).parent / "_aenderung"

    arbeit.mkdir(parents=True, exist_ok=True)
    for fall in FAELLE:
        name = fall.name
        aufgabe = baue(fall)
        print(f"\n=== {name}: {aufgabe.zonen.n_aktiv} aktive Elemente ===", flush=True)
        print(f"    {fall.warum}", flush=True)
        k, reihen, dichten = fahre_einzeln(aufgabe, args.iterationen)
        ende = dichten[-1]

        print("  Die fuenf Masse fuer |dx| im Verlauf:")
        print(f"    {'Iter':>5} " + " ".join(f"{m:>12}" for m in MASSE) + f" {'c':>10}")
        for i in (20, 50, 99, 100, 101, 110, 120, 130, 140, 149):
            if i < len(reihen) and "max" in reihen[i]:
                z = reihen[i]
                print(
                    f"    {i:>5} " + " ".join(f"{z[m]:>12.5f}" for m in MASSE) + f" {z['c']:>10.4f}"
                )

        # Der Rauschboden: Auch zwei aufeinanderfolgende spaete Iterationen
        # unterscheiden sich noch. Besser als das kann kein Haltepunkt sein,
        # und daran ist einer zu messen.
        boden = guete(dichten[-2], ende)
        print(
            f"\n  Rauschboden (Iteration {len(reihen) - 2} gegen {len(reihen) - 1}): "
            f"binaer anders {boden['binaer_anders']:.2%}, >0,1 {boden['anteil>0,1']:.2%}"
        )
        print(f"  Fortsetzung fertig ab Iteration {k.fortsetzung_fertig_ab}")

        # **Die Reihe wird gesichert.** Sonst kostet jede weitere Schwelle einen
        # neuen Lauf von einer halben Stunde -- und genau das ist beim ersten
        # Durchgang passiert.
        ziel = arbeit / f"{name}.csv"
        spalten = ["iteration", "c", "grau", *MASSE, "binaer_anders", "anteil>0,1"]
        zeilen = [";".join(spalten)]
        for i, z in enumerate(reihen):
            g = guete(dichten[i], ende)
            werte = [z["iteration"], z["c"], z["grau"]]
            werte += [z.get(m, float("nan")) for m in MASSE]
            werte += [g["binaer_anders"], g["anteil>0,1"]]
            zeilen.append(";".join(str(w) for w in werte))
        ziel.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
        print(f"  Reihe gesichert: {ziel}")

        # Wo wuerde welches Mass mit welcher Schwelle feuern, und was kostet es?
        print(
            f"\n    {'Mass':>12} {'Schwelle':>9} {'feuert':>7} {'gespart':>8} "
            f"{'binaer anders':>14} {'>0,1':>7} {'dc':>8}"
        )
        for mass in MASSE:
            werte = [r.get(mass) for r in reihen]
            for schwelle in (0.2, 0.1, 0.05, 0.02, 0.01, 5e-3, 1e-3):
                treffer = None
                for i in range(k.fortsetzung_fertig_ab, len(reihen)):
                    if werte[i] is not None and werte[i] <= schwelle:
                        treffer = i
                        break
                if treffer is None:
                    continue
                g = guete(dichten[treffer], ende)
                dc = reihen[treffer]["c"] / reihen[-1]["c"] - 1.0
                print(
                    f"    {mass:>12} {schwelle:>9.4g} {treffer:>7} "
                    f"{args.iterationen - 1 - treffer:>8} {g['binaer_anders']:>13.2%} "
                    f"{g['anteil>0,1']:>6.2%} {dc:>7.2%}"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
