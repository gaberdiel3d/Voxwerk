# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Datenordner des Programms: `<Basis>\\voxwerk`, mit Übernahme des alten Namens.

Bis zum 22.11.2026 hieß der Ordner `strukturoptimierer` (der alte Programmname). Wer das Programm
vorher benutzt hat, hat dort Läufe, Bibliothekseinträge und Fehlerprotokolle. Beim ersten Zugriff
wird der alte Ordner **einmal nach `voxwerk` kopiert**. Der alte Ordner bleibt stehen, damit nichts
verloren geht; der Nutzer kann ihn selbst löschen. Existiert `voxwerk` schon, gilt dieser Ordner,
und der alte wird nicht angefasst.
"""

from __future__ import annotations

import shutil
from pathlib import Path

NAME = "voxwerk"
"""Der Name des Datenordners."""

ALTER_NAME = "strukturoptimierer"
"""Der Name bis zum 22.11.2026; nur noch für die Übernahme."""


MARKE = ".von_strukturoptimierer_uebernommen"
"""Diese Datei im neuen Ordner sagt: Die Übernahme ist gelaufen und wiederholt sich nicht."""


def programmordner(basis: Path) -> Path:
    """`basis / "voxwerk"`; was im alten Ordner liegt, wird einmalig dorthin kopiert.

    Die Übernahme geschieht **je Eintrag**: Fehlt im neuen Ordner ein Eintrag des alten, wird er
    kopiert; was dort schon steht, wird nicht überschrieben. (Den neuen Ordner gab es auf einem
    Rechner schon, weil der Zwischenspeicher dort liegt; ein "gibt es schon, also nichts tun"
    hätte die Läufe nicht übernommen.) Danach legt die Marke `MARKE` fest, dass es nicht noch
    einmal geschieht, damit etwas, das der Nutzer gelöscht hat, nicht wiederkommt.

    Der Ordner wird **nicht angelegt**, wenn es den alten nicht gibt.

    Raises:
        OSError: wenn das Kopieren scheitert. Die Meldung nennt beide Pfade, und es bleibt kein
            halb kopierter Eintrag stehen. Die Marke fehlt dann, der nächste Start versucht es
            erneut.
    """
    neu = Path(basis) / NAME
    alt = Path(basis) / ALTER_NAME
    if not alt.is_dir() or (neu / MARKE).exists():
        return neu
    neu.mkdir(parents=True, exist_ok=True)
    try:
        for eintrag in sorted(alt.iterdir()):
            ziel = neu / eintrag.name
            if ziel.exists():
                continue
            halb = neu / f"{eintrag.name}.wird_kopiert"
            _entferne(halb)
            try:
                if eintrag.is_dir():
                    shutil.copytree(eintrag, halb)
                else:
                    shutil.copy2(eintrag, halb)
                halb.rename(ziel)
            finally:
                _entferne(halb)
        (neu / MARKE).write_text(f"Übernommen aus {alt}\n", encoding="utf-8")
    except OSError as fehler:
        raise OSError(
            f"Der alte Datenordner '{alt}' konnte nicht nach '{neu}' kopiert werden: {fehler}. "
            f"Kopiere ihn von Hand oder lege '{neu}' neu an."
        ) from fehler
    return neu


def _entferne(pfad: Path) -> None:
    if pfad.is_dir():
        shutil.rmtree(pfad, ignore_errors=True)
    elif pfad.exists():
        pfad.unlink()
