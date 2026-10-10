"""Tritt der Dichteanstieg in Aufbaurichtung bei uns ueberhaupt auf?

Langelaar (2017), Abschnitt 3.4.3: Bei feinen Gittern sammeln sich die Fehler
der glatten Operatoren zu einem sichtbaren Dichteanstieg in Aufbaurichtung. Der
Optimierer nutzt das aus und baut Stuetzen mit Dichteverlauf statt voller
Dichte -- billiger als eine richtige Stuetze und trotzdem tragend, weil der
Filter es durchgehen laesst. Sein Gegenmittel ist, xi_0 im Lauf zu erhoehen.

Bevor wir das nachbauen, ist zu klaeren, ob der Effekt bei unseren
Aufloesungen auftritt. Seine Beobachtung stammt von 360 x 120 Elementen; unsere
bisherigen Faelle hatten acht bis zehn Schichten in Druckrichtung, und bei so
wenigen kann sich nichts aufschaukeln.

Gerechnet wird deshalb ein **stehender** Kragarm mit 50 Schichten.

**Der Indikator.** Unter den Elementen mit Zwischendichte wird gezaehlt, wie
viele dichter sind als das Element direkt darunter. Ohne den Effekt ist das
eine Muenze -- rund die Haelfte. Mit ihm muss der Anteil deutlich darueber
liegen, denn genau das ist der Dichteverlauf nach oben.

Aufruf:
    python -u spikes/xi0_fortsetzung.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.core import (  # noqa: E402
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from strukturoptimierer.material import (  # noqa: E402
    Festigkeiten,
    OrthotropeKennwerte,
    Werkstoffprofil,
)
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)

# Stehender Kragarm: 20 mm breit, 8 mm tief, 50 mm hoch. Die Druckrichtung z
# hat damit 50 Schichten -- genug, damit sich etwas aufschaukeln koennte.
BREITE, TIEFE, HOEHE = 20, 8, 50
VOXEL = 1.0
D_MIN = 1.5  # Filterradius 2,561 mm = 12,8 % der Biegehoehe (20 mm)
UNTEN, OBEN = 0.1, 0.9  # was als Zwischendichte gilt


def baue(bruecken_laenge_mm: float = 0.0) -> Aufgabe:
    """Unten eingespannt, oben eine Querkraft -- der Balken biegt um y."""
    gitter = Gitter(BREITE, TIEFE, HOEHE, h_mm=VOXEL)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero(knoten[:, 2] > HOEHE * VOXEL - 1e-9)
    kraft[angriff * 3 + 0] = -200.0 / angriff.size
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
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 2] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=bruecken_laenge_mm,
            min_durchmesser_xy_mm=D_MIN,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


def anteil_steigend(dichte: np.ndarray, gitter: Gitter) -> tuple[float, int]:
    """Wie oft ein Element mit Zwischendichte dichter ist als das darunter.

    Gezaehlt werden nur Paare, bei denen **beide** Elemente im Graubereich
    liegen -- an der Grenze zwischen Material und Luft steigt die Dichte
    ohnehin, das waere kein Befund.
    """
    feld = dichte.reshape((gitter.nelz, gitter.nely, gitter.nelx))
    grau = (feld > UNTEN) & (feld < OBEN)
    paare = grau[1:] & grau[:-1]
    if not np.any(paare):
        return float("nan"), 0
    steigend = (feld[1:] > feld[:-1]) & paare
    return float(np.count_nonzero(steigend) / np.count_nonzero(paare)), int(np.count_nonzero(paare))


def main() -> int:
    print("Tritt der Dichteanstieg in Aufbaurichtung bei uns auf?")
    print(f"Stehender Kragarm {BREITE} x {TIEFE} x {HOEHE} mm, {HOEHE} Schichten in z")
    print("Indikator: Anteil der Graupaare, bei denen oben dichter ist als unten.")
    print("Ohne den Effekt waere das eine Muenze -- rund 50 Prozent.\n")
    print("=" * 84)

    for name, bruecke in (("ohne Bruecken", 0.0), ("mit Bruecken 5 mm", 5.0)):
        aufgabe = baue(bruecke)
        lauf = fuehre_lauf_aus(aufgabe, konstanten=Konstanten())
        e = lauf.ergebnis
        anteil, paare = anteil_steigend(e.dichte, aufgabe.gitter)

        feld = e.dichte.reshape((HOEHE, TIEFE, BREITE))
        grau_je_schicht = [
            float(feld[z][(feld[z] > UNTEN) & (feld[z] < OBEN)].mean())
            if np.any((feld[z] > UNTEN) & (feld[z] < OBEN))
            else float("nan")
            for z in range(HOEHE)
        ]
        unten10 = np.nanmean(grau_je_schicht[:10])
        oben10 = np.nanmean(grau_je_schicht[-10:])

        print(
            f"\n{name}: c = {e.nachgiebigkeit:.4f}, Mnd = {e.grauanteil:.2%}, "
            f"Volumenanteil {e.volumenanteil:.5f}, {e.abbruchgrund}"
        )
        print(f"  Graupaare: {paare}, davon steigend: {anteil:.1%}")
        print(f"  mittlere Zwischendichte unterste zehn Schichten: {unten10:.4f}")
        print(f"  mittlere Zwischendichte oberste zehn Schichten:  {oben10:.4f}")
        for warnung in e.warnungen:
            print(f"  Warnung: {warnung[:100]}")

    print("\n" + "=" * 84)
    print(
        "Lesart: Liegt der steigende Anteil nahe 50 Prozent und unterscheiden sich\n"
        "untere und obere Schichten kaum, tritt der Effekt bei dieser Aufloesung\n"
        "nicht auf -- dann braucht es die xi_0-Fortsetzung nicht, und sie zu bauen\n"
        "waere Arbeit gegen ein Problem, das wir nicht haben."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
