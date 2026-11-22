# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Orthotropes Materialmodell: transversal isotrop um die Druckrichtung z.

Eine Quelle fuer Optimierung und Nachweis (Konzept, Abschnitt "Architektur").
Alle Groessen in internen Einheiten: Spannungen und Moduln in MPa.

Konventionen (Konzept, "Konventionen (verbindlich)"):
- Druckkoordinatensystem, z = Druckrichtung. Die Schichtebene ist xy.
- Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy), Schub als Ingenieurs-Scherung.
- nu13 ist die Kontraktion in z bei Zug in x, also S[2, 0] = -nu13 / E1.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class OrthotropeKennwerte:
    """Kennwerte eines transversal isotropen Werkstoffs um die Druckrichtung z.

    Eingaben sind die fuenf unabhaengigen Werte aus dem Materialprofil. E2, G12,
    G23, nu23 und nu31 folgen daraus und stehen als Eigenschaften bereit; sie
    werden nirgends getrennt eingegeben, damit sie nicht widerspruechlich sein
    koennen.
    """

    E1_MPa: float
    """Modul in der Schichtebene. Es gilt E2 = E1."""

    E3_MPa: float
    """Modul quer zu den Schichten, also in Druckrichtung."""

    nu12: float
    """Querkontraktion innerhalb der Schichtebene."""

    nu13: float
    """Kontraktion in z bei Zug in x."""

    G13_MPa: float
    """Schubmodul zwischen den Schichten. Es gilt G23 = G13."""

    def __post_init__(self) -> None:
        for name, wert in (
            ("E1_MPa", self.E1_MPa),
            ("E3_MPa", self.E3_MPa),
            ("G13_MPa", self.G13_MPa),
        ):
            if not math.isfinite(wert) or wert <= 0.0:
                raise ValueError(
                    f"Materialkennwert {name} muss eine positive Zahl sein, angegeben ist {wert}."
                )
        for name, wert in (("nu12", self.nu12), ("nu13", self.nu13)):
            if not math.isfinite(wert):
                raise ValueError(f"Materialkennwert {name} ist keine Zahl, angegeben ist {wert}.")
        # In der Schichtebene gilt Isotropie, dort ist -1 < nu12 < 0.5 zwingend.
        # Fuer nu13 gibt es keine solche feste Grenze; dort entscheidet allein die
        # positive Definitheit der Nachgiebigkeitsmatrix (siehe nachgiebigkeit()).
        if not (-1.0 < self.nu12 < 0.5):
            raise ValueError(
                "Materialkennwert nu12 muss zwischen -1 und 0,5 liegen (Isotropie in der "
                f"Schichtebene), angegeben ist {self.nu12}."
            )

    @property
    def E2_MPa(self) -> float:
        """Zweiter Modul in der Schichtebene; gleich E1."""
        return self.E1_MPa

    @property
    def nu23(self) -> float:
        """Kontraktion in z bei Zug in y; gleich nu13."""
        return self.nu13

    @property
    def nu21(self) -> float:
        """Folgt aus E1 = E2 und der Symmetrie der Nachgiebigkeitsmatrix."""
        return self.nu12

    @property
    def nu31(self) -> float:
        """Kontraktion in x bei Zug in z; folgt aus der Symmetrie: nu31 = nu13 * E3 / E1."""
        return self.nu13 * self.E3_MPa / self.E1_MPa

    @property
    def nu32(self) -> float:
        """Kontraktion in y bei Zug in z; gleich nu31."""
        return self.nu31

    @property
    def G12_MPa(self) -> float:
        """Schubmodul in der Schichtebene; folgt aus der dortigen Isotropie."""
        return self.E1_MPa / (2.0 * (1.0 + self.nu12))

    @property
    def G23_MPa(self) -> float:
        """Schubmodul zwischen den Schichten in der yz-Ebene; gleich G13."""
        return self.G13_MPa


def nachgiebigkeit(kennwerte: OrthotropeKennwerte) -> np.ndarray:
    """Nachgiebigkeitsmatrix S (6x6) in Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy).

    Es gilt eps = S sigma mit Ingenieurs-Scherung (gamma = 2 eps).

    Raises:
        ValueError: wenn S nicht positiv definit ist. Die Meldung nennt die
            beteiligten Kennwerte, damit erkennbar ist, welcher Wert nicht passt.
    """
    e1 = kennwerte.E1_MPa
    e2 = kennwerte.E2_MPa
    e3 = kennwerte.E3_MPa

    s = np.zeros((6, 6), dtype=np.float64)
    # Normalanteil. S[j, i] = -nu_ij / E_i: Dehnung in j aus Spannung in i.
    s[0, 0] = 1.0 / e1
    s[1, 1] = 1.0 / e2
    s[2, 2] = 1.0 / e3
    s[1, 0] = s[0, 1] = -kennwerte.nu12 / e1
    s[2, 0] = s[0, 2] = -kennwerte.nu13 / e1
    s[2, 1] = s[1, 2] = -kennwerte.nu23 / e2
    # Schubanteil, Ingenieurs-Scherung: gamma_yz = tau_yz / G23 und so fort.
    s[3, 3] = 1.0 / kennwerte.G23_MPa
    s[4, 4] = 1.0 / kennwerte.G13_MPa
    s[5, 5] = 1.0 / kennwerte.G12_MPa

    kleinster = float(np.linalg.eigvalsh(s).min())
    if kleinster <= 0.0:
        raise ValueError(
            "Die Nachgiebigkeitsmatrix ist nicht positiv definit (kleinster Eigenwert "
            f"{kleinster:.3e}). Beteiligte Kennwerte: E1 = {e1} MPa, E3 = {e3} MPa, "
            f"nu12 = {kennwerte.nu12}, nu13 = {kennwerte.nu13}, "
            f"G13 = {kennwerte.G13_MPa} MPa. Die Querkontraktionszahlen sind zu groß "
            "für das Verhältnis der Moduln."
        )
    return s


def steifigkeit(kennwerte: OrthotropeKennwerte) -> np.ndarray:
    """Konstitutivmatrix C (6x6) in Voigt-Reihenfolge, C = S^-1."""
    return np.linalg.inv(nachgiebigkeit(kennwerte))


def modul_in_richtung(kennwerte: OrthotropeKennwerte, alpha_rad: float) -> float:
    """Elastizitaetsmodul in einer Richtung, die um alpha von der z-Achse abweicht.

    Konzept, "Mathematische Festlegungen":

        1/E(alpha) = sin^4(alpha)/E1
                   + (1/G13 - 2 nu13/E1) sin^2(alpha) cos^2(alpha)
                   + cos^4(alpha)/E3

    alpha = 0 ergibt E3 (Druckrichtung), alpha = 90 Grad ergibt E1 (Schichtebene).
    Der Test `test_modul_stimmt_mit_tensordrehung` rechnet das unabhaengig ueber
    eine Drehung des Tensors vierter Stufe nach.
    """
    s_a = math.sin(alpha_rad) ** 2
    c_a = math.cos(alpha_rad) ** 2
    kehrwert = (
        s_a * s_a / kennwerte.E1_MPa
        + (1.0 / kennwerte.G13_MPa - 2.0 * kennwerte.nu13 / kennwerte.E1_MPa) * s_a * c_a
        + c_a * c_a / kennwerte.E3_MPa
    )
    if kehrwert <= 0.0:
        raise ValueError(
            f"E(alpha) ist bei alpha = {math.degrees(alpha_rad):.1f} Grad nicht positiv. "
            "Die Kennwerte sind nicht widerspruchsfrei."
        )
    return 1.0 / kehrwert


def engineering_constants(kennwerte: OrthotropeKennwerte) -> tuple[float, ...]:
    """Die neun Werte fuer CalculiX `*ELASTIC, TYPE=ENGINEERING CONSTANTS`.

    Reihenfolge nach Konzept und CalculiX-Handbuch:
    E1, E2, E3, nu12, nu13, nu23, G12, G13, G23.
    Die ersten acht stehen in der ersten Zeile, G23 allein in der zweiten.

    Achtung (Konzept): `TYPE=ORTHO` erwartet dagegen Steifigkeitsterme
    (D1111, D1122, ...). Eine Verwechslung wirft keinen Fehler, liefert aber
    falsche Ergebnisse.
    """
    return (
        kennwerte.E1_MPa,
        kennwerte.E2_MPa,
        kennwerte.E3_MPa,
        kennwerte.nu12,
        kennwerte.nu13,
        kennwerte.nu23,
        kennwerte.G12_MPa,
        kennwerte.G13_MPa,
        kennwerte.G23_MPa,
    )
