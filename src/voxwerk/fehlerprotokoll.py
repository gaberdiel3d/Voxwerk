# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fehlerprotokoll für die Oberfläche ohne Konsole.

Ein Doppelklick auf eine `.sopt` startet das Programm mit `pythonw` (siehe `dateizuordnung.py`):
ohne Konsole gibt es keinen `stdout` und keinen `stderr`, ein unerwarteter Fehler verschwände
spurlos. Er wird deshalb in eine Datei geschrieben, und die Oberfläche nennt ihren Ort. Das gilt
auch für die Rechenfäden, die ihre Fehler selbst abfangen (`protokoll_hinweis`).
"""

from __future__ import annotations

import os
import sys
import traceback
from datetime import datetime
from importlib import metadata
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

    Der Benutzerordner steht als `~` darin: Die Datei ist zum Weitergeben gedacht.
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
    zuhause = str(Path.home())
    # Dateifehler zeigen den Pfad als `repr`, unter Windows also mit doppelten Schrägstrichen.
    for form in (zuhause.replace("\\", "\\\\"), zuhause, zuhause.replace("\\", "/")):
        ablauf = ablauf.replace(form, "~")
    try:
        fassung = metadata.version("voxwerk")
    except metadata.PackageNotFoundError:
        fassung = "?"
    datei.write_text(
        f"Voxwerk {fassung}, {jetzt:%d.%m.%Y %H:%M:%S}\nPython {sys.version}\n\n{ablauf}",
        encoding="utf-8",
    )
    return datei


def ist_erwartet(fehler: BaseException) -> bool:
    """Ob `fehler` eine eigene Meldung an den Nutzer ist und kein Programmfehler.

    Eingabefehler sind im ganzen Programm ein `ValueError` aus einem `raise`. NumPy wirft bei
    falschen Feldgrößen auch einen `ValueError`, dann endet der Ablauf aber in einer Rechenzeile.
    """
    if not isinstance(fehler, ValueError):
        return False
    ablauf = traceback.extract_tb(fehler.__traceback__)
    return bool(ablauf) and (ablauf[-1].line or "").startswith("raise")


def protokoll_hinweis(
    fehler: BaseException, ordner: Path | None = None, *, immer: bool = False
) -> str:
    """Protokolliert einen unerwarteten Fehler; gibt den Zusatz für die Meldung zurück.

    Leer bei einer eigenen Meldung (`ist_erwartet`) und wenn sich die Datei nicht schreiben lässt:
    Der eigentliche Fehler darf darüber nicht verloren gehen. `immer` protokolliert auch eine eigene
    Meldung: für Stellen, an denen sie niemand abgefangen hat.
    """
    if not immer and ist_erwartet(fehler):
        return ""
    try:
        datei = schreibe_fehlerprotokoll((type(fehler), fehler, fehler.__traceback__), ordner)
    except OSError:
        return ""
    return f"\n\nProtokoll: {datei}"
