"""Wo die Zeit im Nachweis am 1-mm-Netz bleibt.

Der Nachweis brauchte 3.103 s mit direktem und 4.064 s mit iterativem Loeser
(gleiche Zahlen: 8,1371 N*mm, Auslastung 0,1710). Der Loeser allein erklaert
die Zeit also nicht -- dieses Skript misst jede Phase einzeln.

Aufruf: python spikes/nachweis_phasen.py <ergebnis.stl>
"""

from __future__ import annotations

import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]


def main() -> int:
    import numpy as np

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.strength.versagen import auslastung
    from strukturoptimierer.validation import am_netz as an
    from strukturoptimierer.validation.festigkeit_netz import (
        glaette_im_radius,
        tetmittelpunkte,
        tetspannungen,
        tetvolumen,
    )
    from strukturoptimierer.validation.gmsh import lies_msh_tetraeder, vernetze_tetraeder
    from strukturoptimierer.validation.netz_vergroebern import vergroebere_fuer_nachweis
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        steifigkeitsmatrix,
    )

    stl = Path(sys.argv[1])
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    aufgabe, system = aufbau.aufgabe, aufbau.system
    h = aufgabe.gitter.h_mm
    groesse = an.nachweisnetzgroesse(h, an.NACHWEIS_MINDESTKANTE_MM)

    def zeit(name, f):
        t = time.perf_counter()
        r = f()
        print(f"{name:34s} {time.perf_counter() - t:8.1f} s", flush=True)
        return r

    with tempfile.TemporaryDirectory(prefix="so_phasen_") as ordner:
        v = zeit(
            "vergroebern", lambda: vergroebere_fuer_nachweis(stl, Path(ordner) / "h.stl", groesse)
        )
        msh = zeit("gmsh", lambda: vernetze_tetraeder(v.pfad, Path(ordner) / "n.msh", groesse))
        knoten, tets = zeit("msh lesen", lambda: lies_msh_tetraeder(msh))
    basis = zeit("baue_basis", lambda: baue_basis(knoten, tets, ordnung=an.ORDNUNG))
    gesperrt, lasten = zeit(
        "randbedingungen", lambda: an.randbedingungen_am_netz(konf, system, basis, h)
    )
    c = steifigkeit(aufgabe.material.steifigkeit)

    zeit("steifigkeitsmatrix (Zusammenbau)", lambda: steifigkeitsmatrix(basis, c))
    # Die Loeser sind gemessen (siehe Arbeitsstand); hier nur die Nachlaufphasen,
    # mit einem Dummy-Feld -- ihre Laufzeit haengt nicht vom Wert ab.
    u = np.random.default_rng(0).standard_normal(basis.N) * 1e-3
    sp = zeit("tetspannungen", lambda: tetspannungen(basis, u, c))
    mitten = zeit("tetmittelpunkte", lambda: tetmittelpunkte(basis))
    vol = zeit("tetvolumen", lambda: tetvolumen(basis))
    roh = zeit("auslastung", lambda: auslastung(sp, aufgabe.material))
    zeit("glaette_im_radius", lambda: glaette_im_radius(roh, mitten, vol, radius_mm=h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
