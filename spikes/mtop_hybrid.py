"""Hybrid: grobe MTOP-FE am Anfang, volle 1-mm-FE am Ende."""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
from strukturoptimierer.optimize.mtop import baue_mtop_funktionale
from strukturoptimierer.optimize.schleife import Konstanten, _normierungen_von, optimiere


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stufen", nargs=2, type=int, default=(100, 50), metavar=("GROB", "FEIN"))
    args = parser.parse_args()
    grob_n, fein_n = args.stufen
    if grob_n < 1 or fein_n < 1:
        raise ValueError("Beide Stufen brauchen mindestens eine Iteration.")

    wurzel = Path.cwd()
    konf = lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml")
    fein = baue_aufgabe(replace(konf, voxelgroesse_mm=1.0), bettflaeche=konf.richtung_wahl).aufgabe
    grob = baue_aufgabe(replace(konf, voxelgroesse_mm=2.0), bettflaeche=konf.richtung_wahl).aufgabe
    kennung = f"{grob_n}_{fein_n}"
    beginn = time.perf_counter()

    f = baue_mtop_funktionale(
        fein,
        grob,
        mit_festigkeit=True,
        suche_grob=True,
        warmstart=True,
        hierarchie_halten=False,
    )
    erste = optimiere(
        f,
        fein.ziel.verbleibender_anteil,
        konstanten=Konstanten(max_iterationen=grob_n),
        protokoll_datei=wurzel / "ergebnisse" / f"hybrid_{kennung}_grob_verlauf.jsonl",
        checkpoint_datei=wurzel / "ergebnisse" / f"hybrid_{kennung}_grob_checkpoint.npz",
        kennung={"hybrid": kennung, "stufe": "grob"},
    )
    grob_s = time.perf_counter() - beginn
    np.savez(wurzel / "ergebnisse" / f"hybrid_{kennung}_grob.npz", dichte=erste.dichte)
    print(f"Grobstufe: {grob_s:.1f} s, c={erste.nachgiebigkeit:.8f}", flush=True)

    beginn_fein = time.perf_counter()
    lauf = fuehre_lauf_aus(
        fein,
        konstanten=Konstanten(max_iterationen=grob_n + fein_n),
        start=erste.x,
        erste_iteration=grob_n,
        optimiererzustand=erste.optimiererzustand,
        normierungen=_normierungen_von(f),
        mit_festigkeit=True,
        hierarchie_halten=False,
        protokoll_datei=wurzel / "ergebnisse" / f"hybrid_{kennung}_fein_verlauf.jsonl",
        checkpoint_datei=wurzel / "ergebnisse" / f"hybrid_{kennung}_fein_checkpoint.npz",
        kennung={"hybrid": kennung, "stufe": "fein"},
    )
    fein_s = time.perf_counter() - beginn_fein
    np.savez(wurzel / "ergebnisse" / f"hybrid_{kennung}_final.npz", dichte=lauf.ergebnis.dichte)
    ausgabe = {
        "grob_iterationen": grob_n,
        "fein_iterationen": fein_n,
        "grob_s": grob_s,
        "fein_s": fein_s,
        "gesamt_s": grob_s + fein_s,
        "nachgiebigkeit_Nmm": lauf.ergebnis.nachgiebigkeit,
        "hoechste_auslastung": max(w.wert for w in lauf.ergebnis.festigkeit),
        "volumenanteil": lauf.ergebnis.volumenanteil,
        "grauanteil": lauf.ergebnis.grauanteil,
        "warnungen": list(lauf.ergebnis.warnungen),
    }
    ziel = wurzel / "ergebnisse" / f"hybrid_{kennung}.json"
    ziel.write_text(json.dumps(ausgabe, indent=2), encoding="utf-8")
    print(json.dumps(ausgabe, indent=2), flush=True)


if __name__ == "__main__":
    main()
