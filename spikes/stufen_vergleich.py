"""Grob-zu-fein gegen den vollständigen 1-mm-Bezugslauf.

python spikes/stufen_vergleich.py lauf
python spikes/stufen_vergleich.py bewerte <bezugsdichte.npz>
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]
AUSGABE = WURZEL / "ergebnisse" / "stufenlauf_1mm.npz"
PROTOKOLL = WURZEL / "ergebnisse" / "stufenlauf_verlauf.jsonl"
REFERENZ_C = 8.80485
REFERENZ_ITERATIONEN = 120


def _aufgabe_und_konfiguration():
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    return aufbau.aufgabe, konf


def _ausgabe(methode: str) -> Path:
    return WURZEL / "ergebnisse" / f"stufenlauf_{methode}_1mm.npz"


def _protokoll(methode: str) -> Path:
    return WURZEL / "ergebnisse" / f"stufenlauf_{methode}_verlauf.jsonl"


def lauf(uebertragung="naechster", endgroesse=1.0) -> None:
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.optimize.stufen import fuehre_stufenlauf_aus

    _, konf = _aufgabe_und_konfiguration()

    def aufgabe_fuer(groesse):
        aktuell = replace(konf, voxelgroesse_mm=groesse)
        return baue_aufgabe(aktuell, bettflaeche=aktuell.richtung_wahl).aufgabe

    beginn = time.perf_counter()

    def meldung(z):
        if z.iteration % 10 == 0:
            print(
                f"  {z.iteration:3d}: c={z.nachgiebigkeit:.6f}, V={z.volumenanteil:.5f}, "
                f"grau={z.grauanteil:.5f}, {z.sekunden:.1f} s",
                flush=True,
            )

    def nach_stufe(nummer, stufe, lauf_ergebnis, aufgabe):
        e = lauf_ergebnis.ergebnis
        pfad = WURZEL / "ergebnisse" / f"stufenlauf_{uebertragung}_stufe{nummer}.npz"
        np.savez(
            pfad,
            dichte=e.dichte,
            nachgiebigkeit=e.nachgiebigkeit,
            volumenanteil=e.volumenanteil,
            grauanteil=e.grauanteil,
            iterationen=e.iterationen,
            voxelgroesse_mm=stufe.voxelgroesse_mm,
        )
        print(f"  Zwischenstand abgelegt: {pfad.name}", flush=True)

    ergebnis = fuehre_stufenlauf_aus(
        aufgabe_fuer,
        endgroesse,
        mit_festigkeit=True,
        melde=lambda text: print(text, flush=True),
        nach_stufe=nach_stufe,
        uebertragung=uebertragung,
        protokoll_datei=_protokoll(uebertragung),
        rueckmeldung=meldung,
    )
    e = ergebnis.ergebnis
    sekunden = time.perf_counter() - beginn
    np.savez(
        _ausgabe(uebertragung),
        dichte=e.dichte,
        nachgiebigkeit=e.nachgiebigkeit,
        volumenanteil=e.volumenanteil,
        grauanteil=e.grauanteil,
        iterationen=e.iterationen,
        abbruchgrund=e.abbruchgrund,
        massenabweichung=ergebnis.massenabweichung,
        sekunden=sekunden,
        hoechste_bedingung=max((w.wert for w in e.festigkeit), default=0.0),
    )
    print(
        f"FERTIG: c={e.nachgiebigkeit:.8f}, V={e.volumenanteil:.7f}, "
        f"Iterationen={e.iterationen}, Zeit={sekunden:.1f} s, Grund={e.abbruchgrund}",
        flush=True,
    )


def bewerte(bezug: Path, methode="naechster") -> None:
    from strukturoptimierer.optimize.schleife import zulaessigkeit
    from strukturoptimierer.strength import pruefe_festigkeit

    aufgabe, _ = _aufgabe_und_konfiguration()
    neu = np.load(_ausgabe(methode))
    referenz = np.asarray(np.load(bezug)["dichte"], dtype=np.float64).ravel()
    dichte = np.asarray(neu["dichte"], dtype=np.float64).ravel()
    if referenz.shape != dichte.shape:
        raise ValueError("Referenz und Stufendichte haben verschiedene Formen.")

    fest_referenz = pruefe_festigkeit(aufgabe, referenz)
    fest_neu = pruefe_festigkeit(aufgabe, dichte)
    ort_referenz = np.asarray(fest_referenz.schlimmster.spitze.ort_mm)
    ort_neu = np.asarray(fest_neu.schlimmster.spitze.ort_mm)
    abstand = float(np.linalg.norm(ort_referenz - ort_neu))
    gekippt = float(np.mean((referenz > 0.5) != (dichte > 0.5)))
    masse_referenz = float(referenz[aufgabe.zonen.aktiv].mean())
    masse_neu = float(dichte[aufgabe.zonen.aktiv].mean())
    from types import SimpleNamespace

    urteil = zulaessigkeit(
        SimpleNamespace(
            massenabweichung=float(neu["massenabweichung"]),
            ergebnis=SimpleNamespace(
                festigkeit=[SimpleNamespace(wert=float(neu["hoechste_bedingung"]))],
                abbruchgrund=str(neu["abbruchgrund"]),
            ),
        )
    )
    werte = {
        "c_referenz": REFERENZ_C,
        "c_neu": float(neu["nachgiebigkeit"]),
        "c_abweichung": abs(float(neu["nachgiebigkeit"]) / REFERENZ_C - 1.0),
        "iterationen_referenz": REFERENZ_ITERATIONEN,
        "iterationen_neu": int(neu["iterationen"]),
        "sekunden_neu": float(neu["sekunden"]),
        "volumen_referenz": masse_referenz,
        "volumen_neu": masse_neu,
        "volumen_abweichung": abs(masse_neu / masse_referenz - 1.0),
        "auslastung_referenz": fest_referenz.auslastung(),
        "auslastung_neu": fest_neu.auslastung(),
        "auslastung_abweichung": abs(fest_neu.auslastung() / fest_referenz.auslastung() - 1.0),
        "ort_abstand_mm": abstand,
        "mode_referenz": fest_referenz.schlimmster.mode,
        "mode_neu": fest_neu.schlimmster.mode,
        "gekippte_zellen": gekippt,
        "zulaessig": urteil.zulaessig,
        "grauanteil": float(neu["grauanteil"]),
    }
    kriterien = {
        "nachgiebigkeit": werte["c_abweichung"] <= 0.02,
        "volumen": werte["volumen_abweichung"] <= 0.005,
        "festigkeit": werte["auslastung_abweichung"] <= 0.05,
        "ort": abstand <= 2.0 * aufgabe.gitter.h_mm,
        "mode": werte["mode_referenz"] == werte["mode_neu"],
        "topologie": gekippt <= 0.02,
        "zulaessigkeit": urteil.zulaessig,
    }
    ergebnis = {"werte": werte, "kriterien": kriterien, "bestanden": all(kriterien.values())}
    pfad = WURZEL / "ergebnisse" / f"stufenlauf_{methode}_abnahme.json"
    pfad.write_text(json.dumps(ergebnis, indent=2), encoding="utf-8")
    print(json.dumps(ergebnis, indent=2), flush=True)


def main() -> int:
    if sys.argv[1] == "lauf":
        lauf(
            sys.argv[2] if len(sys.argv) > 2 else "naechster",
            float(sys.argv[3]) if len(sys.argv) > 3 else 1.0,
        )
    elif sys.argv[1] == "bewerte":
        bewerte(Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else "naechster")
    else:
        raise ValueError("Erwartet wird 'lauf' oder 'bewerte'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
