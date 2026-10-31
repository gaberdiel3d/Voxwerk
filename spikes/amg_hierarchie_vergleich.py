"""AMG am aktuellen Stand: jede Hierarchie neu gegen gehaltene Hierarchie."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.fem.loeser import (
    SUCHTOLERANZ,
    AmgLoeser,
    Vorkonditionierer,
    starrkoerpermoden,
)
from strukturoptimierer.fem.operator import simp_skalierung
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.optimize.lauf import baue_funktionale


def _dichten(aufgabe, ausgang: np.ndarray, anzahl: int = 6) -> list[np.ndarray]:
    rng = np.random.default_rng(20261029)
    felder = [ausgang.copy()]
    for _ in range(anzahl - 1):
        form = aufgabe.gitter.abmessungen[::-1]
        stoerung = gaussian_filter(rng.normal(size=form), sigma=1.0)
        stoerung *= 0.02 / np.max(np.abs(stoerung))
        naechste = felder[-1].reshape(form).copy()
        aktiv = aufgabe.zonen.aktiv.reshape(form)
        naechste[aktiv] = np.clip(naechste[aktiv] + stoerung[aktiv], 0.0, 1.005)
        felder.append(naechste.ravel())
    return felder


def _ein_schritt(loeser, kraft: np.ndarray, start: np.ndarray | None) -> tuple[dict, np.ndarray]:
    beginn = time.perf_counter()
    u = loeser.solve(kraft, start=start)
    sekunden = time.perf_counter() - beginn
    return {
        "loesen_s": sekunden,
        "krylov": loeser.iterationen,
        "residuum": loeser.residuum,
        "nachgiebigkeit_Nmm": float(np.dot(kraft, u)),
    }, u


def main() -> None:
    wurzel = Path.cwd()
    konfiguration = replace(
        lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufgabe = baue_aufgabe(konfiguration, bettflaeche=konfiguration.richtung_wahl).aufgabe
    funktionale = baue_funktionale(aufgabe)
    operator = funktionale.operator
    kraft = aufgabe.lastfaelle[0].kraft_N
    moden = starrkoerpermoden(aufgabe.gitter.knotenkoordinaten())
    ausgang = np.load(wurzel / "ergebnisse" / "tet_mit_festigkeit.npz")["dichte"]
    dichten = _dichten(aufgabe, ausgang)
    matrizen = [operator.zusammenbauen(simp_skalierung(d, strafexponent=3.0)) for d in dichten]
    ergebnisse = {"frisch": [], "gehalten": []}

    start = None
    for nummer, matrix in enumerate(matrizen):
        beginn = time.perf_counter()
        loeser = AmgLoeser(matrix, moden, toleranz=SUCHTOLERANZ)
        aufbau_s = time.perf_counter() - beginn
        werte, start = _ein_schritt(loeser, kraft, start)
        werte["aufbau_s"] = aufbau_s
        werte["gesamt_s"] = aufbau_s + werte["loesen_s"]
        ergebnisse["frisch"].append(werte)
        print(f"frisch {nummer}: {werte}", flush=True)

    vorkonditionierer = Vorkonditionierer(moden, toleranz=SUCHTOLERANZ)
    start = None
    for nummer, matrix in enumerate(matrizen):
        beginn = time.perf_counter()
        loeser = vorkonditionierer.fuer(matrix)
        aufbau_s = time.perf_counter() - beginn
        werte, start = _ein_schritt(loeser, kraft, start)
        werte["aufbau_s"] = aufbau_s
        werte["gesamt_s"] = aufbau_s + werte["loesen_s"]
        ergebnisse["gehalten"].append(werte)
        print(f"gehalten {nummer}: {werte}", flush=True)

    for name, werte in ergebnisse.items():
        print(
            name,
            "gesamt",
            sum(w["gesamt_s"] for w in werte),
            "aufbau",
            sum(w["aufbau_s"] for w in werte),
            "krylov",
            sum(w["krylov"] for w in werte),
            flush=True,
        )
    ausgabe = {
        **ergebnisse,
        "aufbauten_gehalten": vorkonditionierer.aufbauten,
        "toleranz": SUCHTOLERANZ,
        "relative_c_differenzen": [
            g["nachgiebigkeit_Nmm"] / f["nachgiebigkeit_Nmm"] - 1.0
            for f, g in zip(ergebnisse["frisch"], ergebnisse["gehalten"], strict=True)
        ],
    }
    ziel = wurzel / "ergebnisse" / "amg_hierarchie_vergleich.json"
    ziel.write_text(json.dumps(ausgabe, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
