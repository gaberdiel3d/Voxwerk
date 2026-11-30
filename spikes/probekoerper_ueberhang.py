"""Probekörper für den frei einstellbaren Überhangwinkel (Nutzerentscheidung 30.11.2026).

Sechs Blöcke, je eine schräge Unterseite, wie sie der Überhangfilter bei der Mehrschichtregel
zulässt: 30 und 45 Grad, je in Achsrichtung, Richtung 2:1 und diagonal. Voxelkante 0,65 mm (wie
der Fontblock). Jeder Block geht **denselben Weg wie ein Ergebnis**: Dichtefeld aus dem Filter,
Gauß-Glättung des Feldes, Schwelle auf das Volumen, Hohlraumfüllung, Marching Cubes,
Taubin-Glättung (`postprocess.netz`). Kein CAD-Boolean (es gibt kein CAD).

Aufbau je Block (16 x 16 mm Grundfläche, 10 mm hoch): In den untersten zwei Schichten liegt nur
ein Streifen hinten (n·x <= -3 mm) auf dem Bett, davor ist die Zone leer. Darüber wünscht der
Entwurf überall Material; der Filter lässt davon stehen, was von hinten aus mit dem wirksamen
Winkel nach vorn wachsen kann. Die Unterseite vorn ist damit genau die Schräge, die die Regel
erlaubt -- als Treppe auf dem Raster, wie sie im Ergebnis vorkommt.

Anordnung im STL (Blick von oben, x nach rechts, y nach hinten):

    hintere Reihe:  45° axial | 45° 2:1 | 45° diagonal
    vordere Reihe:  30° axial | 30° 2:1 | 30° diagonal

Die Überhänge zeigen nach +x, unter atan(1/2) nach +x+y und unter 45° in der Ebene nach +x+y.
Ein Würfel 3 mm vorn links neben „30° axial“ markiert die Ecke.

Aufruf (PowerShell, Umgebung "so"):
    python spikes/probekoerper_ueberhang.py [ausgabe.stl]
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.core import Gitter, Zonen  # noqa: E402
from voxwerk.manufacturing.ueberhang import (  # noqa: E402
    Ueberhangfilter,
    diagonaler_winkel,
    wirksamer_winkel,
)
from voxwerk.postprocess.netz import (  # noqa: E402
    fuelle_geschlossene_hohlraeume,
    glaette_feld,
    schwelle_fuer_volumen,
    zu_netz,
)

H = 0.65
BREITE, HOEHE = 16.0, 10.0
STREIFEN = -3.0  # hinter dieser Linie (n·x <= STREIFEN) liegt der Block auf dem Bett
RICHTUNGEN = {"axial": (1.0, 0.0), "2:1": (2.0, 1.0), "diagonal": (1.0, 1.0)}
ABSTAND = 6.0  # mm zwischen den Blöcken


def block(winkel: float, richtung: tuple[float, float]):
    n = np.asarray(richtung) / np.hypot(*richtung)
    nx = ny = int(round(BREITE / H))
    nz = int(round(HOEHE / H))
    g = Gitter(nx, ny, nz, h_mm=H)
    x = (np.arange(nx) + 0.5) * H - BREITE / 2
    y = (np.arange(ny) + 0.5) * H - BREITE / 2
    vorn = (n[0] * x[None, :] + n[1] * y[:, None]) > STREIFEN  # (ny, nx)
    leer = np.zeros((nz, ny, nx), bool)
    leer[:2] = vorn
    zonen = Zonen(aktiv=~leer.ravel(), fest=np.zeros(g.nel, bool), leer=leer.ravel())
    filter_ = Ueberhangfilter(g, zonen, winkel_grad=winkel)
    xi = filter_.gedruckte_dichte(np.ones(zonen.n_aktiv))
    ziel = float(xi.sum()) * H**3
    feld = glaette_feld(xi, g)
    schwelle = schwelle_fuer_volumen(feld, g, ziel)
    feld, _ = fuelle_geschlossene_hohlraeume(feld, g, zonen.leer, schwelle)
    return zu_netz(feld, g, schwelle), ziel


def main() -> None:
    import trimesh

    ziel = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("probekoerper_ueberhang_065.stl")
    teile = []
    schritt = BREITE + ABSTAND
    for reihe, winkel in enumerate((30.0, 45.0)):
        for spalte, (name, richtung) in enumerate(RICHTUNGEN.items()):
            netz, volumen = block(winkel, richtung)
            netz.apply_translation((spalte * schritt, reihe * schritt, 0.0))
            teile.append(netz)
            print(
                f"{winkel:.0f} Grad {name:8s}: wirksam axial {wirksamer_winkel(winkel):.1f}, "
                f"diagonal {diagonaler_winkel(winkel):.1f} Grad; Volumen {volumen:.0f} mm^3, "
                f"Netz {netz.volume:.0f} mm^3, dicht {netz.is_watertight}"
            )
    marke = trimesh.creation.box(extents=(3.0, 3.0, 3.0))
    marke.apply_translation((-BREITE / 2 - 4.0, -BREITE / 2 + 1.5, 1.5))
    teile.append(marke)
    alles = trimesh.util.concatenate(teile)
    alles.export(ziel)
    print(f"geschrieben: {ziel} ({len(alles.faces)} Dreiecke, {alles.volume / 1000:.1f} cm^3)")


if __name__ == "__main__":
    main()
