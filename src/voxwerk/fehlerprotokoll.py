# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fehlerprotokoll für die Oberfläche ohne Konsole.

Ein Doppelklick auf eine `.sopt` startet das Programm mit `pythonw` (siehe `dateizuordnung.py`):
ohne Konsole gibt es keinen `stdout` und keinen `stderr`, ein unerwarteter Fehler verschwände
spurlos. Er wird deshalb in eine Datei geschrieben, und die Oberfläche nennt ihren Ort.
"""

from __future__ import annotations

import os
import sys
import traceback
from datetime import datetime
from pathlib import Path
from types import TracebackType


def standard_ordner() -> Path:
    """Der Ordner für die Protokolle: `%LOCALAPPDATA%\\voxwerk\\fehler`."""
    basis = os.environ.get("LOCALAPPDATA")
    from voxwerk.ordner import programmordner

    wurzel = Path(basis) if basis else Path.home() / ".voxwerk"
    return programmordner(wurzel) / "fehler"


def schreibe_fehlerprotokoll(
    ausnahme: tuple[type[BaseException] | None, BaseException | None, TracebackType | None],
    ordner: Path | None = None,
) -> Path:
    """Schreibt Fehler und Ablauf in eine neue Datei und gibt ihren Pfad zurück.

    Args:
        ausnahme: Das Tripel aus `sys.exc_info()` oder aus `sys.excepthook`.
        ordner: Wohin; ohne Angabe `standard_ordner()`. Er wird angelegt.
    """
    ziel = Path(ordner) if ordner is not None else standard_ordner()
    ziel.mkdir(parents=True, exist_ok=True)
    jetzt = datetime.now()
    datei = ziel / f"fehler_{jetzt:%Y%m%d_%H%M%S}.log"
    nummer = 1
    while datei.exists():  # zwei Fehler in derselben Sekunde
        nummer += 1
        datei = ziel / f"fehler_{jetzt:%Y%m%d_%H%M%S}_{nummer}.log"
    ablauf = "".join(traceback.format_exception(*ausnahme))
    datei.write_text(
        f"Voxwerk, {jetzt:%d.%m.%Y %H:%M:%S}\nPython {sys.version}\n\n{ablauf}",
        encoding="utf-8",
    )
    return datei
