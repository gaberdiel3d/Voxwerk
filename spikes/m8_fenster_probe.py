"""Das Fenster einmal mit dem echten Beispielteil aufmachen und ansehen.

Kein Test, sondern eine Durchsicht: Ein Fenster laesst sich pruefen, soweit
es rechnet (das tut `tests/test_ui_eingabe.py`), aber nicht, ob es lesbar
ist. Dafuer muss man es sehen.

Der Spike oeffnet das Fenster, laedt `examples/test1_kragarm.yaml`, macht
Schnappschuesse und schliesst wieder. Die Bilder landen in
`spikes/_ausgabe/`.

**Zwei Schnappschuesse, und zwar aus zwei Quellen.** `QWidget.grab()` gibt
den Dialog richtig wieder, aber **nicht** das 3D-Fenster: Qt kopiert die
OpenGL-Flaeche nicht mit, und was dort erscheint, ist irrefuehrend. Beim
ersten Durchgang sah das Bauteil darin angeschnitten aus; nachgemessen an
`ansicht.screenshot()` beruehrte kein einziger Bildpunkt den Rand, und das
Bauteil fuellte 28,3 Prozent des Bildes. Die 3D-Ansicht wird deshalb ueber
pyvista selbst aufgenommen, und der Spike misst den Rand nach, statt sich
auf den Augenschein zu verlassen.

Aufruf:

    python spikes/m8_fenster_probe.py
"""

from __future__ import annotations

import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
AUSGABE = Path(__file__).resolve().parent / "_ausgabe"


def _pruefe_ansicht(fenster) -> None:
    """Nimmt die 3D-Ansicht ueber pyvista auf und misst den Rand nach."""
    import numpy as np

    bild = np.asarray(
        fenster.ansicht.screenshot(str(AUSGABE / "m8_fenster_3d.png"), return_img=True)
    )
    hintergrund = bild[0, 0].astype(int)
    bauteil = np.any(np.abs(bild.astype(int) - hintergrund) > 12, axis=-1)
    raender = {
        "oben": bauteil[0],
        "unten": bauteil[-1],
        "links": bauteil[:, 0],
        "rechts": bauteil[:, -1],
    }
    beruehrt = {name: int(r.sum()) for name, r in raender.items() if r.any()}
    print(
        f"3D-Ansicht: {bild.shape[1]} x {bild.shape[0]}, "
        f"Bauteil auf {100 * bauteil.mean():.1f} % des Bildes"
    )
    if beruehrt:
        print(f"  ANGESCHNITTEN am Rand: {beruehrt}")
    else:
        print("  vollstaendig im Bild, kein Rand beruehrt")


def main() -> int:
    from PySide6 import QtWidgets

    from strukturoptimierer.ui.qt.fenster import Hauptfenster

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    fenster = Hauptfenster()
    fenster.show()
    for _ in range(10):
        app.processEvents()

    print("Konfiguration laden und voxelisieren ...", flush=True)
    fenster.oeffne(WURZEL / "examples" / "test1_kragarm.yaml")
    for _ in range(30):
        app.processEvents()

    AUSGABE.mkdir(exist_ok=True)
    fenster.grab().save(str(AUSGABE / "m8_fenster_zu.png"))
    _pruefe_ansicht(fenster)

    # Alle Bereiche aufklappen -- so sieht der Nutzer alles auf einmal.
    for name in ("_optimierung", "_drucker", "_material"):
        getattr(fenster, name)._knopf.setChecked(True)
    for _ in range(10):
        app.processEvents()
    fenster.grab().save(str(AUSGABE / "m8_fenster_offen.png"))

    print(f"Statuszeile: {fenster.statusBar().currentMessage()}")
    print(f"Voxelzeile:  {fenster._voxeltext.text()}")
    print(f"Ausgang:     {fenster._ausgangsmasse.text()}")
    print(f"Ziel:        {fenster._zielmasse.value():.2f} g")
    print(f"Bauteil:     {fenster._bauteilmasse.text()}")
    print(f"Warnungen:   {fenster._warnfeld.text()[:120] or '(keine)'}")
    print(f"\nBilder in {AUSGABE}")

    fenster.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
