# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Programmname und Symbole.

Das Programm heißt **Voxwerk** (Nutzer, 14.11.2026). Hier steht der Name an **einer** Stelle und die
Pfade des Logos. Die Bilder entstehen aus `logo/voxwerk_logo_programm_1024.png` mit
`scripts/logo_erzeugen.py` und stehen im Paket (`pyproject.toml`, `package-data`).

**Nicht umbenannt:** das Python-Paket `voxwerk` und der Befehl `voxwerk`
(Umbenennen würde jeden Import, jede Datei und jeden Aufruf ändern; das wäre eine eigene
Entscheidung) sowie der Schlüssel der gespeicherten Einstellungen (`QSettings`), damit "zuletzt
geöffnet" und die Fenstergröße nicht verloren gehen.
"""

from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

NAME = "Voxwerk"
"""Der Name, wie ihn ein Nutzer sieht (Fenstertitel, Dateityp, Berichte)."""

LINKS: dict[str, str] = {
    "discord": "https://discord.gg/9cjPA6vcUB",
    "spenden": "https://ko-fi.com/professorhunter",
}
"""Die Adressen, die das Programm im Browser öffnet (Knöpfe der Leiste), an **einer** Stelle.

`discord` ist ein dauerhafter Einladungslink, `spenden` die Ko-fi-Seite des Nutzers (22.11.2026).
Ein Eintrag `spenden` schaltet den Spendenknopf ein; fehlt er, gibt es keinen Knopf, denn ein
Knopf ohne Ziel wäre ein stiller Platzhalter. Nur `https://`-Adressen.
"""

ORDNER = Path(__file__).resolve().parent
"""Der Ordner der Bilder; die Tests setzen ihn um."""


def _bild(name: str) -> Path:
    pfad = ORDNER / name
    if not pfad.is_file():
        raise FileNotFoundError(
            f"Die Bilddatei '{name}' fehlt im Programm ({ORDNER}). Sie entsteht mit "
            "`python scripts/logo_erzeugen.py` aus dem Ordner `logo`."
        )
    return pfad


def logo_png() -> Path:
    """Das Logo als PNG, 1024 x 1024, mit durchsichtigen Ecken."""
    return _bild("voxwerk_logo.png")


def logo_ico() -> Path:
    """Das Windows-Symbol (Größen 16 bis 256 Pixel): für `.sopt`-Dateien und die Programmleiste."""
    return _bild("voxwerk.ico")


def logo_klein_png() -> Path:
    """Das Logo als PNG, 96 x 96 (rund 3 KB): für die Einbettung in Berichte."""
    return _bild("voxwerk_logo_96.png")


@lru_cache(maxsize=1)
def logo_daten_uri() -> str:
    """Das kleine Logo als `data:`-Adresse für `<img src=...>`.

    **Eingebettet statt verlinkt:** Ein Bericht wird als einzelne Datei weitergegeben; ein Verweis
    auf eine Bilddatei bräche dort. Die Adresse wird einmal gebildet und gemerkt (die Datei ändert
    sich im Lauf des Programms nicht).
    """
    daten = base64.b64encode(logo_klein_png().read_bytes()).decode("ascii")
    return f"data:image/png;base64,{daten}"
