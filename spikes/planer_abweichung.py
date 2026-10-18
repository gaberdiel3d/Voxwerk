"""Taugt eine Messung an den ersten Iterationen fuer den ganzen Lauf?

`optimize/planer.py` misst vier Iterationen und rechnet auf die geplante
Iterationszahl hoch. Das ist nur dann richtig, wenn eine Iteration am Ende
ungefaehr so viel kostet wie am Anfang. Es gibt einen bekannten Grund,
warum das **nicht** so sein koennte: Das Konzept selbst schreibt, die
Loesungszeit "verschlechtert sich durch Hohlraeume (E_min)" -- und Hohlraeume
entstehen erst im Lauf der Optimierung. Dazu steigt `beta` in Stufen, der
Entwurf wird schwarz-weiss, und die Kondition der Matrix verschlechtert
sich.

Ob der Planer deshalb eine Warnung tragen muss, ist keine Frage der
Ueberlegung, sondern eine Messung: ein voller Lauf, jede Iteration einzeln
gestoppt.

**Zur Bemassung.** Hier wird nach `_bemassung` geprueft, und zwar
notwendigerweise: Gemessen wird, wie sich der Aufwand **ueber den Lauf**
entwickelt, und das haengt daran, dass der Lauf ein sinnvoller ist. Auf
einer filterueberlasteten Aufgabe pendelt der Entwurf, und dann misst man
das Pendeln.

Aufruf:

    python spikes/planer_abweichung.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _bemassung import verlange_brauchbare_bemassung  # noqa: E402

from strukturoptimierer.config.material import Festigkeiten  # noqa: E402
from strukturoptimierer.core import (  # noqa: E402
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from strukturoptimierer.material import (  # noqa: E402
    OrthotropeKennwerte,
    Werkstoffprofil,
)
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import (  # noqa: E402
    baue_entwurfskette,
    baue_funktionale,
)
from strukturoptimierer.optimize.planer import plane  # noqa: E402
from strukturoptimierer.optimize.schleife import Protokollzeile, optimiere  # noqa: E402

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)

# 40 x 31 x 8 bei h = 1,0 und d_min = 3,0: R_xy/Hoehe = 16,5 % (Grenze 17 %),
# h/(d_min/3) = 1,00. Knapp, aber gueltig -- und mit 9.920 Elementen in einer
# Viertelstunde zu rechnen.
NELX, NELY, NELZ = 40, 31, 8
H_MM = 1.0
D_MIN_MM = 3.0
KALIBRIER_ITERATIONEN = 4


def aufgabe() -> Aufgabe:
    """Kragarm, links eingespannt, Last unten rechts."""
    gitter = Gitter(NELX, NELY, NELZ, h_mm=H_MM)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > NELX * H_MM - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -500.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(
            aktiv=np.ones(nel, dtype=bool),
            fest=np.zeros(nel, dtype=bool),
            leer=np.zeros(nel, dtype=bool),
        ),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=D_MIN_MM,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


def bloecke(zeiten: list[float], breite: int = 25) -> list[tuple[int, int, float]]:
    """Mediane ueber Bloecke von Iterationen: (von, bis, Median)."""
    aus = []
    for start in range(0, len(zeiten), breite):
        teil = zeiten[start : start + breite]
        aus.append((start + 1, start + len(teil), float(np.median(teil))))
    return aus


def main() -> None:
    a = aufgabe()
    print(verlange_brauchbare_bemassung(a, "die Messung des Aufwands ueber den Lauf"))

    k = Konstanten()
    print(f"\nPlanung ({KALIBRIER_ITERATIONEN} Kalibrier-Iterationen) ...")
    geplant = plane(a, konstanten=k, kalibrier_iterationen=KALIBRIER_ITERATIONEN)
    print(geplant.als_text())

    print(f"\nVoller Lauf ueber {k.max_iterationen} Iterationen ...")
    zeilen: list[Protokollzeile] = []
    kette = baue_entwurfskette(a)
    funktionale = baue_funktionale(a, kette)
    optimiere(
        funktionale,
        ziel_volumenanteil=a.ziel.verbleibender_anteil,
        konstanten=k,
        rueckmeldung=zeilen.append,
    )
    zeiten = [float(z.sekunden) for z in zeilen]
    wirklich = float(np.sum(zeiten))

    print(f"\nIterationen gefahren: {len(zeiten)}")
    print("Median je Block:")
    for von, bis, m in bloecke(zeiten):
        print(f"  {von:3d}-{bis:3d}: {m:7.3f} s")

    print(f"\nGeschaetzt je Iteration: {geplant.sekunden_je_iteration:.3f} s")
    print(f"Median aller Iterationen: {float(np.median(zeiten)):.3f} s")
    print(f"Geschaetzt gesamt:        {geplant.sekunden_gesamt:.1f} s")
    print(f"Wirklich gesamt:          {wirklich:.1f} s")
    abweichung = 100.0 * (wirklich - geplant.sekunden_gesamt) / geplant.sekunden_gesamt
    print(f"Abweichung:               {abweichung:+.1f} %")
    print(
        "\nHinweis: Der Lauf kann vor der Iterationsgrenze abbrechen. Dann ist die\n"
        "Gesamtzeit kleiner, ohne dass die Schaetzung je Iteration falsch waere --\n"
        "die beiden Zahlen darueber sind die aussagekraeftigen."
    )


if __name__ == "__main__":
    main()
