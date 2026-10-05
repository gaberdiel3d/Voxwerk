"""Was kostet und was bringt ein schaerferes beta_ende?

Anlass: Unser `grauanteil` ist der Mittelwert von 4 rho (1 - rho) und damit
genau Sigmunds Mnd, das Langelaar (2017) unter jedem Entwurf angibt. Der
Vergleich zeigt, dass wir mit beta_ende = 8 im Bereich liegen, den er **ohne**
Heaviside-Projektion erreicht (12,7 bis 21,7 %), waehrend er mit Projektion auf
1,1 bis 3,3 % kommt.

Eine Vorabmessung ergab, dass ein schaerferes beta nicht nur den Grauanteil
senkt, sondern **auch die Nachgiebigkeit**. Bevor daraus eine Aenderung der
Vorgabe wird, fehlen zwei Zahlen, und genau die misst dieser Spike:

1. **Konvergenz.** Eine schaerfere Projektion macht die Aufgabe nichtlinearer.
   Geprueft wird der Abbruchgrund, die Warnungen der Schleife und die
   Restschwankung der Nachgiebigkeit ueber die letzten Iterationen.
2. **Mindestdurchmesser.** Das ist der eigentliche Preis. Langelaar schreibt,
   dass weder der AM-Filter noch die Heaviside-Projektion die Laengenskala
   erhalten. Wird das Bauteil mit scharfem beta duenner als vorgegeben, traefe
   das die Abnahme von M2.

Zwei Aufgaben, weil eine allein nicht beides kann:

* `fein` ist der Kragarm aus `m4_anisotropie.py`. Er ist mit den vorhandenen
  Zahlen vergleichbar, aber seine Voxelkante ist groesser als ein Drittel des
  Mindestdurchmessers -- die Mindestgroesse ist dort **nicht aufgeloest** und
  wird deshalb gar nicht erst gemessen (Fehler 30).
* `aufgeloest` erfuellt beide Bedingungen zugleich: Voxelkante gleich
  d_min / 3, und der Filterradius liegt bei 12,8 % der Bauteilhoehe, also in
  dem Bereich, in dem die Schleife nachweislich konvergiert (Fehler 42).

Aufruf:
    python -u spikes/beta_ende.py
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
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
from strukturoptimierer.design.mindestgroesse import miss_mindestgroesse  # noqa: E402
from strukturoptimierer.design.stufen import radius_aus_mindestdurchmesser  # noqa: E402
from strukturoptimierer.material import (  # noqa: E402
    Festigkeiten,
    OrthotropeKennwerte,
    Werkstoffprofil,
)
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402
from strukturoptimierer.optimize.schleife import PRUEFFENSTER  # noqa: E402

ISOTROP = OrthotropeKennwerte(
    E1_MPa=3500.0, E3_MPa=3500.0, nu12=0.36, nu13=0.36, G13_MPa=3500.0 / (2 * 1.36)
)
FESTIGKEIT = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)

VOXEL = 1.0
REDUKTION = 60.0
# beta verdoppelt sich alle 25 Iterationen ab 1. beta = 32 ist damit erst bei
# Iteration 125 erreicht. Mit der Vorgabe von 150 blieben dem schaerfsten Fall
# nur 25 Iterationen zum Einschwingen, dem mildesten 75 -- das waere ein
# Vorteil fuer beta = 8 und wuerde den Vergleich verfaelschen. 200 gibt jedem
# Fall mindestens 75 Iterationen bei seinem Endwert.
ITERATIONEN = 200
BETAS = (8.0, 16.0, 32.0)


@dataclass(frozen=True)
class Fall:
    """Eine Messaufgabe."""

    name: str
    laenge: float
    hoehe: float
    dicke: float
    min_durchmesser_mm: float
    mindestgroesse_messbar: bool
    warum: str


FAELLE = (
    Fall(
        name="fein",
        laenge=40.0,
        hoehe=20.0,
        dicke=10.0,
        min_durchmesser_mm=1.5,
        mindestgroesse_messbar=False,
        warum="Voxelkante 1,0 mm ist groesser als d_min/3 = 0,5 mm",
    ),
    Fall(
        name="aufgeloest",
        laenge=60.0,
        hoehe=40.0,
        dicke=8.0,
        min_durchmesser_mm=3.0,
        mindestgroesse_messbar=True,
        warum="Voxelkante 1,0 mm = d_min/3, Filterradius 12,8 % der Hoehe",
    ),
)


def baue(fall: Fall) -> Aufgabe:
    """Kragarm, links eingespannt, Last unten rechts nach unten."""
    gitter = Gitter(
        round(fall.laenge / VOXEL),
        round(fall.hoehe / VOXEL),
        round(fall.dicke / VOXEL),
        h_mm=VOXEL,
    )
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > fall.laenge - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -200.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA isotrop",
            steifigkeit=ISOTROP,
            festigkeit=FESTIGKEIT,
            dichte_t_mm3=1.24e-9,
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
            bruecken_laenge_mm=5.0,
            min_durchmesser_xy_mm=fall.min_durchmesser_mm,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=REDUKTION),
    )


def restschwankung(lauf) -> float:
    """Wie stark die Nachgiebigkeit am Ende noch schwankt, bezogen auf ihren Wert."""
    werte = [z.nachgiebigkeit for z in lauf.ergebnis.protokoll[-PRUEFFENSTER:]]
    return (max(werte) - min(werte)) / werte[-1]


def iterationen_bei_endwert(konstanten: Konstanten) -> int:
    """Wie lange der Lauf mit dem endgueltigen beta gerechnet hat."""
    ende = konstanten.beta(konstanten.max_iterationen - 1)
    erste = next(i for i in range(konstanten.max_iterationen) if konstanten.beta(i) >= ende - 1e-12)
    return konstanten.max_iterationen - erste


def main() -> int:
    print("Was kostet und was bringt ein schaerferes beta_ende?")
    print(
        f"Je Fall drei Laeufe mit beta_ende = {BETAS}, {ITERATIONEN} Iterationen, "
        f"Gewichtsreduktion {REDUKTION} %"
    )
    print("Vergleich Langelaar (2017): Mnd mit Heaviside 1,1 bis 3,3 %, ohne 12,7 bis 21,7 %")
    print("=" * 94)

    unbrauchbar = 0
    for fall in FAELLE:
        r = radius_aus_mindestdurchmesser(fall.min_durchmesser_mm)
        print(
            f"\n--- Fall '{fall.name}': {fall.laenge} x {fall.hoehe} x {fall.dicke} mm, "
            f"d_min = {fall.min_durchmesser_mm} mm"
        )
        print(f"    Filterradius {r:.3f} mm = {r / fall.hoehe:.1%} der Hoehe. {fall.warum}.")
        if not fall.mindestgroesse_messbar:
            print("    Mindestgroesse wird hier **nicht** gemessen -- nicht aufgeloest.")
        aufgabe = baue(fall)
        print(f"    {aufgabe.gitter.nel} Elemente, {aufgabe.gitter.ndof} Freiheitsgrade\n")

        for beta_ende in BETAS:
            k = Konstanten(beta_ende=beta_ende, max_iterationen=ITERATIONEN)
            lauf = fuehre_lauf_aus(aufgabe, konstanten=k)
            e = lauf.ergebnis
            schwankung = restschwankung(lauf)
            print(
                f"  beta_ende = {beta_ende:4.0f} ({iterationen_bei_endwert(k):3} Iterationen "
                f"beim Endwert): Mnd = {e.grauanteil:6.2%}, c = {e.nachgiebigkeit:9.4f}, "
                f"Restschwankung {schwankung:.4%}, {e.abbruchgrund}"
            )
            for warnung in e.warnungen:
                print(f"            Warnung: {warnung[:110]}")
                unbrauchbar += 1

            if fall.mindestgroesse_messbar:
                messung = miss_mindestgroesse(
                    e.dichte, aufgabe.gitter, kruemelgrenze_mm2=4.0 * VOXEL**2
                )
                zu_duenn = messung.unter(fall.min_durchmesser_mm)
                print(
                    f"            kleinster tragender Durchmesser "
                    f"{messung.durchmesser_tragend_mm:.3f} mm "
                    f"(vorgegeben {fall.min_durchmesser_mm}), "
                    f"{len(zu_duenn)} Merkmale darunter, "
                    f"{len(messung.kruemel)} Kruemel"
                )

    print("\n" + "=" * 94)
    print(
        "Lesart: Ein kleineres Mnd allein ist kein Erfolg. Es zaehlt nur, wenn der Lauf\n"
        "dabei konvergiert **und** der Mindestdurchmesser haelt -- sonst ist die Form\n"
        "zwar scharf, aber nicht druckbar."
    )
    return 1 if unbrauchbar else 0


if __name__ == "__main__":
    raise SystemExit(main())
