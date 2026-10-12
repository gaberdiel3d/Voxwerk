"""M5-Pruefstein: der MBB-Balken in vier Baurichtungen gegen Langelaar.

Langelaar (2017), Abschnitt 3.4.1, rechnet den MBB-Balken bei 180 x 60 mit
Filterradius 2,0 Elementen und 300 MMA-Iterationen, einmal je Baurichtung,
und bezieht die Nachgiebigkeit auf den Lauf **ohne** AM-Filter:

    N 111 %,  E 101 %,  S 106 %,  W 100,0 %

Das ist derselbe Typ Vergleichswert wie Ferrari und Sigmund in M2: ein Mass
dafuer, ob unsere Filterstufe das Richtige tut, nicht nur ob sie rechnet.

**Der eigentliche Pruefstein ist die Reihenfolge**, nicht die Dezimalstelle.
N muss am teuersten sein, W praktisch kostenlos, S dazwischen. Diese Aussage
haengt kaum am Gebiet; die absoluten Prozente tun es schon.

Was wir dabei anders machen, **vor** dem Lauf festgehalten, damit es
hinterher nicht als Erklaerung herhalten muss:

1. **2D gegen 3D.** Seine Rechnung ist ebener Spannungszustand, unsere ist H8
   in 3D. Nachgestellt wird eine ein Element dicke Scheibe mit drei in der
   Dickenrichtung gehaltenen Knoten -- gerade so viel, dass keine
   Starrkoerperbewegung uebrig bleibt, und damit dem ebenen Spannungszustand
   nahe. Vergleichbar ist deshalb das Verhaeltnis C/C_ref je Richtung, nicht
   der Absolutwert.
2. **Sein Dichtefilter ist isotrop.** Unserer setzt in Aufbaurichtung
   `R_Z_FAKTOR = 1,5` an. Dieser Lauf gibt `r_z_mm` ausdruecklich gleich
   `r_xy_mm` vor, damit der Filter nicht selbst eine Richtung auszeichnet --
   sonst messen wir ihn mit, nicht den Ueberhangfilter.
3. **Die Eichung von Q** gehoert in der ein Element dicken Scheibe auf
   drei und nicht auf fuenf -- siehe `STUETZEN_EBEN`. Der erste Anlauf dieses
   Vergleichs hatte sie auf fuenf und war damit unbrauchbar.
4. **Welches Gebiet 180 x 60 ist**, steht in unseren Notizen nicht: der halbe
   Balken mit Symmetrieebene oder ein eigenstaendiges Gebiet. Erschlossen aus
   seinen eigenen Zahlen: Bei einem symmetrischen Vollbalken waeren E und W
   Spiegelbilder und muessten gleich herauskommen; sie unterscheiden sich
   (101 gegen 100,0). Also ein eigenstaendiges Gebiet mit MBB-Randbedingungen,
   und so wird es hier nachgestellt. Dass 180 x 60 genau 3:1 ist, die Haelfte
   des klassischen 6:1-MBB, passt dazu. **Erschlossen, nicht nachgelesen** --
   die Arbeit liegt nicht mehr vor.

Was wir **nicht** anders machen, obwohl es in `befunde.md` als Abweichung
vorgemerkt war: Der Strafexponent bleibt bei 3,0 und die Projektion
ausgeschaltet, wie bei ihm. Die Variante "t1" des M2-Spikes kann beides, und
sie zu nutzen ist besser, als die Abweichung zu benennen.

Aufruf:
    python -u spikes/m5_mbb_richtungen.py           # klein, zum Pruefen
    python -u spikes/m5_mbb_richtungen.py --voll    # 180 x 60, 300 Iterationen
"""

from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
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
from strukturoptimierer.fem.operator import FEOperator  # noqa: E402
from strukturoptimierer.manufacturing import Ueberhangfilter  # noqa: E402
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from strukturoptimierer.optimize import Funktionale, Konstanten, optimiere  # noqa: E402

ISOTROP = OrthotropeKennwerte(E1_MPa=1.0, E3_MPa=1.0, nu12=0.3, nu13=0.3, G13_MPa=1.0 / 2.6)

# Seine Zahlen, auf die wir uns beziehen.
LANGELAAR = {"N": 111.0, "E": 101.0, "S": 106.0, "W": 100.0}

LAENGE, HOEHE = 180, 60  # Elemente, wie in der Arbeit
R_MIN = 2.0  # Filterradius in Elementen, isotrop
ITERATIONEN = 300

# **Die Eichung von Q gehoert auf drei, nicht auf fuenf.** Dieses Gitter ist
# ein Element dick, um den ebenen Fall nachzustellen; dort liegen nur drei der
# fuenf Stuetzversaetze im Gebiet. Mit der Vorgabe (fuenf) bricht ein graues
# Feld der Dichte 0,5 ueber die Schichten zusammen -- gemessen 0,108 nach 60
# Schichten und 0,029 nach 180 -- und die graue Phase der Optimierung ist
# lahmgelegt. Das traf E und W mit 180 Schichten dreimal so stark wie N und S
# mit 60, und genau das war die Ursache der ersten, misslungenen Rechnung
# (161,7 und 188,7 statt 101 und 100,0 Prozent).
#
# Drei ist damit keine Erfindung, sondern **treu zu seiner 2D-Rechnung**:
# Q = P + log(3)/log(xi_0), wie in der Ebene.
STUETZEN_EBEN = 3
VOLUMENANTEIL = 0.5


@dataclass(frozen=True)
class Lage:
    """Wie die Balkenachsen im Gitter liegen.

    `laengsachse` und `hochachse` sind die Gitterachsen (0 = x, 1 = y, 2 = z),
    in denen die Laenge und die Hoehe des Balkens verlaufen. Das Vorzeichen
    sagt, ob die Balkenkoordinate mit der Gitterkoordinate steigt oder faellt.
    Die Dickenrichtung ist die uebrige Achse.

    Die Aufbaurichtung ist in unserer Engine immer +z. Eine andere Baurichtung
    entsteht deshalb nicht am Filter, sondern daran, **wie der Balken im
    Gitter liegt**.
    """

    name: str
    laengsachse: int
    laengs_steigt: bool
    hochachse: int
    hoch_steigt: bool

    @property
    def dickenachse(self) -> int:
        return ({0, 1, 2} - {self.laengsachse, self.hochachse}).pop()


# N: Hoehe laeuft mit +z -- der Balken wird von seiner Unterkante aus gebaut.
# S: Hoehe laeuft gegen +z -- er wird auf dem Kopf gebaut.
# E: Laenge laeuft mit +z -- gebaut wird laengs, von der Symmetriekante weg.
# W: Laenge laeuft gegen +z -- laengs, von der Loslagerkante weg.
LAGEN = (
    Lage("N", laengsachse=0, laengs_steigt=True, hochachse=2, hoch_steigt=True),
    Lage("S", laengsachse=0, laengs_steigt=True, hochachse=2, hoch_steigt=False),
    Lage("E", laengsachse=2, laengs_steigt=True, hochachse=0, hoch_steigt=True),
    Lage("W", laengsachse=2, laengs_steigt=False, hochachse=0, hoch_steigt=True),
)


@dataclass(frozen=True)
class Aufbau:
    gitter: Gitter
    zonen: Zonen
    operator: FEOperator
    lastfall: Lastfall


def baue(lage: Lage, laenge: int, hoehe: int) -> Aufbau:
    """Der MBB-Balken, in der angegebenen Lage ins Gitter gelegt.

    Randbedingungen in Balkenkoordinaten, wie bei ihm:
      * Symmetriekante bei L = 0: Verschiebung laengs = 0
      * Loslager bei (L = max, H = 0): Verschiebung hoch = 0
      * Kraft bei (L = 0, H = max) nach unten, Summe 1

    Sie werden in Gitterkoordinaten uebersetzt, nicht neu erfunden -- so
    rechnen alle vier Lagen dieselbe Aufgabe und unterscheiden sich allein in
    ihrer Lage zur Aufbaurichtung +z.
    """
    abmessung = [0, 0, 0]
    abmessung[lage.laengsachse] = laenge
    abmessung[lage.hochachse] = hoehe
    abmessung[lage.dickenachse] = 1
    gitter = Gitter(*abmessung, h_mm=1.0)

    knoten = gitter.knotenkoordinaten()
    laengs = knoten[:, lage.laengsachse]
    hoch = knoten[:, lage.hochachse]
    dick = knoten[:, lage.dickenachse]
    # In Balkenkoordinaten umrechnen: 0 am Anfang, max am Ende.
    if not lage.laengs_steigt:
        laengs = laenge - laengs
    if not lage.hoch_steigt:
        hoch = hoehe - hoch

    gesperrt = []
    # Symmetriekante: keine Verschiebung laengs.
    gesperrt.append(np.flatnonzero(laengs < 1e-9) * 3 + lage.laengsachse)
    # Loslager am anderen Ende, unten.
    gesperrt.append(np.flatnonzero((laengs > laenge - 1e-9) & (hoch < 1e-9)) * 3 + lage.hochachse)
    # Dickenrichtung: drei nicht auf einer Geraden liegende Knoten, gerade so
    # viel, dass keine Starrkoerperbewegung uebrig bleibt. Alles zu halten
    # waere der ebene Dehnungszustand, und das ist seiner nicht.
    ecken = [
        np.flatnonzero((np.abs(laengs - lx) < 1e-9) & (np.abs(hoch - hy) < 1e-9) & (dick < 1e-9))
        for lx, hy in ((0.0, 0.0), (float(laenge), 0.0), (0.0, float(hoehe)))
    ]
    gesperrt.append(np.concatenate(ecken) * 3 + lage.dickenachse)

    operator = FEOperator(gitter, steifigkeit(ISOTROP), np.unique(np.concatenate(gesperrt)))

    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((laengs < 1e-9) & (hoch > hoehe - 1e-9))
    vorzeichen = -1.0 if lage.hoch_steigt else 1.0
    kraft[angriff * 3 + lage.hochachse] = vorzeichen / angriff.size

    nel = gitter.nel
    zonen = Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )
    return Aufbau(gitter, zonen, operator, Lastfall(1, kraft))


def funktionale(aufbau: Aufbau, r_min: float, mit_filter: bool) -> Funktionale:
    """Die Kette. Ohne Projektion und mit isotropem Dichtefilter, wie bei ihm.

    Die Projektion steht mit beta = 1e-9 in der Kette und wirkt dort nicht --
    dieselbe Loesung wie im M2-Spike. Sie ganz herauszunehmen waere eine
    andere Kette als die, die wir sonst rechnen, und dann waere unklar, was
    der Vergleich noch vergleicht.
    """
    stufen = [
        Dichtefilter(aufbau.gitter, aufbau.zonen, r_xy_mm=r_min, r_z_mm=r_min),
        HeavisideProjektion(beta=1e-9),
    ]
    if mit_filter:
        stufen.append(
            Ueberhangfilter(aufbau.gitter, aufbau.zonen, winkel_grad=45.0, n_stuetzen=STUETZEN_EBEN)
        )
    stufen.append(Zonenmaske(aufbau.zonen))
    return Funktionale(aufbau.zonen, Entwurfskette(*stufen), aufbau.operator, [aufbau.lastfall])


def konstanten(iterationen: int) -> Konstanten:
    """p fest bei 3, beta aus -- wie bei ihm, nicht wie bei uns sonst."""
    return Konstanten(
        max_iterationen=iterationen,
        strafexponent_start=3.0,
        strafexponent_ende=3.0,
        beta_start=1e-9,
        beta_ende=1e-9,
        abbruch_aenderung=1e-3,
        abbruch_grauanteil=1.0,  # ohne Projektion bleibt das Feld grau
    )


def laufe(lage: Lage, laenge: int, hoehe: int, r_min: float, iterationen: int, mit_filter: bool):
    aufbau = baue(lage, laenge, hoehe)
    f = funktionale(aufbau, r_min, mit_filter)
    begonnen = time.perf_counter()
    ergebnis = optimiere(f, ziel_volumenanteil=VOLUMENANTEIL, konstanten=konstanten(iterationen))
    return ergebnis, time.perf_counter() - begonnen


def main() -> int:
    zerleger = argparse.ArgumentParser()
    zerleger.add_argument(
        "--voll", action="store_true", help=f"{LAENGE} x {HOEHE}, {ITERATIONEN} Iterationen"
    )
    args = zerleger.parse_args()

    if args.voll:
        laenge, hoehe, iterationen = LAENGE, HOEHE, ITERATIONEN
    else:
        laenge, hoehe, iterationen = 60, 20, 60

    print("MBB-Balken in vier Baurichtungen, gegen Langelaar (2017), 3.4.1")
    print(f"Gitter {laenge} x {hoehe} x 1, R = {R_MIN} isotrop, {iterationen} Iterationen")
    print("p fest bei 3,0, Projektion aus -- wie in der Arbeit.")
    if not args.voll:
        print("\n*** Kleines Gitter: prueft den Aufbau, nicht die Zahlen. ***")
    print("\n" + "=" * 84)

    # Bezug je Gitterform: N und S liegen anders im Gitter als E und W, und
    # ein transponiertes Gitter ist numerisch nicht dasselbe. Den Bezug aus
    # der falschen Form zu nehmen waere ein Fehler, den niemand mehr findet.
    bezug: dict[tuple[int, int, int], float] = {}
    for lage in LAGEN:
        aufbau = baue(lage, laenge, hoehe)
        form = (aufbau.gitter.nelx, aufbau.gitter.nely, aufbau.gitter.nelz)
        if form in bezug:
            continue
        ergebnis, dauer = laufe(lage, laenge, hoehe, R_MIN, iterationen, mit_filter=False)
        bezug[form] = ergebnis.nachgiebigkeit
        print(
            f"\nBezug ohne AM-Filter, Gitter {form}: c = {ergebnis.nachgiebigkeit:.4f} "
            f"({ergebnis.abbruchgrund}, {dauer / 60:.1f} min)"
        )

    print("\n" + "-" * 84)
    print(f"{'Richtung':<10}{'c':>14}{'c/c_ref':>12}{'Langelaar':>12}{'Abweichung':>14}")
    print("-" * 84)

    for lage in LAGEN:
        aufbau = baue(lage, laenge, hoehe)
        form = (aufbau.gitter.nelx, aufbau.gitter.nely, aufbau.gitter.nelz)
        ergebnis, dauer = laufe(lage, laenge, hoehe, R_MIN, iterationen, mit_filter=True)
        anteil = 100.0 * ergebnis.nachgiebigkeit / bezug[form]
        seine = LANGELAAR[lage.name]
        print(
            f"{lage.name:<10}{ergebnis.nachgiebigkeit:>14.4f}{anteil:>11.1f}%"
            f"{seine:>11.1f}%{anteil - seine:>13.1f}%"
        )
        for warnung in ergebnis.warnungen:
            print(f"  Warnung: {warnung[:100]}")

    print("-" * 84)
    print(
        "\nLesart: Der Pruefstein ist die **Reihenfolge** -- N am teuersten, W\n"
        "praktisch kostenlos, S dazwischen. Sie haengt kaum am Gebiet. Die\n"
        "absoluten Prozente haengen daran, dass 180 x 60 als eigenstaendiges\n"
        "Gebiet nachgestellt ist; das ist aus seinen Zahlen erschlossen und\n"
        "nicht nachgelesen (siehe Kopf dieser Datei)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
