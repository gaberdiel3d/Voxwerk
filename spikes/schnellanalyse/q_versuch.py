# ruff: noqa: E501, E402  -- Spike: Zeilenlaenge nicht gepflegt
# Versuch: Spannungsexponent q und Festigkeitsbedingung am Kragarm.
# Aufruf: q_versuch.py <q> <reduktion> <kante_mm> <iterationen> <last_N>
import functools
import sys
import time
from dataclasses import replace
from pathlib import Path

import voxwerk.optimize.funktionale as F
from voxwerk.config.lesen import ZielAngabe, lies_konfiguration
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.optimize import Konstanten
from voxwerk.optimize.lauf import fuehre_lauf_aus
from voxwerk.postprocess.fertigstellen import fertiges_netz
from voxwerk.strength.bedingung import Festigkeitsbedingung
from voxwerk.strength.pruefung import pruefe_festigkeit

q, red, h, iters, last = (
    float(sys.argv[1]),
    float(sys.argv[2]),
    float(sys.argv[3]),
    int(sys.argv[4]),
    float(sys.argv[5]),
)
k = lies_konfiguration(Path("e:/Projekte/strukturoptimierer/examples/test1_kragarm.yaml"))
kraft = replace(k.kraefte[0], kraft_N=(0.0, 0.0, -last))
k = replace(k, voxelgroesse_mm=h, ziel=ZielAngabe("prozent", red), kraefte=(kraft,))
aufgabe = baue_aufgabe(k).aufgabe

verlauf: list[tuple[float, float, float]] = []
orig = Festigkeitsbedingung.auswerten


def mess(self, s, nachfuehren=True):
    r = orig(self, s, nachfuehren)
    if nachfuehren:
        verlauf.append((r.wert, r.hoechste, r.normierung))
    return r


Festigkeitsbedingung.auswerten = mess
F.festigkeit_und_ableitung = functools.partial(F.festigkeit_und_ableitung, spannungsexponent=q)

zeilen = []
t0 = time.perf_counter()
lauf = fuehre_lauf_aus(
    aufgabe,
    konstanten=Konstanten(max_iterationen=iters),
    mit_festigkeit=(len(sys.argv) < 7 or sys.argv[6] != "ohne"),
    mindestgroesse_robust=not aufgabe.drucker.isotrop,
    rueckmeldung=zeilen.append,
)
dt = time.perf_counter() - t0
dichte = lauf.ergebnis.dichte
sw = fertiges_netz(dichte, aufgabe).schwelle
try:
    aus = pruefe_festigkeit(
        aufgabe, dichte, schwelle=sw, vorlage=lauf.funktionale.operator
    ).auslastung()
except RuntimeError as e:
    aus = float("nan")
    print("Pruefung gescheitert:", e)
print(f"q={q} red={red} h={h} elemente={aufgabe.gitter.nel} lastN={last}")
verlauf = verlauf or [(float("nan"),) * 3]
for i in (0, 9, 10, 19, 20, 29, 39, 59, 79, 99, 119, len(verlauf) - 1):
    if 0 <= i < len(verlauf):
        g, hoch, c = verlauf[i]
        print(f"  it {i:3d}: G={g:8.3f} hoechste={hoch:8.3f} c={c:10.1f}")
print(
    f"ENDE G={verlauf[-1][0]:.3f}  Auslastung binarisiert={aus:.3f}  V={lauf.ergebnis.volumenanteil if hasattr(lauf.ergebnis, 'volumenanteil') else float('nan')}  sek={dt:.0f}"
)
