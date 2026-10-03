"""M2-Abnahme: der MBB-Balken gegen den Literaturwert.

Konzept, M2, Abnahme: "MBB-Balken gegen den Literaturwert; MMA und OC
erreichen dort vergleichbare Nachgiebigkeit."

**Welcher Literaturwert?** Eine einzelne Zahl fuer den MBB-Balken ist in der
Literatur nicht sauber zitierbar -- die ueblichen Quellen (Sigmund 2001,
Andreassen u.a. 2011) zeigen die Form, nicht die Nachgiebigkeit. Vollstaendig
dokumentiert samt Zahl ist dagegen der Testfall T1 aus Ferrari und Sigmund
(2020), "A new generation 99 line Matlab code":

    Gitter 300 x 100, Volumenanteil 0,5, p = 3, nur Dichtefilter (keine
    Projektion), r_min = 8,75, E0 = 1, E_min = 1e-9, nu = 0,3, |q| = 1,
    bis zu 2500 Iterationen  ->  c = 252,7

Dieser Aufbau wird hier nachgestellt. Zwei Unterschiede bleiben und werden
beziffert:

1. Die Quelle rechnet **eben** (Scheibenspannungszustand), die Engine
   dreidimensional. Nachgestellt wird eine eine Element dicke Scheibe mit
   freien Deckflaechen; das ist nur naeherungsweise der ebene
   Spannungszustand. Der Lauf misst die Spanne zwischen freien und
   festgehaltenen z-Verschiebungen und zeigt damit, wie viel davon abhaengt.
2. Die Quelle nutzt OC ueber 2500 Iterationen, die Engine standardmaessig
   hoechstens 150. Der Lauf zeigt beide Grenzen.

Aufruf (PowerShell, in der Umgebung "so"):
    python spikes/m2_mbb.py             # kleines Gitter, schnell
    python spikes/m2_mbb.py --voll      # 300 x 100, wie in der Quelle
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
from strukturoptimierer.design.mindestgroesse import (  # noqa: E402
    faustregel_voxelkante,
    miss_mindestgroesse,
)
from strukturoptimierer.fem.operator import FEOperator  # noqa: E402
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from strukturoptimierer.optimize import Funktionale, Konstanten, optimiere  # noqa: E402

# Der dokumentierte Testfall T1 aus Ferrari und Sigmund (2020).
QUELLE = "Ferrari und Sigmund (2020), Tabelle 2"
LITERATUR_GITTER = (300, 100)
LITERATUR_RMIN = 8.75
LITERATUR_VOLUMENANTEIL = 0.5

# Die Quelle rechnet vier Varianten derselben Aufgabe. Zwei davon lassen sich
# mit der Engine nachstellen:
#
#   T1  nur Dichtefilter, p = 3 fest, keine Projektion
#   T3  Dichtefilter und Projektion, Fortsetzung von beta und p
#
# T3 ist der Betrieb, fuer den die Engine gebaut ist. T1 ist der Grundfall
# ohne jede Fortsetzung und laut der Quelle selbst der schlechteste der vier.
LITERATUR = {
    "t1": (252.7, "nur Dichtefilter, p = 3 fest, keine Projektion"),
    "t3": (199.6, "Dichtefilter und Projektion, Fortsetzung von beta und p"),
}

# E0 = 1, nu = 0,3 -- isotrop, als orthotroper Satz mit gleichen Richtungen.
E0, NU = 1.0, 0.3
ISOTROP = OrthotropeKennwerte(
    E1_MPa=E0, E3_MPa=E0, nu12=NU, nu13=NU, G13_MPa=E0 / (2.0 * (1.0 + NU))
)


@dataclass
class Aufbau:
    """Das MBB-Modell als Gitter, Zonen, Operator und Lastfall."""

    gitter: Gitter
    zonen: Zonen
    operator: FEOperator
    lastfall: Lastfall


def baue(nelx: int, nely: int, z_gehalten: bool = False) -> Aufbau:
    """Der halbe MBB-Balken als eine Element dicke Scheibe.

    Randbedingungen wie in der Quelle: Die linke Kante ist die Symmetrieebene
    (u_x = 0), unten rechts sitzt ein Loslager (u_y = 0), und oben links greift
    die Kraft 1 nach unten an.

    In z braucht das raeumliche Modell zusaetzlich eine Festlegung. Mit
    `z_gehalten` sind alle z-Verschiebungen gesperrt -- das ist der ebene
    **Dehnungs**zustand. Ohne sie werden nur drei Knoten gehalten, gerade so
    viel, dass keine Starrkoerperbewegung in z uebrig bleibt; das kommt dem
    ebenen **Spannungs**zustand der Quelle nahe. Die beiden Faelle klammern
    den gesuchten Wert ein.
    """
    gitter = Gitter(nelx, nely, 1, h_mm=1.0)
    nel = gitter.nel
    zonen = Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )
    knoten = gitter.knotenkoordinaten()

    links = np.flatnonzero(knoten[:, 0] < 1e-9)
    gesperrt = [links * 3]  # Symmetrie: u_x = 0

    unten_rechts = np.flatnonzero((knoten[:, 0] > nelx - 1e-9) & (knoten[:, 1] < 1e-9))
    gesperrt.append(unten_rechts * 3 + 1)  # Loslager: u_y = 0

    if z_gehalten:
        gesperrt.append(np.arange(gitter.nknoten) * 3 + 2)
    else:
        # Drei nicht auf einer Geraden liegende Knoten in der Ebene z = 0.
        # Das nimmt die Verschiebung in z und die Drehungen um x und y heraus,
        # ohne die Querkontraktion zu behindern.
        ecken = []
        for x, y in ((0.0, 0.0), (float(nelx), 0.0), (0.0, float(nely))):
            treffer = np.flatnonzero(
                (np.abs(knoten[:, 0] - x) < 1e-9)
                & (np.abs(knoten[:, 1] - y) < 1e-9)
                & (knoten[:, 2] < 1e-9)
            )
            ecken.append(treffer)
        gesperrt.append(np.concatenate(ecken) * 3 + 2)

    operator = FEOperator(gitter, steifigkeit(ISOTROP), np.unique(np.concatenate(gesperrt)))

    kraft = np.zeros(gitter.ndof)
    oben_links = np.flatnonzero((knoten[:, 0] < 1e-9) & (knoten[:, 1] > nely - 1e-9))
    kraft[oben_links * 3 + 1] = -1.0 / oben_links.size  # Summe 1, wie in der Quelle
    return Aufbau(gitter, zonen, operator, Lastfall(1, kraft))


def funktionale(aufbau: Aufbau, r_min: float, variante: str = "t1") -> Funktionale:
    """Entwurfskette. In T1 wirkt die Projektion nicht, in T3 schon."""
    beta = 1e-9 if variante == "t1" else 1.0
    kette = Entwurfskette(
        Dichtefilter(aufbau.gitter, aufbau.zonen, r_xy_mm=r_min, r_z_mm=1.5),
        HeavisideProjektion(beta=beta),
        Zonenmaske(aufbau.zonen),
    )
    return Funktionale(aufbau.zonen, kette, aufbau.operator, [aufbau.lastfall])


def konstanten(iterationen: int, variante: str = "t1") -> Konstanten:
    """T1 haelt p und beta fest, T3 setzt beide fort -- wie die Engine sonst auch."""
    if variante == "t1":
        return Konstanten(
            max_iterationen=iterationen,
            strafexponent_start=3.0,
            strafexponent_ende=3.0,
            beta_start=1e-9,
            beta_ende=1e-9,
            abbruch_aenderung=1e-3,
            abbruch_grauanteil=1.0,  # ohne Projektion bleibt das Feld grau
        )
    # Die Stufen werden auf die Laufzeit gestreckt, damit die Fortsetzung
    # auch bei kurzen Laeufen rechtzeitig fertig ist.
    return Konstanten(
        max_iterationen=iterationen,
        strafexponent_alle=max(1, iterationen // 15),
        beta_alle=max(1, iterationen // 6),
    )


def spanne_der_z_annahme(nelx: int, nely: int, r_min: float) -> tuple[float, float]:
    """Nachgiebigkeit bei gleichmaessiger Dichte, z frei und z gesperrt.

    Damit laesst sich beziffern, wie viel der Unterschied zur ebenen Rechnung
    der Quelle hoechstens ausmacht -- ohne dass dafuer ein zweiter Optimierer
    gebraucht wird.
    """
    werte = []
    for gehalten in (False, True):
        aufbau = baue(nelx, nely, z_gehalten=gehalten)
        f = funktionale(aufbau, r_min)
        x = np.full(f.n_aktiv, LITERATUR_VOLUMENANTEIL)
        werte.append(f.auswerten(x, strafexponent=3.0).nachgiebigkeit)
    return werte[0], werte[1]


def laufe(nelx: int, nely: int, r_min: float, iterationen: int, optimierer: str, variante: str):
    """Ein vollstaendiger Lauf; gibt Ergebnis und Laufzeit zurueck."""
    aufbau = baue(nelx, nely)
    f = funktionale(aufbau, r_min, variante)
    beginn = time.perf_counter()
    ergebnis = optimiere(
        f,
        ziel_volumenanteil=LITERATUR_VOLUMENANTEIL,
        optimierer=optimierer,
        konstanten=konstanten(iterationen, variante),
    )
    return aufbau, ergebnis, time.perf_counter() - beginn


def main() -> int:
    """Rechnet den MBB-Balken und stellt ihn dem Literaturwert gegenueber."""
    zerleger = argparse.ArgumentParser(description=__doc__)
    zerleger.add_argument("--voll", action="store_true", help="Gitter 300 x 100 wie in der Quelle")
    zerleger.add_argument("--iterationen", type=int, default=150)
    zerleger.add_argument("--variante", choices=sorted(LITERATUR), default="t1")
    argumente = zerleger.parse_args()

    variante = argumente.variante
    literatur_c, beschreibung = LITERATUR[variante]

    if argumente.voll:
        nelx, nely, r_min = *LITERATUR_GITTER, LITERATUR_RMIN
    else:
        # Gleiche Gestalt und gleiches Verhaeltnis von Filterradius zu Hoehe.
        nelx, nely = 120, 40
        r_min = LITERATUR_RMIN * nely / LITERATUR_GITTER[1]

    print(f"M2-Abnahme: MBB-Balken, Variante {variante.upper()}")
    print(f"Literatur: {QUELLE}, {variante.upper()} -> c = {literatur_c}")
    print(f"  {beschreibung}")
    print(
        f"  Aufbau der Quelle: {LITERATUR_GITTER[0]} x {LITERATUR_GITTER[1]}, "
        f"r_min = {LITERATUR_RMIN}, Volumenanteil {LITERATUR_VOLUMENANTEIL}, OC, "
        "bis zu 2500 Iterationen"
    )
    print(f"Gerechnet: {nelx} x {nely} x 1, r_min = {r_min:.4f}, {argumente.iterationen} It.")
    print("=" * 88)

    frei, gehalten = spanne_der_z_annahme(nelx, nely, r_min)
    print("Einfluss der dritten Dimension, bei gleichmaessiger Dichte 0,5:")
    print(f"  z frei (nahe ebener Spannungszustand): c = {frei:10.4f}")
    print(f"  z gesperrt (ebener Dehnungszustand):   c = {gehalten:10.4f}")
    print(f"  Spanne: {gehalten / frei - 1:+.2%}")
    print()

    ergebnisse = {}
    for optimierer in ("mma", "oc"):
        aufbau, ergebnis, dauer = laufe(
            nelx, nely, r_min, argumente.iterationen, optimierer, variante
        )
        ergebnisse[optimierer] = ergebnis
        messung = miss_mindestgroesse(ergebnis.dichte, aufbau.gitter, verfeinerung=4)
        print(f"{optimierer.upper()}")
        print(
            f"  c = {ergebnis.nachgiebigkeit:10.4f}   Volumenanteil "
            f"{ergebnis.volumenanteil:.5f}   Grauanteil {ergebnis.grauanteil:.4f}"
        )
        print(f"  {ergebnis.iterationen} Iterationen ({ergebnis.abbruchgrund}), {dauer:.1f} s")
        print(
            f"  kleinstes Merkmal {messung.durchmesser_mm:.3f} mm "
            f"(+/- {messung.unsicherheit_mm:.3f}), das sind "
            f"{faustregel_voxelkante(messung.durchmesser_mm, aufbau.gitter.h_mm):.2f} Voxelkanten"
        )
        print(f"  gegenueber der Literatur: {ergebnis.nachgiebigkeit / literatur_c - 1:+.2%}")
        print()

    c_mma = ergebnisse["mma"].nachgiebigkeit
    c_oc = ergebnisse["oc"].nachgiebigkeit
    print("=" * 88)
    print(f"MMA gegen OC: {c_mma:.4f} zu {c_oc:.4f}, Unterschied {c_oc / c_mma - 1:+.2%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
