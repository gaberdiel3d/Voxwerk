"""Reale 1-mm-Dichte: volles Voxel-FE gegen MTOP mit grobem Voxel-FE."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.optimize.lauf import baue_funktionale
from strukturoptimierer.optimize.mtop import baue_mtop_funktionale


def _zustand(funktionale, dichte: np.ndarray) -> tuple[dict, np.ndarray]:
    kraefte = [lastfall.kraft_N for lastfall in funktionale.lastfaelle]
    gewichte = np.array([lastfall.gewicht for lastfall in funktionale.lastfaelle])
    start = time.perf_counter()
    loeser, loesungen, nachgiebigkeit, gradient = funktionale._zustand(
        dichte, kraefte, gewichte, 3.0
    )
    festigkeit = ()
    if funktionale.bedingungen:
        festigkeit, _ = funktionale._festigkeit(dichte, kraefte, 3.0, False, loeser, loesungen)
    sekunden = time.perf_counter() - start
    return {
        "sekunden": sekunden,
        "nachgiebigkeit_Nmm": nachgiebigkeit,
        "hoechste_auslastung": max(wert.hoechste for wert in festigkeit),
        "G": max(wert.wert for wert in festigkeit),
        "maximale_verschiebung_mm": max(
            float(np.linalg.norm(u.reshape(-1, 3), axis=1).max()) for u in loesungen
        ),
    }, gradient


def main() -> None:
    wurzel = Path.cwd()
    konfiguration = lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml")
    aufgaben = {}
    for name, h in (("fein", 1.0), ("grob", 2.0)):
        aufbau = baue_aufgabe(
            replace(konfiguration, voxelgroesse_mm=h),
            bettflaeche=konfiguration.richtung_wahl,
        )
        aufgaben[name] = aufbau.aufgabe
    dichte = np.load(wurzel / "ergebnisse" / "tet_mit_festigkeit.npz")["dichte"]
    fein = baue_funktionale(
        aufgaben["fein"],
        mit_festigkeit=True,
        suche_grob=True,
        warmstart=True,
        hierarchie_halten=True,
    )
    mtop = baue_mtop_funktionale(
        aufgaben["fein"],
        aufgaben["grob"],
        mit_festigkeit=True,
        suche_grob=True,
        warmstart=True,
        hierarchie_halten=True,
    )
    ergebnis_fein, gradient_fein = _zustand(fein, dichte)
    print("FEIN", json.dumps(ergebnis_fein), flush=True)
    ergebnis_mtop, gradient_mtop = _zustand(mtop, dichte)
    print("MTOP", json.dumps(ergebnis_mtop), flush=True)
    relative = {
        name: ergebnis_mtop[name] / ergebnis_fein[name] - 1.0
        for name in ("nachgiebigkeit_Nmm", "hoechste_auslastung", "maximale_verschiebung_mm")
    }
    relative["gradient_norm"] = float(
        np.linalg.norm(gradient_mtop - gradient_fein) / np.linalg.norm(gradient_fein)
    )
    relative["gradient_kosinus"] = float(
        np.dot(gradient_mtop, gradient_fein)
        / (np.linalg.norm(gradient_mtop) * np.linalg.norm(gradient_fein))
    )
    ausgabe = {
        "fein": ergebnis_fein,
        "mtop": ergebnis_mtop,
        "relative_abweichung": relative,
        "abbildung_nnz": mtop.abbildung.matrix.nnz,
        "beschleunigung": ergebnis_fein["sekunden"] / ergebnis_mtop["sekunden"],
    }
    ziel = wurzel / "ergebnisse" / "mtop_zustand_2mm.json"
    ziel.write_text(json.dumps(ausgabe, indent=2), encoding="utf-8")
    print(json.dumps(ausgabe, indent=2), flush=True)


if __name__ == "__main__":
    main()
