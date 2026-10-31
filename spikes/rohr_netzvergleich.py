"""Rohr als Kragarm: Gmsh (roh und mit Netgen-Gütesteigerung) gegen fTetWild.

Frage (Fortsetzung von `quader_netzvergleich.py`): Gmsh-c fällt am Bauteil bei feinerem Netz
um 9 %, fTetWild nicht, und die Gmsh-Netze haben Splitter. Liegt das an den Splittern oder
am Bauteil? Das Rohr hat gekrümmte Flächen und eine bekannte Lösung.

Die Haut entsteht wie im Programm: ein Vieleck mit N Seiten (Sehnenfehler wie bei der
OCC-Haut), mit Dreiecken fester Kantenlänge `SKIN_KANTE_MM`, unabhängig von der Netzgröße h.
Die Balkentheorie rechnet mit den Kennwerten des **Vielecks** (nicht des Kreises), Schub nach
Cowper für das Kreisrohr. Sie ist ein Maßstab auf etwa 1 bis 2 % (die volle Einspannung hält
die Querkontraktion fest), kein Bezug.

    python spikes/rohr_netzvergleich.py netze   <ordner> <h_mm>...   (fTetWild-Umgebung)
    python spikes/rohr_netzvergleich.py bewerte <ordner> <h_mm>...   (PARDISO-Umgebung)
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import gitter_tetraeder
import numpy as np
from quader_netzvergleich import _Ebene, _kante, _positiv_orientiert, _steifigkeit

R_AUSSEN, R_INNEN, LAENGE = 8.0, 5.0, 80.0
SEITEN = 24
SKIN_KANTE_MM = 2.0
KRAFT_N = -100.0
E_MODUL, QUERKONTRAKTION = 210_000.0, 0.3
VARIANTEN = {"ideal": 1e-3, "projekt": 1.0}


def _haut():
    """Regelmäßiges Gitter: SEITEN Ecken je Ring, Ringe im Abstand von etwa SKIN_KANTE_MM.

    (`subdivide_to_size` halbiert nur die langen Kanten und liefert dabei lange Splitter.)
    """
    import trimesh

    teilung = int(np.ceil(LAENGE / SKIN_KANTE_MM))
    winkel = 2.0 * np.pi * np.arange(SEITEN) / SEITEN
    x = np.linspace(0.0, LAENGE, teilung + 1)
    punkte, ring = [], {}
    for name, radius in (("aussen", R_AUSSEN), ("innen", R_INNEN)):
        for k, xk in enumerate(x):
            ring[name, k] = len(punkte)
            punkte.extend((xk, radius * np.cos(w), radius * np.sin(w)) for w in winkel)
    flaechen = []
    seite = np.arange(SEITEN)
    naechste = (seite + 1) % SEITEN
    for name in ("aussen", "innen"):
        for k in range(teilung):
            a, b = ring[name, k], ring[name, k + 1]
            flaechen += [(a + seite, a + naechste, b + seite)]
            flaechen += [(a + naechste, b + naechste, b + seite)]
    for k in (0, teilung):
        a, i = ring["aussen", k], ring["innen", k]
        flaechen += [(a + seite, a + naechste, i + seite)]
        flaechen += [(a + naechste, i + naechste, i + seite)]
    faces = np.concatenate([np.column_stack(f) for f in flaechen])
    haut = trimesh.Trimesh(np.asarray(punkte), faces, process=True)
    trimesh.repair.fix_normals(haut)
    return haut


def netze(ordner: Path, groessen: list[float]) -> None:
    import pytetwild

    ordner.mkdir(parents=True, exist_ok=True)
    haut = _haut()
    haut.export(ordner / "haut.stl")
    kreisrohr = np.pi * (R_AUSSEN**2 - R_INNEN**2) * LAENGE
    print(
        f"Haut: {len(haut.faces)} Dreiecke, dicht {haut.is_watertight}, "
        f"Volumen {haut.volume:.2f} mm3 (Kreisrohr {kreisrohr:.2f})"
    )
    for h in groessen:
        knoten, tets = pytetwild.tetrahedralize(
            np.asarray(haut.vertices, dtype=np.float64),
            np.asarray(haut.faces, dtype=np.int64),
            edge_length_abs=h,
            optimize=True,
            simplify=False,
            quiet=True,
        )
        np.savez(ordner / f"ftet_{_kante(h)}.npz", knoten=knoten, tets=tets)
        print(f"h = {h:g}: fTetWild {len(tets)} Tetraeder", flush=True)
        eigene_knoten, eigene_tets, _ = gitter_tetraeder.vernetze(ordner / "haut.stl", h)
        np.savez(ordner / f"gitter_{_kante(h)}.npz", knoten=eigene_knoten, tets=eigene_tets)
        print(f"h = {h:g}: Gitter {len(eigene_tets)} Tetraeder", flush=True)


def _vieleck_kennwerte() -> tuple[float, float]:
    """Fläche und Flächenträgheit I des Vieleckrings (Außen minus Innen), Formel von Gauss."""

    def kennwerte(radius: float) -> tuple[float, float]:
        w = 2.0 * np.pi * np.arange(SEITEN) / SEITEN
        x, y = radius * np.cos(w), radius * np.sin(w)
        x2, y2 = np.roll(x, -1), np.roll(y, -1)
        kreuz = x * y2 - x2 * y
        flaeche = 0.5 * kreuz.sum()
        traegheit = (kreuz * (y**2 + y * y2 + y2**2)).sum() / 12.0
        return abs(flaeche), abs(traegheit)

    a_aussen, i_aussen = kennwerte(R_AUSSEN)
    a_innen, i_innen = kennwerte(R_INNEN)
    return a_aussen - a_innen, i_aussen - i_innen


def _balkentheorie() -> dict[str, float]:
    flaeche, traegheit = _vieleck_kennwerte()
    schubmodul = E_MODUL / (2.0 * (1.0 + QUERKONTRAKTION))
    m = R_INNEN / R_AUSSEN
    nu = QUERKONTRAKTION
    kappa = (6.0 * (1 + nu) * (1 + m**2) ** 2) / (
        (7 + 6 * nu) * (1 + m**2) ** 2 + (20 + 12 * nu) * m**2
    )
    kraft = abs(KRAFT_N)
    biegung = kraft * LAENGE**3 / (3.0 * E_MODUL * traegheit)
    schub = kraft * LAENGE / (kappa * schubmodul * flaeche)
    return {
        "c_biegung": kraft * biegung,
        "c_mit_schub": kraft * (biegung + schub),
        "kappa": kappa,
        "flaeche": flaeche,
        "traegheit": traegheit,
    }


def _rechne(knoten: np.ndarray, tets: np.ndarray, toleranz: float) -> dict:
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        doflagen,
        flaechenlast_aus_auswahl,
        loese_tetraeder,
        randfacetten_nahe,
    )

    basis = baue_basis(knoten, _positiv_orientiert(knoten, tets), ordnung=2)
    orte = doflagen(basis)[::3]
    treffer = np.flatnonzero(_Ebene(0.0).abstand(orte) <= toleranz)
    gesperrt = np.sort(np.concatenate([3 * treffer + r for r in range(3)]))
    facetten = randfacetten_nahe(basis, _Ebene(LAENGE).abstand, toleranz)
    kraft = flaechenlast_aus_auswahl(basis, facetten, kraft_N=(0.0, KRAFT_N, 0.0))
    erg = loese_tetraeder(basis, _steifigkeit(), gesperrt, kraft, loeser="pardiso")
    return {"c": erg.nachgiebigkeit, "tets": int(len(tets)), "dof": int(basis.N)}


def _qualitaet(knoten: np.ndarray, tets: np.ndarray) -> dict[str, float]:
    a, b, c = (knoten[tets[:, i]] - knoten[tets[:, 0]] for i in (1, 2, 3))
    volumen = np.abs(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6.0
    quadrate = np.zeros(len(tets))
    for i in range(4):
        for j in range(i + 1, 4):
            quadrate += np.sum((knoten[tets[:, i]] - knoten[tets[:, j]]) ** 2, axis=1)
    q = 12.0 * (3.0 * volumen) ** (2.0 / 3.0) / quadrate
    return {"q_min": float(q.min()), "anteil_unter_0.1": float(np.mean(q < 0.1))}


def _gmsh(haut: Path, ziel: Path, h: float, netgen: bool) -> tuple[np.ndarray, np.ndarray]:
    """Wie `vernetze_tetraeder`, optional mit der Gütesteigerung von Netgen."""
    from strukturoptimierer.validation.gmsh import lies_msh_tetraeder, rufe_gmsh

    with tempfile.TemporaryDirectory(prefix="so_gmsh_") as ordner:
        skript = Path(ordner) / "volumen.geo"
        skript.write_text(
            f'Merge "{haut.resolve().as_posix()}";\nSurface Loop(1) = {{1}};\nVolume(1) = {{1}};\n',
            encoding="utf-8",
        )
        argumente = [str(skript), "-3", "-o", str(ziel.resolve()), "-format", "msh2"]
        argumente += ["-clmax", repr(h), "-v", "1"]
        if netgen:
            argumente.append("-optimize_netgen")
        rufe_gmsh(argumente, ordner)
    return lies_msh_tetraeder(ziel)


def bewerte(ordner: Path, groessen: list[float]) -> None:
    theorie = _balkentheorie()
    ergebnisse: dict[str, dict] = {"theorie": theorie}
    print(
        f"Balkentheorie (Vieleck, N = {SEITEN}): c Biegung {theorie['c_biegung']:.4f}, "
        f"mit Schub (Cowper kappa {theorie['kappa']:.3f}) {theorie['c_mit_schub']:.4f} N*mm"
    )
    haut = ordner / "haut.stl"
    for h in groessen:
        netze_h = {
            "gmsh": _gmsh(haut, ordner / f"gmsh_{_kante(h)}.msh", h, netgen=False),
            "gmsh_netgen": _gmsh(haut, ordner / f"gmshn_{_kante(h)}.msh", h, netgen=True),
        }
        for name, datei in (("fTetWild", "ftet"), ("gitter", "gitter")):
            pfad = ordner / f"{datei}_{_kante(h)}.npz"
            if pfad.is_file():
                daten = np.load(pfad)
                netze_h[name] = (daten["knoten"], daten["tets"])
        for mesher, (knoten, tets) in netze_h.items():
            qualitaet = _qualitaet(knoten, np.asarray(tets, dtype=np.int64))
            for name, tol in VARIANTEN.items():
                zeile = _rechne(knoten, tets, tol) | qualitaet
                zeile["verhaeltnis_zur_theorie"] = zeile["c"] / theorie["c_mit_schub"]
                ergebnisse[f"h{h:g}_{mesher}_{name}"] = zeile
                print(
                    f"h {h:4g}  {mesher:11s} {name:8s}: c = {zeile['c']:.4f}  "
                    f"/Theorie {zeile['verhaeltnis_zur_theorie']:.4f}  "
                    f"Tetraeder {zeile['tets']:6d}  q_min {zeile['q_min']:.3f}  "
                    f"q<0,1: {zeile['anteil_unter_0.1']:.2%}",
                    flush=True,
                )
        (ordner / "ergebnis.json").write_text(json.dumps(ergebnisse, indent=1), encoding="utf-8")


def main() -> int:
    modus, ordner = sys.argv[1], Path(sys.argv[2])
    groessen = [float(h) for h in sys.argv[3:]]
    if modus == "netze":
        netze(ordner, groessen)
    elif modus == "bewerte":
        bewerte(ordner, groessen)
    else:
        raise SystemExit(f"Unbekannter Modus '{modus}'.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
