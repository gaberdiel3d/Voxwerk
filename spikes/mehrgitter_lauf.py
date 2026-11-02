"""Der volle Produktlauf mit dem geometrischen Mehrgitter (Plan Multigrid, Stufe 3).

Frage: Erfuellt der echte 1-mm-Lauf mit `verfahren="mehrgitter"` die vorab
festgelegte Abnahme gegen den frischen AMG-Lauf vom 01.11.2026 (10.836 s,
c = 8,7961; `docs/plan_multigrid.md`, Stufe 3)?

**Der echte Produktpfad**, nicht ein nachgebauter: `projekt.rechne_projekt`
mit denselben Argumenten wie die Kommandozeile, samt Nachbearbeitung,
Nachweis am Netz und Bericht. Der Standard im Produkt bleibt AMG; umgestellt
wird nur in diesem Prozess, indem `fuehre_lauf_aus` an den beiden Stellen,
an denen es nachgeschlagen wird (`projekt` fuer den Lauf, `optimize.lauf`
fuer eine etwaige Nachrechnung), durch eine Fassung ersetzt wird, die
"automatisch" als "mehrgitter" rechnet. So rechnet die Optimierung genau
so, als waere der Standard umgestellt. **Nicht** umgestellt sind die
Einzelloesungen ausserhalb der Schleife (Vorher/Nachher, Festigkeitspruefung
am binarisierten Ergebnis): Sie gehen weiter ueber `FEOperator.faktorisieren`
mit "automatisch", also AMG, und liegen ausserhalb der gemessenen
Optimierungszeit.

Zusaetzlich (Messung, keine Aenderung der Rechnung):

* `loesungen.jsonl` neben dem Ergebnisordner: je Mehrgitter-Loeser eine Zeile
  "aufbau" (Sekunden fuer Hierarchie samt Lanczos und SuperLU) und je Loesung
  eine Zeile "loesung" (Sekunden, CG-Schritte, Verfahren, Residuum; ein
  Rueckfall auf AMG steckt samt AMG-Aufbau in den Sekunden dieser Loesung).
* je Iteration der hoechste Arbeitssatz des Prozesses (`speicher.jsonl`), damit
  sich die Spitze der Optimierung von der des Nachweises trennen laesst.

Verfahren, CG-Schritte und Rueckfaelle je Iteration stehen seit dem
02.11.2026 im Produkt-Verlaufsprotokoll (`verlauf.jsonl`).

Aufruf (PowerShell, aus dem Projektordner; derselbe Interpreter wie beim
Vergleichslauf und `spikes/halten_lauf.py`, mit PARDISO fuer den Nachweis;
$s ist der Scratchpad-Ordner der Sitzung):

    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\mehrgitter_lauf.py --konfiguration "$s\\mg_lauf\\konfig.yaml" `
        --ausgabe "$s\\mg_lauf\\ergebnis" --iterationen 150
"""

from __future__ import annotations

import argparse
import ctypes
import functools
import json
import time
from ctypes import wintypes
from pathlib import Path

import strukturoptimierer.fem.mehrgitter as mg
import strukturoptimierer.optimize.lauf as lauf_modul
import strukturoptimierer.projekt as projekt_modul
from strukturoptimierer.cli import _fortschritt


def spitzenspeicher_gb() -> float:
    """Hoechster Arbeitssatz dieses Prozesses in GB (Windows, ohne psutil)."""

    class Zaehler(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    z = Zaehler()
    z.cb = ctypes.sizeof(z)
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(z), z.cb)
    return z.PeakWorkingSetSize / 1024**3


def _mit_mehrgitter(echt):
    @functools.wraps(echt)
    def mehrgitter(*args, **kwargs):
        if kwargs.get("verfahren", "automatisch") == "automatisch":
            kwargs["verfahren"] = "mehrgitter"
        return echt(*args, **kwargs)

    return mehrgitter


def _protokolliere_loesungen(datei: Path) -> None:
    """Misst Aufbau und Loesungen jedes `MehrgitterLoeser` (Klassenebene)."""
    echt_init = mg.MehrgitterLoeser.__init__
    echt_solve = mg.MehrgitterLoeser.solve

    def schreibe(zeile: dict) -> None:
        with datei.open("a", encoding="utf-8") as f:
            f.write(json.dumps(zeile) + "\n")

    def init(self, *args, **kwargs):
        beginn = time.perf_counter()
        echt_init(self, *args, **kwargs)
        schreibe(
            {
                "art": "aufbau",
                "sekunden": round(time.perf_counter() - beginn, 4),
                "grobstufe_singulaer": self._hierarchie is None,
            }
        )

    def solve(self, rechte_seite, start=None):
        vorher = self.rueckfaelle
        beginn = time.perf_counter()
        u = echt_solve(self, rechte_seite, start)
        schreibe(
            {
                "art": "loesung",
                "sekunden": round(time.perf_counter() - beginn, 4),
                "iterationen": self.iterationen,
                "verfahren": self.verfahren_zuletzt,
                "residuum": self.residuum,
                "warm": start is not None,
                "rueckfall": self.rueckfallgrund if self.rueckfaelle > vorher else None,
            }
        )
        return u

    mg.MehrgitterLoeser.__init__ = init  # type: ignore[method-assign]
    mg.MehrgitterLoeser.solve = solve  # type: ignore[method-assign]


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

    projekt_modul.fuehre_lauf_aus = _mit_mehrgitter(projekt_modul.fuehre_lauf_aus)
    lauf_modul.fuehre_lauf_aus = _mit_mehrgitter(lauf_modul.fuehre_lauf_aus)
    args.ausgabe.parent.mkdir(parents=True, exist_ok=True)
    _protokolliere_loesungen(args.ausgabe.parent / "loesungen.jsonl")
    speicher = args.ausgabe.parent / "speicher.jsonl"

    def je_iteration(zeile) -> None:
        _fortschritt(zeile)
        with speicher.open("a", encoding="utf-8") as f:
            f.write(
                json.dumps({"iteration": zeile.iteration, "spitze_gb": spitzenspeicher_gb()}) + "\n"
            )

    print(
        f"verfahren=mehrgitter (nur in diesem Prozess), GROBSTE_NDOF={mg.GROBSTE_NDOF}, "
        f"TSCHEBYSCHOW_GRAD={mg.TSCHEBYSCHOW_GRAD}, MEHRGITTER_DECKEL={mg.MEHRGITTER_DECKEL}, "
        f"LANCZOS_SCHRITTE={mg.LANCZOS_SCHRITTE}, LAMBDA_ZUSCHLAG={mg.LAMBDA_ZUSCHLAG}",
        flush=True,
    )

    beginn = time.perf_counter()
    rueckgabe = projekt_modul.rechne_projekt(
        args.konfiguration,
        args.ausgabe,
        iterationen=args.iterationen,
        melde=functools.partial(print, flush=True),
        je_iteration=je_iteration,
    )
    print(
        f"Gesamtzeit {time.perf_counter() - beginn:.1f} s, Rueckgabe {rueckgabe}, "
        f"Spitze Arbeitssatz {spitzenspeicher_gb():.2f} GB",
        flush=True,
    )
    return rueckgabe


if __name__ == "__main__":
    raise SystemExit(main())
