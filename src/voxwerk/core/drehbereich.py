# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine Kraft, die um eine Achse wandern kann (Konzept, „Lasten mit Drehbereich“, 30.12.2026).

Die eingegebene Richtung ist 0 Grad. Gerechnet werden einzelne Stellungen zwischen den beiden
Winkeln, jede als eigener Lastfall.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

ACHSE_AUSWAHL = "auswahl"
DREHACHSEN = (ACHSE_AUSWAHL, "x", "y", "z")
"""Die Achse der Bohrung oder die Senkrechte der Fläche, oder eine CAD-Achse."""

SCHRITT_GRAD = 30.0
"""Größter Abstand zweier Stellungen. Jede Kraft dazwischen ist eine Summe der beiden Nachbarn mit
Anteilen, die zusammen höchstens 1 / cos(15 Grad) = 1,035 ergeben: Verschiebung und Spannung liegen
dort höchstens 3,5 % über der schlimmeren Nachbarstellung (lineare Rechnung)."""

PARALLEL_TOLERANZ = 1e-6


@dataclass(frozen=True)
class Drehbereich:
    """Von wo bis wohin sich die Kraft dreht, in Grad ab ihrer eingegebenen Richtung.

    Positiv dreht rechtsherum um die Achse (Rechte-Hand-Regel).
    """

    von_grad: float
    bis_grad: float
    achse: str = ACHSE_AUSWAHL

    def __post_init__(self) -> None:
        if not (math.isfinite(self.von_grad) and math.isfinite(self.bis_grad)):
            raise ValueError("Die Winkel des Drehbereichs müssen endliche Zahlen sein.")
        if not self.von_grad < self.bis_grad:
            raise ValueError(
                f"Der Drehbereich muss von einem kleineren zu einem größeren Winkel gehen, "
                f"angegeben ist {self.von_grad:g} bis {self.bis_grad:g} Grad."
            )
        if self.bis_grad - self.von_grad > 360.0:
            raise ValueError(
                f"Der Drehbereich darf höchstens eine ganze Umdrehung (360 Grad) umfassen, "
                f"angegeben sind {self.bis_grad - self.von_grad:g} Grad."
            )
        if self.achse not in DREHACHSEN:
            raise ValueError(
                f"Die Drehachse muss eine von {', '.join(DREHACHSEN)} sein, angegeben ist "
                f"{self.achse!r}."
            )

    def stellungen(self) -> tuple[float, ...]:
        """Die gerechneten Winkel, gleichmäßig verteilt, beide Enden dabei.

        Bei einer ganzen Umdrehung fehlt das zweite Ende; es wäre dieselbe Stellung.
        """
        spanne = self.bis_grad - self.von_grad
        schritte = max(1, math.ceil(spanne / SCHRITT_GRAD - 1e-9))
        winkel = tuple(self.von_grad + spanne * i / schritte for i in range(schritte + 1))
        return winkel[:-1] if spanne == 360.0 else winkel


def drehmatrix(achse: np.ndarray, grad: float) -> np.ndarray:
    """Die Drehung um eine Achse durch den Ursprung (Rodrigues)."""
    e = np.asarray(achse, dtype=np.float64)
    e = e / np.linalg.norm(e)
    kreuz = np.array([[0.0, -e[2], e[1]], [e[2], 0.0, -e[0]], [-e[1], e[0], 0.0]])
    w = math.radians(grad)
    return np.eye(3) + math.sin(w) * kreuz + (1.0 - math.cos(w)) * (kreuz @ kreuz)


def achse_und_mitte(werte: Mapping[str, Any]) -> tuple[np.ndarray | None, np.ndarray | None]:
    """Achse und Mitte einer Auswahl aus ihren Werten (CAD); `None`, was sie nicht hat."""
    if "achse" in werte:
        return np.asarray(werte["achse"], float), np.asarray(werte["mittelpunkt_mm"], float)
    if "normale" in werte and "punkt_mm" in werte:
        return np.asarray(werte["normale"], float), np.asarray(werte["punkt_mm"], float)
    if "eckpunkte_mm" in werte and "dreiecke" in werte:
        ecken = np.asarray(werte["eckpunkte_mm"], float)[np.asarray(werte["dreiecke"], int)]
        flaechen = 0.5 * np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
        betrag = np.linalg.norm(flaechen, axis=1)
        summe = flaechen.sum(axis=0)
        mitte = (betrag[:, None] * ecken.mean(axis=1)).sum(axis=0) / betrag.sum()
        eben = np.linalg.norm(summe) > 1e-6 * betrag.sum()
        return (summe if eben else None), mitte
    return None, None


def drehachse(bereich: Drehbereich, auswahlen: tuple[Any, ...], name: str) -> np.ndarray:
    """Die Richtung der Drehachse (CAD).

    Raises:
        ValueError: wenn die Auswahl keine Achse hat.
    """
    if bereich.achse != ACHSE_AUSWAHL:
        return np.eye(3)["xyz".index(bereich.achse)]
    achse = achse_und_mitte(auswahlen[0].werte)[0]
    if achse is None:
        raise ValueError(
            f"Die Kraft '{name}' soll sich um die Achse ihrer Auswahl drehen, die Auswahl hat aber "
            "keine. Wähle X, Y oder Z als Drehachse."
        )
    return achse


def pruefe_drehbereich(kraft: Any) -> None:
    """Ob sich die Kraft (`KraftAngabe`) so drehen lässt.

    Raises:
        ValueError: ohne Kraft, ohne Achse, oder wenn die Drehung nichts ändert.
    """
    if kraft.drehbereich is None:
        return
    f = np.asarray(kraft.kraft_N, dtype=np.float64)
    if not np.any(f):
        raise ValueError(
            f"Die Last '{kraft.name}' hat einen Drehbereich, aber keine Kraft. Drehen lässt sich "
            "nur eine Kraft, kein Druck und kein reines Moment."
        )
    e = drehachse(kraft.drehbereich, kraft.auswahlen, kraft.name)
    quer = np.linalg.norm(np.cross(f, e)) / (np.linalg.norm(f) * np.linalg.norm(e))
    if quer <= PARALLEL_TOLERANZ:
        raise ValueError(
            f"Die Kraft '{kraft.name}' liegt genau auf ihrer Drehachse; eine Drehung ändert "
            "nichts an ihr. Wähle eine andere Drehachse oder eine andere Kraftrichtung."
        )
    if kraft.angriffspunkt_mm is not None:
        _drehmitte(kraft)


def _drehmitte(kraft: Any) -> np.ndarray:
    mitten = [achse_und_mitte(a.werte)[1] for a in kraft.auswahlen]
    if any(m is None for m in mitten):
        raise ValueError(
            f"Der Angriffspunkt der Kraft '{kraft.name}' lässt sich nicht mitdrehen, weil die "
            "Auswahl keine Mitte hat. Lege die Kraft auf eine Bohrung oder eine ebene Fläche."
        )
    return np.mean(mitten, axis=0)


def gedrehte_last(kraft: Any, grad: float) -> dict[str, Any]:
    """Kraft, Moment und Angriffspunkt in einer Stellung, als Felder für `KraftAngabe`."""
    r = drehmatrix(drehachse(kraft.drehbereich, kraft.auswahlen, kraft.name), grad)
    felder: dict[str, Any] = {
        "kraft_N": r @ np.asarray(kraft.kraft_N, dtype=np.float64),
        "moment_Nmm": r @ np.asarray(kraft.moment_Nmm, dtype=np.float64),
    }
    if kraft.angriffspunkt_mm is not None:
        mitte = _drehmitte(kraft)
        felder["angriffspunkt_mm"] = mitte + r @ (np.asarray(kraft.angriffspunkt_mm) - mitte)
    return felder
