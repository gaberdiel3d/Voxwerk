# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Prüfungen am fertigen Netz -- erreicht die Aufgabe es überhaupt noch?

## Der Befund, der dieses Modul ausgelöst hat

Beim Bau des Nachweises am Tetraedernetz (24.10.2026) scheiterte schon
der erste Schritt: Das Lager traf das fertige Netz nicht. Nachgemessen
am Testteil, 150 Iterationen, 50 % Reduktion:

| | STL reicht von … bis | Lager entfernt | Kraft entfernt |
|---|---|---|---|
| ohne geschützte Zonen | 2,18 – 21,76 mm | 2,18 mm | 2,24 mm |
| mit geschützten Zonen | 0,00 – 24,00 mm | 0,000 mm | 0,000 mm |

**Das gedruckte Teil berührte weder Lager noch Lasteinleitung.** Der
Optimierer lässt dort graues Material stehen (gemessen: Dichte 0,39 bis
0,49), die Binarisierung schneidet es weg, die Glättung zieht die
Flächen weiter ein -- und der CAD-Boolean setzt nichts zurück, er
schneidet nur zu.

**Das Voxel-FE merkt davon nichts.** Dort existieren die Lastknoten im
Gitter weiter, und graues Material trägt mit SIMP-Steifigkeit. Der
Bericht sagte "hält", über ein Bauteil, das die Last gar nicht
aufnehmen kann.

## Die Abhilfe steht im Programm

Eine geschützte Zone an Lager und Last hält das Material: Sie hat
Dichte 1, übersteht jede Schwelle, und der Vereinigungsschritt des
Booleans setzt sie exakt wieder ein. Im Fenster genügt dafür ein
Offset beim Markieren.
"""

from __future__ import annotations

import math
import pickle
import tempfile
from collections.abc import Callable
from concurrent.futures import BrokenExecutor, Future
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:  # pragma: no cover -- nur fuer die Typpruefung
    from skfem import Basis

from voxwerk.core.bewegung import gemeinsame_punkte
from voxwerk.core.frequenz import Frequenzbereich, oberes_ende_Hz
from voxwerk.strength.auswertung import NACHBARLAGEN
from voxwerk.validation.bohrungen import (
    Schiefstellung,
    lastbohrungen_am_netz,
    schiefstellung_von,
)
from voxwerk.validation.knicken import Knickbefund, Knickfall
from voxwerk.validation.kraftgrenzen import (
    VERSCHIEBUNG,
    Grenzbefund,
    engste,
    kraftgrenzen_am_netz,
    pruefe_kraftgrenzen,
)
from voxwerk.validation.lagerkraefte import (
    SUMME_STIMMT_NICHT,
    Lagerkraft,
    Verformung,
    lagerkraefte_von,
    lagerstellen_am_netz,
    reaktionspunkte,
    verformung_von,
)
from voxwerk.validation.resonanz import Resonanzbefund

ANTEIL_VOXELKANTE = 0.5
"""Ab welchem Abstand gewarnt wird, als Anteil der Voxelkante.

Gemessen: Im schlechten Fall lagen 2,18 mm zwischen Lagerfläche und
Netz (Voxelkante 2 mm), im guten 0,000 mm. Dazwischen ist viel Platz;
die halbe Voxelkante trennt beide sicher und meldet nicht bei jeder
Facettierung.

**Unabhängig vom Band des Nachweises** (`RAND_TOLERANZ_MM`). Die Warnung
misst, ob das *gedruckte* Bauteil die Auswahl nach Binarisierung und
Glättung noch erreicht -- gemessen am kleinsten Abstand eines Eckpunkts
des fertigen Netzes (`ergebnis.stl`) zur Auswahl. Was dort sinnvoll zu
melden ist, begrenzt die Voxelauflösung, nicht der Nachweis; sie gilt
deshalb auch für Läufe ohne Nachweis.

Vom 01.11.2026 an war die Grenze kurz durch das Band gedeckelt, damit die
Warnung käme, bevor der Nachweis die Auswahl nicht mehr findet. Das war
ein Fehler: Der Deckel beanstandete auch Läufe mit `--kein-nachweis`, und
scheitert der Nachweis am Band (Haut weiter als `RAND_TOLERANZ_MM` von der
Auswahl), meldet er das selbst, mit Toleranz und Abhilfe (siehe
`randbedingungen_am_netz`). Das Band stattdessen weiter zu machen ist
gemessen schlechter (siehe `RAND_TOLERANZ_MM`).
"""

ABHILFE = (
    "Abhilfe: die Fläche als geschützten Bereich markieren -- im Fenster genügt "
    "ein Offset beim Markieren."
)
"""Was gegen eine Auswahl neben dem gedruckten Teil hilft.

Begründung im Modulkopf ("Die Abhilfe steht im Programm"). Steht bei der
Warnung und bei jedem Grund, aus dem der Nachweis eine Auswahl nicht findet.
"""


@dataclass(frozen=True)
class Erreichbarkeit:
    """Wie weit eine Auswahl vom fertigen Netz entfernt ist."""

    art: str
    name: str
    abstand_mm: float
    grenze_mm: float

    @property
    def erreicht(self) -> bool:
        return self.abstand_mm <= self.grenze_mm

    def als_text(self) -> str:
        if self.erreicht:
            return f"{self.art} '{self.name}': am Netz ({self.abstand_mm:.3f} mm)"
        return (
            f"{self.art} '{self.name}' liegt {self.abstand_mm:.3f} mm vom fertigen Netz "
            f"entfernt (Grenze {self.grenze_mm:.3f} mm). Das fertige Bauteil reicht dort "
            "nicht hin: Die Binarisierung hat das graue Material an der Einleitung "
            "weggeschnitten, die Glättung die Fläche weiter eingezogen. **Die Rechnung "
            f"gilt damit für ein anderes Bauteil als das fertige.** {ABHILFE}"
        )


def pruefe_erreichbarkeit(
    konfiguration: Any,
    system: Any,
    netz: Any,
    voxelkante_mm: float,
    anteil: float = ANTEIL_VOXELKANTE,
) -> tuple[Erreichbarkeit, ...]:
    """Misst für jedes Lager und jede Kraft den Abstand zum fertigen Netz.

    Args:
        konfiguration: Die gelesene Konfiguration -- sie trägt die
            Auswahlangaben.
        system: Das Druckkoordinatensystem des Aufbaus.
        netz: Das fertige Dreiecksnetz, im Druckkoordinatensystem.
        voxelkante_mm: Für die Grenze.
        anteil: Anteil der Voxelkante, ab dem gewarnt wird.

    Returns:
        Je Lager und Kraft ein Befund, in der Reihenfolge der Datei.

    Raises:
        ValueError: wenn das Netz keine Punkte hat oder die Voxelkante
            unbrauchbar ist.
    """
    from voxwerk.config.lesen import auswahlen_von
    from voxwerk.geometry_in.aufbau import _flaechenauswahl, auswahlname

    if not math.isfinite(voxelkante_mm) or voxelkante_mm <= 0.0:
        raise ValueError(
            f"Die Voxelkante muss positiv und endlich sein, angegeben ist {voxelkante_mm} mm."
        )
    punkte = np.asarray(netz.vertices, dtype=np.float64)
    if punkte.size == 0:
        raise ValueError("Das Netz hat keine Punkte; daran lässt sich nichts messen.")

    grenze = float(anteil) * float(voxelkante_mm)
    befunde: list[Erreichbarkeit] = []
    for art, angaben in (
        ("Lager", konfiguration.lager),
        ("Feder", getattr(konfiguration, "federn", ())),
        ("Kraft", konfiguration.kraefte),
    ):
        for angabe in angaben:
            for i, roh in enumerate(auswahlen_von(angabe)):
                name = auswahlname(angabe.name, i)
                auswahl = _flaechenauswahl(roh, name, system, art)
                befunde.append(
                    Erreichbarkeit(
                        art=art,
                        name=name,
                        # Mit Abstand auch jenseits der Enden: `abstand` ist dort unendlich, und
                        # eine glatte Bohrung hat oft nur Netzpunkte auf ihren beiden Rändern, mit
                        # Rundung knapp außerhalb (Component7, 31.12.2026).
                        abstand_mm=float(np.min(auswahl.zonenabstand(punkte))),
                        grenze_mm=grenze,
                    )
                )
    return tuple(befunde)


def warnungen(befunde: tuple[Erreichbarkeit, ...]) -> tuple[str, ...]:
    """Die Sätze zu den Befunden, die nicht erreicht werden."""
    return tuple(b.als_text() for b in befunde if not b.erreicht)


# --------------------------------------------------------------------------- #
# Der Nachweis am Tetraedernetz
# --------------------------------------------------------------------------- #

NACHWEIS_MINDESTKANTE_MM = 2.0
"""Die feinste Tetraederkante, mit der nachgewiesen wird, in mm.

**Bis zum 26.10.2026 folgte die Netzgröße der Voxelkante** (`groesse =
ELEMENTFAKTOR * h` mit `ELEMENTFAKTOR = 1.0`). Begründet war das mit
einer Messung, die das gar nicht trägt: "2 mm und 1,5 mm geben 21,86
und 21,90 N*mm -- 0,2 Prozent auseinander. Die Voxelkante genügt also;
feiner kostet nur Zeit." Das ist eine Aussage über eine **Obergrenze**,
aus der eine Kopplung geworden war.

Nachgemessen am Bauteil aus `examples`, am selben STL und diesmal
**mit dem Festigkeitsindex**, den die alte Messung nicht geprüft hatte:

| Elementgröße | Zeit | Nachgiebigkeit | Auslastung |
|---|---|---|---|
| 1,00 mm | 1.033 s | **Speicher erschöpft** | -- |
| 1,25 mm | 450 s | **Speicher erschöpft** | -- |
| 1,50 mm | 4.902 s | 8,0030 | 0,03801 |
| 2,00 mm | 841 s | 8,0207 (+0,22 %) | 0,03804 (+0,09 %) |
| 3,00 mm | 405 s | 8,0120 (+0,11 %) | 0,03791 (-0,27 %) |
| 4,00 mm | 387 s | 8,0191 (+0,20 %) | 0,03791 (-0,25 %) |

Zwei Dinge folgen daraus. Erstens ist die Genauigkeit von 1,5 bis 4 mm
flach -- in Steifigkeit **und** Festigkeit. Zweitens ist der Nachweis
bei 1 mm gar nicht durchführbar: `skfem.solve` nimmt SuperLU, also eine
direkte Zerlegung, und die sprengt mit 24 GB RAM den Speicher. Ein
Lauf mit 1 mm Voxelkante wäre nach drei Stunden genau hier gescheitert.

**Gewählt sind 2,0 mm**, nicht die billigeren 3 oder 4: Gemessen ist
das an **einem** Bauteil, dessen dünnste Richtung 25 mm misst. Ein
zierlicheres Teil braucht ein feineres Netz, und 2,0 mm lässt dafür
Luft, ohne an die Speichergrenze zu kommen (1,25 mm scheitert schon).
Wer es genauer braucht, setzt `mindestkante_mm`.

**Die Speicherzahlen der Tabelle gelten für SuperLU.** Am 07.11.2026
scheiterte auch das 2-mm-Netz eines 1-mm-Laufs an SuperLU; seitdem rechnet
`automatisch` ohne PARDISO iterativ (CG mit AMG, `tetraeder_fe.LOESER`), und
dasselbe Netz braucht 9,7 GB Prozessspitze, die im Zusammenbau der Matrix
liegt. Ob 1,0 und 1,25 mm damit durchführbar werden, ist nicht gemessen.
"""

VERNETZUNGEN_HOECHSTENS = 2
"""So oft wird ein mangelhaftes Nachweisnetz höchstens erzeugt (`_vernetze_geprueft`).

Am U-Halter hatte eines von sechs Netzen einen Mangel (17.12.2026). Ein dritter Versuch kostete
an einem Bauteil, dessen Form den Mangel jedes Mal auslöst, nur Zeit.
"""

ORDNUNG = 2
"""Quadratische Tetraeder. Lineare sind bei Biegung zu steif."""

RAND_TOLERANZ_MM = 0.5
"""Das Band um Lager und Last auf dem Tetraedernetz, in mm.

Eine Randfacette gehört zur Auswahl, wenn ihr Mittelpunkt höchstens so weit
entfernt liegt (siehe `randbedingungen_am_netz`).

**Bis zum 31.10.2026 war das die Voxelkante `h`**, und das Lager sperrte jeden
P2-Knoten im Band, auch innere. Gemessen am Bauteil aus `examples`
(`spikes/rand_regel_vergleich.py`, docs/arbeitsstand.md, "Lagerregel, eigenes
Gitter-Netz und Verkaufsfrage"): Mit dieser Regel hing c stark an der Toleranz,
und sie klemmte bei fTetWild 3.290 statt 1.285 Knoten wie bei Gmsh -- sie
verdeckte einen Teil des Abstands zwischen den Vernetzern. Mit der
Facettenregel ändern 0,5 gegen 0,3 mm c um +0,1 % (Gmsh) und +0,2 % (fTetWild).

**Gewählt sind 0,5 mm**, das obere Ende des gemessenen Bereichs: Es lässt der
Facettierung der Haut am meisten Spiel, ohne dass das Ergebnis sich ändert.
Gemessen ist das an **einem** Bauteil bei 1 mm Voxelkante.

**Weiter ist gemessen schlechter.** Facettenregel, c am Bauteil bei 3 mm
Netz (`spikes/rand_regel_vergleich.py`), Band 0,3 / 0,5 / 0,75 / 1,0 / 1,5 mm:
Gmsh 8,383 / 8,377 / 8,264 / 8,244 / 8,227, fTetWild 9,059 / 9,040 / 8,963 /
8,878 / 8,797. Ab 0,75 mm verschiebt sich c um 0,9 bis 2,7 %. Eine Auswahl,
die die Haut um mehr als das Band verfehlt, meldet `randbedingungen_am_netz`
mit Abhilfe, statt sie mit einem breiteren Band zu suchen.
"""

VORSCHRIFT_UNGEEICHT = (
    "Die Auswertevorschrift am Netz ist **nicht geeicht**. Bewertet wird die "
    "gemittelte Knotenspannung an der Oberfläche (Spannung an den Ecken der "
    "Tetraeder, je Knoten über die angrenzenden gemittelt). An einer Bohrung trifft "
    "sie die Kerbspitze bei 2 mm Netzkante auf -1 bis +5 % (Platte mit Loch gegen "
    "die Lösung nach Heywood, 30.11.2026); der Wert in der Elementmitte, bis dahin "
    "bewertet, lag 4 bis 13 % darunter. Über neu erzeugte Netze streut die "
    "Auslastung an Bauteilen um 3 bis 10 %, weil fTetWild nicht deterministisch ist "
    "(30.11.2026, drei Bauteile). Sitzt die Spitze an einer "
    "scharfen Kante, hängt der höchste Knotenwert von der zufälligen Lage des Netzes "
    "ab: am U-Halter über 10 Netze mit 2 mm Netzkante 2,06 bis 2,70, im Mittel 2,24, "
    "am 1,5-mm-Netz 2,25 (13.12.2026). Das Mittel ist also richtig, der einzelne Wert "
    "streut dort um etwa ±15 %. Gemessen am Testteil "
    "mit fTetWild-Netzen (03.11.2026, 1 mm Voxelkante, damals mit Glättung über "
    "eine Voxelkante, mit der Knotenspannung nicht neu gemessen): Bei Zonen bis etwa "
    "8 mm sitzt das Maximum am Zonenrand eines Lagers, die Zahl misst also den "
    "Abfall der Lasteinleitung (etwa 11 % je mm bei 3 mm Zone). Eine Zone von 10 "
    "statt 6 mm senkt sie um 19 % (0,0411 auf 0,0332). Das Konzept verlangt dafür "
    "eine feste Vorschrift; unsere ist am Netz nicht an Versuchen geprüft."
)
"""Was zu jeder Zahl aus dem Netznachweis gehört.

Ohne diesen Satz liest jemand "+171 Prozent" und hält es für Physik.
Es ist die Vorschrift.

**Die Zahlen sind am 03.11.2026 mit fTetWild gemessen**
(`spikes/auslastung_zone.py`, docs/arbeitsstand.md, "Auslastung am Netz
gegen Zonenweite und Glättungsradius"; Bauteil aus `examples`, 2 Entwürfe
je 4 Netze, Nachweiskante 2 mm). Bis dahin standen hier Gmsh-Zahlen vom
24.10.2026 ("eine Zone von 10 statt 6 mm halbiert sie auf 0,424", Glättung
4 statt 2 mm auf 0,440); für fTetWild gelten sie nicht. Die Aussage von
damals, die Auslastung hänge kaum an der Netzfeinheit, ist für fTetWild
nicht gemessen und steht deshalb nicht mehr im Satz.
"""


SPEICHER_REICHT_NICHT = (
    "Der Arbeitsspeicher reichte für den Nachweis am Netz nicht. Schließe andere Programme und "
    "stelle den Lauf neu fertig; die Optimierung bleibt erhalten."
)
"""Der Grund, wenn dem Nachweis der Speicher ausgeht (22.12.2026)."""

OHNE_VERGLEICH = "kein Vergleichswert"
"""Was dasteht, wo eine Zahl fehlt.

Nicht 0,0 und nicht ein leeres Feld: Beides liest sich wie ein Ergebnis.
"""


def _abweichung(netz: float, voxel: float | None) -> float | None:
    """Die relative Abweichung, oder None, wenn es nichts zu vergleichen gibt."""
    if voxel is None or voxel == 0.0:
        return None
    return netz / voxel - 1.0


def _gegen(voxel: float | None, netz: float, stellen: int = 4) -> str:
    links = OHNE_VERGLEICH if voxel is None else f"{voxel:.{stellen}g}"
    return f"{links} -> {netz:.{stellen}g}"


def _klammer(abweichung: float | None) -> str:
    return "(ohne Vergleich)" if abweichung is None else f"({abweichung:+.2%})"


@dataclass(frozen=True)
class Netznachweis:
    """Was die unabhängige Rechnung am fertigen Netz sagt.

    `grund` ist leer, wenn gerechnet wurde; sonst steht dort, warum
    nicht. **Ein fehlender Nachweis ist kein Fehler des Laufs** -- aber
    er muss sichtbar sein, sonst hält ihn jemand für bestanden.
    """

    nachgiebigkeit_entwurf: float | None = None
    """Das **graue** Optimierungsmodell mit Strafexponent, in N*mm.

    Steht hier nur zur Einordnung. Ein Vergleich mit dem Netz wäre
    keiner: Zwischen beiden liegen Binarisierung, Glättung und der
    CAD-Schnitt, dazu der Strafexponent.
    """
    nachgiebigkeit_voxel: float | None = None
    """Das **binarisierte** Voxelmodell, in N*mm -- der Vergleichswert.

    Gegen diesen wird gerechnet, denn er beschreibt dieselbe Geometrie
    wie das Netz, nur anders diskretisiert.
    """
    nachgiebigkeit_netz: float = 0.0
    auslastung_voxel: float | None = None
    auslastung_netz: float = 0.0
    tetraeder: int = 0
    freiheitsgrade: int = 0
    elementgroesse_mm: float = 0.0
    sekunden: float = 0.0
    grund: str = ""
    netzhinweis: str = ""
    """Was am Netz geändert wurde, bevor nachgewiesen wurde.

    Leer, wenn nichts. Die Vergröberung (`validation.netz_vergroebern`) ändert
    die Geometrie, auf der nachgewiesen wird, um einen ausgewiesenen Betrag;
    das gehört neben die Zahlen und nicht in die Konsole allein.
    """
    loeser: str = ""
    """Das Verfahren, mit dem gerechnet wurde ("pardiso", "iterativ", "superlu").

    Leer, wenn nicht gerechnet wurde. Bei `automatisch` steht hier, was
    gewählt wurde -- keine stille Wahl.
    """
    iterationen: int | None = None
    """CG-Schritte des iterativen Lösers, bei mehreren Lastfällen der größte Wert."""
    auslastung_je_lastfall: tuple[tuple[str, float], ...] = ()
    """Name (`lastfallname`) und Auslastung je Lastfall, in der Reihenfolge der Nummern."""
    residuum: float | None = None
    """Echtes relatives Restresiduum des iterativen Lösers, der größte Wert."""
    verformungen: tuple[Verformung, ...] = ()
    """Die größte Verschiebung je Lastfall (`validation/lagerkraefte.py`)."""
    lagerkraefte: tuple[Lagerkraft, ...] = ()
    """Je Lastfall und Lagerstelle; leer, wenn `lagerkraft_hinweis` sagt, warum."""
    lagerkraft_hinweis: str = ""
    lagerkraft_geteilt: bool = False
    """Ob sich zwei Lagerstellen berühren; die Aufteilung zwischen ihnen ist dann willkürlich."""
    schiefstellungen: tuple[Schiefstellung, ...] = ()
    """Je Lastfall und belasteter Bohrung (`validation/bohrungen.py`)."""
    grenzbefunde: tuple[Grenzbefund, ...] = ()
    """Je Lastfall und Grenze einer Kraft (`validation/kraftgrenzen.py`)."""
    resonanz: Resonanzbefund | None = None
    """Die Resonanzfrequenzen (`validation/resonanz.py`); None: nicht verlangt."""
    knicken: Knickbefund | None = None
    """Die Knickfaktoren (`validation/knicken.py`); None: nicht verlangt."""

    @property
    def loeser_text(self) -> str:
        """Löser mit Iterationen und Restresiduum, für Konsole und Bericht."""
        if not self.loeser:
            return "kein Löser"
        if self.iterationen is None or self.residuum is None:
            return self.loeser
        return (
            f"{self.loeser} (CG mit AMG, {self.iterationen} Iterationen, "
            f"Restresiduum {self.residuum:.1e})"
        )

    @property
    def gelaufen(self) -> bool:
        return not self.grund

    @property
    def abweichung_nachgiebigkeit(self) -> float | None:
        """Netz gegen **binarisiertes** Voxelmodell; positiv heißt weicher.

        `None`, wenn es keinen Vergleichswert gibt. Ein fehlender Wert
        als 0,0 zu führen war ein Fehler: Die Rechnung teilte dann durch
        null, und zwar genau dann, wenn die Festigkeitsprüfung
        gescheitert war -- also im Fall, in dem der Nachweis am
        dringendsten gebraucht wird.
        """
        return _abweichung(self.nachgiebigkeit_netz, self.nachgiebigkeit_voxel)

    @property
    def abweichung_auslastung(self) -> float | None:
        """Netz gegen Voxelmodell; positiv heißt höher ausgelastet.

        `None`, wenn es keinen Vergleichswert gibt.
        """
        return _abweichung(self.auslastung_netz, self.auslastung_voxel)

    def als_text(self) -> str:
        if not self.gelaufen:
            return f"Nicht gerechnet: {self.grund}"
        return (
            f"Nachgiebigkeit {_gegen(self.nachgiebigkeit_voxel, self.nachgiebigkeit_netz)} "
            f"N*mm {_klammer(self.abweichung_nachgiebigkeit)}; Auslastung "
            f"{_gegen(self.auslastung_voxel, self.auslastung_netz, 4)} "
            f"{_klammer(self.abweichung_auslastung)}; {self.tetraeder} Tetraeder, "
            f"{self.freiheitsgrade} Freiheitsgrade, {self.sekunden:.1f} s; "
            f"Löser {self.loeser_text}" + (f". {self.netzhinweis}" if self.netzhinweis else "")
        )

    @property
    def verformung_an_lasten(self) -> Verformung | None:
        """Der Lastfall mit der größten Verschiebung an den Lastflächen; None ohne Grenze."""
        return max(
            (v for v in self.verformungen if v.an_lasten_mm is not None),
            key=lambda v: v.an_lasten_mm or 0.0,
            default=None,
        )

    def engste_grenze(self, gemeinsam_mm: float | None) -> Grenzbefund | None:
        """Die am weitesten ausgenutzte Grenze für Verschiebung oder Verdrehung; None ohne Grenze.

        `gemeinsam_mm`: die Verformungsgrenze für Kräfte ohne eigene; ihr Befund nennt keine Kraft.
        """
        befunde = list(self.grenzbefunde)
        v = self.verformung_an_lasten
        if gemeinsam_mm is not None and v is not None and v.an_lasten_mm is not None:
            befunde.append(
                Grenzbefund("", v.lastfall, VERSCHIEBUNG, "alle", v.an_lasten_mm, gemeinsam_mm)
            )
        return engste(befunde)


def lastfacetten(
    angabe: Any, system: Any, basis: Basis, toleranz_mm: float
) -> tuple[np.ndarray, list[Any]]:
    """Die Randfacetten einer Kraft oder Punktmasse und ihre Auswahlobjekte.

    Mehrere Auswahlen: gleichmäßig über die Vereinigung der Randfacetten (statisch nach Fläche);
    eine Facette in zwei Auswahlen zählt einmal.

    Raises:
        ValueError: wenn eine Auswahl das Netz oder keine Randfläche trifft.
    """
    from voxwerk.config.lesen import auswahlen_von
    from voxwerk.geometry_in.aufbau import _flaechenauswahl, auswahlname
    from voxwerk.validation.tetraeder_fe import doflagen, randfacetten_nahe

    punkte = doflagen(basis)[::3]
    facettenlisten = []
    auswahlen = []
    for i, roh in enumerate(auswahlen_von(angabe)):
        name = auswahlname(angabe.name, i)
        auswahl = _flaechenauswahl(roh, name, system, "Die Kraft")
        auswahlen.append(auswahl)
        treffer = np.flatnonzero(auswahl.abstand(punkte) <= toleranz_mm)
        if treffer.size == 0:
            raise ValueError(
                f"Die Kraft '{name}' trifft das fertige Netz nicht: Kein Knoten "
                f"liegt näher als {toleranz_mm:g} mm (Toleranz) an der Auswahl. {ABHILFE}"
            )
        facetten = randfacetten_nahe(
            basis,
            auswahl.abstand,
            toleranz_mm,
            normale=getattr(auswahl, "normale", None),
            mit_vorzeichen=angabe.druck_MPa is not None,
        )
        if facetten.size == 0:
            raise ValueError(
                f"Die Kraft '{name}' trifft keine Randfläche des fertigen Netzes: "
                f"Kein Mittelpunkt einer Randfacette liegt näher als {toleranz_mm:g} mm "
                "(Toleranz) an der Auswahl. Eine Flächenlast braucht eine Fläche, auf der "
                f"sie angreift. {ABHILFE}"
            )
        facettenlisten.append(facetten)
    return np.unique(np.concatenate(facettenlisten)), auswahlen


def punktmassen_am_netz(
    konfiguration: Any, system: Any, basis: Basis, toleranz_mm: float
) -> list[tuple[float, np.ndarray]]:
    """Je Punktmasse ihre Masse in t und die Lastverteilung D, Form (N, 3), Druckkoordinaten.

    Spalte d ist die Last einer Einheitskraft in Richtung d im Schwerpunkt der Masse, verteilt wie
    ihre statische Last (`randbedingungen_am_netz`).
    """
    from voxwerk.validation.tetraeder_fe import flaechenlast_aus_auswahl

    massen = []
    for angabe in konfiguration.kraefte:
        if getattr(angabe, "masse_g", None) is None:
            continue
        facetten, _ = lastfacetten(angabe, system, basis, toleranz_mm)
        schwerpunkt = system.punkt_hin(angabe.angriffspunkt_mm)
        spalten = [
            flaechenlast_aus_auswahl(basis, facetten, kraft_N=tuple(e), angriffspunkt=schwerpunkt)
            for e in np.eye(3)
        ]
        massen.append((1e-6 * float(angabe.masse_g), np.column_stack(spalten)))
    return massen


def starre_flaechen_am_netz(
    konfiguration: Any, system: Any, basis: Basis, toleranz_mm: float
) -> list[np.ndarray]:
    """Je Punktmasse mit `verbindet_starr` die Knoten ihrer Flächen."""
    return [
        np.unique(basis.get_dofs(lastfacetten(angabe, system, basis, toleranz_mm)[0]).all() // 3)
        for angabe in konfiguration.kraefte
        if getattr(angabe, "verbindet_starr", False)
    ]


def lastknoten_am_netz(
    konfiguration: Any, system: Any, basis: Basis, toleranz_mm: float
) -> np.ndarray:
    """Die Knoten aller Flächen, an denen Kräfte oder Punktmassen angreifen."""
    from voxwerk.config.lesen import wirkende_kraefte

    return np.unique(
        np.concatenate(
            [
                basis.get_dofs(lastfacetten(angabe, system, basis, toleranz_mm)[0]).all() // 3
                for angabe in wirkende_kraefte(konfiguration)
            ]
        )
    )


def randbedingungen_am_netz(
    konfiguration: Any, system: Any, basis: Basis, toleranz_mm: float
) -> tuple[np.ndarray, dict[int, np.ndarray]]:
    """Lager und Lasten der Aufgabe auf die Freiheitsgrade einer Basis.

    **Dieselben Auswahlobjekte wie im Voxelmodell.** Sie rechnen auf
    Koordinaten, nicht auf Voxeln -- deshalb lassen sie sich ohne
    Umweg auf ein Tetraedernetz anwenden. Das ist die Voraussetzung
    dafür, dass beide Rechnungen wirklich dieselbe Aufgabe lösen.

    **Die Last wird integriert, nicht verteilt.** Auf dem Voxelgitter
    bekommt jeder Knoten einer Lastfläche denselben Anteil; auf
    quadratischen Tetraedern ist das falsch, weil Eck- und
    Seitenmittenknoten verschiedene Anteile tragen (bei P2 die Ecken
    sogar negative). Bis zum 24.10.2026 stand hier `knotenkraefte`, und
    im Zugversuch mit bekanntem Modul fehlten damit 14 Prozent -- bei
    exakt stimmender Kräftesumme. Die Messung steht in
    `tests/test_lasteinleitung_netz.py`.

    **Das Lager sitzt auf denselben Randfacetten wie eine Last.** Gesperrt
    werden alle Knoten (Ecken und Kantenmitten) der Randfacetten, deren
    Mittelpunkt höchstens `toleranz_mm` von der Auswahl entfernt liegt, in
    allen drei Richtungen. Bis zum 31.10.2026 sperrte das Lager jeden Knoten
    im Band, auch innere; das Ergebnis hing dann an der Toleranz, und
    Vernetzer mit mehr Knoten im Band wurden steifer gerechnet. Die
    Messung steht bei `RAND_TOLERANZ_MM`.

    Raises:
        ValueError: wenn eine Auswahl das Netz oder keine Randfläche
            trifft. Dann ist der Nachweis nicht zu rechnen -- und das ist
            ein Befund über das Bauteil, kein Fehler des Werkzeugs.
    """
    from voxwerk.config.lesen import (
        auswahlen_von,
        beschleunigungen_je_lastfall,
        fliehkraftfaelle,
        wirkende_kraefte,
    )
    from voxwerk.fem.lasten import wirkendes_moment
    from voxwerk.geometry_in.aufbau import (
        _flaechenauswahl,
        auswahlname,
        druckachsen,
    )
    from voxwerk.validation.tetraeder_fe import (
        doflagen,
        druck_resultierende_facetten,
        flaechenlast_aus_auswahl,
        randfacetten_nahe,
    )

    punkte = doflagen(basis)[::3]

    gesperrt: list[np.ndarray] = []
    for angabe in konfiguration.lager:
        if angabe.ist_bolzenlager:
            continue  # `bolzen_am_netz`
        facettenlisten = []
        for i, roh in enumerate(auswahlen_von(angabe)):
            name = auswahlname(angabe.name, i)
            auswahl = _flaechenauswahl(roh, name, system, "Das Lager")
            if not np.any(auswahl.abstand(punkte) <= toleranz_mm):
                raise ValueError(
                    f"Das Lager '{name}' trifft das fertige Netz nicht: Kein Knoten "
                    f"liegt näher als {toleranz_mm:g} mm (Toleranz) an der Auswahl. {ABHILFE}"
                )
            facetten = randfacetten_nahe(basis, auswahl.abstand, toleranz_mm)
            if facetten.size == 0:
                raise ValueError(
                    f"Das Lager '{name}' trifft keine Randfläche des fertigen Netzes: "
                    f"Kein Mittelpunkt einer Randfacette liegt näher als {toleranz_mm:g} mm "
                    "(Toleranz) an der Auswahl. Entweder liegt die Auswahl im Inneren des "
                    "Bauteils, oder die Haut weicht dort weiter von ihr ab als die Toleranz "
                    f"(Hautfehler, zu grobe Facettierung). Im zweiten Fall: {ABHILFE}"
                )
            facettenlisten.append(facetten)
        facetten = np.unique(np.concatenate(facettenlisten))
        treffer = np.unique(basis.get_dofs(facetten).all() // 3)
        gesperrt.extend(3 * treffer + achse for achse in druckachsen(system, angabe.richtungen))

    lasten: dict[int, np.ndarray] = {}
    for angabe in wirkende_kraefte(konfiguration):
        facetten, auswahlen = lastfacetten(angabe, system, basis, toleranz_mm)
        achse = getattr(auswahlen[0], "achse", None) if len(auswahlen) == 1 else None
        if angabe.druck_MPa is not None:
            kraft = druck_resultierende_facetten(basis, facetten, angabe.druck_MPa)
        else:
            kraft = system.richtung_hin(angabe.kraft_N)
        vektor = flaechenlast_aus_auswahl(
            basis,
            facetten,
            kraft_N=kraft,
            moment_Nmm=wirkendes_moment(
                system.richtung_hin(angabe.moment_Nmm), angabe.torsion_Nmm, achse
            ),
            verteilung=angabe.verteilung,
            achse=achse,
            angriffspunkt=(
                None
                if angabe.angriffspunkt_mm is None
                else system.punkt_hin(angabe.angriffspunkt_mm)
            ),
        )
        lasten[angabe.lastfall] = lasten.get(angabe.lastfall, 0.0) + vektor

    for nummer, (richtung, groesse) in beschleunigungen_je_lastfall(konfiguration).items():
        from voxwerk.validation.tetraeder_fe import schwerkraft_last

        lasten[nummer] = lasten.get(nummer, 0.0) + schwerkraft_last(
            basis, konfiguration.material.dichte_t_mm3, system.richtung_hin(richtung), groesse
        )

    fl = getattr(konfiguration, "fliehkraft", None)
    if fl is not None:
        from voxwerk.validation.tetraeder_fe import fliehkraft_last

        drehlast = fliehkraft_last(
            basis,
            konfiguration.material.dichte_t_mm3,
            system.punkt_hin(fl.achse_punkt_mm),
            system.richtung_hin(fl.achse_richtung),
            fl.drehzahl_U_min,
        )
        for nummer in fliehkraftfaelle(konfiguration):
            lasten[nummer] = lasten.get(nummer, 0.0) + drehlast

    bolzen = any(g.ist_bolzenlager for g in konfiguration.lager)
    if not gesperrt and not getattr(konfiguration, "federn", ()) and not bolzen:
        raise ValueError("Die Aufgabe hat kein Lager; ohne Lagerung ist nichts zu rechnen.")
    if not lasten:
        raise ValueError("Die Aufgabe hat keine Last; ohne Last ist nichts zu rechnen.")
    sperr = np.unique(np.concatenate(gesperrt)) if gesperrt else np.empty(0, dtype=np.int64)
    return sperr, lasten


def bolzen_am_netz(
    konfiguration: Any, system: Any, basis: Any, toleranz_mm: float, gesperrt: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Die Bolzenlager der Aufgabe als (Punkte, Projektoren Q, radiale Richtungen), oder None.

    Dieselben Auswahlobjekte und dieselbe Facettenregel wie beim Lager (`randfacetten_nahe`);
    die Projektoren wie im Voxelmodell (`fem/schraeg.bolzenprojektoren`). Ein Punkt in zwei
    Bolzenlagern sperrt beider Richtungen; ein Punkt, den ein Lager schon sperrt, gehört dem Lager.
    Die radiale Richtung (nach außen) steht, wo radial gewählt ist: Dort hält der Bolzen nur auf
    Druck (Weg B, `fem/kontakt.py`), wie im Voxelmodell (`geometry_in/aufbau._bolzenlager_aus`).

    Raises:
        ValueError: wenn eine Auswahl keine Randfläche trifft.
    """
    from voxwerk.config.lesen import auswahlen_von
    from voxwerk.fem.schraeg import bolzenprojektoren, radialrichtungen, vereinige
    from voxwerk.geometry_in.aufbau import _flaechenauswahl, auswahlname
    from voxwerk.validation.tetraeder_fe import doflagen, randfacetten_nahe

    punkte = doflagen(basis)[::3]
    gesammelt: dict[int, np.ndarray] = {}
    richtung: dict[int, np.ndarray] = {}
    for angabe in konfiguration.lager:
        if not angabe.ist_bolzenlager:
            continue
        for i, roh in enumerate(auswahlen_von(angabe)):
            name = auswahlname(angabe.name, i)
            auswahl = _flaechenauswahl(roh, name, system, "Das Bolzenlager")
            facetten = randfacetten_nahe(basis, auswahl.abstand, toleranz_mm)
            if facetten.size == 0:
                raise ValueError(
                    f"Das Lager '{name}' trifft keine Randfläche des fertigen Netzes: "
                    f"Kein Mittelpunkt einer Randfacette liegt näher als {toleranz_mm:g} mm "
                    "(Toleranz) an der Auswahl. Entweder liegt die Auswahl im Inneren des "
                    "Bauteils, oder die Haut weicht dort weiter von ihr ab als die Toleranz "
                    f"(Hautfehler, zu grobe Facettierung). Im zweiten Fall: {ABHILFE}"
                )
            treffer = np.unique(basis.get_dofs(facetten).all() // 3)
            q = bolzenprojektoren(
                punkte[treffer],
                auswahl.mittelpunkt_mm,
                auswahl.achse,
                angabe.richtungen,
                auswahl.radius_mm,
            )
            radial = np.zeros((treffer.size, 3))
            if "radial" in angabe.richtungen:
                radial = radialrichtungen(
                    punkte[treffer], auswahl.mittelpunkt_mm, auswahl.achse, auswahl.radius_mm
                )[1]
            for n, qn, rn in zip(treffer.tolist(), q, radial, strict=True):
                if n in gesammelt:
                    gesammelt[n] = vereinige(gesammelt[n][None], qn[None])[0]
                    richtung[n] = np.zeros(3)
                else:
                    gesammelt[n] = qn
                    richtung[n] = rn
    if not gesammelt:
        return None
    knoten = np.array(sorted(gesammelt), dtype=np.int64)
    frei = ~np.isin(knoten, np.asarray(gesperrt, dtype=np.int64) // 3)
    return (
        knoten[frei],
        np.stack([gesammelt[int(n)] for n in knoten[frei]]),
        np.stack([richtung[int(n)] for n in knoten[frei]]),
    )


def _kontakt_vom_voxel(
    kontakt: Any, basis: Any, voxel: tuple[np.ndarray, np.ndarray] | None
) -> np.ndarray | None:
    """Die Anfangsmenge am Netz: je Bolzenpunkt der Zustand des nächsten Voxelknotens."""
    if voxel is None or len(voxel[0]) == 0:
        return None
    from scipy.spatial import cKDTree

    from voxwerk.validation.tetraeder_fe import doflagen

    punkte = doflagen(basis)[::3][kontakt.knoten]
    _, naechster = cKDTree(np.asarray(voxel[0], dtype=np.float64)).query(punkte)
    return np.asarray(voxel[1], dtype=bool)[naechster]


def federn_am_netz(konfiguration: Any, system: Any, basis: Any, toleranz_mm: float) -> Any | None:
    """Die Federlager der Aufgabe als Matrix auf den Freiheitsgraden einer Basis, oder None.

    Dieselben Auswahlobjekte und dieselbe Facettenregel wie beim Lager (`randfacetten_nahe`).
    Die Gesamtsteifigkeit je Richtung kommt aus der Konfiguration (CAD-Richtungen) und wird mit
    `druckachsen` auf die Druckachsen gelegt. Wo ein Lager sperrt, entfaellt der Federanteil von
    selbst: gesperrte Freiheitsgrade werden aus dem System genommen.

    Raises:
        ValueError: wenn eine Auswahl keine Randflaeche trifft.
    """
    summe = None
    for angabe in getattr(konfiguration, "federn", ()):
        m = federmatrix_der_angabe(angabe, system, basis, toleranz_mm)
        summe = m if summe is None else summe + m
    return summe


def federmatrix_der_angabe(angabe: Any, system: Any, basis: Any, toleranz_mm: float) -> Any:
    """Ein Federlager als Matrix (`federn_am_netz`, dort auch die Regeln und der Fehler)."""
    from voxwerk.config.lesen import auswahlen_von
    from voxwerk.geometry_in.aufbau import _flaechenauswahl, auswahlname, druckachsen
    from voxwerk.validation.tetraeder_fe import federmatrix, randfacetten_nahe

    facettenlisten = []
    for i, roh in enumerate(auswahlen_von(angabe)):
        name = auswahlname(angabe.name, i)
        auswahl = _flaechenauswahl(roh, name, system, "Die Feder")
        facetten = randfacetten_nahe(basis, auswahl.abstand, toleranz_mm)
        if facetten.size == 0:
            raise ValueError(
                f"Die Feder '{name}' trifft keine Randfläche des fertigen Netzes: Kein "
                f"Mittelpunkt einer Randfacette liegt näher als {toleranz_mm:g} mm "
                f"(Toleranz) an der Auswahl. {ABHILFE}"
            )
        facettenlisten.append(facetten)
    facetten = np.unique(np.concatenate(facettenlisten))
    k = np.zeros(3)
    for name, wert in zip("xyz", angabe.steifigkeit_N_mm, strict=True):
        if wert > 0.0:
            k[druckachsen(system, (name,))[0]] += float(wert)
    return federmatrix(basis, facetten, k)


def _oder_none(wert: float | None) -> float | None:
    return None if wert is None else float(wert)


def _ausgenommen_um_auswahl(
    konfiguration: Any, system: Any, mitten: np.ndarray, zone_mm: float
) -> np.ndarray:
    """Tetraeder in Lager- und Lastzone, die nicht bewertet werden.

    Dieselbe Vorschrift wie im Voxelmodell ("die Elemente der Lager- und
    Kraftauswahl plus zwei Elementlagen darum"), nur in Millimetern
    statt in Lagen -- auf einem Tetraedernetz gibt es keine Lagen. Gemessen wird
    `zonenabstand`, also auch über das Ende einer Bohrung hinaus auf ihren Boden,
    so wie die Lagen im Voxelmodell wachsen (seit 18.12.2026).
    """
    aus = np.zeros(len(mitten), dtype=bool)
    from voxwerk.config.lesen import auswahlen_von
    from voxwerk.geometry_in.aufbau import _flaechenauswahl, auswahlname

    for art, angaben in (
        ("Lager", konfiguration.lager),
        ("Feder", getattr(konfiguration, "federn", ())),
        ("Kraft", konfiguration.kraefte),
    ):
        for angabe in angaben:
            for i, roh in enumerate(auswahlen_von(angabe)):
                auswahl = _flaechenauswahl(roh, auswahlname(angabe.name, i), system, art)
                aus |= auswahl.zonenabstand(mitten) <= zone_mm
    return aus


def _lies_haut(stl: Path) -> tuple[np.ndarray, np.ndarray]:
    """Knoten und Dreiecke einer STL, doppelte Punkte zusammengeführt.

    Ein STL speichert jedes Dreieck mit eigenen Ecken; ohne Zusammenführen wäre
    die Haut für den Vernetzer lauter lose Dreiecke und nicht dicht. Degenerierte
    Dreiecke werden entfernt; sie können sonst Kanten mit vier Anknüpfungen erzeugen.
    """
    import trimesh

    netz = trimesh.load(str(stl), force="mesh")
    if not isinstance(netz, trimesh.Trimesh):
        raise ValueError(f"'{stl.name}' enthält kein Dreiecksnetz.")
    netz = _heile_haut(netz)
    return np.asarray(netz.vertices, dtype=np.float64), np.asarray(netz.faces, dtype=np.int64)


def _heile_haut(netz):
    """Doppelte Punkte zusammenführen, degenerierte Dreiecke ohne Loch entfernen.

    Die eine Stelle dieser Heilung: Das Lesen der Haut nutzt sie, und die Prüfung nach der
    Vergröberung (`netz_vergroebern._defekt`) fragt, ob die Haut **danach** dicht ist.
    Das übergebene Netz bleibt unverändert.
    """
    import trimesh

    netz = netz.copy()
    netz.merge_vertices()
    flaechen = _schliesse_slivernaehte(
        np.asarray(netz.vertices, dtype=np.float64),
        np.asarray(netz.faces, dtype=np.int64),
        netz.nondegenerate_faces(),
    )
    geheilt = trimesh.Trimesh(vertices=netz.vertices, faces=flaechen, process=False)
    geheilt.remove_unreferenced_vertices()
    return geheilt


def _vergroeberungshinweis(vorbereitet) -> str:
    """Was über die Vergröberung der Haut gemeldet wird; leer, wenn es nichts zu sagen gibt.

    Gemeldet wird eine gelungene Vergröberung **und** ein Rückfall auf die unveränderte Haut
    (mit Grund). Der Rückfall blieb an der Wippe still (26.11.2026) und kostete fTetWild
    462,6 statt 111,4 s.
    """
    if vorbereitet.vergroebert or vorbereitet.hinweis:
        return vorbereitet.als_text()
    return ""


def _schliesse_slivernaehte(
    knoten: np.ndarray, flaechen: np.ndarray, gut: np.ndarray
) -> np.ndarray:
    """Entfernt degenerierte Dreiecke, ohne ein Loch zu hinterlassen.

    Ein Sliver (drei Punkte auf einer Geraden a, b, c mit b zwischen a und c)
    schliesst oft eine T-Kreuzung: Auf der einen Seite stossen zwei Dreiecke an
    die Kanten a-b und b-c, auf der anderen eines an die lange Kante a-c.
    Wird der Sliver nur gestrichen, bleiben drei offene Kanten (gemessen am
    0,8-mm-Ergebnis des Produktlaufs). Hier wird das Dreieck an der langen
    Kante stattdessen am Punkt b geteilt (gleiche Umlaufrichtung), dadurch
    ändert sich die Fläche nicht. Trifft das nicht zu, bleibt es beim Streichen;
    die Dichtheitsprüfung des Vernetzers meldet dann den Rest.
    """
    behalten = flaechen[gut].tolist()
    for a, b, c in flaechen[~gut]:
        ecken = [int(a), int(b), int(c)]
        abstaende = [
            float(np.linalg.norm(knoten[ecken[(i + 1) % 3]] - knoten[ecken[i]])) for i in range(3)
        ]
        i = int(np.argmax(abstaende))  # lange Kante: ecken[i] -> ecken[i+1]
        p, q, m = ecken[i], ecken[(i + 1) % 3], ecken[(i + 2) % 3]
        if m in (p, q):
            continue
        for j, (u, v, w) in enumerate(behalten):
            for e0, e1, e2 in ((u, v, w), (v, w, u), (w, u, v)):
                if {e0, e1} == {p, q}:
                    behalten[j] = [e0, m, e2]
                    behalten.append([m, e1, e2])
                    break
            else:
                continue
            break
    return np.asarray(behalten, dtype=np.int64).reshape(-1, 3)


def ausnahmezone_mm(voxelkante_mm: float) -> float:
    """Die Ausnahmezone um Lager und Kraft am Netz, in mm.

    Ausgenommen wird jedes Tetraeder, dessen Schwerpunkt höchstens so weit
    von einer Lager- oder Kraftauswahl entfernt liegt (siehe
    `_ausgenommen_um_auswahl`). Die Zone ist `(NACHBARLAGEN + 2)`
    Voxelkanten, bei 1 mm also 4 mm: **so weit reicht die Zone des
    Voxelmodells tatsächlich.** Gemessen am Bauteil aus `examples`
    (`spikes/auslastung_zone.py`, 03.11.2026): Die Voxelzone (getroffene
    Elemente plus `NACHBARLAGEN` Lagen) nimmt Elemente bis 4,52 mm Abstand
    aus und bewertet ab 4,01 mm. Bis zum 03.11.2026 war die Netzzone
    `(NACHBARLAGEN + 1)` Voxelkanten; Netz und Voxelmodell nahmen dann
    verschiedene Bereiche aus, und der Vergleich maß das mit
    (Auslastung Netz/Voxel 1,176 mit 3 mm, 1,046 mit 4 mm, Mittel über 4
    Netze).

    Raises:
        ValueError: bei unbrauchbarer Voxelkante.
    """
    if not math.isfinite(voxelkante_mm) or voxelkante_mm <= 0.0:
        raise ValueError(
            f"Die Voxelkante muss positiv und endlich sein, angegeben ist {voxelkante_mm} mm."
        )
    return (NACHBARLAGEN + 2) * float(voxelkante_mm)


def nachweisnetzgroesse(
    voxelkante_mm: float, mindestkante_mm: float = NACHWEIS_MINDESTKANTE_MM
) -> float:
    """Die Tetraederkante des Nachweises, in mm.

    Nie feiner als `mindestkante_mm` -- darüber entscheidet die
    Genauigkeit, die gemessen ist, und nicht das Entwurfsgitter (siehe
    `NACHWEIS_MINDESTKANTE_MM`).

    Nie **gröber** als das Entwurfsgitter: Was das Voxelmodell nicht
    auflöst, steht auch im Netz nicht; feiner nachzurechnen als der
    Entwurf ist, misst die Glättung statt des Bauteils. Bei grobem
    Entwurf folgt der Nachweis deshalb der Voxelkante.

    Raises:
        ValueError: bei unbrauchbarer Voxelkante.
    """
    if not math.isfinite(voxelkante_mm) or voxelkante_mm <= 0.0:
        raise ValueError(
            f"Die Voxelkante muss positiv und endlich sein, angegeben ist {voxelkante_mm} mm."
        )
    return max(float(voxelkante_mm), float(mindestkante_mm))


def interne_konstanten(voxelkante_mm: float) -> dict[str, tuple[str, str]]:
    """Die Programmkonstanten dieses Moduls für den Bericht.

    CONTRIBUTING.md: "Interne Programmkonstanten stehen im Konzept und im
    Bericht." Je Zeile Wert mit Einheit und ein Satz Bedeutung, der mit dem
    Namen der Konstante beginnt, damit sie im Code und im Konzept zu finden
    ist. **Die Werte werden hier aus den Konstanten gelesen**, nicht ein
    zweites Mal geschrieben. Wo eine Konstante mit der Voxelkante
    zusammenwirkt, steht der Wert dieses Laufs dabei.

    Nur, was das Ergebnis verändert: `VORSCHRIFT_UNGEEICHT` und
    `OHNE_VERGLEICH` sind Texte, keine Rechengrößen.

    Raises:
        ValueError: bei unbrauchbarer Voxelkante.
    """
    from voxwerk.fem.loeser import LOESER_KEIM, NACHWEIS_GLAETTUNGSGRAD, RESIDUUM_FAKTOR
    from voxwerk.validation import ftetwild
    from voxwerk.validation.bohrungen import SCHIEF_AB_GRAD
    from voxwerk.validation.tetraeder_fe import ITERATIV_MAXIT, ITERATIV_TOLERANZ

    kante = nachweisnetzgroesse(voxelkante_mm, NACHWEIS_MINDESTKANTE_MM)
    grenze = ANTEIL_VOXELKANTE * voxelkante_mm
    return {
        "Hinweis auf schiefe Bohrung": (
            f"ab {SCHIEF_AB_GRAD:g} Grad",
            "SCHIEF_AB_GRAD: Neigt sich eine belastete Bohrung stärker, steht im Bericht ein "
            "Hinweis. Angenommen, kein Normwert; das Urteil ändert er nicht.",
        ),
        "Warnschwelle Lager und Kräfte am Netz": (
            f"{ANTEIL_VOXELKANTE:g} x Voxelkante (hier {grenze:.3g} mm)",
            "ANTEIL_VOXELKANTE: Liegt eine Auswahl weiter vom fertigen Netz entfernt, "
            "erreicht das fertige Teil sie nicht; der Lauf warnt und beanstandet das "
            "Ergebnis. Unabhängig vom Band des Nachweises, auch ohne Nachweis.",
        ),
        "Mindestkante des Nachweisnetzes": (
            f"{NACHWEIS_MINDESTKANTE_MM:g} mm (hier {kante:g} mm)",
            "NACHWEIS_MINDESTKANTE_MM: Die Tetraederkante des Nachweises folgt der "
            "Voxelkante, wird aber nie feiner als dieser Wert.",
        ),
        "Ansatzordnung des Nachweisnetzes": (
            f"{ORDNUNG}",
            "ORDNUNG: Polynomgrad der Tetraeder im Nachweis; 2 heißt quadratisch, "
            "lineare Tetraeder sind bei Biegung zu steif.",
        ),
        "Band um Lager und Last am Netz": (
            f"{RAND_TOLERANZ_MM:g} mm",
            "RAND_TOLERANZ_MM: Eine Randfacette des Tetraedernetzes gehört zu Lager oder "
            "Last, wenn ihr Mittelpunkt höchstens so weit von der Auswahl entfernt liegt; "
            "unabhängig von der Voxelkante.",
        ),
        "Ausnahmezone um Lager und Kraft am Netz": (
            f"(NACHBARLAGEN + 2) x Voxelkante (hier {ausnahmezone_mm(voxelkante_mm):g} mm)",
            "NACHBARLAGEN: Tetraeder, deren Schwerpunkt höchstens so weit von einer "
            "Lager- oder Kraftauswahl liegt, bewertet der Nachweis nicht; so weit reicht "
            "die Zone des Voxelmodells (getroffene Elemente plus NACHBARLAGEN Lagen).",
        ),
        "Hülle des Nachweisvernetzers": (
            f"{ftetwild.HUELLE_RELATIV:g} x Diagonale",
            "HUELLE_RELATIV: fTetWild hält die Randknoten des Tetraedernetzes höchstens "
            "so weit (relativ zur Diagonale des Begrenzungsquaders) von der Oberfläche, "
            "auf der nachgewiesen wird; das Volumen stimmt deshalb nur auf diese Hülle.",
        ),
        "Netz im leeren Raum um das Bauteil": (
            f"bis {ftetwild.AUSSEN_FAKTOR:g} x Tetraederkante",
            "AUSSEN_FAKTOR: fTetWild vernetzt auch den Raum um das Bauteil und verwirft ihn am "
            "Ende; dort darf das Netz so viel gröber sein. Im Bauteil gilt die Tetraederkante.",
        ),
        "Toleranz des iterativen Nachweislösers": (
            f"{ITERATIV_TOLERANZ:g} relativ (echtes Residuum höchstens "
            f"{RESIDUUM_FAKTOR * ITERATIV_TOLERANZ:g})",
            "ITERATIV_TOLERANZ: CG mit p-Mehrgitter (quadratische auf lineare Ansätze, darunter "
            "AMG aus pyamg, smoothed aggregation mit Starrkörpermoden als Nahnullraum, Keim "
            f"{LOESER_KEIM}) bricht ab, wenn das Residuum so weit unter der Last liegt; "
            "gilt, wenn ohne PARDISO iterativ gerechnet wird.",
        ),
        "Glätter des iterativen Nachweislösers": (
            f"Tschebyschow Grad {NACHWEIS_GLAETTUNGSGRAD}",
            "NACHWEIS_GLAETTUNGSGRAD: Auf dem feinsten Niveau glättet ein Jacobi-Polynom "
            "dieses Grades parallel; die Grobkorrektur ist ein V-Zyklus auf den Ecken des Netzes.",
        ),
        "Schrittgrenze des iterativen Nachweislösers": (
            f"{ITERATIV_MAXIT}",
            "ITERATIV_MAXIT: Kommt das CG bis dahin nicht an, bricht der Nachweis mit "
            "Meldung ab; es wird nicht auf SuperLU ausgewichen.",
        ),
    }


def vernetze_fuer_nachweis(
    voxelkante_mm: float, stl: Path | str, mindestkante_mm: float = NACHWEIS_MINDESTKANTE_MM
) -> tuple[np.ndarray, np.ndarray, str]:
    """Das Tetraedernetz des Nachweises: Haut vergröbern, mit fTetWild vernetzen.

    Gibt Knoten, Tetraeder und den Hinweis zu Vergröberung und Netz (leer, wenn keiner). Eigene
    Funktion, damit `rechne_projekt` sie **vorab in einem eigenen Prozess** starten kann, sobald
    die STL geschrieben ist (`nachweis_am_netz(netz_vorab=...)`): fTetWild nutzt im Mittel 1,7
    von 12 Kernen; gemessen am Fontblock 155 s Wanduhr, 262 s Rechenzeit (29.11.2026).
    Festigkeitsprüfung und Netzprüfungen laufen solange daneben. **Ein Prozess, kein Faden:** Im
    selben Prozess wartete der nächste Schritt mit Strahltests (Embree; Abdeckung, dann
    Brückenprüfung) die ganze Vernetzung ab (1,6 -> 155 s, 15 -> 154 s) -- vermutlich teilen
    sich beide den TBB-Planer. Deshalb nimmt sie nur Zahlen und einen Pfad, keine Aufgabe.

    Raises:
        OSError, RuntimeError, ValueError: wenn das Netz nicht entsteht (der Satz nennt den Grund).
    """
    from voxwerk.validation.netz_vergroebern import vergroebere_fuer_nachweis

    groesse = nachweisnetzgroesse(voxelkante_mm, mindestkante_mm)
    with tempfile.TemporaryDirectory(prefix="so_nachweis_") as ordner:
        # **Die Haut auf die Größe bringen, die der Nachweis hat.**
        # Eingeführt für Gmsh, das die Oberfläche unverändert übernahm
        # (bei 1 mm Voxelkante 243.626 Dreiecke von 0,64 mm, ein fast
        # aufeinanderliegendes Paar ließ es scheitern). fTetWild vernetzt
        # die Oberfläche selbst neu, ist aber an einer feinen Haut langsam:
        # Wippe 462,6 s ohne, 111,4 s mit Vergröberung (`netz_vergroebern`).
        # Vergröbert wird eine Kopie; das ergebnis.stl bleibt, wie es ist.
        vorbereitet = vergroebere_fuer_nachweis(stl, Path(ordner) / "haut.stl", groesse)
        netzhinweis = _vergroeberungshinweis(vorbereitet)
        haut_knoten, haut_flaechen = _lies_haut(vorbereitet.pfad)
    knoten, tetraeder, mangel = _vernetze_geprueft(haut_knoten, haut_flaechen, groesse)
    return knoten, tetraeder, " ".join(t for t in (netzhinweis, mangel) if t)


def _vernetze_geprueft(
    haut_knoten: np.ndarray, haut_flaechen: np.ndarray, groesse: float
) -> tuple[np.ndarray, np.ndarray, str]:
    """Vernetzt und prüft; bei einem Mangel neu, höchstens `VERNETZUNGEN_HOECHSTENS` Mal.

    fTetWild gibt jedes Mal ein anderes Netz, ein Mangel (`ftetwild.netzmangel`) trifft deshalb
    meist nicht zweimal. Bleibt er, gilt das letzte Netz, und der Hinweis nennt den Mangel.
    Erst das geprüfte Netz verliert seine Krümel (`ftetwild.ohne_kruemel`).
    """
    from voxwerk.validation import ftetwild

    netz: tuple[np.ndarray, np.ndarray] | None = None
    mangel = ""
    for versuch in range(1, VERNETZUNGEN_HOECHSTENS + 1):
        try:
            netz = ftetwild.vernetze_tetraeder_ftetwild(haut_knoten, haut_flaechen, groesse)
        except ftetwild.FTetWildFehlt:
            raise
        except RuntimeError:
            if versuch == VERNETZUNGEN_HOECHSTENS and netz is None:
                raise
            continue
        mangel = ftetwild.netzmangel(*netz, haut_knoten, haut_flaechen, groesse)
        if not mangel:
            break
    assert netz is not None  # sonst hätte der letzte Versuch geworfen
    hinweise = []
    if mangel:
        hinweise.append(
            f"Das Nachweisnetz hat auch im {VERNETZUNGEN_HOECHSTENS}. Versuch einen Mangel: "
            f"{mangel}."
        )
    knoten, tetraeder, kruemel, lose = ftetwild.ohne_kruemel(*netz)
    if kruemel:
        hinweise.append(
            f"Winzige lose Teile im Nachweisnetz: {kruemel}. Sie tragen nichts und wurden "
            "weggelassen."
        )
    if lose:
        hinweise.append(
            f"Größere lose Teile im Nachweisnetz: {lose}. Ohne eigenes Lager sind Verformung und "
            "Knicken dort nicht verlässlich."
        )
    return knoten, tetraeder, " ".join(hinweise)


def _knicken_am_netz(
    system: Any,
    basis: Any,
    c: np.ndarray,
    gesperrt: np.ndarray,
    federn: Any | None,
    bolzen: tuple[np.ndarray, np.ndarray, np.ndarray] | None,
    kontakt: Any | None,
    geloest: list[tuple[str, Any]],
    vorrat: dict[str, Any] | None,
    feld: dict[str, Any] | None,
    sag: Callable[[str], None],
) -> Knickbefund:
    """Der Knickfaktor je Lastfall; `geloest`: Name und Lösung (`TetErgebnis`) des Nachweises.

    Ein Bolzen mit Kontakt bleibt so anliegend, wie ihn der Lastfall gefunden hat [A].
    """
    import time

    from voxwerk.validation.knicken import OFFEN_TEXT, rechne_knicken
    from voxwerk.validation.tetraeder_fe import doflagen

    beginn = time.perf_counter()
    punkte = doflagen(basis)[::3]
    aufbau: dict[str, Any] = {} if vorrat is None else vorrat
    schraeg = None if bolzen is None else bolzen[:2]
    faelle, formen, loesungen = [], [], 0
    try:
        for name, ergebnis in geloest:
            sag(f"  Knicken im Lastfall {name} ...")
            if kontakt is not None:
                aufbau.clear()  # andere Kontaktmenge, andere Sperren
                schraeg = kontakt.sperren(ergebnis.anliegend)
            faktor, form, zahl = rechne_knicken(
                basis,
                c,
                ergebnis.verschiebung,
                gesperrt,
                federn=federn,
                schraeg=schraeg,
                vorrat=aufbau,
            )
            loesungen += zahl
            ort = None if form is None else verformung_von(name, punkte, form, system).ort_mm
            faelle.append(Knickfall(name, faktor, ort))
            formen.append(np.zeros(int(basis.N)) if form is None else form)
            wert = OFFEN_TEXT if faktor is None else f"{faktor:.4g}"
            sag(f"  Lastfall {name}: Knickfaktor {wert} ({zahl} Lösungen)")
    except MemoryError:
        return Knickbefund(hinweis="Der Arbeitsspeicher reicht dafür nicht.")
    except (ValueError, RuntimeError) as fehler:
        sag(f"  Knicken nicht gerechnet: {fehler}")
        return Knickbefund(hinweis=str(fehler))
    finally:
        if kontakt is not None:
            aufbau.clear()
    if feld is not None:
        ecken = basis.nodal_dofs
        feld.update(
            knoten=np.asarray(basis.mesh.p.T),
            tetraeder=np.asarray(basis.mesh.t.T),
            formen=np.stack([phi[ecken].T for phi in formen]),
        )
    return Knickbefund(tuple(faelle), loesungen, time.perf_counter() - beginn)


SCHWINGUNGEN_MIT_BEREICH = 3
"""So viele Schwingungen stehen mit einem Frequenzbereich wenigstens da."""


def _resonanz_am_netz(
    konfiguration: Any,
    system: Any,
    basis: Any,
    c: np.ndarray,
    gesperrt: np.ndarray,
    federn: Any | None,
    bolzen: tuple[np.ndarray, np.ndarray, np.ndarray] | None,
    kontakt: Any | None,
    anzahl: int,
    vorrat: dict[str, Any] | None,
    feld: dict[str, Any] | None,
    sag: Callable[[str], None],
    bis_Hz: float = 0.0,
    bereiche: tuple[Frequenzbereich, ...] = (),
) -> Resonanzbefund:
    """Die Resonanzfrequenzen mit Lagern, Federn und Punktmassen des Nachweises.

    Ein Bolzen mit Kontakt gilt hier als ringsum anliegend: Schwingungen gibt es nur in einer
    linearen Rechnung, und um die Ruhelage schwingt das Bauteil zu beiden Seiten [A].

    Mit `bereiche` geht es immer bis zu ihrem höchsten Ende, und wenigstens
    `SCHWINGUNGEN_MIT_BEREICH` stehen da: So sieht man, wo das Bauteil stattdessen mitschwingt.
    """
    import time

    from voxwerk.config.pruefung import RESONANZEN_MAX
    from voxwerk.validation.resonanz import Massenmatrix, rechne_resonanzen

    beginn = time.perf_counter()
    mindestens = 0
    ende = oberes_ende_Hz(bereiche)
    if ende is not None:
        mindestens, anzahl = max(anzahl, SCHWINGUNGEN_MIT_BEREICH), 0
        bis_Hz = max(bis_Hz, ende)
    schraeg = None if bolzen is None else bolzen[:2]
    if kontakt is not None:
        schraeg = kontakt.sperren(np.ones(kontakt.knoten.shape, dtype=bool))
    sag(
        f"  Resonanzfrequenzen bis {bis_Hz:g} Hz ..."
        if bis_Hz
        else f"  Resonanzfrequenzen ({anzahl}) ..."
    )
    try:
        massen = punktmassen_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM)
        masse = Massenmatrix(basis, konfiguration.material.dichte_t_mm3, massen)
        schwingungen, formen, loesungen = rechne_resonanzen(
            basis,
            c,
            masse,
            gesperrt,
            anzahl,
            system,
            federn=federn,
            schraeg=schraeg,
            vorrat=vorrat,
            starr=starre_flaechen_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM),
            bis_Hz=bis_Hz,
            mindestens=mindestens,
        )
    except MemoryError:
        return Resonanzbefund(hinweis="Der Arbeitsspeicher reicht dafür nicht.", bereiche=bereiche)
    except (ValueError, RuntimeError) as fehler:
        sag(f"  Resonanzfrequenzen nicht gerechnet: {fehler}")
        return Resonanzbefund(hinweis=str(fehler), bereiche=bereiche)
    # Die Schwingung über der Grenze belegt nur, dass darunter keine fehlt; ohne eine darunter
    # wird sie gezeigt.
    im_bereich = sum(s.frequenz_Hz <= bis_Hz for s in schwingungen) if bis_Hz else 0
    weitere = im_bereich > RESONANZEN_MAX
    if bis_Hz:
        behalten = min(max(im_bereich, mindestens, 1), RESONANZEN_MAX)
        schwingungen, formen = schwingungen[:behalten], formen[:behalten]
    if feld is not None:
        ecken = basis.nodal_dofs
        feld.update(
            knoten=np.asarray(basis.mesh.p.T),
            tetraeder=np.asarray(basis.mesh.t.T),
            formen=np.stack([phi[ecken].T for phi in formen]),
        )
    punktmassen = [k for k in konfiguration.kraefte if k.masse_g is not None]
    befund = Resonanzbefund(
        schwingungen=schwingungen,
        bauteilmasse_g=1e6 * masse.bauteil_t,
        punktmasse_g=1e6 * sum(m for m, _ in massen),
        bis_Hz=bis_Hz,
        weitere=weitere,
        bolzen_beidseitig=kontakt is not None,
        loesungen=loesungen,
        sekunden=time.perf_counter() - beginn,
        starr=tuple(k.name for k in punktmassen if k.verbindet_starr),
        nur_gewicht=tuple(k.name for k in punktmassen if not k.verbindet_starr),
        bereiche=bereiche,
    )
    sag(
        f"  Niedrigste Resonanzfrequenz {schwingungen[0].frequenz_Hz:.4g} Hz "
        f"({loesungen} Lösungen, {befund.sekunden:.0f} s)"
    )
    return befund


def nachweis_am_netz(
    aufgabe: Any,
    konfiguration: Any,
    system: Any,
    stl: Path | str,
    nachgiebigkeit_entwurf: float | None,
    nachgiebigkeit_voxel: float | None,
    auslastung_voxel: float | None,
    *,
    mindestkante_mm: float = NACHWEIS_MINDESTKANTE_MM,
    loeser: str = "automatisch",
    melde: Callable[[str], None] | None = None,
    spannungsfeld: dict[str, np.ndarray] | None = None,
    netz_vorab: Future | None = None,
    kontakt_anfang: dict[int, tuple[np.ndarray, np.ndarray]] | None = None,
    verformungsfeld: dict[str, Any] | None = None,
    resonanzen: int = 0,
    resonanzfeld: dict[str, Any] | None = None,
    resonanz_bis_Hz: float = 0.0,
    frequenzbereiche: tuple[Frequenzbereich, ...] = (),
    knicken: bool = False,
    knickfeld: dict[str, Any] | None = None,
    bruchfeld: dict[str, Any] | None = None,
) -> Netznachweis:
    """Rechnet das fertige Netz unabhängig nach.

    Konzept, Ebene 3: "Tetraedernetz des geglätteten Endnetzes
    (fTetWild) [...] Nachweis am tatsächlichen Bauteil", und: "Bei
    Grenzwertüberschreitung im Nachweis meldet das Programm Auslastung
    und Abweichung zum Voxel-FE."

    **Gerechnet wird mit demselben Werkstoff und denselben
    Auswahlobjekten** wie im Voxelmodell -- sonst verglichen die beiden
    Rechnungen nicht dieselbe Aufgabe. Unabhängig sind Diskretisierung
    (Tetraeder statt Hexaeder, quadratisch statt linear) und Geometrie
    (das geglättete, geschnittene Netz statt des Voxelmodells).

    **Scheitert er, wirft er den Lauf nicht weg.** Der Grund steht im
    Ergebnis und im Bericht.

    `spannungsfeld`: Ein leeres Wörterbuch, in das der Nachweis sein Ergebnis schreibt, damit die
    Spannungsansicht es zeigen kann (`strength/netzspannung.py`): `knoten` und `tetraeder` des
    Tetraedernetzes und `werte`, die von-Mises-Spannung je Tetraeder (MPa, Hüllkurve über die
    Lastfälle). Ohne Angabe bleibt alles wie bisher.

    `verformungsfeld`: ebenso für die Ansicht „Verformung“ (`strength/verformungsbild.py`):
    `knoten`, `tetraeder`, `lastfaelle` (Namen) und `verschiebung` an den Ecken,
    ``(Lastfälle, Knoten, 3)`` in Druckkoordinaten.

    `resonanzen`: so viele Resonanzfrequenzen werden danach mit demselben Aufbau gerechnet
    (`validation/resonanz.py`), 0: keine. Scheitern sie, bleibt der Nachweis stehen und der Grund
    steht in `Netznachweis.resonanz`. `resonanzfeld` bekommt dann `knoten`, `tetraeder` und
    `formen` an den Ecken, ``(Schwingungen, Knoten, 3)`` in Druckkoordinaten.

    `resonanz_bis_Hz`: statt der Anzahl alle Resonanzfrequenzen bis dahin.

    `frequenzbereiche`: sollen frei von Resonanzfrequenzen sein. Dann wird immer bis zu ihrem
    höchsten Ende gerechnet, auch wenn sonst keine Frequenzen verlangt sind.

    `knicken`: je Lastfall der Knickfaktor (`validation/knicken.py`). Scheitert er, bleibt der
    Nachweis stehen und der Grund steht in `Netznachweis.knicken`. `knickfeld` bekommt `knoten`,
    `tetraeder` und `formen` wie `resonanzfeld`, je Lastfall eine Form (null über „über 100“).

    `bruchfeld`: bekommt unter `bruchgefahr` die Auslastung je Knoten und die schwächste Stelle
    für die Ansicht „Bruchgefahr“ (`strength/bruchgefahr.py`).

    `netz_vorab`: ein Future aus `vernetze_fuer_nachweis` an derselben STL, schon im Hintergrund
    gestartet. Ohne Angabe wird hier vernetzt.

    `kontakt_anfang`: je Lastfallnummer (Punkte xyz, anliegend) der Bolzenwand aus dem
    Voxelmodell. Der Bolzenkontakt am Netz (Weg B, `fem/kontakt.py`) beginnt dann je Punkt mit dem
    Zustand des nächsten Voxelknotens statt mit allen anliegend; das spart Lösungen und ändert das
    Ergebnis nicht.

    `loeser` wird an `loese_tetraeder` durchgereicht (`tetraeder_fe.LOESER`):
    `automatisch` nimmt PARDISO, wenn installiert, sonst den iterativen
    Löser; `pardiso`, `iterativ` und `superlu` erzwingen. Was gerechnet hat,
    steht in `Netznachweis.loeser`.
    """
    import time

    sag = melde if melde is not None else (lambda _text: None)
    beginn = time.perf_counter()

    from voxwerk.validation.ftetwild import (
        ftetwild_benutzbar,
    )

    grund = ftetwild_benutzbar()
    if grund is not None:
        return Netznachweis(grund=f"fTetWild ist nicht benutzbar ({grund})")

    # **Drei verschiedene Laengen, und bis zum 26.10.2026 war alles eine.**
    # `h` ist die Voxelkante; nach ihr richtet sich die Ausnahmezone der
    # Auswertung (bis 28.11.2026 auch ein Glaettungsradius, entfallen).
    # `groesse` ist die Tetraederkante des Nachweises und richtet sich nach
    # der gemessenen Genauigkeit (siehe `nachweisnetzgroesse`). Das Band, in
    # dem Lager und Lasten auf dem Netz gesucht werden, ist seit dem
    # 31.10.2026 fest (`RAND_TOLERANZ_MM`): Mit der Facettenregel haengt das
    # Ergebnis nicht mehr daran, und dann gehoert es nicht an das
    # Entwurfsgitter.
    h = aufgabe.gitter.h_mm
    groesse = nachweisnetzgroesse(h, mindestkante_mm)
    netzhinweis = ""
    try:
        if netz_vorab is not None:
            try:
                knoten, tetraeder, netzhinweis = netz_vorab.result()
            except (BrokenExecutor, pickle.PicklingError) as fehler:
                # Der Prozess selbst ist ausgefallen, nicht das Vernetzen: hier noch einmal.
                sag(f"  Vernetzen im eigenen Prozess gescheitert ({fehler}); hier vernetzt.")
                knoten, tetraeder, netzhinweis = vernetze_fuer_nachweis(
                    aufgabe.gitter.h_mm, stl, mindestkante_mm
                )
        else:
            knoten, tetraeder, netzhinweis = vernetze_fuer_nachweis(
                aufgabe.gitter.h_mm, stl, mindestkante_mm
            )
    except MemoryError:
        return Netznachweis(grund=SPEICHER_REICHT_NICHT)
    except (OSError, RuntimeError, ValueError) as fehler:
        return Netznachweis(grund=f"Das Tetraedernetz entstand nicht: {fehler}")
    if netzhinweis:
        sag(f"  {netzhinweis}")

    from voxwerk.config.lesen import lastfallname
    from voxwerk.material import steifigkeit
    from voxwerk.strength.bruchgefahr import Bruchgefahr, ergaenze
    from voxwerk.strength.spannungsbild import von_mises
    from voxwerk.strength.versagen import auslastung, versagensmoden
    from voxwerk.validation import festigkeit_netz
    from voxwerk.validation.festigkeit_netz import tetmittelpunkte
    from voxwerk.validation.tetraeder_fe import (
        baue_basis,
        doflagen,
        eckspannungen,
        exakter_quadraturgrad,
        loese_tetraeder_kontakt,
        loese_tetraeder_mehrere,
    )

    try:
        # Exakte Punktregel (4 statt 11 Punkte bei P2): gleiche Matrix bis auf
        # die Rundung, Zusammenbau 2,6fach schneller (`exakter_quadraturgrad`).
        # Leicht: Die Werte der Ansatzfunktionen entstehen blockweise dort, wo sie gebraucht
        # werden (Steifigkeit, Volumenlasten); die volle Basis lag sonst neben Matrix und
        # Mehrgitter (Original des U-Halters: 6,3 GB, 12.12.2026).
        basis = baue_basis(
            knoten,
            tetraeder,
            ordnung=ORDNUNG,
            quadraturgrad=exakter_quadraturgrad(ORDNUNG),
            leicht=True,
        )
        gesperrt, lasten = randbedingungen_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM)
        federn = federn_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM)
        bolzen = bolzen_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM, gesperrt)
        stellen, geteilt = lagerstellen_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM)
        lastbohrungen = lastbohrungen_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM)
        punkte = doflagen(basis)[::3]
        grenzen = kraftgrenzen_am_netz(
            aufgabe.kraftgrenzen, konfiguration, system, basis, punkte, RAND_TOLERANZ_MM
        )
        lastknoten = None
        if aufgabe.ziel.verformung_mm is not None:
            # Mit eigenen Grenzen gilt die gemeinsame nur für die Flächen der übrigen Kräfte.
            lastknoten = (
                gemeinsame_punkte(grenzen)
                if grenzen
                else lastknoten_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM)
            )
            if lastknoten.size == 0:
                lastknoten = None
    except ValueError as fehler:
        return Netznachweis(grund=str(fehler))

    c = steifigkeit(aufgabe.material.steifigkeit)
    namen = {n: lastfallname(konfiguration, n) for n in lasten}
    je_lastfall: list[tuple[str, float]] = []
    an_lagern = reaktionspunkte(stellen)
    verformungen: list[Verformung] = []
    schiefstellungen: list[Schiefstellung] = []
    grenzbefunde: list[Grenzbefund] = []
    lagerkraefte: list[Lagerkraft] = []
    lagerkraft_hinweis = ""

    nachgiebigkeit = 0.0
    hoechste = 0.0
    gefahr: dict[str, Any] = {}
    verfahren: set[str] = set()
    iterationen: int | None = None
    residuum: float | None = None
    try:
        nummern = sorted(lasten)
        kontakt = None
        # Nur für Resonanzfrequenzen und Knicken bleibt der Aufbau des Lösers liegen.
        schwingt = bool(resonanzen or resonanz_bis_Hz or frequenzbereiche)
        vorrat: dict[str, Any] | None = {} if schwingt or knicken else None
        if bolzen is not None and np.any(bolzen[2]):
            from voxwerk.fem.kontakt import Bolzenkontakt

            kontakt = Bolzenkontakt(*bolzen)
        if kontakt is None:
            # Steifigkeit und Zerlegung einmal, alle Lastfaelle darin geloest.
            ergebnisse = loese_tetraeder_mehrere(
                basis,
                c,
                gesperrt,
                [lasten[n] for n in nummern],
                loeser=loeser,
                federn=federn,
                schraeg=None if bolzen is None else bolzen[:2],
                reaktionspunkte=an_lagern,
                vorrat=vorrat,
            )
        else:
            # Bolzenkontakt: je Lastfall die eigene Kontaktmenge (`loese_tetraeder_kontakt`).
            mit_zahl = loese_tetraeder_kontakt(
                basis,
                c,
                gesperrt,
                [lasten[n] for n in nummern],
                kontakt,
                loeser=loeser,
                federn=federn,
                anfaenge=[
                    _kontakt_vom_voxel(kontakt, basis, (kontakt_anfang or {}).get(n))
                    for n in nummern
                ],
                reaktionspunkte=an_lagern,
            )
            ergebnisse = [e for e, _, _ in mit_zahl]
            for n, (_, zahl, zug) in zip(nummern, mit_zahl, strict=True):
                sag(f"  Lastfall {namen[n]}: Bolzenkontakt nach {zahl} Lösungen in Ruhe")
                if zug > 0.0:
                    sag(
                        f"  Lastfall {namen[n]}: Am Bolzen bleiben {zug:.3g} N Zug stehen; "
                        "ohne sie wäre das Bauteil frei beweglich (Lager prüfen)."
                    )
        for nummer, ergebnis in zip(nummern, ergebnisse, strict=True):
            verfahren.add(ergebnis.loeser)
            if ergebnis.iterationen is not None:
                iterationen = max(iterationen or 0, ergebnis.iterationen)
            if ergebnis.residuum is not None:
                residuum = max(residuum or 0.0, ergebnis.residuum)
            zusatz = (
                ""
                if ergebnis.iterationen is None
                else f", {ergebnis.iterationen} Iterationen, Restresiduum {ergebnis.residuum:.1e}"
            )
            sag(f"  Lastfall {namen[nummer]}: Löser {ergebnis.loeser}{zusatz}")
            nachgiebigkeit += ergebnis.nachgiebigkeit  # alle Gewichte sind 1 (Konzept)
            verformungen.append(
                verformung_von(namen[nummer], punkte, ergebnis.verschiebung, system, lastknoten)
            )
            kraefte = lagerkraefte_von(
                namen[nummer], stellen, punkte, lasten[nummer], ergebnis, system
            )
            if kraefte is None:
                lagerkraft_hinweis = SUMME_STIMMT_NICHT
            else:
                lagerkraefte.extend(kraefte)

            # Spannung an den Ecken (P2: Dehnung im Element linear, also exakt); ihr Mittel ist
            # der Wert in der Elementmitte, den die Spannungsansicht zeigt (Test in
            # tests/test_knotenspannung.py).
            ecken = eckspannungen(basis, ergebnis.verschiebung, c)
            spannungen = ecken.mean(axis=1)
            if spannungsfeld is not None:
                vergleich = von_mises(spannungen)
                alt = spannungsfeld.get("werte")
                spannungsfeld["knoten"] = np.asarray(knoten)
                spannungsfeld["tetraeder"] = np.asarray(tetraeder)
                spannungsfeld["werte"] = vergleich if alt is None else np.maximum(alt, vergleich)
            mitten = tetmittelpunkte(basis)
            # **Gemittelte Knotenspannung an der Oberfläche** (Entscheidung 30.11.2026, ersetzt
            # den Wert je Tetraeder vom 28.11.2026): Die Spitze an einer Kerbe liegt an der
            # Oberfläche, die Elementmitte darunter. Lochplatte gegen Heywood bei
            # Kerbradius/Netzkante 1 bis 5: Elementmitte -4 bis -13 %, Knoten -1 bis +5 %
            # (docs/arbeitsstand.md). Gemittelt wird der Tensor, dann die Festigkeitsformel.
            bewertbar = ~_ausgenommen_um_auswahl(
                konfiguration, system, mitten, zone_mm=ausnahmezone_mm(h)
            )
            am_knoten = festigkeit_netz.bewertbare_randknoten(basis, bewertbar)
            if not np.any(am_knoten):
                return Netznachweis(
                    grund=(
                        "Nach dem Ausnehmen der Lasteinleitungszonen bleibt kein "
                        "Randknoten zu bewerten."
                    )
                )
            am_eck = festigkeit_netz.knotenmittel(basis, ecken)
            je_knoten = auslastung(am_eck, aufgabe.material)
            dieser = float(np.max(je_knoten[am_knoten]))
            if bruchfeld is not None:
                moden = versagensmoden(am_eck, aufgabe.material.festigkeit)
                ergaenze(gefahr, je_knoten, am_knoten, moden, namen[nummer])
            hoechste = max(hoechste, dieser)
            sag(f"  Lastfall {namen[nummer]}: Auslastung {dieser:.4f} am Netz")
            sag(f"  Lastfall {namen[nummer]}: Verformung {verformungen[-1].groesste_mm:.3g} mm")
            befunde = pruefe_kraftgrenzen(grenzen, nummer, namen[nummer], ergebnis.verschiebung)
            grenzbefunde += befunde
            for befund in befunde:
                sag(befund.meldung())
            for bohrung in lastbohrungen:
                schief = schiefstellung_von(
                    namen[nummer], bohrung, basis, ergebnis.verschiebung, system
                )
                schiefstellungen.append(schief)
                if schief.deutlich:
                    sag(schief.meldung())
            je_lastfall.append((namen[nummer], dieser))
    except MemoryError:
        # Der Nachweis ist die Speicherspitze des Laufs; ohne dies ginge der ganze Bericht verloren.
        return Netznachweis(grund=SPEICHER_REICHT_NICHT)
    except (ValueError, RuntimeError) as fehler:
        return Netznachweis(grund=f"Die Rechnung am Netz scheiterte: {fehler}")

    if bruchfeld is not None:
        zaehlt = np.ones(len(gefahr["auslastung"]), dtype=bool)
        zaehlt[basis.mesh.t[:, ~bewertbar]] = False  # wie `bewertbare_randknoten`, auch innen
        ort = basis.mesh.p[:, gefahr["stelle"]]
        bruchfeld["bruchgefahr"] = Bruchgefahr(
            knoten=np.asarray(basis.mesh.p.T),
            tetraeder=np.asarray(basis.mesh.t.T),
            auslastung=gefahr["auslastung"],
            bewertet=zaehlt,
            ort_mm=(float(ort[0]), float(ort[1]), float(ort[2])),
            hoechste=gefahr["hoechste"],
            mode=gefahr["mode"],
            lastfall=gefahr["lastfall"] if len(nummern) > 1 else "",
            sicherheitsfaktor=float(aufgabe.material.sicherheitsfaktor),
        )
    if verformungsfeld is not None:
        ecken_dofs = basis.nodal_dofs  # (3, Ecken)
        verformungsfeld.update(
            knoten=np.asarray(basis.mesh.p.T),
            tetraeder=np.asarray(basis.mesh.t.T),
            lastfaelle=tuple(v.lastfall for v in verformungen),
            verschiebung=np.stack([e.verschiebung[ecken_dofs].T for e in ergebnisse]),
        )
    knickbefund = None
    if knicken:
        # Vor den Resonanzfrequenzen: Eine starre Punktmasse leert dort den Aufbau.
        knickbefund = _knicken_am_netz(
            system,
            basis,
            c,
            gesperrt,
            federn,
            bolzen,
            kontakt,
            [(namen[n], e) for n, e in zip(nummern, ergebnisse, strict=True)],
            vorrat,
            knickfeld,
            sag,
        )
    resonanz = None
    if schwingt:
        resonanz = _resonanz_am_netz(
            konfiguration,
            system,
            basis,
            c,
            gesperrt,
            federn,
            bolzen,
            kontakt,
            resonanzen,
            vorrat,
            resonanzfeld,
            sag,
            resonanz_bis_Hz,
            frequenzbereiche,
        )
    return Netznachweis(
        nachgiebigkeit_entwurf=_oder_none(nachgiebigkeit_entwurf),
        nachgiebigkeit_voxel=_oder_none(nachgiebigkeit_voxel),
        nachgiebigkeit_netz=float(nachgiebigkeit),
        auslastung_voxel=_oder_none(auslastung_voxel),
        auslastung_netz=hoechste,
        auslastung_je_lastfall=tuple(je_lastfall),
        tetraeder=int(len(tetraeder)),
        freiheitsgrade=int(basis.N),
        elementgroesse_mm=groesse,
        sekunden=time.perf_counter() - beginn,
        netzhinweis=netzhinweis,
        # Je Aufruf derselbe Weg; die Menge hat also ein Element.
        loeser=", ".join(sorted(verfahren)),
        iterationen=iterationen,
        residuum=residuum,
        verformungen=tuple(verformungen),
        schiefstellungen=tuple(schiefstellungen),
        grenzbefunde=tuple(grenzbefunde),
        lagerkraefte=() if lagerkraft_hinweis else tuple(lagerkraefte),
        lagerkraft_hinweis=lagerkraft_hinweis,
        lagerkraft_geteilt=geteilt,
        resonanz=resonanz,
        knicken=knickbefund,
    )
