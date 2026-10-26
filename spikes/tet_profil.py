"""Wohin gehen die Sekunden einer Iteration der Variante B?

Versuchszweig `versuch/tetraeder`. Zeitmessung je Baustein durch Umhüllen
der Methoden, ohne am Verhalten etwas zu ändern. Die Iterationen laufen
hintereinander, die erste wird verworfen (Aufwärmen, Aufbau der Hierarchie).

Aufruf: python spikes/tet_profil.py <voxel_mm> <tet_mm> <iterationen>
"""

from __future__ import annotations

import sys
import time
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]
ZEITEN: dict[str, list[float]] = defaultdict(list)


def umhuellen(klasse, name, bezeichnung):
    original = getattr(klasse, name)

    def gemessen(*args, **kwargs):
        t = time.perf_counter()
        try:
            return original(*args, **kwargs)
        finally:
            ZEITEN[bezeichnung].append(time.perf_counter() - t)

    setattr(klasse, name, gemessen)


def main() -> int:
    sys.path.insert(0, str(WURZEL / "spikes"))
    from tet_vergleich_lauf import tetraedernetz

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.design.stufen import Entwurfskette
    from strukturoptimierer.design.tetabbildung import Tetabbildung
    from strukturoptimierer.fem.loeser import AmgLoeser, Vorkonditionierer
    from strukturoptimierer.fem.tetoperator import TetOperator
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.optimize.lauf import baue_entwurfskette
    from strukturoptimierer.optimize.tetfunktionale import baue_tetfunktionale
    from strukturoptimierer.validation.am_netz import randbedingungen_am_netz
    from strukturoptimierer.validation.tetraeder_fe import baue_basis

    voxel, tet_mm, n = float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=voxel
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    aufgabe = aufbau.aufgabe
    knoten_cad, tet = tetraedernetz(Path(konf.bauraum_datei), tet_mm)
    knoten = aufbau.system.punkt_hin(knoten_cad)
    basis = baue_basis(knoten, tet, 2)
    gesperrt, lasten = randbedingungen_am_netz(konf, aufbau.system, basis, aufgabe.gitter.h_mm)
    kette = baue_entwurfskette(aufgabe)
    f = baue_tetfunktionale(
        aufgabe, kette, knoten, tet, gesperrt, lasten, suche_grob=True, warmstart=True
    )

    umhuellen(Entwurfskette, "forward", "Kette vorwärts")
    umhuellen(Entwurfskette, "backward_many", "Kette rückwärts")
    umhuellen(Tetabbildung, "vorwaerts", "Abbildung vorwärts")
    umhuellen(Tetabbildung, "rueckwaerts", "Abbildung rückwärts")
    umhuellen(TetOperator, "zusammenbauen", "Matrix zusammenbauen")
    umhuellen(TetOperator, "elementenergie", "Elementenergie")
    umhuellen(Vorkonditionierer, "fuer", "AMG-Hierarchie (Aufbau oder Halten)")
    umhuellen(AmgLoeser, "solve", "CG-Lösung")

    rng = np.random.default_rng(0)
    x = np.clip(0.5 + 0.05 * rng.standard_normal(f.n_aktiv), 0.05, 0.95)
    gesamt = []
    for i in range(n):
        for liste in ZEITEN.values():
            liste.clear() if i == 1 else None
        t = time.perf_counter()
        f.auswerten(x, strafexponent=3.0)
        gesamt.append(time.perf_counter() - t)
        x = np.clip(x + 0.01 * rng.standard_normal(f.n_aktiv), 0.05, 0.95)

    print(
        f"\n{n - 1} Iterationen gemessen (erste verworfen), {f.tetoperator.ndof} Freiheitsgrade\n"
    )
    mittel = float(np.mean(gesamt[1:]))
    print(f"{'Baustein':42s} {'je Iteration':>13s} {'Anteil':>8s}")
    summe = 0.0
    for name, werte in sorted(ZEITEN.items(), key=lambda e: -sum(e[1])):
        je = sum(werte) / max(n - 1, 1)
        summe += je
        print(f"{name:42s} {je:11.2f} s {je / mittel * 100:7.1f}%")
    print(
        f"{'Rest (Python, Kopien, Grauanteil ...)':42s} {mittel - summe:11.2f} s "
        f"{(mittel - summe) / mittel * 100:7.1f}%"
    )
    print(f"{'SUMME je Iteration':42s} {mittel:11.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
