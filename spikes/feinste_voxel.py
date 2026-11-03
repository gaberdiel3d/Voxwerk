"""Wie fein kann die Optimierung auf diesem Rechner rechnen? (Mess-Spike, kein Produktcode)

Je Voxelkante ein **eigener Prozess** (Speicher wird sonst nicht an das
Betriebssystem zurueckgegeben). Der Elternprozess startet das Kind, fragt alle
0,5 s dessen Arbeitssatz und den freien Systemspeicher ab und beendet das Kind
selbst, wenn

* der Arbeitssatz des Kindes ueber `GRENZE_ARBEITSSATZ_GB` steigt oder
* der belegte Systemspeicher ueber `GRENZE_SYSTEM_GB` steigt (Auslagern droht).

Das Kind rechnet den **Produktpfad**: Konfiguration lesen, `voxelgroesse_mm`
ersetzen, `baue_aufgabe`, dann `fuehre_lauf_aus` mit den Argumenten von
`projekt.rechne_projekt` (Festigkeitsbedingung, Warmstart, Suchtoleranz und
Loeser auf den Voreinstellungen, also Mehrgitter oberhalb von 12.000
Freiheitsgraden). Gemessen werden die Bausteine mit den Messpunkten aus
`iteration_profil.py` plus Mehrgitter-Hüllen, je Iteration die Zeile
`Protokollzeile.sekunden`, die Rueckfaelle des Loesers und nach jeder Phase
Arbeitssatz und Spitzenarbeitssatz (psutil, `peak_wset` = PeakWorkingSetSize
von GetProcessMemoryInfo) sowie die Spitze des privaten Speichers
(`peak_pagefile`, Commit).

Aufruf (PowerShell), je Voxelkante einzeln, nichts Schweres parallel:
    & C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe -u spikes\\feinste_voxel.py `
        --konfig <konfig.yaml> --h 0.8 --ausgabe <ordner> [--iterationen 4] [--schlank] [--gc]
    & C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe spikes\\feinste_voxel.py --pruefe

`--schlank` und `--gc` wirken nur im Prozess des Spikes (siehe unten und
`docs/arbeitsstand.md`, "Feinste Voxelgröße der Optimierung").
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

GB = 1024.0**3
GRENZE_ARBEITSSATZ_GB = 21.0
GRENZE_SYSTEM_GB = 22.0
ABFRAGE_S = 0.5
# Diagnose: `--gc` ruft nach jeder Iteration `gc.collect()` (nicht im Produkt).
OPTIONEN: dict[str, bool] = {"gc": False}


# --------------------------------------------------------------------------- #
# Kind: die Rechnung
# --------------------------------------------------------------------------- #


def _speicher() -> dict[str, float]:
    import psutil

    m = psutil.Process().memory_info()
    return {
        "wset_gb": m.rss / GB,
        "peak_wset_gb": getattr(m, "peak_wset", m.rss) / GB,
        "peak_privat_gb": getattr(m, "peak_pagefile", 0) / GB,
        "seitenfehler": int(getattr(m, "num_page_faults", 0)),
    }


def _melde(art: str, **daten: Any) -> None:
    """Eine JSON-Zeile auf stdout; der Elternprozess sammelt sie."""
    zeile = {"art": art, "t": time.perf_counter(), **daten, **_speicher()}
    print("@@" + json.dumps(zeile), flush=True)


# --------------------------------------------------------------------------- #
# Variante "schlank": derselbe Zusammenbauer, nur ohne die Aufbauspitze
# --------------------------------------------------------------------------- #
#
# `pym.AssembleGeneral(..., reuse_sparsity=True)` baut sein Nichtnullmuster
# ueber Felder der Form (ndof, 192) bzw. (nel * 24, 24) in int64, von denen
# rund sieben gleichzeitig leben (bei 1 mm gemessen 14,2 GB Spitze). Die
# Variante hier rechnet **dieselben** Felder `indices`, `indptr`, `datamap`
# und `bcadd` (geprueft mit `--pruefe`, `np.array_equal`) geschlossen aus der
# Gitterstruktur, blockweise. Der Aufruf je Iteration (`__call__`) bleibt der
# von pyMOTO; nur das einmalige Muster entsteht anders. **Nur im Prozess des
# Spikes**, der Produktcode bleibt unveraendert.

BLOCK_ELEMENTE = 50_000
BLOCK_KNOTEN = 200_000


def _schlankes_muster(domain, dofconn, bc):
    """indices, indptr, datamap, bcadd wie `AssembleGeneral` (CSR, quadratisch, 3 FG je Knoten)."""
    import numpy as np

    nnx, nny, nnz_ = domain.nelx + 1, domain.nely + 1, domain.nelz + 1
    nknoten = nnx * nny * nnz_
    ndof = 3 * nknoten
    # Nachbarcodes k = (dz+1)*9 + (dy+1)*3 + (dx+1), aufsteigend = aufsteigende Knotennummer.
    d = np.array([(dx, dy, dz) for dz in (-1, 0, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
    versatz = d[:, 0] + d[:, 1] * nnx + d[:, 2] * nnx * nny
    n = np.arange(nknoten, dtype=np.int64)
    ix, iy, iz = n % nnx, (n // nnx) % nny, n // (nnx * nny)
    gueltig = np.ones((nknoten, 27), dtype=bool)
    for achse, (koord, anzahl) in enumerate(((ix, nnx), (iy, nny), (iz, nnz_))):
        gueltig &= ~((d[None, :, achse] == -1) & (koord[:, None] == 0))
        gueltig &= ~((d[None, :, achse] == 1) & (koord[:, None] == anzahl - 1))
    rang = (np.cumsum(gueltig, axis=1) - gueltig).astype(np.int8)
    anzahl = gueltig.sum(axis=1).astype(np.int64)
    indptr = np.zeros(ndof + 1, dtype=np.int64)
    np.cumsum(np.repeat(3 * anzahl, 3), out=indptr[1:])

    indices = np.empty(int(indptr[-1]), dtype=np.int64)
    for a in range(0, nknoten, BLOCK_KNOTEN):
        b = min(a + BLOCK_KNOTEN, nknoten)
        nb = n[a:b, None] + versatz[None, :]
        spalten = 3 * nb[:, None, :, None] + np.arange(3)[None, None, None, :]
        maske = np.broadcast_to(gueltig[a:b, None, :, None], (b - a, 3, 27, 3))
        teil = np.broadcast_to(spalten, (b - a, 3, 27, 3))[maske]
        indices[indptr[3 * a] : indptr[3 * b]] = teil

    nel = dofconn.shape[0]
    datamap = np.empty(nel * 576, dtype=np.int64)
    istbc = np.zeros(ndof, dtype=bool)
    bcadd = None
    if bc is not None:
        istbc[bc] = True
        kb = bc // 3
        bcadd = indptr[bc] + rang[kb, 13].astype(np.int64) * 3 + bc % 3
    for a in range(0, nel, BLOCK_ELEMENTE):
        b = min(a + BLOCK_ELEMENTE, nel)
        dc = np.asarray(dofconn[a:b], dtype=np.int64)
        zeile, spalte = dc[:, :, None], dc[:, None, :]
        kz, ks = zeile // 3, spalte // 3
        k = (
            (ks % nnx - kz % nnx + 1)
            + 3 * ((ks // nnx) % nny - (kz // nnx) % nny + 1)
            + 9 * (ks // (nnx * nny) - kz // (nnx * nny) + 1)
        )
        platz = indptr[zeile] + rang[kz, k].astype(np.int64) * 3 + spalte % 3
        if bcadd is not None:
            platz[istbc[zeile] | istbc[spalte]] = bcadd[0]
        datamap[a * 576 : b * 576] = platz.ravel()
    return indices, indptr, datamap, bcadd


def schlanker_zusammenbauer(domain, element_matrix, bc=None, reuse_sparsity=True, **rest):
    """Ersatz fuer `pym.AssembleGeneral` mit denselben Attributen; nur der Fall des Operators."""
    import numpy as np
    import scipy.sparse as sps

    if rest or not reuse_sparsity:
        raise ValueError(f"Die schlanke Variante deckt nur den Aufruf des Operators ab: {rest}")
    klasse = SCHLANK["original"]
    obj = object.__new__(klasse)
    obj.elmat = [np.asarray(element_matrix)]
    obj.nmat = 1
    obj.mdof = obj.ndof = 3
    obj.m = obj.n = 3 * domain.nnodes
    obj.nel = domain.nel
    obj.bc = None if bc is None else np.asarray(bc).ravel()
    obj.bcdiagval = None if bc is None else np.max(obj.elmat[0])
    obj.dofconn_row = obj.dofconn_col = domain.get_dofconnectivity(3)
    obj.matrix_type = sps.csr_matrix
    obj.reuse_sparsity = True
    obj.add_constant = None
    obj.indices, obj.indptr, obj.datamap, bcadd = _schlankes_muster(domain, obj.dofconn_row, obj.bc)
    if bcadd is not None:
        obj.bcadd = bcadd
    return obj


SCHLANK: dict[str, Any] = {}


def schlank_einsetzen() -> None:
    from strukturoptimierer.pymoto_laden import lade

    pym = lade()
    SCHLANK["original"] = pym.AssembleGeneral
    pym.AssembleGeneral = schlanker_zusammenbauer


def pruefe(abmessungen: list[tuple[int, int, int]]) -> int:
    """Vergleicht die schlanke Variante mit pyMOTO auf kleinen Gittern."""
    import numpy as np

    from strukturoptimierer.fem.hexaeder import elementsteifigkeit
    from strukturoptimierer.pymoto_laden import lade

    pym = lade()
    original = pym.AssembleGeneral
    SCHLANK["original"] = original
    rng = np.random.default_rng(0)
    c = np.diag([3000.0, 3000.0, 2000.0, 800.0, 800.0, 1100.0])
    c[:3, :3] += 900.0
    ke = elementsteifigkeit(c, 0.7)
    alles_gleich = True
    for nx, ny, nz in abmessungen:
        dom = pym.VoxelDomain(nx, ny, nz, unitx=0.7, unity=0.7, unitz=0.7)
        ndof = 3 * dom.nnodes
        bc = np.unique(rng.choice(ndof, size=max(1, ndof // 20), replace=False))
        for lager in (bc, None):
            a = original(dom, ke, bc=lager, reuse_sparsity=True)
            b = schlanker_zusammenbauer(dom, ke, bc=lager, reuse_sparsity=True)
            gleich = {
                name: bool(np.array_equal(getattr(a, name), getattr(b, name)))
                for name in ("indices", "indptr", "datamap")
            }
            if lager is not None:
                gleich["bcadd"] = bool(np.array_equal(a.bcadd, b.bcadd))
                gleich["bcdiagval"] = bool(a.bcdiagval == b.bcdiagval)
            s = rng.uniform(1e-3, 1.0, dom.nel)
            ka, kb = a(s), b(s)
            gleich["matrix"] = bool(
                np.array_equal(ka.indptr, kb.indptr)
                and np.array_equal(ka.indices, kb.indices)
                and np.array_equal(ka.data, kb.data)
            )
            alles_gleich &= all(gleich.values())
            print(f"  {nx}x{ny}x{nz}, Lager {'ja' if lager is not None else 'nein'}: {gleich}")
    print("alles bitgleich" if alles_gleich else "ABWEICHUNG")
    return 0 if alles_gleich else 1


def _mehrgitter_messpunkte() -> None:
    """Zusaetzlich zu `iteration_profil.messpunkte_setzen`: Mehrgitter und Operator."""
    import iteration_profil as ip

    from strukturoptimierer.fem import mehrgitter as mg
    from strukturoptimierer.fem.operator import FEOperator

    def phase(vorne: str):
        return lambda: f"{vorne} {ip.PHASE['name']}"

    def krylov_merken(args: tuple, _dauer: float) -> None:
        ip.KRYLOV[ip.PHASE["name"]].append(int(args[0].iterationen or 0))

    # Nach dem Operator und nach der Struktur je eine Speichermeldung: Die
    # Spitze des Prozesses laesst sich so einer Phase zuordnen.
    ip._umhuellen(
        FEOperator,
        "__init__",
        "Operator Aufbau (Nichtnullmuster pyMOTO)",
        danach=lambda _a, d: _melde("operator", s=d),
    )
    gemeldet = {"struktur": False}

    def struktur_melden(_a: tuple, dauer: float) -> None:
        # Die Struktur entsteht beim ersten Aufruf; spaetere Aufrufe holen sie
        # nur aus dem Operator und werden nicht gemeldet.
        if not gemeldet["struktur"]:
            gemeldet["struktur"] = True
            _melde("struktur", s=dauer)

    ip._umhuellen(FEOperator, "mehrgitterstruktur", "Mehrgitter Struktur", danach=struktur_melden)
    ip._umhuellen(mg.MehrgitterLoeser, "__init__", "Mehrgitter Aufbau (Hierarchie)")
    ip._umhuellen(mg.MehrgitterLoeser, "solve", phase("MG Loesen"), danach=krylov_merken)


def kind(konfig: Path, h: float, iterationen: int, ausgabe: Path, schlank: bool) -> int:
    import iteration_profil as ip

    _melde("start", h=h, schlank=schlank)
    if schlank:
        schlank_einsetzen()
    beginn = time.perf_counter()
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
    from strukturoptimierer.optimize.schleife import Konstanten
    from strukturoptimierer.projekt import _kennung, _lies

    konfiguration = dataclasses.replace(_lies(konfig), voxelgroesse_mm=float(h))
    _melde("konfiguration", s=time.perf_counter() - beginn)

    beginn = time.perf_counter()
    aufbau = baue_aufgabe(konfiguration, bettflaeche=None)
    aufgabe = aufbau.aufgabe
    kennung = _kennung(konfig, aufbau, konfiguration)
    g = aufgabe.gitter
    _melde(
        "aufgabe",
        s=time.perf_counter() - beginn,
        gitter=[g.nelx, g.nely, g.nelz],
        nel=int(g.nel),
        ndof=int(g.ndof),
        aktiv=int(aufgabe.zonen.n_aktiv),
    )

    ip.messpunkte_setzen()
    _mehrgitter_messpunkte()
    ip._zuruecksetzen()
    # Was vor der ersten Iteration gebucht wurde (Operator, Kette, Struktur),
    # wird mit der ersten Zeile mitgeliefert -- deshalb hier nicht geloescht.

    def rueckmeldung(zeile) -> None:
        felder = {
            f: getattr(zeile, f, None)
            for f in (
                "verfahren",
                "cg_zustand",
                "cg_adjungiert",
                "rueckfaelle_zustand",
                "rueckfaelle_adjungiert",
                "rueckfallgrund",
            )
        }
        _melde(
            "iteration",
            iteration=zeile.iteration,
            sekunden=zeile.sekunden,
            nachgiebigkeit=zeile.nachgiebigkeit,
            zeiten=dict(ip.ZEITEN),
            aufrufe=dict(ip.AUFRUFE),
            krylov={k: list(v) for k, v in ip.KRYLOV.items()},
            **felder,
        )
        ip._zuruecksetzen()
        if OPTIONEN["gc"]:
            import gc

            gesammelt = gc.collect()
            _melde("gc", iteration=zeile.iteration, objekte=gesammelt)

    beginn = time.perf_counter()
    lauf = fuehre_lauf_aus(
        aufgabe,
        konstanten=Konstanten(max_iterationen=iterationen),
        protokoll_datei=ausgabe / f"verlauf_h{h:g}{_zusatz(schlank)}.jsonl",
        checkpoint_datei=None,
        kennung=kennung,
        rueckmeldung=rueckmeldung,
        mit_festigkeit=True,
    )
    _melde(
        "ende",
        lauf_s=time.perf_counter() - beginn,
        nachgiebigkeit=float(lauf.ergebnis.nachgiebigkeit),
        rest_zeiten=dict(ip.ZEITEN),
    )
    return 0


# --------------------------------------------------------------------------- #
# Eltern: Start, Ueberwachung, Auswertung
# --------------------------------------------------------------------------- #


def _zusatz(schlank: bool) -> str:
    return ("_schlank" if schlank else "") + ("_gc" if OPTIONEN["gc"] else "")


def eltern(konfig: Path, h: float, iterationen: int, ausgabe: Path, schlank: bool) -> int:
    import psutil

    ausgabe.mkdir(parents=True, exist_ok=True)
    log = ausgabe / f"kind_h{h:g}{_zusatz(schlank)}.log"
    ergebnisdatei = ausgabe / f"ergebnis_h{h:g}{_zusatz(schlank)}.json"
    befehl = [
        sys.executable,
        "-u",
        str(Path(__file__).resolve()),
        "--konfig",
        str(konfig),
        "--h",
        repr(h),
        "--iterationen",
        str(iterationen),
        "--ausgabe",
        str(ausgabe),
        "--kind",
        *(["--schlank"] if schlank else []),
        *(["--gc"] if OPTIONEN["gc"] else []),
    ]
    gesamt_gb = psutil.virtual_memory().total / GB
    belegt_vorher = (psutil.virtual_memory().total - psutil.virtual_memory().available) / GB
    print(
        f"h = {h} mm: System {gesamt_gb:.1f} GB, belegt vor dem Start {belegt_vorher:.1f} GB",
        flush=True,
    )
    beginn = time.perf_counter()
    max_wset = max_privat = max_system = 0.0
    abbruch: str | None = None
    proben: list[tuple[float, float, float]] = []
    with log.open("w", encoding="utf-8") as datei:
        prozess = subprocess.Popen(befehl, stdout=datei, stderr=subprocess.STDOUT)
        ps = psutil.Process(prozess.pid)
        while prozess.poll() is None:
            try:
                m = ps.memory_info()
            except psutil.NoSuchProcess:
                break
            vm = psutil.virtual_memory()
            wset = m.rss / GB
            privat = getattr(m, "private", 0) / GB
            system = (vm.total - vm.available) / GB
            # perf_counter ist unter Windows QueryPerformanceCounter und damit
            # ueber Prozesse vergleichbar: so lassen sich die Proben spaeter
            # den Phasen des Kindes zuordnen.
            proben.append((time.perf_counter(), wset, system))
            max_wset = max(max_wset, wset)
            max_privat = max(max_privat, privat)
            max_system = max(max_system, system)
            if wset > GRENZE_ARBEITSSATZ_GB:
                abbruch = f"Arbeitssatz {wset:.2f} GB > {GRENZE_ARBEITSSATZ_GB} GB"
            elif system > GRENZE_SYSTEM_GB:
                abbruch = f"Systemspeicher belegt {system:.2f} GB > {GRENZE_SYSTEM_GB} GB"
            if abbruch:
                prozess.kill()
                prozess.wait()
                break
            time.sleep(ABFRAGE_S)
        rueckgabe = prozess.wait()
    dauer = time.perf_counter() - beginn

    meldungen = []
    for zeile in log.read_text(encoding="utf-8", errors="replace").splitlines():
        if zeile.startswith("@@"):
            meldungen.append(json.loads(zeile[2:]))
    # Hoechster abgefragter Arbeitssatz je Abschnitt zwischen zwei Meldungen
    # (Abfrage alle 0,5 s; kurze Spitzen koennen fehlen, die Spitze des
    # ganzen Prozesses steht exakt in `peak_wset_gb` der Meldungen).
    abschnitte = []
    grenzen = [
        (x["t"], x["art"] + (f" {x['iteration']}" if "iteration" in x else "")) for x in meldungen
    ]
    vorher_t, vorher_name = beginn, "Prozessstart"
    for t, name in [*grenzen, (float("inf"), "Prozessende")]:
        werte = [p for p in proben if vorher_t <= p[0] < t]
        abschnitte.append(
            {
                "von": vorher_name,
                "bis": name,
                "max_wset_gb": max((p[1] for p in werte), default=None),
                "max_system_gb": max((p[2] for p in werte), default=None),
            }
        )
        vorher_t, vorher_name = t, name
    ergebnis = {
        "h": h,
        "schlank": schlank,
        "gc": OPTIONEN["gc"],
        "iterationen": iterationen,
        "rueckgabe": rueckgabe,
        "abbruch": abbruch,
        "wand_s": dauer,
        "eltern_max_wset_gb": max_wset,
        "eltern_max_privat_gb": max_privat,
        "eltern_max_system_gb": max_system,
        "system_belegt_vorher_gb": belegt_vorher,
        "abschnitte": abschnitte,
        "meldungen": meldungen,
    }
    ergebnisdatei.write_text(json.dumps(ergebnis, indent=1), encoding="utf-8")
    print(zusammenfassung(ergebnis), flush=True)
    return 0


def _z(zeiten: dict[str, float], *namen: str) -> float:
    return sum(v for k, v in zeiten.items() if any(k.startswith(n) for n in namen))


def zusammenfassung(e: dict[str, Any]) -> str:
    m = {x["art"]: x for x in e["meldungen"] if x["art"] != "iteration"}
    its = [x for x in e["meldungen"] if x["art"] == "iteration"]
    letzte = e["meldungen"][-1]["art"] if e["meldungen"] else "keine"
    variante = (" (schlank)" if e.get("schlank") else "") + (" (gc)" if e.get("gc") else "")
    aus = [
        f"h = {e['h']} mm{variante}, Rueckgabe {e['rueckgabe']}, Abbruch: {e['abbruch']}, "
        f"letzte Meldung: {letzte}"
    ]
    if "aufgabe" in m:
        a = m["aufgabe"]
        aus.append(
            f"  Gitter {a['gitter']}, {a['nel']} Elemente, {a['aktiv']} aktiv, "
            f"{a['ndof']} Freiheitsgrade; Aufgabe {a['s']:.1f} s "
            f"(+ Konfiguration {m['konfiguration']['s']:.1f} s), Spitze danach "
            f"{a['peak_wset_gb']:.2f} GB"
        )
    for art in ("operator", "struktur"):
        if art in m:
            aus.append(
                f"  nach {art}: {m[art]['s']:.1f} s, Arbeitssatz {m[art]['wset_gb']:.2f}, "
                f"Spitze bis hier {m[art]['peak_wset_gb']:.2f} GB"
            )
    for x in its:
        z = x["zeiten"]
        aus.append(
            f"  It. {x['iteration']}: {x['sekunden']:.1f} s | Operator "
            f"{_z(z, 'Operator'):.1f}, MG-Struktur {_z(z, 'Mehrgitter Struktur'):.1f}, "
            f"MG-Hierarchie {_z(z, 'Mehrgitter Aufbau'):.1f}, Loesen Z "
            f"{_z(z, 'MG Loesen Zustand'):.1f} / A {_z(z, 'MG Loesen Adjungierte'):.1f}, "
            f"AMG {_z(z, 'AMG'):.1f}, Kette v {_z(z, 'Kette vorwaerts'):.1f} / r "
            f"{_z(z, 'Kette rueckwaerts'):.1f}, Festigkeit {_z(z, 'Festigkeit gesamt'):.1f}, "
            f"MMA {_z(z, 'MMA schritt'):.1f} | CG {x['krylov']} | Rueckfaelle "
            f"{x['rueckfaelle_zustand']}/{x['rueckfaelle_adjungiert']} {x['rueckfallgrund']} "
            f"| Arbeitssatz {x['wset_gb']:.2f}, Spitze {x['peak_wset_gb']:.2f}, privat "
            f"Spitze {x['peak_privat_gb']:.2f} GB"
        )
    if "ende" in m:
        aus.append(
            f"  Lauf {m['ende']['lauf_s']:.1f} s, Spitze Arbeitssatz "
            f"{m['ende']['peak_wset_gb']:.2f} GB, privat {m['ende']['peak_privat_gb']:.2f} GB"
        )
    for a in e["abschnitte"]:
        if a["max_wset_gb"] is not None:
            aus.append(
                f"    {a['von']} -> {a['bis']}: max Arbeitssatz {a['max_wset_gb']:.2f} GB, "
                f"System {a['max_system_gb']:.2f} GB"
            )
    aus.append(
        f"  Eltern: max Arbeitssatz {e['eltern_max_wset_gb']:.2f} GB, max privat "
        f"{e['eltern_max_privat_gb']:.2f} GB, System max {e['eltern_max_system_gb']:.2f} GB "
        f"(vorher {e['system_belegt_vorher_gb']:.2f}), Wand {e['wand_s']:.0f} s"
    )
    return "\n".join(aus)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--konfig", type=Path)
    parser.add_argument("--h", type=float)
    parser.add_argument("--iterationen", type=int, default=4)
    parser.add_argument("--ausgabe", type=Path)
    parser.add_argument("--kind", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--schlank",
        action="store_true",
        help="Nichtnullmuster des Operators ohne die Aufbauspitze (nur im Spike-Prozess)",
    )
    parser.add_argument(
        "--pruefe", action="store_true", help="schlanke Variante gegen pyMOTO pruefen"
    )
    parser.add_argument(
        "--gc", action="store_true", help="nach jeder Iteration gc.collect() (Diagnose)"
    )
    args = parser.parse_args()
    OPTIONEN["gc"] = args.gc
    if args.pruefe:
        return pruefe([(1, 1, 1), (2, 3, 4), (5, 4, 3), (7, 2, 6), (12, 9, 8)])
    if args.konfig is None or args.h is None or args.ausgabe is None:
        raise ValueError("Es fehlen --konfig, --h oder --ausgabe.")
    if not args.konfig.is_file():
        raise FileNotFoundError(f"Die Konfiguration '{args.konfig}' gibt es nicht.")
    if args.h <= 0.0:
        raise ValueError(f"Die Voxelkante muss positiv sein, angegeben ist {args.h}.")
    if args.iterationen < 1:
        raise ValueError("Es braucht mindestens eine Iteration.")
    if args.kind:
        return kind(args.konfig.resolve(), args.h, args.iterationen, args.ausgabe, args.schlank)
    return eltern(args.konfig.resolve(), args.h, args.iterationen, args.ausgabe, args.schlank)


if __name__ == "__main__":
    raise SystemExit(main())
