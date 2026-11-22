# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Drehung ins Druckkoordinatensystem.

Konzept, "Annahmen": "Druckkoordinatensystem: Modell, Lasten und Lager werden
einmal so gedreht, dass z die Druckrichtung ist. Materialmatrix, Filter und
Ergebnisse liegen in diesem System, zurueckgedreht wird erst beim Export."

Konzept, "Voxelisierung und Auswahlobjekte": "Drehen: Die Normale der gewaehlten
Bettflaeche wird auf +z gedreht, die Bettebene liegt bei z = 0."

Die Normale der Bettflaeche zeigt **ins Bauteil** (so steht es als Kommentar in
der Konfigurationsdatei). Zeigt sie nach aussen, stuende das Bauteil nach der
Drehung unter dem Bett -- das Konzept fuehrt diesen Fall unter "Typische Fehler"
auf ("Das Bauteil steht auf dem Kopf"). `pruefe_bettflaeche` faengt ihn ab.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

# Unterhalb dieses Betrags gilt eine Normale als Nullvektor.
_MINDESTLAENGE = 1e-12


def _normiere(richtung) -> np.ndarray:
    """Normiert einen Richtungsvektor und prueft ihn."""
    vektor = np.asarray(richtung, dtype=np.float64).ravel()
    if vektor.size != 3:
        raise ValueError(f"Eine Richtung braucht drei Werte, angegeben sind {vektor.size}.")
    if not np.all(np.isfinite(vektor)):
        raise ValueError(f"Die Richtung enthält Werte, die keine Zahlen sind: {vektor}.")
    laenge = float(np.linalg.norm(vektor))
    if laenge < _MINDESTLAENGE:
        raise ValueError(
            f"Die Normale der Bettfläche darf nicht der Nullvektor sein, angegeben ist {vektor}."
        )
    return vektor / laenge


def drehmatrix_auf_z(normale) -> np.ndarray:
    """Kleinste Drehung, die `normale` auf +z bringt.

    Eine Drehung, die eine Richtung auf eine andere abbildet, ist nur bis auf
    eine Drehung um die Zielachse festgelegt. Genommen wird die kleinste
    (Rodrigues um die gemeinsame Senkrechte). Das ist eindeutig und damit
    reproduzierbar -- das Konzept verlangt deterministische Laeufe.
    """
    n = _normiere(normale)
    z = np.array([0.0, 0.0, 1.0])

    achse = np.cross(n, z)
    sinus = float(np.linalg.norm(achse))
    kosinus = float(np.dot(n, z))

    if sinus < 1e-12:
        if kosinus > 0.0:
            return np.eye(3)
        # Normale zeigt genau nach -z: Drehung um 180 Grad, Achse frei waehlbar.
        # Die x-Achse ist die naheliegende und haelt das Ergebnis eindeutig.
        return np.diag([1.0, -1.0, -1.0])

    k = achse / sinus
    kreuz = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    return np.eye(3) + sinus * kreuz + (1.0 - kosinus) * (kreuz @ kreuz)


@dataclass(frozen=True)
class Druckkoordinatensystem:
    """Abbildung vom CAD-System ins Druckkoordinatensystem und zurueck.

    Im Druckkoordinatensystem gilt: z ist die Druckrichtung, die Bettebene
    liegt bei z = 0, das Bauteil liegt bei z >= 0.
    """

    drehmatrix: np.ndarray
    """Dreht eine Richtung aus dem CAD-System ins Druckkoordinatensystem."""

    bettpunkt_cad_mm: np.ndarray
    """Ein Punkt der Bettebene, noch im CAD-System."""

    name: str = ""
    """Name der Bettfläche aus der Konfigurationsdatei."""

    def __post_init__(self) -> None:
        r = np.asarray(self.drehmatrix, dtype=np.float64)
        if r.shape != (3, 3):
            raise ValueError(f"Die Drehmatrix muss 3x3 sein, angegeben ist {r.shape}.")
        if not np.allclose(r @ r.T, np.eye(3), atol=1e-10):
            raise ValueError("Die Drehmatrix ist nicht orthogonal.")
        if not math.isclose(float(np.linalg.det(r)), 1.0, abs_tol=1e-10):
            raise ValueError(
                "Die Drehmatrix hat nicht die Determinante 1; sie wäre eine Spiegelung "
                "und würde das Bauteil verkehrt herum legen."
            )
        object.__setattr__(self, "drehmatrix", r)
        object.__setattr__(
            self, "bettpunkt_cad_mm", np.asarray(self.bettpunkt_cad_mm, dtype=np.float64).ravel()
        )

    @classmethod
    def aus_bettflaeche(cls, punkt_mm, normale, name: str = "") -> Druckkoordinatensystem:
        """Baut das System aus einer Bettflaeche (Punkt und ins Bauteil zeigende Normale)."""
        return cls(drehmatrix_auf_z(normale), np.asarray(punkt_mm, dtype=np.float64), name)

    @property
    def druckrichtung_cad(self) -> np.ndarray:
        """Die Druckrichtung, ausgedrueckt im CAD-System."""
        return self.drehmatrix.T @ np.array([0.0, 0.0, 1.0])

    def _hoehe_des_betts(self) -> float:
        """z-Lage der Bettebene nach der Drehung, vor dem Verschieben."""
        return float((self.drehmatrix @ self.bettpunkt_cad_mm)[2])

    def richtung_hin(self, richtung) -> np.ndarray:
        """Dreht eine Richtung ins Druckkoordinatensystem (ohne Verschiebung)."""
        v = np.atleast_2d(np.asarray(richtung, dtype=np.float64))
        gedreht = v @ self.drehmatrix.T
        return gedreht[0] if np.ndim(richtung) == 1 else gedreht

    def richtung_zurueck(self, richtung) -> np.ndarray:
        """Dreht eine Richtung zurueck ins CAD-System."""
        v = np.atleast_2d(np.asarray(richtung, dtype=np.float64))
        gedreht = v @ self.drehmatrix
        return gedreht[0] if np.ndim(richtung) == 1 else gedreht

    def punkt_hin(self, punkt) -> np.ndarray:
        """Bringt einen Punkt ins Druckkoordinatensystem; die Bettebene liegt bei z = 0."""
        p = np.atleast_2d(np.asarray(punkt, dtype=np.float64))
        gedreht = p @ self.drehmatrix.T
        gedreht = gedreht - np.array([0.0, 0.0, self._hoehe_des_betts()])
        return gedreht[0] if np.ndim(punkt) == 1 else gedreht

    def punkt_zurueck(self, punkt) -> np.ndarray:
        """Bringt einen Punkt zurueck ins CAD-System."""
        p = np.atleast_2d(np.asarray(punkt, dtype=np.float64)).copy()
        p[:, 2] += self._hoehe_des_betts()
        gedreht = p @ self.drehmatrix
        return gedreht[0] if np.ndim(punkt) == 1 else gedreht

    def netz_hin(self, netz):
        """Gibt eine gedrehte Kopie eines trimesh-Netzes zurueck."""
        # Erst drehen, dann in z verschieben, damit die Bettebene auf z = 0 liegt.
        verwandlung = np.eye(4)
        verwandlung[:3, :3] = self.drehmatrix
        verwandlung[2, 3] = -self._hoehe_des_betts()

        kopie = netz.copy()
        kopie.apply_transform(verwandlung)
        return kopie


def pruefe_bettflaeche(
    netz,
    punkt_mm,
    normale,
    voxelgroesse_mm: float,
    name: str = "",
) -> Druckkoordinatensystem:
    """Prueft eine Bettflaeche und baut daraus das Druckkoordinatensystem.

    Konzept, Pruefregeln beim Einlesen: "jede Bettflaeche hat eine Normale
    ungleich Null (wird normiert), beruehrt den Entwurfsraum, und der ganze
    Entwurfsraum liegt auf der Seite der Normale (Toleranz eine halbe
    Voxelkante)".

    Args:
        netz: Das Bauteil als trimesh-Netz, im CAD-System.
        punkt_mm: Ein Punkt der Bettebene im CAD-System.
        normale: Die Normale der Bettflaeche, **ins Bauteil zeigend**.
        voxelgroesse_mm: Fuer die Toleranz von einer halben Voxelkante.
        name: Name der Bettflaeche, erscheint in Fehlermeldungen.

    Raises:
        ValueError: wenn die Normale null ist, das Bauteil nicht auf der Seite
            der Normale liegt (Normale zeigt nach aussen) oder die Ebene den
            Entwurfsraum nicht beruehrt.
    """
    if not math.isfinite(voxelgroesse_mm) or voxelgroesse_mm <= 0.0:
        raise ValueError(f"Die Voxelgröße muss positiv sein, angegeben ist {voxelgroesse_mm}.")
    bezeichnung = f"Bettfläche '{name}'" if name else "Die Bettfläche"

    system = Druckkoordinatensystem.aus_bettflaeche(punkt_mm, normale, name)
    hoehen = system.punkt_hin(np.asarray(netz.vertices, dtype=np.float64))[:, 2]
    toleranz = 0.5 * voxelgroesse_mm

    if float(hoehen.min()) < -toleranz:
        tiefe = -float(hoehen.min())
        raise ValueError(
            f"{bezeichnung}: Das Bauteil ragt {tiefe:.4g} mm unter die Bettebene "
            f"(erlaubt ist eine halbe Voxelkante, also {toleranz:.4g} mm). Die häufigste "
            "Ursache ist eine Normale, die nach außen statt ins Bauteil zeigt -- dann "
            "steht das Bauteil nach der Drehung auf dem Kopf."
        )
    if float(hoehen.min()) > toleranz:
        abstand = float(hoehen.min())
        raise ValueError(
            f"{bezeichnung}: Das Bauteil schwebt {abstand:.4g} mm über der Bettebene "
            f"(erlaubt ist eine halbe Voxelkante, also {toleranz:.4g} mm). Die Bettfläche "
            "muss den Entwurfsraum berühren."
        )
    return system
