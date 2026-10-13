"""Reichen 150 Iterationen -- mit dem Ueberhangfilter in der Kette?

**Zwei Fragen, eine Messung.**

1. Vorgemerkt seit M5: "`beta_ende = 16` und der beta-Fahrplan sind an einer
   Kette **ohne** Filter gemessen." Der Ueberhangfilter kam am 10.10.2026
   dazu. Dass die Zahlen uebertragen, ist plausibel, aber ungemessen.
2. Die Messung zum Abbruchkriterium (13.10.2026) hat an drei Aufgaben
   gefunden, dass die Nachgiebigkeit am Iterationslimit noch um 0,2 bis 0,6
   Prozent je zehn Iterationen faellt -- die Laeufe waeren also nicht fertig.

**Warum Frage 2 nicht fuer sich stehen kann.** Die drei Aufgaben von damals
waren falsch bemasst: Ihr Filterradius lag bei 17 bis 51 Prozent der
kleinsten Kante in der Schichtebene. Dokumentiert ist, dass die Schleife ab
etwa 17 Prozent nicht mehr konvergiert -- gemessen wurde also die bekannte
Ueberlastung des Filters und nicht das Iterationsbudget. Derselbe Fehler wie
Fehler 54, und Lehre 31 warnt davor.

Gerechnet wird deshalb an den **etablierten** Faellen aus `beta_ende.py`,
deren Bemassung geprueft ist (Fall "aufgeloest": Filterradius 12,8 Prozent der
Hoehe), und mit der Frage, die wirklich zaehlt: **Aendert sich das Bauteil,
wenn man laenger rechnen laesst?**

Gemessen je Fall:

* c, Grauanteil und kleinster Durchmesser, bei 150 und bei 250 Iterationen
* Nachlauf: Verbesserung von c ueber die letzten zehn Iterationen
* **Unterschied im Bauteil**: Anteil der Elemente, deren Binarisierung sich
  zwischen 150 und 250 Iterationen unterscheidet

Der letzte Wert entscheidet. Faellt er in die Groessenordnung des
Rauschbodens (gemessen 0,02 bis 0,46 Prozent zwischen zwei
aufeinanderfolgenden spaeten Iterationen), dann sind 150 genug und das
Abbruchkriterium kann greifen. Ist er deutlich groesser, fehlt Rechenzeit.

Aufruf (mit -u, sonst erscheint die Ausgabe erst am Ende):

    python -u spikes/iterationsbudget.py
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from beta_ende import FAELLE, VOXEL, baue  # noqa: E402

from strukturoptimierer.design.mindestgroesse import binarisiere, miss_mindestgroesse  # noqa: E402
from strukturoptimierer.design.stufen import radius_aus_mindestdurchmesser  # noqa: E402
from strukturoptimierer.optimize import Konstanten, fuehre_lauf_aus  # noqa: E402

BUDGETS = (150, 250)


def nachlauf(protokoll, letzte: int = 10) -> float:
    """Relative Verbesserung von c ueber die letzten Iterationen.

    Positiv heisst: Der Lauf verbessert sich noch.
    """
    if len(protokoll) <= letzte:
        return float("nan")
    return protokoll[-letzte - 1].nachgiebigkeit / protokoll[-1].nachgiebigkeit - 1.0


def spanne(protokoll, fenster: int = 20) -> float:
    """Spanne von c im Fenster -- das Mass, das `pruefe_konvergenz` benutzt."""
    werte = [z.nachgiebigkeit for z in protokoll[-fenster:]]
    return max(werte) / min(werte) - 1.0


def main(argv=None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("--budgets", type=int, nargs="+", default=list(BUDGETS))
    args = zerleger.parse_args(argv)

    print("Reichen 150 Iterationen, mit dem Ueberhangfilter in der Kette?")
    for fall in FAELLE:
        aufgabe = baue(fall)
        r = radius_aus_mindestdurchmesser(fall.min_durchmesser_mm)
        print(
            f"\n=== Fall '{fall.name}': {aufgabe.gitter.nel} Elemente, "
            f"R_xy = {r:.2f} mm = {r / fall.hoehe:.1%} der Hoehe ===",
            flush=True,
        )
        print(f"    {fall.warum}", flush=True)
        print(
            f"  {'Budget':>7} {'c':>11} {'grau':>7} {'Nachlauf/10it':>14} "
            f"{'Spanne/20it':>12} {'d_min':>10} {'Kruemel':>8} Warnung",
            flush=True,
        )
        felder: dict[int, np.ndarray] = {}
        werte_c: dict[int, float] = {}
        for budget in args.budgets:
            lauf = fuehre_lauf_aus(aufgabe, konstanten=Konstanten(max_iterationen=budget))
            e = lauf.ergebnis
            felder[budget] = e.dichte.copy()
            werte_c[budget] = e.nachgiebigkeit
            if fall.mindestgroesse_messbar:
                m = miss_mindestgroesse(e.dichte, aufgabe.gitter, kruemelgrenze_mm2=4.0 * VOXEL**2)
                d, kruemel = f"{m.durchmesser_tragend_mm:.3f}", str(len(m.kruemel))
            else:
                d, kruemel = "-", "-"
            print(
                f"  {budget:>7} {e.nachgiebigkeit:>11.4f} {e.grauanteil:>6.2%} "
                f"{nachlauf(e.protokoll):>13.3%} {spanne(e.protokoll):>11.3%} "
                f"{d:>10} {kruemel:>8} {'ja' if e.warnungen else 'nein'}",
                flush=True,
            )
            for w in e.warnungen:
                print(f"      {w[:110]}", flush=True)

        # Der Wert, der entscheidet: Aendert sich das gedruckte Bauteil?
        klein, gross = min(args.budgets), max(args.budgets)
        a, b = binarisiere(felder[klein]), binarisiere(felder[gross])
        besser = werte_c[klein] / werte_c[gross] - 1.0
        print(
            f"\n  Von {klein} auf {gross} Iterationen: "
            f"{float(np.mean(a != b)):.2%} der Elemente wechseln die Binarisierung, "
            f"c wird um {besser:.3%} besser.",
            flush=True,
        )
        print(
            "  Rauschboden zum Vergleich: 0,02 bis 0,46 % zwischen zwei "
            "aufeinanderfolgenden spaeten Iterationen.",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
