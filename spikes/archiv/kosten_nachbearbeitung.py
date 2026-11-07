"""Was die Nachbearbeitung an einem Bauteil echter Größe kostet.

Die Schwellenkorrektur sucht per Bisektion; jeder Schritt baut ein
**geglättetes** Netz. Bei 560 Elementen faellt das nicht auf (gemessen:
6,7 s Lauf mit gegen 7,1 s ohne). Die Frage ist, was es bei einem Gitter
kostet, wie es ein echtes Teil hat.

Gerechnet wird auf einem gebauten Dichtefeld -- es geht um die Kosten
der Nachbearbeitung, nicht um die Optimierung davor.

Aufruf:

    python spikes/kosten_nachbearbeitung.py
"""

from __future__ import annotations

import time

import numpy as np

from strukturoptimierer.config.material import Festigkeiten
from strukturoptimierer.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from strukturoptimierer.material import OrthotropeKennwerte, Werkstoffprofil
from strukturoptimierer.postprocess.fertigstellen import fertiges_netz, zielvolumen_mm3
from strukturoptimierer.postprocess.netz import SCHWELLE, zu_netz

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def aufgabe(nelx: int, nely: int, nelz: int) -> Aufgabe:
    gitter = Gitter(nelx, nely, nelz, h_mm=2.0)
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    frei = np.flatnonzero(knoten[:, 0] > nelx * 2.0 - 1e-9)
    kraft[frei * 3 + 2] = -100.0 / frei.size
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
            min_durchmesser_xy_mm=6.0,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=50.0),
    )


def feld(a: Aufgabe) -> np.ndarray:
    """Ein Dichtefeld mit Grauband, wie ein Lauf es liefert."""
    mitten = a.gitter.elementmittelpunkte()
    hoch = mitten[:, 1] / (a.gitter.nely * a.gitter.h_mm)
    return np.clip(1.3 - 1.6 * hoch, 0.02, 0.95)


def main() -> int:
    print(f"{'Elemente':>10}  {'1 Netz':>9}  {'Bisektion':>11}  {'Faktor':>7}  Treffer")
    for nelx, nely, nelz in ((20, 10, 10), (39, 20, 15), (78, 40, 15)):
        a = aufgabe(nelx, nely, nelz)
        dichte = feld(a)

        beginn = time.perf_counter()
        einmal = zu_netz(dichte, a.gitter, SCHWELLE)
        t_einmal = time.perf_counter() - beginn

        beginn = time.perf_counter()
        fertig = fertiges_netz(dichte, a)
        t_ganz = time.perf_counter() - beginn

        abweichung = (fertig.netzvolumen_mm3 - zielvolumen_mm3(a)) / zielvolumen_mm3(a)
        print(
            f"{a.gitter.nel:>10}  {t_einmal:8.2f} s  {t_ganz:10.2f} s  "
            f"{t_ganz / t_einmal:6.1f}x  {abweichung:+.3%}  "
            f"({len(einmal.faces)} Dreiecke)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
