# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from voxwerk.core.problem import Lastfall, Zonen
from voxwerk.core.rechenkern import waehle_kern
from voxwerk.design.stufen import Entwurfskette
from voxwerk.fem.kontakt import kontaktzustand, nachgefuehrt
from voxwerk.fem.lasten import loese_mit_summen, vielfache_lasten
from voxwerk.fem.loeser import (
    GRENZE_DIREKT_NDOF,
    STANDARD_TOLERANZ,
    Loesungsbericht,
    Mitschrift,
    Vorkonditionierer,
    Warmstart,
    starrkoerpermoden,
)
from voxwerk.fem.operator import (
    FEOperator,
    nachgiebigkeit_aus_loesungen,
    simp_skalierung,
)
from voxwerk.fem.schraeg import projiziere
from voxwerk.optimize.frequenz import Frequenzbedingung, Frequenzwert
from voxwerk.optimize.verformung import Verformungsbedingung, verformung_und_ableitung
from voxwerk.strength.bedingung import Festigkeitsbedingung
from voxwerk.strength.sensitivitaet import festigkeit_und_ableitung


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


def zuordnen(
    stuetzen: list[tuple[float, np.ndarray] | None], ableitungen: Sequence[np.ndarray]
) -> list[tuple[float | None, np.ndarray | None]]:
    """Je Stuetzbewertung (`Funktionale.stuetzwerte`) Wert und Ableitung nach x, sonst (None, None).

    `ableitungen` sind die Ergebnisse von `backward_many` fuer die vorhandenen Bewertungen, in
    derselben Reihenfolge.
    """
    reste = iter(ableitungen)
    paare = [(None, None) if s is None else (s[0], next(reste)) for s in stuetzen]
    if next(reste, None) is not None:
        raise RuntimeError("Mehr Ableitungen als Stützbewertungen -- die Aufträge passen nicht.")
    return paare


def als_adjungiert(loeser):
    """Der Löser (oder je Lastfall einer, Bolzenkontakt), ab hier als Adjungierte gezählt.

    Lastfälle, die sich einen Löser teilen, teilen auch den umbenannten.
    """
    if isinstance(loeser, Mitschrift):
        return loeser.als("adjungiert")
    if isinstance(loeser, list):
        umbenannt: dict[int, object] = {}
        return [
            umbenannt.setdefault(
                id(einer), einer.als("adjungiert") if isinstance(einer, Mitschrift) else einer
            )
            for einer in loeser
        ]
    return loeser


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
    d_nachgiebigkeit: np.ndarray | None
    volumenanteil: float
    d_volumenanteil: np.ndarray | None
    dichte: np.ndarray
    grauanteil: float

    # Eine Bedingung je Lastfall, leer solange keine gestellt ist. Die
    # Ableitungen sind wie die uebrigen nach x gebildet, die Kette ist also
    # schon zurueckgerechnet.
    festigkeit: tuple = ()
    d_festigkeit: tuple = ()

    # Jede Loesung dieser Auswertung in ihrer Reihenfolge: erst die
    # Zustaende je Lastfall, dann die Adjungierten. Fuer das
    # Verlaufsprotokoll (Verfahren, CG-Schritte, Rueckfaelle).
    loesungen: tuple[Loesungsbericht, ...] = ()

    # **Nur in der reduziert robusten Formulierung** (`optimize/robust.py`).
    # Dort ist `volumenanteil` das Volumen am dilatierten Entwurf, gehalten
    # gegen `volumenschranke` (V*_dil) statt gegen den Zielanteil V*, und
    # `volumen_gedruckt` das Volumen des mittleren, gedruckten Entwurfs.
    # `None` heisst wie bisher: Schranke ist V*, und `volumenanteil` ist
    # selbst das gedruckte Volumen.
    volumenschranke: float | None = None
    volumen_gedruckt: float | None = None
    stuetzbedarf: float | None = None
    d_stuetzbedarf: np.ndarray | None = None
    # Modus „Ohne Stützen“ mit geschützten Zonen: das Stützdefizit ihrer Unterseiten
    # (`Ueberhangfilter.zonenstuetze`), eine eigene Nebenbedingung für MMA.
    zonenstuetze: float | None = None
    d_zonenstuetze: np.ndarray | None = None
    # Mit Verformungsgrenze: ein `verformung.Verformungswert` je Lastfall.
    verformung: tuple = ()
    d_verformung: tuple = ()
    # Mit Frequenzbereich: die Bedingung an die niedrigste Resonanzfrequenz.
    frequenz: Frequenzwert | None = None
    d_frequenz: np.ndarray | None = None

    def zielfunktion(self, bezug: float, stuetzgewicht: float) -> tuple[float, np.ndarray]:
        """Normierte Nachgiebigkeit und ggf. gewichteter Bedarf an Stützkontakt."""
        wert = self.nachgiebigkeit / bezug
        ableitung = self.d_nachgiebigkeit / bezug
        if self.stuetzbedarf is not None:
            assert self.d_stuetzbedarf is not None
            wert += stuetzgewicht * self.stuetzbedarf
            ableitung += stuetzgewicht * self.d_stuetzbedarf
        return wert, ableitung

    @property
    def gedrucktes_volumen(self) -> float:
        """Das Volumen des gedruckten (mittleren) Entwurfs, in jeder Formulierung."""
        return self.volumenanteil if self.volumen_gedruckt is None else self.volumen_gedruckt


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
        bedingungen: Sequence[Festigkeitsbedingung] | None = None,
        toleranz: float | None = None,
        warmstart: Warmstart | None = None,
        hierarchie_halten: bool = False,
        feinoperator: str = "automatisch",
        stuetzbewertung: Callable[[np.ndarray], tuple[float, np.ndarray]] | None = None,
        zonenstuetze: Callable[[np.ndarray], tuple[float, np.ndarray]] | None = None,
        verformungen: Sequence[Verformungsbedingung] | None = None,
        frequenz: Frequenzbedingung | None = None,
    ):
        if not lastfaelle:
            raise ValueError("Es wurde kein Lastfall übergeben.")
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
        # Lasten an Knoten ohne Material oder an losen Teilen: klare Meldung statt falscher Zahl
        # (Testliste S4; der Operator laesst leere Elemente ausser Acht).
        operator.pruefe_kraefte([np.asarray(lastfall.kraft_N) for lastfall in lastfaelle])
        self.zonen = zonen
        self.kette = kette
        self.operator = operator
        self.lastfaelle = list(lastfaelle)
        self.e_min = float(e_min)
        self._stufe_volumen = stufe_volumen(kette)
        self.stuetzbewertung = stuetzbewertung
        self.zonenstuetze = zonenstuetze
        self.verfahren = verfahren
        # **Ohne Angabe bleibt es scharf.** Wer grob suchen will, sagt es --
        # `fuehre_lauf_aus` tut das, ein Gradiententest nicht. Ein
        # Differenzenquotient auf einer auf 1e-4 geloesten Gleichung misst
        # das Rauschen des Loesers, nicht die Ableitung.
        self.toleranz = None if toleranz is None else float(toleranz)
        # **Eigener Schalter, nicht an die Toleranz gekoppelt.** Bis zum
        # 25.10.2026 legte diese Zeile immer ein Gedaechtnis an; `suche_grob
        # = False` stellte damit den alten Weg gar nicht wieder her, obwohl
        # die Dokumentation das behauptete. Wer beides abschaltet, rechnet
        # wie vor dem 25.10.2026.
        self.warmstart = warmstart
        # **Die AMG-Hierarchie ueber mehrere Entwurfsschritte halten.**
        # Der Aufbau kostet bei 1 mm 20,75 s von 80,3 s je Iteration;
        # die Matrix aendert sich dazwischen kaum. Siehe
        # `fem.loeser.Vorkonditionierer`.
        #
        # **Nur oberhalb der Loesergrenze.** Darunter waehlt
        # `waehle_loeser` die direkte Zerlegung, und die kennt keine
        # Hierarchie -- ein Vorkonditionierer waere dort wirkungslos und
        # wuerde nur das Verfahren wechseln.
        self._vorkonditionierer = None
        mit_mehrgitter = verfahren == "mehrgitter" or (
            verfahren == "automatisch" and operator.ndof >= GRENZE_DIREKT_NDOF
        )
        if hierarchie_halten and mit_mehrgitter:
            # Das Halten betrifft die AMG-Hierarchie; mit dem Mehrgitter --
            # ausdruecklich gewaehlt oder seit dem 03.11.2026 der Standard
            # oberhalb der Grenze -- wuerde es das Verfahren still auf AMG
            # umstellen.
            raise ValueError(
                "hierarchie_halten gilt für die AMG-Hierarchie und passt nicht zum "
                f"Mehrgitter (Verfahren '{verfahren}', {operator.ndof} Freiheitsgrade; "
                f"oberhalb von {GRENZE_DIREKT_NDOF} ist das Mehrgitter der Standard). "
                "Für das Halten verfahren='amg' angeben oder hierarchie_halten abwählen."
            )
        # **Matrixfreier Feinoperator** (Testliste S5): nur mit dem Mehrgitter und ohne gehaltene
        # AMG-Hierarchie; `feinoperator` waehlt wie beim Brueckenterm "automatisch", "numba" oder
        # "numpy" (CSR). Ausdruecklich "numba" ohne Numba ist ein Fehler (`waehle_kern`).
        self._matrixfrei = (
            waehle_kern(feinoperator) == "numba" and mit_mehrgitter and not hierarchie_halten
        )
        if hierarchie_halten and operator.ndof >= GRENZE_DIREKT_NDOF:
            self._vorkonditionierer = Vorkonditionierer(
                starrkoerpermoden(operator.gitter.knotenkoordinaten()),
                toleranz=STANDARD_TOLERANZ if self.toleranz is None else self.toleranz,
            )
        # **Je Lastfall genau eine Bedingung.** Jede traegt ihre eigene
        # adaptive Normierung ueber die Iterationen; eine gemeinsame waere die
        # Normierung des schlimmsten Lastfalls fuer alle.
        if bedingungen is not None and len(bedingungen) != len(self.lastfaelle):
            raise ValueError(
                f"Es gibt {len(self.lastfaelle)} Lastfälle, aber {len(bedingungen)} "
                "Festigkeitsbedingungen -- je Lastfall gehört genau eine dazu."
            )
        self.bedingungen = list(bedingungen) if bedingungen is not None else []
        if verformungen is not None and len(verformungen) != len(self.lastfaelle):
            raise ValueError(
                f"Es gibt {len(self.lastfaelle)} Lastfälle, aber {len(verformungen)} "
                "Verformungsbedingungen -- je Lastfall gehört genau eine dazu."
            )
        self.verformungen = list(verformungen) if verformungen is not None else []
        self.frequenz = frequenz
        self._schwingend: FEOperator | None = None
        # Die Loesungen der laufenden Auswertung; `auswerten` legt je Aufruf
        # eine neue Liste an, `_mitschreiben` haengt daran an.
        self._mitschrift: list[Loesungsbericht] = []
        # **Bolzenkontakt (Weg B, `fem/kontakt.py`).** Je Lastfall die Menge der anliegenden
        # Wandknoten; sie wird nach jeder Auswertung einmal aus deren Lösung nachgeführt und gilt
        # für die nächste. Die Ableitung gilt bei fester Menge. Je Menge ein Teiloperator
        # (`FEOperator.mit_sperren`), gehalten, solange sie sich nicht ändert (die Mehrgitter-
        # Struktur hängt an den Sperren).
        self._kontakt = operator.kontakt
        self._anliegend: list[np.ndarray] = []
        self._teile: dict[bytes, FEOperator] = {}
        self._operatoren_der_auswertung: list[FEOperator] = []
        if self._kontakt is not None:
            for nummer in range(len(self.lastfaelle)):
                menge = operator.kontaktmenge(nummer)
                self._anliegend.append(self._kontakt.alle_anliegend() if menge is None else menge)

    @property
    def kontaktmengen(self) -> tuple[np.ndarray, ...]:
        """Je Lastfall die Kontaktmenge der nächsten Auswertung (leer ohne Bolzenkontakt)."""
        return tuple(m.copy() for m in self._anliegend)

    def _teiloperator(self, anliegend: np.ndarray) -> FEOperator:
        """Der Operator mit den Sperren dieser Kontaktmenge, einmal je Menge gebaut."""
        schluessel = np.packbits(anliegend).tobytes()
        if schluessel not in self._teile:
            self._teile[schluessel] = self.operator.mit_sperren(
                self._kontakt.sperren(anliegend)  # type: ignore[union-attr]
            )
        return self._teile[schluessel]

    def _loeser_fuer(self, operator: FEOperator, skalierung: np.ndarray):
        """Zusammenbau und Löser für einen Operator, wie in der Schleife üblich."""
        if self._matrixfrei:
            matrix = operator.zusammenbauen_matrixfrei(skalierung)
        else:
            matrix = operator.zusammenbauen(skalierung)
        if self._vorkonditionierer is None:
            loeser = operator.faktorisieren(
                matrix, self.verfahren, self.toleranz, skalierung=skalierung
            )
        else:
            loeser = self._vorkonditionierer.fuer(matrix)
        return self._mitschreiben(loeser)

    def stuetzwerte(self, rho: np.ndarray) -> list[tuple[float, np.ndarray] | None]:
        """Stützkontakt und Stützdefizit der Zonen am gedruckten Entwurf `rho`, je mit `d/d rho`.

        Je Eintrag `(wert, d_rho)` oder None, wenn die Bewertung fehlt; Reihenfolge Stützbedarf,
        Zonenstütze. Die Ableitung nach x bildet der Aufrufer **im selben Rückwärtsgang** wie die
        Nachgiebigkeit (`Entwurfskette.backward_many`, Einstieg an der gedruckten Dichte): Ein
        eigener Gang durch den Überhangfilter kostete am Fontblock 7,3 s je Iteration
        (Durchsicht vom 29.11.2026).
        """
        return [
            None if bewertung is None else bewertung(rho)
            for bewertung in (self.stuetzbewertung, self.zonenstuetze)
        ]

    def _mitschreiben(self, loeser, art: str = "zustand") -> Mitschrift:
        """Der Loeser in einer Huelle, die jede Loesung fuer das Protokoll festhaelt."""
        return Mitschrift(loeser, art, self._mitschrift)

    @property
    def n_aktiv(self) -> int:
        """Zahl der Entwurfsvariablen."""
        return self.zonen.n_aktiv

    def _pruefe(self, x: np.ndarray) -> np.ndarray:
        werte = np.asarray(x, dtype=np.float64)
        if werte.shape != (self.n_aktiv,):
            raise ValueError(
                f"Die Entwurfsvariablen müssen die Form ({self.n_aktiv},) haben, angegeben "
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

    def lasten_bei(self, dichte: np.ndarray) -> list[np.ndarray]:
        """Die Lastvektoren je Lastfall bei dieser Dichte (Volumenlasten haengen von ihr ab)."""
        return [lastfall.kraft_bei(dichte) for lastfall in self.lastfaelle]

    def _volumenlasten(self) -> list | None:
        """Die Matrizen der Volumenlasten je Lastfall oder None, wenn keiner eine hat."""
        matrizen = [lastfall.volumenlast for lastfall in self.lastfaelle]
        return matrizen if any(m is not None for m in matrizen) else None

    def _zustand_mit_kontakt(
        self, skalierung: np.ndarray, kraefte: list[np.ndarray], nachfuehren: bool
    ) -> tuple[list, list[np.ndarray]]:
        """Je Lastfall lösen mit dem Teiloperator seiner Kontaktmenge, dann die Menge nachführen.

        Lastfälle mit derselben Menge teilen Zusammenbau und Löser. Zurück kommt je Lastfall der
        Löser (für die adjungierten Lösungen derselben Menge) und die Lösung.
        """
        kontakt = self._kontakt
        assert kontakt is not None
        je_menge: dict[bytes, object] = {}
        loeser_je_fall: list = []
        loesungen: list[np.ndarray] = []
        neue_mengen: list[np.ndarray] = []
        operatoren: list[FEOperator] = []
        for nummer, f in enumerate(kraefte):
            menge = self._anliegend[nummer]
            schluessel = np.packbits(menge).tobytes()
            teil = self._teiloperator(menge)
            if schluessel not in je_menge:
                je_menge[schluessel] = self._loeser_fuer(teil, skalierung)
            loeser = je_menge[schluessel]
            start = None if self.warmstart is None else self.warmstart.start("zustand", nummer)
            if start is not None and teil.schraeg is not None:
                start = projiziere(start, teil.schraeg)
            u = loeser.solve(f, start=start)
            if self.warmstart is not None:
                self.warmstart.merke("zustand", nummer, u)
            loeser_je_fall.append(loeser)
            operatoren.append(teil)
            loesungen.append(u)
            zustand = kontaktzustand(kontakt, self.operator, skalierung, u, f)
            neue_mengen.append(
                nachgefuehrt(
                    kontakt,
                    menge,
                    zustand,
                    float(np.max(np.abs(u), initial=0.0)),
                    self.operator.lagerung_haelt,
                )
            )
        if nachfuehren:
            self._anliegend = neue_mengen
            for nummer, menge in enumerate(neue_mengen):
                self.operator.merke_kontaktmenge(nummer, menge)
            # Nur die Teiloperatoren der gültigen Mengen behalten (ihre Mehrgitter-Struktur).
            behalten = {np.packbits(m).tobytes() for m in neue_mengen}
            self._teile = {k: v for k, v in self._teile.items() if k in behalten}
        self._operatoren_der_auswertung = operatoren
        return loeser_je_fall, loesungen

    def _zustand(
        self,
        dichte: np.ndarray,
        kraefte: list[np.ndarray],
        gewichte: np.ndarray,
        strafexponent: float,
        nachfuehren: bool = True,
    ) -> tuple[object, list[np.ndarray], float, np.ndarray]:
        """Zustandsgleichung und Nachgiebigkeit: (Loeser, Loesungen, c, dc/d dichte).

        Als eigene Methode, damit sich der FE-Teil austauschen laesst, ohne die
        Kette und die Ableitung darum anzufassen: Die Tetraeder-Variante
        (ehemals `optimize/tetfunktionale.py`, aus dem Git-Verlauf zu holen) ersetzte
        diesen Zustand und `_festigkeit`.
        Am Verhalten dieser Klasse aendert sich nichts.
        """
        skalierung = simp_skalierung(dichte, e_min=self.e_min, strafexponent=strafexponent)
        if self._kontakt is not None:
            loeser, loesungen = self._zustand_mit_kontakt(skalierung, kraefte, nachfuehren)
        else:
            loeser = self._loeser_fuer(self.operator, skalierung)

            def loese(nummer: int, f: np.ndarray) -> np.ndarray:
                start = None if self.warmstart is None else self.warmstart.start("zustand", nummer)
                u = loeser.solve(f, start=start)
                if self.warmstart is not None:
                    self.warmstart.merke("zustand", nummer, u)
                return u

            loesungen = loese_mit_summen(kraefte, loese)

        nachgiebigkeit, d_dichte = nachgiebigkeit_aus_loesungen(
            self.operator,
            dichte,
            kraefte,
            loesungen,
            gewichte=gewichte,
            e_min=self.e_min,
            strafexponent=strafexponent,
            volumen=self._volumenlasten(),
        )
        return loeser, loesungen, nachgiebigkeit, d_dichte

    def _festigkeit(self, dichte, kraefte, strafexponent, nachfuehren, loeser, loesungen):
        # Mit Bolzenkontakt je Lastfall der Teiloperator, mit dem gelöst wurde: Die adjungierte
        # Lösung braucht dieselben Sperren.
        operatoren = self._operatoren_der_auswertung if self._kontakt is not None else None
        return festigkeit_und_ableitung(
            self.operator,
            dichte,
            kraefte,
            self.bedingungen,
            e_min=self.e_min,
            strafexponent=strafexponent,
            loeser=loeser,
            loesungen=loesungen,
            warmstart=self.warmstart,
            nachfuehren=nachfuehren,
            volumen=self._volumenlasten(),
            operatoren=operatoren,
        )

    @property
    def normierte(self) -> list:
        """Alle Bedingungen mit nachgeführter Normierung `c_k`, Festigkeit vor Verformung."""
        return [*self.bedingungen, *self.verformungen]

    def _verformung(
        self, dichte, kraefte, strafexponent, nachfuehren, loeser, loesungen, ohne=None
    ):
        """Die Verformungsbedingungen; ohne Bolzenkontakt spart das Vielfache einer Last die
        adjungierte Lösung."""
        mit_kontakt = self._kontakt is not None
        return verformung_und_ableitung(
            self.operator,
            dichte,
            self.verformungen,
            loeser,
            loesungen,
            vielfache=None if mit_kontakt else vielfache_lasten(kraefte),
            e_min=self.e_min,
            strafexponent=strafexponent,
            nachfuehren=nachfuehren,
            warmstart=self.warmstart,
            volumen=self._volumenlasten(),
            operatoren=self._operatoren_der_auswertung if mit_kontakt else None,
            ohne=ohne,
        )

    def _frequenz(
        self, dichte, strafexponent, loeser, ohne=None
    ) -> tuple[Frequenzwert | None, np.ndarray | None]:
        """Die Frequenzbedingung mit dem Löser dieser Iteration; ohne Bereich zweimal None.

        Mit Bolzenkontakt hält der Bolzen hier ringsum, wie im Nachweis: Schwingungen gibt es nur
        in einer linearen Rechnung. Das ist ein anderer Operator, also ein eigener Löser.
        """
        if self.frequenz is None:
            return None, None
        operator = self.operator
        if self._kontakt is not None:
            if self._schwingend is None:
                self._schwingend = self.operator.mit_sperren(
                    self._kontakt.sperren(self._kontakt.alle_anliegend())
                )
            operator = self._schwingend
            loeser = als_adjungiert(
                self._loeser_fuer(
                    operator,
                    simp_skalierung(dichte, e_min=self.e_min, strafexponent=strafexponent),
                )
            )
        return self.frequenz.auswerten(
            operator,
            dichte,
            loeser,
            e_min=self.e_min,
            strafexponent=strafexponent,
            warmstart=self.warmstart,
            ohne=ohne,
        )

    def auswerten(
        self,
        x: np.ndarray,
        strafexponent: float,
        nachfuehren: bool = True,
        *,
        mit_ableitung: bool = True,
    ) -> Iterationswerte:
        """Eine vollstaendige Auswertung: Schritte 1 bis 7 des Konzepts.

        `mit_ableitung=False` (Abschluss des Laufs, 29.11.2026): nur die Werte, ohne den Gang
        rueckwaerts durch die Kette; die Ableitungen nach x sind dann None. Die Festigkeit
        rechnet weiter mit Ableitung (in `rechne_projekt` ohnehin aus).

        Args:
            x: Die Entwurfsvariablen.
            strafexponent: Der SIMP-Exponent p dieser Iteration.
            nachfuehren: Ob die adaptive Normierung der Festigkeitsbedingungen
                nachgefuehrt wird. In der Schleife ja, einmal je Iteration.
                **Fuer einen Differenzenquotienten nein** -- sonst aendert sich
                die Normierung zwischen den Auswertungen, und gemessen wird
                etwas anderes als gerechnet. Das Konzept behandelt `c_k` in der
                Ableitung ohnehin als Konstante.
        """
        werte = self._pruefe(x)

        # Schritte 1 und 2.
        dichte = self.kette.forward(werte)
        rho_quer = self.kette.zwischenwert(self._stufe_volumen)

        # Schritte 3 bis 5. **Eine Faktorisierung fuer alles**: Zustand,
        # Nachgiebigkeit und die adjungierten Loesungen der
        # Festigkeitsbedingung. Das Konzept verlangt es ausdruecklich, und die
        # Faktorisierung ist der teure Teil der Iteration.
        kraefte = self.lasten_bei(dichte)
        gewichte = np.array([lastfall.gewicht for lastfall in self.lastfaelle])
        mitschrift: list[Loesungsbericht] = []
        self._mitschrift = mitschrift
        loeser, loesungen, nachgiebigkeit, d_dichte = self._zustand(
            dichte, kraefte, gewichte, strafexponent, nachfuehren
        )
        # Dieselbe Faktorisierung, ab hier als Adjungierte gezaehlt.
        loeser = als_adjungiert(loeser)
        festigkeit: tuple = ()
        d_festigkeit: tuple = ()
        ableitungen: list = []
        if self.bedingungen:
            werte, ableitungen = self._festigkeit(
                dichte, kraefte, strafexponent, nachfuehren, loeser, loesungen
            )
            festigkeit = tuple(werte)
        n_fest = len(ableitungen)
        verformung: tuple = ()
        if self.verformungen:
            werte_u, d_u = self._verformung(
                dichte, kraefte, strafexponent, nachfuehren, loeser, loesungen
            )
            verformung = tuple(werte_u)
            ableitungen = [*ableitungen, *d_u]
        frequenz, d_f = self._frequenz(dichte, strafexponent, loeser)
        if d_f is not None:
            ableitungen = [*ableitungen, d_f]

        # Schritte 6 und 7 in **einem** Gang durch die Kette.
        #
        # **Warum zusammen:** Der Ueberhangfilter teilt zwischen den
        # Ableitungen fast seine ganze Arbeit -- Brueckenkandidaten,
        # Normierungen und alle Potenzen haengen nicht vom
        # Adjungiertenvektor ab (siehe `Entwurfsstufe.backward_many`).
        # Gemessen am Bauteil aus `examples` bei 1 mm und drei
        # Adjungierten: 44.121 ms einzeln gegen 16.804 ms zusammen, und
        # bitgleich.
        #
        # Jede Festigkeitsbedingung bleibt dabei **einzeln**: MMA bekommt
        # sie als eigene Nebenbedingungen und nicht als Summe. Das Volumen
        # haengt an rho_quer, also faellt fuer seinen Weg die Zonenmaske
        # heraus -- es steigt eine Stufe frueher ein.
        #
        # Stuetzbedarf und Zonenstuetze haengen wie das Volumen an rho_quer und steigen dort ein.
        stuetzen = self.stuetzwerte(rho_quer)
        auftraege: list[tuple[np.ndarray, int | None]] = [(d_dichte, None)]
        auftraege += [(a, None) for a in ableitungen]
        auftraege.append((np.full(self.n_aktiv, 1.0 / self.n_aktiv), self._stufe_volumen))
        auftraege += [(s[1], self._stufe_volumen) for s in stuetzen if s is not None]
        if mit_ableitung:
            zurueck = self.kette.backward_many(auftraege)
        else:
            zurueck = [None] * len(auftraege)
        d_nachgiebigkeit = zurueck[0]
        n_alle = len(ableitungen)
        d_festigkeit = tuple(zurueck[1 : 1 + n_fest])
        d_verformung = tuple(zurueck[1 + n_fest : 1 + n_fest + len(verformung)])
        d_frequenz = None if frequenz is None else zurueck[n_alle]
        d_volumenanteil = zurueck[1 + n_alle]
        (stuetzbedarf, d_stuetzbedarf), (zonenstuetze, d_zonenstuetze) = zuordnen(
            stuetzen, zurueck[2 + n_alle :]
        )

        return Iterationswerte(
            nachgiebigkeit=nachgiebigkeit,
            d_nachgiebigkeit=d_nachgiebigkeit,
            volumenanteil=float(rho_quer.mean()),
            d_volumenanteil=d_volumenanteil,
            dichte=dichte,
            grauanteil=grauanteil(rho_quer),
            festigkeit=festigkeit,
            d_festigkeit=d_festigkeit,
            verformung=verformung,
            d_verformung=d_verformung,
            frequenz=frequenz,
            d_frequenz=d_frequenz,
            loesungen=tuple(mitschrift),
            stuetzbedarf=stuetzbedarf,
            d_stuetzbedarf=d_stuetzbedarf,
            zonenstuetze=zonenstuetze,
            d_zonenstuetze=d_zonenstuetze,
        )
