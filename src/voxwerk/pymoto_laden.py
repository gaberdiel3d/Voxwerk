# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""pyMOTO importieren, ohne dass es sich ein Fenstersystem greift.

## Das Problem, und es ist keines von uns

`pymoto/modules/io.py` ruft beim Import **fest verdrahtet**
`matplotlib.use("TkAgg")`. Laeuft im selben Prozess schon eine
Qt-Anwendung, verweigert matplotlib das:

    ImportError: Cannot load backend 'TkAgg' which requires the 'tk'
    interactive framework, as 'qt' is currently running

Damit ist **jeder Lauf aus der Oberflaeche heraus** betroffen: Der Knopf
"Generieren" baut die Funktionale, die bauen den FE-Operator, der importiert
pyMOTO -- und das stirbt, weil ein Fenster offen ist. Keine Umgebungsvariable
hilft, denn `matplotlib.use` wird ausdruecklich aufgerufen und nicht nur als
Vorgabe gelesen.

Gefunden wurde es nicht im Betrieb, sondern durch eine Testreihenfolge: Ein
Qt-Test vor den Lauftests, und zwoelf Tests scheiterten, die einzeln gruen
waren. Der Reflex waere gewesen, den Qt-Test zu isolieren -- dann waere der
Fehler erst dem ersten Nutzer aufgefallen, der auf "Generieren" drueckt.

## Die Loesung, und was sie kostet

Waehrend des Imports wird `matplotlib.use` stillgelegt. Das ist ein Eingriff
in eine fremde Bibliothek und waere sonst keine gute Idee; hier ist er eng
begrenzt (genau ein Import), umkehrbar (danach steht die echte Funktion
wieder da) und begruendet: **Die Engine zeichnet nichts.** Was pyMOTO an
Zeichenmodulen mitbringt, benutzen wir nicht.

Wer pyMOTO braucht, ruft `lade()` statt `import pymoto`.

## Zweiter Eingriff: gespeicherte Importfehler

`pymoto.modules.autodiff` fängt beim Import das Fehlen von JAX und autograd ab und **bewahrt die
Fehler samt Rückverfolgung auf Modulebene auf** (`_jax_error`, `_autograd_error`). Die Frames der
Rückverfolgung reichen über `f_back` bis zu dem, der pyMOTO zuerst geladen hat -- bei uns der
erste `FEOperator` mit `baue_funktionale` und `fuehre_lauf_aus` samt allen lokalen Variablen. Der
Operator des ersten Laufs (Muster, Mehrgitter, Funktionale; bei 1 mm rund 2 GB) blieb so bis zum
Programmende im Speicher (Testliste S2, gefunden am 18.11.2026 mit `gc.get_referrers`). `lade()`
löscht darum die Rückverfolgung dieser Fehler; die Meldung bleibt, nur der Frame-Verweis nicht.
"""

from __future__ import annotations

import sys
from types import ModuleType


def lade() -> ModuleType:
    """Importiert pyMOTO und laesst matplotlib dabei in Ruhe.

    Nach dem ersten Mal ist das Modul geladen und der Aufruf kostet nichts
    -- Python gibt es aus `sys.modules` zurueck.
    """
    import matplotlib

    echte_use = matplotlib.use

    def _nicht_umschalten(*_args, **_kwargs) -> None:
        """Nimmt den Wunsch entgegen und tut nichts."""

    matplotlib.use = _nicht_umschalten  # type: ignore[assignment]
    try:
        import pymoto
    finally:
        matplotlib.use = echte_use  # type: ignore[assignment]
    _loesche_rueckverfolgungen()
    return pymoto


def _loesche_rueckverfolgungen() -> None:
    """Entfernt die Rückverfolgung gespeicherter Ausnahmen auf Modulebene der pyMOTO-Module."""
    for name, modul in list(sys.modules.items()):
        if not name.startswith("pymoto") or modul is None:
            continue
        for wert in list(vars(modul).values()):
            if isinstance(wert, BaseException) and wert.__traceback__ is not None:
                wert.__traceback__ = None
