"""Wohin die Sekunden einer echten 1-mm-Optimierungsiteration gehen.

Gemessen wird der **Produktpfad**: `fuehre_lauf_aus` mit denselben Argumenten
wie `projekt.rechne_projekt` (Festigkeitsbedingung, Warmstart, Suchtoleranz,
Hierarchie so, wie das Produkt sie einstellt). Zwei Zustaende:

* **a -- Anlauf.** Ab Iteration 0, p = 1, beta = 1, kalter Start.
* **b -- spaete Phase.** Fortgesetzt aus dem Checkpoint eines fertigen Laufs,
  genau wie `fortsetze` es tut (x, Bezug, MMA-Zustand, Normierungen,
  Warmstartvektoren). Bei Iteration 150 sind p = 3 und beta = 16.

**Messmethode.** Zeitmessung mit `time.perf_counter` an den Grenzen der
Bausteine, durch Umhuellen der Methoden auf Klassen- bzw. Modulebene. Kein
cProfile: Der hat Aufwand je Python-Aufruf, und die Kette ruft viele kleine
NumPy-Funktionen je Schicht -- das verschiebt die Anteile. Die Umhuellung hier
trifft nur einige hundert Aufrufe je Iteration. Ob sie dennoch stoert, zeigt
der Vergleich mit einem **ungestoerten** Lauf derselben Iterationen, in dem
gar nichts umhuellt ist (die Rechnung ist deterministisch, beide Laeufe
rechnen dieselben Entwuerfe).

Jede Iteration ist eine Zeile `Protokollzeile.sekunden` der Schleife; die
erste jedes Laufs wird verworfen (Aufwaermen, kalter Start).

Aufruf (PowerShell):
    & C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe -u `
        spikes\\iteration_profil.py --konfig <konfig.yaml> --checkpoint <checkpoint.npz> `
        --ausgabe <ordner> [--zustand a|b|beide] [--iterationen 7]
"""

from __future__ import annotations

import argparse
import gc
import json
import time
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

# Je Iteration: Sekunden und Aufrufe je Messpunkt, Krylov-Iterationen je Phase.
ZEITEN: dict[str, float] = defaultdict(float)
AUFRUFE: dict[str, int] = defaultdict(int)
KRYLOV: dict[str, list[int]] = defaultdict(list)
# Je Loesung des Mehrgitters: (Phase, Anfangsresiduum ||b - A x0|| / ||b||, Toleranz).
# Das Anfangsresiduum sagt, wie gut der Warmstart passt (kalt: 1,0).
ANFANG: list[tuple[str, float, float]] = []
# Ob gerade die Festigkeitsbedingung rechnet -- dann ist eine Loesung die
# Adjungierte und keine Zustandsloesung.
PHASE = {"name": "Zustand"}
# Was umhuellt wurde, mit dem urspruenglichen Eintrag, zum Zuruecklegen.
UMHUELLT: list[tuple[Any, str, Any]] = []


def _buche(schluessel: str, dauer: float) -> None:
    ZEITEN[schluessel] += dauer
    AUFRUFE[schluessel] += 1


def _umhuellen(
    besitzer: Any,
    name: str,
    schluessel: str | Callable[[], str],
    *,
    statisch: bool = False,
    danach: Callable[[tuple, float], None] | None = None,
) -> None:
    """Umhuellt `besitzer.name` mit einer Zeitmessung.

    `schluessel` darf eine Funktion sein, dann entscheidet die Phase beim
    Aufruf, wohin gebucht wird (Zustand oder Adjungierte).

    **Nur der aeusserste Aufruf zaehlt.** pyamg ruft `MultilevelSolver.solve`
    als Vorkonditionierer in jeder CG-Iteration erneut auf; ohne die Sperre
    waere jede V-Zyklus-Zeit doppelt gebucht (im ersten Probelauf lag
    "Krylov" dadurch bei 190 % von "Loesen").
    """
    roh = besitzer.__dict__[name] if isinstance(besitzer, type) else getattr(besitzer, name)
    original = roh.__func__ if statisch else roh
    tiefe = {"n": 0}

    def gemessen(*args, **kwargs):
        if tiefe["n"]:
            return original(*args, **kwargs)
        ziel = schluessel() if callable(schluessel) else schluessel
        tiefe["n"] += 1
        beginn = time.perf_counter()
        try:
            return original(*args, **kwargs)
        finally:
            dauer = time.perf_counter() - beginn
            tiefe["n"] -= 1
            _buche(ziel, dauer)
            if danach is not None:
                danach(args, dauer)

    UMHUELLT.append((besitzer, name, roh))
    setattr(besitzer, name, staticmethod(gemessen) if statisch else gemessen)


def _in_phase(besitzer: Any, name: str, phase: str, schluessel: str) -> None:
    """Umhuellt und setzt waehrend des Aufrufs die Phase."""
    roh = besitzer.__dict__[name]

    def gemessen(*args, **kwargs):
        vorher = PHASE["name"]
        PHASE["name"] = phase
        beginn = time.perf_counter()
        try:
            return roh(*args, **kwargs)
        finally:
            _buche(schluessel, time.perf_counter() - beginn)
            PHASE["name"] = vorher

    UMHUELLT.append((besitzer, name, roh))
    setattr(besitzer, name, gemessen)


def messpunkte_setzen() -> None:
    """Alle Messpunkte. Keiner aendert, was gerechnet wird."""
    import importlib

    from pyamg.multilevel import MultilevelSolver

    from strukturoptimierer.design.stufen import (
        Dichtefilter,
        Entwurfskette,
        HeavisideProjektion,
        Zonenmaske,
    )
    from strukturoptimierer.fem import loeser as loeser_modul
    from strukturoptimierer.fem.operator import FEOperator
    from strukturoptimierer.manufacturing.ueberhang import Ueberhangfilter
    from strukturoptimierer.optimize import funktionale as funktionale_modul
    from strukturoptimierer.optimize import schleife as schleife_modul
    from strukturoptimierer.optimize.optimierer import MmaOptimierer
    from strukturoptimierer.pymoto_laden import lade
    from strukturoptimierer.strength import sensitivitaet as sensitivitaet_modul
    from strukturoptimierer.strength.bedingung import Festigkeitsbedingung

    # pyMOTO nur ueber `lade()` -- es greift sich sonst ein Fenstersystem.
    lade()
    MMA = importlib.import_module("pymoto.common.mma").MMA  # noqa: N806

    def phase(vorne: str) -> Callable[[], str]:
        return lambda: f"{vorne} {PHASE['name']}"

    def krylov_merken(args: tuple, _dauer: float) -> None:
        KRYLOV[PHASE["name"]].append(int(args[0].iterationen or 0))

    # Auswertung und Schleife
    _umhuellen(funktionale_modul.Funktionale, "auswerten", "auswerten")
    _umhuellen(schleife_modul, "nebenbedingungen", "nebenbedingungen")
    _umhuellen(MmaOptimierer, "schritt", "MMA schritt")
    _umhuellen(MMA, "mmasub", "MMA mmasub")
    _umhuellen(MMA, "subsolv", "MMA subsolv", statisch=True)

    # Kette vorwaerts und rueckwaerts, je Stufe
    _umhuellen(Entwurfskette, "forward", "Kette vorwaerts")
    _umhuellen(Entwurfskette, "backward_many", "Kette rueckwaerts")
    for klasse, kurz in (
        (Dichtefilter, "Dichtefilter"),
        (HeavisideProjektion, "Projektion"),
        (Ueberhangfilter, "Ueberhang"),
        (Zonenmaske, "Zonenmaske"),
    ):
        _umhuellen(klasse, "forward", f"{kurz} vorwaerts")
        if "backward_many" in klasse.__dict__:
            _umhuellen(klasse, "backward_many", f"{kurz} rueckwaerts")
        else:
            # Die Vorgabe aus `Entwurfsstufe` ruft `backward` je Vektor.
            _umhuellen(klasse, "backward", f"{kurz} rueckwaerts")
    _umhuellen(Ueberhangfilter, "_durchlauf", "Ueberhang Durchlauf")
    _umhuellen(Ueberhangfilter, "_bruecke", "Ueberhang Bruecken vorwaerts")
    _umhuellen(Ueberhangfilter, "_bruecken_rueckwaerts", "Ueberhang Bruecken rueckwaerts")

    # FE
    _umhuellen(funktionale_modul, "simp_skalierung", "FE simp_skalierung")
    _umhuellen(FEOperator, "zusammenbauen", "FE zusammenbauen")
    _umhuellen(loeser_modul.AmgLoeser, "__init__", "AMG Aufbau")
    _umhuellen(loeser_modul.AmgLoeser, "solve", phase("Loesen"), danach=krylov_merken)
    _umhuellen(MultilevelSolver, "solve", phase("Krylov"))
    # Das Produkt rechnet mit dem eigenen Mehrgitter (`fem/mehrgitter.py`), nicht
    # mit `AmgLoeser`: ohne diese Zeilen stehen Loesen und Krylov auf 0 und die
    # Loeserzeit verschwindet im "Rest" (Fehler der Messung vom 07.11.2026).
    from strukturoptimierer.fem import mehrgitter as mehrgitter_modul

    _umhuellen(mehrgitter_modul.MehrgitterLoeser, "__init__", "AMG Aufbau")
    pcg_roh = mehrgitter_modul.pcg

    def pcg_mit_anfang(a, b, m, x0, toleranz, maxit):  # noqa: ANN001, ANN202
        norm_b = float(np.linalg.norm(b))
        r0 = 1.0 if x0 is None else float(np.linalg.norm(b - a @ x0)) / norm_b
        ANFANG.append((PHASE["name"], r0, float(toleranz)))
        return pcg_roh(a, b, m, x0, toleranz, maxit)

    UMHUELLT.append((mehrgitter_modul, "pcg", pcg_roh))
    mehrgitter_modul.pcg = pcg_mit_anfang
    _umhuellen(mehrgitter_modul.MehrgitterLoeser, "solve", phase("Loesen"), danach=krylov_merken)
    _umhuellen(funktionale_modul, "nachgiebigkeit_aus_loesungen", "Nachgiebigkeit+Ableitung")
    _umhuellen(FEOperator, "elementenergie", phase("Elementenergie"))

    # Festigkeitsbedingung
    _in_phase(funktionale_modul.Funktionale, "_festigkeit", "Adjungierte", "Festigkeit gesamt")
    _umhuellen(sensitivitaet_modul, "elementspannungen", "Festigkeit Spannungen")
    _umhuellen(Festigkeitsbedingung, "auswerten", "Festigkeit Bedingung auswerten")


def messpunkte_entfernen() -> None:
    while UMHUELLT:
        besitzer, name, roh = UMHUELLT.pop()
        setattr(besitzer, name, roh)


def _zuruecksetzen() -> None:
    ZEITEN.clear()
    AUFRUFE.clear()
    KRYLOV.clear()
    ANFANG.clear()
    PHASE["name"] = "Zustand"


def baue(konfig: Path):
    """Aufgabe und Kennung wie in `projekt.rechne_projekt`."""
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.projekt import _kennung, _lies

    konfiguration = _lies(konfig)
    aufbau = baue_aufgabe(konfiguration, bettflaeche=None)
    return aufbau.aufgabe, _kennung(konfig, aufbau, konfiguration)


def ein_lauf(
    aufgabe,
    kennung: dict[str, str],
    checkpoint: Path | None,
    iterationen: int,
    messen: bool,
    protokoll: Path,
) -> dict[str, Any]:
    """Ein kurzer Lauf ueber den Produktpfad, mit oder ohne Messpunkte."""
    from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
    from strukturoptimierer.optimize.schleife import Konstanten, lies_checkpoint

    if checkpoint is None:
        ab, fortsetzung = 0, None
    else:
        fortsetzung = lies_checkpoint(checkpoint)
        abweichungen = fortsetzung.passt_zu(kennung)
        if abweichungen:
            raise ValueError(
                "Der Checkpoint gehört nicht zu dieser Aufgabe: " + "; ".join(abweichungen)
            )
        if fortsetzung.warmstart is None or fortsetzung.normierungen is None:
            raise ValueError(
                "Der Checkpoint trägt keine Warmstartvektoren oder Normierungen -- die "
                "Fortsetzung wäre nicht der Produktpfad."
            )
        ab = fortsetzung.iteration
    konstanten = Konstanten(max_iterationen=ab + iterationen)

    zeilen: list[dict[str, Any]] = []

    def rueckmeldung(zeile) -> None:
        zeilen.append(
            {
                "iteration": zeile.iteration,
                "sekunden": zeile.sekunden,
                "strafexponent": zeile.strafexponent,
                "beta": zeile.beta,
                "nachgiebigkeit": zeile.nachgiebigkeit,
                "zeiten": dict(ZEITEN),
                "aufrufe": dict(AUFRUFE),
                "krylov": {k: list(v) for k, v in KRYLOV.items()},
            }
        )
        print(
            f"    Iteration {zeile.iteration}: {zeile.sekunden:.2f} s, p = "
            f"{zeile.strafexponent}, beta = {zeile.beta}, c = {zeile.nachgiebigkeit:.4f}, "
            f"Krylov {dict(KRYLOV)}, Anfangsresiduum "
            + ", ".join(
                f"{ph.split()[0] if ph else '?'} {r0:.1e} (tol {t:.0e})" for ph, r0, t in ANFANG
            ),
            flush=True,
        )
        _zuruecksetzen()

    if messen:
        messpunkte_setzen()
    _zuruecksetzen()
    beginn = time.perf_counter()
    try:
        # Dieselben Argumente wie `projekt.rechne_projekt._laufe` mit Bedingung;
        # `suche_grob`, `warmstart` und `hierarchie_halten` stehen auf den
        # Voreinstellungen von `fuehre_lauf_aus`, wie dort.
        lauf = fuehre_lauf_aus(
            aufgabe,
            konstanten=konstanten,
            protokoll_datei=protokoll,
            checkpoint_datei=None,
            kennung=kennung,
            rueckmeldung=rueckmeldung,
            start=None if fortsetzung is None else fortsetzung.x,
            erste_iteration=ab,
            bezug=None if fortsetzung is None else fortsetzung.bezug,
            optimiererzustand=None if fortsetzung is None else fortsetzung.zustand,
            warmstartvektoren=None if fortsetzung is None else fortsetzung.warmstart,
            normierungen=None if fortsetzung is None else fortsetzung.normierungen,
            mit_festigkeit=True,
        )
    finally:
        gesamt = time.perf_counter() - beginn
        if messen:
            messpunkte_entfernen()
    ergebnis = {
        "messen": messen,
        "gesamt_s": gesamt,
        "aufbau_und_schluss_s": gesamt - sum(z["sekunden"] for z in zeilen),
        "zeilen": zeilen,
        "nachgiebigkeit_ende": lauf.ergebnis.nachgiebigkeit,
    }
    del lauf
    gc.collect()
    return ergebnis


# Die Tabelle: (Name, Messpunkt oder Rechenvorschrift, Einrueckung). Die Posten
# der Einrueckung 0 schliessen einander aus und ergeben zusammen die Iteration.
def _z(z: dict[str, float], *namen: str) -> float:
    return sum(z.get(n, 0.0) for n in namen)


POSTEN: list[tuple[str, Callable[[dict[str, float], float], float], int]] = [
    ("Kette vorwaerts", lambda z, s: _z(z, "Kette vorwaerts"), 0),
    ("Dichtefilter", lambda z, s: _z(z, "Dichtefilter vorwaerts"), 1),
    ("Projektion", lambda z, s: _z(z, "Projektion vorwaerts"), 1),
    ("Ueberhang (gesamt)", lambda z, s: _z(z, "Ueberhang vorwaerts"), 1),
    ("davon Bruecken", lambda z, s: _z(z, "Ueberhang Bruecken vorwaerts"), 2),
    ("Zonenmaske", lambda z, s: _z(z, "Zonenmaske vorwaerts"), 1),
    (
        "FE-Aufbau (SIMP + Assemblierung)",
        lambda z, s: _z(z, "FE simp_skalierung", "FE zusammenbauen"),
        0,
    ),
    ("AMG-Aufbau (Hierarchie)", lambda z, s: _z(z, "AMG Aufbau"), 0),
    ("Loesen Zustand", lambda z, s: _z(z, "Loesen Zustand"), 0),
    ("davon Krylov (pyamg CG)", lambda z, s: _z(z, "Krylov Zustand"), 1),
    ("Nachgiebigkeit + Ableitung", lambda z, s: _z(z, "Nachgiebigkeit+Ableitung"), 0),
    (
        "Festigkeit ohne Loesen",
        lambda z, s: _z(z, "Festigkeit gesamt") - _z(z, "Loesen Adjungierte"),
        0,
    ),
    ("Spannungen (vorwaerts)", lambda z, s: _z(z, "Festigkeit Spannungen"), 1),
    ("Bedingung auswerten", lambda z, s: _z(z, "Festigkeit Bedingung auswerten"), 1),
    ("Kreuzenergie (rueckwaerts)", lambda z, s: _z(z, "Elementenergie Adjungierte"), 1),
    (
        "Rest (dG/du aufsammeln, einsum)",
        lambda z, s: (
            _z(z, "Festigkeit gesamt")
            - _z(
                z,
                "Loesen Adjungierte",
                "Festigkeit Spannungen",
                "Festigkeit Bedingung auswerten",
                "Elementenergie Adjungierte",
            )
        ),
        1,
    ),
    ("Loesen Adjungierte", lambda z, s: _z(z, "Loesen Adjungierte"), 0),
    ("davon Krylov (pyamg CG)", lambda z, s: _z(z, "Krylov Adjungierte"), 1),
    ("Kette rueckwaerts", lambda z, s: _z(z, "Kette rueckwaerts"), 0),
    ("Zonenmaske", lambda z, s: _z(z, "Zonenmaske rueckwaerts"), 1),
    ("Ueberhang (gesamt)", lambda z, s: _z(z, "Ueberhang rueckwaerts"), 1),
    ("davon Bruecken", lambda z, s: _z(z, "Ueberhang Bruecken rueckwaerts"), 2),
    ("Projektion", lambda z, s: _z(z, "Projektion rueckwaerts"), 1),
    ("Dichtefilter", lambda z, s: _z(z, "Dichtefilter rueckwaerts"), 1),
    (
        "Rest der Auswertung (Grauanteil, Kopien)",
        lambda z, s: (
            _z(z, "auswerten")
            - _z(
                z,
                "Kette vorwaerts",
                "Kette rueckwaerts",
                "FE simp_skalierung",
                "FE zusammenbauen",
                "AMG Aufbau",
                "Loesen Zustand",
                "Nachgiebigkeit+Ableitung",
                "Festigkeit gesamt",
            )
        ),
        0,
    ),
    ("Nebenbedingungen (vstack)", lambda z, s: _z(z, "nebenbedingungen"), 0),
    ("MMA gesamt", lambda z, s: _z(z, "MMA schritt"), 0),
    ("davon mmasub", lambda z, s: _z(z, "MMA mmasub"), 1),
    ("davon subsolv (Teilproblem)", lambda z, s: _z(z, "MMA subsolv"), 2),
    (
        "Rest der Schleife",
        lambda z, s: s - _z(z, "auswerten", "nebenbedingungen", "MMA schritt"),
        0,
    ),
]


def tabelle(gemessen: dict[str, Any], ungestoert: dict[str, Any] | None) -> str:
    zeilen = gemessen["zeilen"][1:]
    if not zeilen:
        return "  (zu wenige Iterationen)"
    sek = np.array([z["sekunden"] for z in zeilen])
    mittel = float(sek.mean())
    aus = [f"  {'Posten':48s} {'s/It.':>8s} {'Anteil':>7s}"]
    summe = 0.0
    for name, rechne, tiefe in POSTEN:
        werte = np.array([rechne(z["zeiten"], z["sekunden"]) for z in zeilen])
        wert = float(werte.mean())
        if tiefe == 0 and not name.startswith("Rest"):
            summe += wert
        aus.append(f"  {'  ' * tiefe + name:48s} {wert:8.2f} {100 * wert / mittel:6.1f}%")
    aus.append(
        f"  {'Summe direkt gemessener Posten (ohne Reste)':48s} {summe:8.2f} "
        f"{100 * summe / mittel:6.1f}%"
    )
    aus.append(
        f"  {'Iteration gemessen (Mittel ohne erste)':48s} {mittel:8.2f}   "
        f"(min {sek.min():.2f}, max {sek.max():.2f}, n = {sek.size})"
    )
    if ungestoert is not None and len(ungestoert["zeilen"]) > 1:
        u = np.array([z["sekunden"] for z in ungestoert["zeilen"][1:]])
        aus.append(
            f"  {'Iteration ungestoert (Mittel ohne erste)':48s} {u.mean():8.2f}   "
            f"(min {u.min():.2f}, max {u.max():.2f}, n = {u.size}; "
            f"Messung {100 * (mittel / u.mean() - 1.0):+.1f} %)"
        )
    kz = [k for z in zeilen for k in z["krylov"].get("Zustand", [])]
    ka = [k for z in zeilen for k in z["krylov"].get("Adjungierte", [])]
    if kz:
        aus.append(f"  Krylov-Iterationen je Loesung: Zustand {np.mean(kz):.1f} {kz}")
    if ka:
        aus.append(f"  Krylov-Iterationen je Loesung: Adjungierte {np.mean(ka):.1f} {ka}")
    sub = [z["aufrufe"].get("MMA subsolv", 0) for z in zeilen]
    mma = np.array([_z(z["zeiten"], "MMA schritt") for z in zeilen])
    aus.append(
        f"  MMA je Aufruf: {mma.mean():.3f} s (min {mma.min():.3f}, max {mma.max():.3f}), "
        f"subsolv-Aufrufe je Iteration {sub}"
    )
    return "\n".join(aus)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--konfig", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--ausgabe", type=Path, required=True)
    parser.add_argument("--zustand", choices=("a", "b", "beide"), default="beide")
    parser.add_argument("--iterationen", type=int, default=7)
    parser.add_argument(
        "--grad", type=int, default=None, help="TSCHEBYSCHOW_GRAD ueberschreiben (nur Messung)"
    )
    args = parser.parse_args()
    if args.grad is not None:
        from strukturoptimierer.fem import mehrgitter as _mg

        _mg.TSCHEBYSCHOW_GRAD = args.grad
        print(f"TSCHEBYSCHOW_GRAD auf {args.grad} gesetzt (nur diese Messung)", flush=True)
    if args.iterationen < 2:
        raise ValueError("Es braucht mindestens zwei Iterationen -- die erste wird verworfen.")
    if not args.konfig.is_file():
        raise FileNotFoundError(f"Die Konfiguration '{args.konfig}' gibt es nicht.")
    if args.zustand != "a" and not args.checkpoint.is_file():
        raise FileNotFoundError(f"Den Checkpoint '{args.checkpoint}' gibt es nicht.")
    args.ausgabe.mkdir(parents=True, exist_ok=True)

    beginn = time.perf_counter()
    aufgabe, kennung = baue(args.konfig)
    print(
        f"Aufgabe gebaut in {time.perf_counter() - beginn:.1f} s: {aufgabe.gitter.nel} "
        f"Elemente, {aufgabe.zonen.n_aktiv} Entwurfsvariablen, {aufgabe.gitter.ndof} "
        "Freiheitsgrade",
        flush=True,
    )

    # Reihenfolge wechselt zwischen den Zustaenden, damit "zuerst im Prozess"
    # nicht immer dieselbe Variante trifft.
    plan = []
    if args.zustand in ("a", "beide"):
        plan.append(("a", None, (False, True)))
    if args.zustand in ("b", "beide"):
        plan.append(("b", args.checkpoint, (True, False)))

    rohdaten: dict[str, Any] = {"kennung": kennung, "iterationen": args.iterationen}
    for zustand, checkpoint, reihenfolge in plan:
        for messen in reihenfolge:
            art = "gemessen" if messen else "ungestoert"
            print(f"\nZustand {zustand}, {art}:", flush=True)
            rohdaten[f"{zustand}_{art}"] = ein_lauf(
                aufgabe,
                kennung,
                checkpoint,
                args.iterationen,
                messen,
                args.ausgabe / f"verlauf_{zustand}_{art}.jsonl",
            )
            (args.ausgabe / "rohdaten.json").write_text(
                json.dumps(rohdaten, indent=1), encoding="utf-8"
            )
        print(f"\nZustand {zustand}:", flush=True)
        print(
            tabelle(rohdaten[f"{zustand}_gemessen"], rohdaten.get(f"{zustand}_ungestoert")),
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
