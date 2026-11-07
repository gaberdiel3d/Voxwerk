"""Zusammenhang und Volumen der 1,5-mm-Stufe bewerten.

python spikes/stufen_diagnose.py [naechster|trilinear]
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def main() -> None:
    from scipy.ndimage import label

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    methode = sys.argv[1] if len(sys.argv) > 1 else "naechster"
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.5
    )
    aufgabe = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe
    g = aufgabe.gitter
    daten = np.load(WURZEL / "ergebnisse" / f"stufenlauf_{methode}_stufe2.npz")
    dichte = daten["dichte"].reshape(g.nelz, g.nely, g.nelx)
    material = dichte > 0.5
    marken, anzahl = label(material, structure=np.ones((3, 3, 3), dtype=int))
    gesperrte_knoten = np.unique(aufgabe.gesperrte_dofs // 3)
    lager = np.zeros(g.ndof // 3, dtype=bool)
    lager[gesperrte_knoten] = True
    elemente = g.elementknoten()
    komponenten = []
    for nummer in range(1, anzahl + 1):
        zellen = np.flatnonzero(marken.ravel() == nummer)
        an_lager = bool(np.any(lager[elemente[zellen]]))
        komponenten.append({"zellen": int(len(zellen)), "an_lager": an_lager})
    ergebnis = {
        "methode": methode,
        "nachgiebigkeit": float(daten["nachgiebigkeit"]),
        "volumenanteil": float(daten["volumenanteil"]),
        "materialkomponenten": komponenten,
        "unverbundene_komponenten": sum(not k["an_lager"] for k in komponenten),
        "anteil_fast_leer": float(np.mean(dichte < 0.01)),
    }
    print(json.dumps(ergebnis, indent=2), flush=True)


if __name__ == "__main__":
    main()
