"""Zeit und Speicher je Phase des Nachweises am Netz, und Loeservarianten.

Frage (Punkt 4 der Liste, "Nachweis schneller", 03.11.2026): Wo bleiben die
540 bis 600 s und die 17 bis 19 GB eines Nachweises bei 1 mm Voxelkante, und
welche Massnahme lohnt? Produktcode wird nicht geaendert.

Modi:

``zerlege``
    Geht den Weg von `validation.am_netz.nachweis_am_netz` Schritt fuer Schritt
    mit denselben Funktionen nach (Vergroebern, fTetWild, `baue_basis`,
    `randbedingungen_am_netz`, `steifigkeitsmatrix`, Schnitt auf die freien
    Freiheitsgrade, PARDISO, Spannungen, Auslastung, Glaettung, Ausnahmezone)
    und misst je Phase Wandzeit, Prozessorzeit und hoechsten Arbeitssatz (ein
    Hilfsfaden tastet alle 20 ms ab). PARDISO laeuft hier in den Phasen 11
    (Analyse), 22 (Faktorisierung) und 33 (Loesen) getrennt, mit denselben
    Einstellungen wie `pypardiso.spsolve` (mtype 11, iparm(1) = 0).
    Mit ``--pruefe`` rechnet derselbe Prozess anschliessend
    `tetraeder_fe.loese_tetraeder` (der Produktaufruf, Phase 13) auf demselben
    Netz und vergleicht bitweise. Mit ``--speichere`` werden die geschnittene
    Matrix, die rechte Seite und das Netz fuer den Modus ``loeser`` geschrieben.

``loeser``
    Laedt eine gespeicherte Matrix und loest sie in einer Variante
    (``ref11``: wie das Produkt; ``spd2``: mtype 2, symmetrisch positiv
    definit, nur oberes Dreieck; ``spd2_nd3``: dazu parallele Reihenfolge
    iparm(2) = 3). Gibt Zeiten, Speicher und die Abweichung gegen die
    gespeicherte Bezugsloesung aus (Nachgiebigkeit, Verschiebung, Auslastung
    nach der Produktvorschrift mit dem Ort des Maximums).

Ein Nachweis je Prozess (der Speicher waechst ueber mehrere Netze im selben
Prozess, Arbeitsstand 02.11.2026).

Aufruf (PowerShell):
    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\nachweis_zerlegung.py zerlege --lauf <lauf> --ordner <ordner> `
        --name z2 [--kante 3.0] [--pruefe] [--speichere]
    $env:MKL_NUM_THREADS = "6"
    & $py -u spikes\\nachweis_zerlegung.py loeser --lauf <lauf> --ordner <ordner> `
        --name z2 --variante spd2
"""

from __future__ import annotations

import argparse
import json
import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import numpy as np
import psutil

_PROZESS = psutil.Process()


class Messung:
    """Wandzeit, Prozessorzeit und hoechster Arbeitssatz je Phase."""

    def __init__(self) -> None:
        self.phasen: list[dict[str, Any]] = []
        self._spitze = 0
        self._halt = threading.Event()
        self._sperre = threading.Lock()
        self._faden = threading.Thread(target=self._taste, daemon=True)
        self._faden.start()

    def _taste(self) -> None:
        while not self._halt.wait(0.02):
            rss = _PROZESS.memory_info().rss
            with self._sperre:
                self._spitze = max(self._spitze, rss)

    @contextmanager
    def phase(self, name: str) -> Iterator[None]:
        with self._sperre:
            self._spitze = _PROZESS.memory_info().rss
        vorher_gb = self._spitze / 1e9
        cpu = _PROZESS.cpu_times()
        beginn = time.perf_counter()
        yield
        wand = time.perf_counter() - beginn
        cpu2 = _PROZESS.cpu_times()
        rss = _PROZESS.memory_info().rss
        with self._sperre:
            spitze = max(self._spitze, rss)
        prozessor = (cpu2.user - cpu.user) + (cpu2.system - cpu.system)
        eintrag = {
            "phase": name,
            "wand_s": wand,
            "prozessor_s": prozessor,
            "kerne": prozessor / wand if wand > 0 else 0.0,
            "vorher_gb": vorher_gb,
            "spitze_gb": spitze / 1e9,
            "nachher_gb": rss / 1e9,
        }
        self.phasen.append(eintrag)
        print(
            f"  {name:<22} {wand:9.2f} s  Kerne {eintrag['kerne']:5.2f}  "
            f"Arbeitssatz {vorher_gb:6.2f} -> Spitze {spitze / 1e9:6.2f} -> {rss / 1e9:6.2f} GB",
            flush=True,
        )

    def ende(self) -> None:
        self._halt.set()
        self._faden.join()


def _lade_lauf(lauf: Path) -> tuple[Any, Any]:
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.projekt import _lies

    konfiguration = _lies(lauf / "konfig.yaml")
    return konfiguration, baue_aufgabe(konfiguration, bettflaeche=None)


def _pardiso(mtype: int, nd3: bool) -> Any:
    from pypardiso.pardiso_wrapper import PyPardisoSolver

    loeser = PyPardisoSolver(mtype=mtype)
    if nd3:
        # Mit iparm(1) = 0 setzt PARDISO alle Werte selbst; um iparm(2) zu
        # aendern, muessen die uebrigen Eingaben ausdruecklich auf ihren
        # Standard fuer symmetrisch positiv definite Matrizen gesetzt werden
        # (oneMKL-Handbuch, pardiso iparm): iparm(2) = 2 Standard, 3 parallel.
        loeser.iparm[:] = 0
        loeser.iparm[0] = 1  # eigene Werte
        loeser.iparm[1] = 3  # parallele verschachtelte Zerlegung (METIS, OpenMP)
        loeser.iparm[7] = 0  # Nachiterationen: Standard (2 bei Stoerung)
        loeser.iparm[9] = 8  # Pivotstoerung 1e-8 (Standard fuer symmetrisch)
        loeser.iparm[17] = -1  # Nichtnullen im Faktor melden
    return loeser


def _phasen_loesen(
    messung: Messung, a: Any, b: np.ndarray, mtype: int, nd3: bool, vorsilbe: str
) -> tuple[np.ndarray, dict[str, int]]:
    """PARDISO in den Phasen 11, 22, 33; Rueckgabe Loesung und Statistik."""
    import scipy.sparse as sp

    loeser = _pardiso(mtype, nd3)
    matrix = sp.triu(a, format="csr") if mtype in (2, -2) else a
    if mtype in (2, -2):
        matrix.sort_indices()
    loeser._check_A(matrix)
    rechts = loeser._check_b(matrix, b)
    statistik: dict[str, int] = {}
    for phase, name in ((11, "analyse"), (22, "faktorisierung"), (33, "loesen")):
        loeser.set_phase(phase)
        with messung.phase(f"{vorsilbe}{name}"):
            x = loeser._call_pardiso(matrix, rechts)
        statistik[f"iparm15_analyse_kb_{name}"] = int(loeser.iparm[14])
        statistik[f"iparm16_dauer_kb_{name}"] = int(loeser.iparm[15])
        statistik[f"iparm17_faktor_kb_{name}"] = int(loeser.iparm[16])
        statistik[f"iparm18_nnz_faktor_{name}"] = int(loeser.iparm[17])
    statistik["iparm2_reihenfolge"] = int(loeser.iparm[1])
    statistik["iparm7_nachiterationen"] = int(loeser.iparm[6])
    statistik["iparm14_gestoerte_pivots"] = int(loeser.iparm[13])
    with messung.phase(f"{vorsilbe}freigeben"):
        loeser.free_memory(everything=True)
    return np.asarray(x).ravel(), statistik


def _auswertung(
    konfiguration: Any, aufbau: Any, basis: Any, u: np.ndarray, messung: Messung
) -> dict[str, Any]:
    """Spannung, Auslastung, Glaettung und Ausnahmezone wie `nachweis_am_netz`."""
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.strength.versagen import auslastung
    from strukturoptimierer.validation.am_netz import (
        _ausgenommen_um_auswahl,
        ausnahmezone_mm,
    )
    from strukturoptimierer.validation.festigkeit_netz import (
        glaette_im_radius,
        tetmittelpunkte,
        tetspannungen,
        tetvolumen,
    )

    aufgabe = aufbau.aufgabe
    h = aufgabe.gitter.h_mm
    c = steifigkeit(aufgabe.material.steifigkeit)
    with messung.phase("spannungen"):
        spannungen = tetspannungen(basis, u, c)
    with messung.phase("mitten_volumen"):
        mitten, volumen = tetmittelpunkte(basis), tetvolumen(basis)
    with messung.phase("auslastung"):
        roh = auslastung(spannungen, aufgabe.material)
    with messung.phase("glaetten"):
        geglaettet = glaette_im_radius(roh, mitten, volumen, radius_mm=h)
    with messung.phase("ausnahmezone"):
        bewertbar = ~_ausgenommen_um_auswahl(
            konfiguration, aufbau.system, mitten, zone_mm=ausnahmezone_mm(h)
        )
    k = int(np.flatnonzero(bewertbar)[np.argmax(geglaettet[bewertbar])])
    return {
        "auslastung": float(geglaettet[k]),
        "tetraeder_max": k,
        "ort_mm": [float(v) for v in mitten[k]],
    }


def zerlege(args: argparse.Namespace) -> None:
    import scipy.sparse as sp

    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.postprocess.fertigstellen import fertiges_netz
    from strukturoptimierer.report.ausgabe import lies_dichtefeld, schreibe_stl
    from strukturoptimierer.validation.am_netz import (
        ORDNUNG,
        RAND_TOLERANZ_MM,
        _lies_haut,
        nachweisnetzgroesse,
        randbedingungen_am_netz,
    )
    from strukturoptimierer.validation.ftetwild import vernetze_tetraeder_ftetwild
    from strukturoptimierer.validation.netz_vergroebern import vergroebere_fuer_nachweis
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        loese_tetraeder,
        steifigkeitsmatrix,
    )

    args.ordner.mkdir(parents=True, exist_ok=True)
    messung = Messung()
    with messung.phase("vorbereitung_stl"):
        konfiguration, aufbau = _lade_lauf(args.lauf)
        aufgabe = aufbau.aufgabe
        dichte, gitter = lies_dichtefeld(args.lauf / "ergebnis" / "dichtefeld.npz")
        if gitter.nel != aufgabe.gitter.nel or gitter.h_mm != aufgabe.gitter.h_mm:
            raise ValueError("Das Dichtefeld passt nicht zum Gitter der Konfiguration.")
        fertig = fertiges_netz(dichte, aufgabe, aufbau.system.netz_hin(aufbau.geometrie.netz))
        stl = args.ordner / f"{args.name}.stl"
        schreibe_stl(fertig.netz, stl)

    h = aufgabe.gitter.h_mm
    groesse = nachweisnetzgroesse(h) if args.kante is None else nachweisnetzgroesse(h, args.kante)
    print(f"Voxelkante {h} mm, Nachweiskante {groesse} mm", flush=True)
    beginn_nachweis = time.perf_counter()
    with messung.phase("vergroebern"):
        haut = args.ordner / f"{args.name}_haut.stl"
        vorbereitet = vergroebere_fuer_nachweis(stl, haut, groesse)
        haut_knoten, haut_flaechen = _lies_haut(vorbereitet.pfad)
    with messung.phase("ftetwild"):
        knoten, tetraeder = vernetze_tetraeder_ftetwild(haut_knoten, haut_flaechen, groesse)
    with messung.phase("basis"):
        if args.quadratur is None:
            basis = baue_basis(knoten, tetraeder, ordnung=ORDNUNG)
        else:
            from skfem import Basis, ElementTetP2, ElementVector, MeshTet

            basis = Basis(
                MeshTet(knoten.T, tetraeder.T),
                ElementVector(ElementTetP2()),
                intorder=args.quadratur,
            )
    with messung.phase("randbedingungen"):
        gesperrt, lasten = randbedingungen_am_netz(
            konfiguration, aufbau.system, basis, RAND_TOLERANZ_MM
        )
    if len(lasten) != 1:
        raise ValueError(f"Erwartet ist ein Lastfall, die Aufgabe hat {len(lasten)}.")
    kraft = lasten[min(lasten)]
    c = steifigkeit(aufgabe.material.steifigkeit)
    with messung.phase("zusammenbau"):
        if args.faeden is None:
            k = steifigkeitsmatrix(basis, c)
        else:
            from strukturoptimierer.validation.tetraeder_fe import steifigkeitsform

            form = steifigkeitsform(c)
            form.nthreads = args.faeden
            k = form.assemble(basis)
    with messung.phase("schnitt_frei"):
        frei = np.setdiff1d(np.arange(basis.N), np.unique(gesperrt))
        a = k[frei][:, frei]
    del k
    u = np.zeros(basis.N)
    loesung, statistik = _phasen_loesen(messung, a, kraft[frei], args.mtype, False, "pardiso_")
    u[frei] = loesung
    nachgiebigkeit = float(kraft @ u)
    ergebnis = _auswertung(konfiguration, aufbau, basis, u, messung)
    nachweis_s = time.perf_counter() - beginn_nachweis

    zeile: dict[str, Any] = {
        "name": args.name,
        "kante_mm": groesse,
        "tetraeder": int(len(tetraeder)),
        "freiheitsgrade": int(basis.N),
        "frei": int(frei.size),
        "nnz_frei": int(a.nnz),
        "nachgiebigkeit": nachgiebigkeit,
        **ergebnis,
        "nachweis_s": nachweis_s,
        "vergroebert": bool(vorbereitet.vergroebert),
        "pardiso": statistik,
        "mkl_threads": os.environ.get("MKL_NUM_THREADS", "Standard"),
        "faeden": args.faeden,
        "quadratur": args.quadratur,
        "mtype": args.mtype,
        "phasen": messung.phasen,
        "spitze_prozess_gb": _PROZESS.memory_info().peak_wset / 1e9,
    }
    if args.speichere:
        sp.save_npz(args.ordner / f"{args.name}_matrix.npz", a, compressed=False)
        np.savez(
            args.ordner / f"{args.name}_modell.npz",
            knoten=knoten,
            tetraeder=tetraeder,
            frei=frei,
            kraft=kraft,
            u=u,
        )
    del a
    if args.pruefe:
        import pypardiso

        # Frischer Zustand des Moduls: der Produktaufruf geht ueber den
        # gemeinsamen Loeser von pypardiso.
        with messung.phase("produkt_loese_tetraeder"):
            produkt = loese_tetraeder(basis, c, gesperrt, kraft, loeser="pardiso")
        pypardiso.scipy_aliases.pypardiso_solver.free_memory(everything=True)
        zeile["pruefung"] = {
            "bitgleich_u": bool(np.array_equal(produkt.verschiebung, u)),
            "max_abweichung_u": float(np.max(np.abs(produkt.verschiebung - u))),
            "nachgiebigkeit_produkt": produkt.nachgiebigkeit,
            "zeit_s": messung.phasen[-1]["wand_s"],
        }
    messung.ende()
    with (args.ordner / "zerlegung.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(zeile) + "\n")
    print(json.dumps(zeile), flush=True)
    stl.unlink()
    haut.unlink(missing_ok=True)


def loeser(args: argparse.Namespace) -> None:
    import scipy.sparse as sp

    from strukturoptimierer.validation.am_netz import ORDNUNG
    from strukturoptimierer.validation.tetraeder_fe import baue_basis

    messung = Messung()
    with messung.phase("laden"):
        a = sp.load_npz(args.ordner / f"{args.name}_matrix.npz").tocsr()
        modell = np.load(args.ordner / f"{args.name}_modell.npz")
        frei, kraft, u_bezug = modell["frei"], modell["kraft"], modell["u"]
    variante = args.variante
    mtype, nd3 = {"ref11": (11, False), "spd2": (2, False), "spd2_nd3": (2, True)}[variante]
    loesung, statistik = _phasen_loesen(messung, a, kraft[frei], mtype, nd3, "")
    del a
    u = np.zeros_like(u_bezug)
    u[frei] = loesung
    c_bezug, c_neu = float(kraft @ u_bezug), float(kraft @ u)

    konfiguration, aufbau = _lade_lauf(args.lauf)
    basis = baue_basis(modell["knoten"], modell["tetraeder"], ordnung=ORDNUNG)
    neu = _auswertung(konfiguration, aufbau, basis, u, messung)
    bezug = _auswertung(konfiguration, aufbau, basis, u_bezug, messung)
    messung.ende()
    zeile = {
        "name": args.name,
        "variante": variante,
        "mkl_threads": os.environ.get("MKL_NUM_THREADS", "Standard"),
        "bitgleich_u": bool(np.array_equal(u, u_bezug)),
        "u_rel_max": float(np.max(np.abs(u - u_bezug)) / np.max(np.abs(u_bezug))),
        "nachgiebigkeit": c_neu,
        "nachgiebigkeit_rel": c_neu / c_bezug - 1.0,
        "auslastung": neu["auslastung"],
        "auslastung_rel": neu["auslastung"] / bezug["auslastung"] - 1.0,
        "gleicher_ort": neu["tetraeder_max"] == bezug["tetraeder_max"],
        "pardiso": statistik,
        "phasen": messung.phasen[:5],
        "spitze_prozess_gb": _PROZESS.memory_info().peak_wset / 1e9,
    }
    with (args.ordner / "loeser.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(zeile) + "\n")
    print(json.dumps(zeile), flush=True)


def zusammenbau(args: argparse.Namespace) -> None:
    """Zusammenbau der Steifigkeit in Varianten, je mit Loesung und Auswertung.

    Varianten ``<nthreads>:<intorder>``; ``0:4`` ist das Produkt
    (`BilinearForm` ohne Faeden, Standardquadratur 2 * Grad = 4). Verglichen
    wird gegen die erste Variante: Matrix bitweise und relativ, Nachgiebigkeit,
    Auslastung nach der Produktvorschrift und Ort des Maximums.
    """
    from skfem import Basis, ElementTetP2, ElementVector, MeshTet

    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.validation.tetraeder_fe import steifigkeitsform

    modell = np.load(args.ordner / f"{args.name}_modell.npz")
    frei, kraft = modell["frei"], modell["kraft"]
    konfiguration, aufbau = _lade_lauf(args.lauf)
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)
    netz = MeshTet(
        np.asarray(modell["knoten"], dtype=np.float64).T,
        np.asarray(modell["tetraeder"], dtype=np.int64).T,
    )
    messung = Messung()
    bezug: dict[str, Any] | None = None
    k_bezug = None
    for angabe in args.varianten:
        faeden, ordnung = (int(t) for t in angabe.split(":"))
        with messung.phase(f"basis_{angabe}"):
            basis = Basis(netz, ElementVector(ElementTetP2()), intorder=ordnung)
        form = steifigkeitsform(c)
        form.nthreads = faeden
        with messung.phase(f"zusammenbau_{angabe}"):
            k = form.assemble(basis)
        zeit = messung.phasen[-1]
        a = k[frei][:, frei]
        u = np.zeros(basis.N)
        loesung, _ = _phasen_loesen(messung, a, kraft[frei], 11, False, f"p_{angabe}_")
        del a
        u[frei] = loesung
        ergebnis = _auswertung(konfiguration, aufbau, basis, u, messung)
        zeile: dict[str, Any] = {
            "name": args.name,
            "variante": angabe,
            "zusammenbau_s": zeit["wand_s"],
            "kerne": zeit["kerne"],
            "spitze_gb": zeit["spitze_gb"],
            "vorher_gb": zeit["vorher_gb"],
            "qpunkte": int(basis.X.shape[-1]),
            "nachgiebigkeit": float(kraft @ u),
            **ergebnis,
        }
        if bezug is None:
            bezug, k_bezug = zeile, k
        else:
            assert k_bezug is not None
            gleiche_struktur = np.array_equal(k.indptr, k_bezug.indptr) and np.array_equal(
                k.indices, k_bezug.indices
            )
            zeile["matrix_bitgleich"] = bool(
                gleiche_struktur and np.array_equal(k.data, k_bezug.data)
            )
            zeile["matrix_rel_max"] = float(abs(k - k_bezug).max() / abs(k_bezug).max())
            zeile["nachgiebigkeit_rel"] = zeile["nachgiebigkeit"] / bezug["nachgiebigkeit"] - 1
            zeile["auslastung_rel"] = zeile["auslastung"] / bezug["auslastung"] - 1
            zeile["gleicher_ort"] = zeile["tetraeder_max"] == bezug["tetraeder_max"]
            del k
        with (args.ordner / "zusammenbau.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(zeile) + "\n")
        print(json.dumps(zeile), flush=True)
    messung.ende()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    unter = parser.add_subparsers(dest="modus", required=True)
    z = unter.add_parser("zerlege")
    z.add_argument("--lauf", type=Path, required=True)
    z.add_argument("--ordner", type=Path, required=True)
    z.add_argument("--name", required=True)
    z.add_argument("--kante", type=float, default=None)
    z.add_argument("--pruefe", action="store_true")
    z.add_argument("--speichere", action="store_true")
    z.add_argument("--faeden", type=int, default=None, help="BilinearForm.nthreads")
    z.add_argument("--quadratur", type=int, default=None, help="intorder der Basis")
    z.add_argument("--mtype", type=int, choices=(11, 2), default=11, help="PARDISO-Matrixtyp")
    lo = unter.add_parser("loeser")
    lo.add_argument("--lauf", type=Path, required=True)
    lo.add_argument("--ordner", type=Path, required=True)
    lo.add_argument("--name", required=True)
    lo.add_argument("--variante", choices=("ref11", "spd2", "spd2_nd3"), required=True)
    zb = unter.add_parser("zusammenbau")
    zb.add_argument("--lauf", type=Path, required=True)
    zb.add_argument("--ordner", type=Path, required=True)
    zb.add_argument("--name", required=True)
    zb.add_argument("--varianten", nargs="+", required=True, help="<nthreads>:<intorder>")
    args = parser.parse_args()
    if args.modus == "zerlege":
        zerlege(args)
    elif args.modus == "zusammenbau":
        zusammenbau(args)
    else:
        loeser(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
