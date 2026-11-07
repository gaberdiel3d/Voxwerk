"""Zwei Netze derselben Haut, mit denselben Auswertevorschriften bewertet.

Der Anlass: fTetWild wurde verworfen, weil die geglättete Höchstauslastung um 44 %
unter der von Gmsh lag. `spannung_konvergenz.py` hat gezeigt, dass diese Größe an
einer Spannungssingularität hängt und von Radius und Zone der Vorschrift abhängt.
Ein Netzvergleich, der nur diese eine Zahl nimmt, trennt deshalb nicht Netz-
qualität von Auswertevorschrift. Hier laufen beide Netze durch dieselben
Radius- und Zonenvarianten, und dazu kommen Größen, die nicht an der Spitze
hängen (Perzentile, Nachgiebigkeit).

Aufruf (Umgebung mit pypardiso):
    python spikes/netz_spannungsvergleich.py <ausgabe.json> <name=modell.npz>...

`modell.npz` führt `knoten`, `tets`, `kraft` und `frei` (die freien Freiheitsgrade).
Liegt neben der Datei eine `u_pardiso.npy`, wird sie als Lösung verwendet.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]
RADIEN_MM = (0.0, 1.0, 2.0)
ZONEN_MM = (3.0, 6.0)


def main() -> int:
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
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, loese_tetraeder

    ziel = Path(sys.argv[1])
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    aufgabe, system = aufbau.aufgabe, aufbau.system
    c = steifigkeit(aufgabe.material.steifigkeit)

    ergebnisse: dict[str, dict] = {}
    for angabe in sys.argv[2:]:
        name, _, pfad_text = angabe.partition("=")
        pfad = Path(pfad_text)
        t0 = time.perf_counter()
        daten = np.load(pfad)
        knoten = np.asarray(daten["knoten"], dtype=np.float64)
        tets = np.asarray(daten["tets"], dtype=np.int64)
        # Positive Orientierung, damit nichts am Vorzeichen des Volumens hängt.
        a, b, d = (knoten[tets[:, i]] - knoten[tets[:, 0]] for i in (1, 2, 3))
        negativ = np.einsum("ij,ij->i", a, np.cross(b, d)) < 0.0
        tets[negativ, 1], tets[negativ, 2] = tets[negativ, 2].copy(), tets[negativ, 1].copy()

        basis = baue_basis(knoten, tets, ordnung=an.ORDNUNG)
        frei = np.asarray(daten["frei"], dtype=np.int64)
        gesperrt = np.setdiff1d(np.arange(basis.N), frei)
        kraft = np.asarray(daten["kraft"], dtype=np.float64)
        u_datei = pfad.with_name("u_pardiso.npy")
        if u_datei.is_file():
            u_frei = np.load(u_datei)
            if u_frei.shape != frei.shape:
                raise ValueError(
                    f"{u_datei.name}: erwartet {frei.shape}, vorhanden {u_frei.shape}."
                )
            u = np.zeros(basis.N)
            u[frei] = u_frei
            nachgiebigkeit = float(kraft @ u)
        else:
            erg = loese_tetraeder(basis, c, gesperrt, kraft, loeser="pardiso")
            u, nachgiebigkeit = erg.verschiebung, erg.nachgiebigkeit

        sp = tetspannungen(basis, u, c)
        mitten, vol = tetmittelpunkte(basis), tetvolumen(basis)
        roh = auslastung(sp, aufgabe.material)
        zeile: dict = {
            "tets": int(len(tets)),
            "ndof": int(basis.N),
            "c": nachgiebigkeit,
            "min_tet_volumen": float(vol.min()),
        }
        for radius in RADIEN_MM:
            gl = glaette_im_radius(roh, mitten, vol, radius_mm=radius) if radius else roh
            for zone in ZONEN_MM:
                bewertbar = ~an._ausgenommen_um_auswahl(konf, system, mitten, zone_mm=zone)
                idx = np.flatnonzero(bewertbar)
                i = idx[np.argmax(gl[idx])]
                zeile[f"r{radius:g}_zone{zone:g}"] = {
                    "max": float(gl[i]),
                    "ort": [round(float(x), 2) for x in mitten[i]],
                    "p99": float(np.percentile(gl[idx], 99)),
                    "p999": float(np.percentile(gl[idx], 99.9)),
                }
        ergebnisse[name] = zeile
        print(f"--- {name} ({time.perf_counter() - t0:.0f} s)", flush=True)
        for schluessel, wert in zeile.items():
            print(f"  {schluessel:14s} {wert}", flush=True)
        ziel.write_text(json.dumps(ergebnisse, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
