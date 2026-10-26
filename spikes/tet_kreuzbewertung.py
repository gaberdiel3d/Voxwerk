"""Zwei Entwuerfe, zwei FE-Modelle: jeder Entwurf in jedem Modell bewertet.

Versuchszweig `versuch/tetraeder`. Variante A (Voxel-FE) und Variante B
(Tetraeder-FE) haben am Bauteil aus `examples` bei 1 mm zwei Entwuerfe
gefunden, die in 12,3 Prozent der Zellen verschieden sind, bei praktisch
gleichem Volumen und fast gleicher Nachgiebigkeit.

Ein Vergleich im eigenen Modell sagt nichts: Jeder Entwurf ist fuer sein
Modell optimiert und sieht darin gut aus. Erst die Kreuzbewertung trennt
"anderes, gleichwertiges Optimum" von "schlechter":

                    Voxel-FE      Tetraeder-FE
    Entwurf A         ...            ...
    Entwurf B         ...            ...

Sind beide Entwuerfe in beiden Modellen gleich gut, sind sie gleichwertig.
Ist jeder nur in seinem eigenen Modell besser, hat jede Variante ihren
Diskretisierungsfehler mitoptimiert -- dann ist der Unterschied eine
Eigenschaft des Modells und keine der Entwuerfe.

Aufruf: python spikes/tet_kreuzbewertung.py <Dichte_A.npz> <Dichte_B.npz> [tet_mm]
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def main() -> int:
    sys.path.insert(0, str(WURZEL / "spikes"))
    from tet_vergleich_lauf import tetraedernetz

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.optimize.lauf import baue_entwurfskette, baue_funktionale
    from strukturoptimierer.optimize.tetfunktionale import baue_tetfunktionale
    from strukturoptimierer.validation.am_netz import randbedingungen_am_netz
    from strukturoptimierer.validation.tetraeder_fe import baue_basis

    dichten = {
        "A": np.asarray(np.load(sys.argv[1])["dichte"], dtype=np.float64).ravel(),
        "B": np.asarray(np.load(sys.argv[2])["dichte"], dtype=np.float64).ravel(),
    }
    tet_mm = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0

    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    aufgabe = aufbau.aufgabe

    voxel = baue_funktionale(aufgabe, mit_festigkeit=False)  # scharf: Toleranz 1e-8
    knoten_cad, tet = tetraedernetz(Path(konf.bauraum_datei), tet_mm)
    knoten = aufbau.system.punkt_hin(knoten_cad)
    gesperrt, lasten = randbedingungen_am_netz(
        konf, aufbau.system, baue_basis(knoten, tet, 2), aufgabe.gitter.h_mm
    )
    tetra = baue_tetfunktionale(
        aufgabe, baue_entwurfskette(aufgabe), knoten, tet, gesperrt, lasten
    )  # scharf

    ergebnis: dict[tuple[str, str], float] = {}
    for entwurf, dichte in dichten.items():
        for modell, f in (("Voxel", voxel), ("Tetraeder", tetra)):
            kraefte = [lf.kraft_N for lf in f.lastfaelle]
            gewichte = np.array([lf.gewicht for lf in f.lastfaelle])
            _, _, c, _ = f._zustand(dichte, kraefte, gewichte, 3.0)
            ergebnis[(entwurf, modell)] = c
            print(f"  Entwurf {entwurf} im {modell}-Modell: c = {c:.5f}", flush=True)

    print("\n                 Voxel-FE   Tetraeder-FE")
    for entwurf in ("A", "B"):
        print(
            f"  Entwurf {entwurf}   {ergebnis[(entwurf, 'Voxel')]:10.5f}   "
            f"{ergebnis[(entwurf, 'Tetraeder')]:10.5f}"
        )
    for modell in ("Voxel", "Tetraeder"):
        a, b = ergebnis[("A", modell)], ergebnis[("B", modell)]
        print(f"  Im {modell}-Modell ist B gegen A: {(b - a) / a * 100:+.2f} %")
    return 0


if __name__ == "__main__":
    sys.exit(main())
