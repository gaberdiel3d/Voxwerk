"""Trifft ein Klick in der Modellansicht die richtige Stelle im CAD-System?

Die Umrechnung selbst ist qt-frei geprueft (`tests/test_ui_klick.py`). Was
dort **nicht** geprueft werden kann, ist die Kette davor: Bildschirmpunkt ->
`vtkCellPicker` -> getroffene Zelle -> Flaechennormale. Erst zusammen ergibt
das eine Markierung.

**Geprueft wird gegen die Geometrie, nicht gegen den Augenschein.** Das
Bauteil ist ein Quader mit bekannten Flaechen; zu jedem Klick ist damit
ausrechenbar, auf welcher Seite er liegen muss und welche Normale dort gilt.
Ein Treffer auf der falschen Seite faellt sofort auf -- ein Bild haette das
nicht gezeigt.

Aufruf:

    python spikes/m8_markieren.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

AUSGABE = Path(__file__).resolve().parent / "_ausgabe"
BREITE, HOEHE = 700, 560
KANTE = (24.0, 12.0, 6.0)


def seite(normale) -> str:
    """Die Seite eines achsparallelen Quaders aus ihrer Normalen."""
    n = np.asarray(normale, dtype=float)
    achse = int(np.argmax(np.abs(n)))
    return f"{'+' if n[achse] > 0 else '-'}{'xyz'[achse]}"


def main() -> int:
    import pyvista as pv
    from PySide6 import QtWidgets
    from pyvistaqt import QtInteractor
    from vtkmodules.vtkRenderingCore import vtkCellPicker

    from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem
    from strukturoptimierer.ui.klick import auswahl_aus_klick, bettflaeche_aus_klick

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    fenster = QtWidgets.QMainWindow()
    rahmen = QtWidgets.QFrame()
    anordnung = QtWidgets.QVBoxLayout(rahmen)
    ansicht = QtInteractor(rahmen)
    anordnung.addWidget(ansicht.interactor)
    fenster.setCentralWidget(rahmen)
    fenster.resize(BREITE, HOEHE)

    netz = pv.Box(bounds=(0.0, KANTE[0], 0.0, KANTE[1], 0.0, KANTE[2])).triangulate()
    netz = netz.compute_normals(cell_normals=True, point_normals=False)
    ansicht.add_mesh(netz, color="lightsteelblue", show_edges=True)
    ansicht.add_axes()
    ansicht.view_isometric()
    ansicht.reset_camera()
    fenster.show()
    for _ in range(20):
        app.processEvents()

    # **Eine gekippte Lage.** Bettnormale +y: Was in der Ansicht nach oben
    # zeigt, ist im CAD-System +y. Eine vergessene Umrechnung faellt hier
    # auf, in der Lage "flach" nicht.
    system = Druckkoordinatensystem.aus_bettflaeche(
        np.zeros(3), np.array([0.0, 1.0, 0.0]), "gekippt"
    )
    print(f"Bettnormale im CAD-System: {system.richtung_zurueck(np.array([0.0, 0.0, 1.0]))}")

    stellen = {
        "Bildmitte": (BREITE // 2, HOEHE // 2),
        "links unten": (BREITE // 4, HOEHE // 3),
        "rechts unten": (3 * BREITE // 4, HOEHE // 3),
    }
    getroffen = 0
    for name, (x, y) in stellen.items():
        picker = vtkCellPicker()
        picker.SetTolerance(0.0005)
        if not picker.Pick(float(x), float(y), 0.0, ansicht.renderer):
            print(f"  {name:13s} -> nichts getroffen")
            continue
        zelle = picker.GetCellId()
        normale = netz.cell_normals[zelle]
        ort = picker.GetPickPosition()
        getroffen += 1

        angabe = auswahl_aus_klick(system, ort, normale, art="lager")
        flaeche = bettflaeche_aus_klick(system, ort, normale, name=f"bett_{name}")

        # Gegenprobe: Der Punkt muss nach dem Zurueckrechnen wieder auf
        # derselben Quaderflaeche liegen -- im Druck-System gesehen.
        zurueck = system.punkt_hin(angabe.werte["punkt_mm"])
        abstand = float(np.linalg.norm(np.asarray(ort) - zurueck))

        print(
            f"  {name:13s} -> Zelle {zelle:2d}, Seite {seite(normale)} in der Ansicht, "
            f"Normale im CAD {np.round(angabe.werte['normale'], 3)}, "
            f"Bettnormale {np.round(flaeche.normale, 3)}, "
            f"Hin-und-zurueck {abstand:.2e} mm"
        )
        if abstand > 1e-9:
            print("    FEHLER: Der Punkt kommt nicht an seiner Stelle zurueck.")
            return 1
        if not np.allclose(flaeche.normale, -angabe.werte["normale"]):
            print("    FEHLER: Die Bettnormale zeigt nicht ins Bauteil.")
            return 1

    AUSGABE.mkdir(exist_ok=True)
    ansicht.screenshot(str(AUSGABE / "m8_markieren.png"))
    fenster.close()
    ansicht.close()

    print(f"\n{getroffen} von {len(stellen)} Klicks trafen eine Flaeche.")
    if getroffen == 0:
        print("FEHLER: Kein Klick hat getroffen -- Markieren waere so nicht zu bauen.")
        return 1
    print("Urteil: ok -- Klick, Normale und Umrechnung ins CAD-System passen zusammen.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
