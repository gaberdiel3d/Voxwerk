# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Aus Konfiguration und Geometrie wird eine fertige Aufgabe.

Konzept, "Architektur": `geometry_in` hat die Aufgabe, "STEP oder STL laden,
Auswahlobjekte in Zonen, Lager und Lasten uebersetzen, ins
Druckkoordinatensystem drehen, voxelisieren". Genau das passiert hier, in
dieser Reihenfolge.

Hier greifen auch die Pruefregeln, die **Geometrie brauchen** und deshalb beim
Lesen der Konfigurationsdatei noch nicht greifen konnten:

- "jede Bettflaeche ... beruehrt den Entwurfsraum, und der ganze Entwurfsraum
  liegt auf der Seite der Normale (Toleranz eine halbe Voxelkante)"
- "jede Auswahl trifft Material (Entwurfsraum oder geschuetzten Bereich)"
- "Geschuetzte Bereiche und Lager ueberlappen den Entwurfsraum; Auswahlen im
  CAD-Ausgesparten werden gemeldet"
- "Nicht erreichbare Ziele werden gemeldet"
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

from voxwerk.config.lesen import (
    KURZSIMULATION,
    MODELLLAGE,
    Bettflaeche,
    Konfiguration,
    KraftAngabe,
    auswahlen_von,
    beschleunigungen_je_lastfall,
    fliehkraftfaelle,
    gegenlastfaelle,
    hat_kraftgrenzen,
    stellungen,
    wirkende_kraefte,
)
from voxwerk.core.bewegung import RICHTUNG_ALLE, RICHTUNG_KRAFT, Kraftgrenze, drehanteile
from voxwerk.core.frequenz import Punktmasse
from voxwerk.core.problem import Aufgabe, Gitter, Lastfall, Zonen
from voxwerk.fem.lasten import (
    druck_resultierende,
    fliehkraft_elementlasten,
    in_kraftvektor,
    knotenkraefte,
    ohne_zeilen,
    schwerkraft_elementlasten,
    volumenlast_matrix,
    wirkendes_moment,
)
from voxwerk.geometry_in.achsvertauschung import (
    abbildung_zwischen,
    kuerzeste_achse,
    vertausche,
)
from voxwerk.geometry_in.auswahl import Ebene, Flaechenauswahl, Volumenauswahl
from voxwerk.geometry_in.druckkoordinaten import (
    Druckkoordinatensystem,
    pruefe_bettflaeche,
)
from voxwerk.geometry_in.laden import GeladeneGeometrie, lade_geometrie
from voxwerk.geometry_in.voxel import Voxelisierung, baue_gitter, voxelisiere
from voxwerk.manufacturing.ueberhang import unerreichbare_elemente


@dataclass(frozen=True)
class Aufbau:
    """Die fertige Aufgabe samt allem, was auf dem Weg dorthin entstanden ist.

    Der Bericht braucht mehr als die Aufgabe selbst -- etwa die Abweichung
    zwischen Voxelmodell und CAD und die gewaehlte Bettflaeche.
    """

    aufgabe: Aufgabe
    geometrie: GeladeneGeometrie
    system: Druckkoordinatensystem
    voxelisierung: Voxelisierung
    bettflaeche: Bettflaeche
    warnungen: tuple[str, ...] = field(default=())

    @property
    def volumenabweichung(self) -> float:
        """Relative Abweichung des Voxelmodells vom CAD-Volumen.

        Konzept: "Das Voxelvolumen weicht vom CAD-Volumen ab; die Abweichung
        steht im Bericht." Bezug ist das genaue CAD-Volumen, wo vorhanden --
        das Dreiecksnetz hat durch die Facettierung selbst schon eine kleine
        Abweichung.
        """
        bezug = self.geometrie.cad_volumen_mm3 or self.geometrie.netzvolumen_mm3
        return self.voxelisierung.voxelvolumen_mm3 / bezug - 1.0


def _waehle_bettflaeche(konfiguration: Konfiguration, vorgabe: str | None) -> Bettflaeche:
    """Legt die Druckrichtung fest.

    Die Kurzsimulation, die unter mehreren Kandidaten waehlt, ist M7. Bis
    dahin muss die Richtung benannt sein -- geraten wird nicht.
    """
    if vorgabe is not None:
        for flaeche in konfiguration.bettflaechen:
            if flaeche.name == vorgabe:
                return flaeche
        namen = ", ".join(f.name for f in konfiguration.bettflaechen)
        raise ValueError(
            f"Die Bettfläche '{vorgabe}' steht nicht in der Konfiguration. Angegeben sind: {namen}."
        )
    if konfiguration.richtung_wahl == KURZSIMULATION:
        namen = ", ".join(f.name for f in konfiguration.bettflaechen)
        raise ValueError(
            "In der Konfiguration steht 'richtung_wahl: kurzsimulation'. Welche Lage das "
            "ist, rechnet die Kurzrechnung aus (`manufacturing.orientation.kurzrechnung`, "
            "auf der Kommandozeile der Befehl 'ausrichtung'). Ihr Ergebnis ist ein "
            "**Vorschlag**: Setze danach 'richtung_wahl' auf einen der Namen "
            f"({namen}) oder gib die Fläche beim Aufbau mit. Der Aufbau wählt nicht "
            "selbst -- das Konzept lässt die Wahl beim Nutzer."
        )
    gewaehlt = konfiguration.gewaehlte_bettflaeche()
    assert gewaehlt is not None
    return gewaehlt


def auswahlname(name: str, nummer: int) -> str:
    """Der Name in Meldungen: die erste Auswahl heisst wie die Kraft, die weiteren `(Auswahl 2)`."""
    return name if nummer == 0 else f"{name} (Auswahl {nummer + 1})"


def _druckkraft(netz, system: Druckkoordinatensystem, auswahlen, h_mm: float, angabe) -> np.ndarray:
    """Die Resultierende eines Flächendrucks, im Druckkoordinatensystem.

    Genommen werden die Dreiecke des Bauteils, deren Ecken alle höchstens eine Voxelkante von der
    Auswahlfläche entfernt liegen (wie bei den Knoten der Auswahl). Bei einer Ebene zählen nur
    Dreiecke, deren Normale zur Ebenennormalen zeigt (bei einem Flächenstück: zur Normalen der
    nächsten Stelle); sonst kämen Randstreifen angrenzender Flächen dazu. Bei mehreren Auswahlen
    zählt ein Dreieck, das in mehreren liegt, **einmal**.
    """
    if not isinstance(auswahlen, list | tuple):
        auswahlen = [auswahlen]
    punkte = system.punkt_hin(np.asarray(netz.vertices, dtype=np.float64))
    flaechen = np.asarray(netz.faces)
    ecken = punkte[flaechen]  # (n, 3, 3)
    normalen = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    laenge = np.linalg.norm(normalen, axis=1)
    normalen = normalen / np.where(laenge > 0, laenge, 1.0)[:, None]
    gewaehlt = np.zeros(len(flaechen), dtype=bool)
    for auswahl in auswahlen:
        nah = np.all(auswahl.abstand_bis(ecken.reshape(-1, 3), h_mm).reshape(-1, 3) <= h_mm, axis=1)
        ebenennormale = getattr(auswahl, "normale", None)
        if ebenennormale is not None:
            nah &= (normalen @ np.asarray(ebenennormale)) >= 0.9
        elif hasattr(auswahl, "normale_bei") and nah.any():
            # Flächenstück: dieselbe Probe gegen die Normale der nächsten Stelle der Fläche;
            # sonst käme bei einem Teil dünner als eine Voxelkante die Rückseite dazu.
            nummern = np.flatnonzero(nah)
            bei = auswahl.normale_bei(ecken[nummern].mean(axis=1))
            nah[nummern] = np.einsum("ij,ij->i", normalen[nummern], bei) >= 0.9
        gewaehlt |= nah
    return druck_resultierende(ecken[gewaehlt], angabe.druck_MPa)


def druckkraft_je_MPa(netz, system, auswahlen, h_mm: float) -> np.ndarray:
    """Die Resultierende von 1 MPa auf den Auswahlen, im Druckkoordinatensystem in N.

    Für die Oberfläche: Sie zeigt zum Druck die Gesamtkraft und lehnt eine Auswahl, auf der sich
    der Druck aufhebt, schon beim Anklicken ab -- mit derselben Rechnung wie beim Aufbau.

    Raises:
        ValueError: wie `fem.lasten.druck_resultierende`.
    """
    auswahlen = tuple(auswahlen)
    gebaut = [_flaechenauswahl(a, "druck", system, "Der Druck") for a in auswahlen]
    angabe = KraftAngabe(
        name="druck",
        lastfall=1,
        auswahl=auswahlen[0],
        kraft_N=np.zeros(3),
        moment_Nmm=np.zeros(3),
        druck_MPa=1.0,
    )
    return _druckkraft(netz, system, gebaut, h_mm, angabe)


def _symmetrie_aus(konfiguration, system, gitter, zonen, warnungen: list[str]):
    """Die Symmetrieebenen im Druckkoordinatensystem, auf die Gitterebene gelegt.

    Warnt, wenn eine Ebene dafür verschoben werden musste und wie viele aktive Elemente keinen
    aktiven Spiegelpartner haben.

    Raises:
        ValueError: bei einer Ebene, deren Normale im Druckkoordinatensystem keine Achse ist, und
            bei einer Ebene, die das Gitter nicht schneidet.
    """
    from voxwerk.core.problem import Symmetrieebene
    from voxwerk.design.symmetrie import ACHSEN, Symmetriestufe

    ebenen = []
    for angabe in konfiguration.symmetrie:
        n = system.richtung_hin(angabe.normale)
        achse = int(np.argmax(np.abs(n)))
        if abs(n[achse]) < 1.0 - 1e-6:
            raise ValueError(
                f"Die Symmetrieebene '{angabe.name}' steht im Druckkoordinatensystem schräg. Sie "
                "braucht eine achsparallele Lage (die Normale in CAD muss auf eine Achse des "
                "gedrehten Bauteils fallen, nicht schräg dazu)."
            )
        if (
            achse == 2
            and konfiguration.drucker.ueberhang_erzwungen
            and konfiguration.drucker.ueberhangbewertung_aktiv
        ):
            raise ValueError(
                f"Die Symmetrieebene '{angabe.name}' steht senkrecht zur Druckrichtung. Der "
                "Überhangfilter macht den Entwurf nach oben druckbar, ein nach oben und unten "
                "spiegelbildlicher Entwurf hätte auf einer Seite Überhänge: Beides zugleich geht "
                "nicht. Wähle eine Ebene in x oder y, eine andere Bauteillage oder schalte den "
                "Überhangfilter aus (Stützen im Druck)."
            )
        lage = float(system.punkt_hin(angabe.punkt_mm)[achse])
        try:
            stufe = Symmetriestufe(gitter, zonen, achse, lage)
        except ValueError as fehler:
            raise ValueError(f"Symmetrieebene '{angabe.name}': {fehler}") from fehler
        verschoben = stufe.lage_gitter_mm - lage
        if abs(verschoben) > 1e-6 * gitter.h_mm:
            warnungen.append(
                f"Symmetrie '{angabe.name}': Die Ebene liegt nicht auf dem Voxelgitter und wurde "
                f"in der {ACHSEN[achse]}-Achse um {verschoben:+.3g} mm auf die nächste Gitterebene "
                f"verschoben (höchstens eine Viertel-Voxelkante, hier {gitter.h_mm / 4:.3g} mm)."
            )
        if stufe.ohne_partner:
            warnungen.append(
                f"Symmetrie '{angabe.name}': {stufe.ohne_partner} von {stufe.n_aktiv} aktiven "
                "Elementen haben keinen aktiven Spiegelpartner (Rand des Gitters, feste oder "
                "leere Zone gegenüber); sie bleiben frei, der Entwurf ist dort nicht symmetrisch."
            )
        ebenen.append(Symmetrieebene(name=angabe.name, achse=achse, lage_mm=stufe.lage_gitter_mm))
    return tuple(ebenen)


def _drehsymmetrie_aus(konfiguration, system, gitter, zonen, warnungen: list[str]):
    """Die Drehsymmetrie im Druckkoordinatensystem oder `None`.

    Raises:
        ValueError: wenn die Drehachse nicht in Druckrichtung läuft (ohne Druckverfahren: nicht
            entlang einer Achse) und wenn kein Element ein Gegenstück hat.
    """
    from voxwerk.core.problem import Drehsymmetrie
    from voxwerk.design.drehsymmetrie import ohne_gegenstueck

    angabe = konfiguration.drehsymmetrie
    if angabe is None:
        return None
    richtung = system.richtung_hin(angabe.achse_richtung)
    achse = int(np.argmax(np.abs(richtung)))
    gerade = abs(richtung[achse]) >= 1.0 - 1e-6
    if konfiguration.modus == "isotrop":
        if not gerade:
            raise ValueError(
                "Die Drehachse der Drehsymmetrie steht schräg. Sie muss entlang einer der Achsen "
                "x, y oder z des Bauteils laufen."
            )
    elif not gerade or achse != 2:
        raise ValueError(
            "Die Drehachse der Drehsymmetrie läuft nicht in Druckrichtung. Lege das Bauteil so, "
            "dass die Achse senkrecht auf dem Druckbett steht, oder entferne die Drehsymmetrie: "
            "Quer dazu gedruckt wäre jeder Abschnitt anders belastbar und anders druckbar."
        )
    arm = system.richtung_hin(angabe.arm_mm)
    dreh = Drehsymmetrie(
        achse=achse,
        mitte_mm=tuple(float(x) for x in system.punkt_hin(angabe.achse_punkt_mm)),
        winkel0_rad=float(np.arctan2(arm[(achse + 2) % 3], arm[(achse + 1) % 3])),
        anzahl=angabe.anzahl,
        gespiegelt=angabe.gespiegelt,
    )
    ohne = int(np.count_nonzero(ohne_gegenstueck(gitter, zonen, dreh)))
    if ohne and ohne == zonen.n_aktiv:
        raise ValueError(
            "Die Drehsymmetrie passt nicht zum Bauteil: Keine Stelle wiederholt sich um die "
            "Drehachse. Prüfe, ob die Achse in der Mitte des Bauteils liegt."
        )
    if ohne:
        warnungen.append(
            f"Drehsymmetrie: An {100.0 * ohne / zonen.n_aktiv:.1f} % des Bauteils fehlt in "
            f"mindestens einem der {dreh.anzahl} Abschnitte das Gegenstück, zum Beispiel weil dort "
            "eine Bohrung oder ein geschützter Bereich liegt. An diesen Stellen können die "
            "Abschnitte verschieden werden."
        )
    return dreh


STUECK_MIN_KNOTEN = 10
"""Ein Stück einer Ebenenauswahl mit weniger Knoten zählt nicht (Rand, Rundung, Rasterrest). [A]"""

STUECK_MIN_ANTEIL = 0.02
"""Und eines mit weniger als diesem Anteil aller Knoten der Auswahl auch nicht. [A]"""


def _stuecke_der_auswahl(knoten: np.ndarray, gitter) -> list[int]:
    """Die Knotenzahl je zusammenhängendem Stück einer Knotenmenge, größtes zuerst.

    Zusammenhängend heißt: Nachbarn im Knotengitter einschließlich der Diagonalen, nach einem
    Schritt Aufweitung. Eine schiefe Ebene trifft die Knoten als Treppenband; ohne die Aufweitung
    zerfiele sie in Stufen, die keine getrennten Stücke sind. Stücke unter `STUECK_MIN_KNOTEN` und
    unter `STUECK_MIN_ANTEIL` der Auswahl bleiben unbeachtet.
    """
    from scipy import ndimage  # noqa: PLC0415

    nx, ny, nz = gitter.nelx + 1, gitter.nely + 1, gitter.nelz + 1
    maske = np.zeros(nx * ny * nz, dtype=bool)
    maske[np.asarray(knoten, dtype=np.int64)] = True
    raum = maske.reshape(nz, ny, nx)
    marken, anzahl = ndimage.label(
        ndimage.binary_dilation(raum, structure=np.ones((3, 3, 3), dtype=bool)),
        structure=np.ones((3, 3, 3), dtype=bool),
    )
    if anzahl < 2:
        return [int(np.count_nonzero(raum))] if anzahl else []
    je_stueck = np.bincount(marken[raum], minlength=anzahl + 1)[1:]
    grenze = max(STUECK_MIN_KNOTEN, int(np.ceil(STUECK_MIN_ANTEIL * knoten.size)))
    return sorted((int(n) for n in je_stueck if n >= grenze), reverse=True)


RANDANTEIL_MIN = 0.45
"""Ein Anteil an Knoten an der Oberfläche darunter heißt: Die Ebene schneidet durchs Bauteil.

Gemessen (24.11.2026, Voxelkante 1,5 mm): **Schnitte durchs Innere** haben 0,20 bis 0,34 Knoten an
der Oberfläche (Block 24 mm: 0,31; Platte: 0,34; Riegel 225 mm: 0,20; Keil, schräg: 0,23; die zwei
unbeabsichtigten Ebenen am Wandwinkel: 0,16 und 0,19). **Flächen** liegen bei 0,55 bis 0,74
(Außenflächen und Unterseiten von Block, Platte und Riegel, schräge 45-Grad-Fläche am Keil: 0,73;
ebene Kraftfläche am Wandwinkel: 0,57; Bohrungen: 0,79). Die Knotenwahl reicht bis eine Voxelkante
in die Fläche hinein, deshalb zählt dort nur eine von zwei Knotenlagen am Rand. Die Schwelle liegt
zwischen den Gruppen. Nur ein sehr kleines Teil (Würfel 9 mm: Schnitt 0,49 bis 0,64) fällt in
den Bereich der Flächen und bleibt ohne Warnung. Gestützt auf einfache Formen und einen echten
Fall [A]."""


def _randanteil(knoten: np.ndarray, materiell: np.ndarray, gitter) -> float:
    """Welcher Anteil der Knoten liegt an der Oberfläche (mindestens ein Nachbarelement leer)?"""
    nx, ny, nz = gitter.nelx, gitter.nely, gitter.nelz
    belegt = np.zeros((nz + 2, ny + 2, nx + 2), dtype=np.int8)
    belegt[1:-1, 1:-1, 1:-1] = np.asarray(materiell, dtype=np.int8).reshape(nz, ny, nx)
    nachbarn = np.zeros((nz + 1, ny + 1, nx + 1), dtype=np.int8)
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                nachbarn += belegt[dz : dz + nz + 1, dy : dy + ny + 1, dx : dx + nx + 1]
    am_rand = (nachbarn < 8).reshape(-1)  # ein Nachbarelement ist leer oder außerhalb des Gitters
    return float(np.mean(am_rand[np.asarray(knoten, dtype=np.int64)]))


def _knoten_einer_auswahl(
    auswahl, name: str, gitter, zonen, was: str, warnungen: list[str] | None
) -> np.ndarray:
    """Die Knoten einer Flächenauswahl; zerfällt eine unbegrenzte Ebene, gibt es eine Warnung.

    Eine Ebene ohne Begrenzung sperrt oder belastet jede Stelle des Bauteils auf ihr. Am Wandwinkel
    (M8-Test, 24.11.2026) waren es zwei Ebenen mit 5.304 Knoten über das ganze Bauteil, die Kraft
    hing deshalb an unbeabsichtigten Lagern. Eine Warnung statt eines Abbruchs: Zwei
    Auflageflächen in einer Ebene können gewollt sein, und Dateien von Hand haben unbegrenzte
    Ebenen immer.
    """
    knoten = auswahl.knoten(gitter, zonen.materiell)
    if warnungen is not None and isinstance(auswahl, Ebene) and auswahl.begrenzung is None:
        anteil = _randanteil(knoten, zonen.materiell, gitter)
        if anteil < RANDANTEIL_MIN:
            warnungen.append(
                f"{was} '{name}': Die Ebene schneidet durch das Bauteil: Nur {anteil:.0%} der "
                f"{knoten.size} Knoten liegen an der Oberfläche, der Rest im Inneren. Eine Ebene "
                "ohne Begrenzung wählt alle Knoten auf ihr, auch tief im Material; gemeint war "
                "vermutlich eine schräge oder gekrümmte Fläche (zum Beispiel die Senkung einer "
                "Bohrung). Klicke die Fläche im Fenster neu an (ebene Fläche oder die Wandung der "
                "Bohrung) oder lege die Auswahl von Hand fest."
            )
        stuecke = _stuecke_der_auswahl(knoten, gitter)
        if len(stuecke) >= 2:
            zahlen = ", ".join(f"{n}" for n in stuecke[:4]) + (" ..." if len(stuecke) > 4 else "")
            warnungen.append(
                f"{was} '{name}': Die Ebene trifft {len(stuecke)} getrennte Flächenstücke "
                f"(Knoten je Stück: {zahlen}). Eine Ebene ohne Begrenzung gilt für jede Stelle des "
                "Bauteils, die auf ihr liegt; gemeint war vermutlich nur ein Stück. Klicke die "
                "Fläche im Fenster neu an: Die Auswahl wird dann auf das angeklickte Stück "
                "begrenzt. Sind alle Stücke gewollt, ist die Warnung ohne Folgen."
            )
    return knoten


def _knoten_aller_auswahlen(
    angabe, system, gitter, zonen, was: str, warnungen: list[str] | None = None
) -> np.ndarray:
    """Die Knoten der Vereinigung aller Auswahlen eines Eintrags, aufsteigend, jeder einmal.

    Raises:
        ValueError: wenn eine Auswahl keinen Knoten trifft, mit deren Nummer (`Auswahl 2`).
    """
    listen = []
    for i, a in enumerate(auswahlen_von(angabe)):
        name = auswahlname(angabe.name, i)
        auswahl = _flaechenauswahl(a, name, system, was)
        listen.append(_knoten_einer_auswahl(auswahl, name, gitter, zonen, was, warnungen))
    return np.unique(np.concatenate(listen)).astype(np.int64)


def _bolzenlager_aus(
    konfiguration, system, gitter, zonen, gesperrte_dofs: np.ndarray, warnungen: list[str]
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Knoten, Projektoren und radiale Richtungen der Bolzenlager, im Druckkoordinatensystem.

    Je Bohrung: die Knoten ihrer Wand und an jedem der Projektor auf die gesperrten Richtungen
    zur Achse (`fem/schraeg.py`). Wo radial gewählt ist, hält der Bolzen radial nur auf Druck
    (Weg B, `fem/kontakt.py`); dafür steht je Knoten die radiale Richtung nach außen, sonst eine
    Nullzeile. Ein Knoten in zwei Bolzenlagern sperrt beider Richtungen und hält dann beidseitig
    (zwei Bohrungen an einem Knoten haben keine gemeinsame radiale Richtung). Ein Knoten, an dem
    ein Lager schon sperrt, gehört dem Lager (Warnung).
    """
    from voxwerk.fem.schraeg import (  # noqa: PLC0415
        bolzenprojektoren,
        radialrichtungen,
        vereinige,
    )

    gesammelt: dict[int, np.ndarray] = {}
    richtung: dict[int, np.ndarray] = {}
    koordinaten = gitter.knotenkoordinaten()
    for angabe in konfiguration.lager:
        if not angabe.ist_bolzenlager:
            continue
        for i, a in enumerate(auswahlen_von(angabe)):
            name = auswahlname(angabe.name, i)
            auswahl = _flaechenauswahl(a, name, system, "Das Bolzenlager")
            knoten = _knoten_einer_auswahl(
                auswahl, name, gitter, zonen, "Das Bolzenlager", warnungen
            )
            try:
                q = bolzenprojektoren(
                    koordinaten[knoten],
                    auswahl.mittelpunkt_mm,
                    auswahl.achse,
                    angabe.richtungen,
                    auswahl.radius_mm,
                )
            except ValueError as fehler:
                raise ValueError(f"Bolzenlager '{name}': {fehler}") from fehler
            radial = np.zeros((knoten.size, 3))
            if "radial" in angabe.richtungen:
                radial = radialrichtungen(
                    koordinaten[knoten], auswahl.mittelpunkt_mm, auswahl.achse, auswahl.radius_mm
                )[1]
            for n, qn, rn in zip(knoten.tolist(), q, radial, strict=True):
                if n in gesammelt:
                    gesammelt[n] = vereinige(gesammelt[n][None], qn[None])[0]
                    richtung[n] = np.zeros(3)
                else:
                    gesammelt[n] = qn
                    richtung[n] = rn
    if not gesammelt:
        return np.empty(0, dtype=np.int64), np.empty((0, 3, 3)), np.empty((0, 3))
    knoten = np.array(sorted(gesammelt), dtype=np.int64)
    q = np.stack([gesammelt[int(n)] for n in knoten])
    radial = np.stack([richtung[int(n)] for n in knoten])
    im_lager = np.isin(knoten, np.asarray(gesperrte_dofs, dtype=np.int64) // 3)
    if im_lager.any():
        namen = ", ".join(f"'{g.name}'" for g in konfiguration.lager if g.ist_bolzenlager)
        warnungen.append(
            f"Bolzenlager ({namen}): {int(im_lager.sum())} von {knoten.size} Knoten liegen auch "
            "in einem festen Lager; dort hält das feste Lager."
        )
    return knoten[~im_lager], q[~im_lager], radial[~im_lager]


def _ohne_bolzenlast(
    knoten: np.ndarray, kraefte: np.ndarray, sperren, name: str
) -> tuple[np.ndarray, str | None]:
    """Nimmt die Last in gesperrter Richtung von Knoten eines Bolzenlagers (sie trägt der Bolzen).

    Wie `_ohne_lagerlast` für schräge Richtungen, aber ohne Nachskalieren: Die Randknoten, die
    eine Kraftfläche mit der Bohrung teilt, sind wenige; der Anteil steht in der Warnung.
    """
    if sperren[0].size == 0:
        return kraefte, None
    stelle = np.full(int(max(knoten.max(initial=0), sperren[0].max())) + 1, -1, dtype=np.int64)
    stelle[sperren[0]] = np.arange(sperren[0].size)
    platz = stelle[np.asarray(knoten, dtype=np.int64)]
    betroffen = np.flatnonzero(platz >= 0)
    if betroffen.size == 0:
        return kraefte, None
    anteil = np.einsum("mij,mj->mi", sperren[1][platz[betroffen]], kraefte[betroffen])
    if not np.any(np.abs(anteil) > 0.0):
        return kraefte, None
    neu = np.array(kraefte, dtype=np.float64)
    neu[betroffen] -= anteil
    verloren = float(np.abs(anteil).sum()) / max(float(np.abs(kraefte).sum()), 1e-300)
    return neu, (
        f"Kraft '{name}': {betroffen.size} Knoten der Fläche liegen am Bolzenlager; ihre Last in "
        f"gesperrter Richtung trägt der Bolzen ({verloren:.1%} der Knotenkräfte)."
    )


def _pruefe_starrkoerper(gitter, system, gestuetzte_dofs: np.ndarray, sperren) -> None:
    """Bricht ab, wenn sich das Bauteil trotz aller Lagerung frei bewegen kann.

    Raises:
        ValueError: mit der freien Bewegung (Drehung um eine Achse oder Verschiebung) in
            CAD-Richtungen.
    """
    from voxwerk.fem.schraeg import freie_starrkoerperbewegung  # noqa: PLC0415

    frei = freie_starrkoerperbewegung(gitter.knotenkoordinaten(), gestuetzte_dofs, sperren)
    if frei is None:
        return
    schub, drehung = frei[:3], frei[3:]
    if np.linalg.norm(drehung) >= np.linalg.norm(schub):
        r = np.atleast_2d(system.richtung_zurueck(drehung / np.linalg.norm(drehung)))[0]
        art = "um die Achse"
    else:
        r = np.atleast_2d(system.richtung_zurueck(schub / np.linalg.norm(schub)))[0]
        art = "entlang der Richtung"
    raise ValueError(
        f"Das Bauteil kann sich mit diesen Lagern frei bewegen: {art} "
        f"({r[0]:.2f}, {r[1]:.2f}, {r[2]:.2f}) (CAD-Koordinaten) hält nichts. Ein Bolzenlager "
        "lässt die Drehung um den Bolzen frei (und ohne 'axial' auch das Gleiten entlang); "
        "dafür braucht das Bauteil ein zweites Lager, etwa eine zweite Bohrung oder eine feste "
        "Fläche."
    )


def _federn_aus(
    konfiguration, system, gitter, zonen, gesperrte_dofs, gestuetzt: set[int], warnungen: list[str]
) -> tuple[np.ndarray, np.ndarray]:
    """Freiheitsgrade und Steifigkeit der Federlager auf dem Gitter.

    `gestuetzt` (die Druckachsen, die ein Lager sperrt) wird um die Achsen der Federn erweitert;
    Federn an gesperrten Freiheitsgraden entfallen mit einer Warnung in `warnungen`.
    """
    summe: dict[int, float] = {}
    for angabe in konfiguration.federn:
        # Die Gesamtsteifigkeit verteilt sich auf die Vereinigung aller Auswahlen.
        knoten = _knoten_aller_auswahlen(angabe, system, gitter, zonen, "Die Feder", warnungen)
        for name, k in zip("xyz", angabe.steifigkeit_N_mm, strict=True):
            if k <= 0.0:
                continue
            achse = druckachsen(system, (name,))[0]
            gestuetzt.add(achse)
            for dof in (3 * knoten + achse).tolist():
                summe[dof] = summe.get(dof, 0.0) + float(k) / knoten.size
    if not summe:
        return np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float64)
    dofs = np.array(sorted(summe), dtype=np.int64)
    werte = np.array([summe[int(d)] for d in dofs])
    frei = ~np.isin(dofs, gesperrte_dofs)
    if not np.all(frei):
        namen = ", ".join(f"'{f.name}'" for f in konfiguration.federn)
        warnungen.append(
            f"Federn ({namen}): {int(np.count_nonzero(~frei))} von {dofs.size} gefederten "
            "Freiheitsgraden liegen an gesperrten Knoten eines Lagers; dort fällt die Feder weg, "
            "das Lager hält fest."
        )
    return dofs[frei], werte[frei]


LAGERLAST_GENAUIGKEIT = 1e-9
"""Relative Schwelle, ab der eine Lastkomponente als „nicht null“ gilt (`_ohne_lagerlast`)."""


def _ohne_lagerlast(
    knoten: np.ndarray,
    kraefte: np.ndarray,
    gesperrte_dofs: np.ndarray,
    name: str,
    *,
    mit_moment: bool = False,
) -> tuple[np.ndarray, str | None]:
    """Nimmt die Last von Freiheitsgraden, die das Lager sperrt, und verteilt sie auf die übrigen.

    Der Fall ist alltäglich: Eine Kraft wirkt auf eine Fläche mit Bohrungen, und die Bohrungen sind
    das Lager. Die Randknoten gehören zu beiden. Ihre Last läuft ohnehin ins Lager und verformt das
    Bauteil nicht; sie wegzulassen ist richtig. Damit die Gesamtkraft bleibt, wie der Nutzer sie
    angegeben hat, übernehmen die übrigen Knoten den Rest (je Komponente mit dem Faktor
    Soll/Rest). Gesperrt wird je Freiheitsgrad: Eine z-Kraft an einem nur in x gesperrten Knoten
    bleibt.

    Args:
        knoten: Knotennummern der Kraftfläche.
        kraefte: ``(n, 3)`` Knotenkräfte, wie sie `knotenkraefte` liefert.
        gesperrte_dofs: Die Freiheitsgrade, die das Lager sperrt.
        name: Name der Kraft (für die Meldung).
        mit_moment: Die Kraft trägt ein Moment (dann stimmt es nur noch näherungsweise).

    Returns:
        Die Knotenkräfte ohne Last an gesperrten Freiheitsgraden und, wenn etwas weggelassen wurde,
        eine Warnung (sonst `None`).

    Raises:
        ValueError: wenn eine Komponente mit Last ganz an gesperrten Freiheitsgraden liegt.
    """
    dofs = 3 * np.asarray(knoten, dtype=np.int64)[:, None] + np.arange(3)[None, :]
    gesperrt = np.isin(dofs, gesperrte_dofs)
    betroffen = gesperrt & (kraefte != 0.0)
    if not betroffen.any():
        return kraefte, None
    soll = kraefte.sum(axis=0)
    betrag = np.abs(kraefte).sum(axis=0)
    neu = np.where(gesperrt, 0.0, kraefte)
    rest = neu.sum(axis=0)
    verloren = np.zeros(3)
    for c in range(3):
        if abs(soll[c]) <= LAGERLAST_GENAUIGKEIT * max(betrag[c], 1e-300):
            continue  # reine Momentenverteilung: ohne Nettolast, nichts nachzuskalieren
        if abs(rest[c]) <= LAGERLAST_GENAUIGKEIT * abs(soll[c]):
            raise ValueError(
                f"Kraft '{name}': Die Fläche liegt in Richtung {'xyz'[c]} ganz am Lager. Dort "
                "läuft die Last unmittelbar ins Lager und wäre wirkungslos. Die Kraft braucht "
                "Knoten, die das Lager nicht sperrt."
            )
        verloren[c] = float(kraefte[gesperrt[:, c], c].sum()) / float(soll[c])
        neu[:, c] *= soll[c] / rest[c]
    if not np.any(neu):
        raise ValueError(
            f"Kraft '{name}': Die Fläche liegt ganz am Lager. Dort läuft die Last unmittelbar "
            "ins Lager und wäre wirkungslos."
        )
    n_knoten = int(np.count_nonzero(betroffen.any(axis=1)))
    anteil_knoten = n_knoten / len(knoten)
    text = (
        f"Kraft '{name}': {n_knoten} von {len(knoten)} Angriffsknoten ({anteil_knoten:.1%}) liegen "
        f"am Lager (zum Beispiel am Rand einer Bohrung) und tragen nichts, ihre Last läuft ins "
        f"Lager. Die übrigen Knoten übernehmen sie (rund {float(np.abs(verloren).max()):.1%} der "
        "Kraft); die Gesamtkraft bleibt wie angegeben."
    )
    if mit_moment:
        text += " Ein Moment dieser Kraft stimmt dadurch nur näherungsweise."
    return neu, text


def schuetze_lasteinleitung(gitter: Gitter, zonen: Zonen, knoten: np.ndarray) -> tuple[Zonen, int]:
    """Macht die aktiven Elemente an den Lastknoten fest; gibt neue Zonen und ihre Zahl zurueck.

    Leere Elemente bleiben leer (sie liegen ausserhalb des Bauteils), feste bleiben fest. Gibt es
    nichts zu aendern, kommt dasselbe Zonenobjekt zurueck.
    """
    knoten = np.asarray(knoten, dtype=np.int64)
    if knoten.size == 0:
        return zonen, 0
    am_knoten = np.isin(gitter.elementknoten(), knoten).any(axis=1)
    neu = am_knoten & zonen.aktiv
    anzahl = int(np.count_nonzero(neu))
    if not anzahl:
        return zonen, 0
    return Zonen(aktiv=zonen.aktiv & ~neu, fest=zonen.fest | neu, leer=zonen.leer), anzahl


def druckachsen(system, richtungen: tuple[str, ...]) -> tuple[int, ...]:
    """Die Achsen des Druckkoordinatensystems, die den CAD-Richtungen entsprechen.

    CAD-x, -y, -z werden mit dem Bauteil ins Druckkoordinatensystem gedreht. Ist die Drehung eine
    Achsvertauschung (jede CAD-Achse fällt auf eine Druckachse), ist das Ergebnis eindeutig und
    folgt der Reihenfolge von `richtungen`. Bei einer schrägen Drehung gäbe es kein Lager "in x" im
    Druckkoordinatensystem: Sind ohnehin alle drei Richtungen gesperrt, ist die Lage egal und das
    Ergebnis (0, 1, 2); sonst wird es gemeldet.

    Raises:
        ValueError: bei einer schrägen Drehung und einer Auswahl von weniger als drei Richtungen.
    """
    spalten = np.asarray(system.drehmatrix, dtype=np.float64)
    ergebnis: list[int] = []
    for name in richtungen:
        spalte = spalten[:, "xyz".index(name)]
        achse = int(np.argmax(np.abs(spalte)))
        if not np.isclose(abs(spalte[achse]), 1.0, atol=1e-6):
            if tuple(sorted(richtungen)) == ("x", "y", "z"):
                return (0, 1, 2)
            raise ValueError(
                f"Das Bauteil liegt schräg im Druckkoordinatensystem; die CAD-Richtung '{name}' "
                "ist dort keine Achse. Lager mit gewählten Richtungen brauchen eine achsparallele "
                "Lage (das Bauteil wird nur um 90 Grad gekippt, nicht schräg gestellt). Wähle eine "
                "andere Bettfläche oder sperre alle drei Richtungen."
            )
        ergebnis.append(achse)
    return tuple(ergebnis)


def _flaechenauswahl(angabe, name: str, system: Druckkoordinatensystem, wofuer: str):
    """Baut eine Flaechenauswahl und prueft, dass es auch eine ist."""
    auswahl = angabe.erzeuge(name, system.drehmatrix, _verschiebung(system))
    if not isinstance(auswahl, Flaechenauswahl):
        raise ValueError(
            f"{wofuer} '{name}' verwendet die Auswahlart '{angabe.art}'. Das ist eine "
            "Volumenauswahl; Lager und Kräfte brauchen eine Fläche (zylinder, kegel, ebene, "
            "flaechenstueck oder markerdatei), weil sie auf Knoten wirken."
        )
    return auswahl


def _volumenauswahl(angabe, name: str, system: Druckkoordinatensystem):
    """Baut eine Volumenauswahl und prueft, dass es auch eine ist."""
    auswahl = angabe.erzeuge(name, system.drehmatrix, _verschiebung(system))
    if not isinstance(auswahl, Volumenauswahl):
        raise ValueError(
            f"Der geschützte Bereich '{name}' verwendet die Auswahlart '{angabe.art}'. Das "
            "ist eine Flächenauswahl; geschützte Bereiche brauchen ein Volumen "
            "(hohlzylinder, hohlkegel, flaechenschale, vertiefung oder quader), weil sie Elemente "
            "festlegen."
        )
    return auswahl


def flaechenauswahl_fuer(angabe, name: str, system: Druckkoordinatensystem):
    """Die Flächenauswahl einer Angabe im Druckkoordinatensystem (für die Ansicht)."""
    return _flaechenauswahl(angabe, name, system, "Die Auswahl")


def volumenauswahl_fuer(angabe, name: str, system: Druckkoordinatensystem):
    """Die Volumenauswahl einer Angabe im Druckkoordinatensystem (für die Ansicht)."""
    return _volumenauswahl(angabe, name, system)


def _verschiebung(system: Druckkoordinatensystem) -> np.ndarray:
    """Die Verschiebung, die zur Drehmatrix gehoert: Bettebene auf z = 0."""
    return system.punkt_hin(np.zeros(3))


@dataclass(frozen=True)
class Referenzvoxelisierung:
    """Eine Voxelisierung in der billigsten Lage, fuer weitere wiederverwendbar.

    Wer mehrere Bauteillagen desselben Teils aufbaut -- die Wahl der
    Druckausrichtung tut das, und Messreihen tun es auch -- rechnet die
    Voxelisierung sonst jedes Mal neu, obwohl sie sich nur umsortieren muesste.

    Bewusst **ausdruecklich** und nicht als stiller Zwischenspeicher: Ein
    Speicher, den niemand sieht, trifft irgendwann daneben und liefert dann
    falsche Zonen, ohne dass es auffaellt. Hier entscheidet der Aufrufer, und
    `_pruefe_passend` prueft, dass die Referenz zum Bauteil gehoert.
    """

    system: Druckkoordinatensystem
    gitter: Gitter
    voxel: Voxelisierung

    def _pruefe_passend(self, netz, h: float) -> None:
        """Gehoert diese Referenz zu diesem Bauteil und dieser Voxelkante?

        Das Netzvolumen ist ein billiger, aber scharfer Fingerabdruck: Zwei
        verschiedene Bauteile haben praktisch nie dasselbe.
        """
        if abs(self.gitter.h_mm - h) > 1e-12:
            raise ValueError(
                f"Die Referenzvoxelisierung ist für die Voxelkante {self.gitter.h_mm} mm "
                f"gerechnet, verlangt ist {h} mm."
            )
        volumen = float(netz.volume)
        if abs(self.voxel.netzvolumen_mm3 - volumen) > 1e-6 * max(abs(volumen), 1.0):
            raise ValueError(
                f"Die Referenzvoxelisierung gehört zu einem Netz mit "
                f"{self.voxel.netzvolumen_mm3:.6g} mm^3, das Bauteil hat {volumen:.6g} mm^3. "
                "Sie gehört zu einem anderen Bauteil."
            )


def referenzvoxelisierung(
    netz, h: float, ziel: Druckkoordinatensystem | None = None
) -> Referenzvoxelisierung:
    """Voxelisiert einmal in der Lage, in der das Bauteil in z am kuerzesten ist.

    Das Ergebnis kann an `baue_aufgabe` weitergegeben werden und deckt damit
    **jede** achsparallele Bauteillage ab, deren Bettebene auf einer Gitterebene liegt. Warum
    diese Lage die billigste ist, steht bei `_voxelisiere_guenstig`.

    `ziel`: Das Gitter liegt so, dass die Bettebene dieser Lage eine Gitterebene ist.
    """
    achse = kuerzeste_achse(netz)
    normale = np.zeros(3)
    normale[achse] = 1.0
    # Bettpunkt an der unteren Flaeche dieser Achse, damit das Bauteil im
    # Referenzsystem bei z >= 0 liegt -- wie es die Kette sonst auch haelt.
    punkt = np.asarray(netz.bounds[0], dtype=np.float64)
    system = Druckkoordinatensystem.aus_bettflaeche(punkt, normale, "intern")
    gedreht = system.netz_hin(netz)
    ebene = [0.0, 0.0, 0.0]
    abbildung = None if ziel is None else abbildung_zwischen(system, ziel)
    if abbildung is not None:
        # z_ziel = vorzeichen * x_quelle + verschiebung, und z_ziel = 0 ist das Bett.
        ebene[abbildung.quelle[2]] = -abbildung.vorzeichen[2] * abbildung.verschiebung_mm[2]
    gitter = baue_gitter(gedreht, h, rand_voxel=1, ebene_mm=(ebene[0], ebene[1], ebene[2]))
    return Referenzvoxelisierung(system, gitter, voxelisiere(gedreht, gitter))


def _bett_auf_gitterebene(gitter: Gitter) -> bool:
    """Ob z = 0 eine Gitterebene ist (bis auf Rundung)."""
    lage = gitter.ursprung_mm[2] / gitter.h_mm
    return abs(lage - round(lage)) < 1e-6


def _voxelisiere_guenstig(
    netz, system, h: float, referenz: Referenzvoxelisierung | None = None
) -> tuple[Gitter, Voxelisierung]:
    """Voxelisiert in der billigsten Lage und sortiert ins Zielsystem um.

    trimesh schiesst seine Strahlen entlang z, und die Kosten wachsen mit dem
    Weg durch das Bauteil. Am Testteil des Nutzers gemessen, bei **gleicher**
    Elementzahl: 12,5 s bei 25 mm Ausdehnung in z, 51,5 s bei 75 mm und
    113,6 s bei 150 mm. Fuer zwei Bauteillagen desselben Teils waren das 300
    und 1937 Sekunden -- ein Nutzer sieht die 32 Minuten als Haenger.

    Gerechnet wird deshalb in der Lage, in der das Bauteil in z am kuerzesten
    ist. Bei achsparalleler Bettnormale ist der Weg von dort ins Zielsystem
    eine reine Achsvertauschung, das Umsortieren also **exakt** -- siehe
    `achsvertauschung`, wo auch steht, warum das Zielgitter dafuer nicht neu
    gerastet werden darf.

    **Die Bettebene muss eine Gitterebene sein** (Konzept). Ist die Hoehe kein Vielfaches von h
    und liegt das Bett an der anderen Seite, passt eine mitgegebene Referenz nicht; dann wird
    fuer diese Lage neu voxelisiert (Component7, 30.12.2026: das Teil schwebte 0,5 mm).

    Ist die Bettnormale **nicht** achsparallel, wird direkt im Zielsystem
    gerechnet. Langsamer, aber richtig; geraten wird nicht.
    """
    if referenz is None:
        referenz = referenzvoxelisierung(netz, h, system)
    else:
        referenz._pruefe_passend(netz, h)

    abbildung = abbildung_zwischen(referenz.system, system)
    if abbildung is None:
        gedreht = system.netz_hin(netz)
        gitter = baue_gitter(gedreht, h, rand_voxel=1)
        return gitter, voxelisiere(gedreht, gitter)

    gitter, im_koerper = vertausche(referenz.gitter, referenz.voxel.im_koerper, abbildung)
    if not _bett_auf_gitterebene(gitter):
        referenz = referenzvoxelisierung(netz, h, system)
        gitter, im_koerper = vertausche(referenz.gitter, referenz.voxel.im_koerper, abbildung)
    return gitter, Voxelisierung(
        gitter=gitter,
        im_koerper=im_koerper,
        netzvolumen_mm3=referenz.voxel.netzvolumen_mm3,
    )


@dataclass(frozen=True)
class Vorschau:
    """Das Bauteil in Druckkoordinaten -- ohne Zonen, Lager und Lasten.

    **Wofuer das gut ist.** Eine `Aufgabe` verlangt mindestens einen
    Lastfall und mindestens ein Lager; das ist richtig so und schuetzt
    den Loeser. Nur: Im Fenster werden Lager und Kraefte **angeklickt**,
    und dafuer muss das Teil erst zu sehen sein. Bis zum 24.10.2026 ging
    das nicht -- ein frisch geladenes STEP blieb unsichtbar, weil der
    Aufbau an den fehlenden Lagern scheiterte (gemeldet vom Nutzer).

    Hier steht deshalb genau der Teil, der ohne Lasten auskommt: die
    geladene Geometrie und das Druckkoordinatensystem der gewaehlten
    Bettflaeche. `baue_aufgabe` baut darauf auf -- zwei Herleitungen
    desselben Systems waeren zwei Gelegenheiten, es verschieden falsch
    zu machen (Lektion 27).
    """

    geometrie: Any
    system: Any
    bettflaeche: Any


def lade_vorschau(
    konfiguration: Konfiguration,
    bettflaeche: str | None = None,
    netzfeinheit_mm: float | None = None,
    *,
    ohne_lage_zeigen: bool = False,
) -> Vorschau:
    """Laedt die Geometrie und dreht sie in die Druckkoordinaten.

    Dieselben Pruefungen wie in `baue_aufgabe`, nur ohne alles, was
    Lager und Kraefte braucht.

    `ohne_lage_zeigen` gilt **nur für die Ansicht im Fenster**: Steht noch keine Bauteillage
    fest (`richtung_wahl` ist `kurzsimulation`, keine genannt), zeigt die Vorschau das Bauteil in
    seiner Lage im Modell (nur nach unten verschoben). Gebaut wird damit nichts: `baue_aufgabe`
    ruft ohne die Option auf und lehnt eine fehlende Lage weiter ab.

    Raises:
        ValueError: bei unbrauchbarer Geometrie oder Bettflaeche.
    """
    h = konfiguration.voxelgroesse_mm
    geometrie = lade_geometrie(
        konfiguration.bauraum_datei,
        einheit=konfiguration.bauraum_einheit,
        netzfeinheit_mm=netzfeinheit_mm if netzfeinheit_mm is not None else h / 2.0,
    )
    ohne_wahl = (
        ohne_lage_zeigen
        and konfiguration.modus != "isotrop"
        and bettflaeche is None
        and konfiguration.richtung_wahl == KURZSIMULATION
    )
    if konfiguration.modus == "isotrop" or ohne_wahl:
        # Kein Bett, keine Drehung: Die Ebene liegt waagerecht an der Unterseite des Bauteils,
        # damit das Gitter bei z = 0 beginnt. Zurückgerechnet wird nur diese Verschiebung.
        # (Bei FDM ohne gewählte Lage ist das nur die Ansicht des neuen Modells: Die Lage legt der
        # Nutzer fest, und gebaut wird erst danach.)
        unterkante = float(np.asarray(geometrie.netz.vertices, dtype=np.float64)[:, 2].min())
        flaeche = Bettflaeche(
            name=MODELLLAGE,
            punkt_mm=np.array([0.0, 0.0, unterkante]),
            normale=np.array([0.0, 0.0, 1.0]),
        )
    else:
        flaeche = _waehle_bettflaeche(konfiguration, bettflaeche)
    system = pruefe_bettflaeche(geometrie.netz, flaeche.punkt_mm, flaeche.normale, h, flaeche.name)
    return Vorschau(geometrie=geometrie, system=system, bettflaeche=flaeche)


def _kraftgrenzen_aus(
    konfiguration,
    system: Druckkoordinatensystem,
    gitter: Gitter,
    knoten_je_kraft: dict[str, np.ndarray],
    kraftrichtungen: dict[str, dict[int, np.ndarray]],
    nummern: list[int],
) -> tuple[Kraftgrenze, ...]:
    """Die Grenzen je Kraft; leer, wenn keine Kraft oder Punktmasse eine eigene hat.

    Hat eine eine, stehen alle darin: Für die Flächen der übrigen gilt die gemeinsame Grenze.
    Eine Punktmasse, die in keinem Lastfall eine Kraft hat, wirkt nirgends und fehlt.
    """
    if not hat_kraftgrenzen(konfiguration):
        return ()
    angaben = [k for k in konfiguration.kraefte if k.name in knoten_je_kraft]
    orte = gitter.knotenkoordinaten()
    grenzen = []
    for k in angaben:
        richtungen = None
        richtung = RICHTUNG_ALLE if k.verschiebung_mm is None else k.verschiebung_richtung
        if richtung == RICHTUNG_KRAFT:
            richtungen = kraftrichtungen.get(k.name, {})
        elif richtung != RICHTUNG_ALLE:
            achse = system.richtung_hin(np.eye(3)["xyz".index(richtung)])
            richtungen = dict.fromkeys(nummern, achse)
        knoten = knoten_je_kraft[k.name]
        if k.verdrehung_grad is not None:
            try:
                drehanteile(orte[knoten], np.ones(knoten.size))
            except ValueError as fehler:
                raise ValueError(f"Kraft '{k.name}', Grenze für die Verdrehung: {fehler}") from None
        grenzen.append(
            Kraftgrenze(
                name=k.name,
                knoten=knoten,
                orte_mm=orte[knoten],
                gewichte=np.ones(knoten.size),
                verschiebung_mm=k.verschiebung_mm,
                richtungen=richtungen,
                richtung=richtung,
                verdrehung_grad=k.verdrehung_grad,
            )
        )
    return tuple(grenzen)


def _punktmassen_aus(
    konfiguration, system: Druckkoordinatensystem, knoten_je_kraft: dict[str, np.ndarray]
) -> tuple[Punktmasse, ...]:
    """Die Punktmassen für die Schwingungen im Lauf; ohne Frequenzbereich keine."""
    if not konfiguration.frequenzbereiche:
        return ()
    return tuple(
        Punktmasse(
            name=k.name,
            masse_t=1e-6 * float(k.masse_g),
            knoten=knoten_je_kraft[k.name],
            schwerpunkt_mm=np.asarray(system.punkt_hin(k.angriffspunkt_mm), dtype=np.float64),
        )
        for k in konfiguration.kraefte
        if getattr(k, "masse_g", None) is not None and k.name in knoten_je_kraft
    )


def baue_aufgabe(
    konfiguration: Konfiguration,
    bettflaeche: str | None = None,
    netzfeinheit_mm: float | None = None,
    referenz: Referenzvoxelisierung | None = None,
) -> Aufbau:
    """Baut aus einer gelesenen Konfiguration die fertige, geprueft gueltige Aufgabe.

    Args:
        konfiguration: Das Ergebnis von `lies_konfiguration`.
        bettflaeche: Name der Bettflaeche. Ohne Angabe wird `richtung_wahl`
            aus der Konfiguration genommen; steht dort `kurzsimulation`, bricht
            der Aufbau ab (das ist M7).
        referenz: Eine Voxelisierung aus `referenzvoxelisierung`, die fuer
            dieses Bauteil und diese Voxelkante gerechnet wurde. Wer mehrere
            Lagen aufbaut, spart damit die Voxelisierung je Lage. Ohne Angabe
            wird sie je Aufruf neu gerechnet.
        netzfeinheit_mm: Wie fein die STEP-Oberflaeche vernetzt wird. Ohne
            Angabe die halbe Voxelkante -- feiner als das Gitter, damit die
            Voxelisierung nicht an der Facettierung scheitert.

    Raises:
        ValueError: bei jeder Verletzung der Pruefregeln, mit Namen.
    """
    warnungen: list[str] = list(konfiguration.warnungen)
    h = konfiguration.voxelgroesse_mm

    vorschau = lade_vorschau(konfiguration, bettflaeche, netzfeinheit_mm)
    geometrie, system, flaeche = vorschau.geometrie, vorschau.system, vorschau.bettflaeche
    gitter, voxel = _voxelisiere_guenstig(geometrie.netz, system, h, referenz)
    im_koerper = voxel.im_koerper

    # --- Zonen ---------------------------------------------------------- #
    fest = np.zeros(gitter.nel, dtype=bool)
    masken: list[tuple[str, np.ndarray]] = []
    for angabe in konfiguration.geschuetzt:
        auswahl = _volumenauswahl(angabe.auswahl, angabe.name, system)
        getroffen = auswahl.elemente(gitter)  # wirft, wenn nichts getroffen wird
        im_material = getroffen & im_koerper
        if not np.any(im_material):
            raise ValueError(
                f"Der geschützte Bereich '{angabe.name}' liegt vollständig außerhalb des "
                "Entwurfsraums -- vermutlich in einer Aussparung des CAD-Modells. "
                "Geschützte Bereiche müssen den Entwurfsraum überlappen."
            )
        verloren = int(np.count_nonzero(getroffen & ~im_koerper))
        # Eine Vertiefung umschließt ihren Hohlraum; dort fehlt nichts.
        if verloren and angabe.auswahl.art != "vertiefung":
            warnungen.append(
                f"Vom geschützten Bereich '{angabe.name}' liegen {verloren} von "
                f"{int(np.count_nonzero(getroffen))} Elementen außerhalb des Entwurfsraums "
                "und bleiben leer."
            )
        fest |= im_material
        masken.append((angabe.name, im_material))

    # **Schwebt eine geschuetzte Zone in dieser Lage?** Das steht vor dem Lauf
    # fest und braucht keinen: Gerechnet wird auf dem vollen Entwurfsraum, und
    # mehr Material als das kann die Optimierung nicht aufbringen. Eine
    # geschuetzte Zone ist eine Vorgabe -- der Optimierer kann daran nichts
    # aendern, also ist die Aufgabe in diesem Punkt unerfuellbar. Am Testteil
    # ist genau das passiert, und gemerkt hat es erst die Netzpruefung nach 27
    # Minuten Rechnen.
    if masken and konfiguration.drucker.ueberhangbewertung_aktiv:
        unerreichbar = unerreichbare_elemente(
            gitter, im_koerper, konfiguration.drucker.ueberhangwinkel_grad
        )
        for name, maske in masken:
            schwebend = int(np.count_nonzero(maske & unerreichbar))
            if schwebend:
                warnungen.append(
                    f"Der geschützte Bereich '{name}' schwebt in der Lage "
                    f"'{flaeche.name}': {schwebend} von {int(np.count_nonzero(maske))} "
                    "Elementen können vom Bett aus nicht gestützt werden, auch wenn der "
                    "ganze Entwurfsraum gefüllt wäre. Der Optimierer kann daran nichts "
                    "ändern -- eine geschützte Zone ist eine Vorgabe. Entweder eine andere "
                    "Bauteillage wählen oder im Druck Stützmaterial einplanen."
                )

    zonen = Zonen(aktiv=im_koerper & ~fest, fest=fest, leer=~im_koerper)

    # --- Lager ------------------------------------------------------------ #
    gesperrt: list[np.ndarray] = []
    gestuetzt: set[int] = set()
    for angabe in konfiguration.lager:
        if angabe.ist_bolzenlager:
            continue  # danach, siehe `_bolzenlager_aus`
        achsen = druckachsen(system, angabe.richtungen)
        gestuetzt.update(achsen)
        # Mehrere Auswahlen: das Lager sperrt deren Vereinigung (ein Knoten zaehlt einmal).
        knoten = _knoten_aller_auswahlen(angabe, system, gitter, zonen, "Das Lager", warnungen)
        gesperrt.append(
            np.concatenate([3 * np.asarray(knoten, dtype=np.int64) + a for a in achsen])
        )
    gesperrte_dofs = (
        np.unique(np.concatenate(gesperrt)) if gesperrt else np.empty(0, dtype=np.int64)
    )

    # --- Federlager ------------------------------------------------------- #
    # Die Gesamtsteifigkeit je Richtung verteilt sich gleichmäßig auf die Knoten der Auswahl (wie
    # eine gleichmäßige Kraft). Wo ein Lager schon sperrt, fällt die Feder weg: Ein Freiheitsgrad
    # ist gesperrt oder gefedert, nicht beides.
    # --- Bolzenlager ------------------------------------------------------ #
    schraeg_knoten, schraeg_q, schraeg_radial = _bolzenlager_aus(
        konfiguration, system, gitter, zonen, gesperrte_dofs, warnungen
    )
    bolzen_dofs = (3 * schraeg_knoten[:, None] + np.arange(3)[None, :]).ravel()
    feder_dofs, feder_k = _federn_aus(
        konfiguration,
        system,
        gitter,
        zonen,
        np.union1d(gesperrte_dofs, bolzen_dofs),
        gestuetzt,
        warnungen,
    )
    symmetrie = _symmetrie_aus(konfiguration, system, gitter, zonen, warnungen)
    drehsymmetrie = _drehsymmetrie_aus(konfiguration, system, gitter, zonen, warnungen)
    if not gesperrt and feder_dofs.size == 0 and schraeg_knoten.size == 0:
        # Ohne diese Zeile meldete NumPy "need at least one array to
        # concatenate" -- eine Abbruchspur, die einem Nutzer nichts sagt.
        # Im Fenster kommt der Fall vor: Ein frischer Entwurf hat noch
        # kein Lager, und das ist dort kein Fehler, sondern der
        # Zwischenstand. Gerechnet wird er trotzdem nicht.
        raise ValueError(
            "Die Aufgabe hat kein Lager. Ohne Lager ist das Gleichungssystem nicht "
            "lösbar -- das Bauteil könnte sich frei bewegen. Markiere die Fläche, an "
            "der es gehalten wird."
        )
    # Jede Verschiebungsrichtung braucht irgendwo eine Lagerung, sonst rutscht das Bauteil weg und
    # das System ist singulär. (Drehungen werden hier nicht geprüft [A], außer mit Bolzenlager.)
    frei = [name for name, a in zip("xyz", (0, 1, 2), strict=True) if a not in gestuetzt]
    if schraeg_knoten.size:
        # Ein Bolzenlager hält in schrägen Richtungen und lässt Drehungen frei: Hier werden alle
        # sechs Starrkörperbewegungen geprüft, nicht nur die Achsen.
        frei = []
        _pruefe_starrkoerper(
            gitter,
            system,
            np.union1d(gesperrte_dofs, feder_dofs),
            (schraeg_knoten, schraeg_q),
        )
    if frei:
        raise ValueError(
            f"Keine Lagerung sperrt die Druckrichtung {' und '.join(frei)}. Das Bauteil könnte in "
            "dieser Richtung wegrutschen, und das Gleichungssystem wäre nicht lösbar. Sperre die "
            "Richtung in einem Lager."
        )

    # --- Lasten ----------------------------------------------------------- #
    je_lastfall: dict[int, np.ndarray] = {}
    lastknoten_je_kraft: dict[str, np.ndarray] = {}
    kraftrichtungen: dict[str, dict[int, np.ndarray]] = {}
    for angabe in wirkende_kraefte(konfiguration):
        # Eine Kraft auf mehrere Auswahlen gilt fuer deren Vereinigung: Jeder Knoten zaehlt einmal
        # und traegt gleich viel (statisch nach Flaeche), Kraft und Moment der Gesamtheit stimmen.
        auswahlen = [
            _flaechenauswahl(a, auswahlname(angabe.name, i), system, "Die Kraft")
            for i, a in enumerate(auswahlen_von(angabe))
        ]
        knoten = np.unique(
            np.concatenate(
                [
                    _knoten_einer_auswahl(a, a.name, gitter, zonen, "Die Kraft", warnungen)
                    for a in auswahlen
                ]
            )
        )
        koordinaten = gitter.knotenkoordinaten()[knoten]

        achse = getattr(auswahlen[0], "achse", None) if len(auswahlen) == 1 else None
        try:
            if angabe.druck_MPa is not None:
                kraft_druck = _druckkraft(geometrie.netz, system, auswahlen, gitter.h_mm, angabe)
            else:
                kraft_druck = system.richtung_hin(angabe.kraft_N)
            moment = wirkendes_moment(
                system.richtung_hin(angabe.moment_Nmm), angabe.torsion_Nmm, achse
            )
            kraefte = knotenkraefte(
                koordinaten,
                kraft_N=kraft_druck,
                moment_Nmm=moment,
                verteilung=angabe.verteilung,
                achse=achse,
                angriffspunkt=(
                    None
                    if angabe.angriffspunkt_mm is None
                    else system.punkt_hin(angabe.angriffspunkt_mm)
                ),
            )
        except ValueError as fehler:
            raise ValueError(f"Kraft '{angabe.name}': {fehler}") from fehler

        lastknoten_je_kraft[angabe.name] = knoten
        betrag = float(np.linalg.norm(kraft_druck))
        if betrag > 0.0:
            kraftrichtungen.setdefault(angabe.name, {})[angabe.lastfall] = kraft_druck / betrag

        kraefte, hinweis = _ohne_lagerlast(
            knoten, kraefte, gesperrte_dofs, angabe.name, mit_moment=bool(np.any(moment))
        )
        if hinweis:
            warnungen.append(hinweis)
        kraefte, hinweis = _ohne_bolzenlast(
            knoten, kraefte, (schraeg_knoten, schraeg_q), angabe.name
        )
        if hinweis:
            warnungen.append(hinweis)

        vorhanden = je_lastfall.get(angabe.lastfall)
        je_lastfall[angabe.lastfall] = in_kraftvektor(gitter.ndof, knoten, kraefte, vorhanden)

    # Volumenlasten (Schwerkraft, Fliehkraft) treffen jeden Knoten und sind keine Lasteinleitung:
    # Die Angriffsknoten (Lasteinleitungszone, Lastschutz) kommen nur aus den Lasten an Auswahlen.
    einleitung = {nummer: vektor.copy() for nummer, vektor in je_lastfall.items()}
    volumenlasten: dict[int, Any] = {}

    def _volumenlast_dazu(nummern: tuple[int, ...], je_element: np.ndarray) -> None:
        """Legt die Elementlast (bei Dichte eins) auf die Lastfälle; Lager tragen sie selbst."""
        v = volumenlast_matrix(gitter.elementknoten(), gitter.ndof, je_element)
        v = ohne_zeilen(v, gesperrte_dofs)  # was dort angreift, trägt das Lager
        if schraeg_knoten.size:  # ebenso der Bolzen in seinen gesperrten Richtungen
            from voxwerk.fem.schraeg import projektor  # noqa: PLC0415

            v = (projektor(gitter.ndof, (schraeg_knoten, schraeg_q)) @ v).tocsr()
        for nummer in nummern:
            volumenlasten[nummer] = v if nummer not in volumenlasten else volumenlasten[nummer] + v
            je_lastfall[nummer] = je_lastfall[nummer] + v @ np.ones(gitter.nel)

    # Schwerkraft und Beschleunigungen wirken auf das Bauteil; gleiche Summe, gleiche Matrix.
    gleiche: dict[tuple, list[int]] = {}
    for nummer, (richtung, groesse) in beschleunigungen_je_lastfall(konfiguration).items():
        gleiche.setdefault((*np.asarray(richtung).tolist(), groesse), []).append(nummer)
    for (rx, ry, rz, groesse), nummern in gleiche.items():
        _volumenlast_dazu(
            tuple(nummern),
            schwerkraft_elementlasten(
                gitter.elementknoten(),
                zonen.materiell,
                gitter.elementvolumen_mm3,
                konfiguration.material.dichte_t_mm3,
                system.richtung_hin(np.array([rx, ry, rz])),
                groesse,
            ),
        )

    fl = konfiguration.fliehkraft
    if fl is not None:
        _volumenlast_dazu(
            fliehkraftfaelle(konfiguration),
            fliehkraft_elementlasten(
                gitter.knotenkoordinaten(),
                gitter.elementknoten(),
                zonen.materiell,
                gitter.elementvolumen_mm3,
                konfiguration.material.dichte_t_mm3,
                system.punkt_hin(fl.achse_punkt_mm),
                system.richtung_hin(fl.achse_richtung),
                fl.drehzahl_U_min,
            ),
        )

    ursprung = {neu: alt for alt, neu in gegenlastfaelle(konfiguration).items()}
    je_stellung = {s.nummer: s for s in stellungen(konfiguration)}
    lastfaelle = tuple(
        Lastfall(
            nummer=nummer,
            kraft_N=je_lastfall[nummer],
            einleitung_N=einleitung[nummer] if nummer in volumenlasten else None,
            volumenlast=volumenlasten.get(nummer),
            gegen_zu=ursprung.get(nummer),
            stellung_zu=je_stellung[nummer].ursprung if nummer in je_stellung else None,
            bezeichnung=je_stellung[nummer].name if nummer in je_stellung else "",
        )
        for nummer in sorted(je_lastfall)
    )

    # --- Lasteinleitung bleibt Material (25.11.2026) ------------------------ #
    # Eine Last braucht Material, an dem sie angreift. Am Wandwinkel2 lagen 22 Lastknoten hinter
    # dem Rand der angeklickten Flaeche und ausserhalb des geschuetzten Bereichs; der Optimierer
    # entfernte dort das Material, und die Nachgiebigkeit stieg auf das 640-Fache.
    lastknoten = [fall.angriffsknoten for fall in lastfaelle]
    lastknoten = [k for k in lastknoten if k.size]
    if lastknoten:
        zonen, _ = schuetze_lasteinleitung(gitter, zonen, np.unique(np.concatenate(lastknoten)))

    # --- Ziel -------------------------------------------------------------- #
    entwurfsraum_masse = konfiguration.material.masse_t(zonen.n_aktiv * gitter.elementvolumen_mm3)
    try:
        ziel = konfiguration.ziel.zu_zielvorgabe(entwurfsraum_masse)
    except ValueError as fehler:
        raise ValueError(
            f"Die Zielvorgabe passt nicht zum Entwurfsraum: {fehler} Der Entwurfsraum wiegt "
            f"gefüllt {entwurfsraum_masse * 1e6:.3g} g ({zonen.n_aktiv} aktive Elemente)."
        ) from fehler

    aufgabe = Aufgabe(
        gitter=gitter,
        material=konfiguration.material,
        zonen=zonen,
        gesperrte_dofs=gesperrte_dofs,
        schraeg_knoten=schraeg_knoten,
        schraeg_projektoren=schraeg_q,
        schraeg_radial=schraeg_radial,
        lastfaelle=lastfaelle,
        drucker=konfiguration.drucker,
        ziel=ziel,
        # Der Gegenlastfall trifft dieselben Knoten und meldete dasselbe noch einmal.
        warnungen=tuple(dict.fromkeys(warnungen)),
        feder_dofs=feder_dofs,
        feder_N_mm=feder_k,
        symmetrie=symmetrie,
        drehsymmetrie=drehsymmetrie,
        kraftgrenzen=_kraftgrenzen_aus(
            konfiguration, system, gitter, lastknoten_je_kraft, kraftrichtungen, sorted(je_lastfall)
        ),
        frequenzbereiche=konfiguration.frequenzbereiche,
        punktmassen=_punktmassen_aus(konfiguration, system, lastknoten_je_kraft),
    )
    return Aufbau(
        aufgabe=aufgabe,
        geometrie=geometrie,
        system=system,
        voxelisierung=voxel,
        bettflaeche=flaeche,
        warnungen=aufgabe.warnungen,
    )
