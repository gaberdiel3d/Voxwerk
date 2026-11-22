# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Welcher Lauf abgeliefert wird, wenn die Festigkeitsbedingung mitlaeuft.

**Das Problem.** Die Schleife rechnet mit Festigkeitsbedingung (Konzept:
"Optimierer ist MMA mit Volumen- und Festigkeitsbedingungen"). Kann MMA die
Bedingung beim bestellten Volumen nicht einhalten, verletzt es Volumen **und**
Festigkeit zugleich -- und der Entwurf, der dabei herauskommt, ist nicht bloss
etwas schlechter, sondern unbrauchbar. Gemessen am bemassten Kragarm
(62 x 31 x 6 bei h = 0,5 mm, Zielanteil 0,40, 150 Iterationen):

| Last N | G am Ende | Nachweis ohne Bedingung | Nachweis mit |
|---|---|---|---|
| 63,7 | 1,001 (erfuellt) | 1,036 | **0,966** |
| 75,3 | 1,168 (verletzt) | 1,224 | **14,655** |
| 92,7 | 1,357 (verletzt) | 1,507 | **21,140** |

Bei 63,7 N rettet die Bedingung das Bauteil beim bestellten Volumen -- von
"haelt nicht" auf "haelt", fuer 2,4 Prozent Steifigkeit. Bei 75,3 N macht sie
es **zehnmal schlechter**, und zwar bei einer Aufgabe, die loesbar ist: Der
vollstaendig gefuellte Entwurfsraum haelt dort mit 0,941.

**Die Loesung.** `G` am Laufende unterscheidet die beiden Faelle. Ist es
erfuellt, ist der beschraenkte Entwurf das Ergebnis. Ist es verletzt, wird der
Lauf **verworfen** und einmal unbeschraenkt nachgerechnet; dieser Entwurf wird
abgeliefert, und die Volumen-Nachrechnung macht daraus einen Vorschlag. Das
kostet einen Lauf -- aber nur im schlechten Fall, und der Nutzer bekommt nie
ein zerstoertes Bauteil als "sein Ergebnis". (Entscheidung des Nutzers,
15.10.2026.)

**Der verworfene Lauf wird nicht weggeworfen, sondern beiseitegelegt.** Der
Bericht soll sagen koennen, dass es ihn gab und warum er es nicht wurde --
sonst sieht ein Lauf mit eingeschalteter Bedingung aus wie einer ohne.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Protocol

# Dieselbe Schranke wie im Abnahmetest der Bedingung
# (`TestLaufMitFestigkeitsbedingung.TOLERANZ`): MMA laesst eine Bedingung am
# Ende knapp verletzt stehen, das ist der Verfahrensfehler und kein
# zerstoerter Entwurf. Gemessen lag der Gewinnfall bei G = 1,001. Zwei
# verschiedene Schranken fuer dieselbe Frage waeren zwei Wahrheiten.
TOLERANZ_G = 0.01


class Laeufer(Protocol):
    """Rechnet einen Lauf, mit oder ohne Festigkeitsbedingung.

    Als Protokoll, damit die Regel ohne 150 Iterationen pruefbar ist.
    """

    def __call__(self, mit_festigkeit: bool) -> Any: ...


@dataclass(frozen=True)
class Ablaufergebnis:
    """Welcher Lauf abgeliefert wird -- und welcher nicht."""

    lauf: Any
    """Der Lauf, dessen Entwurf abgeliefert wird."""

    verworfen: Any | None
    """Der verworfene Lauf mit Bedingung, oder `None`, wenn keiner verworfen
    wurde."""

    verworfenes_g: float | None
    """Das `G`, an dem er gescheitert ist -- für den Bericht."""

    @property
    def bedingung_erfuellt(self) -> bool:
        """Ob die Festigkeitsbedingung im abgelieferten Lauf erfuellt war.

        `True` auch dann, wenn ohne Bedingung gerechnet wurde: Es gibt dann
        nichts zu verletzen.
        """
        return self.verworfen is None


def groesstes_g(lauf: Any) -> float | None:
    """Der groesste Bedingungswert eines Laufs, oder `None` ohne Bedingung.

    Der **groesste** und nicht der Mittelwert: Je Lastfall gilt eine eigene
    Bedingung, und haelt eine nicht, ist der Entwurf verdaechtig -- nicht
    erst, wenn alle nicht halten.
    """
    werte = [float(w.wert) for w in lauf.ergebnis.festigkeit]
    if not werte:
        return None
    groesste = max(werte)
    if not math.isfinite(groesste):
        raise ValueError(
            f"Der größte Bedingungswert ist keine brauchbare Zahl: {groesste}. "
            "Ohne ihn lässt sich nicht entscheiden, ob der Lauf verworfen wird."
        )
    return groesste


def fuehre_festigkeitslauf_aus(laeufer: Laeufer, toleranz: float = TOLERANZ_G) -> Ablaufergebnis:
    """Mit Bedingung rechnen; bei verletztem `G` verwerfen und ohne neu.

    Args:
        laeufer: Rechnet einen Lauf mit oder ohne Festigkeitsbedingung.
        toleranz: Wie weit `G` die Grenze 1 ueberschreiten darf, ohne dass der
            Lauf als gescheitert gilt.

    Returns:
        Der abgelieferte Lauf, dazu der verworfene, falls es einen gibt.

    Raises:
        ValueError: bei negativer Toleranz oder einem unbrauchbaren `G`.
    """
    if not math.isfinite(toleranz) or toleranz < 0.0:
        raise ValueError(f"Die Toleranz kann nicht negativ sein, angegeben ist {toleranz}.")

    mit = laeufer(mit_festigkeit=True)
    g = groesstes_g(mit)
    if g is None or g <= 1.0 + toleranz:
        return Ablaufergebnis(lauf=mit, verworfen=None, verworfenes_g=None)

    # Der beschraenkte Entwurf ist nicht vertrauenswuerdig. Einmal ohne
    # Bedingung rechnen und **den** abliefern.
    ohne = laeufer(mit_festigkeit=False)
    return Ablaufergebnis(lauf=ohne, verworfen=mit, verworfenes_g=g)
