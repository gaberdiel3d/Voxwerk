"""P1-Vorkonditionierer fuer das P2-Tetraedersystem, zunaechst als Versuch."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl

from strukturoptimierer.validation.tetraeder_fe import (
    baue_basis,
    doflagen,
    flaechenlast,
    freiheitsgrade_in,
    quadernetz,
    steifigkeitsmatrix,
)


def _punktabbildung(von: np.ndarray, nach: np.ndarray) -> np.ndarray:
    indizes = {(*np.round(punkt, 10), i % 3): i for i, punkt in enumerate(nach)}
    try:
        return np.asarray(
            [indizes[(*np.round(punkt, 10), i % 3)] for i, punkt in enumerate(von)],
            dtype=np.int64,
        )
    except KeyError as fehler:
        raise ValueError("Die P1-Freiheitsgrade sind nicht im P2-Netz enthalten.") from fehler


def p1_vorkonditionierer(basis1, basis2, c_matrix, frei2, diagonal2, toleranz=1e-8):
    orte1, orte2 = doflagen(basis1), doflagen(basis2)
    abbildung = _punktabbildung(orte1, orte2)
    frei2 = np.asarray(frei2, dtype=np.int64)
    frei2_maske = np.zeros(basis2.N, dtype=bool)
    frei2_maske[frei2] = True
    frei1 = np.flatnonzero(frei2_maske[abbildung])
    uebertragung = sp.coo_matrix(
        (
            np.ones(basis1.N),
            (abbildung, np.arange(basis1.N, dtype=np.int64)),
        ),
        shape=(basis2.N, basis1.N),
    ).tocsr()[frei2][:, frei1]
    a1 = steifigkeitsmatrix(basis1, c_matrix).tocsr()[frei1][:, frei1]
    beginn = time.perf_counter()
    try:
        import pypardiso
    except ImportError:
        faktor = spl.splu(a1.tocsc())

        def loese1(r):
            return faktor.solve(r)

    else:
        faktor = pypardiso.PyPardisoSolver()
        faktor.factorize(a1)

        def loese1(r):
            return faktor.solve(a1, r)

    aufbau_s = time.perf_counter() - beginn

    def anwenden(r):
        grob = uebertragung @ (loese1(uebertragung.T @ r))
        return r / diagonal2 + grob

    return spl.LinearOperator((len(frei2), len(frei2)), matvec=anwenden), aufbau_s, a1.nnz


def loese_mit_p1(basis1, basis2, c_matrix, gesperrt2, kraft, toleranz=1e-8, maxiter=2000):
    matrix2 = steifigkeitsmatrix(basis2, c_matrix).tocsr()
    frei2 = np.setdiff1d(np.arange(basis2.N), gesperrt2)
    a2 = matrix2[frei2][:, frei2]
    b = kraft[frei2]
    m, aufbau_s, nnz1 = p1_vorkonditionierer(
        basis1, basis2, c_matrix, frei2, a2.diagonal(), toleranz
    )
    zaehler = {"n": 0}

    def mitzaehlen(_x):
        zaehler["n"] += 1

    beginn = time.perf_counter()
    u_frei, info = spl.cg(a2, b, M=m, rtol=toleranz, maxiter=maxiter, callback=mitzaehlen)
    loesen_s = time.perf_counter() - beginn
    u = np.zeros(basis2.N)
    u[frei2] = u_frei
    rest = float(np.linalg.norm(b - a2 @ u_frei) / np.linalg.norm(b))
    return {
        "verschiebung": u,
        "info": int(info),
        "krylov": zaehler["n"],
        "rest_relativ": rest,
        "aufbau_s": aufbau_s,
        "loesen_s": loesen_s,
        "nnz_p1": int(nnz1),
        "nnz_p2": int(a2.nnz),
    }


def selbsttest() -> None:
    knoten, tets = quadernetz((10.0, 10.0, 10.0), 2)
    basis1 = baue_basis(knoten, tets, 1)
    basis2 = baue_basis(knoten, tets, 2)
    c = np.eye(6) * 1000.0
    gesperrt = freiheitsgrade_in(basis2, doflagen(basis2)[:, 0] < 1e-9)
    kraft = flaechenlast(basis2, lambda x: x[0] > 10.0 - 1e-9, (10.0, 0.0, 0.0))
    ergebnis = loese_mit_p1(basis1, basis2, c, gesperrt, kraft)
    matrix2 = steifigkeitsmatrix(basis2, c).tocsr()
    frei2 = np.setdiff1d(np.arange(basis2.N), gesperrt)
    direkt = spl.splu(matrix2[frei2][:, frei2].tocsc()).solve(kraft[frei2])
    u_direkt = np.zeros(basis2.N)
    u_direkt[frei2] = direkt
    c_direkt = float(kraft @ u_direkt)
    c_p1 = float(kraft @ ergebnis["verschiebung"])
    relative = abs(c_p1 / c_direkt - 1.0)
    print(
        f"Selbsttest: Krylov={ergebnis['krylov']}, Rest={ergebnis['rest_relativ']:.3e}, "
        f"c-Differenz={relative:.3e}",
        flush=True,
    )
    if relative > 1e-7 or ergebnis["rest_relativ"] > 2e-8:
        raise RuntimeError("Der P1-Vorkonditionierer besteht den direkten Selbsttest nicht.")


def real(ordner: Path) -> None:
    from dataclasses import replace

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit

    wurzel = Path(__file__).resolve().parents[1]
    daten = np.load(ordner / "modell.npz")
    basis1 = baue_basis(daten["knoten"], daten["tets"], 1)
    basis2 = baue_basis(daten["knoten"], daten["tets"], 2)
    frei2 = daten["frei"]
    gesperrt2 = np.setdiff1d(np.arange(basis2.N), frei2)
    konf = replace(
        lies_konfiguration(wurzel / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)
    beginn = time.perf_counter()
    ergebnis = loese_mit_p1(basis1, basis2, c, gesperrt2, daten["kraft"])
    u_frei = ergebnis.pop("verschiebung")[frei2]
    np.save(ordner / "u_p1.npy", u_frei)
    ergebnis["gesamt_s"] = time.perf_counter() - beginn
    voll = np.zeros(basis2.N)
    voll[frei2] = u_frei
    ergebnis["nachgiebigkeit_Nmm"] = float(daten["kraft"] @ voll)
    (ordner / "p1.json").write_text(json.dumps(ergebnis, indent=2), encoding="utf-8")
    print(json.dumps(ergebnis, indent=2), flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 1 or sys.argv[1] == "selbsttest":
        selbsttest()
    elif sys.argv[1] == "real":
        real(Path(sys.argv[2]))
    else:
        raise ValueError("Aufruf: selbsttest oder real <ordner>")
