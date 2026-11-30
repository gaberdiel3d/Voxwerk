"""Eichung der Auswertevorschrift am Netz: Spitzenspannung am Loch einer gezogenen Platte.

Konzept, Nachweis: "Die Maximalspannung an Bohrung und Kante hängt vom Netz ab; deshalb gilt eine
feste Auswertevorschrift (Mittelung oder Abstand zur Singularität)." Unsere Vorschrift seit dem
30.11.2026: gemittelte Knotenspannung an der Oberfläche (`tetraeder_fe.eckspannungen`,
`festigkeit_netz.knotenmittel`), Netzkante nie feiner als 2 mm (`NACHWEIS_MINDESTKANTE_MM`).
Gezeigt werden dazu der Wert je Tetraeder (Elementmitte, bis 30.11.2026) und geglättete Werte
(bis 28.11.2026).

Lager- und Lastfläche werden mit 0,05 mm Toleranz gesucht: fTetWild verschiebt Randknoten um bis
zu rund 0,06 mm; mit 1e-6 fehlte gelegentlich ein Teil der Last (gemessen 30.11.2026).

Bekannte Lösung: Platte endlicher Breite W mit mittigem Loch d unter Zug sigma_0. Kerbfaktor auf
die Nennspannung im Restquerschnitt nach Heywood, Kt_n = 2 + (1 - d/W)^3 (Peterson's Stress
Concentration Factors, Abschnitt 4; Genauigkeit rund 1 %). Unser Werkstoff ist in der Schichtebene
isotrop (E1 = E2), die Platte liegt in dieser Ebene: Die klassische Lösung gilt. Die Platte ist
nicht unendlich dünn; in Plattenmitte liegt die 3D-Spitze bei t/d = 0,5 einige Prozent über der
ebenen (Literatur), deshalb wird zusätzlich das feinste Netz als Bezug gezeigt.

Aufruf (PowerShell, Umgebung "so"):
    python spikes/auswertung_lochplatte.py [kanten_mm ...]
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.material import OrthotropeKennwerte, steifigkeit  # noqa: E402
from voxwerk.strength.spannungsbild import von_mises  # noqa: E402
from voxwerk.validation.festigkeit_netz import (  # noqa: E402
    bewertbare_randknoten,
    glaette_im_radius,
    knotenmittel,
    tetmittelpunkte,
    tetvolumen,
)
from voxwerk.validation.ftetwild import vernetze_tetraeder_ftetwild  # noqa: E402
from voxwerk.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    doflagen,
    eckspannungen,
    exakter_quadraturgrad,
    flaechenlast,
    freiheitsgrade_in,
    loese_tetraeder,
    tetspannungen,
)

L, W, T, D = 60.0, 40.0, 5.0, 10.0
SIGMA_0 = 10.0
# PLA-artig, in der Schichtebene isotrop (E1 = E2), z ist die Druckrichtung
KENN = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
GLAETTUNG_MM = (0.0, 0.6, 1.0, 1.2)


def platte():
    import trimesh

    kasten = trimesh.creation.box(extents=(L, W, T))
    kasten.apply_translation((L / 2, W / 2, T / 2))
    loch = trimesh.creation.cylinder(radius=D / 2, height=T * 3, sections=256)
    loch.apply_translation((L / 2, W / 2, T / 2))
    return kasten.difference(loch, engine="manifold")


def main() -> None:
    kanten = [float(a) for a in sys.argv[1:]] or [4.0, 2.0, 1.0]
    sigma_netto = SIGMA_0 * W / (W - D)
    kt_n = 2.0 + (1.0 - D / W) ** 3
    exakt = kt_n * sigma_netto
    print(f"Heywood: Kt_n = {kt_n:.4f}, sigma_max = {exakt:.3f} MPa (sigma_0 = {SIGMA_0})")
    haut = platte()
    c = steifigkeit(KENN)
    for kante in kanten:
        t0 = time.perf_counter()
        knoten, tet = vernetze_tetraeder_ftetwild(
            np.asarray(haut.vertices), np.asarray(haut.faces), kante
        )
        basis = baue_basis(knoten, tet, ordnung=2, quadraturgrad=exakter_quadraturgrad(2))
        lage = doflagen(basis)
        links = np.isclose(lage[:, 0], 0.0, atol=0.05)
        gesperrt = np.concatenate(
            [
                freiheitsgrade_in(basis, links, (0,)),
                # gegen Starrkörperbewegung: eine Linie in y, ein Punkt in z
                freiheitsgrade_in(basis, links & np.isclose(lage[:, 1], 0.0, atol=0.05), (1,)),
                freiheitsgrade_in(
                    basis,
                    links
                    & np.isclose(lage[:, 1], 0.0, atol=0.05)
                    & np.isclose(lage[:, 2], 0.0, atol=0.05),
                    (2,),
                ),
            ]
        )
        f = flaechenlast(basis, lambda x: np.isclose(x[0], L, atol=0.05), (SIGMA_0, 0.0, 0.0))
        erg = loese_tetraeder(basis, c, np.unique(gesperrt), f, loeser="superlu")
        s = tetspannungen(basis, erg.verschiebung, c)
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        nah = np.hypot(mitten[:, 0] - L / 2, mitten[:, 1] - W / 2) < D / 2 + 3.0 * kante
        zeile = [f"Kante {kante:4.1f} mm, {len(tet):7d} Tet."]
        for r in GLAETTUNG_MM:
            g = glaette_im_radius(s[:, 0], mitten, vol, radius_mm=r)
            spitze = float(np.max(g[nah]))
            zeile.append(f"r={r:.1f}: {spitze:7.3f} ({spitze / exakt - 1:+6.1%})")
        innen = (mitten[:, 0] > 6.0) & (mitten[:, 0] < L - 6.0)
        knoten = von_mises(knotenmittel(basis, eckspannungen(basis, erg.verschiebung, c)))
        k = float(np.max(knoten[bewertbare_randknoten(basis, innen)]))
        zeile.append(f"Knoten: {k:7.3f} ({k / exakt - 1:+6.1%})")
        print("  ".join(zeile), f"  {time.perf_counter() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
