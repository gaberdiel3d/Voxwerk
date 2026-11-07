"""Vier echte Iterationen: Standard-AMG gegen BSR mit Energie-Glättung."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pyamg

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.fem.loeser import (
    LOESER_KEIM,
    STANDARD_MAXIT,
    STANDARD_TOLERANZ,
    AmgLoeser,
    starrkoerpermoden,
)
from strukturoptimierer.fem.operator import FEOperator
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.material import steifigkeit
from strukturoptimierer.optimize.lauf import baue_funktionale
from strukturoptimierer.optimize.schleife import Konstanten, optimiere


class BsrEnergyLoeser(AmgLoeser):
    def __init__(self, matrix, moden, toleranz=STANDARD_TOLERANZ):
        zustand = np.random.get_state()  # noqa: NPY002
        try:
            np.random.seed(LOESER_KEIM)  # noqa: NPY002
            self._matrix = matrix.tobsr(blocksize=(3, 3))
            self._hierarchie = pyamg.smoothed_aggregation_solver(
                self._matrix, B=moden, smooth="energy"
            )
        finally:
            np.random.set_state(zustand)  # noqa: NPY002
        self.neu_gebaut = True
        self._toleranz = toleranz
        self._maxit = STANDARD_MAXIT
        self.iterationen = None
        self.residuum = None


class BsrEnergyOperator(FEOperator):
    def faktorisieren(self, k, verfahren="automatisch", toleranz=None):
        return BsrEnergyLoeser(
            k,
            starrkoerpermoden(self.gitter.knotenkoordinaten()),
            STANDARD_TOLERANZ if toleranz is None else toleranz,
        )


def _funktionale(aufgabe, bsr: bool):
    f = baue_funktionale(
        aufgabe, mit_festigkeit=True, suche_grob=True, warmstart=True, hierarchie_halten=False
    )
    if bsr:
        f.operator = BsrEnergyOperator(
            aufgabe.gitter,
            steifigkeit(aufgabe.material.steifigkeit),
            aufgabe.gesperrte_dofs,
        )
    return f


def main() -> None:
    wurzel = Path.cwd()
    konf = replace(
        lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufgabe = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe
    ergebnisse = {}
    for name, bsr in (("standard", False), ("bsr_energy", True)):
        f = _funktionale(aufgabe, bsr)
        beginn = time.perf_counter()
        ergebnis = optimiere(
            f,
            aufgabe.ziel.verbleibender_anteil,
            konstanten=Konstanten(max_iterationen=4),
        )
        sekunden = time.perf_counter() - beginn
        ergebnisse[name] = {
            "gesamt_s": sekunden,
            "iterationen_s": [z.sekunden for z in ergebnis.protokoll],
            "nachgiebigkeit_Nmm": ergebnis.nachgiebigkeit,
            "hoechste_auslastung": max(w.wert for w in ergebnis.festigkeit),
            "volumenanteil": ergebnis.volumenanteil,
            "dichte": ergebnis.dichte,
        }
        print(name, {k: v for k, v in ergebnisse[name].items() if k != "dichte"}, flush=True)

    a = ergebnisse["standard"]
    b = ergebnisse["bsr_energy"]
    ausgabe = {
        name: {k: v for k, v in werte.items() if k != "dichte"}
        for name, werte in ergebnisse.items()
    }
    ausgabe["vergleich"] = {
        "beschleunigung": a["gesamt_s"] / b["gesamt_s"],
        "relative_c_differenz": b["nachgiebigkeit_Nmm"] / a["nachgiebigkeit_Nmm"] - 1.0,
        "relative_auslastung_differenz": b["hoechste_auslastung"] / a["hoechste_auslastung"] - 1.0,
        "max_dichtedifferenz": float(np.max(np.abs(a["dichte"] - b["dichte"]))),
        "mittlere_dichtedifferenz": float(np.mean(np.abs(a["dichte"] - b["dichte"]))),
    }
    ziel = wurzel / "ergebnisse" / "amg_bsr_lauf.json"
    ziel.write_text(json.dumps(ausgabe, indent=2), encoding="utf-8")
    print(json.dumps(ausgabe["vergleich"], indent=2), flush=True)


if __name__ == "__main__":
    main()
