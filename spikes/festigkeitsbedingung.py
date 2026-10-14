"""Was die Festigkeitsbedingung in der Schleife bewirkt -- und was sie kostet.

**Die Frage.** M6 verlangt als Abnahme "Kragbalken: Bedingung im Ergebnis
eingehalten". Dazu muss dreierlei geklaert sein: ob die Bedingung ueberhaupt
greift (ohne sie muss die Auslastung ueber 1 liegen, sonst prueft die Abnahme
nichts), ob sie am Ende haelt, und was sie an Steifigkeit kostet.

**Zwei Groessen, die man nicht verwechseln darf.** Die Schleife rechnet am
**grauen** Dichtefeld mit der Spannungsrelaxation `rho^q` und dem **mittleren**
Materialwert. Der Nachweisschritt (`pruefe_festigkeit`) rechnet am
**binarisierten** Bauteil mit `rho = 1` und nimmt den schlechtesten der drei
Streuungsstufen. Beide Zahlen duerfen auseinanderliegen; das Konzept sagt es
ausdruecklich: "Die Pruefung bestaetigt die Bedingung aus der Schleife, weil
die P-Norm das Maximum nur annaehert. Liegt der bewertete Index trotzdem ueber
der Grenze oder war die Bedingung nicht erfuellbar, rechnet das Programm bis zu
dreimal mit geringerer Gewichtsreduktion neu." Diese Nachrechnung ist Schritt 5
von M6 und hier noch nicht gebaut.

**`G` ist zwischen zwei Laeufen nicht vergleichbar.** Die adaptive Normierung
`c_k` entwickelt sich in jedem Lauf anders, und `G = c_k * pnorm`. Verglichen
wird deshalb `hoechste` -- die groesste geglaettete Auslastung eines einzelnen
Elements, ohne jede Normierung. Das ist genau die Groesse, die die P-Norm
annaehert, und sie haengt nur am Entwurf. Ein erster Anlauf hat hier "G ohne"
mit `c = 1` gegen "G mit" mit angepasstem `c` gehalten und daraus geschlossen,
die Bedingung bringe nichts.

**Die Aufgaben sind bemasst.** `_bemassung.verlange_brauchbare_bemassung`
bricht ab, wenn der Filterradius ueber der dokumentierten Grenze liegt. Ein
frueherer Anlauf dieser Messung lief auf 10 x 6 x 3 bei d_min = 1,5 -- der
Filterradius betrug dort 42,7 Prozent der Bauteilhoehe, und die Zahlen sagten
ueber die Bedingung nichts aus (Fehler 61).

**Das Iterationsbudget ist das volle.** Mit 40 Iterationen erreicht beta seinen
Endwert erst bei 32, und die acht Iterationen danach genuegen nicht: Gemessen
sah die Bedingung dort so aus, als verschlechtere sie den Entwurf. Mit 150
dreht sich das Vorzeichen. Siehe `befunde.md`.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np  # noqa: E402
from _bemassung import verlange_brauchbare_bemassung  # noqa: E402

from strukturoptimierer.core.problem import (  # noqa: E402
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
from strukturoptimierer.strength import (  # noqa: E402
    pruefe_festigkeit,
    schleifenauslastung,
)

# Dieselben Kennwerte wie in `tests/test_kette_mit_filter.py`, damit die
# Zahlen der Messung mit denen des Abnahmetests vergleichbar bleiben.
PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def kragarm(nelx: int, nely: int, nelz: int, h: float, d_min: float, last_N: float) -> Aufgabe:
    """Links eingespannt, Last unten rechts -- derselbe Fall wie in der Suite."""
    g = Gitter(nelx, nely, nelz, h_mm=h)
    kn = g.knotenkoordinaten()
    kraft = np.zeros(g.ndof)
    angriff = np.flatnonzero((kn[:, 0] > nelx * h - 1e-9) & (kn[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -last_N / angriff.size
    return Aufgabe(
        gitter=g,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(
            aktiv=np.ones(g.nel, dtype=bool),
            fest=np.zeros(g.nel, dtype=bool),
            leer=np.zeros(g.nel, dtype=bool),
        ),
        gesperrte_dofs=g.freiheitsgrade(np.flatnonzero(kn[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=d_min,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


BEZUGSLAST = 100.0
# Wie weit die Bedingung ueberschritten sein soll, bevor sie eingeschaltet
# wird. Unter 1 ist sie wirkungslos, weit darueber unerfuellbar -- und nur
# dazwischen sagt der Vergleich etwas.
ZIELE = (1.1, 1.3, 1.6)


def main() -> None:
    nelx, nely, nelz, h, d_min = 62, 31, 6, 0.5, 1.5
    konstanten = Konstanten(max_iterationen=150)

    probe = kragarm(nelx, nely, nelz, h, d_min, BEZUGSLAST)
    print(verlange_brauchbare_bemassung(probe, "eine Aussage ueber das Laufverhalten"))

    # **Die Last wird eingemessen, nicht geraten.** Welche Last eine Aufgabe
    # an ihre Festigkeitsgrenze bringt, haengt an Geometrie, Volumenanteil und
    # Werkstoff; zweimal habe ich sie geschaetzt und zweimal danebengelegen
    # (einmal zu niedrig -- Bedingung inaktiv, einmal zu hoch -- unerfuellbar).
    # Ein unbeschraenkter Lauf bei einer Bezugslast kostet einen Lauf und
    # beantwortet es: Die Auslastung waechst bei festem Entwurf linear mit der
    # Last, also skaliert die Last mit dem gewuenschten Verhaeltnis.
    t0 = time.perf_counter()
    bezug = fuehre_lauf_aus(probe, konstanten=konstanten).ergebnis
    gemessen = schleifenauslastung(probe, bezug.dichte)
    print(
        f"Einmessung: bei {BEZUGSLAST:.0f} N unbeschraenkt "
        f"Schleifenmass {gemessen:.3f} ({time.perf_counter() - t0:.0f} s)"
    )
    lasten = tuple(BEZUGSLAST * ziel / gemessen for ziel in ZIELE)
    print("Daraus die Lasten: " + ", ".join(f"{x:.1f} N" for x in lasten))
    print()
    print(
        f"{'Last N':>7}{'hoechste ohne':>15}{'mit':>9}{'hart ohne':>11}{'hart mit':>10}"
        f"{'c ohne':>9}{'c mit':>9}{'Aufpreis':>10}{'G mit':>8}{'grau mit':>10}{'s':>7}"
    )
    for last in lasten:
        aufgabe = kragarm(nelx, nely, nelz, h, d_min, last)
        t0 = time.perf_counter()
        ohne = fuehre_lauf_aus(aufgabe, konstanten=konstanten).ergebnis
        mit = fuehre_lauf_aus(aufgabe, konstanten=konstanten, mit_festigkeit=True).ergebnis
        dauer = time.perf_counter() - t0
        aufpreis = 100.0 * (mit.nachgiebigkeit / ohne.nachgiebigkeit - 1.0)
        print(
            f"{last:>7.0f}{schleifenauslastung(aufgabe, ohne.dichte):>15.3f}"
            f"{schleifenauslastung(aufgabe, mit.dichte):>9.3f}"
            f"{pruefe_festigkeit(aufgabe, ohne.dichte).auslastung():>11.3f}"
            f"{pruefe_festigkeit(aufgabe, mit.dichte).auslastung():>10.3f}"
            f"{ohne.nachgiebigkeit:>9.1f}{mit.nachgiebigkeit:>9.1f}"
            f"{aufpreis:>9.1f}%{max(x.wert for x in mit.festigkeit):>8.3f}"
            f"{mit.grauanteil:>10.3f}{dauer:>7.0f}",
            flush=True,
        )


if __name__ == "__main__":
    main()
