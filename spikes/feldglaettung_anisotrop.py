"""Feldglättung nur in der Schichtebene oder schwächer in Druckrichtung: Brücken und dünne Stellen.

Messung 28.11.2026 (`feldglaettung_vergleich.py`): Gauß 1,5 Voxel in allen Richtungen nahm dünne
Stellen weg, vermehrte aber die beanstandeten Brücken (Welle 0 auf 3, U-Halter 0 auf 1, Wippe 1 auf
3). Vermutung [A]: Das Runden nach unten zeigender Kanten erzeugt fast waagrechte Flächen. Hier
wird das Feld mit getrennten Breiten (z, y, x) geglättet und nur gefertigt und geprüft (ohne
Nachweis). z ist die Druckrichtung.

Aufruf (PowerShell, Umgebung "so"):
    python spikes/feldglaettung_anisotrop.py <projektordner> <laufordner>
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.config.pruefung import lies_glaettungsschritte  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.manufacturing.brueckenpruefung import pruefe_bruecken  # noqa: E402
from voxwerk.postprocess.fertigstellen import fertiges_netz  # noqa: E402
from voxwerk.projekt import _duenne_stellen, _exakte_zonen  # noqa: E402

# (sigma_z, sigma_xy) in Voxelkanten
VARIANTEN = ((0.0, 0.0), (1.5, 1.5), (0.75, 1.5), (0.0, 1.5))


def main() -> None:
    projekt, lauf = Path(sys.argv[1]), Path(sys.argv[2])
    kfg = projekt / "konfiguration_vergleich.yaml"
    shutil.copyfile(lauf / "konfiguration.yaml", kfg)
    konfiguration = lies_konfiguration(kfg)
    aufbau = baue_aufgabe(konfiguration)
    aufgabe = aufbau.aufgabe
    g = aufgabe.gitter
    dichte = np.load(lauf / "dichtefeld.npz")["dichte"]
    zonen_exakt, _ = _exakte_zonen(konfiguration, aufbau, lambda _s: None)
    glaettung, _ = lies_glaettungsschritte(konfiguration.experte)
    cad = aufbau.system.netz_hin(aufbau.geometrie.netz)
    d = aufgabe.drucker
    print(f"{projekt.name}: Voxel {g.h_mm} mm", flush=True)
    for sz, sxy in VARIANTEN:
        feld = dichte.reshape(g.nelz, g.nely, g.nelx)
        if sz or sxy:
            feld = np.clip(ndimage.gaussian_filter(feld, (sz, sxy, sxy), mode="nearest"), 0, 1)
        fertig = fertiges_netz(
            feld.ravel(),
            aufgabe,
            cad,
            glaettungsschritte=glaettung,
            feldglaettung_voxel=0.0,
            zonen_exakt=zonen_exakt,
        )
        netz = fertig.netz
        b = pruefe_bruecken(
            netz,
            schichthoehe_mm=d.schichthoehe_mm,
            winkel_grad=d.ueberhangwinkel_grad,
            bruecken_laenge_mm=d.wirksame_bruecken_laenge_mm,
        )
        dn = _duenne_stellen(netz, aufgabe)
        netz.export(str(projekt / f"aniso_z{sz:g}_xy{sxy:g}.stl"))
        print(
            f"  z {sz:g} / xy {sxy:g}: Brücken {len(b.meldungen)}, ungestützt "
            f"{b.ungestuetzte_flaeche_mm2:.1f} mm^2; dünn {len(dn.stellen)} "
            f"({dn.anteil:.2%}); Körper {netz.body_count}; Volumen {fertig.netzvolumen_mm3:.1f}",
            flush=True,
        )


if __name__ == "__main__":
    main()
