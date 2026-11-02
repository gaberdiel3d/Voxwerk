"""Wohin der "Rest" einer Mehrgitter-Iteration geht (alles ausser Loeser).

Frage: Im vollen Mehrgitter-Lauf (02.11.2026) kostet eine Iteration ausser
Aufbau und Loesen rund 17 s, und der Rest wuchs ueber den Lauf von 15,4 auf
18,9 s. Wohin gehen die Sekunden, und waechst der Rest mit dem Zustand des
Entwurfs oder mit etwas anderem?

**Messweise wie `spikes/iteration_profil.py`**, dessen Messpunkte, Lauf und
Tabelle hier wiederverwendet werden (Produktpfad `fuehre_lauf_aus` mit den
Argumenten von `projekt.rechne_projekt`, `perf_counter` an Methodengrenzen,
erste Iteration verworfen, ein ungestoerter Kontrolllauf). Umgestellt auf das
Mehrgitter wird nur in diesem Prozess, wie in `spikes/mehrgitter_lauf.py`.

Zusaetzliche Messpunkte (aendern die Rechnung nicht):

* Mehrgitter: Aufbau gesamt, darin `baue_hierarchie`, Galerkin, Lanczos;
  Loesen nach Phase (Zustand, Adjungierte) mit CG-Schritten;
  `FEOperator.faktorisieren`.
* Ueberhangfilter: `_brueckenvorrat`, `_normierter_anteil` (Aufrufe zaehlen
  die Brueckenkandidaten, die rueckwaerts nicht uebersprungen werden).
* Je Iteration: Zeit der Python-Speicherbereinigung (`gc.callbacks`),
  Seitenfehler, Arbeitssatz, freier physischer Speicher, Anteil der
  gedruckten Dichte ueber 0,5 und im Grau (0,05 bis 0,95).

Danach (Modus `ueberhang`, im selben Prozess, am letzten Entwurf des Laufs):
Ueberhangfilter vorwaerts und rueckwaerts (drei Adjungierte wie im Lauf)
einzeln, mehrfach, mit und ohne Wegschneiden subnormaler Zahlen
(`_controlfp`, DAZ/FTZ) und mit dem Anteil subnormaler Ergebnisse von
`_hoch`. Das prueft, ob der Brueckenweg mit schaerferem Entwurf in langsame
Gleitkomma-Pfade laeuft.

Aufruf (PowerShell, aus dem Projektordner):
    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\rest_profil.py --konfig <konfig.yaml> --checkpoint <checkpoint.npz> `
        --ausgabe <ordner> --name spaet [--iterationen 7]
"""

from __future__ import annotations

import argparse
import ctypes
import gc
import json
import sys
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import iteration_profil as ip  # noqa: E402
from mehrgitter_lauf import _mit_mehrgitter, spitzenspeicher_gb  # noqa: E402

# Je Zuruecksetzen eine Momentaufnahme; Differenzen ergeben die Iteration.
AUFNAHMEN: list[dict[str, float]] = []
GC = {"s": 0.0, "laeufe": 0, "beginn": 0.0, "gen2": 0}
DICHTE: list[dict[str, float]] = []
LETZTER: dict[str, Any] = {}


class _Zaehler(ctypes.Structure):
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


class _Speicherstatus(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _prozesszaehler() -> dict[str, float]:
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    z = _Zaehler()
    z.cb = ctypes.sizeof(z)
    k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(z), z.cb)
    s = _Speicherstatus()
    s.dwLength = ctypes.sizeof(s)
    k32.GlobalMemoryStatusEx(ctypes.byref(s))
    return {
        "zeit": time.perf_counter(),
        "seitenfehler": float(z.PageFaultCount),
        "arbeitssatz_gb": z.WorkingSetSize / 1024**3,
        "privat_gb": z.PagefileUsage / 1024**3,
        "frei_gb": s.ullAvailPhys / 1024**3,
        "gc_s": GC["s"],
        "gc_laeufe": float(GC["laeufe"]),
        "gc_gen2": float(GC["gen2"]),
    }


def _gc_rueckruf(phase: str, info: dict[str, int]) -> None:
    if phase == "start":
        GC["beginn"] = time.perf_counter()
    else:
        GC["s"] += time.perf_counter() - GC["beginn"]
        GC["laeufe"] += 1
        GC["gen2"] += int(info.get("generation", 0) == 2)


def _messpunkte_mehrgitter() -> None:
    """Die Messpunkte von `iteration_profil` plus Mehrgitter und Ueberhang-Einzelheiten."""
    import strukturoptimierer.fem.mehrgitter as mg
    from strukturoptimierer.design.stufen import Entwurfskette
    from strukturoptimierer.fem.operator import FEOperator
    from strukturoptimierer.manufacturing.ueberhang import Ueberhangfilter

    ip_setzen()

    def phase(vorne: str):
        return lambda: f"{vorne} {ip.PHASE['name']}"

    def krylov_merken(args: tuple, _dauer: float) -> None:
        ip.KRYLOV[ip.PHASE["name"]].append(int(args[0].iterationen or 0))

    ip._umhuellen(mg.MehrgitterLoeser, "__init__", "MG Aufbau")
    ip._umhuellen(mg.MehrgitterLoeser, "solve", phase("Loesen"), danach=krylov_merken)
    ip._umhuellen(mg, "baue_hierarchie", "MG baue_hierarchie")
    ip._umhuellen(mg, "galerkin_grobmatrizen", "MG Galerkin")
    ip._umhuellen(mg, "lambda_max", "MG Lanczos")
    ip._umhuellen(FEOperator, "faktorisieren", "FE faktorisieren")
    ip._umhuellen(Ueberhangfilter, "_brueckenvorrat", "Ueberhang Vorrat")
    ip._umhuellen(Ueberhangfilter, "_normierter_anteil", "Ueberhang normierter Anteil")

    # Ergebnis der Kette: wie scharf der Entwurf ist, und der letzte Stand fuer
    # den Modus `ueberhang`.
    echt_vor = Entwurfskette.__dict__["forward"]
    echt_ue = Ueberhangfilter.__dict__["forward"]

    def kette_vor(self, x, *a, **kw):
        aus = echt_vor(self, x, *a, **kw)
        d = np.asarray(aus)
        DICHTE.append(
            {
                "ueber_05": float(np.mean(d > 0.5)),
                "grau": float(np.mean((d > 0.05) & (d < 0.95))),
            }
        )
        return aus

    def ue_vor(self, x, *a, **kw):
        LETZTER["filter"] = self
        LETZTER["x"] = np.array(x, copy=True)
        return echt_ue(self, x, *a, **kw)

    ip.UMHUELLT.append((Entwurfskette, "forward", echt_vor))
    Entwurfskette.forward = kette_vor  # type: ignore[method-assign]
    ip.UMHUELLT.append((Ueberhangfilter, "forward", echt_ue))
    Ueberhangfilter.forward = ue_vor  # type: ignore[method-assign]


ip_setzen = ip.messpunkte_setzen
ip_zuruecksetzen = ip._zuruecksetzen


def _zuruecksetzen() -> None:
    AUFNAHMEN.append(_prozesszaehler())
    ip_zuruecksetzen()


# Die Posten von `iteration_profil` mit Mehrgitter statt AMG.
POSTEN_MG = [
    (
        ("Mehrgitter-Aufbau (Hierarchie)", lambda z, s: ip._z(z, "MG Aufbau"), 0)
        if name.startswith("AMG-Aufbau")
        else (name, rechne, tiefe)
    )
    for name, rechne, tiefe in ip.POSTEN
    if not name.startswith("davon Krylov")
]


def _ergaenzung(gemessen: dict[str, Any]) -> list[dict[str, float]]:
    """Je Iteration die Zusatzgroessen aus Aufnahmen und Dichte."""
    zeilen = gemessen["zeilen"]
    aufnahmen = gemessen["aufnahmen"]
    dichte = gemessen["dichte"]
    aus = []
    for i, _ in enumerate(zeilen):
        a, b = aufnahmen[i], aufnahmen[i + 1]
        aus.append(
            {
                "gc_s": b["gc_s"] - a["gc_s"],
                "gc_laeufe": b["gc_laeufe"] - a["gc_laeufe"],
                "gc_gen2": b["gc_gen2"] - a["gc_gen2"],
                "seitenfehler": b["seitenfehler"] - a["seitenfehler"],
                "arbeitssatz_gb": b["arbeitssatz_gb"],
                "privat_gb": b["privat_gb"],
                "frei_gb": b["frei_gb"],
                **(dichte[i] if i < len(dichte) else {}),
            }
        )
    return aus


def tabelle_mg(gemessen: dict[str, Any], ungestoert: dict[str, Any] | None) -> str:
    alt = ip.POSTEN
    ip.POSTEN = POSTEN_MG
    try:
        text = ip.tabelle(gemessen, ungestoert)
    finally:
        ip.POSTEN = alt
    zeilen = gemessen["zeilen"][1:]
    rest = np.array(
        [
            z["sekunden"] - ip._z(z["zeiten"], "MG Aufbau", "Loesen Zustand", "Loesen Adjungierte")
            for z in zeilen
        ]
    )
    extra = _ergaenzung(gemessen)[1:]
    zusatz = [
        f"  Rest wie im Arbeitsstand (Iteration - Aufbau - Loesen): {rest.mean():.2f} s "
        f"(min {rest.min():.2f}, max {rest.max():.2f})",
        "  Aufbau-Einzelheiten je It.: "
        + ", ".join(
            f"{k} {np.mean([ip._z(z['zeiten'], k) for z in zeilen]):.2f} s"
            for k in ("MG baue_hierarchie", "MG Galerkin", "MG Lanczos", "FE faktorisieren")
        ),
        "  Ueberhang je It.: "
        + ", ".join(
            f"{k} {np.mean([ip._z(z['zeiten'], k) for z in zeilen]):.2f} s, "
            f"{np.mean([z['aufrufe'].get(k, 0) for z in zeilen]):.0f} Aufrufe"
            for k in ("Ueberhang Vorrat", "Ueberhang normierter Anteil")
        ),
    ]
    if extra:
        for schluessel in (
            "gc_s",
            "gc_laeufe",
            "gc_gen2",
            "seitenfehler",
            "arbeitssatz_gb",
            "frei_gb",
            "ueber_05",
            "grau",
        ):
            w = [e.get(schluessel, float("nan")) for e in extra]
            zusatz.append(f"  {schluessel}: Mittel {np.mean(w):.4g} {[round(v, 4) for v in w]}")
    return text + "\n" + "\n".join(zusatz)


def _controlfp(neu: int | None) -> int:
    u = ctypes.CDLL("ucrtbase")
    u._controlfp.restype = ctypes.c_uint
    u._controlfp.argtypes = [ctypes.c_uint, ctypes.c_uint]
    if neu is None:
        return int(u._controlfp(0, 0))
    return int(u._controlfp(neu, 0x03000000))


def ueberhang_einzeln(wiederholungen: int) -> dict[str, Any]:
    """Der Filter des letzten Entwurfs allein: vorwaerts, rueckwaerts, mit/ohne FTZ."""
    import strukturoptimierer.manufacturing.ueberhang as ue

    filt = LETZTER["filter"]
    x = LETZTER["x"]
    rng = np.random.default_rng(20261102)
    gs = [rng.standard_normal(filt.n_aktiv) for _ in range(3)]
    alt = _controlfp(None)
    ergebnis: dict[str, Any] = {"wiederholungen": wiederholungen}
    try:
        for modus, wert in (("normal", alt & 0x03000000), ("ftz", 0x01000000)) * 2:
            _controlfp(wert)
            for _ in range(wiederholungen):
                filt._gemerkt = None
                b = time.perf_counter()
                filt.forward(x)
                v = time.perf_counter() - b
                b = time.perf_counter()
                filt.backward_many(x, gs)
                r = time.perf_counter() - b
                ergebnis.setdefault(modus, []).append({"vorwaerts_s": v, "rueckwaerts_s": r})
    finally:
        _controlfp(alt & 0x03000000)

    # Subnormale Ergebnisse von `_hoch` und Kandidaten, die rueckwaerts
    # rechnen, in einem eigenen Durchgang (Zaehlen kostet Zeit).
    echt_hoch = ue._hoch
    zaehler = {"aufrufe": 0, "werte": 0, "subnormal": 0, "null": 0}
    klein = np.finfo(np.float64).tiny

    def hoch(basis, exponent):
        aus = echt_hoch(basis, exponent)
        a = np.abs(aus)
        zaehler["aufrufe"] += 1
        zaehler["werte"] += a.size
        zaehler["subnormal"] += int(np.count_nonzero((a > 0.0) & (a < klein)))
        zaehler["null"] += int(np.count_nonzero(a == 0.0))
        return aus

    ue._hoch = hoch
    try:
        filt._gemerkt = None
        filt.forward(x)
        filt.backward_many(x, gs)
    finally:
        ue._hoch = echt_hoch
    ergebnis["hoch"] = zaehler
    return ergebnis


def main() -> int:
    import strukturoptimierer.optimize.lauf as lauf_modul

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--konfig", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--ausgabe", type=Path, required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--iterationen", type=int, default=7)
    parser.add_argument("--wiederholungen-filter", type=int, default=3)
    args = parser.parse_args()
    if args.iterationen < 2:
        raise ValueError("Es braucht mindestens zwei Iterationen -- die erste wird verworfen.")
    for pfad in (args.konfig, args.checkpoint):
        if not pfad.is_file():
            raise FileNotFoundError(f"Die Datei '{pfad}' gibt es nicht.")
    args.ausgabe.mkdir(parents=True, exist_ok=True)

    lauf_modul.fuehre_lauf_aus = _mit_mehrgitter(lauf_modul.fuehre_lauf_aus)
    ip.messpunkte_setzen = _messpunkte_mehrgitter
    ip._zuruecksetzen = _zuruecksetzen
    gc.callbacks.append(_gc_rueckruf)

    from strukturoptimierer.optimize.schleife import lies_checkpoint

    beginn = time.perf_counter()
    aufgabe, kennung = ip.baue(args.konfig)
    # Die Checkpoints aus `mg_prototyp zustaende` tragen die Kennung
    # {"spike": ...}; `passt_zu` vergleicht nur gemeinsame Angaben. Die Form
    # von x prueft die Schleife selbst.
    stand = lies_checkpoint(args.checkpoint)
    if stand.x.shape != (aufgabe.zonen.n_aktiv,):
        raise ValueError("Der Checkpoint passt nicht zur Aufgabe (Zahl der Variablen).")
    print(
        f"Aufgabe gebaut in {time.perf_counter() - beginn:.1f} s; Checkpoint Iteration "
        f"{stand.iteration}, Kennung {stand.kennung}",
        flush=True,
    )

    rohdaten: dict[str, Any] = {
        "name": args.name,
        "checkpoint": str(args.checkpoint),
        "iteration": stand.iteration,
    }
    datei = args.ausgabe / f"rohdaten_{args.name}.json"
    for nummer, messen in enumerate((True, False, True)):
        art = f"gemessen{nummer}" if messen else "ungestoert"
        print(f"\n{args.name}, {art}:", flush=True)
        AUFNAHMEN.clear()
        DICHTE.clear()
        lauf = ip.ein_lauf(
            aufgabe,
            kennung,
            args.checkpoint,
            args.iterationen,
            messen,
            args.ausgabe / f"verlauf_{args.name}_{art}.jsonl",
        )
        lauf["aufnahmen"] = list(AUFNAHMEN)
        lauf["dichte"] = list(DICHTE)
        lauf["ergaenzung"] = _ergaenzung(lauf) if len(AUFNAHMEN) > len(lauf["zeilen"]) else []
        rohdaten[art] = lauf
        datei.write_text(json.dumps(rohdaten, indent=1), encoding="utf-8")
    for art in ("gemessen0", "gemessen2"):
        print(f"\n{args.name}, {art}:", flush=True)
        print(tabelle_mg(rohdaten[art], rohdaten["ungestoert"]), flush=True)

    print("\nUeberhangfilter allein am letzten Entwurf:", flush=True)
    einzeln = ueberhang_einzeln(args.wiederholungen_filter)
    rohdaten["ueberhang_einzeln"] = einzeln
    for modus in ("normal", "ftz"):
        v = [e["vorwaerts_s"] for e in einzeln[modus]]
        r = [e["rueckwaerts_s"] for e in einzeln[modus]]
        print(
            f"  {modus}: vorwaerts {np.mean(v):.2f} s (min {min(v):.2f}, max {max(v):.2f}), "
            f"rueckwaerts {np.mean(r):.2f} s (min {min(r):.2f}, max {max(r):.2f}), n = {len(v)}",
            flush=True,
        )
    print(f"  _hoch: {einzeln['hoch']}", flush=True)
    rohdaten["spitze_gb"] = spitzenspeicher_gb()
    datei.write_text(json.dumps(rohdaten, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
