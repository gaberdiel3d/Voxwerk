# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Einheiten der Oberfläche -- nur Anzeige und Eingabe.

Der Nutzer darf Länge, Kraft, Spannung und Masse in Zoll-Einheiten sehen
und eintippen. Das ist **eine Frage der Schnittstelle**, keine der Rechnung:

- Intern bleibt alles in mm, t, s, N, MPa (Konzept, "Einheiten"). Eine
  Umrechnung gibt es nur hier, an der Grenze zum Nutzer.
- Die Konfigurationsdatei (YAML), Berichte und die Konsole bleiben in
  mm, N, MPa. Die Einstellung betrifft sie nicht.
- Die Einheit der Markerdatei (`bauraum.einheit`) ist eine Eigenschaft
  des Projekts und gehört nicht hierher.

Das Modul kennt kein Qt und keinen Zustand; die Wahl ist ein Wert, den das
Fenster hält und den Dialoge und Felder übergeben bekommen.

**Warum ein Feld den internen Wert behält** (siehe `qt/einheitenfeld.py`):
Wer mm in Zoll und zurück anzeigt, rundet jedes Mal auf die Stellen des
Feldes. Hielte das Feld nur die angezeigte Zahl, driftete der Wert beim
Hin- und Herschalten. Dieses Modul liefert deshalb nur die Umrechnung und
die Stellenzahl, die einen Rundlauf innerhalb der Eingabegenauigkeit hält.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

from voxwerk.ui import zahlen

GROESSEN: tuple[str, ...] = ("laenge", "kraft", "spannung", "masse", "moment")
"""Die Größen, für die es eine Einheit zu wählen gibt."""

GRAMM_IN_T = 1.0e-6
"""Eine Masse von einem Gramm in Tonnen -- die Oberfläche rechnet Massen in g."""

_TONNEN_JE_POUND = 0.45359237e-3
"""0,45359237 kg je lb (internationales Pfund, exakt per Definition)."""


@dataclass(frozen=True)
class Einheit:
    """Eine Einheit, bezogen auf die interne.

    `faktor` ist der Wert der **internen** Einheit je einer dieser Einheit:
    `intern = anzeige * faktor`.
    """

    name: str
    groesse: str
    faktor: float


_EINHEITEN: dict[str, tuple[Einheit, ...]] = {
    "laenge": (
        Einheit("mm", "laenge", 1.0),
        Einheit("in", "laenge", 25.4),
    ),
    "kraft": (
        Einheit("N", "kraft", 1.0),
        Einheit("kN", "kraft", 1000.0),
        Einheit("lbf", "kraft", 4.4482216152605),
    ),
    "spannung": (
        Einheit("MPa", "spannung", 1.0),
        Einheit("psi", "spannung", 0.006894757293168),
    ),
    "masse": (
        Einheit("g", "masse", GRAMM_IN_T),
        Einheit("kg", "masse", 1.0e-3),
        Einheit("lb", "masse", _TONNEN_JE_POUND),
    ),
    "moment": (
        Einheit("N·mm", "moment", 1.0),
        Einheit("N·m", "moment", 1000.0),
        Einheit("lbf·in", "moment", 4.4482216152605 * 25.4),
    ),
}


def namen(groesse: str) -> tuple[str, ...]:
    """Die wählbaren Einheiten einer Größe, die erste ist die metrische.

    Raises:
        ValueError: bei einer unbekannten Größe.
    """
    if groesse not in _EINHEITEN:
        raise ValueError(f"Unbekannte Größe '{groesse}'. Möglich sind: {', '.join(GROESSEN)}.")
    return tuple(x.name for x in _EINHEITEN[groesse])


def einheit(groesse: str, name: str) -> Einheit:
    """Die Einheit `name` der Größe `groesse`.

    Raises:
        ValueError: bei einer unbekannten Einheit -- lieber eine Meldung
            als still bei der alten zu bleiben.
    """
    moegliche = namen(groesse)
    for kandidat in _EINHEITEN[groesse]:
        if kandidat.name == name:
            return kandidat
    raise ValueError(f"Unbekannte Einheit '{name}'. Möglich sind: {', '.join(moegliche)}.")


def nach_anzeige(wert_intern: float, e: Einheit) -> float:
    """Der interne Wert in der Einheit `e`."""
    return wert_intern / e.faktor


def nach_intern(wert_anzeige: float, e: Einheit) -> float:
    """Ein Wert in der Einheit `e` als interner Wert."""
    return wert_anzeige * e.faktor


def stellen(e: Einheit, aufloesung_intern: float) -> int:
    """Wie viele Nachkommastellen ein Feld in `e` braucht.

    `aufloesung_intern` ist der kleinste Schritt, den die Eingabe in der
    internen Einheit unterscheidet (0,01 mm, 0,1 MPa, ...). Ein Schritt in
    der Anzeige ist `faktor * 10^-d` intern; er darf die Eingabeauflösung
    nicht überschreiten, sonst veränderte der Rundlauf intern -> Anzeige ->
    intern den Wert über die Eingabegenauigkeit hinaus:

        d >= log10(faktor / aufloesung_intern)

    Beispiel: 0,01 mm in Zoll ergibt 4 Stellen (1 Schritt = 0,0001 in =
    0,00254 mm), in mm bleiben es 2.

    Raises:
        ValueError: bei einer Auflösung, die nicht positiv ist.
    """
    if not aufloesung_intern > 0.0:
        raise ValueError(f"Die Auflösung muss positiv sein, nicht {aufloesung_intern}.")
    verhaeltnis = math.log10(e.faktor / aufloesung_intern)
    # Die kleine Toleranz fängt Rundung auf exakten Zehnerpotenzen ab
    # (1e-3 / 1e-8 ist nicht genau 1e5).
    return max(0, math.ceil(verhaeltnis - 1.0e-9))


def suffix(e: Einheit) -> str:
    """Das Suffix eines Zahlenfeldes: Leerzeichen und Name."""
    return f" {e.name}"


def formatiere(
    wert_intern: float, e: Einheit, aufloesung_intern: float, *, mit_einheit: bool = True
) -> str:
    """Ein interner Wert als Text in der Einheit `e`, mit dem eingestellten Dezimalzeichen."""
    text = zahlen.zahl(nach_anzeige(wert_intern, e), stellen(e, aufloesung_intern))
    return f"{text} {e.name}" if mit_einheit else text


def formatiere_flaeche(wert_mm2: float, laenge: Einheit, stellen_: int) -> str:
    """Ein Flächeninhalt in der Längeneinheit zum Quadrat, mit dem eingestellten Dezimalzeichen."""
    return f"{zahlen.zahl(wert_mm2 / laenge.faktor**2, stellen_)} {laenge.name}²"


@dataclass(frozen=True)
class Einheitenwahl:
    """Welche Einheit je Größe angezeigt wird.

    Voreingestellt ist metrisch (mm, N, MPa, g, N·mm). Jede Einheit wird beim
    Anlegen geprüft.
    """

    laenge: str = "mm"
    kraft: str = "N"
    spannung: str = "MPa"
    masse: str = "g"
    moment: str = "N·mm"

    def __post_init__(self) -> None:
        for groesse in GROESSEN:
            einheit(groesse, getattr(self, groesse))

    def einheit(self, groesse: str) -> Einheit:
        """Die gewählte Einheit der Größe."""
        return einheit(groesse, getattr(self, groesse))

    def als_woerterbuch(self) -> dict[str, str]:
        """Für die Qt-Ablage."""
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def aus_woerterbuch(cls, daten: dict[str, str]) -> Einheitenwahl:
        """Aus der Qt-Ablage zurück.

        Raises:
            ValueError: wenn ein Eintrag fehlt oder eine Einheit unbekannt ist.
        """
        fehlend = [g for g in GROESSEN if g not in daten]
        if fehlend:
            raise ValueError(f"In den Einheiten fehlt: {', '.join(fehlend)}.")
        return cls(**{g: str(daten[g]) for g in GROESSEN})


METRISCH = Einheitenwahl()
