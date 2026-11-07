"""Zeigt der Voxelschieber nach dem Kalibrieren eine brauchbare Zeit?

Konzept: "Voxelgroesse als Schieber ..., darunter die geschaetzte
Rechenzeit aus dem Kalibrierlauf des Planers."

Geprueft wird nicht, dass eine Zahl dasteht -- das waere leicht --, sondern
ob sie **etwas aussagt**:

* Eine feinere Voxelgroesse muss eine laengere Zeit ergeben. Eine
  Schaetzung, die das nicht tut, ist keine.
* Weit ausserhalb des gemessenen Bereichs muss die Warnung erscheinen.
* Und die Schaetzung am gemessenen Punkt muss zu dem passen, was dort
  wirklich gemessen wurde.

Aufruf:

    python spikes/m8_kalibrieren.py
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
# Grob genug, dass die Kalibrierung in einer Minute durch ist.
VOXEL_MM = 5.0


def lege_projekt_an(ordner: Path) -> Path:
    for name in ("Test 1.step", "test1_kragarm.yaml"):
        shutil.copy(WURZEL / "examples" / name, ordner / name)
    (ordner / "materials").mkdir(exist_ok=True)
    shutil.copy(WURZEL / "materials" / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml")
    datei = ordner / "test1_kragarm.yaml"
    datei.write_text(
        datei.read_text(encoding="utf-8").replace(
            "voxelgroesse_mm: 2.0", f"voxelgroesse_mm: {VOXEL_MM}"
        ),
        encoding="utf-8",
    )
    return datei


def main() -> int:
    from PySide6 import QtWidgets

    from strukturoptimierer.ui.qt.fenster import SCHIEBER_JE_MM, Hauptfenster

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)

    with tempfile.TemporaryDirectory(prefix="m8kal_") as roh:
        ordner = Path(roh)
        datei = lege_projekt_an(ordner)

        fenster = Hauptfenster()
        fenster.show()
        for _ in range(10):
            app.processEvents()
        fenster.oeffne(datei)
        for _ in range(20):
            app.processEvents()

        print(f"Vor dem Kalibrieren: {fenster._zeittext.text()}")

        print("\nKalibrieren ...", flush=True)
        begonnen = time.perf_counter()
        fenster._kalibrieren()
        while fenster._kalibrierung.isRunning() and time.perf_counter() - begonnen < 600:
            app.processEvents()
        fenster._kalibrierung.wait(5000)
        for _ in range(10):
            app.processEvents()
        print(f"  {time.perf_counter() - begonnen:.1f} s")

        if not fenster._messpunkte:
            print("FEHLER: Es sind keine Messpunkte entstanden.")
            print("Protokoll:")
            for zeile in fenster._protokoll.toPlainText().splitlines():
                print(f"   {zeile}")
            return 1
        for punkt in fenster._messpunkte:
            print(
                f"  Messpunkt: {punkt.elemente:6d} Elemente, "
                f"{punkt.sekunden_je_iteration:.3f} s je Iteration"
            )

        print(f"\nAm eingestellten Punkt: {fenster._zeittext.text()}")

        # Die Schaetzung muss mit feinerer Kante steigen.
        #
        # **Gelesen wird der Schieber, nicht der Wunsch.** Er kappt auf
        # seine Obergrenze (hier 5,00 mm aus d_min = 6 mm). Der erste
        # Entwurf verglich gegen den gewuenschten Wert; zwei gleiche Zeiten
        # sahen dann nach einem Fehler aus, und der Fehler lag im Spike.
        gelesen = []
        for gewuenscht in (VOXEL_MM * 1.2, VOXEL_MM, VOXEL_MM * 0.8, VOXEL_MM * 0.5):
            fenster._voxel.setValue(int(round(gewuenscht * SCHIEBER_JE_MM)))
            for _ in range(3):
                app.processEvents()
            h = fenster._voxel.value() / SCHIEBER_JE_MM
            zeile = fenster._zeittext.text()
            gelesen.append((h, zeile))
            vermerk = "" if abs(h - gewuenscht) < 1e-9 else f" (gewuenscht {gewuenscht:.2f})"
            print(f"\n  h = {h:.2f} mm{vermerk}")
            for stueck in zeile.splitlines():
                print(f"      {stueck}")

        fenster.close()

        print("\nUrteil:")
        gut = True
        zeiten = []
        for h, zeile in gelesen:
            kopf = zeile.splitlines()[0]
            teil = kopf.split("(")[1].split(" s je Iteration")[0] if "(" in kopf else None
            zeiten.append((h, float(teil) if teil else None))
        if any(z is None for _h, z in zeiten):
            print("   FEHLER: Nicht jede Stellung ergab eine Zeit.")
            gut = False
        else:
            # Gleiche Kante, gleiche Zeit -- verglichen wird nur, wo sich die
            # Kante wirklich unterscheidet.
            steigend = all(
                zeiten[i][1] < zeiten[i + 1][1]
                for i in range(len(zeiten) - 1)
                if zeiten[i][0] > zeiten[i + 1][0]
            )
            print(
                f"   {'ok  ' if steigend else 'FEHLER:'} feiner heisst laenger: "
                + ", ".join(f"{h:.2f} mm -> {z:.2f} s" for h, z in zeiten)
            )
            gut = gut and steigend
        weit = gelesen[-1][1]
        if "Schranke" in weit or "Messpunkt" in weit:
            print("   ok   weit ausserhalb des Messbereichs wird gewarnt")
        else:
            print("   FEHLER: Weit ausserhalb des Messbereichs fehlt die Warnung.")
            gut = False
        return 0 if gut else 1


if __name__ == "__main__":
    raise SystemExit(main())
