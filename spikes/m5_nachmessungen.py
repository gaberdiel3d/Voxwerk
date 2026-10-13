"""Die zwei Nachmessungen, die M5 noch offen hatte.

Beides sind Voreinstellungen, die **ohne** den Ueberhangfilter gemessen
wurden und mit ihm in der Kette nicht unbesehen weitergelten:

**1. Mindestdurchmesser.** Langelaar (2017), Abschnitt 3.4.4: "Neither the AM
filter nor the Heaviside projection preserve length scale." Dass unsere
Herleitung `R_xy = d_min / 0,59` eingehalten wird, ist in M2 ohne den Filter
geprueft worden.

**2. Bewegungsgrenze.** In der Arbeit brauchte OC mit dem Filter 0,01 statt
0,05. Unsere Voreinstellung ist 0,2; wir rechnen mit MMA, aber ob das traegt,
ist ungemessen. Kumar und Fernandez (arXiv 2204.07333) nutzen eine
beta-abhaengige Grenze, die mit steigender Schaerfe kleiner wird.

## Warum der Aufbau so aussieht

Der erste Anlauf dieser Messung war unbrauchbar, und beide Gruende stehen
hier, damit sie nicht wiederkehren.

**Der Filterradius muss zum Bauteil passen.** Ich hatte `d_min = 4,0 mm` bei
1,0 mm Voxelkante gewaehlt, um die Faustregel `h <= d_min / 3` zu erfuellen --
und nicht nachgerechnet, was daraus fuer den Radius folgt: `R_xy = 4,0/0,59 =
6,78 mm` auf einem 24 mm breiten Balken, also 28 Prozent. Alle vier Laeufe
pendelten. `befunde.md` sagt dazu zweierlei: Der Grauanteil waechst legitim
mit dem Radius, **und** eine einfache Regel "bis x Prozent geht es" gibt es
nicht -- bei niedrigem Volumenanteil versagt die Schleife schon bei 10
Prozent. Gehalten wird sich deshalb an einen dokumentiert konvergierenden
Fall: Kragarm mit `R_xy / Biegehoehe` um 10 Prozent bei Volumenanteil 0,35
bis 0,40.

Hier: `d_min = 3,0 mm` bei 1,0 mm Voxelkante (Faustregel genau erfuellt),
`R_xy = 5,08 mm`, Biegehoehe 52 mm -- also 9,8 Prozent. Der Lauf hat
30 Schichten in Druckrichtung, damit der Filter etwas zu tun hat.

**Den Filter abzuschalten heisst, die Stufe weglassen.** Im ersten Anlauf
hatte ich stattdessen den Ueberhangwinkel auf 89 Grad gestellt, in der
Annahme, damit sei jede Lage gestuetzt und der Filter wirkungslos. Das ist
falsch: Bei 89 Grad ist der Stuetzbereich riesig, `Q` wird aus hunderten
Versaetzen geeicht, und es kam `c = 31.821.785` statt 113 heraus. 89 Grad ist
keine Abschaltung, sondern ein anderer Filter. Die Kette wird deshalb von
Hand gebaut, einmal mit und einmal ohne die Stufe -- derselbe Codeweg, nur
eine Stufe Unterschied.

Aufruf:
    python -u spikes/m5_nachmessungen.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.core import Gitter, Lastfall, Zonen  # noqa: E402
from strukturoptimierer.design import (  # noqa: E402
    Dichtefilter,
    Entwurfskette,
    HeavisideProjektion,
    Zonenmaske,
)
from strukturoptimierer.design.mindestgroesse import (  # noqa: E402
    faustregel_voxelkante,
    miss_mindestgroesse,
)
from strukturoptimierer.fem.operator import FEOperator  # noqa: E402
from strukturoptimierer.manufacturing import Ueberhangfilter  # noqa: E402
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from strukturoptimierer.optimize import Funktionale, Konstanten, optimiere  # noqa: E402

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)

BIEGEHOEHE, TIEFE, SCHICHTEN = 52, 10, 30  # Elemente
VOXEL = 1.0
D_MIN = 3.0
R_XY = D_MIN / 0.59
BRUECKE = 5.0
ZIEL = 0.40


def aufbau():
    """Stehender Kragarm: unten eingespannt, oben eine Querkraft in -x.

    Gebogen wird um y, tragend ist also die Ausdehnung in x -- das ist die
    "Biegehoehe", gegen die der Filterradius zu halten ist.
    """
    gitter = Gitter(BIEGEHOEHE, TIEFE, SCHICHTEN, h_mm=VOXEL)
    zonen = Zonen(
        aktiv=np.ones(gitter.nel, dtype=bool),
        fest=np.zeros(gitter.nel, dtype=bool),
        leer=np.zeros(gitter.nel, dtype=bool),
    )
    knoten = gitter.knotenkoordinaten()
    gesperrt = gitter.freiheitsgrade(np.flatnonzero(knoten[:, 2] < 1e-9))
    operator = FEOperator(gitter, steifigkeit(PLA), gesperrt)

    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero(knoten[:, 2] > SCHICHTEN * VOXEL - 1e-9)
    kraft[angriff * 3 + 0] = -200.0 / angriff.size
    return gitter, zonen, operator, Lastfall(1, kraft)


def funktionale(gitter, zonen, operator, lastfall, mit_filter: bool) -> Funktionale:
    """Die Kette von Hand, damit der Filter wirklich weggelassen werden kann."""
    stufen = [
        Dichtefilter(gitter, zonen, r_xy_mm=R_XY),
        HeavisideProjektion(beta=1.0),
    ]
    if mit_filter:
        stufen.append(Ueberhangfilter(gitter, zonen, winkel_grad=45.0, bruecken_laenge_mm=BRUECKE))
    stufen.append(Zonenmaske(zonen))
    return Funktionale(zonen, Entwurfskette(*stufen), operator, [lastfall])


def rechne(mit_filter: bool, bewegungsgrenze: float):
    gitter, zonen, operator, lastfall = aufbau()
    f = funktionale(gitter, zonen, operator, lastfall, mit_filter)
    begonnen = time.perf_counter()
    ergebnis = optimiere(
        f,
        ziel_volumenanteil=ZIEL,
        konstanten=Konstanten(bewegungsgrenze=bewegungsgrenze),
    )
    messung = miss_mindestgroesse(ergebnis.dichte, gitter, kruemelgrenze_mm2=4.0 * VOXEL**2)
    # Das Feld sichern. Jede Folgefrage an dasselbe Ergebnis soll keine neun
    # Minuten kosten -- genau daran ist die Deutung dieser Messung zuerst
    # gescheitert: Warum 0,750 mm herauskamen, liess sich hinterher nicht mehr
    # nachsehen.
    ablage = Path(__file__).resolve().parents[1] / "ergebnisse"
    ablage.mkdir(parents=True, exist_ok=True)
    marke = f"{'mit' if mit_filter else 'ohne'}_filter_grenze{bewegungsgrenze:g}"
    np.save(ablage / f"m5_nachmessung_{marke}.npy", ergebnis.dichte)
    return ergebnis, messung, time.perf_counter() - begonnen


def zeile(name, ergebnis, messung, dauer):
    pendelt = any("pendelt" in w for w in ergebnis.warnungen)
    print(
        f"  {name:<22}{ergebnis.nachgiebigkeit:>11.4f}{ergebnis.grauanteil:>8.2%}"
        f"{messung.durchmesser_mm:>12.3f}{len(messung.kruemel):>9}"
        f"{'ja' if pendelt else 'nein':>9}{dauer / 60:>7.1f}m"
    )


def main() -> int:
    print("Die zwei Nachmessungen von M5")
    print(
        f"Stehender Kragarm {BIEGEHOEHE} x {TIEFE} x {SCHICHTEN} mm, Voxel {VOXEL} mm, "
        f"{SCHICHTEN} Schichten"
    )
    print(
        f"d_min = {D_MIN} mm -> {faustregel_voxelkante(D_MIN, VOXEL):.1f} Voxelkanten "
        f"(Faustregel verlangt 3), R_xy = {R_XY:.2f} mm "
        f"= {100.0 * R_XY / BIEGEHOEHE:.1f} % der Biegehoehe"
    )
    print(f"Volumenanteil {ZIEL}, Brueckenlaenge {BRUECKE} mm\n")
    print("=" * 88)

    kopf = (
        f"  {'Fall':<22}{'c':>11}{'Mnd':>8}{'d_min ist':>12}{'Kruemel':>9}{'pendelt':>9}{'Zeit':>8}"
    )

    print("\n[1] Mindestdurchmesser -- haelt die Kette ihn mit dem Filter noch?\n")
    print(kopf)
    vorrat = {}
    for name, mit in (("mit Filter", True), ("ohne Filter", False)):
        e, m, dauer = rechne(mit, Konstanten().bewegungsgrenze)
        vorrat[name] = (e, m, dauer)
        zeile(name, e, m, dauer)
        for w in e.warnungen:
            print(f"      Warnung: {w[:110]}")

    print(f"\n  Vorgabe d_min = {D_MIN:.3f} mm")
    for name, (_e, m, _d) in vorrat.items():
        urteil = "eingehalten" if m.durchmesser_mm >= D_MIN - 1e-9 else "UNTERSCHRITTEN"
        print(f"    {name:<22}{m.durchmesser_mm:>8.3f} mm  -> {urteil}")

    print("\n" + "=" * 88)
    print("\n[2] Bewegungsgrenze -- traegt die Voreinstellung 0,2 mit dem Filter?\n")
    print(kopf)
    for grenze in (0.05, 0.1, 0.2, 0.4):
        if abs(grenze - Konstanten().bewegungsgrenze) < 1e-12:
            e, m, dauer = vorrat["mit Filter"]
        else:
            e, m, dauer = rechne(True, grenze)
        zeile(f"Grenze {grenze:.2f}", e, m, dauer)
        for w in e.warnungen:
            print(f"      Warnung: {w[:110]}")

    print("\n" + "=" * 88)
    print(
        "Lesart [1]: Bleibt der kleinste tragende Durchmesser mit dem Filter bei der\n"
        "Vorgabe, haelt die Herleitung aus M2 auch mit ihm. Faellt er darunter, ist sie\n"
        "ohne den Filter gemessen und gilt nicht mehr.\n\n"
        "Lesart [2]: Gibt eine kleinere Grenze eine deutlich bessere Nachgiebigkeit oder\n"
        "hoert das Pendeln auf, ist 0,2 mit dem Filter zu grob. Liegen alle gleichauf,\n"
        "traegt die Voreinstellung.\n\n"
        "Pendelt irgendein Lauf, ist der Fall selbst nicht in Ordnung und keine der\n"
        "beiden Fragen beantwortet -- dann zuerst den Filterradius pruefen."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
