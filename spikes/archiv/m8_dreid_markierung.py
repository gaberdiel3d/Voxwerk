"""Traegt die 3D-Ansicht der Oberflaeche? Risikospike vor M8.

Das Konzept verlangt fuer M8 ein "3D-Fenster, in dem Kraefte, Lager,
geschuetzte Bereiche und Bettflaechen durch Anklicken markiert werden", und
nennt dafuer "PySide6 und pyvistaqt fuer die eingebettete 3D-Ansicht \\[A\\]"
-- also eine **Annahme**, die zu pruefen ist.

Zu pruefen sind drei Dinge, und zwar in dieser Umgebung, nicht im Allgemeinen:

1. **Rendert pyvistaqt in einem Qt-Fenster?** VTK kommt hier aus conda
   (`vtk-base 9.7.0`, gegen `qt6-main 6.12` gebaut), PySide6 aus PyPI in
   Fassung 6.8.3. Zwei verschiedene Qt-Baeume im selben Prozess sind genau
   die Lage, in der es schiefgehen kann -- dass PySide6 ueberhaupt laedt, war
   schon eine eigene Messung wert (siehe `docs/umgebung.md`).
2. **Kommt ein Bild heraus?** Ein leeres Fenster rendert auch. Geprueft wird
   deshalb an einem Schnappschuss: Er muss mehr als eine Farbe enthalten, und
   die Flaeche, die eingefaerbt wurde, muss sich von der uebrigen
   unterscheiden.
3. **Laesst sich eine Flaeche anklicken und markieren?** Nicht die
   Mausbewegung ist das Risiko, sondern die Kette dahinter: Aus einer
   Bildschirmkoordinate muss die getroffene Zelle folgen, aus ihr die Seite,
   und die Markierung muss im Bild **zu sehen** sein. Geprueft wird deshalb
   die ganze Kette -- picken mit `vtkCellPicker`, die ganze Seite einfaerben,
   neu rendern, und im Schnappschuss die gefaerbten Bildpunkte zaehlen.

   Der erste Entwurf dieses Spikes faerbte eine fest gewaehlte Seite ein und
   zaehlte die Farben im Bild. Das Bild sah gut aus, bewies aber nichts: Die
   gefaerbte Seite lag in der gewaehlten Ansicht **hinten** und war gar nicht
   zu sehen. Eine Zahl, die auch bei unsichtbarer Markierung gruen gewesen
   waere, ist keine Pruefung.

Aufruf:

    python spikes/m8_dreid_markierung.py

Ohne Argument oeffnet sich kurz ein Fenster und schliesst sich wieder; der
Schnappschuss landet in `spikes/_ausgabe/m8_3d.png`.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

AUSGABE = Path(__file__).resolve().parent / "_ausgabe"
BREITE, HOEHE = 640, 480


def baue_netz():
    """Ein Quader als Stellvertreter des Entwurfsraums, Flaechen einzeln.

    Ein Quader ist der richtige Stellvertreter: Die Bettflaechen, die der
    Nutzer anklicken soll, sind ebene Teilflaechen des Bauteils, und sechs
    unterscheidbare Seiten sind der einfachste Fall, bei dem ein Fehlgriff
    auffaellt.
    """
    import pyvista as pv

    netz = pv.Box(bounds=(0.0, 24.0, 0.0, 12.0, 0.0, 6.0))
    netz = netz.triangulate()
    # Je Zelle eine Kennung, damit sich ein Treffer benennen laesst.
    netz.cell_data["flaeche"] = np.arange(netz.n_cells, dtype=np.int32)
    return netz


def welche_seite(netz, zelle: int) -> str:
    """Benennt die Seite, auf der eine Zelle liegt -- aus ihrer Normale."""
    n = netz.cell_normals[zelle]
    achse = int(np.argmax(np.abs(n)))
    vorzeichen = "+" if n[achse] > 0 else "-"
    return f"{vorzeichen}{'xyz'[achse]}"


def main() -> int:
    import pyvista as pv
    from PySide6 import QtCore, QtWidgets
    from pyvistaqt import QtInteractor

    print("Fassungen:")
    print("  PySide6 ", QtCore.qVersion())
    print("  pyvista ", pv.__version__)
    import vtkmodules.all as vtk_all  # noqa: F401
    from vtkmodules.vtkRenderingCore import vtkCellPicker

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)

    fenster = QtWidgets.QMainWindow()
    fenster.setWindowTitle("M8-Spike: 3D-Markierung")
    rahmen = QtWidgets.QFrame()
    anordnung = QtWidgets.QVBoxLayout(rahmen)
    ansicht = QtInteractor(rahmen)
    anordnung.addWidget(ansicht.interactor)
    fenster.setCentralWidget(rahmen)
    fenster.resize(BREITE, HOEHE)

    netz = baue_netz()
    netz.cell_data["markiert"] = np.zeros(netz.n_cells)
    ansicht.add_mesh(
        netz,
        scalars="markiert",
        cmap=["lightgray", "orangered"],
        clim=(0.0, 1.0),
        show_edges=True,
        show_scalar_bar=False,
    )
    ansicht.add_axes()
    ansicht.view_isometric()
    fenster.show()
    for _ in range(20):
        app.processEvents()

    AUSGABE.mkdir(exist_ok=True)
    vorher = np.asarray(ansicht.screenshot(str(AUSGABE / "m8_3d_vorher.png"), return_img=True))
    farben = {tuple(q) for q in vorher.reshape(-1, vorher.shape[-1])}
    print(f"\n1. Schnappschuss: {vorher.shape[1]} x {vorher.shape[0]}, {len(farben)} Farben")

    # --- 2. Picken -------------------------------------------------------- #
    print("\n2. Picken mit vtkCellPicker:")
    ren = ansicht.renderer
    treffer = []
    for name, (x, y) in {
        "Bildmitte": (BREITE // 2, HOEHE // 2),
        "links unten": (BREITE // 4, HOEHE // 4),
        "rechts oben": (3 * BREITE // 4, 3 * HOEHE // 4),
        "Ecke (leer)": (4, HOEHE - 4),
    }.items():
        picker = vtkCellPicker()
        picker.SetTolerance(0.0005)
        getroffen = picker.Pick(float(x), float(y), 0.0, ren)
        zelle = picker.GetCellId()
        if getroffen and zelle >= 0:
            seite = welche_seite(netz, zelle)
            ort = picker.GetPickPosition()
            print(
                f"   {name:14s} ({x:3d},{y:3d}) -> Zelle {zelle:2d}, Seite {seite}, "
                f"Ort ({ort[0]:.1f}, {ort[1]:.1f}, {ort[2]:.1f})"
            )
            treffer.append((name, zelle, seite))
        else:
            print(f"   {name:14s} ({x:3d},{y:3d}) -> nichts getroffen")

    # --- 3. Die getroffene Seite markieren und nachsehen ------------------ #
    gefaerbt = 0
    seite = None
    if treffer:
        seite = treffer[0][2]
        marke = np.array(
            [1.0 if welche_seite(netz, i) == seite else 0.0 for i in range(netz.n_cells)]
        )
        netz.cell_data["markiert"] = marke
        ansicht.render()
        for _ in range(10):
            app.processEvents()
        nachher = np.asarray(
            ansicht.screenshot(str(AUSGABE / "m8_3d_nachher.png"), return_img=True)
        )
        # Orangerot: deutlich mehr Rot als Gruen und Blau.
        r = nachher[..., 0].astype(int)
        g = nachher[..., 1].astype(int)
        b = nachher[..., 2].astype(int)
        gefaerbt = int(np.count_nonzero((r > 150) & (r - g > 60) & (r - b > 60)))
        anteil = 100.0 * gefaerbt / (nachher.shape[0] * nachher.shape[1])
        print(f"\n3. Seite {seite} markiert ({int(marke.sum())} Zellen)")
        print(f"   orangerote Bildpunkte: {gefaerbt} ({anteil:.1f} % des Bildes)")
        print(f"   {AUSGABE / 'm8_3d_nachher.png'}")

    fenster.close()
    ansicht.close()

    print("\nUrteil:")
    gut = True
    if len(farben) < 3:
        print("   FEHLER: Der Schnappschuss hat fast keine Farben -- es wurde nichts gerendert.")
        gut = False
    else:
        print(f"   ok   Es wurde gerendert ({len(farben)} Farben).")
    if not treffer:
        print(
            "   FEHLER: Kein Pick hat eine Zelle getroffen -- Anklicken von Flaechen "
            "waere so nicht zu bauen."
        )
        gut = False
    else:
        seiten = {s for _, _, s in treffer}
        print(f"   ok   {len(treffer)} von 4 Picks trafen eine Zelle, Seiten: {sorted(seiten)}")
    if gefaerbt < 1000:
        print(
            f"   FEHLER: Die Markierung ist im Bild nicht zu sehen ({gefaerbt} Bildpunkte). "
            "Angeklickt und gefaerbt ist nicht dasselbe wie sichtbar."
        )
        gut = False
    else:
        print(f"   ok   Die markierte Seite {seite} ist im Bild sichtbar ({gefaerbt} Bildpunkte).")
    return 0 if gut else 1


if __name__ == "__main__":
    raise SystemExit(main())
