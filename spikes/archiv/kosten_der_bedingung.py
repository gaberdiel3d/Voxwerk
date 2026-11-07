"""Was die Festigkeitsbedingung einen Lauf kostet.

Die Zahl steht in `befunde.md` ("Durchsicht nach M6"), war bis jetzt aber nur
aus einem Wegwerfskript belegt. Hier ist sie reproduzierbar -- und sie laeuft
ueber `_messung.vergleiche`, also mit Vorlauf, beiden Reihenfolgen und
Normierung auf die Iterationszahl.

**Dieser Fall ist der Grund, warum es `_messung` gibt.** Drei Anlaeufe von
Hand gaben einen *negativen* Aufpreis -- die Bedingung sei schneller --, was
bei einer zusaetzlichen adjungierten Loesung je Iteration nicht sein kann.
Erst mit Vorlauf und beiden Reihenfolgen stand das Vorzeichen fest.

**Zur Bemassung.** Die beiden Aufgaben sind hier **nicht** nach
`_bemassung` gueltig -- sie sind bewusst klein gehalten, weil eine bemasste
Aufgabe (ab rund 11 500 Elementen) je Lauf Minuten kostet und hier fuenf
Laeufe je Groesse anfallen. Das ist zulaessig, weil gemessen wird, was **eine
Iteration** kostet, und nicht, wie der Lauf konvergiert: Der Aufpreis je
Iteration haengt an der Elementzahl und am Loeser, nicht daran, ob der Filter
ueberlastet ist. Fuer jede Aussage ueber Konvergenz waere die Bemassung
dagegen noetig.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from _messung import vergleiche  # noqa: E402
from festigkeitsbedingung import kragarm  # noqa: E402

from strukturoptimierer.optimize import Konstanten  # noqa: E402
from strukturoptimierer.optimize.lauf import fuehre_lauf_aus  # noqa: E402

KONSTANTEN = Konstanten(max_iterationen=40)


def main() -> None:
    for nelx, nely, nelz, h in ((30, 15, 5, 1.0), (44, 22, 6, 0.7)):
        aufgabe = kragarm(nelx, nely, nelz, h, 1.5, 100.0)

        def lauf(mit: bool, a=aufgabe) -> int:
            """Rechnet und meldet **seine** Iterationszahl als Arbeitsmenge.

            Die beiden Laeufe brechen zu verschiedenen Zeitpunkten ab; ihre
            Gesamtzeiten sind deshalb nicht vergleichbar. Genau das war der
            erste der drei Fehler.
            """
            return fuehre_lauf_aus(
                a, konstanten=KONSTANTEN, mit_festigkeit=mit
            ).ergebnis.iterationen

        print(f"\n{aufgabe.gitter.nel} Elemente:", flush=True)
        ergebnis = vergleiche(
            {"ohne Bedingung": lambda: lauf(False), "mit Bedingung": lambda: lauf(True)}
        )
        print(ergebnis, flush=True)
        aufpreis = ergebnis.aufpreis("ohne Bedingung", "mit Bedingung")
        print(f"  Aufpreis: {100 * aufpreis:+.1f} %", flush=True)
        if aufpreis < 0.0 and not ergebnis.strittig:
            print(
                "  ACHTUNG: Ein negativer Aufpreis kann nicht sein -- die Bedingung "
                "rechnet je Iteration zusaetzlich eine adjungierte Loesung. Dann ist "
                "der Aufbau falsch, nicht der Code.",
                flush=True,
            )


if __name__ == "__main__":
    main()
