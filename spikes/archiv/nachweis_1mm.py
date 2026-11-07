"""Der Nachweis am fertigen Netz des 1-mm-Laufs -- der Fall, der scheiterte.

Der Bezugslauf (120 Iterationen, 1 mm Voxelkante) endete mit

    Nicht gerechnet: Das Tetraedernetz entstand nicht:
    'netz.msh' enthält keine Tetraeder.

Gmsh hatte die 243.626 Dreiecke abgelehnt (zwei fast aufeinanderliegende
Facetten, Winkel 4,99e-4 Grad). Mit der Vergröberung vor dem Vernetzen
(`validation/netz_vergroebern.py`) soll er laufen.

Aufruf: python spikes/nachweis_1mm.py <ergebnis.stl | dichte.npz> [mindestkante_mm] [loeser]

Bei einer .npz wird das Netz erst aus dem Dichtefeld gebaut, mit derselben
Nachbearbeitung wie im Lauf (Schwelle auf das Zielvolumen, Isoflaeche,
Glaettung, CAD-Schnitt). So lassen sich zwei Entwuerfe -- etwa aus der
Voxel- und der Tetraedervariante -- von demselben unabhaengigen
Schiedsrichter nachrechnen.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]


def main() -> int:
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
    from strukturoptimierer.validation.am_netz import nachweis_am_netz

    eingabe = Path(sys.argv[1])
    konf = replace(
        lies_konfiguration(WURZEL / "examples" / ".lauf_claude.yaml"), voxelgroesse_mm=1.0
    )
    aufbau = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    if eingabe.suffix == ".npz":
        import numpy as np

        from strukturoptimierer.postprocess.fertigstellen import fertiges_netz
        from strukturoptimierer.report.ausgabe import schreibe_stl

        dichte = np.asarray(np.load(eingabe)["dichte"], dtype=np.float64).ravel()
        fertig = fertiges_netz(
            dichte,
            aufbau.aufgabe,
            aufbau.system.netz_hin(aufbau.geometrie.netz),
            melde=lambda text: print(text, flush=True),
        )
        stl = eingabe.with_suffix(".stl")
        schreibe_stl(fertig.netz, stl)
        print(f"Netz aus dem Dichtefeld gebaut: {stl.name}", flush=True)
    else:
        stl = eingabe
    kante = {"mindestkante_mm": float(sys.argv[2])} if len(sys.argv) > 2 else {}
    print(f"Aufgabe gebaut, Nachweis an {stl.name} ...", flush=True)

    nachweis = nachweis_am_netz(
        aufbau.aufgabe,
        konf,
        aufbau.system,
        stl,
        nachgiebigkeit_entwurf=8.8049,
        nachgiebigkeit_voxel=None,
        auslastung_voxel=None,
        **kante,
        loeser=sys.argv[3] if len(sys.argv) > 3 else "automatisch",
        melde=lambda text: print(text, flush=True),
    )
    print("\nErgebnis:", nachweis.als_text())
    if nachweis.gelaufen:
        print(f"  Nachgiebigkeit am Netz {nachweis.nachgiebigkeit_netz:.4f} N*mm")
        print(f"  Auslastung am Netz     {nachweis.auslastung_netz:.4f}")
        print(
            f"  {nachweis.tetraeder} Tetraeder, {nachweis.freiheitsgrade} Freiheitsgrade, "
            f"Kante {nachweis.elementgroesse_mm} mm, {nachweis.sekunden:.0f} s"
        )
    return 0 if nachweis.gelaufen else 1


if __name__ == "__main__":
    sys.exit(main())
