"""Unabhängiger Nachweis mit wählbarer Haut und adaptivem P2-Volumennetz.

Aufruf: python spikes/nachweis_adaptiv.py <ergebnis.stl> [min_mm] [max_mm] [haut_mm]

Eine 3-mm-Lösung liefert den Verfeinerungsindikator. Nachgiebigkeit und
Festigkeit werden erst am adaptiven Netz ausgewertet. Der bisherige Nachweis
bleibt unverändert.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]


def main() -> int:
    import scipy.sparse.linalg as spl

    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.strength.auswertung import NACHBARLAGEN
    from strukturoptimierer.strength.versagen import auslastung
    from strukturoptimierer.validation import am_netz as an
    from strukturoptimierer.validation.adaptive_netz import (
        Netzgroessen,
        schreibe_gmsh_pos,
        zielkanten_aus_auslastung,
    )
    from strukturoptimierer.validation.festigkeit_netz import (
        glaette_im_radius,
        tetmittelpunkte,
        tetspannungen,
        tetvolumen,
    )
    from strukturoptimierer.validation.gmsh import (
        lies_msh_tetraeder,
        vernetze_tetraeder,
        vernetze_tetraeder_adaptiv,
    )
    from strukturoptimierer.validation.netz_vergroebern import vergroebere_fuer_nachweis
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, steifigkeitsmatrix

    stl = Path(sys.argv[1])
    min_kante = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    max_kante = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
    haut_kante = float(sys.argv[4]) if len(sys.argv) > 4 else min_kante
    konfig_netz = Netzgroessen(min_kante_mm=min_kante, max_kante_mm=max_kante)
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    aufgabe = aufbau.aufgabe
    h = aufgabe.gitter.h_mm
    c_matrix = steifigkeit(aufgabe.material.steifigkeit)
    gewichte = {k.lastfall: 1.0 for k in konf.kraefte}

    def zeit(name, funktion):
        beginn = time.perf_counter()
        wert = funktion()
        print(f"{name}: {time.perf_counter() - beginn:.1f} s", flush=True)
        return wert

    def bereite_netz(groesse, ordner, adaptiv=False, pos=None):
        haut = haut_kante if adaptiv else groesse
        v = zeit(
            f"Oberflaeche {haut:g} mm",
            lambda: vergroebere_fuer_nachweis(stl, Path(ordner) / f"haut_{haut:g}.stl", haut),
        )
        print(f"  {v.als_text()}", flush=True)
        if adaptiv:
            msh = zeit(
                "Gmsh adaptiv",
                lambda: vernetze_tetraeder_adaptiv(
                    v.pfad, Path(ordner) / "adaptiv.msh", pos, min_kante, max_kante
                ),
            )
        else:
            msh = zeit(
                f"Gmsh {groesse:g} mm",
                lambda: vernetze_tetraeder(v.pfad, Path(ordner) / "grob.msh", groesse),
            )
        knoten, tets = zeit("MSH lesen", lambda: lies_msh_tetraeder(msh))
        basis = zeit("P2 Basis", lambda: baue_basis(knoten, tets, 2))
        gesperrt, lasten = zeit(
            "Randbedingungen",
            lambda: an.randbedingungen_am_netz(konf, aufbau.system, basis, h),
        )
        return basis, gesperrt, lasten

    def loese(basis, gesperrt, lasten):
        matrix = zeit("P2 Matrix", lambda: steifigkeitsmatrix(basis, c_matrix).tocsr())
        frei = np.setdiff1d(np.arange(basis.N), gesperrt)
        a = matrix[frei][:, frei]
        print(
            f"  {basis.mesh.t.shape[1]} Tetraeder, {basis.N} Freiheitsgrade, "
            f"{a.nnz} Matrixeintraege",
            flush=True,
        )
        try:
            import pypardiso
        except ImportError:
            faktor = zeit("SuperLU", lambda: spl.splu(a.tocsc()))

            def loese_einen(b):
                return faktor.solve(b)

        else:

            def loese_einen(b):
                return pypardiso.spsolve(a, b)

        loesungen = {}
        for nummer, kraft in sorted(lasten.items()):
            beginn = time.perf_counter()
            u = np.zeros(basis.N)
            u[frei] = loese_einen(kraft[frei])
            print(f"  Loesen: {time.perf_counter() - beginn:.1f} s", flush=True)
            rest = np.linalg.norm(kraft[frei] - a @ u[frei]) / np.linalg.norm(kraft[frei])
            print(f"  Lastfall {nummer}: relativer Rest {rest:.3e}", flush=True)
            loesungen[nummer] = u
        return loesungen

    def bewerte(basis, loesungen):
        mitten = tetmittelpunkte(basis)
        volumen = tetvolumen(basis)
        bewertbar = ~an._ausgenommen_um_auswahl(
            konf, aufbau.system, mitten, zone_mm=(NACHBARLAGEN + 1) * h
        )
        roh = np.zeros(basis.mesh.t.shape[1])
        hoechste = 0.0
        for u in loesungen.values():
            spannungen = tetspannungen(basis, u, c_matrix)
            aktuell = auslastung(spannungen, aufgabe.material)
            roh = np.maximum(roh, aktuell)
            geglaettet = glaette_im_radius(aktuell, mitten, volumen, radius_mm=h)
            hoechste = max(hoechste, float(np.max(geglaettet[bewertbar])))
        return mitten, roh, bewertbar, hoechste

    with tempfile.TemporaryDirectory(prefix="so_adaptiv_") as ordner:
        basis, gesperrt, lasten = bereite_netz(max_kante, ordner)
        loesungen = loese(basis, gesperrt, lasten)
        mitten, roh, bewertbar, grobe_auslastung = bewerte(basis, loesungen)
        grobe_c = sum(
            gewichte.get(nummer, 1.0) * float(lasten[nummer] @ u) for nummer, u in loesungen.items()
        )
        print(f"  Grobe Auslastung: {grobe_auslastung:.6f}", flush=True)
        kanten = zielkanten_aus_auslastung(roh, bewertbar, konfig_netz)
        print(
            "  Zielkanten Quantile 0/10/50/90/100 %: "
            + ", ".join(f"{v:.3f}" for v in np.quantile(kanten, [0, 0.1, 0.5, 0.9, 1.0])),
            flush=True,
        )
        pos = schreibe_gmsh_pos(Path(ordner) / "groessen.pos", mitten, kanten)
        basis, gesperrt, lasten = bereite_netz(min_kante, ordner, adaptiv=True, pos=pos)
        loesungen = loese(basis, gesperrt, lasten)
        _, _, _, adaptive_auslastung = bewerte(basis, loesungen)
        adaptive_c = sum(
            gewichte.get(nummer, 1.0) * float(lasten[nummer] @ u) for nummer, u in loesungen.items()
        )

        for nummer, kraft in sorted(lasten.items()):
            u = loesungen[nummer]
            nachgiebigkeit = gewichte.get(nummer, 1.0) * float(kraft @ u)
            print(
                f"  Adaptive Nachgiebigkeit Lastfall {nummer}: {nachgiebigkeit:.8f} N*mm",
                flush=True,
            )
        print(f"  Adaptive Auslastung: {adaptive_auslastung:.8f}", flush=True)

        kanten = []
        tets = basis.mesh.t[:4].T
        knoten = basis.mesh.p.T
        for a in range(4):
            for b in range(a + 1, 4):
                kanten.append(np.linalg.norm(knoten[tets[:, a]] - knoten[tets[:, b]], axis=1))
        laengen = np.max(kanten, axis=0)
        print(
            "  Ist-Kanten Quantile 0/10/50/90/100 %: "
            + ", ".join(f"{v:.3f}" for v in np.quantile(laengen, [0, 0.1, 0.5, 0.9, 1.0])),
            flush=True,
        )
        volumen = np.abs(tetvolumen(basis))
        flaechen = np.zeros(len(tets))
        for a, b, c in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)):
            flaechen += (
                np.linalg.norm(
                    np.cross(
                        knoten[tets[:, b]] - knoten[tets[:, a]],
                        knoten[tets[:, c]] - knoten[tets[:, a]],
                    ),
                    axis=1,
                )
                / 2.0
            )
        guete = 36.0 * volumen / (np.sqrt(6.0) * flaechen * laengen)
        print(
            "  Elementguete Quantile 0/1/50/100 %: "
            + ", ".join(f"{v:.6f}" for v in np.quantile(guete, [0, 0.01, 0.5, 1.0])),
            flush=True,
        )
        ausgabe = {
            "min_kante_mm": min_kante,
            "max_kante_mm": max_kante,
            "grobe_c_Nmm": grobe_c,
            "adaptive_c_Nmm": adaptive_c,
            "c_relativ": adaptive_c / grobe_c - 1.0,
            "grobe_auslastung": grobe_auslastung,
            "adaptive_auslastung": adaptive_auslastung,
            "auslastung_relativ": adaptive_auslastung / grobe_auslastung - 1.0,
            "tetraeder": int(basis.mesh.t.shape[1]),
            "freiheitsgrade": int(basis.N),
            "laengste_kante_mm": float(np.max(laengen)),
            "guete_min": float(np.min(guete)),
            "guete_q01": float(np.quantile(guete, 0.01)),
            "guete_median": float(np.median(guete)),
        }
        ausgabe["qualitaet_bestanden"] = bool(
            ausgabe["guete_min"] >= 0.01
            and ausgabe["guete_median"] >= 0.3
            and ausgabe["laengste_kante_mm"] <= 3.0
        )
        ziel = WURZEL / "ergebnisse" / f"nachweis_lokal_{min_kante:g}_{max_kante:g}.json"
        ziel.write_text(json.dumps(ausgabe, indent=2), encoding="utf-8")
        print(json.dumps(ausgabe, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
