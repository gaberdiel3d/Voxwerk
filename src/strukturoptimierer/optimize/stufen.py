"""Grob-zu-fein: die Topologie grob finden, den Schluss fein rechnen.

Bei 1 mm Voxelkante kostet eine Iteration am Bauteil aus `examples`
73 s, bei 3 mm 4 s. Alle 135 Iterationen fein zu rechnen heisst, 27-mal
feiner zu rechnen, als die Lastpfade es verlangen -- die feine
Aufloesung kommt aus der **Fertigungsregel** (Drittelregel und
Mindestdurchmesser), nicht aus der Statik.

Diese Stufe findet die Topologie deshalb grob und rechnet nur den
Schluss fein.

**Was zwischen den Stufen mitwandert, und was nicht**

| | |
|---|---|
| Dichtefeld | **ja**, nach Ort uebertragen (`design.gitterwechsel`) |
| Normierungen `c_k` der Festigkeit | **ja**, sie sind Skalare je Bedingung |
| Iterationszaehler, und damit p und beta | **ja**, sonst faengt jede Stufe
  bei weichem Material und flacher Projektion neu an |
| Zustand des Optimierers | **nein**, er haengt an der Zahl der Variablen, und die aendert sich |
| Bezugswert der Zielfunktion | **nein**, die Nachgiebigkeit haengt an der
  Diskretisierung; ein alter Bezug skalierte die neue Stufe falsch |
| Warmstartvektoren, AMG-Hierarchie | **nein**, sie haengen an den Freiheitsgraden |
| Zustand der Umschaltung auf b1n | **ja**, aber V*_dil wird neu gesetzt (Gl. 13 auf dem
  neuen Gitter); sonst fiele ein umgeschalteter Lauf in die Kette ohne b1n zurueck |

Die ersten vier Zeilen sind dieselbe Liste, die das Projekt beim
Fortsetzen schon dreimal gekostet hat (Bezugswert, Optimiererzustand,
Normierungen -- und am 25.10.2026 der Warmstart). Ein Stufenwechsel ist
dasselbe Problem in schwerer, deshalb steht sie hier ausgeschrieben.

**Der Abschluss bleibt fein.** Nachbearbeitung, Festigkeitspruefung und
der unabhaengige Nachweis laufen auf dem Ergebnis der letzten Stufe, wie
bisher. Aus einer groben Stufe wird nie eine Festigkeitsaussage.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from strukturoptimierer.core.problem import Aufgabe
from strukturoptimierer.design.gitterwechsel import start_aus_dichte
from strukturoptimierer.optimize.lauf import Laufergebnis, fuehre_lauf_aus
from strukturoptimierer.optimize.schleife import Konstanten, _normierungen_von


@dataclass(frozen=True)
class Stufe:
    """Eine Stufe des Grob-zu-fein-Laufs.

    Args:
        voxelgroesse_mm: Die Kantenlaenge dieser Stufe.
        iterationen: Obergrenze fuer diese Stufe; `None` heisst, bis die
            Abbruchbedingung greift. Die letzte Stufe laesst man meist
            offen, die groben begrenzt man -- dort wird die Topologie
            gesucht und nicht auskonvergiert.
    """

    voxelgroesse_mm: float
    iterationen: int | None = None


# Die Vorgabefolge. **Die Zahlen sind ein Startwert und keine Messung**
# -- sie gehoeren abgestimmt, sobald ein Vergleich gegen einen vollen
# feinen Lauf vorliegt. Hochgerechnet aus den gemessenen Kosten je
# Iteration (3 mm: 4,0 s; 1 mm: 73 s; 1,5 mm interpoliert ~23 s):
# 40 + 25 + 50 Iterationen sind rund 73 Minuten gegen 165 heute.
VORGABESTUFEN: tuple[Stufe, ...] = (
    Stufe(3.0, 40),
    Stufe(1.5, 25),
    Stufe(1.0, None),
)


def stufenfolge(endgroesse_mm: float, stufen: Sequence[Stufe] = VORGABESTUFEN) -> tuple[Stufe, ...]:
    """Die Stufen bis zur gewuenschten Endaufloesung.

    Groebere Stufen als die Endaufloesung werden uebernommen, feinere
    weggelassen, und die letzte Stufe ist **immer** die Endaufloesung
    selbst -- auch wenn sie in der Vorgabe nicht vorkommt. Wer mit 2 mm
    rechnet, bekommt also 3 mm und dann 2 mm; wer mit 4 mm rechnet, nur
    4 mm.

    Raises:
        ValueError: bei unbrauchbarer Endaufloesung.
    """
    if not np.isfinite(endgroesse_mm) or endgroesse_mm <= 0.0:
        raise ValueError(
            f"Die Endaufloesung muss positiv und endlich sein, angegeben ist {endgroesse_mm} mm."
        )
    groebere = tuple(s for s in stufen if s.voxelgroesse_mm > endgroesse_mm)
    letzte = next(
        (s for s in stufen if s.voxelgroesse_mm == endgroesse_mm),
        Stufe(endgroesse_mm, None),
    )
    return (*groebere, letzte)


def fuehre_stufenlauf_aus(
    aufgabe_fuer: Callable[[float], Aufgabe],
    endgroesse_mm: float,
    *,
    stufen: Sequence[Stufe] = VORGABESTUFEN,
    konstanten: Konstanten | None = None,
    mit_festigkeit: bool = False,
    melde: Callable[[str], None] | None = None,
    nach_stufe: Callable[[int, Stufe, Laufergebnis, Aufgabe], None] | None = None,
    uebertragung: str = "naechster",
    **durchreichen,
) -> Laufergebnis:
    """Faehrt die Stufen nacheinander und gibt das Ergebnis der letzten.

    Args:
        aufgabe_fuer: Baut die Aufgabe zu einer Voxelkante. Als Funktion
            und nicht als fertige Aufgabe, damit diese Stufe nichts ueber
            Geometrie und Konfiguration wissen muss -- und damit sie sich
            ohne CAD-Datei pruefen laesst.
        endgroesse_mm: Die Aufloesung, mit der geendet wird. Sie kommt aus
            der Konfiguration des Nutzers; die groben Stufen davor sind
            eine interne Entscheidung des Programms.
        stufen: Die Folge; siehe `VORGABESTUFEN`.
        durchreichen: Weiter an `fuehre_lauf_aus`.

    Returns:
        Das Ergebnis der **letzten** Stufe. Die groben sind Vorarbeit.
    """
    sag = melde if melde is not None else (lambda _text: None)
    k = konstanten if konstanten is not None else Konstanten()
    folge = stufenfolge(endgroesse_mm, stufen)

    ergebnis: Laufergebnis | None = None
    vorige_aufgabe: Aufgabe | None = None
    gefahren = 0
    normierungen: np.ndarray | None = None
    umschaltung = None

    for nummer, stufe in enumerate(folge, start=1):
        aufgabe = aufgabe_fuer(stufe.voxelgroesse_mm)
        start = None
        if ergebnis is not None and vorige_aufgabe is not None:
            start = start_aus_dichte(
                ergebnis.ergebnis.dichte,
                vorige_aufgabe.gitter,
                aufgabe.gitter,
                aufgabe.zonen.aktiv,
                methode=uebertragung,
            )
        grenze = k.max_iterationen if stufe.iterationen is None else gefahren + stufe.iterationen
        sag(
            f"\nStufe {nummer} von {len(folge)}: {stufe.voxelgroesse_mm} mm, "
            f"{aufgabe.gitter.nel} Elemente, bis Iteration {grenze}"
        )

        from dataclasses import replace as _ersetze

        ergebnis = fuehre_lauf_aus(
            aufgabe,
            konstanten=_ersetze(k, max_iterationen=grenze),
            start=start,
            erste_iteration=gefahren,
            # **Kein Bezugswert und kein Optimiererzustand von vorher.**
            # Die Nachgiebigkeit haengt an der Diskretisierung, und MMAs
            # Zustand an der Zahl der Variablen. Beide zu uebernehmen
            # hiesse, die neue Stufe falsch zu skalieren.
            normierungen=normierungen if mit_festigkeit else None,
            mit_festigkeit=mit_festigkeit,
            umschaltung=umschaltung,
            **durchreichen,
        )
        # **Aufsummieren, nicht zuweisen.** `Ergebnis.iterationen` zaehlt
        # die Iterationen **dieser** Stufe, nicht die absolute Nummer.
        # Zugewiesen waere der Zaehler bei der dritten Stufe
        # zurueckgesprungen, und mit ihm p und beta -- der feine Lauf
        # haette wieder bei weichem Material angefangen.
        gefahren += ergebnis.ergebnis.iterationen
        vorige_aufgabe = aufgabe
        normierungen = _normierungen_von(ergebnis.funktionale)
        if ergebnis.ergebnis.umschaltung is not None:
            umschaltung = ergebnis.ergebnis.umschaltung.neue_schranke()
        sag(
            f"  fertig nach Iteration {gefahren} ({ergebnis.ergebnis.abbruchgrund}), "
            f"Nachgiebigkeit {ergebnis.ergebnis.nachgiebigkeit:.6f}"
        )
        if nach_stufe is not None:
            nach_stufe(nummer, stufe, ergebnis, aufgabe)

    if ergebnis is None:  # pragma: no cover - `stufenfolge` liefert immer eine
        raise RuntimeError("Die Stufenfolge war leer; das darf nicht vorkommen.")
    return ergebnis
