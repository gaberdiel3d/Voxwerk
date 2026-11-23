# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""pyMOTO für Tests laden, ohne von `tkinter` abzuhängen.

`pytest.importorskip("pymoto")` importiert pyMOTO unmittelbar. Dabei ruft `pymoto/modules/io.py`
`matplotlib.use("TkAgg")` auf; ist `pyplot` schon geladen und fehlt `tkinter` (Ubuntu ohne
`python3-tk`), scheitert der Import mit "No module named 'tkinter'". Die Tests wurden dann
übersprungen, und der halb geladene Zustand ließ im selben Lauf einen anderen Test scheitern
(Linux-Testlauf 23.11.2026). `voxwerk.pymoto_laden.lade` legt `matplotlib.use` während des Imports
still und ist der Weg, den auch das Programm geht.
"""

from __future__ import annotations

from types import ModuleType

import pytest


def pymoto_oder_ueberspringen() -> ModuleType:
    """pyMOTO über `lade()`; nur wenn es gar nicht installiert ist, wird übersprungen."""
    from voxwerk.pymoto_laden import lade

    try:
        return lade()
    except ModuleNotFoundError as fehler:
        if fehler.name == "pymoto":
            pytest.skip("pymoto ist nicht installiert", allow_module_level=True)
        raise
