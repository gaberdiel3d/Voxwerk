# ruff: noqa: E501, B007  -- Spike: Zeilenlaenge und Schleifenvariable nicht gepflegt
import re
from pathlib import Path

import numpy as np


def lies(p):
    t = Path(p).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"Auslastung ([\d.]+) \(", t)
    v = re.search(r"Auslastung des vollen Entwurfsraums: ([\d.]+)", t)
    return (float(m.group(1)), float(v.group(1))) if m and v else None


teile = {
    "w": ("H_w_h1.5", "R_w", "Winkel 1,0 mm"),
    "x": ("H_x_h2.0", "R_x", "x_achse 1,33 mm"),
    "t": ("H_t_h3.0", "R_t", "Kragarm 2,0 mm"),
}
print(
    "Stuetzpunkte: Kurzlauf (60 It.) auf grobem Gitter bei 40/70/85 %; Vorhersage fuer 60 und 75 % gegen Referenz (150 It., normales Gitter)"
)
print("Teil              Red  R_vorhergesagt  R_Referenz  Abweichung")
fehler = []
for k, (grob, ref, name) in teile.items():
    stuetz = []
    for r in (40, 70, 85):
        a = lies(f"K_k60_{grob}_r{r}.log")
        stuetz.append((1 - r / 100, a[0] / a[1]))
    lv = np.log([s[0] for s in stuetz])
    lr = np.log([s[1] for s in stuetz])
    koef = np.polyfit(lv, lr, 2)  # drei Punkte: exakt
    for r in (60, 75):
        V = 1 - r / 100
        vor = float(np.exp(np.polyval(koef, np.log(V))))
        a = lies(f"{ref}_r{r}.log")
        referenz = a[0] / a[1]
        fehler.append(vor / referenz - 1)
        print(
            f"{name:16s} {r:3d}   {vor:8.2f}        {referenz:8.2f}     {100 * (vor / referenz - 1):+6.1f}%"
        )
print(
    f"mittlerer Betrag der Abweichung {100 * np.mean(np.abs(fehler)):.1f} %, groesste {100 * max(np.abs(fehler)):.1f} %"
)

print()
print(
    "Haltegrenze: Reduktion, bei der R den Wert R_krit erreicht (R_krit = Grenze / Auslastung des vollen Raums)"
)
print(
    "Teil              R_krit  Reduktion vorhergesagt  Reduktion Referenz   Differenz (Prozentpunkte)"
)
diffs = []
for k, (grob, ref, name) in teile.items():
    stuetz = []
    for r in (40, 70, 85):
        a = lies(f"K_k60_{grob}_r{r}.log")
        stuetz.append((1 - r / 100, a[0] / a[1]))
    koef = np.polyfit(np.log([s[0] for s in stuetz]), np.log([s[1] for s in stuetz]), 2)
    rr = np.array([40, 60, 75, 85])
    Rr = np.array([lies(f"{ref}_r{r}.log")[0] / lies(f"{ref}_r{r}.log")[1] for r in rr])
    rs = np.linspace(40, 85, 451)
    vor = np.exp(np.polyval(koef, np.log(1 - rs / 100)))
    refk = np.interp(rs, rr, Rr)  # stueckweise linear durch die vier Referenzpunkte
    for krit in (1.5, 2.0, 2.5, 3.0, 4.0):
        if not (refk.min() <= krit <= refk.max() and vor.min() <= krit <= vor.max()):
            continue
        rv = float(rs[np.argmax(vor >= krit)])
        rf = float(rs[np.argmax(refk >= krit)])
        diffs.append(rv - rf)
        print(
            f"{name:16s} {krit:5.1f}      {rv:6.1f} %               {rf:6.1f} %            {rv - rf:+5.1f}"
        )
d = np.array(diffs)
print(
    f"mittlerer Betrag {np.abs(d).mean():.1f} Prozentpunkte, groesste {np.abs(d).max():.1f}; zu optimistisch (vorhergesagt > Referenz) in {int((d > 0).sum())} von {len(d)} Faellen"
)
