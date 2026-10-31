"""Was legt die Randbedingungsregel auf zwei Netzen derselben Haut tatsächlich fest?

Je Netz (`name=netz.npz`) und Toleranz:

- Volumen und Randfläche des Netzes,
- Lager: gesperrte Knoten insgesamt und davon auf dem Rand, Fläche der Randfacetten
  im Band um die Lagerauswahl,
- Last: Fläche der Randfacetten im Band um die Lastauswahl,
- Elementqualität (Kantenmaß q = 12 (3V)^(2/3) / Summe der Kantenquadrate, 1 = regulär).

Mit `--rand` wird zusätzlich gerechnet, wenn nur Knoten auf dem Rand gesperrt werden
(statt aller Knoten im Band).

Aufruf (Umgebung mit pypardiso):
    python spikes/netz_diagnose.py <ausgabe.json> <toleranz_mm,...> [--rand] <name=netz.npz>...
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def _tetraedervolumen(knoten: np.ndarray, tets: np.ndarray) -> np.ndarray:
    a, b, c = (knoten[tets[:, i]] - knoten[tets[:, 0]] for i in (1, 2, 3))
    return np.einsum("ij,ij->i", a, np.cross(b, c)) / 6.0


def _qualitaet(knoten: np.ndarray, tets: np.ndarray) -> np.ndarray:
    volumen = np.abs(_tetraedervolumen(knoten, tets))
    quadrate = np.zeros(len(tets))
    for i in range(4):
        for j in range(i + 1, 4):
            quadrate += np.sum((knoten[tets[:, i]] - knoten[tets[:, j]]) ** 2, axis=1)
    return 12.0 * (3.0 * volumen) ** (2.0 / 3.0) / quadrate


def _flaeche(basis, facetten: np.ndarray) -> float:
    ecken = basis.mesh.p[:, basis.mesh.facets[:, facetten]]
    kreuz = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0], axis=0)
    return float(0.5 * np.linalg.norm(kreuz, axis=0).sum())


def main() -> int:
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl, baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.validation import am_netz as an
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        doflagen,
        loese_tetraeder,
        randfacetten_nahe,
    )

    argumente = [a for a in sys.argv[1:] if a != "--rand"]
    rechne_rand = "--rand" in sys.argv[1:]
    ziel = Path(argumente[0])
    toleranzen = [float(t) for t in argumente[1].split(",")]
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    c = steifigkeit(aufbau.aufgabe.material.steifigkeit)

    ergebnisse: dict[str, dict] = {}
    for angabe in argumente[2:]:
        name, _, pfad = angabe.partition("=")
        daten = np.load(pfad)
        knoten = np.asarray(daten["knoten"], dtype=np.float64)
        tets = np.array(daten["tets"], dtype=np.int64)
        negativ = _tetraedervolumen(knoten, tets) < 0.0
        tets[negativ, 1], tets[negativ, 2] = tets[negativ, 2].copy(), tets[negativ, 1].copy()
        basis = baue_basis(knoten, tets, ordnung=an.ORDNUNG)

        q = _qualitaet(knoten, tets)
        rand = basis.mesh.boundary_facets()
        randknoten = np.unique(basis.get_dofs(rand).all() // 3)
        kopf = {
            "tets": int(len(tets)),
            "volumen_mm3": float(_tetraedervolumen(knoten, tets).sum()),
            "randflaeche_mm2": _flaeche(basis, rand),
            "q_min": float(q.min()),
            "q_p1": float(np.percentile(q, 1)),
            "q_mittel": float(q.mean()),
            "anteil_q_unter_0.1": float(np.mean(q < 0.1)),
        }
        print(
            f"{name}: {kopf['tets']} Tetraeder, V = {kopf['volumen_mm3']:.1f} mm3, "
            f"Randfläche {kopf['randflaeche_mm2']:.1f} mm2, q min {kopf['q_min']:.3f}, "
            f"p1 {kopf['q_p1']:.3f}, mittel {kopf['q_mittel']:.3f}, "
            f"Anteil q<0,1: {kopf['anteil_q_unter_0.1']:.2%}",
            flush=True,
        )
        ergebnisse[f"{name}_netz"] = kopf

        punkte = doflagen(basis)[::3]
        for toleranz in toleranzen:
            zeile: dict = {"toleranz_mm": toleranz}
            for rolle, liste in (("lager", konf.lager), ("last", konf.kraefte)):
                for ang in liste:
                    auswahl = _flaechenauswahl(
                        ang.auswahl,
                        ang.name,
                        aufbau.system,
                        "Das Lager" if rolle == "lager" else "Die Kraft",
                    )
                    im_band = np.flatnonzero(auswahl.abstand(punkte) <= toleranz)
                    facetten = randfacetten_nahe(basis, auswahl.abstand, toleranz)
                    zeile[f"{rolle}_{ang.name}"] = {
                        "knoten_im_band": int(im_band.size),
                        "davon_auf_dem_rand": int(np.isin(im_band, randknoten).sum()),
                        "randfacetten": int(facetten.size),
                        "randflaeche_mm2": _flaeche(basis, facetten),
                    }
            print(f"  Toleranz {toleranz:g}: {json.dumps(zeile)}", flush=True)
            if rechne_rand:
                t0 = time.perf_counter()
                gesperrt, lasten = an.randbedingungen_am_netz(konf, aufbau.system, basis, toleranz)
                nur_rand = np.unique(gesperrt // 3)
                nur_rand = nur_rand[np.isin(nur_rand, randknoten)]
                gesperrt_rand = np.sort(np.concatenate([3 * nur_rand + r for r in range(3)]))
                kraft = lasten[min(lasten)]
                alle = loese_tetraeder(basis, c, gesperrt, kraft, loeser="pardiso")
                rand_erg = loese_tetraeder(basis, c, gesperrt_rand, kraft, loeser="pardiso")
                zeile["c_alle_knoten"] = alle.nachgiebigkeit
                zeile["c_nur_randknoten"] = rand_erg.nachgiebigkeit
                zeile["gesperrt_alle"] = int(gesperrt.size)
                zeile["gesperrt_nur_rand"] = int(gesperrt_rand.size)
                print(
                    f"  {name} Toleranz {toleranz:g}: c alle Knoten {alle.nachgiebigkeit:.4f} "
                    f"({gesperrt.size} dof), nur Randknoten {rand_erg.nachgiebigkeit:.4f} "
                    f"({gesperrt_rand.size} dof)  ({time.perf_counter() - t0:.0f} s)",
                    flush=True,
                )
            ergebnisse[f"{name}_tol{toleranz:g}"] = zeile
            ziel.write_text(json.dumps(ergebnisse, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
