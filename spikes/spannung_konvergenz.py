"""Woher kommt die uneinheitliche Auslastung bei 3, 2 und 1,5 mm?

Der Nachweis lieferte 0,1104 / 0,1710 / 0,1424 bei Kanten von 3 / 2 / 1,5 mm
-- nicht monoton. Hier wird je Netz gemessen, WO die Spitze liegt, wie weit sie
von den Lager- und Lastzonen entfernt ist, wie empfindlich sie auf Glaettungs-
radius und Ausschlusszone reagiert, und was ein Vergleich an festen Orten
ergibt (Auslastung der anderen Netze am Ort der jeweiligen Spitze).

Aufruf (Umgebung mit pypardiso):
    python spikes/spannung_konvergenz.py <ergebnis.stl> <ausgabe.npz> <kante_mm>...
"""

from __future__ import annotations

import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def main() -> int:
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl, baue_aufgabe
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
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, loese_tetraeder

    stl, ziel = Path(sys.argv[1]), Path(sys.argv[2])
    kanten = [float(k) for k in sys.argv[3:]]
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    aufgabe, system = aufbau.aufgabe, aufbau.system
    h = aufgabe.gitter.h_mm
    c = steifigkeit(aufgabe.material.steifigkeit)
    auswahlen = [
        _flaechenauswahl(a.auswahl, a.name, system, art)
        for art, liste in (("Lager", konf.lager), ("Kraft", konf.kraefte))
        for a in liste
    ]

    def abstand_zu_zonen(punkte):
        return np.min([a.abstand(punkte) for a in auswahlen], axis=0)

    ergebnisse = {}
    for kante in kanten:
        t0 = time.perf_counter()
        with tempfile.TemporaryDirectory(prefix="so_konv_") as ordner:
            v = vergroebere_fuer_nachweis(stl, Path(ordner) / "h.stl", kante)
            msh = vernetze_tetraeder(v.pfad, Path(ordner) / "n.msh", kante)
            knoten, tets = lies_msh_tetraeder(msh)
        basis = baue_basis(knoten, tets, ordnung=an.ORDNUNG)
        gesperrt, lasten = an.randbedingungen_am_netz(konf, system, basis, h)
        kraft = lasten[sorted(lasten)[0]]
        e = loese_tetraeder(basis, c, gesperrt, kraft)
        sp = tetspannungen(basis, e.verschiebung, c)
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        roh = auslastung(sp, aufgabe.material)
        zeile = {"tets": len(tets), "ndof": int(basis.N), "c": e.nachgiebigkeit}
        for radius_faktor in (0.0, 1.0, 2.0):
            gl = glaette_im_radius(roh, mitten, vol, radius_mm=radius_faktor * h)
            for zone_faktor in (3, 6, 9):
                bewertbar = ~an._ausgenommen_um_auswahl(
                    konf, system, mitten, zone_mm=zone_faktor * h
                )
                idx = np.flatnonzero(bewertbar)
                i = idx[np.argmax(gl[idx])]
                zeile[f"r{radius_faktor:g}h_zone{zone_faktor}h"] = {
                    "max": float(gl[i]),
                    "ort": [round(float(x), 2) for x in mitten[i]],
                    "abstand_zone_mm": round(float(abstand_zu_zonen(mitten[i : i + 1])[0]), 2),
                    "p99": float(np.percentile(gl[idx], 99)),
                    "p999": float(np.percentile(gl[idx], 99.9)),
                }
        ergebnisse[f"{kante:g}"] = zeile
        np.savez_compressed(
            ziel.with_name(f"{ziel.stem}_{kante:g}.npz"),
            mitten=mitten,
            volumen=vol,
            roh=roh,
            gl=glaette_im_radius(roh, mitten, vol, radius_mm=h),
        )
        print(f"--- Kante {kante:g} mm  ({time.perf_counter() - t0:.0f} s)", flush=True)
        print({k: v for k, v in zeile.items() if not isinstance(v, dict)}, flush=True)
        for k, v in zeile.items():
            if isinstance(v, dict):
                print(f"  {k:16s} {v}", flush=True)
    import json

    ziel.with_suffix(".json").write_text(json.dumps(ergebnisse, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
