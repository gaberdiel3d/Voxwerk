"""Was die Auslastung "vorher" kostet.

Konzept, "Oberflaeche": "Kennzahlen vorher und nachher (Masse,
Steifigkeit, Auslastungsbereich)". Die Auslastung des vollstaendig
gefuellten Entwurfsraums kostet eine Loesung je Lastfall **plus** die
Spannungsauswertung -- und sie wird jetzt bei **jedem** Lauf gerechnet,
nicht mehr nur dann, wenn die Nachrechnung anspringt.

Gemessen wird gegen die Nachgiebigkeit desselben Zustands, die der Lauf
ohnehin schon bezahlt. Ohne diese Bezugszahl waere "0,8 s" nichts wert.

Aufruf:

    python spikes/kosten_auslastung_vorher.py
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "tests"))

import numpy as np  # noqa: E402

from strukturoptimierer.config.material import Festigkeiten  # noqa: E402
from strukturoptimierer.core import (  # noqa: E402
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from strukturoptimierer.material import OrthotropeKennwerte, Werkstoffprofil  # noqa: E402
from strukturoptimierer.optimize.nachrechnung import (  # noqa: E402
    auslastung_vollstaendig_gefuellt,
    nachgiebigkeit_vollstaendig_gefuellt,
)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def kragbalken(nelx: int, nely: int, nelz: int) -> Aufgabe:
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nelx - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -100.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(
            aktiv=np.ones(gitter.nel, dtype=bool),
            fest=np.zeros(gitter.nel, dtype=bool),
            leer=np.zeros(gitter.nel, dtype=bool),
        ),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=3.0,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


def miss(was, aufgabe: Aufgabe) -> tuple[float, float]:
    """Zweimal rechnen, die zweite Zeit nehmen -- die erste zahlt Importe."""
    was(aufgabe)
    beginn = time.perf_counter()
    wert = was(aufgabe)
    return time.perf_counter() - beginn, float(wert)


def main() -> int:
    for nelx, nely, nelz in ((20, 10, 10), (40, 20, 20), (60, 30, 30)):
        aufgabe = kragbalken(nelx, nely, nelz)
        t_c, c = miss(nachgiebigkeit_vollstaendig_gefuellt, aufgabe)
        t_r, r = miss(auslastung_vollstaendig_gefuellt, aufgabe)
        print(
            f"{aufgabe.gitter.nel:>7} Elemente, {aufgabe.gitter.ndof:>7} FG:  "
            f"Nachgiebigkeit {t_c:6.2f} s (c = {c:.4g})   "
            f"Auslastung {t_r:6.2f} s (r = {r:.4g})   "
            f"Verhaeltnis {t_r / t_c:.2f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
