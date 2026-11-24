# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Den Lauf mit niedrigerer Priorität rechnen, damit der PC bedienbar bleibt.

Ein Lauf nutzt mehrere Kerne und viel Speicherbandbreite. Mit normaler Priorität nimmt er anderen
Programmen und dem Fenster selbst die Luft; der Nutzer sagte im M8-Test, der Rechner sei „zu
intensiv für den PC“ (24.11.2026). Unter „unter normal“ bekommt jedes Programm mit normaler
Priorität den Vortritt, der Lauf nimmt, was frei bleibt. Die Rechnung und ihr Ergebnis ändern
sich nicht; nur die Reihenfolge, in der das Betriebssystem Rechenzeit verteilt.

**Nur Windows.** Dort gibt es die Prioritätsklasse je Prozess und sie lässt sich zurücksetzen. Unter
Linux und macOS lässt sich eine einmal gesenkte Priorität ohne Sonderrechte nicht zurücknehmen; dort
bleibt es vorerst bei der normalen (offener Punkt, keine Messung).
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager

UNTER_NORMAL = 0x00004000
"""`BELOW_NORMAL_PRIORITY_CLASS` der Windows-Programmierschnittstelle."""


@contextmanager
def niedrige_prioritaet(aktiv: bool = True) -> Iterator[bool]:
    """Setzt für die Dauer des Blocks die Prioritätsklasse des Prozesses auf „unter normal“.

    Args:
        aktiv: ``False`` lässt alles, wie es ist.

    Yields:
        ``True``, wenn die Priorität gesenkt wurde; sonst ``False`` (anderes System, ausgeschaltet
        oder vom Betriebssystem abgelehnt). Eine Ablehnung ist kein Fehler: Der Lauf rechnet dann
        mit der Priorität, die er hat.

    Danach, auch nach einer Ausnahme, gilt wieder die vorige Klasse.
    """
    if not aktiv or sys.platform != "win32":
        yield False
        return
    import ctypes
    from ctypes import wintypes

    # Ein eigener Zugang mit richtigen Typen: Ohne sie schneidet ctypes das Pseudo-Handle des
    # Prozesses (-1) auf 32 Bit ab, die Aufrufe schlagen still fehl, und die Priorität bliebe
    # normal (so gesehen im Test, 24.11.2026).
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined]
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GetPriorityClass.argtypes = [wintypes.HANDLE]
    kernel.GetPriorityClass.restype = wintypes.DWORD
    kernel.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel.SetPriorityClass.restype = wintypes.BOOL
    prozess = kernel.GetCurrentProcess()
    vorher = int(kernel.GetPriorityClass(prozess))
    gesetzt = bool(vorher) and bool(kernel.SetPriorityClass(prozess, UNTER_NORMAL))
    try:
        yield gesetzt
    finally:
        if gesetzt:
            kernel.SetPriorityClass(prozess, vorher)
