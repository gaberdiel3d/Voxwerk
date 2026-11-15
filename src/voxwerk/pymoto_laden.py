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
"""

from __future__ import annotations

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
    return pymoto
