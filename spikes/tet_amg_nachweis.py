"""Spike: CG mit AMG (pyamg) fuer den Tetraedernachweis statt SuperLU.

Frage: Traegt ein iterativer Loeser den Nachweis am fertigen Netz bei 1 mm
Voxelkante, wo SuperLU am Speicher scheitert ("Out of memory during gssv",
docs/arbeitsstand.md, 07.11.2026)? Gemessen werden Iterationen, Zeit,
Speicherspitze und die Abweichung von Nachgiebigkeit, Verschiebung und
Auslastung gegen SuperLU.

Ablauf: Der echte `nachweis_am_netz` laeuft auf `ergebnis.stl` des 1-mm-
Produktlaufs; `loese_tetraeder` wird durch eine Messhuelle ersetzt, die
dieselbe Matrix mit allen Varianten loest und die Loesungen merkt. Danach wird
die Auslastung mit denselben Funktionen wie in `am_netz.py` fuer jede Variante
nachgerechnet.

Aufruf (PowerShell), Mindestkante in mm als erstes Argument, `--ohne-superlu`
fuer den echten Fall:

    & C:/Users/<user>/miniforge3/envs/so/python.exe spikes/tet_amg_nachweis.py 4
    & C:/Users/<user>/miniforge3/envs/so/python.exe spikes/tet_amg_nachweis.py 2 --ohne-superlu

Die Speicherwache bricht bei mehr als 21 GB System ab (24-GB-Rechner).
"""

from __future__ import annotations

import dataclasses
import json
import os
import sys
import threading
import time
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "spikes"))
sys.path.insert(0, str(WURZEL / "src"))
import voxel_gegen_netz as v  # noqa: E402

GRENZE_GB = 21.0
ERGEBNIS = Path(
    r"C:\Users\<user>\AppData\Local\Temp\claude\693c3669d64484e7"
    r"\a75bae91-453a-4325-ad68-e98a3c337efc\scratchpad\produktlauf_b1n\ergebnis"
)
TOLERANZEN = (1e-6, 1e-8, 1e-10)

_beginn = time.perf_counter()
_phase = {"spitze_ws": 0.0, "spitze_sys": 0.0}


def _wache() -> None:
    while True:
        belegt, _ = v._system_belegt_gb()
        ws, _ = v._prozessspeicher_gb()
        _phase["spitze_ws"] = max(_phase["spitze_ws"], ws)
        _phase["spitze_sys"] = max(_phase["spitze_sys"], belegt)
        if belegt > GRENZE_GB:
            print(
                f"WACHE: System {belegt:.1f} GB > {GRENZE_GB}, Abbruch nach "
                f"{time.perf_counter() - _beginn:.0f} s",
                flush=True,
            )
            os._exit(3)
        time.sleep(0.2)


def _neue_phase() -> None:
    ws, _ = v._prozessspeicher_gb()
    _phase["spitze_ws"] = ws
    _phase["spitze_sys"] = v._system_belegt_gb()[0]


def _phase_spitze() -> tuple[float, float]:
    time.sleep(0.3)
    return _phase["spitze_ws"], _phase["spitze_sys"]


def main() -> None:
    mindestkante = float(sys.argv[1])
    mit_superlu = "--ohne-superlu" not in sys.argv
    b0, gesamt = v._system_belegt_gb()
    print(f"Start: System {b0:.2f} von {gesamt:.1f} GB belegt", flush=True)
    threading.Thread(target=_wache, daemon=True).start()

    import pyamg
    from scipy.sparse.linalg import norm as spnorm
    from scipy.sparse.linalg import splu

    import strukturoptimierer.validation.tetraeder_fe as tf
    from strukturoptimierer.fem.loeser import LOESER_KEIM, starrkoerpermoden
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.projekt import _lies
    from strukturoptimierer.validation import am_netz

    gemerkt: dict = {"loesungen": {}, "zahlen": {}}

    def messhuelle(basis, c_matrix, gesperrte_dofs, kraft, loeser="automatisch"):
        del loeser
        gemerkt["basis"] = basis
        zahlen = gemerkt["zahlen"]
        _neue_phase()
        t = time.perf_counter()
        k = tf.steifigkeitsmatrix(basis, c_matrix).tocsr()
        zahlen["zusammenbau_s"] = time.perf_counter() - t
        zahlen["zusammenbau_ws_gb"] = _phase_spitze()[0]
        n = basis.N
        gesperrt = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64))
        frei = np.setdiff1d(np.arange(n), gesperrt)
        zahlen.update(ndof=n, frei=int(frei.size), nnz_k=int(k.nnz))
        print(
            f"  N={n}, frei={frei.size}, nnz={k.nnz}, Zusammenbau {zahlen['zusammenbau_s']:.1f} s"
        )

        # Zuordnung der Dofs: je Punkt x, y, z hintereinander, am selben Ort.
        orte = tf.doflagen(basis)
        zahlen["dof_orte_gleich"] = bool(
            np.array_equal(orte[0::3], orte[1::3]) and np.array_equal(orte[0::3], orte[2::3])
        )
        moden = starrkoerpermoden(orte[0::3])
        # K B ~ 0 ohne Lager, je Spalte relativ zu ||K|| ||B||.
        knorm = float(spnorm(k))
        kb = k @ moden
        zahlen["kb_rel"] = [
            float(np.linalg.norm(kb[:, j]) / (knorm * np.linalg.norm(moden[:, j])))
            for j in range(6)
        ]
        # Gegenprobe: dieselben Moden in Blockordnung (erst alle x, dann alle
        # y, dann alle z) -- so saehe eine falsche Zuordnung aus.
        falsch = moden.reshape(n // 3, 3, 6).transpose(1, 0, 2).reshape(n, 6)
        kf = k @ falsch
        zahlen["kb_rel_falsch"] = [
            float(np.linalg.norm(kf[:, j]) / (knorm * np.linalg.norm(falsch[:, j])))
            for j in range(6)
        ]
        del kf
        print(f"  Dof-Orte gleich: {zahlen['dof_orte_gleich']}, |KB|/|K||B| = {zahlen['kb_rel']}")

        a = k[frei][:, frei].tocsr()
        del k, kb
        b = np.asarray(kraft, dtype=np.float64)[frei]
        bf = np.ascontiguousarray(moden[frei])
        f_voll = np.asarray(kraft, dtype=np.float64)

        def voll(uf):
            u = np.zeros(n)
            u[frei] = uf
            return u

        # AMG-Aufbau, wie AmgLoeser (Keim gesetzt), Standardparameter von pyamg.
        _neue_phase()
        t = time.perf_counter()
        zustand = np.random.get_state()  # noqa: NPY002
        try:
            np.random.seed(LOESER_KEIM)  # noqa: NPY002
            ml = pyamg.smoothed_aggregation_solver(a, B=bf)
        finally:
            np.random.set_state(zustand)  # noqa: NPY002
        zahlen["amg_aufbau_s"] = time.perf_counter() - t
        zahlen["amg_aufbau_ws_gb"] = _phase_spitze()[0]
        zahlen["amg_ebenen"] = [int(e.A.shape[0]) for e in ml.levels]
        zahlen["amg_operatorkomplexitaet"] = float(ml.operator_complexity())
        print(
            f"  AMG-Aufbau {zahlen['amg_aufbau_s']:.1f} s, Ebenen {zahlen['amg_ebenen']}",
            flush=True,
        )

        for tol in TOLERANZEN:
            verlauf: list[float] = []
            _neue_phase()
            t = time.perf_counter()
            uf = np.asarray(ml.solve(b, tol=tol, accel="cg", maxiter=2000, residuals=verlauf))
            dauer = time.perf_counter() - t
            rest = float(np.linalg.norm(a @ uf - b) / np.linalg.norm(b))
            name = f"amg_{tol:g}"
            gemerkt["loesungen"][name] = voll(uf)
            zahlen[name] = {
                "iterationen": len(verlauf) - 1,
                "s": dauer,
                "residuum": rest,
                "ws_gb": _phase_spitze()[0],
                "c": float(f_voll @ voll(uf)),
            }
            print(f"  {name}: {zahlen[name]}", flush=True)
        del ml

        if mit_superlu:
            _neue_phase()
            t = time.perf_counter()
            lu = splu(a.tocsc())
            uf = lu.solve(b)
            dauer = time.perf_counter() - t
            del lu
            gemerkt["loesungen"]["superlu"] = voll(uf)
            zahlen["superlu"] = {
                "s": dauer,
                "residuum": float(np.linalg.norm(a @ uf - b) / np.linalg.norm(b)),
                "ws_gb": _phase_spitze()[0],
                "c": float(f_voll @ voll(uf)),
            }
            print(f"  superlu: {zahlen['superlu']}", flush=True)

        u = gemerkt["loesungen"]["superlu" if mit_superlu else f"amg_{TOLERANZEN[-1]:g}"]
        return tf.TetErgebnis(
            verschiebung=u,
            nachgiebigkeit=float(f_voll @ u),
            ndof=int(n),
            anzahl_tetraeder=int(basis.mesh.t.shape[1]),
            loeser="messhuelle",
            iterationen=None,
            residuum=None,
        )

    tf.loese_tetraeder = messhuelle

    konf = dataclasses.replace(
        _lies(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=None)
    _neue_phase()
    nachweis = am_netz.nachweis_am_netz(
        aufbau.aufgabe,
        konf,
        aufbau.system,
        ERGEBNIS / "ergebnis.stl",
        nachgiebigkeit_entwurf=None,
        nachgiebigkeit_voxel=None,
        auslastung_voxel=None,
        mindestkante_mm=mindestkante,
        melde=print,
    )
    print(nachweis.als_text(), flush=True)

    # Auslastung je Variante, mit denselben Funktionen wie in `nachweis_am_netz`.
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.strength.versagen import auslastung
    from strukturoptimierer.validation.festigkeit_netz import (
        glaette_im_radius,
        tetmittelpunkte,
        tetspannungen,
        tetvolumen,
    )

    basis = gemerkt["basis"]
    h = aufbau.aufgabe.gitter.h_mm
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)
    mitten, volumen = tetmittelpunkte(basis), tetvolumen(basis)
    bewertbar = ~am_netz._ausgenommen_um_auswahl(
        konf, aufbau.system, mitten, zone_mm=am_netz.ausnahmezone_mm(h)
    )
    zahlen = gemerkt["zahlen"]
    for name, u in gemerkt["loesungen"].items():
        roh = auslastung(tetspannungen(basis, u, c), aufbau.aufgabe.material)
        geglaettet = glaette_im_radius(roh, mitten, volumen, radius_mm=h)
        zahlen.setdefault(name, {})["auslastung"] = float(np.max(geglaettet[bewertbar]))

    bezug = "superlu" if mit_superlu else f"amg_{TOLERANZEN[-1]:g}"
    u_ref = gemerkt["loesungen"][bezug]
    for name, u in gemerkt["loesungen"].items():
        z = zahlen[name]
        z["du_rel"] = float(np.max(np.abs(u - u_ref)) / np.max(np.abs(u_ref)))
        z["dc_rel"] = z["c"] / zahlen[bezug]["c"] - 1.0
        z["dausl_rel"] = z["auslastung"] / zahlen[bezug]["auslastung"] - 1.0
    zahlen.update(
        mindestkante_mm=mindestkante,
        tetraeder=nachweis.tetraeder,
        bezug=bezug,
        gesamt_s=time.perf_counter() - _beginn,
        spitze_sys_gb=_phase["spitze_sys"],
        spitze_prozess_gb=v._prozessspeicher_gb()[1],
    )
    for name in gemerkt["loesungen"]:
        z = zahlen[name]
        print(
            f"  {name}: Auslastung {z['auslastung']:.8g}, dc {z['dc_rel']:+.2e}, "
            f"dAuslastung {z['dausl_rel']:+.2e}, du {z['du_rel']:.2e}",
            flush=True,
        )
    print("@@" + json.dumps(zahlen, default=lambda o: o.item()), flush=True)


if __name__ == "__main__":
    main()
