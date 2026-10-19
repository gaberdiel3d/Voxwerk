"""Findet die Zylindersuche die Loecher des echten Teils?

Die Tests in `tests/test_zylinderfit.py` rechnen an gebauten Netzen mit
bekannter Antwort. Hier geht es um die andere Frage: Taugt das Verfahren
an einer **vernetzten STEP-Datei**, deren Facettierung niemand
ausgesucht hat?

Die Wahrheit steht in `examples/test1_kragarm.yaml`. Sie ist dort von
Hand aus der STEP-Datei abgelesen (Kommentar im Kopf der Datei): zwei
Loecher r = 2,5 bei (10, 12.5, 15) und (10, 12.5, 60), eines r = 7,5 bei
(135, 12.5, 60), alle mit Achse +y und 25 mm lang.

Der Spike sucht sich je Loch ein Startdreieck auf der Wandung -- das,
was ein Klick treffen wuerde -- und laesst `finde_zylinder` rechnen.
Verglichen wird gegen die Zahlen aus der Datei.

Gemessen wird ausserdem, **wie weit die Netzfeinheit traegt**: Dasselbe
Teil wird mehrfach mit verschiedener Vernetzung geladen.

Aufruf:

    python spikes/m8_zylinderfit.py
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np

from strukturoptimierer.geometry_in.laden import lade_geometrie
from strukturoptimierer.ui.zylinderfit import finde_zylinder

WURZEL = Path(__file__).resolve().parents[1]
TEIL = WURZEL / "examples" / "Test 1.step"

# Name, Mittelpunkt, Achse, Radius, Laenge -- aus der Konfigurationsdatei.
LOECHER = (
    ("schraubenloch_unten", np.array([10.0, 12.5, 15.0]), np.array([0.0, 1.0, 0.0]), 2.5, 25.0),
    ("schraubenloch_oben", np.array([10.0, 12.5, 60.0]), np.array([0.0, 1.0, 0.0]), 2.5, 25.0),
    ("grosses_loch", np.array([135.0, 12.5, 60.0]), np.array([0.0, 1.0, 0.0]), 7.5, 25.0),
)


def startdreieck(netz, mitte: np.ndarray, achse: np.ndarray, radius: float) -> int | None:
    """Ein Dreieck auf der Wandung -- das, was ein Klick treffen wuerde."""
    mitten = np.asarray(netz.triangles_center, dtype=np.float64)
    zur_mitte = mitten - mitte
    laengs = zur_mitte @ achse
    quer = np.linalg.norm(zur_mitte - np.outer(laengs, achse), axis=1)
    passt = np.flatnonzero((np.abs(quer - radius) < 0.15 * radius) & (np.abs(laengs) < 10.0))
    return int(passt[0]) if passt.size else None


def main() -> int:
    for feinheit in (None, 2.0, 1.0):
        wie = "Vorgabe (Diagonale/50)" if feinheit is None else f"{feinheit:g} mm"
        beginn = time.perf_counter()
        geometrie = lade_geometrie(TEIL, netzfeinheit_mm=feinheit)
        netz = geometrie.netz
        dauer = time.perf_counter() - beginn
        print(f"\n=== Netzfeinheit {wie}: {len(netz.faces)} Dreiecke, geladen in {dauer:.1f} s ===")

        for name, mitte, achse, radius, laenge in LOECHER:
            start = startdreieck(netz, mitte, achse, radius)
            if start is None:
                print(f"  {name:>22}: kein Dreieck auf der Wandung gefunden")
                continue
            try:
                fund = finde_zylinder(
                    np.asarray(netz.vertices, dtype=np.float64),
                    np.asarray(netz.faces, dtype=np.int64),
                    start,
                )
            except ValueError as fehler:
                print(f"  {name:>22}: ABGELEHNT -- {fehler}")
                continue

            d_radius = fund.radius_mm - radius
            d_mitte = float(np.linalg.norm(fund.mittelpunkt_mm - mitte))
            winkel = np.degrees(np.arccos(min(abs(float(fund.achse @ achse)), 1.0)))
            print(
                f"  {name:>22}: r = {fund.radius_mm:6.3f} ({d_radius:+.3f}), "
                f"Mitte ab {d_mitte:5.3f} mm, Achse ab {winkel:4.2f} Grad, "
                f"Länge {fund.laenge_mm:5.2f} ({fund.laenge_mm - laenge:+.2f}), "
                f"{'Loch' if fund.loch else 'ZAPFEN?'}, "
                f"Streuung {fund.abweichung_mm:.4f} mm, {fund.dreiecke} Dreiecke"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
