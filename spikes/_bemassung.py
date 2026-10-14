"""Die Bemassung einer Messaufgabe gegen die bekannten Grenzen.

**Warum es das gibt.** Dreimal (Fehler 54, 59, 61) ist eine Messreihe auf
Aufgaben gelaufen, deren Filterradius weit ueber der dokumentierten Grenze lag.
Gemessen wurde dann die bekannte Ueberlastung des Filters und nicht die
gestellte Frage. Lektion 35 verlangt seither "vor jeder Messreihe eine Zeile,
die die Bemassung gegen die bekannten Grenzen stellt" -- und genau die ist
zweimal vergessen worden. Beide Regeln sind ausrechenbar; also rechnet sie
hier eine Funktion aus, statt sie sich zu merken.

**Die beiden Regeln.**

* *Voxelregel.* `h <= d_min / 3`. Konzept, "Pruefungen vor dem Rechnen": "Der
  Mindestdurchmesser in der XY-Ebene und die Voxelgroesse muessen
  zusammenpassen; als Faustregel gilt die dreifache Elementkante." Das Paket
  warnt selbst, wenn sie verletzt ist (`Aufgabe.__post_init__`).
* *Filtergrenze.* `R_xy <= 0,17 * Hoehe`. Befund "Konvergenz: wann ein Lauf
  noch pendelt": bei 17 Prozent schwankt die Nachgiebigkeit ueber die letzten
  20 Iterationen noch um 0,00 Prozent, bei 34 Prozent um 5,68 Prozent. Die
  Grenze ist **keine scharfe**: Derselbe Befund zeigt, dass ein niedriger
  Volumenanteil sie deutlich nach unten zieht (bei 0,15 scheitern schon 10
  Prozent). Sie ist eine Obergrenze fuer das, was ueberhaupt in Frage kommt,
  kein Freibrief darunter.

**Was daraus folgt, und zwar unabhaengig von der Voxelgroesse.** Setzt man
beide zusammen, ist `R_xy = 1,707 * d_min >= 1,707 * 3 h = 5,12 h` und
`Hoehe >= R_xy / 0,17 >= 30,1 h`. Die Elementzahl ueber die Bauteilhoehe muss
also **mindestens rund 31** betragen -- `h` kuerzt sich heraus. Eine kleine
Aufgabe laesst sich durch eine feinere Voxelgroesse nicht retten; sie braucht
mehr Elemente. Das ist der Grund, warum die Testaufgaben der Suite (12 x 8 x 5)
fuer Gradienten taugen, aber fuer keine Aussage ueber das Laufverhalten.
"""

from __future__ import annotations

from dataclasses import dataclass

from strukturoptimierer.core.problem import Aufgabe
from strukturoptimierer.design.stufen import radius_aus_mindestdurchmesser

# Befund "Konvergenz: wann ein Lauf noch pendelt", 05.10.2026.
FILTERGRENZE = 0.17
# Konzept, "Pruefungen vor dem Rechnen": dreifache Elementkante.
VOXELTEILER = 3.0
# Daraus: FILTERGRENZE und VOXELTEILER zusammen, siehe Modulkopf.
MINDESTHOEHE_IN_ELEMENTEN = 31


@dataclass(frozen=True)
class Bemassung:
    """Die beiden Verhaeltnisse, auf die es ankommt."""

    elemente: int
    r_xy_mm: float
    hoehe_mm: float
    filteranteil: float
    """`R_xy / Hoehe`. Soll hoechstens `FILTERGRENZE` sein."""
    voxelanteil: float
    """`h / (d_min / 3)`. Soll hoechstens 1 sein."""

    @property
    def taugt(self) -> bool:
        return self.filteranteil <= FILTERGRENZE and self.voxelanteil <= 1.0

    def __str__(self) -> str:
        urteil = "ok" if self.taugt else "UEBERLASTET"
        return (
            f"{self.elemente} Elemente, R_xy = {self.r_xy_mm:.3f} mm, "
            f"Hoehe = {self.hoehe_mm:.1f} mm -> R_xy/Hoehe = "
            f"{100 * self.filteranteil:.1f} % (Grenze {100 * FILTERGRENZE:.0f} %), "
            f"h/(d_min/3) = {self.voxelanteil:.2f} -- {urteil}"
        )


def bemassung(aufgabe: Aufgabe) -> Bemassung:
    """Rechnet die beiden Verhaeltnisse aus.

    Als **Hoehe** gilt die kleinste Kante in der Schichtebene. Der Filter wirkt
    mit `R_xy` in x und y; die Richtung, in der am wenigsten Platz ist,
    entscheidet. Die Bauhoehe z bleibt aussen vor, weil `R_z` aus der
    Schichthoehe kommt und ein anderer Wert ist.
    """
    g = aufgabe.gitter
    d_min = aufgabe.drucker.min_durchmesser_xy_mm
    r_xy = radius_aus_mindestdurchmesser(d_min)
    hoehe = min(g.nelx, g.nely) * g.h_mm
    return Bemassung(
        elemente=g.nel,
        r_xy_mm=r_xy,
        hoehe_mm=hoehe,
        filteranteil=r_xy / hoehe,
        voxelanteil=g.h_mm / (d_min / VOXELTEILER),
    )


def verlange_brauchbare_bemassung(aufgabe: Aufgabe, wozu: str) -> Bemassung:
    """Wie `bemassung`, bricht aber ab, wenn die Aufgabe ueberlastet ist.

    Fuer Messreihen, deren Aussage am Laufverhalten haengt. Wer nur
    Ableitungen prueft, braucht das nicht -- ein Gradient ist auch auf einer
    ueberlasteten Aufgabe richtig oder falsch.
    """
    b = bemassung(aufgabe)
    if not b.taugt:
        raise ValueError(
            f"Die Aufgabe taugt nicht fuer {wozu}: {b}. Beide Regeln zusammen "
            f"verlangen mindestens {MINDESTHOEHE_IN_ELEMENTEN} Elemente ueber die "
            "Bauteilhoehe; eine feinere Voxelgroesse hilft nicht, weil h sich "
            "herauskuerzt (siehe Modulkopf)."
        )
    return b
