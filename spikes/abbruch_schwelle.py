"""Wann darf die Schleife abbrechen? Gemessen an richtig bemassten Aufgaben.

**Warum diese Messung noch einmal gemacht wird.** Der erste Durchgang
(13.10.2026) kam zum Schluss, ein Abbruchkriterium bringe nichts, weil die
Laeufe bei 150 Iterationen noch nicht fertig seien. Die drei Aufgaben dort
waren aber falsch bemasst: Filterradius 17 bis 51 Prozent der kleinsten Kante
in der Schichtebene, bei einer dokumentierten Grenze von etwa 17 Prozent.
Gemessen wurde die bekannte Ueberlastung des Filters, nicht das
Iterationsbudget.

An den etablierten Faellen aus `beta_ende.py` (Filterradius 12,8 Prozent) sieht
es anders aus, gemessen mit `spikes/iterationsbudget.py`:

| | Nachlauf je 10 Iterationen | Spanne ueber 20 | Bauteil 150 -> 250 |
|---|---|---|---|
| fein | 0,006 % | 0,026 % | 0,00 % |
| aufgeloest | 0,024 % | 0,055 % | 0,36 % |

Die Laeufe **setzen sich** also. Damit kann ein Abbruchkriterium greifen, und
die Frage lautet wieder: welches Mass, welches Fenster, welche Schwelle?

**Ein Fehler des ersten Durchgangs wird hier vermieden.** Dort feuerte das
Kriterium bei lockerer Schwelle genau bei `fortsetzung_fertig_ab`, also in dem
Moment, in dem beta seinen Endwert gerade erreicht -- und danach aenderte sich
der Entwurf noch stark. Der Grund: Das Fenster lag **vor** dem letzten
beta-Sprung und sah die Ebene davor. Das Fenster muss deshalb vollstaendig
hinter dem letzten Sprung liegen: `fortsetzung_fertig_ab + W`.

Gemessen wird je Fall und Kandidat:

* bei welcher Iteration das Kriterium feuert und wie viele es spart
* **wie weit das Bauteil dort vom lange gerechneten weg ist** -- Anteil der
  Elemente, deren Binarisierung sich gegen den 250-Iterationen-Lauf
  unterscheidet. Das ist der Wert, der entscheidet.
* was es an Nachgiebigkeit kostet

Aufruf (mit -u):

    python -u spikes/abbruch_schwelle.py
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
from strukturoptimierer.optimize import Konstanten, fuehre_lauf_aus  # noqa: E402

LANG = 250
FENSTER = (10, 20)
SCHWELLEN = (1e-3, 3e-4, 1e-4)


def spanne(werte) -> float:
    klein = min(werte)
    return (max(werte) / klein - 1.0) if klein > 0.0 else float("inf")


def feuert_bei(protokoll, fenster: int, schwelle: float, ab: int) -> int | None:
    """Erste Iteration, in der das Fenster ganz hinter `ab` liegt und ruhig ist.

    `ab` ist die Iteration, in der beta seinen Endwert erreicht. Das Fenster
    muss **vollstaendig danach** liegen -- sonst sieht es die Ebene vor dem
    letzten Sprung und haelt sie fuer Konvergenz. Genau das ist im ersten
    Durchgang passiert.
    """
    c = [z.nachgiebigkeit for z in protokoll]
    grau = [z.grauanteil for z in protokoll]
    for i in range(ab + fenster, len(c) + 1):
        if spanne(c[i - fenster : i]) <= schwelle and grau[i - 1] <= 0.25:
            return i
    return None


def main(argv=None) -> int:
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("--lang", type=int, default=LANG)
    args = zerleger.parse_args(argv)

    print("Wann darf die Schleife abbrechen? Richtig bemasste Aufgaben.")
    for fall in FAELLE:
        aufgabe = baue(fall)
        k_lang = Konstanten(max_iterationen=args.lang)
        lang = fuehre_lauf_aus(aufgabe, konstanten=k_lang).ergebnis
        bezug_feld = binarisiere(lang.dichte)
        print(
            f"\n=== Fall '{fall.name}': {aufgabe.gitter.nel} Elemente, "
            f"beta endgueltig ab {k_lang.fortsetzung_fertig_ab} ===",
            flush=True,
        )
        print(f"  Lang gerechnet ({args.lang}): c = {lang.nachgiebigkeit:.4f}", flush=True)
        print(
            f"\n  {'W':>3} {'eps':>7} {'feuert':>7} {'spart von 150':>14} "
            f"{'Bauteil anders':>15} {'dc':>8} {'d_min':>9}",
            flush=True,
        )
        gesehen: dict[int, tuple[float, float, str]] = {}
        for fenster in FENSTER:
            for schwelle in SCHWELLEN:
                i = feuert_bei(lang.protokoll, fenster, schwelle, k_lang.fortsetzung_fertig_ab)
                if i is None:
                    print(f"  {fenster:>3} {schwelle:>7.0e} {'nie':>7}", flush=True)
                    continue
                if i not in gesehen:
                    kurz = fuehre_lauf_aus(
                        aufgabe, konstanten=Konstanten(max_iterationen=i)
                    ).ergebnis
                    anders = float(np.mean(binarisiere(kurz.dichte) != bezug_feld))
                    dc = kurz.nachgiebigkeit / lang.nachgiebigkeit - 1.0
                    if fall.mindestgroesse_messbar:
                        m = miss_mindestgroesse(
                            kurz.dichte, aufgabe.gitter, kruemelgrenze_mm2=4.0 * VOXEL**2
                        )
                        d = f"{m.durchmesser_tragend_mm:.3f}"
                    else:
                        d = "-"
                    gesehen[i] = (anders, dc, d)
                anders, dc, d = gesehen[i]
                print(
                    f"  {fenster:>3} {schwelle:>7.0e} {i:>7} {150 - i:>14} "
                    f"{anders:>14.2%} {dc:>7.2%} {d:>9}",
                    flush=True,
                )
    print(
        "\nLesart: Ein Kandidat taugt, wenn 'Bauteil anders' im Rauschboden liegt\n"
        "(0,02 bis 0,46 % zwischen zwei aufeinanderfolgenden spaeten Iterationen)\n"
        "und dabei nennenswert Iterationen spart."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
