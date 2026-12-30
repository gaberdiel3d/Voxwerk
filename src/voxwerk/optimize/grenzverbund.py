# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Grenzen je Kraft als Bedingung der Optimierung (Konzept, „Grenzen je Kraft“, 30.12.2026).

Je Lastfall **eine** Bedingung für alle Grenzen zusammen. Je Grenze g der Anteil q_g, 1 heißt
genau an der Grenze: bei der Verschiebung das P-Mittel über ihre Knoten (wie bei
`Verformungsbedingung`), bei der Verdrehung der Winkel. Zusammen `G = c (Summe_g q_g^P)^(1/P) <= 1`;
`c` wird gedämpft nachgeführt, bis G dem größten Anteil entspricht, und gilt in der Ableitung als
Konstante.

Eine Bedingung je Lastfall heißt eine adjungierte Lösung je Lastfall, gleich wie viele Kräfte eine
Grenze haben: Der Lauf dauert nicht länger als mit der gemeinsamen Verformungsgrenze.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from voxwerk.core.bewegung import Kraftgrenze, drehanteile, drehung, gemeinsame_punkte
from voxwerk.optimize.verformung import DAEMPFUNG, P_VERFORMUNG, Verformungswert


def _ohne_lose(knoten: np.ndarray, ohne: np.ndarray | None) -> np.ndarray:
    if ohne is None or not ohne.size:
        return knoten
    bleibt = np.setdiff1d(knoten, ohne)
    return bleibt if bleibt.size else knoten


@dataclass(frozen=True)
class Gruppenwert:
    """Der Anteil einer Grenze: unverfälscht und geglättet, samt Ableitung des geglätteten."""

    anteil: float
    geglaettet: float
    knoten: np.ndarray
    ableitung: np.ndarray


@dataclass(frozen=True)
class Verschiebungsgruppe:
    """Knoten mit gemeinsamer Verschiebungsgrenze; `richtung` None: Der Betrag zählt."""

    knoten: np.ndarray
    richtung: np.ndarray | None
    grenze_mm: float

    def auswerten(self, feld: np.ndarray, p: int, ohne: np.ndarray | None) -> Gruppenwert:
        knoten = _ohne_lose(self.knoten, ohne)
        stelle = feld[knoten]
        if self.richtung is not None:
            stelle = (stelle @ self.richtung)[:, None] * self.richtung
        betrag = np.sqrt((stelle**2).sum(axis=1))
        hoechste = float(betrag.max())
        if hoechste == 0.0:
            return Gruppenwert(0.0, 0.0, knoten, np.zeros_like(stelle))
        r = betrag / hoechste
        mittel = float((r**p).mean())
        faktor = mittel ** (1.0 / p - 1.0) / (r.size * self.grenze_mm)
        anteil = hoechste / self.grenze_mm
        ableitung = (faktor * r ** (p - 2) / hoechste)[:, None] * stelle
        return Gruppenwert(anteil, mittel ** (1.0 / p) * anteil, knoten, ableitung)

    def gleich(self, andere: object) -> bool:
        if not isinstance(andere, Verschiebungsgruppe):
            return False
        if not np.array_equal(self.knoten, andere.knoten):
            return False
        if self.richtung is None or andere.richtung is None:
            return self.richtung is andere.richtung
        # Im Gegenlastfall ist die Richtung umgekehrt; der Betrag bleibt.
        return abs(abs(float(self.richtung @ andere.richtung)) - 1.0) <= 1e-12


@dataclass(frozen=True)
class Drehgruppe:
    """Die Knoten einer Kraft mit einer Grenze für ihre gemeinsame Drehung."""

    grenze: Kraftgrenze
    anteile: np.ndarray
    grenze_rad: float

    def auswerten(self, feld: np.ndarray, p: int, ohne: np.ndarray | None) -> Gruppenwert:
        knoten, anteile = self.grenze.knoten, self.anteile
        if ohne is not None and ohne.size:
            bleibt = ~np.isin(knoten, ohne)
            if np.any(bleibt) and not np.all(bleibt):
                try:
                    anteile = drehanteile(self.grenze.orte_mm[bleibt], self.grenze.gewichte[bleibt])
                    knoten = knoten[bleibt]
                except ValueError:
                    pass  # Die übrigen Knoten liegen auf einer Linie: Alle zählen.
        omega = drehung(anteile, feld[knoten])
        winkel = float(np.linalg.norm(omega))
        if winkel == 0.0:
            return Gruppenwert(0.0, 0.0, knoten, np.zeros((knoten.size, 3)))
        anteil = winkel / self.grenze_rad
        ableitung = np.einsum("kij,i->kj", anteile, omega / (winkel * self.grenze_rad))
        return Gruppenwert(anteil, anteil, knoten, ableitung)

    def gleich(self, andere: object) -> bool:
        return isinstance(andere, Drehgruppe) and np.array_equal(
            self.grenze.knoten, andere.grenze.knoten
        )


class Grenzverbund:
    """Die Bedingung eines Lastfalls, mit ihrer nachgeführten Normierung.

    Args:
        nummer: Die Lastfallnummer (die Richtung „in Kraftrichtung“ hängt an ihr).
        grenzen: Alle Kräfte, auch die ohne eigene Grenze.
        gemeinsam_mm: Die Verformungsgrenze für Kräfte ohne eigene Verschiebungsgrenze.
        strenge: Alle Grenzen mal dieser Zahl (0 bis 1), wenn das fertige Netz beim vorigen Lauf
            nachgiebiger war als das Voxelmodell.
    """

    def __init__(
        self,
        nummer: int,
        grenzen: Sequence[Kraftgrenze],
        gemeinsam_mm: float | None = None,
        strenge: float = 1.0,
        p: int = P_VERFORMUNG,
    ) -> None:
        self.p = int(p)
        self.normierung = 1.0
        self.gruppen: list[Verschiebungsgruppe | Drehgruppe] = []
        self.knoten = np.unique(np.concatenate([g.knoten for g in grenzen]))
        rest = gemeinsame_punkte(grenzen)
        if gemeinsam_mm is not None and rest.size:
            self.gruppen.append(Verschiebungsgruppe(rest, None, strenge * gemeinsam_mm))
        for g in grenzen:
            if g.verschiebung_mm is not None:
                d = None if g.richtungen is None else g.richtungen.get(nummer)
                if g.richtungen is None or d is not None:
                    self.gruppen.append(
                        Verschiebungsgruppe(g.knoten, d, strenge * g.verschiebung_mm)
                    )
            if g.verdrehung_grad is not None:
                anteile = drehanteile(g.orte_mm, g.gewichte)
                self.gruppen.append(
                    Drehgruppe(g, anteile, strenge * math.radians(g.verdrehung_grad))
                )

    def auswerten(
        self, u: np.ndarray, nachfuehren: bool = True, ohne: np.ndarray | None = None
    ) -> tuple[Verformungswert, np.ndarray]:
        """Wert und `dG/du`, wie `Verformungsbedingung.auswerten`."""
        feld = np.asarray(u, dtype=np.float64).reshape(-1, 3)
        d_u = np.zeros_like(feld)
        hoechste_mm = float(np.linalg.norm(feld[_ohne_lose(self.knoten, ohne)], axis=1).max())
        teile = [g.auswerten(feld, self.p, ohne) for g in self.gruppen]
        groesster = max((t.anteil for t in teile), default=0.0)
        if groesster == 0.0:
            return Verformungswert(0.0, hoechste_mm, 0.0), d_u.ravel()
        q = np.array([t.geglaettet for t in teile])
        # Auf den größten bezogen, damit die Potenz im Zahlenbereich bleibt.
        spitze = float(q.max())
        summe = spitze * float(((q / spitze) ** self.p).sum()) ** (1.0 / self.p)
        if nachfuehren:
            self.normierung = DAEMPFUNG * groesster / summe + (1.0 - DAEMPFUNG) * self.normierung
        for t in teile:
            faktor = self.normierung * (t.geglaettet / summe) ** (self.p - 1)
            d_u[t.knoten] += faktor * t.ableitung
        return Verformungswert(self.normierung * summe, hoechste_mm, groesster), d_u.ravel()

    def gleiche_grenzen(self, andere: object) -> bool:
        """Ob ein Vielfaches der Last dasselbe Vielfache des Wertes gibt."""
        return (
            isinstance(andere, Grenzverbund)
            and len(self.gruppen) == len(andere.gruppen)
            and all(a.gleich(b) for a, b in zip(self.gruppen, andere.gruppen, strict=True))
        )
