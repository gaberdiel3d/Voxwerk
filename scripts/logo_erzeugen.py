# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Erzeugt die Logo-Ressourcen des Programms aus `logo/voxwerk_logo_programm_1024.png`.

Aufruf (aus dem Projektordner): ``python scripts/logo_erzeugen.py``

Schreibt nach `src/voxwerk/ressourcen/`:

* `voxwerk_logo.png`: das Logo, 1024 x 1024 (Fenstersymbol, Anzeige im Programm);
* `voxwerk_logo_96.png`: das Logo, 96 x 96 (eingebettet in Berichte und Prüfansicht, rund 3 KB);
* `voxwerk.ico`: das Windows-Symbol für die Dateizuordnung (`.sopt`) und die Programmleiste, mit den
  Größen 16 bis 256 Pixel als PNG im ICO-Container (ab Windows Vista üblich).

**Keine neue Abhängigkeit:** gelesen, skaliert und als PNG geschrieben wird mit Qt (`QImage`,
ohnehin für die Oberfläche da); der ICO-Container wird von Hand geschrieben (Kopf, Verzeichnis,
Bilder).
Die Ergebnisse stehen im Repository; das Skript wird nur bei einem neuen Logo gebraucht.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]
QUELLE = WURZEL / "logo" / "voxwerk_logo_programm_1024.png"
ZIEL = WURZEL / "src" / "voxwerk" / "ressourcen"
GROESSEN = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def png_bytes(bild) -> bytes:
    from PySide6.QtCore import QBuffer, QIODevice

    puffer = QBuffer()
    puffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not bild.save(puffer, "PNG"):
        raise RuntimeError("Das Bild ließ sich nicht als PNG schreiben.")
    return bytes(puffer.data())


def schreibe_ico(pfad: Path, bilder: list[tuple[int, bytes]]) -> None:
    """ICO-Container mit PNG-Bildern: ICONDIR, je Bild ein ICONDIRENTRY, dann die PNG-Daten."""
    kopf = struct.pack("<HHH", 0, 1, len(bilder))
    verzeichnis = b""
    daten = b""
    versatz = 6 + 16 * len(bilder)
    for groesse, png in bilder:
        kante = 0 if groesse >= 256 else groesse  # 0 heißt 256
        verzeichnis += struct.pack(
            "<BBBBHHII", kante, kante, 0, 0, 1, 32, len(png), versatz + len(daten)
        )
        daten += png
    pfad.write_bytes(kopf + verzeichnis + daten)


def main() -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage

    if not QUELLE.is_file():
        print(f"Fehler: Das Logo '{QUELLE}' gibt es nicht.", file=sys.stderr)
        return 1
    bild = QImage(str(QUELLE))
    if bild.isNull() or bild.width() != bild.height():
        print("Fehler: Das Logo ist kein quadratisches Bild.", file=sys.stderr)
        return 1
    ZIEL.mkdir(parents=True, exist_ok=True)
    (ZIEL / "voxwerk_logo.png").write_bytes(QUELLE.read_bytes())
    klein = bild.scaled(
        96, 96, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    (ZIEL / "voxwerk_logo_96.png").write_bytes(png_bytes(klein))
    bilder = []
    for g in GROESSEN:
        klein = bild.scaled(
            g,
            g,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ).convertToFormat(QImage.Format.Format_ARGB32)
        bilder.append((g, png_bytes(klein)))
    schreibe_ico(ZIEL / "voxwerk.ico", bilder)
    print(f"geschrieben: {ZIEL / 'voxwerk_logo.png'}")
    print(
        f"geschrieben: {ZIEL / 'voxwerk.ico'} "
        f"({len(bilder)} Größen: {', '.join(map(str, GROESSEN))})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
