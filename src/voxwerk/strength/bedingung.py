# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Festigkeitsbedingung G_k der Optimierungsschleife.

Konzept, "Festigkeit": "Je Lastfall k gilt eine Bedingung
`G_k = c_k * (Summe_e Summe_m g_e,m^P)^(1/P) <= 1` mit P = 8 ueber alle
aktiven Elemente ausserhalb der Lasteinleitungszonen; g ist Spannung durch
zulaessige Festigkeit (mittlerer Materialwert geteilt durch den
Sicherheitsfaktor). c_k ist die adaptive Normierung nach Le et al. (2010): Sie
wird je Iteration gedaempft (alpha = 0,5) so nachgefuehrt, dass G_k dem
Maximum entspricht [L]. In der Ableitung gilt c_k als Konstante [L]."

**Warum eine P-Norm und nicht das Maximum.** Gebraucht wird das Maximum der
Auslastung -- aber das Maximum ueber Zehntausende Elemente hat an jeder Stelle
einen Knick, an der zwei Elemente gleichauf liegen, und seine Ableitung ist in
allen Elementen null bis auf eines. Der Optimierer saehe damit fast nichts und
wuerde ein Element nach dem anderen abarbeiten. Die P-Norm verteilt die
Empfindlichkeit auf alle hoch belasteten Elemente und ist ueberall
differenzierbar.

**Was die P-Norm kostet, holt `c_k` zurueck.** Die Norm ist stets
**groesser** als das Maximum (fuer `P -> oo` laeuft sie dagegen, bei P = 8
liegt sie darueber). Eine Bedingung `pnorm <= 1` waere also strenger als
noetig, und zwar um einen Faktor, der mit der Zahl der belasteten Elemente
waechst -- waehrend des Laufs verschiebt sich das. Deshalb fuehrt Le et al.
einen Vorfaktor mit, der die Luecke schliesst, gedaempft, damit er nicht
mitschwingt.

**Warum `c_k` beim Ableiten eine Konstante ist.** Das Konzept schreibt es vor.
Der Grund: Durch die Daempfung ist `c_k` ein Mittel ueber vorige Iterationen.
Wer es mitdifferenziert, baut die Vorgeschichte des Laufs in die Ableitung
ein -- und die Ableitung soll sagen, wie sich die Bedingung **jetzt** aendert.

**Gerechnet wird auf das Maximum skaliert.** Mit P = 8 ist `g^8` bei einer
Auslastung von 0,024 (am Testteil gemessen) rund 1,1e-13, und ueber 30 000
Elemente summiert bleibt das klein; bei einer Auslastung von 10 waere `g^8`
dagegen 1e8. Beides geht in float64 noch, aber nicht mit Reserve. Die Summe
wird deshalb als `max * (Summe (g/max)^P)^(1/P)` gebildet: Jeder Term liegt
dann zwischen 0 und 1, und die Summe zwischen 1 und der Elementzahl.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from voxwerk.core.problem import Zonen
from voxwerk.material import Werkstoffprofil
from voxwerk.strength.geglaettet import (
    EPS_ANTEIL,
    geglaettete_auslastung,
    geglaettete_auslastung_ableitung,
)

# Konzept: "mit P = 8" und "gedaempft (alpha = 0,5)".
P_NORM = 8
DAEMPFUNG = 0.5


@dataclass(frozen=True)
class Bedingungswert:
    """Was eine Auswertung der Bedingung liefert."""

    wert: float
    """`G_k = c_k * pnorm`. Die Grenze ist 1."""

    pnorm: float
    """Die P-Norm selbst, ohne Normierung."""

    hoechste: float
    """Die höchste Auslastung eines einzelnen Elements -- das Ziel der Norm."""

    normierung: float
    """Das `c_k`, mit dem gerechnet wurde."""

    anzahl: int
    """Zahl der bewerteten Elemente."""

    ableitung: np.ndarray
    """`dG_k / d sigma`, Form (nel, 6). Null in den nicht bewerteten Elementen."""

    @property
    def haelt(self) -> bool:
        return self.wert <= 1.0


class Festigkeitsbedingung:
    """Die Bedingung eines Lastfalls, mit ihrer adaptiven Normierung.

    Zustandsbehaftet wie die Heaviside-Projektion: `c_k` wird ueber die
    Iterationen nachgefuehrt. Je Lastfall braucht es deshalb eine eigene
    Instanz -- die Normierung eines Lastfalls sagt nichts ueber den anderen.
    """

    def __init__(
        self,
        zonen: Zonen,
        ausgenommen: np.ndarray,
        profil: Werkstoffprofil,
        p: int = P_NORM,
        daempfung: float = DAEMPFUNG,
        eps_anteil: float = EPS_ANTEIL,
    ) -> None:
        if not isinstance(p, int | np.integer) or p < 2:
            raise ValueError(
                f"Der Exponent P muss eine ganze Zahl von mindestens 2 sein (Konzept: 8), "
                f"angegeben ist {p}."
            )
        if not np.isfinite(daempfung) or not 0.0 < daempfung <= 1.0:
            raise ValueError(
                f"Die Dämpfung muss zwischen 0 und 1 liegen (Konzept: 0,5), angegeben ist "
                f"{daempfung}."
            )
        aus = np.asarray(ausgenommen, dtype=bool).ravel()
        if aus.size != zonen.nel:
            raise ValueError(
                f"Die Ausnahmemaske braucht einen Wert je Element ({zonen.nel}), angegeben "
                f"sind {aus.size}."
            )
        # Konzept: "ueber alle **aktiven** Elemente ausserhalb der
        # Lasteinleitungszonen". Geschuetzte Zonen sind nicht aktiv und stehen
        # damit ohnehin aussen -- dieselbe Festlegung wie im Nachweisschritt.
        self.bewertbar = zonen.aktiv & ~aus
        if not np.any(self.bewertbar):
            raise ValueError(
                "Es ist kein Element bewertbar: Alle aktiven Elemente liegen in der "
                "Lasteinleitungszone. Dann hat die Festigkeitsbedingung keinen Gegenstand "
                "-- das Bauteil ist zu klein gegenüber den Auswahlen."
            )
        self.profil = profil
        self.p = int(p)
        self.daempfung = float(daempfung)
        self.eps_anteil = float(eps_anteil)
        self.nel = int(zonen.nel)
        # Vor der ersten Iteration gibt es keine Vorgeschichte.
        self.normierung = 1.0

    def auswerten(self, spannungen: np.ndarray, nachfuehren: bool = True) -> Bedingungswert:
        """Wert und Ableitung der Bedingung.

        Args:
            spannungen: (nel, 6) in Voigt-Reihenfolge, MPa.
            nachfuehren: Ob `c_k` vor der Auswertung nachgefuehrt wird. In der
                Schleife ja, einmal je Iteration. Fuer einen
                Differenzenquotienten **nein** -- sonst aendert sich die
                Normierung zwischen den beiden Auswertungen, und gemessen wird
                etwas anderes als gerechnet.

        Raises:
            ValueError: bei falscher Form.
        """
        s = np.asarray(spannungen, dtype=np.float64)
        if s.ndim != 2 or s.shape[1] != 6:
            raise ValueError(f"Die Spannungen brauchen die Form (n, 6), angegeben ist {s.shape}.")
        if s.shape[0] != self.nel:
            raise ValueError(
                f"Die Spannungen brauchen einen Wert je Element ({self.nel}), angegeben sind "
                f"{s.shape[0]}."
            )

        innen = s[self.bewertbar]
        g = geglaettete_auslastung(innen, self.profil, self.eps_anteil)  # (m, 5)
        hoechste = float(g.max())

        # Auf das Maximum skaliert, damit `g^P` nicht aus dem Zahlenbereich
        # laeuft. `hoechste` ist nie null, weil die Glaettung jede Mode von der
        # Null weghaelt.
        verhaeltnis = g / hoechste
        summe = float((verhaeltnis**self.p).sum())
        pnorm = hoechste * summe ** (1.0 / self.p)

        if nachfuehren:
            # Le et al. (2010): gedaempft auf das Verhaeltnis zufuehren, das
            # `c * pnorm = max` erfuellt.
            ziel = hoechste / pnorm
            self.normierung = self.daempfung * ziel + (1.0 - self.daempfung) * self.normierung

        # dG/dg_i = c * pnorm^(1-P) * g_i^(P-1). Auf das Maximum skaliert heben
        # sich die Faktoren `max` **vollstaendig** weg:
        #
        #   pnorm^(1-P) * g^(P-1) = (M T^(1/P))^(1-P) * (M r)^(P-1)
        #                         = M^(1-P) M^(P-1) * T^((1-P)/P) r^(P-1)
        #                         = r^(P-1) / T^((P-1)/P)
        #
        # Der erste Entwurf hatte hier ein zusaetzliches `1/max` im Nenner --
        # die Ableitung war damit um den Faktor 1/max falsch (im Test 414,4),
        # und der Differenzenquotient hat es gefunden. Ohne diesen Test waere
        # der Fehler erst an einem Lauf aufgefallen, der sich seltsam verhaelt,
        # und gesucht haette man ihn im Optimierer.
        vorfaktor = self.normierung / summe ** ((self.p - 1.0) / self.p)
        d_g = vorfaktor * verhaeltnis ** (self.p - 1)  # (m, 5)
        d_sigma = geglaettete_auslastung_ableitung(innen, self.profil, self.eps_anteil)
        ableitung = np.zeros_like(s)
        # Summe ueber die fuenf Moden: (m, 5) mal (m, 5, 6) -> (m, 6).
        ableitung[self.bewertbar] = np.einsum("em,emk->ek", d_g, d_sigma)

        return Bedingungswert(
            wert=float(self.normierung * pnorm),
            pnorm=float(pnorm),
            hoechste=hoechste,
            normierung=float(self.normierung),
            anzahl=int(np.count_nonzero(self.bewertbar)),
            ableitung=ableitung,
        )
