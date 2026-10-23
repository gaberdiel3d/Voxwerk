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

import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from strukturoptimierer.strength.auswertung import NACHBARLAGEN

ANTEIL_VOXELKANTE = 0.5
"""Ab welchem Abstand gewarnt wird, als Anteil der Voxelkante.

Gemessen: Im schlechten Fall lagen 2,18 mm zwischen Lagerfläche und
Netz (Voxelkante 2 mm), im guten 0,000 mm. Dazwischen ist viel Platz;
die halbe Voxelkante trennt beide sicher und meldet nicht bei jeder
Facettierung.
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
            f"entfernt (Grenze {self.grenze_mm:.3f} mm). Das gedruckte Bauteil reicht dort "
            "nicht hin: Die Binarisierung hat das graue Material an der Einleitung "
            "weggeschnitten, die Glättung die Fläche weiter eingezogen. **Die Rechnung "
            "gilt damit für ein anderes Bauteil als das gedruckte.** Abhilfe: die Fläche "
            "als geschützten Bereich markieren -- im Fenster genügt ein Offset beim "
            "Markieren."
        )


def pruefe_erreichbarkeit(
    konfiguration,
    system,
    netz,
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
        ValueError: wenn das Netz keine Punkte hat.
    """
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl

    punkte = np.asarray(netz.vertices, dtype=np.float64)
    if punkte.size == 0:
        raise ValueError("Das Netz hat keine Punkte; daran lässt sich nichts messen.")

    grenze = float(anteil) * float(voxelkante_mm)
    befunde: list[Erreichbarkeit] = []
    for art, angaben in (("Lager", konfiguration.lager), ("Kraft", konfiguration.kraefte)):
        for angabe in angaben:
            auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, art)
            befunde.append(
                Erreichbarkeit(
                    art=art,
                    name=angabe.name,
                    abstand_mm=float(np.min(auswahl.abstand(punkte))),
                    grenze_mm=grenze,
                )
            )
    return tuple(befunde)


def warnungen(befunde) -> tuple[str, ...]:
    """Die Sätze zu den Befunden, die nicht erreicht werden."""
    return tuple(b.als_text() for b in befunde if not b.erreicht)


# --------------------------------------------------------------------------- #
# Der Nachweis am Tetraedernetz
# --------------------------------------------------------------------------- #

ELEMENTFAKTOR = 1.0
"""Elementgröße des Tetraedernetzes als Vielfaches der Voxelkante.

Gemessen am Testteil: 2 mm und 1,5 mm Elementgröße geben 21,86 und
21,90 N*mm Nachgiebigkeit -- 0,2 Prozent auseinander. Die Voxelkante
genügt also; feiner kostet nur Zeit.
"""

ORDNUNG = 2
"""Quadratische Tetraeder. Lineare sind bei Biegung zu steif."""

VORSCHRIFT_UNGEEICHT = (
    "Die Auswertevorschrift am Netz ist **nicht geeicht**. Gemessen am "
    "Testteil: Die Auslastung hängt kaum von der Netzfeinheit ab (0,836 bei "
    "2 mm gegen 0,806 bei 1 mm Elementen), aber stark von der Vorschrift -- "
    "eine Zone von 10 statt 6 mm halbiert sie auf 0,405, eine Glättung über "
    "4 statt 2 mm auf 0,446. Der rohe Spitzenwert ist eine Singularität an "
    "der Kante (45,8 bzw. 27,9). Das Konzept verlangt dafür eine feste "
    "Vorschrift; unsere ist aus dem Voxelmodell übernommen und am Netz noch "
    "nicht an Versuchen geprüft."
)
"""Was zu jeder Zahl aus dem Netznachweis gehört.

Ohne diesen Satz liest jemand "+147 Prozent" und hält es für Physik.
Es ist die Vorschrift.
"""


@dataclass(frozen=True)
class Netznachweis:
    """Was die unabhängige Rechnung am fertigen Netz sagt.

    `grund` ist leer, wenn gerechnet wurde; sonst steht dort, warum
    nicht. **Ein fehlender Nachweis ist kein Fehler des Laufs** -- aber
    er muss sichtbar sein, sonst hält ihn jemand für bestanden.
    """

    nachgiebigkeit_voxel: float = 0.0
    nachgiebigkeit_netz: float = 0.0
    auslastung_voxel: float = 0.0
    auslastung_netz: float = 0.0
    tetraeder: int = 0
    freiheitsgrade: int = 0
    elementgroesse_mm: float = 0.0
    sekunden: float = 0.0
    grund: str = ""

    @property
    def gelaufen(self) -> bool:
        return not self.grund

    @property
    def abweichung_nachgiebigkeit(self) -> float:
        """Netz gegen Voxelmodell. Positiv heißt: das Netz ist weicher."""
        return self.nachgiebigkeit_netz / self.nachgiebigkeit_voxel - 1.0

    @property
    def abweichung_auslastung(self) -> float:
        """Netz gegen Voxelmodell. Positiv heißt: das Netz ist höher ausgelastet."""
        return self.auslastung_netz / self.auslastung_voxel - 1.0

    def als_text(self) -> str:
        if not self.gelaufen:
            return f"Nicht gerechnet: {self.grund}"
        return (
            f"Nachgiebigkeit {self.nachgiebigkeit_voxel:.4g} -> "
            f"{self.nachgiebigkeit_netz:.4g} N*mm "
            f"({self.abweichung_nachgiebigkeit:+.2%}); Auslastung "
            f"{self.auslastung_voxel:.4f} -> {self.auslastung_netz:.4f} "
            f"({self.abweichung_auslastung:+.2%}); {self.tetraeder} Tetraeder, "
            f"{self.freiheitsgrade} Freiheitsgrade, {self.sekunden:.1f} s"
        )


def randbedingungen_am_netz(konfiguration, system, basis, toleranz_mm: float):
    """Lager und Lasten der Aufgabe auf die Freiheitsgrade einer Basis.

    **Dieselben Auswahlobjekte wie im Voxelmodell.** Sie rechnen auf
    Koordinaten, nicht auf Voxeln -- deshalb lassen sie sich ohne
    Umweg auf ein Tetraedernetz anwenden. Das ist die Voraussetzung
    dafür, dass beide Rechnungen wirklich dieselbe Aufgabe lösen.

    **Nicht auf die Netzecken**, sondern auf die Freiheitsgrade:
    Quadratische Tetraeder haben Mittenknoten, und der Kraftvektor
    läuft über alle Freiheitsgrade.

    Raises:
        ValueError: wenn eine Auswahl das Netz nicht trifft. Dann ist
            der Nachweis nicht zu rechnen -- und das ist ein Befund
            über das Bauteil, kein Fehler des Werkzeugs.
    """
    from strukturoptimierer.fem.lasten import knotenkraefte
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl
    from strukturoptimierer.validation.tetraeder_fe import doflagen

    punkte = doflagen(basis)[::3]

    gesperrt: list[np.ndarray] = []
    for angabe in konfiguration.lager:
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, "Das Lager")
        treffer = np.flatnonzero(auswahl.abstand(punkte) <= toleranz_mm)
        if treffer.size == 0:
            raise ValueError(f"Das Lager '{angabe.name}' trifft das fertige Netz nicht.")
        gesperrt.extend(3 * treffer + richtung for richtung in range(3))

    lasten: dict[int, np.ndarray] = {}
    for angabe in konfiguration.kraefte:
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, "Die Kraft")
        treffer = np.flatnonzero(auswahl.abstand(punkte) <= toleranz_mm)
        if treffer.size == 0:
            raise ValueError(f"Die Kraft '{angabe.name}' trifft das fertige Netz nicht.")
        werte = knotenkraefte(
            punkte[treffer],
            kraft_N=system.richtung_hin(angabe.kraft_N),
            moment_Nmm=system.richtung_hin(angabe.moment_Nmm),
            verteilung=angabe.verteilung,
            achse=getattr(auswahl, "achse", None),
        )
        vektor = lasten.setdefault(angabe.lastfall, np.zeros(basis.N))
        for richtung in range(3):
            np.add.at(vektor, 3 * treffer + richtung, werte[:, richtung])

    if not gesperrt:
        raise ValueError("Die Aufgabe hat kein Lager; ohne Lagerung ist nichts zu rechnen.")
    if not lasten:
        raise ValueError("Die Aufgabe hat keine Last; ohne Last ist nichts zu rechnen.")
    return np.unique(np.concatenate(gesperrt)), lasten


def _ausgenommen_um_auswahl(konfiguration, system, mitten, zone_mm: float) -> np.ndarray:
    """Tetraeder in Lager- und Lastzone, die nicht bewertet werden.

    Dieselbe Vorschrift wie im Voxelmodell ("die Elemente der Lager- und
    Kraftauswahl plus zwei Elementlagen darum"), nur in Millimetern
    statt in Lagen -- auf einem Tetraedernetz gibt es keine Lagen.
    """
    aus = np.zeros(len(mitten), dtype=bool)
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl

    for art, angaben in (("Lager", konfiguration.lager), ("Kraft", konfiguration.kraefte)):
        for angabe in angaben:
            auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, art)
            aus |= auswahl.abstand(mitten) <= zone_mm
    return aus


def nachweis_am_netz(
    aufgabe,
    konfiguration,
    system,
    stl: Path | str,
    nachgiebigkeit_voxel: float,
    auslastung_voxel: float,
    *,
    elementfaktor: float = ELEMENTFAKTOR,
    melde=None,
) -> Netznachweis:
    """Rechnet das fertige Netz unabhängig nach.

    Konzept, Ebene 3: "Gmsh-Tetraedernetz des geglätteten Endnetzes
    [...] Nachweis am tatsächlichen Bauteil", und: "Bei
    Grenzwertüberschreitung im Nachweis meldet das Programm Auslastung
    und Abweichung zum Voxel-FE."

    **Gerechnet wird mit demselben Werkstoff und denselben
    Auswahlobjekten** wie im Voxelmodell -- sonst verglichen die beiden
    Rechnungen nicht dieselbe Aufgabe. Unabhängig sind Diskretisierung
    (Tetraeder statt Hexaeder, quadratisch statt linear) und Geometrie
    (das geglättete, geschnittene Netz statt des Voxelmodells).

    **Scheitert er, wirft er den Lauf nicht weg.** Der Grund steht im
    Ergebnis und im Bericht.
    """
    import time

    sag = melde if melde is not None else (lambda _text: None)
    beginn = time.perf_counter()

    from strukturoptimierer.validation.gmsh import (
        gmsh_benutzbar,
        lies_msh_tetraeder,
        vernetze_tetraeder,
    )

    grund = gmsh_benutzbar()
    if grund is not None:
        return Netznachweis(grund=f"Gmsh ist nicht benutzbar ({grund})")

    h = aufgabe.gitter.h_mm
    groesse = float(elementfaktor) * h
    try:
        with tempfile.TemporaryDirectory(prefix="so_nachweis_") as ordner:
            msh = vernetze_tetraeder(stl, Path(ordner) / "netz.msh", groesse)
            knoten, tetraeder = lies_msh_tetraeder(msh)
    except (OSError, RuntimeError, ValueError) as fehler:
        return Netznachweis(grund=f"Das Tetraedernetz entstand nicht: {fehler}")

    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.strength.versagen import auslastung
    from strukturoptimierer.validation.festigkeit_netz import (
        glaette_im_radius,
        tetmittelpunkte,
        tetspannungen,
        tetvolumen,
    )
    from strukturoptimierer.validation.tetraeder_fe import baue_basis, loese_tetraeder

    try:
        basis = baue_basis(knoten, tetraeder, ordnung=ORDNUNG)
        gesperrt, lasten = randbedingungen_am_netz(konfiguration, system, basis, h)
    except ValueError as fehler:
        return Netznachweis(grund=str(fehler))

    c = steifigkeit(aufgabe.material.steifigkeit)
    gewichte = {k.lastfall: 1.0 for k in konfiguration.kraefte}

    nachgiebigkeit = 0.0
    hoechste = 0.0
    try:
        for nummer, kraft in sorted(lasten.items()):
            ergebnis = loese_tetraeder(basis, c, gesperrt, kraft)
            nachgiebigkeit += gewichte.get(nummer, 1.0) * ergebnis.nachgiebigkeit

            spannungen = tetspannungen(basis, ergebnis.verschiebung, c)
            mitten, volumen = tetmittelpunkte(basis), tetvolumen(basis)
            roh = auslastung(spannungen, aufgabe.material)
            geglaettet = glaette_im_radius(roh, mitten, volumen, radius_mm=h)
            bewertbar = ~_ausgenommen_um_auswahl(
                konfiguration, system, mitten, zone_mm=(NACHBARLAGEN + 1) * h
            )
            if not np.any(bewertbar):
                return Netznachweis(
                    grund=(
                        "Nach dem Ausnehmen der Lasteinleitungszonen bleibt kein "
                        "Tetraeder zu bewerten."
                    )
                )
            hoechste = max(hoechste, float(np.max(geglaettet[bewertbar])))
            sag(f"  Lastfall {nummer}: Auslastung {hoechste:.4f} am Netz")
    except (ValueError, RuntimeError) as fehler:
        return Netznachweis(grund=f"Die Rechnung am Netz scheiterte: {fehler}")

    return Netznachweis(
        nachgiebigkeit_voxel=float(nachgiebigkeit_voxel),
        nachgiebigkeit_netz=float(nachgiebigkeit),
        auslastung_voxel=float(auslastung_voxel),
        auslastung_netz=hoechste,
        tetraeder=int(len(tetraeder)),
        freiheitsgrade=int(basis.N),
        elementgroesse_mm=groesse,
        sekunden=time.perf_counter() - beginn,
    )
