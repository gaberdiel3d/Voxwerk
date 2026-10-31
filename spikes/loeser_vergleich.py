"""Dieselbe Nachweismatrix mit mehreren direkten Lösern berechnen.

Modi:
  python spikes/loeser_vergleich.py bereite <stl> <kante> <ordner>
  python spikes/loeser_vergleich.py superlu <ordner>
  python spikes/loeser_vergleich.py extern <pardiso|cholmod> <ordner>
  python spikes/loeser_vergleich.py bewerte <ordner> <u.npy> [name]

Die externen Modi brauchen nur NumPy, SciPy und psutil sowie den jeweiligen
Löser, aber nicht das Projekt. So bleiben MKL und CHOLMOD aus `so` heraus.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def _spitze_mb() -> float:
    import psutil

    return float(psutil.Process().memory_info().peak_wset) / 1e6


def _schreibe_messung(ordner: Path, name: str, **werte) -> None:
    (ordner / f"{name}.json").write_text(json.dumps(werte, indent=2), encoding="utf-8")
    print(f"{name}: {json.dumps(werte)}", flush=True)


def bereite(stl: Path, kante: float, ordner: Path) -> None:
    from dataclasses import replace

    import scipy.sparse as sp

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.validation import am_netz as an
    from strukturoptimierer.validation.gmsh import lies_msh_tetraeder, vernetze_tetraeder
    from strukturoptimierer.validation.netz_vergroebern import vergroebere_fuer_nachweis
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, steifigkeitsmatrix

    ordner.mkdir(parents=True, exist_ok=True)
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    h = aufbau.aufgabe.gitter.h_mm
    beginn = time.perf_counter()
    netzordner = ordner / "netz"
    netzordner.mkdir(exist_ok=True)
    vorbereitet = vergroebere_fuer_nachweis(stl, netzordner / "haut.stl", kante)
    msh = vernetze_tetraeder(vorbereitet.pfad, netzordner / "netz.msh", kante)
    knoten, tets = lies_msh_tetraeder(msh)
    basis = baue_basis(knoten, tets, 2)
    gesperrt, lasten = an.randbedingungen_am_netz(konf, aufbau.system, basis, h)
    if len(lasten) != 1:
        raise ValueError("Der Vergleich erwartet momentan genau einen Lastfall.")
    kraft = lasten[min(lasten)]
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)
    matrix = steifigkeitsmatrix(basis, c).tocsr()
    frei = np.setdiff1d(np.arange(basis.N), gesperrt)
    a = matrix[frei][:, frei]
    b = kraft[frei]
    sp.save_npz(ordner / "matrix.npz", a)
    np.save(ordner / "rechte_seite.npy", b)
    np.savez(
        ordner / "modell.npz",
        knoten=knoten,
        tets=tets,
        kraft=kraft,
        frei=frei,
        kante=kante,
    )
    _schreibe_messung(
        ordner,
        "datensatz",
        kante_mm=kante,
        tetraeder=len(tets),
        freiheitsgrade=int(basis.N),
        frei=int(len(frei)),
        nichtnullen=int(a.nnz),
        sekunden=time.perf_counter() - beginn,
        spitze_mb=_spitze_mb(),
    )


def bereite_voxel(dichtedatei: Path, ordner: Path) -> None:
    from dataclasses import replace

    import scipy.sparse as sp

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.fem.operator import simp_skalierung
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.optimize.lauf import baue_funktionale

    ordner.mkdir(parents=True, exist_ok=True)
    beginn = time.perf_counter()
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    f = baue_funktionale(aufbau.aufgabe)
    dichte = np.load(dichtedatei)["dichte"]
    matrix = f.operator.zusammenbauen(simp_skalierung(dichte))
    kraft = f.lastfaelle[0].kraft_N
    sp.save_npz(ordner / "matrix.npz", matrix)
    np.save(ordner / "rechte_seite.npy", kraft)
    np.savez(
        ordner / "modell.npz",
        kraft=kraft,
        koordinaten=aufbau.aufgabe.gitter.knotenkoordinaten(),
        voxel=aufbau.aufgabe.gitter.nel,
    )
    _schreibe_messung(
        ordner,
        "datensatz",
        voxel=int(aufbau.aufgabe.gitter.nel),
        freiheitsgrade=int(matrix.shape[0]),
        nichtnullen=int(matrix.nnz),
        sekunden=time.perf_counter() - beginn,
        spitze_mb=_spitze_mb(),
    )


def extern(name: str, ordner: Path) -> None:
    import scipy.sparse as sp
    import scipy.sparse.linalg as spl

    beginn = time.perf_counter()
    a = sp.load_npz(ordner / "matrix.npz").tocsc()
    b = np.load(ordner / "rechte_seite.npy")
    faktor_sekunden = 0.0
    if name == "superlu":
        t = time.perf_counter()
        faktor = spl.splu(a)
        faktor_sekunden = time.perf_counter() - t
        t = time.perf_counter()
        u = faktor.solve(b)
        loese_sekunden = time.perf_counter() - t
    elif name == "pardiso":
        import pypardiso

        t = time.perf_counter()
        u = pypardiso.spsolve(a, b)
        loese_sekunden = time.perf_counter() - t
    elif name == "cholmod":
        from sksparse import cholmod

        t = time.perf_counter()
        faktor = cholmod.cho_factor(a, order="amd", lower=True, supernodal_mode="simplicial")
        faktor_sekunden = time.perf_counter() - t
        t = time.perf_counter()
        u = faktor.solve(b)
        loese_sekunden = time.perf_counter() - t
    elif name == "amg":
        from strukturoptimierer.fem.loeser import AmgLoeser, starrkoerpermoden

        koordinaten = np.load(ordner / "modell.npz")["koordinaten"]
        t = time.perf_counter()
        loeser = AmgLoeser(a, starrkoerpermoden(koordinaten))
        u = loeser.solve(b)
        loese_sekunden = time.perf_counter() - t
    else:
        raise ValueError(f"Unbekannter Löser '{name}'.")
    u = np.asarray(u, dtype=np.float64).ravel()
    rest = float(np.linalg.norm(b - a @ u) / np.linalg.norm(b))
    np.save(ordner / f"u_{name}.npy", u)
    werte = {}
    if name == "amg":
        werte["krylov"] = loeser.iterationen
    _schreibe_messung(
        ordner,
        name,
        faktor_sekunden=faktor_sekunden,
        loese_sekunden=loese_sekunden,
        gesamt_sekunden=time.perf_counter() - beginn,
        rest_relativ=rest,
        spitze_mb=_spitze_mb(),
        **werte,
    )


def bewerte(ordner: Path, loesung: Path, name: str) -> None:
    from dataclasses import replace

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.strength.auswertung import NACHBARLAGEN
    from strukturoptimierer.strength.versagen import auslastung
    from strukturoptimierer.validation import am_netz as an
    from strukturoptimierer.validation.festigkeit_netz import (
        glaette_im_radius,
        tetmittelpunkte,
        tetspannungen,
        tetvolumen,
    )
    from strukturoptimierer.validation.tetraeder_fe import baue_basis

    daten = np.load(ordner / "modell.npz")
    basis = baue_basis(daten["knoten"], daten["tets"], 2)
    u = np.zeros(basis.N)
    u[daten["frei"]] = np.load(loesung)
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    aufgabe = aufbau.aufgabe
    h = aufgabe.gitter.h_mm
    c = steifigkeit(aufgabe.material.steifigkeit)
    spannungen = tetspannungen(basis, u, c)
    mitten = tetmittelpunkte(basis)
    volumen = tetvolumen(basis)
    roh = auslastung(spannungen, aufgabe.material)
    geglaettet = glaette_im_radius(roh, mitten, volumen, radius_mm=h)
    bewertbar = ~an._ausgenommen_um_auswahl(
        konf, aufbau.system, mitten, zone_mm=(NACHBARLAGEN + 1) * h
    )
    roh_index = int(np.argmax(np.where(bewertbar, roh, -np.inf)))
    glatt_index = int(np.argmax(np.where(bewertbar, geglaettet, -np.inf)))
    _schreibe_messung(
        ordner,
        f"bewertung_{name}",
        nachgiebigkeit=float(daten["kraft"] @ u),
        auslastung=float(geglaettet[glatt_index]),
        auslastung_roh=float(roh[roh_index]),
        ort_roh=mitten[roh_index].tolist(),
        ort_geglaettet=mitten[glatt_index].tolist(),
        bewertbar_anzahl=int(np.count_nonzero(bewertbar)),
        gesperrt_anzahl=int(basis.N - len(daten["frei"])),
        kraft_summe=daten["kraft"].reshape(-1, 3).sum(axis=0).tolist(),
        endlich=bool(np.all(np.isfinite(u))),
    )


def bewerte_voxel(ordner: Path, loesung: Path, name: str) -> None:
    kraft = np.load(ordner / "modell.npz")["kraft"]
    u = np.load(loesung)
    _schreibe_messung(
        ordner,
        f"bewertung_{name}",
        nachgiebigkeit=float(kraft @ u),
        endlich=bool(np.all(np.isfinite(u))),
    )


def main() -> int:
    modus = sys.argv[1]
    if modus == "bereite":
        bereite(Path(sys.argv[2]), float(sys.argv[3]), Path(sys.argv[4]))
    elif modus == "bereite_voxel":
        bereite_voxel(Path(sys.argv[2]), Path(sys.argv[3]))
    elif modus in ("superlu", "pardiso", "cholmod", "amg"):
        extern(modus, Path(sys.argv[2]))
    elif modus == "extern":
        extern(sys.argv[2], Path(sys.argv[3]))
    elif modus == "bewerte":
        bewerte(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
    elif modus == "bewerte_voxel":
        bewerte_voxel(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
    else:
        raise ValueError(f"Unbekannter Modus '{modus}'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
