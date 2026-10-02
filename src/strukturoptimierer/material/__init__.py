"""Konstitutivmatrix und Versagensindex.

Eine Quelle fuer Optimierung und Nachweis (Konzept, Abschnitt "Architektur").
"""

from strukturoptimierer.material.orthotrop import (
    OrthotropeKennwerte,
    engineering_constants,
    modul_in_richtung,
    nachgiebigkeit,
    steifigkeit,
)

__all__ = [
    "OrthotropeKennwerte",
    "engineering_constants",
    "modul_in_richtung",
    "nachgiebigkeit",
    "steifigkeit",
]
