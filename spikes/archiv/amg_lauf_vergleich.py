"""Echte Optimierungsiterationen: AMG-Hierarchie neu oder gehalten."""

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
from strukturoptimierer.optimize.schleife import Konstanten, lies_checkpoint


def _fortsetzung(checkpoint: Path):
    if not checkpoint.exists():
        return {}, 0.0
    stand = lies_checkpoint(checkpoint)
    verlauf = checkpoint.with_name(checkpoint.name.replace("_checkpoint.npz", "_verlauf.jsonl"))
    bisher = 0.0
    if verlauf.exists():
        bisher = sum(float(json.loads(z)["sekunden"]) for z in verlauf.read_text().splitlines())
    return {
        "start": stand.x,
        "erste_iteration": stand.iteration,
        "bezug": stand.bezug,
        "optimiererzustand": stand.zustand,
        "normierungen": stand.normierungen,
        "warmstartvektoren": stand.warmstart,
    }, bisher


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--iterationen", type=int, default=4)
    parser.add_argument("--nur", choices=("frisch", "gehalten"))
    args = parser.parse_args()
    if args.iterationen < 1:
        raise ValueError("Die Iterationsgrenze muss positiv sein.")

    wurzel = Path.cwd()
    konfiguration = replace(
        lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufgabe = baue_aufgabe(konfiguration, bettflaeche=konfiguration.richtung_wahl).aufgabe
    ergebnisse = {}
    suffix = "" if args.iterationen == 4 else f"_{args.iterationen}"
    ziel = wurzel / "ergebnisse" / f"amg_lauf_vergleich{suffix}.json"
    varianten = (("frisch", False), ("gehalten", True))
    for name, halten in varianten:
        if args.nur is not None and name != args.nur:
            continue
        checkpoint = wurzel / "ergebnisse" / f"amg{suffix}_{name}_checkpoint.npz"
        fortsetzung, bisher_s = _fortsetzung(checkpoint)
        beginn = time.perf_counter()
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=Konstanten(max_iterationen=args.iterationen),
            mit_festigkeit=True,
            hierarchie_halten=halten,
            protokoll_datei=wurzel / "ergebnisse" / f"amg{suffix}_{name}_verlauf.jsonl",
            checkpoint_datei=checkpoint,
            checkpoint_alle=10,
            kennung={"vergleich": f"amg{suffix}", "variante": name},
            **fortsetzung,
        )
        gesamt_s = bisher_s + time.perf_counter() - beginn
        np.savez(wurzel / "ergebnisse" / f"amg{suffix}_{name}.npz", dichte=lauf.ergebnis.dichte)
        ergebnisse[name] = {
            "gesamt_s": gesamt_s,
            "iterationen_s": [z.sekunden for z in lauf.ergebnis.protokoll],
            "nachgiebigkeit_Nmm": lauf.ergebnis.nachgiebigkeit,
            "hoechste_auslastung": max(
                (wert.wert for wert in lauf.ergebnis.festigkeit), default=0.0
            ),
            "volumenanteil": lauf.ergebnis.volumenanteil,
            "grauanteil": lauf.ergebnis.grauanteil,
            "dichte": lauf.ergebnis.dichte,
        }
        ohne_dichte = {k: v for k, v in ergebnisse[name].items() if k != "dichte"}
        print(name, ohne_dichte, flush=True)
        ziel.write_text(json.dumps({name: ohne_dichte}, indent=2), encoding="utf-8")

    if len(ergebnisse) != 2:
        return
    a = ergebnisse["frisch"]
    b = ergebnisse["gehalten"]
    ausgabe = {
        name: {k: v for k, v in werte.items() if k != "dichte"}
        for name, werte in ergebnisse.items()
    }
    ausgabe["vergleich"] = {
        "beschleunigung": a["gesamt_s"] / b["gesamt_s"],
        "relative_c_differenz": b["nachgiebigkeit_Nmm"] / a["nachgiebigkeit_Nmm"] - 1.0,
        "max_dichtedifferenz": float(np.max(np.abs(a["dichte"] - b["dichte"]))),
        "mittlere_dichtedifferenz": float(np.mean(np.abs(a["dichte"] - b["dichte"]))),
        "binaere_zellen_ungleich": int(
            np.count_nonzero((a["dichte"] >= 0.5) != (b["dichte"] >= 0.5))
        ),
    }
    ziel.write_text(json.dumps(ausgabe, indent=2), encoding="utf-8")
    print(json.dumps(ausgabe["vergleich"], indent=2), flush=True)


if __name__ == "__main__":
    main()
