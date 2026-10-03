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

import numpy as np

from strukturoptimierer.config.lesen import KURZSIMULATION, Bettflaeche, Konfiguration
from strukturoptimierer.core.problem import Aufgabe, Lastfall, Zonen
from strukturoptimierer.fem.lasten import in_kraftvektor, knotenkraefte
from strukturoptimierer.geometry_in.auswahl import Flaechenauswahl, Volumenauswahl
from strukturoptimierer.geometry_in.druckkoordinaten import (
    Druckkoordinatensystem,
    pruefe_bettflaeche,
)
from strukturoptimierer.geometry_in.laden import GeladeneGeometrie, lade_geometrie
from strukturoptimierer.geometry_in.voxel import Voxelisierung, baue_gitter, voxelisiere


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
            f"Die Bettflaeche '{vorgabe}' steht nicht in der Konfiguration. Angegeben sind: "
            f"{namen}."
        )
    if konfiguration.richtung_wahl == KURZSIMULATION:
        namen = ", ".join(f.name for f in konfiguration.bettflaechen)
        raise ValueError(
            "In der Konfiguration steht 'richtung_wahl: kurzsimulation'. Die Kurzrechnung, "
            "die unter den Kandidaten waehlt, gehoert zu M7 und ist noch nicht gebaut. "
            f"Setze 'richtung_wahl' auf einen der Namen ({namen}) oder gib die Flaeche beim "
            "Aufbau mit."
        )
    gewaehlt = konfiguration.gewaehlte_bettflaeche()
    assert gewaehlt is not None
    return gewaehlt


def _flaechenauswahl(angabe, name: str, system: Druckkoordinatensystem, wofuer: str):
    """Baut eine Flaechenauswahl und prueft, dass es auch eine ist."""
    auswahl = angabe.erzeuge(name, system.drehmatrix, _verschiebung(system))
    if not isinstance(auswahl, Flaechenauswahl):
        raise ValueError(
            f"{wofuer} '{name}' verwendet die Auswahlart '{angabe.art}'. Das ist eine "
            "Volumenauswahl; Lager und Kraefte brauchen eine Flaeche (zylinder, ebene oder "
            "markerdatei), weil sie auf Knoten wirken."
        )
    return auswahl


def _volumenauswahl(angabe, name: str, system: Druckkoordinatensystem):
    """Baut eine Volumenauswahl und prueft, dass es auch eine ist."""
    auswahl = angabe.erzeuge(name, system.drehmatrix, _verschiebung(system))
    if not isinstance(auswahl, Volumenauswahl):
        raise ValueError(
            f"Der geschuetzte Bereich '{name}' verwendet die Auswahlart '{angabe.art}'. Das "
            "ist eine Flaechenauswahl; geschuetzte Bereiche brauchen ein Volumen "
            "(hohlzylinder oder quader), weil sie Elemente festlegen."
        )
    return auswahl


def _verschiebung(system: Druckkoordinatensystem) -> np.ndarray:
    """Die Verschiebung, die zur Drehmatrix gehoert: Bettebene auf z = 0."""
    return system.punkt_hin(np.zeros(3))


def baue_aufgabe(
    konfiguration: Konfiguration,
    bettflaeche: str | None = None,
    netzfeinheit_mm: float | None = None,
) -> Aufbau:
    """Baut aus einer gelesenen Konfiguration die fertige, geprueft gueltige Aufgabe.

    Args:
        konfiguration: Das Ergebnis von `lies_konfiguration`.
        bettflaeche: Name der Bettflaeche. Ohne Angabe wird `richtung_wahl`
            aus der Konfiguration genommen; steht dort `kurzsimulation`, bricht
            der Aufbau ab (das ist M7).
        netzfeinheit_mm: Wie fein die STEP-Oberflaeche vernetzt wird. Ohne
            Angabe die halbe Voxelkante -- feiner als das Gitter, damit die
            Voxelisierung nicht an der Facettierung scheitert.

    Raises:
        ValueError: bei jeder Verletzung der Pruefregeln, mit Namen.
    """
    warnungen: list[str] = list(konfiguration.warnungen)
    h = konfiguration.voxelgroesse_mm

    geometrie = lade_geometrie(
        konfiguration.bauraum_datei,
        einheit=konfiguration.bauraum_einheit,
        netzfeinheit_mm=netzfeinheit_mm if netzfeinheit_mm is not None else h / 2.0,
    )

    flaeche = _waehle_bettflaeche(konfiguration, bettflaeche)
    system = pruefe_bettflaeche(geometrie.netz, flaeche.punkt_mm, flaeche.normale, h, flaeche.name)
    gedreht = system.netz_hin(geometrie.netz)

    gitter = baue_gitter(gedreht, h, rand_voxel=1)
    voxel = voxelisiere(gedreht, gitter)
    im_koerper = voxel.im_koerper

    # --- Zonen ---------------------------------------------------------- #
    fest = np.zeros(gitter.nel, dtype=bool)
    for angabe in konfiguration.geschuetzt:
        auswahl = _volumenauswahl(angabe.auswahl, angabe.name, system)
        getroffen = auswahl.elemente(gitter)  # wirft, wenn nichts getroffen wird
        im_material = getroffen & im_koerper
        if not np.any(im_material):
            raise ValueError(
                f"Der geschuetzte Bereich '{angabe.name}' liegt vollstaendig ausserhalb des "
                "Entwurfsraums -- vermutlich in einer Aussparung des CAD-Modells. "
                "Geschuetzte Bereiche muessen den Entwurfsraum ueberlappen."
            )
        verloren = int(np.count_nonzero(getroffen & ~im_koerper))
        if verloren:
            warnungen.append(
                f"Vom geschuetzten Bereich '{angabe.name}' liegen {verloren} von "
                f"{int(np.count_nonzero(getroffen))} Elementen ausserhalb des Entwurfsraums "
                "und bleiben leer."
            )
        fest |= im_material

    zonen = Zonen(aktiv=im_koerper & ~fest, fest=fest, leer=~im_koerper)

    # --- Lager ------------------------------------------------------------ #
    gesperrt: list[np.ndarray] = []
    for angabe in konfiguration.lager:
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, "Das Lager")
        gesperrt.append(auswahl.freiheitsgrade(gitter, zonen.materiell))
    gesperrte_dofs = np.unique(np.concatenate(gesperrt))

    # --- Lasten ----------------------------------------------------------- #
    je_lastfall: dict[int, np.ndarray] = {}
    for angabe in konfiguration.kraefte:
        auswahl = _flaechenauswahl(angabe.auswahl, angabe.name, system, "Die Kraft")
        knoten = auswahl.knoten(gitter, zonen.materiell)
        koordinaten = gitter.knotenkoordinaten()[knoten]

        achse = getattr(auswahl, "achse", None)
        try:
            kraefte = knotenkraefte(
                koordinaten,
                kraft_N=system.richtung_hin(angabe.kraft_N),
                moment_Nmm=system.richtung_hin(angabe.moment_Nmm),
                verteilung=angabe.verteilung,
                achse=achse,
            )
        except ValueError as fehler:
            raise ValueError(f"Kraft '{angabe.name}': {fehler}") from fehler

        vorhanden = je_lastfall.get(angabe.lastfall)
        je_lastfall[angabe.lastfall] = in_kraftvektor(gitter.ndof, knoten, kraefte, vorhanden)

    lastfaelle = tuple(
        Lastfall(nummer=nummer, kraft_N=je_lastfall[nummer]) for nummer in sorted(je_lastfall)
    )

    # --- Ziel -------------------------------------------------------------- #
    entwurfsraum_masse = konfiguration.material.masse_t(zonen.n_aktiv * gitter.elementvolumen_mm3)
    try:
        ziel = konfiguration.ziel.zu_zielvorgabe(entwurfsraum_masse)
    except ValueError as fehler:
        raise ValueError(
            f"Die Zielvorgabe passt nicht zum Entwurfsraum: {fehler} Der Entwurfsraum wiegt "
            f"gefuellt {entwurfsraum_masse * 1e6:.3g} g ({zonen.n_aktiv} aktive Elemente)."
        ) from fehler

    aufgabe = Aufgabe(
        gitter=gitter,
        material=konfiguration.material,
        zonen=zonen,
        gesperrte_dofs=gesperrte_dofs,
        lastfaelle=lastfaelle,
        drucker=konfiguration.drucker,
        ziel=ziel,
        warnungen=tuple(warnungen),
    )
    return Aufbau(
        aufgabe=aufgabe,
        geometrie=geometrie,
        system=system,
        voxelisierung=voxel,
        bettflaeche=flaeche,
        warnungen=aufgabe.warnungen,
    )
