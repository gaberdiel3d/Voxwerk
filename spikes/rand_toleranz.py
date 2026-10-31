"""Hängt der Unterschied zwischen zwei Netzen derselben Haut an der Randbedingungsregel?

Das Programm sperrt alle Knoten und belastet alle Randfacetten, die höchstens
`toleranz_mm` von der Lager- beziehungsweise Lastfläche entfernt sind (Voxelkante,
also 1 mm). Wie viele Knoten das sind, hängt von der Knotendichte des Netzes ab.
Dieses Skript rechnet dasselbe Bauteil mit mehreren Toleranzen: Wenn die Netze bei
enger Toleranz übereinstimmen und bei weiter nicht, liegt die Ursache in der Regel.

Aufruf (Umgebung mit pypardiso):
    python spikes/rand_toleranz.py <ausgabe.json> <toleranz_mm,...> <name=netz.npz>...
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def main() -> int:
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.validation import am_netz as an
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, loese_tetraeder

    ziel = Path(sys.argv[1])
    toleranzen = [float(t) for t in sys.argv[2].split(",")]
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)

    ergebnisse: dict[str, dict] = {}
    for angabe in sys.argv[3:]:
        name, _, pfad = angabe.partition("=")
        daten = np.load(pfad)
        knoten = np.asarray(daten["knoten"], dtype=np.float64)
        tets = np.array(daten["tets"], dtype=np.int64)
        a, b, d = (knoten[tets[:, i]] - knoten[tets[:, 0]] for i in (1, 2, 3))
        negativ = np.einsum("ij,ij->i", a, np.cross(b, d)) < 0.0
        tets[negativ, 1], tets[negativ, 2] = tets[negativ, 2].copy(), tets[negativ, 1].copy()
        basis = baue_basis(knoten, tets, ordnung=an.ORDNUNG)
        for toleranz in toleranzen:
            t0 = time.perf_counter()
            try:
                gesperrt, lasten = an.randbedingungen_am_netz(konf, aufbau.system, basis, toleranz)
            except ValueError as fehler:
                print(f"{name} Toleranz {toleranz:g}: {fehler}", flush=True)
                continue
            kraft = lasten[min(lasten)]
            erg = loese_tetraeder(basis, c, gesperrt, kraft, loeser="pardiso")
            zeile = {
                "tets": int(len(tets)),
                "toleranz_mm": toleranz,
                "gesperrte_dofs": int(gesperrt.size),
                "kraft_summe": [float(x) for x in kraft.reshape(-1, 3).sum(axis=0)],
                "kraftknoten": int(np.count_nonzero(kraft.reshape(-1, 3).any(axis=1))),
                "c": erg.nachgiebigkeit,
                "sekunden": time.perf_counter() - t0,
            }
            ergebnisse[f"{name}_tol{toleranz:g}"] = zeile
            print(
                f"{name:9s} Toleranz {toleranz:4g}: c = {zeile['c']:.4f}  "
                f"gesperrte Freiheitsgrade {zeile['gesperrte_dofs']:6d}  "
                f"Lastknoten {zeile['kraftknoten']:6d}  ({zeile['sekunden']:.0f} s)",
                flush=True,
            )
            ziel.write_text(json.dumps(ergebnisse, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
