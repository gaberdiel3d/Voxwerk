"""Das geglaettete Netz gegen das Voxelmodell nachrechnen.

Konzept, M3, Abnahme: "Netz wasserdicht, Steifigkeit des geglaetteten Netzes
gegenueber dem Voxelmodell berichtet, Auswertevorschrift fuer
Spitzenspannungen festgelegt."

Warum dieser Vergleich der Kern von M3 ist: Die Optimierung rechnet auf
Hexaedern eines Voxelgitters, das fertige Bauteil ist aber ein geglaettetes
Netz mit wieder eingesetzten Bohrungen. Zwischen beiden liegen die
Treppenstufen der Voxelisierung, die Kantenfase von Marching Cubes und die
Glaettung. Ob das Ergebnis noch das Bauteil ist, das die Optimierung
gerechnet hat, zeigt erst die Nachrechnung.

**Lager und Last werden geometrisch beschrieben**, als Ebenen, nicht ueber
Knotennummern. Nur so sitzen sie auf beiden Netzen an derselben Stelle. Und
die Last ist auf beiden Seiten eine echte Flaechenlast: Gleich grosse
Knotenkraefte waeren weder beim Hexaeder noch beim quadratischen Tetraeder
eine gleichmaessige Last, und der Fehler faellt bei beiden verschieden aus --
der Vergleich maesse dann die Lasteinleitung statt der Steifigkeit.

**Vorgegeben wird die Gesamtkraft, nicht die Flaechenspannung.** Das ist beim
ersten Anlauf schiefgegangen: Das geglaettete Netz hat durch die Kantenfase
von Marching Cubes eine kleinere Lastflaeche als das Voxelmodell -- beim
Quader 5 x 5 statt 6 x 6 mm. Bei vorgegebener Spannung traegt es dadurch nur
250 statt 360 N, und die Nachgiebigkeit faellt auf die Haelfte. Verglichen
wuerden dann zwei verschiedene Lastfaelle. Jede Seite rechnet deshalb die
Spannung aus der Gesamtkraft und ihrer **eigenen** Lastflaeche.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from strukturoptimierer.core.problem import Gitter
from strukturoptimierer.fem.lasten import flaechenlast_auf_ebene
from strukturoptimierer.fem.operator import FEOperator, simp_skalierung
from strukturoptimierer.validation.tetraeder_fe import (
    baue_basis,
    doflagen,
    flaechenlast,
    freiheitsgrade_in,
    loese_tetraeder,
)


@dataclass(frozen=True)
class Nachweisfall:
    """Lager und Last als Ebenen, damit sie auf jedem Netz gleich sitzen.

    Das ist die Vergleichsvorrichtung fuer den Nachweis, nicht der allgemeine
    Lastweg der Engine -- der laeuft ueber die Auswahlobjekte aus
    `geometry_in`. Hier geht es darum, zwei Netze unter **derselben**
    Beanspruchung zu vergleichen, und dafuer sind Ebenen genau und einfach.
    """

    lager_achse: int
    lager_ebene_mm: float
    last_achse: int
    last_ebene_mm: float
    kraft_N: tuple[float, float, float]
    name: str = "Nachweis"

    def __post_init__(self) -> None:
        for name, achse in (("Lagerachse", self.lager_achse), ("Lastachse", self.last_achse)):
            if achse not in (0, 1, 2):
                raise ValueError(f"Die {name} muss 0, 1 oder 2 sein, angegeben ist {achse}.")
        kraft = np.asarray(self.kraft_N, dtype=np.float64)
        if kraft.shape != (3,) or not np.all(np.isfinite(kraft)):
            raise ValueError(f"Die Kraft braucht drei Zahlen, angegeben ist {self.kraft_N}.")
        if not np.any(kraft):
            raise ValueError("Die Kraft ist null -- dann gibt es nichts nachzurechnen.")


@dataclass(frozen=True)
class Steifigkeitsvergleich:
    """Was die Nachrechnung ueber Voxelmodell und fertiges Netz sagt."""

    nachgiebigkeit_voxel: float
    nachgiebigkeit_netz: float
    ndof_voxel: int
    ndof_netz: int
    anzahl_tetraeder: int
    volumen_voxel_mm3: float
    volumen_netz_mm3: float

    @property
    def abweichung(self) -> float:
        """Relative Abweichung der Nachgiebigkeit, Netz gegen Voxelmodell.

        Positiv heisst: Das fertige Netz ist **weicher** als das, was die
        Optimierung gerechnet hat.
        """
        return self.nachgiebigkeit_netz / self.nachgiebigkeit_voxel - 1.0

    @property
    def volumenabweichung(self) -> float:
        """Relative Abweichung des Volumens, Netz gegen Voxelmodell."""
        return self.volumen_netz_mm3 / self.volumen_voxel_mm3 - 1.0

    def als_text(self) -> str:
        """Eine Zeile fuer den Bericht."""
        return (
            f"Nachgiebigkeit Voxelmodell {self.nachgiebigkeit_voxel:.6g} N*mm, "
            f"fertiges Netz {self.nachgiebigkeit_netz:.6g} N*mm "
            f"({self.abweichung:+.2%}); Volumen {self.volumenabweichung:+.2%}; "
            f"{self.ndof_voxel} gegen {self.ndof_netz} Freiheitsgrade, "
            f"{self.anzahl_tetraeder} Tetraeder"
        )


def _auf_gesamtkraft(roh: np.ndarray, kraft_N) -> np.ndarray:
    """Skaliert eine Last mit Einheitsspannung auf die gewuenschte Gesamtkraft.

    Die Summe der Knotenkraefte je Richtung ist bei Einheitsspannung gerade
    die belastete Flaeche. Daraus folgt die Spannung, ohne dass die Flaeche
    getrennt ausgerechnet werden muesste -- und ohne Annahme darueber, wie
    gross sie ist.
    """
    kraft = np.asarray(kraft_N, dtype=np.float64)
    skaliert = np.zeros_like(roh)
    for richtung in range(3):
        flaeche = float(roh[richtung::3].sum())
        if abs(flaeche) < 1e-12:
            raise ValueError(
                "Die Lastflaeche hat keinen Inhalt. Liegt die angegebene Ebene wirklich "
                "auf dem Bauteil?"
            )
        skaliert[richtung::3] = roh[richtung::3] * (kraft[richtung] / flaeche)
    return skaliert


def nachgiebigkeit_voxelmodell(
    dichte: np.ndarray,
    gitter: Gitter,
    c_matrix: np.ndarray,
    fall: Nachweisfall,
    e_min: float = 1e-9,
    strafexponent: float = 1.0,
    verfahren: str = "automatisch",
) -> tuple[float, int, float]:
    """Nachgiebigkeit des Voxelmodells unter dem Nachweisfall.

    Der Strafexponent ist hier **1**: Nachgerechnet wird das Bauteil, wie es
    dasteht, nicht die Zwischenstufe der Optimierung. Graues Material gaebe es
    im fertigen Bauteil ohnehin nicht mehr -- **und die Funktion verlaesst sich
    nicht mehr darauf**, sondern binarisiert selbst bei 0,5. Vorher bildete sie
    Lastflaeche und Volumen binaer, die Steifigkeit aber aus dem vollen Feld;
    mit einem grauen Feld verglich der Nachweis damit zwei verschiedene
    Geometrien.

    Returns:
        Nachgiebigkeit, Zahl der Freiheitsgrade und Materialvolumen.
    """
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    if rho.shape != (gitter.nel,):
        raise ValueError(
            f"Das Dichtefeld muss die Form ({gitter.nel},) haben, angegeben ist {rho.shape}."
        )
    materiell = rho > 0.5

    knoten = gitter.knotenkoordinaten()
    tol = 1e-9 * max(gitter.h_mm, 1.0)
    gelagert = np.abs(knoten[:, fall.lager_achse] - fall.lager_ebene_mm) < tol
    if not np.any(gelagert):
        raise ValueError(
            f"Auf der Lagerebene {fall.lager_achse} = {fall.lager_ebene_mm} liegt kein Knoten."
        )
    operator = FEOperator(gitter, c_matrix, gitter.freiheitsgrade(np.flatnonzero(gelagert)))

    roh = flaechenlast_auf_ebene(
        gitter, materiell, fall.last_achse, fall.last_ebene_mm, (1.0, 1.0, 1.0)
    )
    kraft = _auf_gesamtkraft(roh, fall.kraft_N)
    # **Beide Seiten aus derselben Geometrie.** Lastflaeche und Volumen folgen
    # schon aus `materiell`; die Steifigkeit muss es auch, sonst vergleicht der
    # Nachweis ein graues Voxelmodell gegen ein binaeres Netz. Bei binaerer
    # Eingabe -- so laufen alle Messungen -- aendert das nichts; mit einem
    # grauen Feld sind es bis zu 2,0 Prozent Unterschied bei exakt gleichem
    # Volumen. Hinweis aus einer Durchsicht von aussen, nachgemessen.
    skalierung = simp_skalierung(
        materiell.astype(np.float64), e_min=e_min, strafexponent=strafexponent
    )
    u = operator.loese(skalierung, kraft, verfahren=verfahren)
    volumen = float(np.count_nonzero(materiell)) * gitter.elementvolumen_mm3
    return float(kraft @ u), int(gitter.ndof), volumen


def nachgiebigkeit_netzmodell(
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    c_matrix: np.ndarray,
    fall: Nachweisfall,
    ordnung: int = 2,
) -> tuple[float, int, int]:
    """Nachgiebigkeit des Tetraedernetzes unter demselben Nachweisfall.

    Returns:
        Nachgiebigkeit, Zahl der Freiheitsgrade und Zahl der Tetraeder.
    """
    basis = baue_basis(knoten, tetraeder, ordnung=ordnung)
    punkte = doflagen(basis)
    abmessung = float(np.ptp(punkte, axis=0).max())
    tol = 1e-6 * max(abmessung, 1.0)

    gelagert = freiheitsgrade_in(
        basis, np.abs(punkte[:, fall.lager_achse] - fall.lager_ebene_mm) < tol, (0, 1, 2)
    )
    if gelagert.size == 0:
        raise ValueError(
            f"Auf der Lagerebene {fall.lager_achse} = {fall.lager_ebene_mm} liegt kein "
            "Freiheitsgrad des Tetraedernetzes. Haeufigste Ursache: Das Netz ist geglaettet, "
            "und die Glaettung hat die ebene Stirnflaeche abgerundet -- dann liegt dort "
            "nichts mehr genau auf der Ebene. Das Konzept sieht dafuer den Boolean mit dem "
            "CAD-Koerper vor (`postprocess.setze_cad_wieder_ein`), der die ebenen Flaechen "
            "zurueckholt. Er gehoert vor den Nachweis."
        )
    roh = flaechenlast(
        basis,
        lambda x, a=fall.last_achse, e=fall.last_ebene_mm, t=tol: np.abs(x[a] - e) < t,
        (1.0, 1.0, 1.0),
    )
    kraft = _auf_gesamtkraft(roh, fall.kraft_N)
    ergebnis = loese_tetraeder(basis, c_matrix, gelagert, kraft)
    return ergebnis.nachgiebigkeit, ergebnis.ndof, ergebnis.anzahl_tetraeder


def vergleiche_steifigkeit(
    dichte: np.ndarray,
    gitter: Gitter,
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    c_matrix: np.ndarray,
    fall: Nachweisfall,
    ordnung: int = 2,
) -> Steifigkeitsvergleich:
    """Rechnet beide Modelle unter demselben Fall und stellt sie gegenueber.

    Das ist die Abnahme von M3: "Steifigkeit des geglaetteten Netzes
    gegenueber dem Voxelmodell berichtet."
    """
    from strukturoptimierer.validation.gmsh import tetraedervolumen

    c_voxel, ndof_voxel, volumen_voxel = nachgiebigkeit_voxelmodell(dichte, gitter, c_matrix, fall)
    c_netz, ndof_netz, anzahl = nachgiebigkeit_netzmodell(
        knoten, tetraeder, c_matrix, fall, ordnung=ordnung
    )
    if not math.isfinite(c_voxel) or c_voxel <= 0.0:
        raise ValueError(
            f"Das Voxelmodell liefert keine brauchbare Nachgiebigkeit ({c_voxel}). "
            "Pruefe Lagerung und Last."
        )
    return Steifigkeitsvergleich(
        nachgiebigkeit_voxel=c_voxel,
        nachgiebigkeit_netz=c_netz,
        ndof_voxel=ndof_voxel,
        ndof_netz=ndof_netz,
        anzahl_tetraeder=anzahl,
        volumen_voxel_mm3=volumen_voxel,
        volumen_netz_mm3=float(tetraedervolumen(knoten, tetraeder).sum()),
    )
