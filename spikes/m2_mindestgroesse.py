"""M2-Abnahme: Haelt der Filter den Mindestdurchmesser wirklich ein?

Konzept, "Mindestgroesse": "Bei Projektion mit eta = 0,5 ueberlebt eine
isolierte Wand der Breite b nur, wenn der gefilterte Wert in ihrer Mitte
mindestens 0,5 betraegt. Fuer den Kegelfilter heisst das b >= (2 - sqrt(2)) * R
~ 0,59 * R ... Damit auch Waende den Mindestdurchmesser einhalten, ist
R_xy = d_min / 0,59 ~ 1,7 * d_min. An Verzweigungen koennen Engstellen
entstehen. **M2 prueft die Herleitung als Test mit dem implementierten Filter,
misst am Ergebnis und darf R_xy einmal anpassen.**"

Genau das passiert hier. Gerechnet wird ein Kragarm mit niedrigem
Volumenanteil -- der treibt duenne Streben heraus, also genau den Fall, auf den
es ankommt. Gemessen wird am binarisierten Ergebnis.

Zweitens wird die Faustregel der Voxelkante geprueft: Das Konzept verlangt
h <= d_min / 3. Der Lauf zeigt, was bei drei, vier und sechs Voxelkanten je
Mindestdurchmesser herauskommt.

Aufruf (PowerShell, in der Umgebung "so"):
    python spikes/m2_mindestgroesse.py
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.core import Gitter, Lastfall, Zonen  # noqa: E402
from strukturoptimierer.design import (  # noqa: E402
    WAND_FAKTOR,
    Dichtefilter,
    Entwurfskette,
    HeavisideProjektion,
    Zonenmaske,
    radius_aus_mindestdurchmesser,
)
from strukturoptimierer.design.mindestgroesse import miss_mindestgroesse  # noqa: E402
from strukturoptimierer.fem.operator import FEOperator  # noqa: E402
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from strukturoptimierer.optimize import Funktionale, Konstanten, optimiere  # noqa: E402

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)

# Bauteil in mm. Gerechnet wird eine Scheibe; die Mindestgroesse wirkt in der
# Schichtebene, also ist die Dicke fuer die Messung nebensaechlich.
LAENGE, HOEHE = 48.0, 24.0
VOLUMENANTEIL = 0.3

# Die Mindestgroesse wirkt in der Schichtebene. Die Zahl der Schichten kostet
# nur Rechenzeit und aendert an der Messung nichts, deshalb sind es zwei.
SCHICHTEN = 2


@dataclass
class Fall:
    """Ein Lauf samt Messergebnis."""

    d_min_mm: float
    h_mm: float
    kanten_je_d_min: float
    r_xy_mm: float
    r_xy_je_d_min: float
    gemessen_mm: float
    kruemel: int
    konvergiert: bool
    unsicherheit_mm: float
    verhaeltnis: float
    nachgiebigkeit: float
    grauanteil: float


def baue(h_mm: float, masse: tuple[float, float] | None = None):
    """Kragarm: links eingespannt, Last unten rechts."""
    laenge, hoehe = (LAENGE, HOEHE) if masse is None else masse
    nelx = int(round(laenge / h_mm))
    nely = int(round(hoehe / h_mm))
    nelz = SCHICHTEN
    for name, soll, ist in (("Laenge", laenge, nelx * h_mm), ("Hoehe", hoehe, nely * h_mm)):
        if abs(soll - ist) > 1e-9:
            raise ValueError(f"{name} {soll} ist kein Vielfaches der Voxelkante {h_mm}.")

    gitter = Gitter(nelx, nely, nelz, h_mm=h_mm)
    nel = gitter.nel
    zonen = Zonen(
        aktiv=np.ones(nel, dtype=bool),
        fest=np.zeros(nel, dtype=bool),
        leer=np.zeros(nel, dtype=bool),
    )
    knoten = gitter.knotenkoordinaten()
    eingespannt = np.flatnonzero(knoten[:, 0] < 1e-9)
    operator = FEOperator(gitter, steifigkeit(PLA), gitter.freiheitsgrade(eingespannt))

    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > laenge - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -200.0 / angriff.size
    return gitter, zonen, operator, Lastfall(1, kraft)


def rechne(
    d_min_mm: float,
    kanten_je_d_min: float,
    r_faktor: float | None = None,
    masse: tuple[float, float] | None = None,
    volumenanteil: float | None = None,
) -> Fall:
    """Ein Lauf mit vorgegebenem Mindestdurchmesser und Voxelkante."""
    h = d_min_mm / kanten_je_d_min
    gitter, zonen, operator, lastfall = baue(h, masse)
    r_xy = radius_aus_mindestdurchmesser(d_min_mm) if r_faktor is None else r_faktor * d_min_mm
    kette = Entwurfskette(
        Dichtefilter(gitter, zonen, r_xy_mm=r_xy),
        HeavisideProjektion(beta=1.0),
        Zonenmaske(zonen),
    )
    f = Funktionale(zonen, kette, operator, [lastfall])
    ergebnis = optimiere(
        f,
        ziel_volumenanteil=VOLUMENANTEIL if volumenanteil is None else volumenanteil,
        konstanten=Konstanten(max_iterationen=80, strafexponent_alle=8, beta_alle=15),
    )
    # Vier Voxel Flaeche trennen ein Bauteil von einem Bruchstueck. Ohne diese
    # Trennung misst man die Voxelkante statt der Stegbreite, weil die
    # Binarisierung duenne Stege zerschneidet.
    messung = miss_mindestgroesse(
        ergebnis.dichte, gitter, verfeinerung=4, kruemelgrenze_mm2=4 * h * h
    )
    gemessen = messung.durchmesser_tragend_mm
    return Fall(
        d_min_mm=d_min_mm,
        h_mm=h,
        kanten_je_d_min=kanten_je_d_min,
        r_xy_mm=r_xy,
        r_xy_je_d_min=r_xy / d_min_mm,
        gemessen_mm=gemessen,
        kruemel=len(messung.kruemel),
        konvergiert=not ergebnis.warnungen,
        unsicherheit_mm=messung.unsicherheit_mm,
        verhaeltnis=gemessen / d_min_mm,
        nachgiebigkeit=ergebnis.nachgiebigkeit,
        grauanteil=ergebnis.grauanteil,
    )


def tabelle(ueberschrift: str, faelle: list[Fall]) -> None:
    """Gibt eine Messreihe aus."""
    print(ueberschrift)
    kopf = (
        f"{'d_min':>7}{'h':>7}{'Kanten':>8}{'R_xy':>8}{'0,59R':>8}"
        f"{'tragend':>10}{'/0,59R':>8}{'/d_min':>8}{'Kruemel':>9}{'Grau':>7}{'ok':>5}"
    )
    print(kopf)
    print("-" * len(kopf))
    for f in faelle:
        schranke = WAND_FAKTOR * f.r_xy_mm
        print(
            f"{f.d_min_mm:>7.2f}{f.h_mm:>7.3f}{f.kanten_je_d_min:>8.1f}{f.r_xy_mm:>8.3f}"
            f"{schranke:>8.3f}{f.gemessen_mm:>10.3f}{f.gemessen_mm / schranke:>8.2f}"
            f"{f.verhaeltnis:>8.2f}{f.kruemel:>9}{f.grauanteil:>7.3f}"
            f"{'ja' if f.konvergiert else 'NEIN':>5}"
        )
    print()


def main() -> int:
    """Misst die Mindestgroesse am Ergebnis, ueber Voxelkante und Filterradius."""
    print("M2-Abnahme: Mindestgroesse am binarisierten Ergebnis")
    print(
        f"Kragarm {LAENGE} x {HOEHE} mm, {SCHICHTEN} Schichten, "
        f"Volumenanteil {VOLUMENANTEIL}, PLA orthotrop"
    )
    print("=" * 76)

    print("Faustregel der Voxelkante (Konzept: h <= d_min / 3), R_xy = d_min / 0,59:")
    print()
    tabelle(
        "",
        [rechne(3.0, kanten) for kanten in (3.0, 4.0, 6.0)],
    )

    print("Verschiedene Mindestdurchmesser bei je vier Voxelkanten:")
    print()
    tabelle("", [rechne(d, 4.0) for d in (2.0, 3.0, 4.0)])

    print("Darf R_xy kleiner sein? (d_min = 3 mm, vier Voxelkanten)")
    print()
    tabelle(
        "",
        [rechne(3.0, 4.0, r_faktor=r) for r in (1.2, 1.5, 1.7, 2.0)],
    )

    # Die Messreihen oben zeigen einen gemessenen Durchmesser von rund 6 mm,
    # fast unabhaengig vom geforderten d_min -- in dieser Aufgabe bindet also
    # der Filter gar nicht, sondern das Optimum will schlicht keine duenneren
    # Streben. Fuer die eigentliche Frage braucht es eine Aufgabe, die feine
    # Streben erzwingt: schlanker Bauraum, niedriger Volumenanteil.
    print("Bindet der Filter? Kragarm 60 x 30 mm, Volumenanteil 0,2,")
    print("d_min = 2 mm bei vier Voxelkanten, R_xy veraendert.")
    print("(Bei 60 x 20 und Volumenanteil 0,15 pendelten drei von vier Laeufen.)")
    print()
    tabelle(
        "",
        [
            rechne(2.0, 4.0, r_faktor=r, masse=(60.0, 30.0), volumenanteil=0.2)
            for r in (0.6, 1.0, 1.7, 2.5)
        ],
    )
    print("Erwartung aus der Herleitung des Konzepts: der duennste moegliche Steg")
    print("ist 0,59 * R_xy breit. Die Spalte 'gemessen' muesste dieser Zahl folgen,")
    print("solange der Filter wirklich bindet.")
    print()

    print("=" * 76)
    print(
        "Lesart: 'gem./d_min' unter 1 heisst, der Filter haelt den geforderten\n"
        "Mindestdurchmesser nicht ein. Die Messung ist konservativ -- sie misst\n"
        "eher zu klein -- und hat die in der Spalte 'h' genannte Unsicherheit\n"
        "geteilt durch die Verfeinerung 4."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
