"""Die Materialmaske einmal ansehen.

Kein Test, sondern eine Durchsicht. Dass die Werte stimmen, pruefen
`test_ui_materialwerte.py` und `test_ui_fenster.py`. Ob fuenfzehn Zahlen
in einem Dialog **lesbar** sind, ob eine Beschriftung aus ihrem Feld
laeuft und ob die Reihenfolge einem Menschen entgegenkommt, sieht man nur
im Bild.

Aufgerufen wird die Maske mit dem mitgelieferten Profil `pla_basic`.

Aufruf:

    python spikes/m8_materialmaske.py
"""

from __future__ import annotations

import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
AUSGABE = Path(__file__).resolve().parent / "_ausgabe"


def main() -> int:
    from PySide6 import QtWidgets

    from strukturoptimierer.config.material import lies_profil
    from strukturoptimierer.ui.materialwerte import FELDER, werte_aus_profil
    from strukturoptimierer.ui.qt.materialdialog import MaterialDialog
    from strukturoptimierer.ui.sprache import setze_sprache

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    profil = lies_profil(WURZEL / "materials" / "pla_basic.yaml")
    AUSGABE.mkdir(exist_ok=True)

    print(f"Profil: {profil.name}, {len(FELDER)} Zahlenfelder")
    for schluessel, wert in werte_aus_profil(profil).items():
        print(f"  {schluessel:>18}: {wert:g}")

    for kuerzel in ("de", "en"):
        setze_sprache(kuerzel)
        dialog = MaterialDialog(profil)
        dialog.show()
        for _ in range(10):
            app.processEvents()
        bild = AUSGABE / f"m8_materialmaske_{kuerzel}.png"
        dialog.grab().save(str(bild))
        print(f"\n[{kuerzel}] {bild.name}  {dialog.width()} x {dialog.height()} Punkte")
        # Laeuft eine Beschriftung aus ihrem Feld?
        for kind in dialog.findChildren(QtWidgets.QLabel):
            text = kind.text()
            if text and kind.sizeHint().width() > kind.width():
                print(f"  ZU ENG: '{text}' braucht {kind.sizeHint().width()}, hat {kind.width()}")
        dialog.close()

    setze_sprache("de")
    print(f"\nBilder in {AUSGABE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
