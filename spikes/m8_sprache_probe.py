"""Das Fenster einmal auf Deutsch und einmal auf Englisch ansehen.

Kein Test, sondern eine Durchsicht. Tests pruefen, dass die Knoepfe ihre
Beschriftung wechseln -- ob die englische Oberflaeche **lesbar** ist, ob
ein Text aus seinem Feld laeuft und ob irgendwo noch ein deutscher Satz
mitten in den englischen steht, sieht man nur im Bild.

Der Spike oeffnet `examples/test1_kragarm.yaml`, klappt alle Bereiche auf,
nimmt den Dialog in beiden Sprachen auf und schreibt die Pruefansicht
zweimal als HTML daneben. Alles landet in `spikes/_ausgabe/`.

Die 3D-Ansicht fehlt in den Bildern mit Absicht: `QWidget.grab()` kopiert
die OpenGL-Flaeche nicht mit (siehe `m8_fenster_probe.py`), und hier geht
es um Text.

Aufruf:

    python spikes/m8_sprache_probe.py
"""

from __future__ import annotations

import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
AUSGABE = Path(__file__).resolve().parent / "_ausgabe"

DEUTSCHE_WOERTER = (" der ", " die ", " das ", " wird ", " nicht ", " aus ")


def _deutsche_reste(seite: str) -> list[str]:
    """Zeilen der englischen Pruefansicht, die noch deutsch aussehen.

    Erkannt wird an Umlauten und an einer Handvoll Woertern, die es im
    Englischen nicht gibt. Das ist keine Pruefung, sondern ein Hinweis,
    wo man hinsehen sollte.
    """
    verdaechtig = []
    for zeile in seite.splitlines():
        text = zeile.strip()
        if not text or text.startswith("<style") or "{" in text:
            continue
        if any(c in text for c in "äöüß") or any(w in f" {text} " for w in DEUTSCHE_WOERTER):
            verdaechtig.append(text[:110])
    return verdaechtig


def main() -> int:
    from PySide6 import QtWidgets

    from strukturoptimierer.report.bericht import als_html
    from strukturoptimierer.ui.pruefansicht import pruefansicht
    from strukturoptimierer.ui.qt.fenster import Hauptfenster
    from strukturoptimierer.ui.sprache import KATALOG

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    fenster = Hauptfenster()
    fenster.show()
    for _ in range(10):
        app.processEvents()

    print("Konfiguration laden und voxelisieren ...", flush=True)
    fenster.oeffne(WURZEL / "examples" / "test1_kragarm.yaml")
    for name in ("_optimierung", "_drucker", "_material"):
        getattr(fenster, name)._knopf.setChecked(True)
    for _ in range(30):
        app.processEvents()

    AUSGABE.mkdir(exist_ok=True)
    print(f"Katalog: {len(KATALOG)} Eintraege")

    for kuerzel in ("de", "en"):
        fenster._sprache_umstellen(kuerzel)
        for _ in range(10):
            app.processEvents()
        bild = AUSGABE / f"m8_sprache_{kuerzel}.png"
        fenster.grab().save(str(bild))

        seite = als_html(pruefansicht(fenster.aufbau.aufgabe, warnungen=fenster.aufbau.warnungen))
        (AUSGABE / f"m8_pruefansicht_{kuerzel}.html").write_text(seite, encoding="utf-8")

        print(f"\n[{kuerzel}] {bild.name}")
        print(f"  Statuszeile: {fenster.statusBar().currentMessage() or '(leer)'}")
        print(f"  Voxelzeile:  {fenster._voxeltext.text()}")
        print(f"  Knoepfe:     {[k.text() for k in fenster.findChildren(QtWidgets.QPushButton)]}")
        if kuerzel == "en":
            reste = _deutsche_reste(seite)
            print(f"  Deutsche Reste in der Pruefansicht: {len(reste)}")
            for zeile in reste:
                print(f"    {zeile}")

    fenster._sprache_umstellen("de")
    print(f"\nBilder und Seiten in {AUSGABE}")
    fenster.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
