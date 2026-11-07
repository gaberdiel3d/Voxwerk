"""OP-1: Was kostet die starre Lagerung?

Das Konzept begruendet ausfuehrlich, warum die **Kraft** nicht ueber eine
starre Kopplung eingeleitet wird: "Eine starre Kopplung wuerde das Loch
kuenstlich versteifen und wird nicht verwendet." Beim **Lager** wird dann genau
das getan: "Alle drei Freiheitsgrade der Knoten der Auswahl sind gesperrt."

Diese Asymmetrie ist OP-1. Entschieden wurde (03.10.2026): Das Konzept bleibt,
die Wirkung wird beziffert. Das passiert hier.

Verglichen werden drei Lagerungen derselben Platte:

A  **ganze Wandung starr** -- so, wie das Konzept es vorschreibt.
B  **nur die tragende Haelfte starr** -- ein Bolzen kann druecken, nicht
   ziehen; realistischer, aber immer noch starr je Knoten.
C  **nur die tragende Haelfte, und nur quer zur Bohrungsachse** -- die
   Wandung darf entlang der Bohrung gleiten. Nochmals nachgiebiger.

Gemessen werden die Nachgiebigkeit und die Elementenergie im Ring um das Loch.
Die Elementenergie ist hier der brauchbare Ersatz fuer die Spannung: Sie ist
u_e^T K_e,0 u_e und damit ein Mass fuer die oertliche Beanspruchung. Richtige
Spannungen kommen mit M6.

Aufruf (PowerShell, in der Umgebung "so"):
    python spikes/op1_lagerung.py
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.core import Gitter  # noqa: E402
from strukturoptimierer.fem.lasten import in_kraftvektor, knotenkraefte  # noqa: E402
from strukturoptimierer.fem.operator import FEOperator  # noqa: E402
from strukturoptimierer.geometry_in.auswahl import Zylinder  # noqa: E402
from strukturoptimierer.material import OrthotropeKennwerte, steifigkeit  # noqa: E402

PLATTE = (40.0, 20.0, 6.0)
LOCH_RADIUS = 3.0
LAGER_LOCH = (7.0, 10.0)
LAST_LOCH = (33.0, 10.0)
VOXEL = 1.0
KRAFT = np.array([0.0, -200.0, 0.0])

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)


@dataclass
class Fall:
    """Ein Lagerungsfall samt Ergebnis."""

    name: str
    beschreibung: str
    nachgiebigkeit: float
    energie_ring_max: float
    energie_ring_mittel: float
    gesperrte_dofs: int


def baue_gitter_und_zonen() -> tuple[Gitter, np.ndarray]:
    """Platte mit zwei Bohrungen, als Voxelgitter. Gibt Gitter und Materialmaske zurueck."""
    n = tuple(int(round(a / VOXEL)) for a in PLATTE)
    gitter = Gitter(n[0], n[1], n[2], h_mm=VOXEL)
    mitten = gitter.elementmittelpunkte()
    material = np.ones(gitter.nel, dtype=bool)
    for x, y in (LAGER_LOCH, LAST_LOCH):
        im_loch = np.linalg.norm(mitten[:, :2] - np.array([x, y]), axis=1) < LOCH_RADIUS
        material &= ~im_loch
    return gitter, material


def lagerknoten(gitter: Gitter, material: np.ndarray) -> np.ndarray:
    """Die Knoten der Lagerbohrung."""
    auswahl = Zylinder(
        name="lager",
        mittelpunkt_mm=[*LAGER_LOCH, PLATTE[2] / 2],
        achse=[0, 0, 1],
        radius_mm=LOCH_RADIUS,
        laenge_mm=PLATTE[2],
    )
    return auswahl.knoten(gitter, material)


def lastvektor(gitter: Gitter, material: np.ndarray) -> np.ndarray:
    """Bolzenpressung an der rechten Bohrung."""
    auswahl = Zylinder(
        name="last",
        mittelpunkt_mm=[*LAST_LOCH, PLATTE[2] / 2],
        achse=[0, 0, 1],
        radius_mm=LOCH_RADIUS,
        laenge_mm=PLATTE[2],
    )
    knoten = auswahl.knoten(gitter, material)
    koordinaten = gitter.knotenkoordinaten()[knoten]
    kraefte = knotenkraefte(koordinaten, KRAFT, verteilung="bolzenpressung", achse=[0, 0, 1])
    return in_kraftvektor(gitter.ndof, knoten, kraefte)


def ring_um_das_lager(gitter: Gitter, material: np.ndarray) -> np.ndarray:
    """Elemente im Ring von zwei Voxelkanten um die Lagerbohrung."""
    mitten = gitter.elementmittelpunkte()
    abstand = np.linalg.norm(mitten[:, :2] - np.array(LAGER_LOCH), axis=1)
    return material & (abstand >= LOCH_RADIUS) & (abstand <= LOCH_RADIUS + 2.0 * VOXEL)


def rechne(
    name: str,
    beschreibung: str,
    gitter: Gitter,
    material: np.ndarray,
    gesperrt: np.ndarray,
    kraft: np.ndarray,
    ring: np.ndarray,
) -> Fall:
    """Loest einen Fall und misst Nachgiebigkeit und Energie im Ring."""
    skalierung = np.where(material, 1.0, 1e-9)
    operator = FEOperator(gitter, steifigkeit(PLA), gesperrt)
    u = operator.loese(skalierung, kraft, verfahren="direkt")
    energie = operator.elementenergie(u) * skalierung
    return Fall(
        name=name,
        beschreibung=beschreibung,
        nachgiebigkeit=float(kraft @ u),
        energie_ring_max=float(energie[ring].max()),
        energie_ring_mittel=float(energie[ring].mean()),
        gesperrte_dofs=int(gesperrt.size),
    )


def main() -> int:
    """Rechnet die drei Lagerungen und stellt sie gegenueber."""
    print("OP-1: starre gegen nachgiebige Lagerung")
    print(
        f"Platte {PLATTE[0]}x{PLATTE[1]}x{PLATTE[2]} mm, Bohrungen r = {LOCH_RADIUS} mm, "
        f"Voxelkante {VOXEL} mm"
    )
    print(f"Last {KRAFT} N als Bolzenpressung an der rechten Bohrung")
    print("=" * 94)

    gitter, material = baue_gitter_und_zonen()
    knoten = lagerknoten(gitter, material)
    koordinaten = gitter.knotenkoordinaten()[knoten]
    kraft = lastvektor(gitter, material)
    ring = ring_um_das_lager(gitter, material)
    print(
        f"{gitter.nel} Elemente, davon {int(np.count_nonzero(material))} Material; "
        f"{knoten.size} Knoten an der Lagerbohrung, {int(np.count_nonzero(ring))} im Ring"
    )
    print()

    # Die tragende Haelfte: Ein Bolzen drueckt dorthin, wohin die Last zeigt.
    # Die Last geht nach -y, also traegt die Wandung bei kleinerem y.
    richtung = KRAFT[:2] / np.linalg.norm(KRAFT[:2])
    relativ = koordinaten[:, :2] - np.array(LAGER_LOCH)
    tragend = (relativ @ richtung) > -1e-9

    faelle = [
        rechne(
            "A ganze Wandung",
            "alle drei Freiheitsgrade aller Knoten (so steht es im Konzept)",
            gitter,
            material,
            gitter.freiheitsgrade(knoten),
            kraft,
            ring,
        ),
        rechne(
            "B halbe Wandung",
            "alle drei Freiheitsgrade, aber nur auf der tragenden Haelfte",
            gitter,
            material,
            gitter.freiheitsgrade(knoten[tragend]),
            kraft,
            ring,
        ),
    ]

    # C: tragende Haelfte, aber nur quer zur Bohrungsachse (x und y).
    quer = np.concatenate([knoten[tragend] * 3, knoten[tragend] * 3 + 1])
    # Gegen Verschieben entlang der Bohrung: drei Knoten reichen.
    gegen_gleiten = knoten[tragend][:3] * 3 + 2
    faelle.append(
        rechne(
            "C halbe Wandung quer",
            "nur quer zur Bohrung, Gleiten entlang der Achse erlaubt",
            gitter,
            material,
            np.unique(np.concatenate([quer, gegen_gleiten])),
            kraft,
            ring,
        )
    )

    bezug = faelle[0]
    kopf = f"{'Fall':<22}{'gesperrt':>10}{'Nachgiebigkeit':>16}{'ggü. A':>9}"
    kopf += f"{'Energie Ring max':>18}{'ggü. A':>9}"
    print(kopf)
    print("-" * 94)
    for fall in faelle:
        print(
            f"{fall.name:<22}{fall.gesperrte_dofs:>10}{fall.nachgiebigkeit:>16.4f}"
            f"{fall.nachgiebigkeit / bezug.nachgiebigkeit - 1:>8.1%}"
            f"{fall.energie_ring_max:>18.4e}"
            f"{fall.energie_ring_max / bezug.energie_ring_max - 1:>8.1%}"
        )
    print("-" * 94)
    for fall in faelle:
        print(f"  {fall.name}: {fall.beschreibung}")
    print("=" * 94)
    print(
        "Lesart: Je nachgiebiger das Lager, desto groesser die Nachgiebigkeit des ganzen "
        "Bauteils und desto hoeher die oertliche Beanspruchung am Lager."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
