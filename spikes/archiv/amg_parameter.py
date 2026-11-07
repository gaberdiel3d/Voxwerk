"""Wenige AMG-Varianten auf zwei realen 1-mm-Matrizen."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pyamg
from amg_hierarchie_vergleich import _dichten

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.fem.loeser import LOESER_KEIM, SUCHTOLERANZ, starrkoerpermoden
from strukturoptimierer.fem.operator import simp_skalierung
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.optimize.lauf import baue_funktionale


def _hierarchie(matrix, moden, variante: str):
    if variante == "standard":
        return pyamg.smoothed_aggregation_solver(matrix, B=moden)
    if variante == "bsr":
        matrix = matrix.tobsr(blocksize=(3, 3))
        return pyamg.smoothed_aggregation_solver(matrix, B=moden)
    if variante == "bsr_energy":
        matrix = matrix.tobsr(blocksize=(3, 3))
        return pyamg.smoothed_aggregation_solver(matrix, B=moden, smooth="energy")
    if variante == "rootnode":
        return pyamg.rootnode_solver(matrix, B=moden)
    raise ValueError(f"Unbekannte Variante '{variante}'.")


def _speicher(hierarchie) -> int:
    summe = 0
    for ebene in hierarchie.levels:
        for name in ("A", "P", "R"):
            feld = getattr(ebene, name, None)
            if feld is not None and hasattr(feld, "data"):
                summe += int(feld.data.nbytes + feld.indices.nbytes + feld.indptr.nbytes)
        b = getattr(ebene, "B", None)
        if b is not None:
            summe += int(np.asarray(b).nbytes)
    return summe


def main() -> None:
    wurzel = Path.cwd()
    konf = replace(
        lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufgabe = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl).aufgabe
    operator = baue_funktionale(aufgabe).operator
    kraft = aufgabe.lastfaelle[0].kraft_N
    moden = starrkoerpermoden(aufgabe.gitter.knotenkoordinaten())
    ausgang = np.load(wurzel / "ergebnisse" / "tet_mit_festigkeit.npz")["dichte"]
    matrizen = [
        operator.zusammenbauen(simp_skalierung(d, strafexponent=3.0))
        for d in _dichten(aufgabe, ausgang, 2)
    ]
    ergebnisse = {}
    ziel = wurzel / "ergebnisse" / "amg_parameter.json"
    start = None
    for nummer, matrix in enumerate(matrizen):
        standard_loesung = None
        for variante in ("standard", "bsr", "bsr_energy", "rootnode"):
            zustand = np.random.get_state()  # noqa: NPY002
            try:
                np.random.seed(LOESER_KEIM)  # noqa: NPY002
                beginn = time.perf_counter()
                hierarchie = _hierarchie(matrix, moden, variante)
                aufbau_s = time.perf_counter() - beginn
                verlauf = []
                beginn = time.perf_counter()
                u = hierarchie.solve(
                    kraft,
                    x0=start,
                    tol=SUCHTOLERANZ,
                    accel="cg",
                    residuals=verlauf,
                    maxiter=2000,
                )
                loesen_s = time.perf_counter() - beginn
            finally:
                np.random.set_state(zustand)  # noqa: NPY002
            rest = float(np.linalg.norm(kraft - matrix @ u) / np.linalg.norm(kraft))
            werte = {
                "aufbau_s": aufbau_s,
                "loesen_s": loesen_s,
                "gesamt_s": aufbau_s + loesen_s,
                "krylov": len(verlauf) - 1,
                "residuum": rest,
                "nachgiebigkeit_Nmm": float(kraft @ u),
                "speicher_bytes": _speicher(hierarchie),
            }
            ergebnisse[f"{nummer}_{variante}"] = werte
            ziel.write_text(json.dumps(ergebnisse, indent=2), encoding="utf-8")
            print(nummer, variante, werte, flush=True)
            if variante == "standard":
                standard_loesung = u
            del hierarchie
        start = standard_loesung


if __name__ == "__main__":
    main()
