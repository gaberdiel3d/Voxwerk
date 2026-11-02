"""Der volle Produktlauf mit gehaltener AMG-Hierarchie und Deckel.

Frage: Wie schnell ist der echte 1-mm-Lauf mit `hierarchie_halten=True`,
seit das CG mit gehaltener Hierarchie hoechstens `DECKEL_FAKTOR` Krylov-
Zahlen bekommt (`fem.loeser`)? Der Lauf ohne Deckel war 34,56 % langsamer
als der frische (16.827 s gegen 12.505 s), getragen von 13 Ausreissern
nach den beta-Spruengen.

**Der echte Produktpfad**, nicht ein nachgebauter: `projekt.rechne_projekt`
mit denselben Argumenten wie die Kommandozeile, samt Nachrechnung,
Nachweis am Netz und Bericht. Der Standard im Produkt bleibt `False`;
umgestellt wird er nur in diesem Prozess, indem `fuehre_lauf_aus` an den
beiden Stellen, an denen es nachgeschlagen wird (`projekt` fuer den Lauf,
`optimize.lauf` fuer die Nachrechnung), durch eine Fassung mit
`hierarchie_halten=True` ersetzt wird. So rechnet der Prozess genau so,
als waere der Standard umgestellt.

Zusaetzlich wird jede Loesung mit gehaltener oder frischer Hierarchie
protokolliert (`loesungen.jsonl` neben dem Ergebnisordner): ob gehalten,
wie viele Krylov-Schritte, ob der Rueckfall gebaut hat, Sekunden.

Aufruf (PowerShell, aus dem Projektordner, Interpreter mit PARDISO, OCP
und pytetwild; $s ist der Scratchpad-Ordner der Sitzung, in der der Lauf
entstand, C:\\Users\\<user>\\AppData\\Local\\Temp\\claude\\
e--Projekte-strukturoptimierer\\8bdde739-ceab-430c-aacb-6bfb1d5e01b3\\scratchpad):

    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\halten_lauf.py --konfiguration "$s\\lauf1mm\\konfig.yaml" `
        --ausgabe "$s\\lauf_halten\\ergebnis" --iterationen 150

Detached mit Log (so gestartet am 02.11.2026):

    Start-Process -FilePath $py -WorkingDirectory E:\\Projekte\\strukturoptimierer `
        -ArgumentList "-u", "spikes\\halten_lauf.py", "--konfiguration", ... `
        -RedirectStandardOutput "$s\\lauf_halten\\lauf.log" `
        -RedirectStandardError "$s\\lauf_halten\\lauf.err" -WindowStyle Hidden -PassThru
"""

from __future__ import annotations

import argparse
import functools
import json
import time
from pathlib import Path

import strukturoptimierer.fem.loeser as loeser_modul
import strukturoptimierer.optimize.lauf as lauf_modul
import strukturoptimierer.projekt as projekt_modul
from strukturoptimierer.cli import _fortschritt


def _gehalten(echt):
    @functools.wraps(echt)
    def mit_halten(*args, **kwargs):
        kwargs.setdefault("hierarchie_halten", True)
        return echt(*args, **kwargs)

    return mit_halten


def _protokolliere_loesungen(datei: Path) -> None:
    """Haengt sich hinter `_ueberwache` und schreibt jede Loesung mit."""
    echt_ueberwache = loeser_modul._ueberwache

    def ueberwache_mit_protokoll(vorkonditionierer, loeser) -> None:
        echt_ueberwache(vorkonditionierer, loeser)
        beobachtet = loeser.solve

        def solve(rechte_seite, start=None):
            gehalten = not loeser.neu_gebaut
            frisch_vorher = vorkonditionierer._krylov_frisch
            aufbauten = vorkonditionierer.aufbauten
            beginn = time.perf_counter()
            u = beobachtet(rechte_seite, start)
            zeile = {
                "gehalten": gehalten,
                "krylov_frisch_vorher": frisch_vorher,
                "krylov": loeser.iterationen,
                "rueckfall": vorkonditionierer.aufbauten > aufbauten,
                "sekunden": round(time.perf_counter() - beginn, 3),
            }
            with datei.open("a", encoding="utf-8") as f:
                f.write(json.dumps(zeile) + "\n")
            return u

        loeser.solve = solve

    loeser_modul._ueberwache = ueberwache_mit_protokoll


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--konfiguration", type=Path, required=True)
    parser.add_argument("--ausgabe", type=Path, required=True)
    parser.add_argument("--iterationen", type=int, required=True)
    args = parser.parse_args()
    if args.iterationen < 1:
        raise ValueError("Die Iterationsgrenze muss positiv sein.")
    if args.ausgabe.exists() and any(args.ausgabe.iterdir()):
        raise ValueError(
            f"Der Ausgabeordner '{args.ausgabe}' ist nicht leer. Ein neuer Lauf gehört in "
            "einen neuen Ordner."
        )

    projekt_modul.fuehre_lauf_aus = _gehalten(projekt_modul.fuehre_lauf_aus)
    lauf_modul.fuehre_lauf_aus = _gehalten(lauf_modul.fuehre_lauf_aus)
    args.ausgabe.parent.mkdir(parents=True, exist_ok=True)
    _protokolliere_loesungen(args.ausgabe.parent / "loesungen.jsonl")
    print(
        f"hierarchie_halten=True, DECKEL_FAKTOR={loeser_modul.DECKEL_FAKTOR}, "
        f"DECKEL_UNTERGRENZE={loeser_modul.DECKEL_UNTERGRENZE}, "
        f"HOECHSTALTER={loeser_modul.HOECHSTALTER}, KRYLOV_ANSTIEG={loeser_modul.KRYLOV_ANSTIEG}",
        flush=True,
    )

    beginn = time.perf_counter()
    rueckgabe = projekt_modul.rechne_projekt(
        args.konfiguration,
        args.ausgabe,
        iterationen=args.iterationen,
        melde=functools.partial(print, flush=True),
        je_iteration=_fortschritt,
    )
    print(f"Gesamtzeit {time.perf_counter() - beginn:.1f} s, Rueckgabe {rueckgabe}", flush=True)
    return rueckgabe


if __name__ == "__main__":
    raise SystemExit(main())
