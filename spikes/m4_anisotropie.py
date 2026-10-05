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
from strukturoptimierer.design.stufen import (  # noqa: E402
    radius_aus_mindestdurchmesser,
)
from strukturoptimierer.material import (  # noqa: E402
    Festigkeiten,
    OrthotropeKennwerte,
    Werkstoffprofil,
    modul_in_richtung,
)
from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import baue_funktionale, fuehre_lauf_aus  # noqa: E402
from strukturoptimierer.optimize.schleife import PRUEFFENSTER  # noqa: E402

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
# **Nicht** an VOXEL haengen. Der erste Anlauf stand hier auf `3.0 * VOXEL`, und
# das ging daneben: Beim Vergroebern von 0,5 auf 1,0 mm verdoppelte sich damit
# der Mindestdurchmesser von 1,5 auf 3,0 mm und der Filterradius von 2,54 auf
# 5,08 mm -- bezogen auf die Bauteilhoehe von 20 mm also von 12,7 % auf 25,4 %.
# `befunde.md`, "Konvergenz: wann ein Lauf noch pendelt": ueber etwa 17 % bleiben
# zu wenige unabhaengige Freiheitsgrade. Beide Laeufe endeten entsprechend an der
# Iterationsgrenze statt im Optimum, und der "Preis des Irrtums" kam negativ
# heraus -- unmoeglich, wenn beide ihr Optimum erreicht haetten.
#
# Der Mindestdurchmesser ist eine Vorgabe des Druckers in Millimetern und hat
# mit der Rechenaufloesung nichts zu tun. Er bleibt deshalb fest, damit das
# gestellte Problem von der Voxelkante unabhaengig ist.
MIN_DURCHMESSER_MM = 1.5


# Zwei Lagen desselben Kragarms. Der Unterschied ist, **welche Achse die
# Balkenachse ist** -- und damit, ob die Biegespannung von E1 oder von E3
# getragen wird.
#
# `liegend`: Balkenachse x, Last in -y. Die Biegespannung ist sigma_xx, also in
#   der Schichtebene. Die Aufbaurichtung z ist die Dicke und traegt fast nichts.
#   **E3 kommt in diesem Lastfall kaum vor.** Haette man nur so gemessen, waere
#   das Fehler 27 gewesen: die Anisotropie dort messen, wo sie nicht wirken kann.
# `stehend`: Balkenachse z, Last in -y. Jetzt ist die Biegespannung sigma_zz,
#   wird also von E3 getragen -- der kritische Fall, und der realistische fuer
#   ein hochkant gedrucktes Teil.
#
# Beide haben dieselbe Elementzahl (8.000), dieselbe Biegehoehe (20 mm in y) und
# dieselbe Dicke (10 mm). Unterschieden wird nur die Richtung der Balkenachse.
LAGEN = {
    # Name: (Abmessungen x, y, z), Achse der Balkenlaenge
    "liegend": ((LAENGE, HOEHE, BREITE), 0),
    "stehend": ((BREITE, HOEHE, LAENGE), 2),
}


def baue(kennwerte: OrthotropeKennwerte, name: str, lage: str = "liegend") -> Aufgabe:
    """Kragarm, am einen Ende eingespannt, am anderen Ende Last in -y."""
    masse, achse = LAGEN[lage]
    for was, mass in zip(("x", "y", "z"), masse, strict=True):
        if abs(round(mass / VOXEL) * VOXEL - mass) > 1e-9:
            raise ValueError(
                f"Abmessung {was} = {mass} mm geht nicht in der Voxelkante {VOXEL} mm auf. "
                "Der Quader waere sonst stillschweigend kleiner als angegeben."
            )
    gitter = Gitter(*(round(m / VOXEL) for m in masse), h_mm=VOXEL)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    kraft = np.zeros(gitter.ndof)
    # Eingespannt am Anfang der Balkenachse, Last am Ende -- immer in -y, damit
    # sich nur die Richtung der Balkenachse unterscheidet und nicht auch die
    # Richtung der Last.
    angriff = np.flatnonzero((knoten[:, achse] > masse[achse] - 1e-9) & (knoten[:, 1] < 1e-9))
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
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, achse] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=5.0,
            min_durchmesser_xy_mm=MIN_DURCHMESSER_MM,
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
    # Der Filterradius gehoert in den Kopf der Ausgabe, nicht in eine Fussnote:
    # Sein Verhaeltnis zur Bauteilhoehe entscheidet, ob der Lauf ueberhaupt
    # konvergiert, und der erste Anlauf lag genau daran daneben.
    r_xy = radius_aus_mindestdurchmesser(MIN_DURCHMESSER_MM)
    anteil = r_xy / HOEHE
    print(
        f"Mindestdurchmesser {MIN_DURCHMESSER_MM} mm -> Filterradius {r_xy:.3f} mm "
        f"= {anteil:.1%} der Bauteilhoehe ({r_xy / VOXEL:.2f} Voxel)"
    )
    if anteil > 0.17:
        print(
            "  ACHTUNG: ueber 17 % -- laut befunde.md konvergiert die Schleife dort "
            "nicht mehr zuverlaessig."
        )
    print("=" * 78)

    konstanten = Konstanten()

    if "--ohne-vorfrage" in sys.argv:
        print("Vorfrage uebersprungen (--ohne-vorfrage); Ergebnis steht in befunde.md.")
        print()
        return alle_lagen(konstanten)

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

    return alle_lagen(konstanten)


def alle_lagen(konstanten: Konstanten) -> int:
    """Beide Lagen rechnen. Der schlechtere Rueckgabewert gewinnt."""
    return max(vergleich(konstanten, lage) for lage in LAGEN)


def restschwankung(lauf) -> float:
    """Wie stark die Nachgiebigkeit am Ende noch schwankt, bezogen auf ihren Wert.

    Dieselbe Groesse, die `pruefe_konvergenz` fuer ihre Warnung heranzieht, und
    dasselbe Fenster. Sie ist die Messunsicherheit des Vergleichs: Ein
    Unterschied, der kleiner ist, ist nicht aufgeloest.
    """
    werte = [z.nachgiebigkeit for z in lauf.ergebnis.protokoll[-PRUEFFENSTER:]]
    return (max(werte) - min(werte)) / werte[-1]


def vergleich(konstanten: Konstanten, lage: str) -> int:
    """Der eigentliche Vergleich: isotrop gegen orthotrop auf demselben Gitter."""
    print(f"--- Lage: {lage} " + "-" * 58)
    ordner = Path(__file__).resolve().parents[1] / "ergebnisse" / "m4" / lage
    ordner.mkdir(parents=True, exist_ok=True)

    laeufe = {}
    for name, kennwerte in (("isotrop", ISOTROP), ("orthotrop", ORTHOTROP)):
        aufgabe = baue(kennwerte, name, lage)
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=konstanten,
            # Ohne Protokoll laesst sich hinterher nicht sagen, ob ein Lauf im
            # Optimum stand oder unterwegs abgeschnitten wurde.
            protokoll_datei=ordner / f"{name}.jsonl",
        )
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
    aufgabe_ortho = baue(ORTHOTROP, "orthotrop", lage)
    c_richtig = ortho.ergebnis.nachgiebigkeit
    c_falsch = nachrechnen(aufgabe_ortho, iso.ergebnis.x)
    print(f"  orthotrop gerechnet, orthotrop optimiert: c = {c_richtig:10.4f}")
    print(f"  orthotrop gerechnet, isotrop  optimiert:  c = {c_falsch:10.4f}")
    preis = c_falsch / c_richtig - 1.0
    print(f"  Preis des Irrtums: {preis:+.3%}")
    print("=" * 78)

    # Zwei Pruefungen, die der erste Anlauf gebraucht haette.
    #
    # **Das Vorzeichen.** Ein negativer Preis ist unmoeglich: Der orthotrope Lauf
    # durchsucht denselben Entwurfsraum, in dem der isotrope Entwurf liegt -- er
    # muesste ihn also finden oder etwas Besseres. Kommt er schlechter heraus,
    # stand mindestens ein Lauf nicht im Optimum.
    #
    # **Die Aufloesung.** Nicht am Abbruchgrund festmachen: `abbruch_aenderung`
    # misst max|drho| ueber alle Elemente, und einzelne Randelemente springen
    # auch in einem fertigen Entwurf weiter (Fehler 26). Beide Laeufe enden
    # deshalb regelmaessig an der Iterationsgrenze, obwohl die Nachgiebigkeit
    # langst steht. Was zaehlt, ist, ob das Signal groesser ist als die
    # Restschwankung -- und genau die misst `pruefe_konvergenz` schon, mit
    # derselben Fensterbreite.
    rauschen = max(restschwankung(lauf) for lauf in laeufe.values())
    print(
        f"  Restschwankung von c ueber die letzten {PRUEFFENSTER} Iterationen: "
        f"{rauschen:.4%} (schlechterer der beiden Laeufe)"
    )
    if rauschen > 0.0:
        print(f"  Signal zu Restschwankung: {abs(preis) / rauschen:.0f}-fach")

    if preis < 0.0 or abs(preis) <= rauschen:
        print(
            "UNGUELTIG: "
            + (
                "Der Preis ist negativ -- mindestens ein Lauf stand nicht im Optimum."
                if preis < 0.0
                else "Der Preis liegt unter der Restschwankung, der Vergleich loest ihn nicht auf."
            )
            + f"\nVerlauf je Iteration: {ordner}"
        )
        return 1

    print(
        "Lesart: Der Preis des Irrtums ist die Zahl, die zaehlt. Er sagt, wie viel\n"
        "Steifigkeit verloren geht, wenn man die Anisotropie uebergeht -- nicht, wie\n"
        "verschieden die Bilder aussehen."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
