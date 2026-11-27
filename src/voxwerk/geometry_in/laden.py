# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Geometrie einlesen: STL und STEP.

Konzept, "Voxelisierung und Auswahlobjekte": "Einlesen: STEP oder STL. Die
Laengeneinheit wird aus der Datei gelesen und nach mm umgerechnet; ist sie
unbekannt, bricht der Lauf ab."

Konzept, "Typische Fehler": "STEP-Einheit nicht gelesen (Zoll statt mm): Das
Bauteil ist falsch skaliert."

Zu den beiden Formaten
----------------------
**STEP** traegt seine Einheit im Dateitext (`SI_UNIT(.MILLI., .METRE.)` oder
ein `CONVERSION_BASED_UNIT` fuer Zoll). Gelesen wird sie hier zweimal, mit
Absicht:

1. OpenCASCADE rechnet beim Einlesen auf mm um (der STEP-Leser von OCP,
   `validation/occ_step.py`; die Arbeitseinheit `xstep.cascade.unit` steht
   ab Werk auf MM, gelesen am 01.11.2026 mit OCP 8.0.1.1).
2. Zusaetzlich wird die Angabe aus dem Dateitext gelesen und im Ergebnis
   vermerkt. Sie wird **nicht** zum Skalieren benutzt -- das hat Schritt 1
   schon getan -- sondern um sie im Bericht nennen zu koennen und um
   abzubrechen, wenn keine zu finden ist. Genau das verlangt das Konzept.

Seit dem 01.11.2026 ist OCP (cadquery-ocp-novtk) der einzige STEP-Leser.
Bis dahin lief STEP ueber Gmsh als eigenes Programm oder ueber pythonocc;
Gmsh steht unter GPL-2+ und ist aus dem Produkt entfernt
(docs/stueckliste.md).

**STL kennt keine Einheit.** Die Datei besteht nur aus Zahlen. Die Regel "ist
sie unbekannt, bricht der Lauf ab" wuerde STL damit unbenutzbar machen -- und
stillschweigend Millimeter anzunehmen widerspraeche der Regel "keine stillen
Standardwerte". Deshalb muss die Einheit bei STL **angegeben** werden; ohne
Angabe bricht der Lauf mit einer Meldung ab, die das erklaert. Siehe OP-8 in
docs/befunde.md: Der Konfigurationsdatei fehlt dafuer ein Feld.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

# Umrechnung in Millimeter.
EINHEITEN: dict[str, float] = {
    "mm": 1.0,
    "millimeter": 1.0,
    "cm": 10.0,
    "zentimeter": 10.0,
    "m": 1000.0,
    "meter": 1000.0,
    "in": 25.4,
    "inch": 25.4,
    "zoll": 25.4,
    "ft": 304.8,
    "fuss": 304.8,
}

STL_ENDUNGEN = (".stl", ".obj", ".ply", ".3mf")
STEP_ENDUNGEN = (".step", ".stp")

# SI-Vorsaetze, wie STEP sie schreibt, umgerechnet in Millimeter.
_STEP_VORSAETZE: dict[str, float] = {
    "$": 1000.0,  # kein Vorsatz: Meter
    ".MILLI.": 1.0,
    ".CENTI.": 10.0,
    ".DECI.": 100.0,
    ".KILO.": 1_000_000.0,
    ".MICRO.": 0.001,
}
_STEP_BENANNT: dict[str, tuple[str, float]] = {
    "INCH": ("inch", 25.4),
    "FOOT": ("ft", 304.8),
    "MILLIMETRE": ("mm", 1.0),
    "METRE": ("m", 1000.0),
}


@dataclass(frozen=True)
class GeladeneGeometrie:
    """Ein eingelesenes Bauteil, in Millimetern, im CAD-Koordinatensystem."""

    netz: object
    """Das Dreiecksnetz (trimesh.Trimesh)."""

    datei: Path
    einheit: str
    """Die Längeneinheit der Datei, etwa "mm" oder "inch"."""

    einheit_quelle: str
    """Woher die Einheit stammt: "aus der Datei gelesen" oder "angegeben"."""

    flaechennummer: object = None
    flaechenart: object = None
    """Bei STEP je Flächennummer die Art der CAD-Fläche (ebene, zylinder, kegel, kugel, torus,
    freiform); sonst `None`."""
    """Je Dreieck die Nummer seiner CAD-Fläche -- nur bei STEP.

    **Die Information entsteht beim Vernetzen und ging bisher
    verloren.** Der Vernetzer (damals Gmsh) kannte die Flächen des STEP;
    geschrieben wurde aber ein STL, und das kennt nur Dreiecke. Die
    Oberfläche hat die Flächen danach mühsam wiedergefunden, über
    Knickwinkel zwischen Nachbardreiecken -- eine Heuristik als Ersatz für
    etwas, das vorlag.

    Gemessen am Testteil (damals mit Gmsh): 83.000 Dreiecke auf **9
    Flächen**, und die neun sind genau die des Bauteils (drei Bohrungen,
    zwei Seiten, zwei Stirnflächen, oben und unten). Seit dem 01.11.2026
    vernetzt OCP; die Nummern laufen lückenlos ab 0.

    `None` bei STL -- dort gibt es wirklich keine Flächen, und der
    Knickwinkel bleibt dort das richtige Verfahren.
    """

    cad_volumen_mm3: float | None = None
    """Das genaue Volumen aus dem CAD-Kern, wenn verfügbar (nur bei STEP).

    Das Dreiecksnetz hat ein etwas anderes Volumen als der exakte Körper; für
    die Abweichung im Bericht ist der CAD-Wert der bessere Bezug.
    """

    @property
    def netzvolumen_mm3(self) -> float:
        """Volumen des Dreiecksnetzes."""
        return float(self.netz.volume)

    @property
    def abmessungen_mm(self) -> np.ndarray:
        """Kantenlaengen des umschliessenden Quaders.

        Konzept, "Typische Fehler": Die Kontrolle gegen eine falsch gelesene
        Einheit ist, die Abmessungen im Bericht gegen das CAD zu halten.
        """
        unten, oben = np.asarray(self.netz.bounds)
        return oben - unten


def einheit_faktor(einheit: str) -> float:
    """Umrechnungsfaktor einer Einheit nach Millimeter."""
    schluessel = einheit.strip().lower()
    if schluessel not in EINHEITEN:
        raise ValueError(
            f"Unbekannte Längeneinheit '{einheit}'. Möglich sind: "
            f"{', '.join(sorted(set(EINHEITEN)))}."
        )
    return EINHEITEN[schluessel]


def lies_step_einheit(pfad: Path) -> tuple[str, float]:
    """Liest die Laengeneinheit aus dem Text einer STEP-Datei.

    Returns:
        Name der Einheit und ihr Faktor nach Millimeter.

    Raises:
        ValueError: wenn sich keine Laengeneinheit finden laesst. Das Konzept
            verlangt an dieser Stelle ausdruecklich den Abbruch -- ein falsch
            skaliertes Bauteil faellt sonst erst am Ergebnis auf.
    """
    text = pfad.read_text(encoding="utf-8", errors="replace")

    # Benannte Einheiten (Zoll, Fuss) stehen als CONVERSION_BASED_UNIT.
    for name in re.findall(r"CONVERSION_BASED_UNIT\s*\(\s*'([^']+)'", text, re.IGNORECASE):
        schluessel = name.strip().upper().replace(" ", "")
        if schluessel in _STEP_BENANNT:
            return _STEP_BENANNT[schluessel]

    # Sonst der SI-Eintrag mit METRE; andere SI_UNIT-Zeilen (RADIAN und so
    # fort) gehen uns nichts an.
    for vorsatz, basis in re.findall(
        r"SI_UNIT\s*\(\s*([^,]*?)\s*,\s*\.([A-Z]+)\.\s*\)", text, re.IGNORECASE
    ):
        if basis.upper() != "METRE":
            continue
        schluessel = vorsatz.strip().upper()
        if schluessel in _STEP_VORSAETZE:
            faktor = _STEP_VORSAETZE[schluessel]
            name = {1.0: "mm", 10.0: "cm", 100.0: "dm", 1000.0: "m"}.get(
                faktor, f"{schluessel.strip('.').lower()}meter"
            )
            return name, faktor

    raise ValueError(
        f"In '{pfad.name}' ließ sich keine Längeneinheit finden. Das Konzept verlangt "
        "hier den Abbruch: Ein falsch skaliertes Bauteil fällt sonst erst am Ergebnis "
        "auf. Gib die Einheit in der Konfigurationsdatei an, wenn du sie kennst."
    )


def _lade_stl(pfad: Path, einheit: str | None) -> GeladeneGeometrie:
    """Laedt ein Dreiecksnetz. Die Einheit muss angegeben sein."""
    import trimesh

    if einheit is None:
        raise ValueError(
            f"Zu '{pfad.name}' fehlt die Längeneinheit. Dateien dieses Formats enthalten "
            "keine Einheitenangabe -- die Datei besteht nur aus Zahlen. Millimeter "
            "stillschweigend anzunehmen wäre genau die Art stiller Standardwert, die das "
            "Konzept ausschließt. Gib die Einheit an (zum Beispiel 'mm' oder 'inch')."
        )
    faktor = einheit_faktor(einheit)

    netz = trimesh.load_mesh(str(pfad), process=True)
    if isinstance(netz, trimesh.Scene):
        netz = (
            netz.to_mesh()
            if hasattr(netz, "to_mesh")
            else trimesh.util.concatenate(list(netz.geometry.values()))
        )
    if not isinstance(netz, trimesh.Trimesh) or len(netz.faces) == 0:
        raise ValueError(f"Aus '{pfad.name}' ließ sich kein Dreiecksnetz lesen.")

    if faktor != 1.0:
        netz.apply_scale(faktor)
    return GeladeneGeometrie(
        netz=netz,
        datei=pfad,
        einheit=einheit.strip().lower(),
        einheit_quelle="angegeben",
    )


def _lade_step(pfad: Path, netzfeinheit_mm: float | None) -> GeladeneGeometrie:
    """Lädt eine STEP-Datei über OCP und vernetzt die Oberfläche je CAD-Fläche.

    Das Volumen kommt aus dem CAD-Kern und ist damit genau -- nicht aus dem
    Netz, das durch die Facettierung schon abweicht. Fehlt OCP, bricht das
    Einlesen mit einer Meldung ab (RuntimeError); einen Rückfall gibt es
    seit dem 01.11.2026 nicht mehr.
    """
    import trimesh

    from voxwerk.validation.occ_step import lies_occ_step_mit_arten

    # Zuerst die Einheit aus dem Dateitext; das bricht ab, wenn keine da ist.
    einheit, _faktor = lies_step_einheit(pfad)
    punkte, dreiecke, flaechennummer, volumen, _diagonale, flaechenart = lies_occ_step_mit_arten(
        pfad, netzfeinheit_mm
    )

    # **`process=False`**: Das Zusammenführen doppelter Knoten darf die
    # Reihenfolge der Dreiecke nicht verschieben -- sonst passen die
    # Flächennummern nicht mehr dazu.
    netz = trimesh.Trimesh(vertices=punkte, faces=dreiecke, process=False)
    netz.merge_vertices()
    # **Pol einer Kugelfläche** (27.11.2026): Dort setzt OpenCASCADE ein Dreieck, dessen zwei
    # Ecken nach dem Zusammenführen derselbe Knoten sind. Es hat keine Fläche, macht aber eine
    # Kante mit vier und eine mit einem Dreieck; das Netz galt als undicht. Weg damit, die
    # Flächennummern im Gleichschritt.
    f = np.asarray(netz.faces)
    ganz = (f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])
    if not ganz.all():
        netz.update_faces(ganz)
        netz.remove_unreferenced_vertices()
        flaechennummer = np.asarray(flaechennummer)[ganz]
    if len(netz.faces) == 0:
        raise ValueError(f"Die Vernetzung von '{pfad.name}' ergab keine Dreiecke.")
    if netz.volume < 0:
        # Dreht die Umlaufrichtung, nicht die Reihenfolge.
        netz.invert()
    return GeladeneGeometrie(
        netz=netz,
        datei=pfad,
        einheit=einheit,
        einheit_quelle="aus der Datei gelesen",
        flaechennummer=flaechennummer,
        flaechenart=flaechenart,
        cad_volumen_mm3=volumen,
    )


def lade_geometrie(
    datei: str | Path,
    einheit: str | None = None,
    netzfeinheit_mm: float | None = None,
) -> GeladeneGeometrie:
    """Laedt den Entwurfsraum und bringt ihn auf Millimeter.

    Args:
        datei: STL (oder OBJ, PLY, 3MF) oder STEP.
        einheit: Die Laengeneinheit. Bei STL **noetig**, weil das Format keine
            traegt. Bei STEP wird sie aus der Datei gelesen; eine Angabe hier
            wird dann gegen die Datei geprueft.
        netzfeinheit_mm: Nur fuer STEP -- wie fein die Oberflaeche vernetzt
            wird, als linearer Sehnenfehler (siehe `validation/occ_step.py`).
            Ohne Angabe ein Fuenfzigstel der Diagonale. Sinnvoll ist
            feiner als die Voxelkante, sonst verschenkt man Genauigkeit bei der
            Voxelisierung.

    Raises:
        ValueError: wenn die Datei fehlt, das Format unbekannt ist, die
            Einheit fehlt oder das Netz nicht wasserdicht ist.
        RuntimeError: bei STEP, wenn OCP (cadquery-ocp-novtk) fehlt.
    """
    pfad = Path(datei)
    if not pfad.is_file():
        raise ValueError(f"Die Geometriedatei '{pfad}' gibt es nicht.")

    endung = pfad.suffix.lower()
    if endung in STEP_ENDUNGEN:
        geladen = _lade_step(pfad, netzfeinheit_mm)
        if einheit is not None and einheit.strip().lower() != geladen.einheit:
            raise ValueError(
                f"In der Konfiguration steht die Einheit '{einheit}', '{pfad.name}' gibt aber "
                f"'{geladen.einheit}' an. Eine der beiden Angaben ist falsch -- weiterrechnen "
                "wäre gefährlich, weil das Bauteil dann um einen Faktor daneben liegt."
            )
    elif endung in STL_ENDUNGEN:
        geladen = _lade_stl(pfad, einheit)
    else:
        raise ValueError(
            f"Unbekanntes Format '{endung}' bei '{pfad.name}'. Möglich sind: "
            f"{', '.join(STEP_ENDUNGEN + STL_ENDUNGEN)}."
        )

    if not geladen.netz.is_watertight:
        raise ValueError(
            f"Das Netz aus '{pfad.name}' ist nicht wasserdicht ({len(geladen.netz.faces)} "
            "Dreiecke). Dann ist nicht festgelegt, was innen und was außen ist, und die "
            "Voxelisierung wäre Raten. Schließe das Netz im CAD oder mit pymeshfix."
        )
    if geladen.netz.volume <= 0.0:
        raise ValueError(
            f"Das Netz aus '{pfad.name}' hat kein positives Volumen. Vermutlich zeigen die "
            "Flächen nach innen."
        )
    return geladen
