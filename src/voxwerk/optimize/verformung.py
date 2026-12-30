# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Verformungsgrenze als Bedingung der Optimierung (Nutzer, 23.12.2026).

Je Lastfall k gilt `G_k = c_k * (Mittel_i (|u_i| / u_max)^P)^(1/P) <= 1` über alle Knoten, an denen
Kräfte oder Punktmassen angreifen. Wie bei der Festigkeitsbedingung (`strength/bedingung.py`)
ersetzt die P-Norm das Maximum, damit die Ableitung überall besteht, und `c_k` holt den Unterschied
zurück: Es wird je Iteration gedämpft so nachgeführt, dass `G_k` dem Maximum entspricht, und gilt
in der Ableitung als Konstante.

Ableitung mit einer adjungierten Lösung je Lastfall: `K lambda = -dG/du`,
`dG/drho_e = s'(rho_e) lambda_e^T K_e,0 u_e - (V^T lambda)_e` (V: Volumenlasten).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from voxwerk.core.problem import Lastfall
from voxwerk.fem.operator import FEOperator

if TYPE_CHECKING:
    from voxwerk.optimize.grenzverbund import Grenzverbund

P_VERFORMUNG = 12
DAEMPFUNG = 0.5


@dataclass(frozen=True)
class Verformungswert:
    """Was eine Auswertung der Bedingung liefert."""

    wert: float
    """`G_k`, die Grenze ist 1."""

    hoechste_mm: float
    """Die größte Verschiebung |u| an den belasteten Knoten."""

    ausnutzung: float = 0.0
    """Der größte Anteil einer Grenze, ohne P-Norm: 1 heißt genau an der Grenze."""


def lastknoten(lastfaelle: Sequence[Lastfall]) -> np.ndarray:
    """Alle Knoten, an denen in irgendeinem Lastfall eine Kraft oder Punktmasse angreift.

    Fliehkraft und Schwerkraft treffen jeden Knoten und zählen nicht.

    Raises:
        ValueError: wenn es keine solchen Knoten gibt.
    """
    belastet: np.ndarray | None = None
    for fall in lastfaelle:
        kraft = fall.kraft_N if fall.einleitung_N is None else fall.einleitung_N
        je_knoten = np.any(np.asarray(kraft).reshape(-1, 3) != 0.0, axis=1)
        belastet = je_knoten if belastet is None else belastet | je_knoten
    if belastet is None or not np.any(belastet):
        raise ValueError(
            "Die Verformungsgrenze gilt an den Flächen, an denen Kräfte oder Punktmassen "
            "angreifen; dieses Projekt hat keine. Lege eine Kraft oder Punktmasse fest oder "
            "schalte die Verformungsgrenze aus."
        )
    return np.flatnonzero(belastet)


class Verformungsbedingung:
    """Die Bedingung eines Lastfalls, mit ihrer nachgeführten Normierung."""

    def __init__(self, knoten: np.ndarray, grenze_mm: float, p: int = P_VERFORMUNG) -> None:
        if not math.isfinite(grenze_mm) or grenze_mm <= 0.0:
            raise ValueError(
                f"Die Verformungsgrenze muss eine positive Zahl in mm sein, angegeben ist "
                f"{grenze_mm}."
            )
        self.knoten = np.asarray(knoten, dtype=np.int64).ravel()
        if self.knoten.size == 0:
            raise ValueError("Die Verformungsgrenze braucht mindestens einen Knoten.")
        self.grenze_mm = float(grenze_mm)
        self.p = int(p)
        self.normierung = 1.0

    def auswerten(
        self, u: np.ndarray, nachfuehren: bool = True, ohne: np.ndarray | None = None
    ) -> tuple[Verformungswert, np.ndarray]:
        """Wert und `dG/du` (Form (ndof,)).

        `nachfuehren=False` für einen Differenzenquotienten und den Abschluss des Laufs.
        `ohne`: Knoten, die nicht zählen (lose Lastknoten im erodierten Entwurf, `robust.py`: Sie
        haben ihre Last abgegeben, ihre Verschiebung sagt nichts).
        """
        feld = np.asarray(u, dtype=np.float64).reshape(-1, 3)
        knoten = self.knoten
        if ohne is not None and ohne.size:
            knoten = np.setdiff1d(knoten, ohne)
            if knoten.size == 0:
                knoten = self.knoten
        stelle = feld[knoten]
        betrag = np.sqrt((stelle**2).sum(axis=1))
        hoechste = float(betrag.max())
        d_u = np.zeros_like(feld)
        if hoechste == 0.0:
            return Verformungswert(0.0, 0.0), d_u.ravel()
        # Auf das Maximum bezogen, damit die Potenz im Zahlenbereich bleibt.
        r = betrag / hoechste
        mittel = float((r**self.p).mean())
        norm = mittel ** (1.0 / self.p)
        if nachfuehren:
            self.normierung = DAEMPFUNG / norm + (1.0 - DAEMPFUNG) * self.normierung
        faktor = self.normierung * mittel ** (1.0 / self.p - 1.0) / (r.size * self.grenze_mm)
        # d|u_i|/du_i = u_i / |u_i|; r^(P-1)/|u| = r^(P-2)/hoechste ist auch bei u_i = 0 endlich.
        d_u[knoten] = (faktor * r ** (self.p - 2) / hoechste)[:, None] * stelle
        wert = self.normierung * norm * hoechste / self.grenze_mm
        return Verformungswert(float(wert), hoechste, hoechste / self.grenze_mm), d_u.ravel()

    def gleiche_grenzen(self, andere: object) -> bool:
        """Ob ein Vielfaches der Last dasselbe Vielfache des Wertes gibt."""
        return isinstance(andere, Verformungsbedingung)


def verformung_und_ableitung(
    operator: FEOperator,
    dichte: np.ndarray,
    bedingungen: Sequence[Verformungsbedingung | Grenzverbund],
    loeser,
    loesungen: Sequence[np.ndarray],
    *,
    vielfache: Sequence[tuple[int, float] | None] | None = None,
    e_min: float = 1e-9,
    strafexponent: float = 3.0,
    nachfuehren: bool = True,
    warmstart=None,
    volumen: Sequence | None = None,
    operatoren: Sequence[FEOperator] | None = None,
    ohne: np.ndarray | None = None,
) -> tuple[list[Verformungswert], list[np.ndarray]]:
    """Wert und Ableitung nach der Dichte je Lastfall, aus fertigen Zustandslösungen.

    `loeser`, `volumen`, `operatoren` und `warmstart` wie bei
    `strength.sensitivitaet.festigkeit_und_ableitung`.

    `ohne`: Knoten, die nicht zählen (`Verformungsbedingung.auswerten`).

    `vielfache`: je Lastfall (Nummer, Faktor) eines früheren, dessen Vielfaches seine Last ist, oder
    None (`fem.lasten.vielfache_lasten`). Seine Verschiebung und Ableitung sind dasselbe Vielfache;
    er braucht keine eigene Lösung.
    """
    n = len(loesungen)
    if len(bedingungen) != n:
        raise ValueError(f"Es gibt {n} Lastfälle, aber {len(bedingungen)} Verformungsbedingungen.")
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    d_s = strafexponent * rho ** (strafexponent - 1.0) * (1.0 - e_min)
    werte: list[Verformungswert] = []
    ableitungen: list[np.ndarray] = []
    for nummer, (bedingung, u) in enumerate(zip(bedingungen, loesungen, strict=True)):
        vielfaches = None if vielfache is None else vielfache[nummer]
        if vielfaches is not None and bedingung.gleiche_grenzen(bedingungen[vielfaches[0]]):
            quelle, faktor = vielfaches
            bedingung.normierung = bedingungen[quelle].normierung
            b = abs(faktor)
            w = werte[quelle]
            werte.append(Verformungswert(b * w.wert, b * w.hoechste_mm, b * w.ausnutzung))
            ableitungen.append(b * ableitungen[quelle])
            continue
        wert, d_u = bedingung.auswerten(u, nachfuehren, ohne)
        if not np.any(d_u):  # In diesem Lastfall gilt keine Grenze, oder nichts bewegt sich.
            werte.append(wert)
            ableitungen.append(np.zeros_like(rho))
            continue
        rechte_seite = -(operator if operatoren is None else operatoren[nummer]).sperre(d_u)
        fall_loeser = loeser[nummer] if isinstance(loeser, (list, tuple)) else loeser
        start = None if warmstart is None else warmstart.start("verformung", nummer)
        lam = fall_loeser.solve(rechte_seite, start=start)
        if warmstart is not None:
            warmstart.merke("verformung", nummer, lam)
        ableitung = d_s * operator.elementenergie(lam, u)
        if volumen is not None and volumen[nummer] is not None:
            ableitung = ableitung - np.asarray(volumen[nummer].T @ lam)
        werte.append(wert)
        ableitungen.append(ableitung)
    return werte, ableitungen
