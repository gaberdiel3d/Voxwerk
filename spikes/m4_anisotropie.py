"""M4-Abnahme: Wie stark aendert die Anisotropie das Ergebnis?

Konzept, M4, Tests: "Erwartung: Die Form aendert sich nur wenig, weil die
Steifigkeitsanisotropie klein ist [R]."

Das ist eine Erwartung, keine Messung -- das Konzept kennzeichnet sie selbst
als Recherche. Hier wird sie nachgerechnet: derselbe Kragarm, dieselbe
Zielmasse, einmal mit isotropem und einmal mit orthotropem PLA.

Verglichen werden drei Dinge:

* die **Nachgiebigkeit** des jeweils eigenen Optimums,
* die **Form**: wie viele Elemente nach der Binarisierung anders entschieden
  sind,
* der **Preis des Irrtums**: Was kostet es, mit dem falschen Material zu
  optimieren? Dazu wird das isotrop gefundene Bauteil mit dem orthotropen
  Werkstoff nachgerechnet und umgekehrt. Das ist die Zahl, die zaehlt -- sie
  sagt, ob sich der Aufwand fuer anisotropes Rechnen lohnt.

Aufruf (PowerShell, in der Umgebung "so"):
    python spikes/m4_anisotropie.py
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
    modul_in_richtung,
)
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import baue_funktionale, fuehre_lauf_aus  # noqa: E402

# PLA, gedruckt. Die Anisotropie steckt in E3 gegenueber E1.
ORTHOTROP = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
# Derselbe Werkstoff mit der Steifigkeit der Schichtebene in allen Richtungen.
ISOTROP = OrthotropeKennwerte(
    E1_MPa=3500.0, E3_MPa=3500.0, nu12=0.36, nu13=0.36, G13_MPa=3500.0 / (2 * 1.36)
)
FESTIGKEIT = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)

LAENGE, HOEHE, BREITE = 40.0, 20.0, 10.0
# 1,0 mm ergibt 40 x 20 x 10 = 8.000 Elemente. Der erste Anlauf lief mit
# 0,5 mm, also 64.000 Elementen; der isotrope Fall brauchte dafuer so lange,
# dass der orthotrope beim Beenden der Sitzung mitgerissen wurde. Fuer die
# Frage "wie stark aendert die Anisotropie das Ergebnis" reicht die groebere
# Aufloesung: Verglichen werden zwei Laeufe **auf demselben Gitter**, der
# Gitterfehler faellt also heraus.
#
# Die Kante muss in allen drei Abmessungen aufgehen -- 0,8 mm taete das nicht
# (10 / 0,8 = 12,5), und der Quader waere stillschweigend 9,6 statt 10 mm
# breit. Eine Zusicherung in `baue` faengt das ab.
VOXEL = 1.0
REDUKTION = 60.0


def baue(kennwerte: OrthotropeKennwerte, name: str) -> Aufgabe:
    """Kragarm, links eingespannt, Last unten rechts nach unten."""
    for was, mass in (("Laenge", LAENGE), ("Hoehe", HOEHE), ("Breite", BREITE)):
        if abs(round(mass / VOXEL) * VOXEL - mass) > 1e-9:
            raise ValueError(
                f"{was} {mass} mm geht nicht in der Voxelkante {VOXEL} mm auf. Der Quader "
                "waere sonst stillschweigend kleiner als angegeben."
            )
    gitter = Gitter(
        round(LAENGE / VOXEL), round(HOEHE / VOXEL), round(BREITE / VOXEL), h_mm=VOXEL
    )
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > LAENGE - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -200.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name=name, steifigkeit=kennwerte, festigkeit=FESTIGKEIT, dichte_t_mm3=1.24e-9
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
            # Drei Voxelkanten -- genau die Faustregel des Konzepts, damit die
            # Warnung zur Voxelgroesse die Ausgabe nicht verdeckt.
            min_durchmesser_xy_mm=3.0 * VOXEL,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=REDUKTION),
    )


def nachrechnen(aufgabe: Aufgabe, x: np.ndarray) -> float:
    """Nachgiebigkeit eines fremden Entwurfs mit dem Material dieser Aufgabe."""
    funktionale = baue_funktionale(aufgabe)
    # Mit beta am Ende und p = 3, also so, wie der Lauf aufgehoert hat.
    funktionale.kette.stufen[1].beta = Konstanten().beta_ende
    return funktionale.auswerten(x, strafexponent=3.0).nachgiebigkeit


def main() -> int:
    """Rechnet beide Faelle und stellt sie gegenueber."""
    print("M4-Abnahme: Wie stark aendert die Anisotropie das Ergebnis?")
    print(
        f"Kragarm {LAENGE} x {HOEHE} x {BREITE} mm, Voxelkante {VOXEL} mm, "
        f"Gewichtsreduktion {REDUKTION} %"
    )
    print(
        f"E1 = {ORTHOTROP.E1_MPa:.0f} MPa, E3 = {ORTHOTROP.E3_MPa:.0f} MPa, "
        f"Verhaeltnis {ORTHOTROP.E3_MPa / ORTHOTROP.E1_MPa:.3f}"
    )
    print(
        "E(alpha) laeuft von "
        f"{modul_in_richtung(ORTHOTROP, 0.0):.0f} bis "
        f"{modul_in_richtung(ORTHOTROP, np.pi / 2):.0f} MPa"
    )
    print("=" * 78)

    konstanten = Konstanten()

    print("Vorfrage: Haengt die Form ueberhaupt vom Betrag des E-Moduls ab?")
    print(
        "  Hergeleitet nein -- K ist proportional zu E, also u und c proportional\n"
        "  zu 1/E, und die Schleife normiert die Zielfunktion auf ihren Startwert.\n"
        "  Der Faktor kuerzt sich heraus, die Volumenbedingung enthaelt E gar nicht.\n"
        "  Hier wird es nachgemessen, weil eine Herleitung kein Beleg ist."
    )
    bezug = None
    for faktor in (1.0, 0.5, 2.0):
        skaliert = OrthotropeKennwerte(
            E1_MPa=ISOTROP.E1_MPa * faktor,
            E3_MPa=ISOTROP.E3_MPa * faktor,
            nu12=ISOTROP.nu12,
            nu13=ISOTROP.nu13,
            G13_MPa=ISOTROP.G13_MPa * faktor,
        )
        lauf = fuehre_lauf_aus(baue(skaliert, f"E x {faktor}"), konstanten=konstanten)
        if bezug is None:
            bezug = lauf
            gleich = "-- (Bezug)"
        else:
            abstand = float(np.abs(lauf.ergebnis.dichte - bezug.ergebnis.dichte).max())
            bitgleich = np.array_equal(lauf.ergebnis.dichte, bezug.ergebnis.dichte)
            gleich = f"max |drho| = {abstand:.2e}, bitgleich: {bitgleich}"
        print(
            f"  E x {faktor:<4}: c = {lauf.ergebnis.nachgiebigkeit:10.4f}, "
            f"c * Faktor = {lauf.ergebnis.nachgiebigkeit * faktor:10.4f}   {gleich}"
        )
    print()

    laeufe = {}
    for name, kennwerte in (("isotrop", ISOTROP), ("orthotrop", ORTHOTROP)):
        aufgabe = baue(kennwerte, name)
        lauf = fuehre_lauf_aus(aufgabe, konstanten=konstanten)
        laeufe[name] = lauf
        print(
            f"{name:>10}: c = {lauf.ergebnis.nachgiebigkeit:10.4f} N*mm, "
            f"Volumenanteil {lauf.ergebnis.volumenanteil:.5f}, "
            f"Grauanteil {lauf.ergebnis.grauanteil:.4f}, "
            f"{lauf.ergebnis.iterationen} Iterationen ({lauf.ergebnis.abbruchgrund})"
        )
        for warnung in lauf.warnungen:
            print(f"            Warnung: {warnung[:90]}")

    iso, ortho = laeufe["isotrop"], laeufe["orthotrop"]
    print()
    print("Wie verschieden sind die Formen?")
    a = iso.ergebnis.dichte >= 0.5
    b = ortho.ergebnis.dichte >= 0.5
    anders = int(np.count_nonzero(a != b))
    material = int(np.count_nonzero(a | b))
    print(f"  Elemente mit anderer Entscheidung: {anders} von {a.size} ({anders / a.size:.2%})")
    print(f"  bezogen auf das Material:          {anders / max(material, 1):.2%}")
    print(
        f"  groesster Dichteunterschied:       "
        f"{float(np.abs(iso.ergebnis.dichte - ortho.ergebnis.dichte).max()):.4f}"
    )

    print()
    print("Was kostet es, mit dem falschen Material zu optimieren?")
    aufgabe_ortho = baue(ORTHOTROP, "orthotrop")
    c_richtig = ortho.ergebnis.nachgiebigkeit
    c_falsch = nachrechnen(aufgabe_ortho, iso.ergebnis.x)
    print(f"  orthotrop gerechnet, orthotrop optimiert: c = {c_richtig:10.4f}")
    print(f"  orthotrop gerechnet, isotrop  optimiert:  c = {c_falsch:10.4f}")
    print(f"  Preis des Irrtums: {c_falsch / c_richtig - 1:+.3%}")
    print("=" * 78)
    print(
        "Lesart: Der Preis des Irrtums ist die Zahl, die zaehlt. Er sagt, wie viel\n"
        "Steifigkeit verloren geht, wenn man die Anisotropie uebergeht -- nicht, wie\n"
        "verschieden die Bilder aussehen."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
