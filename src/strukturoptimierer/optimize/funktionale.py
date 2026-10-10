"""Zielfunktion und Nebenbedingung: Nachgiebigkeit und Volumen.

Konzept, M2, "Ablauf einer Iteration (verbindlich)":

    1. rho~ = W x (nur aktive Elemente), rho_quer = Projektion(rho~).
    2. Volle Dichte: aktiv = rho_quer, fest = 1, leer = 0.
    3. s = E_min + rho^p (1 - E_min); K = Summe s_e KE0.
    4. Je Lastfall: u = K^-1 f, c_k = f^T u, ce_k = u_e^T KE0 u_e.
    5. c = Summe w_k c_k; dc/drho_e = -p rho^(p-1) (1 - E_min) Summe w_k ce_k.
    6. Rueckwaerts: dc/drho der aktiven Elemente, mal drho_quer/drho~, dann W^T.
    7. Volumen V = Mittelwert von rho_quer (aktiv),
       dV/dx = W^T (drho_quer/drho~ / n_aktiv).

Die Schritte 1 und 2 macht die `Entwurfskette`, 3 bis 5 macht
`nachgiebigkeit_und_ableitung`, 6 und 7 stehen hier.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from strukturoptimierer.core.problem import Lastfall, Zonen
from strukturoptimierer.design.stufen import Entwurfskette
from strukturoptimierer.fem.operator import FEOperator, nachgiebigkeit_und_ableitung


# Die Stufe der Kette, deren Ausgabe das Volumen traegt: die letzte Dichte vor
# dem Setzen der festen und leeren Elemente. Konzept: "Das Volumen wird auf der
# letzten Dichte der Kette vor dem Setzen der festen und leeren Elemente
# gebildet" -- und ab M5: "auf der Ausgabe des Ueberhangfilters".
#
# **Das ist bewusst keine feste Zahl mehr.** Bis M4 war die Zonenmaske die
# dritte von drei Stufen, die gesuchte Ausgabe also die mit Nummer 1. Mit dem
# Ueberhangfilter sind es vier, und eine festgeschriebene 1 haette das Volumen
# weiter vor dem Filter gebildet -- der Optimierer haette Material mitgezaehlt,
# das der Drucker gar nicht ablegen kann. Genau diesen stillen Fehler fuehrt
# das Konzept unter "typische Fehler" auf.
def stufe_volumen(kette: Entwurfskette) -> int:
    """Die vorletzte Stufe: die letzte Dichte vor der Zonenmaske."""
    return len(kette.stufen) - 2


def grauanteil(dichte: np.ndarray) -> float:
    """Mass fuer die Unschaerfe des Entwurfs: 0 = binaer, 1 = alles 0,5.

    Gerechnet wird der Mittelwert von 4 rho (1 - rho) -- das uebliche Mass der
    Nichtdiskretheit. Das Konzept verlangt, den Grauanteil zu protokollieren
    und als Abbruchbedingung zu nutzen, legt ihn aber nicht zahlenmaessig
    fest; diese Festlegung ist eine interne Konstante der Engine und steht im
    Bericht.
    """
    werte = np.asarray(dichte, dtype=np.float64)
    if werte.size == 0:
        raise ValueError("Der Grauanteil eines leeren Dichtefelds ist nicht definiert.")
    return float(np.mean(4.0 * werte * (1.0 - werte)))


@dataclass(frozen=True)
class Iterationswerte:
    """Alles, was eine Iteration an Werten und Ableitungen liefert.

    Die Ableitungen sind nach den **Entwurfsvariablen** x gebildet, nicht nach
    der Dichte -- die Kette ist schon zurueckgerechnet.
    """

    nachgiebigkeit: float
    d_nachgiebigkeit: np.ndarray
    volumenanteil: float
    d_volumenanteil: np.ndarray
    dichte: np.ndarray
    grauanteil: float


class Funktionale:
    """Bindet Entwurfskette und FE-Modell zu den Groessen der Optimierung."""

    def __init__(
        self,
        zonen: Zonen,
        kette: Entwurfskette,
        operator: FEOperator,
        lastfaelle: Sequence[Lastfall],
        e_min: float = 1e-9,
        verfahren: str = "automatisch",
    ):
        if not lastfaelle:
            raise ValueError("Es wurde kein Lastfall uebergeben.")
        if zonen.nel != operator.nel:
            raise ValueError(
                f"Die Zonen beschreiben {zonen.nel} Elemente, der FE-Operator {operator.nel}."
            )
        for lastfall in lastfaelle:
            if lastfall.ndof != operator.ndof:
                raise ValueError(
                    f"Lastfall {lastfall.nummer} hat {lastfall.ndof} Freiheitsgrade, das "
                    f"Modell hat {operator.ndof}."
                )
        self.zonen = zonen
        self.kette = kette
        self.operator = operator
        self.lastfaelle = list(lastfaelle)
        self.e_min = float(e_min)
        self._stufe_volumen = stufe_volumen(kette)
        self.verfahren = verfahren

    @property
    def n_aktiv(self) -> int:
        """Zahl der Entwurfsvariablen."""
        return self.zonen.n_aktiv

    def _pruefe(self, x: np.ndarray) -> np.ndarray:
        werte = np.asarray(x, dtype=np.float64)
        if werte.shape != (self.n_aktiv,):
            raise ValueError(
                f"Die Entwurfsvariablen muessen die Form ({self.n_aktiv},) haben, angegeben "
                f"ist {werte.shape}."
            )
        return werte

    def volumenanteil(self, x: np.ndarray) -> float:
        """Nur die Entwurfskette, ohne FE-Loesung.

        Die OC-Bisektion braucht das Volumen viele Male je Iteration; eine
        FE-Loesung dafuer waere Verschwendung.
        """
        self.kette.forward(self._pruefe(x))
        return float(self.kette.zwischenwert(self._stufe_volumen).mean())

    def auswerten(self, x: np.ndarray, strafexponent: float) -> Iterationswerte:
        """Eine vollstaendige Auswertung: Schritte 1 bis 7 des Konzepts."""
        werte = self._pruefe(x)

        # Schritte 1 und 2.
        dichte = self.kette.forward(werte)
        rho_quer = self.kette.zwischenwert(self._stufe_volumen)

        # Schritte 3 bis 5, je Lastfall mit derselben Faktorisierung.
        nachgiebigkeit, d_dichte = nachgiebigkeit_und_ableitung(
            self.operator,
            dichte,
            [lastfall.kraft_N for lastfall in self.lastfaelle],
            gewichte=np.array([lastfall.gewicht for lastfall in self.lastfaelle]),
            e_min=self.e_min,
            strafexponent=strafexponent,
            verfahren=self.verfahren,
        )
        # Schritt 6: durch die ganze Kette zurueck.
        d_nachgiebigkeit = self.kette.backward(d_dichte)

        # Schritt 7: Das Volumen haengt an rho_quer, also faellt die Zonenmaske
        # aus der Rueckwaertsrechnung heraus.
        d_volumenanteil = self.kette.backward(
            np.full(self.n_aktiv, 1.0 / self.n_aktiv), von_stufe=self._stufe_volumen
        )

        return Iterationswerte(
            nachgiebigkeit=nachgiebigkeit,
            d_nachgiebigkeit=d_nachgiebigkeit,
            volumenanteil=float(rho_quer.mean()),
            d_volumenanteil=d_volumenanteil,
            dichte=dichte,
            grauanteil=grauanteil(rho_quer),
        )
