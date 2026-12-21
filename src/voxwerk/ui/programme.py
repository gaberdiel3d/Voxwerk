# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fremde Programme (Slicer, CAD), an die das Ergebnis mit einem Knopf geht (ohne Qt).

Ein Programm hat einen Namen, einen Pfad und das Format, das es bekommt. Die Liste gehört dem
Nutzer und nicht dem Projekt: Sie steht in den Einstellungen, denn auf einem anderen Rechner liegen
die Programme woanders.
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

FORMATE: tuple[str, ...] = ("STL", "STEP")
SCHLUESSEL = "programme"
"""Unter diesem Namen steht die Liste in den Einstellungen."""

EIGENE_VARIABLEN = ("QT_", "QML", "PYTHON", "PYVISTA_", "LD_LIBRARY_PATH", "LD_PRELOAD")
"""Umgebungsvariablen von Voxwerk, die ein fremdes Programm mit eigenem Qt oder Python stören."""


@dataclass(frozen=True)
class Programm:
    """Ein Eintrag der Liste."""

    name: str
    pfad: str
    format: str = "STL"

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Das Programm braucht einen Namen.")
        if not self.pfad.strip():
            raise ValueError("Es ist kein Programm gewählt.")
        if self.format not in FORMATE:
            raise ValueError(f"Das Format '{self.format}' gibt es nicht.")


def zu_ablage(programme: Iterable[Programm]) -> str:
    """Die Liste als Text für die Einstellungen."""
    return json.dumps([asdict(p) for p in programme], ensure_ascii=False)


def aus_ablage(text: object) -> list[Programm]:
    """Die Liste aus den Einstellungen; ein unlesbarer Eintrag entfällt, die übrigen bleiben."""
    try:
        roh = json.loads(str(text)) if text else []
    except ValueError:
        return []
    programme = []
    for eintrag in roh if isinstance(roh, list) else []:
        try:
            programme.append(Programm(**eintrag))
        except (TypeError, ValueError, AttributeError):
            continue
    return programme


def mit_programm(programme: list[Programm], neu: Programm, statt: int | None) -> list[Programm]:
    """Die Liste mit `neu` am Ende oder an der Stelle `statt`.

    Raises:
        ValueError: wenn ein anderer Eintrag denselben Namen und dasselbe Format hat; zwei gleiche
            Knöpfe ließen sich nicht unterscheiden.
    """
    for nummer, p in enumerate(programme):
        if nummer != statt and (p.name.casefold(), p.format) == (neu.name.casefold(), neu.format):
            raise ValueError(f"'{neu.name}' ist für {neu.format} schon eingetragen.")
    if statt is None:
        return [*programme, neu]
    return [*programme[:statt], neu, *programme[statt + 1 :]]


def ist_aktuell(datei: Path, quelle: Path) -> bool:
    """Ob `datei` schon aus dem jetzigen Stand von `quelle` entstanden ist."""
    return datei.is_file() and datei.stat().st_mtime >= quelle.stat().st_mtime


def umgebung(alt: Mapping[str, str]) -> dict[str, str]:
    """Die Umgebung für ein fremdes Programm, ohne `EIGENE_VARIABLEN`."""
    return {k: v for k, v in alt.items() if not k.upper().startswith(EIGENE_VARIABLEN)}


def starte(programm: Programm, datei: Path) -> None:
    """Startet das Programm mit der Datei; es läuft weiter, wenn Voxwerk schließt.

    Raises:
        FileNotFoundError: wenn es das Programm nicht mehr gibt.
        OSError: wenn es sich nicht starten lässt.
    """
    pfad = Path(programm.pfad)
    if not pfad.is_file():
        raise FileNotFoundError(f"Das Programm '{pfad}' gibt es nicht mehr.")
    subprocess.Popen(
        [str(pfad), str(datei)],
        cwd=str(pfad.parent),
        env=umgebung(os.environ),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        start_new_session=os.name == "posix",
    )
