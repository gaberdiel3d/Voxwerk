"""Kragarm und Bruecke als zusaetzliche Screening-Bauteiltypen."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.core import Gitter, Lastfall, Zonen
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
from strukturoptimierer.optimize.schleife import Konstanten


def _aufgabe(basis, art: str):
    gitter = Gitter(26, 12, 12, h_mm=3.0)
    mitten = gitter.elementmittelpunkte()
    knoten = gitter.knotenkoordinaten()
    fest = np.zeros(gitter.nel, dtype=bool)
    if art == "kragarm":
        fest |= mitten[:, 0] < 6.0
        fest |= (mitten[:, 0] >= 72.0) & (mitten[:, 2] >= 30.0)
        gesperrt = knoten[:, 0] < 1e-9
        belastet = (knoten[:, 0] > 77.9) & (knoten[:, 2] > 35.9)
    elif art == "bruecke":
        fest |= ((mitten[:, 0] < 6.0) | (mitten[:, 0] >= 72.0)) & (mitten[:, 2] < 6.0)
        fest |= (np.abs(mitten[:, 0] - 39.0) < 6.0) & (mitten[:, 2] >= 30.0)
        gesperrt = (knoten[:, 2] < 1e-9) & ((knoten[:, 0] < 1e-9) | (knoten[:, 0] > 77.9))
        belastet = (knoten[:, 2] > 35.9) & (np.abs(knoten[:, 0] - 39.0) < 3.0)
    else:
        raise ValueError(f"Unbekannter Bauteiltyp '{art}'.")
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero(belastet)
    kraft[angriff * 3 + 2] = -100.0 / angriff.size
    return replace(
        basis,
        gitter=gitter,
        zonen=Zonen(aktiv=~fest, fest=fest, leer=np.zeros(gitter.nel, dtype=bool)),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(gesperrt)),
        lastfaelle=(Lastfall(1, kraft),),
    )


def main() -> None:
    wurzel = Path.cwd()
    halten = "--frisch" not in sys.argv
    suffix = "" if halten else "_frisch"
    konf = replace(
        lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    basis = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe
    ergebnisse = {}
    for art in ("kragarm", "bruecke"):
        aufgabe = _aufgabe(basis, art)

        def melde(z, art=art):
            if (z.iteration + 1) % 25 == 0:
                print(
                    f"{art} Iteration {z.iteration + 1}: c={z.nachgiebigkeit:.6f}, "
                    f"G={z.grauanteil:.3f}, {z.sekunden:.2f} s",
                    flush=True,
                )

        beginn = time.perf_counter()
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=150),
            mit_festigkeit=True,
            hierarchie_halten=halten,
            protokoll_datei=wurzel / "ergebnisse" / f"screening_{art}{suffix}_verlauf.jsonl",
            rueckmeldung=melde,
        )
        gesamt_s = time.perf_counter() - beginn
        np.savez(
            wurzel / "ergebnisse" / f"screening_{art}{suffix}.npz", dichte=lauf.ergebnis.dichte
        )
        ergebnisse[art] = {
            "hierarchie_halten": halten,
            "gesamt_s": gesamt_s,
            "iterationen": lauf.ergebnis.iterationen,
            "median_iteration_s": float(np.median([z.sekunden for z in lauf.ergebnis.protokoll])),
            "nachgiebigkeit_Nmm": lauf.ergebnis.nachgiebigkeit,
            "volumenanteil": lauf.ergebnis.volumenanteil,
            "grauanteil": lauf.ergebnis.grauanteil,
            "hoechste_auslastung": max(w.wert for w in lauf.ergebnis.festigkeit),
            "warnungen": list(lauf.ergebnis.warnungen),
        }
        (wurzel / "ergebnisse" / f"screening_bauteiltypen{suffix}.json").write_text(
            json.dumps(ergebnisse, indent=2), encoding="utf-8"
        )
        print(art, ergebnisse[art], flush=True)


if __name__ == "__main__":
    main()
