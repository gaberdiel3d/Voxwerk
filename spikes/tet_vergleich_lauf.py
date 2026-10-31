"""Variante A gegen Variante B am echten Bauteil.

Versuchszweig `versuch/tetraeder`.

* A: Entwurf und FE auf dem Voxelgitter (heute)
* B: Entwurf auf dem Voxelgitter, FE auf einem körperangepassten
     Tetraedernetz mit quadratischen Ansätzen (Hybrid)

Gleiche Aufgabe, gleiche Entwurfskette, gleicher Überhangfilter. Verglichen
wird die Zeit je Iteration und der Verlauf der Nachgiebigkeit.

Aufruf: python spikes/tet_vergleich_lauf.py <voxel_mm> <tet_mm> <iterationen> <A|B|AB>
        [dichte.npz] [--festigkeit]
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def tetraedernetz(step: Path, groesse: float):
    from strukturoptimierer.validation.gmsh import _startbefehl, finde_gmsh, lies_msh_tetraeder

    with tempfile.TemporaryDirectory() as ordner:
        msh = Path(ordner) / "voll.msh"
        lauf = subprocess.run(
            [
                *_startbefehl(finde_gmsh()),
                str(step),
                "-3",
                "-format",
                "msh2",
                "-clmax",
                str(groesse),
                "-clmin",
                str(groesse * 0.5),
                "-nopopup",
                "-o",
                str(msh),
            ],
            capture_output=True,
            text=True,
            timeout=1800,
            check=False,
        )
        if lauf.returncode != 0 or not msh.exists():
            raise RuntimeError(f"gmsh: {lauf.stderr[:150]}")
        return lies_msh_tetraeder(msh)


def lauf_a(aufgabe, iterationen):
    from strukturoptimierer.optimize import Konstanten
    from strukturoptimierer.optimize.lauf import fuehre_lauf_aus

    t = time.perf_counter()
    lauf = fuehre_lauf_aus(
        aufgabe, konstanten=Konstanten(max_iterationen=iterationen), mit_festigkeit=False
    )
    return time.perf_counter() - t, lauf.ergebnis


def lauf_b(aufgabe, aufbau, konfiguration, groesse, iterationen, ablage=None, mit_festigkeit=False):
    from strukturoptimierer.optimize import Konstanten
    from strukturoptimierer.optimize.lauf import baue_entwurfskette
    from strukturoptimierer.optimize.schleife import optimiere
    from strukturoptimierer.optimize.tetfunktionale import baue_tetfunktionale
    from strukturoptimierer.validation.am_netz import randbedingungen_am_netz
    from strukturoptimierer.validation.tetraeder_fe import baue_basis

    t0 = time.perf_counter()
    knoten_cad, tet = tetraedernetz(Path(konfiguration.bauraum_datei), groesse)
    knoten = aufbau.system.punkt_hin(knoten_cad)
    print(
        f"  Tetraedernetz {groesse} mm: {len(tet)} Tetraeder, {len(knoten)} Knoten "
        f"({time.perf_counter() - t0:.0f} s)",
        flush=True,
    )

    t0 = time.perf_counter()
    basis = baue_basis(knoten, tet, 2)
    gesperrt, lasten = randbedingungen_am_netz(
        konfiguration, aufbau.system, basis, aufgabe.gitter.h_mm
    )
    print(
        f"  Randbedingungen: {gesperrt.size} gesperrte Freiheitsgrade "
        f"({time.perf_counter() - t0:.0f} s)",
        flush=True,
    )

    t0 = time.perf_counter()
    kette = baue_entwurfskette(aufgabe)
    f = baue_tetfunktionale(
        aufgabe,
        kette,
        knoten,
        tet,
        gesperrt,
        lasten,
        suche_grob=True,
        warmstart=True,
        mit_festigkeit=mit_festigkeit,
    )
    print(
        f"  Operator und Abbildung: {f.tetoperator.ndof} Freiheitsgrade "
        f"({time.perf_counter() - t0:.0f} s)",
        flush=True,
    )

    t = time.perf_counter()
    ergebnis = optimiere(
        f,
        ziel_volumenanteil=aufgabe.ziel.verbleibender_anteil,
        # 0 heisst: die Voreinstellung des Programms (hoechstens 150, mit Abbruchfenster).
        konstanten=Konstanten() if iterationen == 0 else Konstanten(max_iterationen=iterationen),
        rueckmeldung=lambda z: print(
            f"    {z.iteration:3d}  c = {z.nachgiebigkeit:10.4f}  V = {z.volumenanteil:.4f}  "
            f"{z.sekunden:6.1f} s",
            flush=True,
        ),
    )
    if ablage is not None:
        np.savez(
            ablage,
            dichte=ergebnis.dichte,
            nachgiebigkeit=ergebnis.nachgiebigkeit,
            iterationen=ergebnis.iterationen,
        )
        print(f"  Dichtefeld abgelegt: {ablage}", flush=True)
    return time.perf_counter() - t, ergebnis


def main() -> int:
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    voxel, tet, n, welche = float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=voxel
    )
    t = time.perf_counter()
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    aufgabe = aufbau.aufgabe
    print(
        f"Voxel {voxel} mm: {aufgabe.gitter.nel} Elemente, {aufgabe.zonen.n_aktiv} Variablen "
        f"(Aufbau {time.perf_counter() - t:.0f} s)\n",
        flush=True,
    )

    if "A" in welche:
        print("== A: Voxel-FE ==", flush=True)
        dauer, e = lauf_a(aufgabe, n)
        z = e.protokoll
        print(
            f"  {n} Iterationen in {dauer:.0f} s = {dauer / n:.1f} s je Iteration, "
            f"c: {z[0].nachgiebigkeit:.4f} -> {z[-1].nachgiebigkeit:.4f}\n",
            flush=True,
        )
    if "B" in welche:
        argumente = sys.argv[5:]
        mit_festigkeit = "--festigkeit" in argumente
        ablage = next((a for a in argumente if a != "--festigkeit"), None)
        print(f"== B: Tetraeder-FE {tet} mm P2 ==", flush=True)
        dauer, e = lauf_b(aufgabe, aufbau, konf, tet, n, ablage, mit_festigkeit=mit_festigkeit)
        z = e.protokoll
        gefahren = len(z)
        print(
            f"  {gefahren} Iterationen in {dauer:.0f} s = {dauer / gefahren:.1f} s je Iteration, "
            f"c: {z[0].nachgiebigkeit:.4f} -> {z[-1].nachgiebigkeit:.4f} ({e.abbruchgrund})",
            flush=True,
        )
        if e.festigkeit:
            print(
                f"  Festigkeit: G = {max(w.wert for w in e.festigkeit):.5f}, "
                f"hoechste = {max(w.hoechste for w in e.festigkeit):.5f}",
                flush=True,
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
