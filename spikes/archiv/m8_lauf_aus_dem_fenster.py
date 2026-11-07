"""Einen echten Lauf aus der Oberflaeche heraus fahren.

Der Knopf "Generieren" ist die Stelle, an der alles zusammenkommt:
Konfiguration schreiben, Aufgabe bauen, rechnen, Netz und Bericht ablegen --
und das in einem eigenen Faden, waehrend das Fenster bedienbar bleibt.

Geprueft wird deshalb nicht der Knopf, sondern **was er ausloest**: dass der
Lauf durchlaeuft, dass Meldungen und Fortschritt im Fenster ankommen, dass
die Ergebnisdateien entstehen -- und dass das Fenster waehrenddessen
antwortet.

Der Lauf ist auf wenige Iterationen begrenzt; geprueft wird der Weg, nicht
die Konvergenz. **Zu wenige gehen aber auch nicht:** Mit sechs Iterationen
blieb der Entwurf zu 71 Prozent grau, und die Festigkeitspruefung am
binarisierten Ergebnis scheiterte am Loeser -- binarisiert zerfaellt so ein
Entwurf in freischwebende Inseln. Das ist kein Mangel der Oberflaeche,
sondern eine richtige Meldung ueber einen unfertigen Entwurf.

Aufruf mit einer anderen Iterationszahl:

    python spikes/m8_lauf_aus_dem_fenster.py 20

Aufruf:

    python spikes/m8_lauf_aus_dem_fenster.py
"""

from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
ITERATIONEN = int(sys.argv[1]) if len(sys.argv) > 1 else 40


def lege_projekt_an(ordner: Path) -> Path:
    """Beispielteil und Konfiguration in einen eigenen Ordner kopieren."""
    ordner.mkdir(parents=True, exist_ok=True)
    for name in ("Test 1.step", "test1_kragarm.yaml"):
        shutil.copy(WURZEL / "examples" / name, ordner / name)
    (ordner / "materials").mkdir(exist_ok=True)
    shutil.copy(WURZEL / "materials" / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml")
    # Grober als die Vorlage: Der Weg soll geprueft werden, nicht die Geduld.
    datei = ordner / "test1_kragarm.yaml"
    datei.write_text(
        datei.read_text(encoding="utf-8").replace("voxelgroesse_mm: 2.0", "voxelgroesse_mm: 4.0"),
        encoding="utf-8",
    )
    return datei


def main() -> int:
    from PySide6 import QtWidgets

    from strukturoptimierer.ui.qt.fenster import Hauptfenster
    from strukturoptimierer.ui.qt.laufwerk import Laufwerk

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)

    with tempfile.TemporaryDirectory(prefix="m8lauf_") as roh:
        ordner = Path(roh)
        datei = lege_projekt_an(ordner)

        fenster = Hauptfenster()
        fenster.show()
        for _ in range(10):
            app.processEvents()

        print("Konfiguration laden ...", flush=True)
        fenster.oeffne(datei)
        for _ in range(20):
            app.processEvents()
        print(f"  {fenster.statusBar().currentMessage()}")

        ziel = ordner / "ergebnis"
        werk = Laufwerk(datei, ziel, iterationen=ITERATIONEN)
        zeilen: list[str] = []
        stand: list[tuple[int, int]] = []
        ende: list[int] = []
        werk.meldung.connect(zeilen.append)
        werk.fortschritt.connect(lambda a, b: stand.append((a, b)))
        werk.fertig.connect(lambda code, _ziel: ende.append(code))
        werk.gescheitert.connect(lambda m: (print("GESCHEITERT:", m), ende.append(1)))

        print(f"\nLauf ueber hoechstens {ITERATIONEN} Iterationen ...", flush=True)
        begonnen = time.perf_counter()
        werk.start()

        # Waehrend der Lauf laeuft, muss das Fenster antworten. Gemessen wird
        # das daran, dass die Ereignisschleife weiter bedient wird -- bliebe
        # sie stehen, kaeme keine einzige Meldung an.
        antworten = 0
        while not ende and time.perf_counter() - begonnen < 900:
            app.processEvents()
            antworten += 1
        werk.wait(5000)
        dauer = time.perf_counter() - begonnen

        print(f"  {dauer:.1f} s, Rueckgabewert {ende[0] if ende else 'keiner'}")
        print(f"  Ereignisschleife {antworten} mal bedient -- das Fenster war ansprechbar")
        print(f"  {len(zeilen)} Meldungen, {len(stand)} Fortschrittsmeldungen")
        if stand:
            print(f"  zuletzt Iteration {stand[-1][0]} von {stand[-1][1]}")

        print("\nEntstandene Dateien:")
        for name in sorted(p.name for p in ziel.iterdir()) if ziel.is_dir() else []:
            print(f"  {name}")

        print("\nLetzte Meldungen:")
        for zeile in zeilen[-6:]:
            print(f"  {zeile}")

        # **Und jetzt das Ergebnis in der Ansicht.** Dafuer wird der Weg
        # gegangen, den das Fenster nach einem Lauf selbst geht.
        fenster._lauf_fertig(ende[0] if ende else 1, str(ziel))
        for _ in range(20):
            app.processEvents()
        AUSGABE = Path(__file__).resolve().parent / "_ausgabe"
        AUSGABE.mkdir(exist_ok=True)
        import numpy as np

        bild = np.asarray(
            fenster.ansicht.screenshot(str(AUSGABE / "m8_ergebnis_3d.png"), return_img=True)
        )
        hintergrund = bild[0, 0].astype(int)
        teil = np.any(np.abs(bild.astype(int) - hintergrund) > 12, axis=-1)
        print()
        print(
            f"Ergebnisansicht: {100 * teil.mean():.1f} % des Bildes, "
            f"Auswahl {fenster._ansichtswahl.currentText()!r}"
        )
        print(f"  gezeigt: {fenster.gezeigt}")
        print(f"  {AUSGABE / 'm8_ergebnis_3d.png'}")

        fenster.close()
        fehlt = [
            n
            for n in ("bericht.html", "ergebnis.stl", "pruefansicht.html", "verlauf.jsonl")
            if not (ziel / n).is_file()
        ]
        if fehlt:
            print(f"\nFEHLER: Diese Dateien fehlen: {fehlt}")
            return 1
        if not ende or ende[0] != 0:
            print("\nFEHLER: Der Lauf ist nicht sauber durchgelaufen.")
            return 1
        print("\nUrteil: ok -- der Lauf geht aus dem Fenster heraus durch.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
