"""Streuung des Nachweises am Netz je Entwurf (fTetWild ist nichtdeterministisch).

Frage: Kommt die Differenz der Auslastung zwischen dem AMG-Lauf (01.11.2026,
0,05642) und dem Mehrgitter-Lauf (02.11.2026, 0,05514) vom Entwurf oder von
der Netzstreuung? Dazu wird der Nachweis je Dichtefeld mehrfach frisch
gerechnet, **ein Nachweis je Prozess** (der Speicher eines Nachweises waechst
ueber mehrere Netze im selben Prozess, Arbeitsstand 02.11.2026).

Der Weg ist der des Produktlaufs (`projekt.rechne_projekt`), nichts ist
nachgebaut: Konfiguration lesen (`_lies`), `baue_aufgabe(..., bettflaeche=None)`
wie ohne `--lage`, `fertiges_netz` aus dem gespeicherten Dichtefeld,
`schreibe_stl`, dann `nachweis_am_netz` mit Standardkante, Standardloeser
(automatisch, also PARDISO in dieser Umgebung), derselben Lagerregel und
Vorschrift. Die SHA-256 des neu geschriebenen STL wird mit dem `ergebnis.stl`
des Laufs verglichen: Gleich heisst, die Kette Dichtefeld -> STL ist
deterministisch und die Streuung liegt allein hinter dem STL.

Zusaetzlich gemessen (Umhuellen im Prozess, aendert die Rechnung nicht):
Ort der hoechsten geglaetteten Auslastung unter den bewertbaren Tetraedern,
Zeiten fuer Vernetzen und Loesen, hoechster Arbeitssatz.

Aufruf (PowerShell; ein Nachweis, eine JSON-Zeile in --protokoll):
    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\nachweis_streuung.py --konfiguration <lauf>\\konfig.yaml `
        --ergebnis <lauf>\\ergebnis --name amg --wiederholung 1 `
        --arbeitsordner <ordner> --protokoll <ordner>\\rohdaten.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mehrgitter_lauf import spitzenspeicher_gb  # noqa: E402


def _sha256(pfad: Path) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


def _messpunkte(mitschrift: dict[str, Any]) -> None:
    """Umhuellt die Modulattribute, die `nachweis_am_netz` beim Aufruf nachschlaegt."""
    import strukturoptimierer.validation.am_netz as am_netz
    import strukturoptimierer.validation.festigkeit_netz as festigkeit_netz
    import strukturoptimierer.validation.ftetwild as ftetwild
    import strukturoptimierer.validation.tetraeder_fe as tetraeder_fe

    echt_glaette = festigkeit_netz.glaette_im_radius
    echt_aus = am_netz._ausgenommen_um_auswahl
    echt_netz = ftetwild.vernetze_tetraeder_ftetwild
    echt_loese = tetraeder_fe.loese_tetraeder

    def glaette(roh, mitten, *args, **kwargs):
        ergebnis = echt_glaette(roh, mitten, *args, **kwargs)
        mitschrift["geglaettet"].append(np.asarray(ergebnis))
        mitschrift["roh"].append(np.asarray(roh))
        return ergebnis

    def ausgenommen(konfiguration, system, mitten, *args, **kwargs):
        ergebnis = echt_aus(konfiguration, system, mitten, *args, **kwargs)
        mitschrift["mitten"].append(np.asarray(mitten))
        mitschrift["ausgenommen"].append(np.asarray(ergebnis, dtype=bool))
        return ergebnis

    def vernetze(*args, **kwargs):
        beginn = time.perf_counter()
        ergebnis = echt_netz(*args, **kwargs)
        mitschrift["vernetzen_s"] = time.perf_counter() - beginn
        return ergebnis

    def loese(*args, **kwargs):
        beginn = time.perf_counter()
        ergebnis = echt_loese(*args, **kwargs)
        mitschrift["loesen_s"] += time.perf_counter() - beginn
        return ergebnis

    festigkeit_netz.glaette_im_radius = glaette
    am_netz._ausgenommen_um_auswahl = ausgenommen
    ftetwild.vernetze_tetraeder_ftetwild = vernetze
    tetraeder_fe.loese_tetraeder = loese


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--konfiguration", type=Path, required=True)
    parser.add_argument("--ergebnis", type=Path, required=True, help="Ergebnisordner des Laufs")
    parser.add_argument("--name", required=True)
    parser.add_argument("--wiederholung", type=int, required=True)
    parser.add_argument("--arbeitsordner", type=Path, required=True)
    parser.add_argument("--protokoll", type=Path, required=True)
    args = parser.parse_args()

    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.postprocess.fertigstellen import fertiges_netz
    from strukturoptimierer.projekt import _lies
    from strukturoptimierer.report.ausgabe import lies_dichtefeld, schreibe_stl
    from strukturoptimierer.validation.am_netz import nachweis_am_netz

    dichtefeld = args.ergebnis / "dichtefeld.npz"
    lauf_stl = args.ergebnis / "ergebnis.stl"
    for pfad in (args.konfiguration, dichtefeld, lauf_stl):
        if not pfad.is_file():
            raise FileNotFoundError(f"Die Datei '{pfad}' gibt es nicht.")
    args.arbeitsordner.mkdir(parents=True, exist_ok=True)

    def melde(text: str) -> None:
        print(text, flush=True)

    beginn = time.perf_counter()
    konfiguration = _lies(args.konfiguration)
    aufbau = baue_aufgabe(konfiguration, bettflaeche=None)
    aufgabe = aufbau.aufgabe
    dichte, gitter = lies_dichtefeld(dichtefeld)
    if gitter.nel != aufgabe.gitter.nel or gitter.h_mm != aufgabe.gitter.h_mm:
        raise ValueError("Das Dichtefeld passt nicht zum Gitter der Konfiguration.")
    aufbau_s = time.perf_counter() - beginn

    beginn = time.perf_counter()
    fertig = fertiges_netz(
        dichte, aufgabe, aufbau.system.netz_hin(aufbau.geometrie.netz), melde=melde
    )
    stl = args.arbeitsordner / f"{args.name}_{args.wiederholung}.stl"
    schreibe_stl(fertig.netz, stl)
    nachbearbeitung_s = time.perf_counter() - beginn
    stl_gleich = _sha256(stl) == _sha256(lauf_stl)
    melde(f"STL neu gebaut ({nachbearbeitung_s:.1f} s), gleich dem Lauf-STL: {stl_gleich}")

    mitschrift: dict[str, Any] = {
        "geglaettet": [],
        "roh": [],
        "mitten": [],
        "ausgenommen": [],
        "vernetzen_s": None,
        "loesen_s": 0.0,
    }
    _messpunkte(mitschrift)
    nachweis = nachweis_am_netz(
        aufgabe,
        konfiguration,
        aufbau.system,
        stl,
        nachgiebigkeit_entwurf=None,
        nachgiebigkeit_voxel=None,
        auslastung_voxel=None,
        melde=melde,
    )
    if not nachweis.gelaufen:
        raise RuntimeError(f"Der Nachweis ist nicht gelaufen: {nachweis.grund}")

    orte = []
    for geglaettet, mitten, ausgenommen in zip(
        mitschrift["geglaettet"], mitschrift["mitten"], mitschrift["ausgenommen"], strict=True
    ):
        bewertbar = np.flatnonzero(~ausgenommen)
        k = int(bewertbar[np.argmax(geglaettet[bewertbar])])
        orte.append(
            {
                "tetraeder": k,
                "ort_mm": [float(v) for v in mitten[k]],
                "auslastung_geglaettet": float(geglaettet[k]),
                "bewertbar": int(bewertbar.size),
            }
        )

    zeile = {
        "name": args.name,
        "wiederholung": args.wiederholung,
        "auslastung": nachweis.auslastung_netz,
        "nachgiebigkeit": nachweis.nachgiebigkeit_netz,
        "tetraeder": nachweis.tetraeder,
        "freiheitsgrade": nachweis.freiheitsgrade,
        "kante_mm": nachweis.elementgroesse_mm,
        "nachweis_s": nachweis.sekunden,
        "vernetzen_s": mitschrift["vernetzen_s"],
        "loesen_s": mitschrift["loesen_s"],
        "aufbau_s": aufbau_s,
        "nachbearbeitung_s": nachbearbeitung_s,
        "stl_gleich_lauf": stl_gleich,
        "orte": orte,
        "netzhinweis": nachweis.netzhinweis,
        "spitze_gb": spitzenspeicher_gb(),
    }
    with args.protokoll.open("a", encoding="utf-8") as f:
        f.write(json.dumps(zeile) + "\n")
    melde(json.dumps(zeile))
    stl.unlink()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
