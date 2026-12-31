# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Reduziert robuste Formulierung (Variante b1n) und die Umschaltung dorthin.

Konzept, "Mindestgroesse", Absatz "Reduziert robuste Formulierung (Variante
b1n ...)": Bis zur Umschaltung laeuft die Kette wie bisher. Ab der Umschaltung
werden Nachgiebigkeit und, soweit aktiv, der Versagensindex am **erodierten**
Entwurf gebildet (Projektion mit eta = 0,75, danach Ueberhangfilter und
Zonenmaske; eine FE-Loesung je Iteration), das Volumen am **dilatierten**
Entwurf (Projektion mit eta = 0,25, **ohne** Ueberhangfilter) gegen die
Schranke V*_dil = V* V_dil / V_int (Fernandez u. a. 2020, Gl. 13), gesetzt
bei der Umschaltung und alle 10 Iterationen nachgefuehrt. Der Filterradius
bleibt R_xy = d_min / 0,59.

**Umschaltung [A]:** ab der ersten Fortsetzungsstufe mit p = 3 und
beta >= 4, sobald der Grauanteil der vorigen Iteration (Mittel von
4 rho (1 - rho) der gedruckten Dichte vor der Zonenmaske, der Wert in
`verlauf.jsonl`) hoechstens 0,30 betraegt. Einmal umgeschaltet, nie zurueck.
Wird die Schwelle nie erreicht, bleibt der Lauf in der Kette ohne b1n, und
`Umschaltzustand.meldung` sagt es.

**Warum der Grauanteil der vorigen Iteration.** Er ist der, der vor der
Auswertung feststeht -- eine Auswertung mehr je Iteration waere eine
FE-Loesung mehr. Und er ist der gemessene: Am Beispielbauteil (1 mm) lag
er nach Iteration 49 (beta = 2) bei 0,283, und mit diesem Zustand begann
b1n in Iteration 50, der Messpunkt des Konzepts ("Umschaltung bei
Iteration 50, Grauanteil 0,28").

Die Werte stehen in `Konstanten` (`umschalt_*`, `eta_*`, `schranke_alle`).
Die Herleitung steht hier und nur hier; der Spike
`spikes/mindestgroesse_vorschlag.py` ist die Referenz, aus der sie stammt.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import numpy as np

from voxwerk.design.stufen import Dichtefilter, Entwurfskette, HeavisideProjektion
from voxwerk.fem.loeser import Warmstart
from voxwerk.manufacturing import Ueberhangfilter
from voxwerk.optimize.funktionale import (
    Funktionale,
    Iterationswerte,
    als_adjungiert,
    grauanteil,
    stufe_volumen,
    zuordnen,
)

if TYPE_CHECKING:
    from voxwerk.core import Lastfall
    from voxwerk.optimize.schleife import Konstanten

# Kurzname der Formulierung in `verlauf.jsonl` (Feld `phase`).
PHASE_VOR = "v0"
PHASE_ROBUST = "b1n"


def schranke_dilatiert(ziel: float, v_dil: float, v_int: float) -> float:
    """Die Volumenschranke des dilatierten Entwurfs.

    Fernandez u. a. 2020, Gl. 13: V*_dil = V* V_dil / V_int. Die Schranke
    wird so gewaehlt, dass der mittlere Entwurf beim Setzen genau das
    Zielvolumen V* traegt. Hier mit V_dil am dilatierten Entwurf **ohne**
    Ueberhangfilter und V_int am mittleren **mit** ihm (Variante b1n).

    **Einzige Stelle dieser Formel im Produkt** (Lektion 27).
    """
    for name, wert in (("V*", ziel), ("V_dil", v_dil), ("V_int", v_int)):
        if not math.isfinite(wert):
            raise ValueError(f"{name} ist keine endliche Zahl: {wert}.")
    if not 0.0 < ziel <= 1.0:
        raise ValueError(f"Der Zielvolumenanteil muss in (0, 1] liegen, angegeben ist {ziel}.")
    if v_int <= 0.0:
        raise ValueError(
            f"Das Volumen des mittleren Entwurfs ist {v_int}; die Schranke V*_dil nach "
            "Gl. 13 ist dann nicht definiert. Der Entwurf ist leer."
        )
    if v_dil < 0.0:
        raise ValueError(f"Das dilatierte Volumen ist negativ ({v_dil}); das kann nicht sein.")
    return ziel * v_dil / v_int


def stufe_erreicht(k: Konstanten, iteration: int) -> bool:
    """Ob p und beta in dieser Iteration die Stufe der Umschaltung erreicht haben."""
    return (
        k.strafexponent(iteration) >= k.umschalt_strafexponent
        and k.beta(iteration) >= k.umschalt_beta
    )


def kennung(k: Konstanten) -> str:
    """Die Formulierung als Text fuer die Kennung des Checkpoints.

    Ein Checkpoint aus einem Lauf mit anderen Umschaltwerten gehoert zu einem
    anderen Lauf: Fortgesetzt waere der Zustand der Umschaltung falsch.
    """
    return (
        f"b1n: eta {k.eta_erodiert:g}/{k.eta_dilatiert:g}, Umschaltung ab p >= "
        f"{k.umschalt_strafexponent:g} und beta >= {k.umschalt_beta:g} bei Grauanteil <= "
        f"{k.umschalt_grauanteil:g}, V*_dil alle {k.schranke_alle} Iterationen"
        + (", erodiert nach dem Druck" if k.b1n_gedruckt_erodieren else "")
        + (
            f", beta adaptiv ab {k.beta_adaptiv_mindestens} Iterationen je Stufe, Fenster "
            f"{k.beta_adaptiv_fenster}, RMS <= {k.beta_adaptiv_rms:g}, Zielaenderung <= "
            f"{k.beta_adaptiv_zielaenderung:g}"
            if k.beta_adaptiv
            else ""
        )
    )


def interne_konstanten(k: Konstanten) -> dict[str, tuple[str, str]]:
    """Die Konstanten von b1n fuer den Bericht, je mit Bedeutung."""
    return {
        "Umschaltung auf b1n": (
            f"ab p >= {k.umschalt_strafexponent:g} und beta >= {k.umschalt_beta:g}, "
            f"Grauanteil <= {k.umschalt_grauanteil:g}",
            "Grauanteil der vorigen Iteration (gedruckte Dichte vor der Zonenmaske); "
            "Schwelle gestützt auf einen Messpunkt [A]",
        ),
        "eta erodiert / dilatiert": (
            f"{k.eta_erodiert:g} / {k.eta_dilatiert:g}",
            "Projektionsschwellen von b1n: c und Festigkeit am erodierten, Volumen am "
            "dilatierten Entwurf ohne Überhangfilter",
        ),
        "Zusammenhang vor der Umschaltung": (
            f"Dichte über {k.umschalt_zusammenhang:g}",
            "Umgeschaltet wird erst, wenn im erodierten Entwurf jedes belastete Material über "
            "Flächennachbarn an ein Lager anschließt; sonst ist das System nicht lösbar",
        ),
        "Lose Lastknoten bei b1n": (
            f"höchstens {k.umschalt_lose_anteil:.0%} der belasteten Knoten",
            "Lastknoten, die im erodierten Entwurf an keinem Material hängen, geben ihre Last an "
            "die übrigen ab (Gesamtkraft gleich); darüber wartet die Umschaltung",
        ),
        "Nachführung V*_dil": (
            "jede Iteration" if k.schranke_alle == 1 else f"alle {k.schranke_alle} Iterationen",
            "V*_dil = V* V_dil / V_int (Fernández u. a. 2020, Gl. 13), gesetzt bei der Umschaltung",
        ),
        "Erodierter Entwurf": (
            "gedrucktes Teil erodiert" if k.b1n_gedruckt_erodieren else "erodiert, dann gefiltert",
            "b1n_gedruckt_erodieren: Der mittlere Entwurf geht durch den Überhangfilter, das "
            "gedruckte Teil dann durch Dichtefilter und erodierende Projektion. So prüft die "
            "Erosion die Mindestdicke des gedruckten Teils; erodiert und danach gefiltert riss am "
            "Fontblock der Lastweg (Kaskade über die Schichten) und b1n schaltete nie ein",
        ),
        "beta nach der Umschaltung": (
            (
                f"adaptiv: Stufe endet nach mindestens {k.beta_adaptiv_mindestens} Iterationen, "
                f"wenn {k.beta_adaptiv_fenster} Iterationen lang die Dichteänderung (RMS) "
                f"höchstens {k.beta_adaptiv_rms:g} und die Zieländerung höchstens "
                f"{k.beta_adaptiv_zielaenderung:g} betragen"
            )
            if k.beta_adaptiv
            else f"fest: Verdopplung alle {k.beta_alle} Iterationen",
            "Nach der Umschaltung springt beta zur nächsten Stufe des Plans, sobald die "
            "laufende steht; vorher gilt der feste Plan. Schwellen angenommen [A]",
        ),
    }


# Die acht Elemente an einem Knoten, als Versatz des Elementindex gegen den Knotenindex.
_ECKEN = tuple((dx, dy, dz) for dx in (-1, 0) for dy in (-1, 0) for dz in (-1, 0))


def _elemente_an_knoten(knoten: np.ndarray, gitter) -> np.ndarray:
    """Die Elemente, die einen der Knoten als Ecke haben, als Maske (nelz, nely, nelx)."""
    nx, ny, nz = gitter.nelx, gitter.nely, gitter.nelz
    kx = knoten % (nx + 1)
    ky = (knoten // (nx + 1)) % (ny + 1)
    kz = knoten // ((nx + 1) * (ny + 1))
    maske = np.zeros((nz, ny, nx), dtype=bool)
    for dx, dy, dz in _ECKEN:
        ex, ey, ez = kx + dx, ky + dy, kz + dz
        ok = (ex >= 0) & (ex < nx) & (ey >= 0) & (ey < ny) & (ez >= 0) & (ez < nz)
        maske[ez[ok], ey[ok], ex[ok]] = True
    return maske


def lose_lastknoten(
    dichte: np.ndarray,
    gitter,
    stuetz_dofs: np.ndarray,
    kraefte: Sequence[np.ndarray],
    schwelle: float,
) -> tuple[np.ndarray, int]:
    """Welche belasteten Knoten haengen im Entwurf an keinem Lager? (Indizes, Zahl aller belasteten)

    Material ist, was ueber `schwelle` liegt. Zusammengehoerig sind Elemente, die eine **Flaeche**
    teilen (6er-Nachbarschaft, wie beim Fuellen geschlossener Hohlraeume): Wer nur an einer Kante
    oder Ecke haengt, traegt praktisch nichts. Belastet ist ein Knoten, an dem ein Lastvektor (in
    einem der Lastfaelle) angreift. Er ist **getragen**, wenn mindestens eines seiner (bis zu
    acht) Elemente Material ist und zu einer Komponente mit Lager (oder Federlager) gehoert.
    Greift eine Last nur an Elementen unter der Schwelle an, ist sie nicht getragen. Keine
    losen Knoten heisst: Jede Last hat einen Weg zu einem Lager.

    **Warum:** Haengt eine Last im erodierten Entwurf an keinem Lager, ist das System nicht
    loesbar; Mehrgitter und AMG scheitern (Kopfhalter, 17.11.2026: ein Lastgebiet mit 1.159
    Elementen, 595 davon belastet, ohne Anschluss bei Dichte 0,5).

    Raises:
        ValueError: bei falscher Laenge des Dichtefelds oder eines Lastvektors oder bei einer
            Schwelle ausserhalb von (0, 1).
    """
    if not 0.0 < schwelle < 1.0:
        raise ValueError(f"Die Schwelle muss in (0, 1) liegen, angegeben ist {schwelle}.")
    feld = np.asarray(dichte, dtype=np.float64)
    if feld.size != gitter.nel:
        raise ValueError(f"Das Dichtefeld hat {feld.size} Elemente, das Gitter {gitter.nel}.")
    feld = feld.reshape(gitter.nelz, gitter.nely, gitter.nelx)
    belastete = np.zeros(gitter.ndof, dtype=bool)
    for kraft in kraefte:
        werte = np.asarray(kraft, dtype=np.float64)
        if werte.shape != (gitter.ndof,):
            raise ValueError(
                f"Ein Lastvektor hat die Form {werte.shape}, das Modell braucht ({gitter.ndof},)."
            )
        belastete |= werte != 0.0

    from scipy import ndimage  # noqa: PLC0415

    material = feld > schwelle
    etiketten, anzahl = ndimage.label(material)
    am_lager = np.zeros(anzahl + 1, dtype=bool)
    lager = _elemente_an_knoten(np.unique(np.asarray(stuetz_dofs, dtype=np.int64) // 3), gitter)
    am_lager[np.unique(etiketten[lager & material])] = True
    getragen = material & am_lager[etiketten]

    knoten = np.unique(np.flatnonzero(belastete) // 3)
    nx, ny, nz = gitter.nelx, gitter.nely, gitter.nelz
    kx = knoten % (nx + 1)
    ky = (knoten // (nx + 1)) % (ny + 1)
    kz = knoten // ((nx + 1) * (ny + 1))
    traegt = np.zeros(knoten.size, dtype=bool)
    for dx, dy, dz in _ECKEN:
        ex, ey, ez = kx + dx, ky + dy, kz + dz
        ok = (ex >= 0) & (ex < nx) & (ey >= 0) & (ey < ny) & (ez >= 0) & (ez < nz)
        traegt[ok] |= getragen[ez[ok], ey[ok], ex[ok]]
    return knoten[~traegt], int(knoten.size)


def pruefkraefte(
    lastfaelle: Sequence[Lastfall], dichte: np.ndarray, schwelle: float
) -> list[np.ndarray]:
    """Je Lastfall die Lasten, deren Weg zum Lager geprüft wird (für `lose_lastknoten`).

    Die Last an Auswahlen zählt immer. Eine Volumenlast (Eigengewicht, Beschleunigung) zählt nur,
    wo Material steht: Bei der Restdichte leerer Elemente ist sie winzig, aber nicht null, und jeder
    Knoten im Leeren galt sonst als belastet und lose (Motorhalter, 31.12.2026: 47.160 statt 960
    belastete Knoten). Ein schwebendes Stück mit Gewicht bleibt damit ein loser Lastweg.
    """
    material = np.asarray(dichte, dtype=np.float64).ravel() > schwelle
    return [
        fall.last_an_auswahlen
        if fall.volumenlast is None
        else np.asarray(fall.last_an_auswahlen + fall.volumenlast @ material.astype(np.float64))
        for fall in lastfaelle
    ]


def lastweg_unterbrochen(
    dichte: np.ndarray,
    gitter,
    stuetz_dofs: np.ndarray,
    kraefte: Sequence[np.ndarray],
    schwelle: float,
) -> int:
    """Wie viele belastete Knoten haengen im Entwurf an keinem Lager? (siehe `lose_lastknoten`)"""
    return int(lose_lastknoten(dichte, gitter, stuetz_dofs, kraefte, schwelle)[0].size)


def lastweg_ausreichend(
    dichte: np.ndarray,
    gitter,
    stuetz_dofs: np.ndarray,
    kraefte: Sequence[np.ndarray],
    schwelle: float,
    erlaubter_anteil: float,
) -> bool:
    """Ob hoechstens `erlaubter_anteil` der belasteten Knoten lose haengen.

    Gemessen am Wandwinkel2-Lauf (25.11.2026): 22 von 4.040 Lastknoten (0,54 %) an einer Kante der
    Kraftfläche hingen im erodierten Entwurf an keinem Material, das System war trotzdem lösbar.
    Mit Anteil 0 gilt die frühere strenge Regel (kein einziger loser Knoten). Der Kopfhalter-Fall
    (595 belastete Knoten ohne Anschluss) liegt weit darüber.
    """
    lose, belastet = lose_lastknoten(dichte, gitter, stuetz_dofs, kraefte, schwelle)
    return lose.size <= erlaubter_anteil * belastet


def entlaste_lose_knoten(kraefte: Sequence[np.ndarray], lose: np.ndarray) -> list[np.ndarray]:
    """Nimmt den losen Knoten ihre Last ab und verteilt sie auf die übrigen belasteten Knoten.

    Je Kraftkomponente bleibt die Resultierende gleich (wie bei Lastknoten am Lager,
    `geometry_in.aufbau`). Eine Komponente ohne Nettolast (reines Moment) bleibt ohne Skalierung;
    liegt die ganze Last einer Komponente auf losen Knoten, ist eine Verteilung unmöglich.
    """
    lose = np.asarray(lose, dtype=np.int64)
    neu = []
    for kraft in kraefte:
        k = np.array(kraft, dtype=np.float64, copy=True)
        if lose.size:
            for c in range(3):
                soll = float(k[c::3].sum())
                betrag = float(np.abs(k[c::3]).sum())
                k[lose * 3 + c] = 0.0
                rest = float(k[c::3].sum())
                if abs(soll) <= 1e-12 * max(betrag, 1e-300):
                    continue  # reine Momentenverteilung: ohne Nettolast, nichts nachzuskalieren
                if abs(rest) <= 1e-12 * abs(soll):
                    raise ValueError(
                        "Die ganze Last liegt auf Knoten ohne Material; sie lässt sich nicht auf "
                        "andere Knoten verteilen."
                    )
                k[c::3] *= soll / rest
        neu.append(k)
    return neu


def _zahl_oder_nan(wert: float | None) -> np.ndarray:
    return np.float64(np.nan if wert is None else wert)


def _aus_nan(wert: np.ndarray) -> float | None:
    zahl = float(wert)
    return None if math.isnan(zahl) else zahl


@dataclass(frozen=True)
class Umschaltzustand:
    """Was die Umschaltung ueber die Iterationen traegt -- und der Checkpoint.

    Attributes:
        grauanteil_zuletzt: Grauanteil der letzten Iteration; das Kriterium
            der naechsten. `None` vor der ersten Iteration oder bei einem
            Checkpoint ohne diesen Zustand.
        pruefungen: Wie oft das Kriterium auf der Stufe gepruft wurde.
        kleinster_grauanteil: Der kleinste dabei gesehene Grauanteil.
        iteration: Die Umschaltiteration (erste mit b1n), `None` vorher.
        grauanteil: Der Grauanteil, mit dem umgeschaltet wurde.
        schranke_dil: V*_dil, `None` bis zur ersten Auswertung nach der
            Umschaltung.
        aufrufe: Zahl der nachgefuehrten Auswertungen seit der Umschaltung;
            der Takt der Schranke.
        verschoben: Wie oft die Umschaltung wegen unterbrochenem Lastweg im erodierten
            Entwurf warten musste (Grauanteil war schon klein genug).
        zurueckgenommen: Iteration, ab der der Lauf **nach** der Umschaltung wieder ohne b1n
            rechnet, weil im erodierten Entwurf die Last an keinem Lager mehr hing (Kopfhalter,
            18.11.2026); `None`, wenn es nicht vorkam. Danach wird nicht wieder umgeschaltet.
            **Seit dem 25.11.2026 wird nicht mehr zurueckgenommen, sondern ausgesetzt**
            (`ausgesetzt`); das Feld bleibt, damit aeltere Checkpoints lesbar sind.
        ausgesetzt: Wie viele Iterationen nach der Umschaltung ohne b1n gerechnet wurden, weil im
            erodierten Entwurf die Last an keinem Lager hing. Die naechste Iteration versucht es
            wieder (Wandwinkel2, 25.11.2026: der Lastweg riss in Iteration 63, eine dauerhafte
            Rücknahme liess dem Optimierer keine Zeit, die Verbindung zu verstaerken).
        zuletzt_ausgesetzt: Ob die **letzte** Pruefung ausgesetzt hat; nicht im Checkpoint.
        beta_vorlauf: Um wie viele Iterationen der beta-Plan vorauslaeuft, weil eine Stufe nach
            der Umschaltung frueher stand (`Konstanten.beta_adaptiv`, 10.12.2026); 0 ohne sie.
    """

    grauanteil_zuletzt: float | None = None
    pruefungen: int = 0
    kleinster_grauanteil: float | None = None
    iteration: int | None = None
    grauanteil: float | None = None
    schranke_dil: float | None = None
    aufrufe: int = 0
    verschoben: int = 0
    zurueckgenommen: int | None = None
    ausgesetzt: int = 0
    zuletzt_ausgesetzt: bool = False
    beta_vorlauf: int = 0

    @property
    def umgeschaltet(self) -> bool:
        """Ob die Iteration mit b1n rechnet: umgeschaltet und nicht wieder zurueckgenommen."""
        return self.iteration is not None and self.zurueckgenommen is None

    def neue_schranke(self) -> Umschaltzustand:
        """Derselbe Zustand, aber V*_dil wird beim naechsten Aufruf neu gesetzt.

        Fuer einen Lauf, der mit einem **anderen** Ziel oder Gitter
        weiterrechnet (Nachrechnung, Stufenlauf): Die alte Schranke gehoert
        zum alten V*. Umgeschaltet bleibt es.
        """
        return replace(self, schranke_dil=None, aufrufe=0)

    def als_felder(self) -> dict[str, np.ndarray]:
        """Die Felder fuer den Checkpoint; `None` als NaN bzw. -1."""
        return {
            "grauanteil_zuletzt": _zahl_oder_nan(self.grauanteil_zuletzt),
            "pruefungen": np.int64(self.pruefungen),
            "kleinster_grauanteil": _zahl_oder_nan(self.kleinster_grauanteil),
            "iteration": np.int64(-1 if self.iteration is None else self.iteration),
            "grauanteil": _zahl_oder_nan(self.grauanteil),
            "schranke_dil": _zahl_oder_nan(self.schranke_dil),
            "aufrufe": np.int64(self.aufrufe),
            "verschoben": np.int64(self.verschoben),
            "ausgesetzt": np.int64(self.ausgesetzt),
            "zurueckgenommen": np.int64(
                -1 if self.zurueckgenommen is None else self.zurueckgenommen
            ),
            "beta_vorlauf": np.int64(self.beta_vorlauf),
        }

    @classmethod
    def aus_feldern(cls, felder: dict[str, np.ndarray]) -> Umschaltzustand:
        """Die Umkehrung von `als_felder`; fehlt ein Feld, ist die Datei kaputt."""
        # `verschoben` gibt es seit dem 17.11.2026, `zurueckgenommen` seit dem 18.11.2026,
        # `beta_vorlauf` seit dem 10.12.2026; aeltere Dateien ohne diese Felder sind nicht kaputt
        # (sie kannten keinen Vorlauf, er war 0).
        spaeter = {"verschoben", "zurueckgenommen", "ausgesetzt", "beta_vorlauf"}
        fehlend = sorted(set(cls().als_felder()) - set(felder) - spaeter)
        if fehlend:
            raise ValueError(
                "Der Zustand der Umschaltung im Checkpoint ist unvollständig, es fehlen: "
                + ", ".join(fehlend)
                + "."
            )
        iteration = int(felder["iteration"])
        return cls(
            grauanteil_zuletzt=_aus_nan(felder["grauanteil_zuletzt"]),
            pruefungen=int(felder["pruefungen"]),
            kleinster_grauanteil=_aus_nan(felder["kleinster_grauanteil"]),
            iteration=None if iteration < 0 else iteration,
            grauanteil=_aus_nan(felder["grauanteil"]),
            schranke_dil=_aus_nan(felder["schranke_dil"]),
            aufrufe=int(felder["aufrufe"]),
            verschoben=int(felder["verschoben"]) if "verschoben" in felder else 0,
            ausgesetzt=int(felder["ausgesetzt"]) if "ausgesetzt" in felder else 0,
            beta_vorlauf=int(felder["beta_vorlauf"]) if "beta_vorlauf" in felder else 0,
            zurueckgenommen=(
                int(felder["zurueckgenommen"])
                if "zurueckgenommen" in felder and int(felder["zurueckgenommen"]) >= 0
                else None
            ),
        )

    def meldung(self, k: Konstanten) -> str:
        """Ob und wann umgeschaltet wurde, als Satz fuer Konsole und Bericht."""
        stufe = f"p >= {k.umschalt_strafexponent:g} und beta >= {k.umschalt_beta:g}"
        if self.zurueckgenommen is not None:
            return (
                f"Die reduziert robuste Formulierung (b1n) galt ab Iteration {self.iteration} "
                f"und wurde in Iteration {self.zurueckgenommen} zurückgenommen: Im erodierten "
                f"Entwurf (Dichte über {k.umschalt_zusammenhang:g}) hing die Last an keinem "
                "Lager; das System wäre nicht lösbar. Der Lauf rechnet seitdem ohne b1n weiter, "
                "und der Entwurf stammt aus der Kette ohne b1n; dünne Stellen unter dem "
                "Mindestdurchmesser sind damit wahrscheinlicher. Eine kleinere Voxelkante löst "
                "die Stege auf."
            )
        if self.umgeschaltet:
            assert self.grauanteil is not None
            text = (
                f"Reduziert robuste Formulierung (b1n) ab Iteration {self.iteration}: "
                f"Grauanteil der Iteration davor {self.grauanteil:.3f}, Schwelle "
                f"{k.umschalt_grauanteil:g}."
            )
            if self.verschoben:
                text += (
                    f" Die Umschaltung musste {self.verschoben} Iterationen warten, weil im "
                    "erodierten Entwurf die Last an keinem Lager hing."
                )
            if self.ausgesetzt:
                text += (
                    f" In {self.ausgesetzt} Iterationen nach der Umschaltung rechnete der Lauf "
                    "ohne b1n, weil im erodierten Entwurf die Last an keinem Lager hing; danach "
                    "wurde es jeweils wieder versucht."
                )
            return text
        if self.verschoben:
            return (
                "Die reduziert robuste Formulierung (b1n) wurde nicht eingeschaltet: In "
                f"{self.verschoben} Iterationen war der Grauanteil klein genug, aber im "
                f"erodierten Entwurf hing die Last (Dichte über {k.umschalt_zusammenhang:g}) "
                "an keinem Lager; das System wäre nicht lösbar. Der Entwurf stammt aus der "
                "Kette ohne b1n; dünne Stellen unter dem Mindestdurchmesser sind damit "
                "wahrscheinlicher. Eine kleinere Voxelkante löst die Stege auf."
            )
        if self.pruefungen == 0:
            return (
                "Die reduziert robuste Formulierung (b1n) wurde nicht eingeschaltet: Der "
                f"Lauf hat die Stufe {stufe} nicht erreicht. Der Entwurf stammt aus der "
                "Kette ohne b1n; dünne Stellen unter dem Mindestdurchmesser sind damit "
                "wahrscheinlicher."
            )
        assert self.kleinster_grauanteil is not None
        return (
            "Die reduziert robuste Formulierung (b1n) wurde nicht eingeschaltet: In "
            f"{self.pruefungen} Iterationen ab {stufe} lag der Grauanteil nie bei "
            f"höchstens {k.umschalt_grauanteil:g} (kleinster Wert "
            f"{self.kleinster_grauanteil:.3f}). Der Entwurf stammt aus der Kette ohne "
            "b1n; dünne Stellen unter dem Mindestdurchmesser sind damit wahrscheinlicher."
        )


@dataclass(frozen=True)
class RobusterAbschluss:
    """Was am Ende eines Laufs mit b1n zusaetzlich ausgewiesen wird.

    Attributes:
        nachgiebigkeit_erodiert: c am erodierten Entwurf, die Zielfunktion.
        nachgiebigkeit_gedruckt: c am mittleren, gedruckten Entwurf (eine
            FE-Loesung zusaetzlich, nur am Ende).
        v_int: Volumen des mittleren Entwurfs (nach dem Ueberhangfilter).
        v_dil: Volumen am dilatierten Entwurf ohne Ueberhangfilter, das die
            Schleife haelt.
        v_dil_exakt: Volumen am dilatierten Entwurf **mit** Ueberhangfilter,
            nur ausgewiesen, nicht in der Schleife gerechnet.
        schranke_dil: V*_dil der letzten Iteration.
    """

    nachgiebigkeit_erodiert: float
    nachgiebigkeit_gedruckt: float
    v_int: float
    v_dil: float
    v_dil_exakt: float
    schranke_dil: float

    @property
    def abweichung_v_dil(self) -> float:
        """Relative Abweichung der Naeherung gegen das genaue dilatierte Volumen [A]."""
        return self.v_dil / self.v_dil_exakt - 1.0


def _projektion_in(kette: Entwurfskette) -> int:
    stellen = [i for i, s in enumerate(kette.stufen) if isinstance(s, HeavisideProjektion)]
    if len(stellen) != 1:
        raise ValueError(
            "Die robuste Formulierung braucht genau eine Heaviside-Projektion in der "
            f"Entwurfskette, gefunden sind {len(stellen)}."
        )
    return stellen[0]


class RobusteFormulierung:
    """Die Auswertung von b1n und der Zustand der Umschaltung.

    **Teilt alles mit den Funktionalen des Laufs**: Operator, Lastfaelle,
    Festigkeitsbedingungen samt Normierung, Warmstart und die Stufen der
    Kette -- nur die Projektion gibt es je Entwurf einmal (eta 0,75, 0,5,
    0,25). Der Ueberhangfilter ist in mittlerer und erodierter Kette
    **dasselbe** Objekt: Er merkt sich seinen letzten Lauf und vergleicht die
    Eingabe auf Gleichheit, rechnet also nur neu, wenn sie sich aendert -- und
    das tut sie zwischen den beiden Ketten ohnehin. So kostet b1n keinen
    zweiten Filter im Speicher.

    Vor der Umschaltung wertet die Schleife die Funktionale selbst aus; diese
    Klasse fuehrt dann nur den Grauanteil mit (`merke_grauanteil`).
    """

    def __init__(
        self,
        funktionale: Funktionale,
        ziel: float,
        konstanten: Konstanten,
        zustand: Umschaltzustand | None = None,
    ):
        if not math.isfinite(ziel) or not 0.0 < ziel <= 1.0:
            raise ValueError(f"Der Zielvolumenanteil muss in (0, 1] liegen, angegeben ist {ziel}.")
        self.funktionale = funktionale
        self.ziel = float(ziel)
        self.konstanten = konstanten
        self.zustand = zustand if zustand is not None else Umschaltzustand()
        self.lose_lastknoten = 0
        """Wie viele Lastknoten in der letzten Auswertung lose hingen (ihre Last wurde verteilt)."""
        self._entlastet: np.ndarray | None = None
        """Lose Lastknoten, die ihre Last abgegeben haben; für die Verformung zählen sie nicht."""

        kette = funktionale.kette
        stelle = _projektion_in(kette)
        self._projektion = kette.stufen[stelle]
        assert isinstance(self._projektion, HeavisideProjektion)
        vorn, hinten = kette.stufen[:stelle], kette.stufen[stelle + 1 :]
        beta = self._projektion.beta
        self._ero_projektion = HeavisideProjektion(beta=beta, eta=konstanten.eta_erodiert)
        self._dil_projektion = HeavisideProjektion(beta=beta, eta=konstanten.eta_dilatiert)
        ohne = [s for s in hinten if not isinstance(s, Ueberhangfilter)]
        filter_stellen = [i for i, s in enumerate(hinten) if isinstance(s, Ueberhangfilter)]
        dichtefilter = [s for s in vorn if isinstance(s, Dichtefilter)]
        if konstanten.b1n_gedruckt_erodieren and filter_stellen and dichtefilter:
            # **Erst drucken, dann erodieren** (28.11.2026): der mittlere Entwurf durch den
            # Ueberhangfilter, das gedruckte Teil dann durch denselben Dichtefilter und die
            # erodierende Projektion. Der Filter laeuft dabei auf derselben Eingabe wie in der
            # mittleren Kette und rechnet nicht neu (`Ueberhangfilter._lauf_zu`).
            bis = filter_stellen[0] + 1
            # Die Stufe der gedruckten Dichte in der erodierten Kette: dort steigen Stuetzbedarf
            # und Zonenstuetze ein (`auswerten`) -- dasselbe Feld wie `rho` der mittleren Kette.
            self._stufe_gedruckt_ero: int | None = len(vorn) + bis
            self.ero = Entwurfskette(
                *vorn,
                self._projektion,
                *hinten[:bis],
                dichtefilter[0],
                self._ero_projektion,
                *hinten[bis:],
            )
        else:
            self._stufe_gedruckt_ero = None
            self.ero = Entwurfskette(*vorn, self._ero_projektion, *hinten)
        self.dil = Entwurfskette(*vorn, self._dil_projektion, *ohne)
        self.dil_exakt = Entwurfskette(*vorn, self._dil_projektion, *hinten)
        self._stufe_dil = stufe_volumen(self.dil)
        self._stufe_dil_exakt = stufe_volumen(self.dil_exakt)

    # ------------------------------------------------------------------ #
    # Umschaltung
    # ------------------------------------------------------------------ #

    def pruefe_umschaltung(self, iteration: int, x: np.ndarray | None = None) -> bool:
        """Vor der Auswertung von `iteration`: Gilt ab hier b1n?

        Einmal umgeschaltet, bleibt es dabei -- es sei denn, mit `x` ist der Lastweg im erodierten
        Entwurf gerissen: dann wird die Umschaltung zurueckgenommen (`zurueckgenommen`) und der Lauf
        rechnet ohne b1n weiter. Geprueft wird vor der Umschaltung nur auf der
        Stufe (`stufe_erreicht`) und nur mit einem bekannten Grauanteil der
        vorigen Iteration.

        **Mit `x` (der Schleife) zusaetzlich der Lastweg:** Ist der Grauanteil klein genug, wird
        der erodierte Entwurf gebildet und geprueft, ob jedes belastete Material an ein Lager
        anschliesst (`lastweg_unterbrochen`, Schwelle `umschalt_zusammenhang`). Wenn nicht,
        waere das System der naechsten Auswertung nicht loesbar (Kopfhalter, 17.11.2026); die
        Umschaltung wartet dann eine Iteration (`Umschaltzustand.verschoben`). Der erodierte
        Entwurf kostet eine Ketten-Vorwaertsrechnung; wird umgeschaltet, nutzt die Auswertung ihn
        gleich wieder. Ohne `x` entscheidet nur der Grauanteil.
        """
        z = self.zustand
        if z.zurueckgenommen is not None:
            return False  # einmal zurueckgenommen, wird nicht wieder umgeschaltet
        if z.umgeschaltet:
            # **Auch nach der Umschaltung wird der Lastweg geprueft** (18.11.2026): Die Erosion
            # kann ihn erst spaeter reissen (Kopfhalter: Umschaltung bei 50, Bruch bei 61). Dann
            # rechnet der Lauf ohne b1n weiter, statt am unloesbaren System abzubrechen.
            if x is not None and not self._lastweg_im_erodierten(x):
                # Nicht mehr dauerhaft zurueck (bis 24.11.2026): Diese Iteration rechnet ohne b1n,
                # die naechste versucht es wieder. Der Entwurf hat dann einen Schritt Zeit, die
                # Verbindung zu verstaerken.
                self.zustand = replace(z, ausgesetzt=z.ausgesetzt + 1, zuletzt_ausgesetzt=True)
                return False
            if z.zuletzt_ausgesetzt:
                self.zustand = replace(z, zuletzt_ausgesetzt=False)
            return True
        if not stufe_erreicht(self.konstanten, iteration) or z.grauanteil_zuletzt is None:
            return False
        grau = z.grauanteil_zuletzt
        kleinster = grau if z.kleinster_grauanteil is None else min(z.kleinster_grauanteil, grau)
        z = replace(z, pruefungen=z.pruefungen + 1, kleinster_grauanteil=kleinster)
        if grau <= self.konstanten.umschalt_grauanteil:
            if x is not None and not self._lastweg_im_erodierten(x):
                z = replace(z, verschoben=z.verschoben + 1)
            else:
                # Die Schranke setzt die erste Auswertung nach Gl. 13.
                z = replace(
                    z, iteration=int(iteration), grauanteil=grau, schranke_dil=None, aufrufe=0
                )
        self.zustand = z
        return z.umgeschaltet

    def lastweg_ok(self, x: np.ndarray) -> bool:
        """Ob b1n an diesem Entwurf auswertbar ist (Lastweg im erodierten Entwurf, mit Toleranz)."""
        return self._lastweg_im_erodierten(x)

    def _lastweg_im_erodierten(self, x: np.ndarray) -> bool:
        """Schliesst im erodierten Entwurf jedes belastete Material an ein Lager an?"""
        f = self.funktionale
        werte = f._pruefe(x)
        self._beta_angleichen()
        d_ero = self.ero.forward(werte)
        schwelle = self.konstanten.umschalt_zusammenhang
        return lastweg_ausreichend(
            d_ero,
            f.operator.gitter,
            f.operator.stuetz_dofs,
            pruefkraefte(f.lastfaelle, d_ero, schwelle),
            schwelle,
            self.konstanten.umschalt_lose_anteil,
        )

    def _kraefte_ohne_lose(self, d_ero: np.ndarray) -> list[np.ndarray]:
        """Die Lasten am erodierten Entwurf; lose Lastknoten geben ihre Last ab (siehe oben)."""
        f = self.funktionale
        kraefte = f.lasten_bei(d_ero)
        schwelle = self.konstanten.umschalt_zusammenhang
        lose, belastet = lose_lastknoten(
            d_ero,
            f.operator.gitter,
            f.operator.stuetz_dofs,
            pruefkraefte(f.lastfaelle, d_ero, schwelle),
            schwelle,
        )
        self.lose_lastknoten = int(lose.size)
        self._entlastet = None
        # Nur wenige: Die Last wandert auf die uebrigen. Viele: unveraendert lassen, der Loeser
        # scheitert dann mit der Ursache (`_fehler_mit_ursache`), und die Umschaltung wird
        # zurueckgenommen.
        if lose.size and lose.size <= self.konstanten.umschalt_lose_anteil * belastet:
            self._entlastet = lose
            return entlaste_lose_knoten(kraefte, lose)
        return kraefte

    def _fehler_mit_ursache(self, fehler: RuntimeError, d_ero: np.ndarray) -> RuntimeError:
        """Der Fehler des Loesers, ergaenzt um die Ursache, wenn Last und Lager getrennt sind."""
        f = self.funktionale
        schwelle = self.konstanten.umschalt_zusammenhang
        nicht_getragen = lastweg_unterbrochen(
            d_ero,
            f.operator.gitter,
            f.operator.stuetz_dofs,
            pruefkraefte(f.lastfaelle, d_ero, schwelle),
            schwelle,
        )
        if nicht_getragen == 0:
            return fehler
        return RuntimeError(
            f"{fehler} Wahrscheinliche Ursache: Im erodierten Entwurf (Dichte über {schwelle:g}) "
            f"hängen {nicht_getragen} Knoten, an denen die Last angreift, an keinem Lager; das "
            "System ist nicht lösbar. Die Stege sind dünner als die Mindestdicke, die das Gitter "
            "auflöst. Abhilfe: eine kleinere Voxelkante wählen (löst die Stege auf) oder die "
            "Mindestdicke ausschalten (dann gilt keine Mindestdicke nach b1n)."
        )

    def merke_grauanteil(self, wert: float) -> None:
        """Der Grauanteil der eben gerechneten Iteration, fuer die naechste Pruefung."""
        self.zustand = replace(self.zustand, grauanteil_zuletzt=float(wert))

    def _schranke(self, v_dil: float, v_int: float, nachfuehren: bool) -> float:
        """V*_dil; mit `nachfuehren` beim ersten Aufruf und dann im Takt gesetzt."""
        z = self.zustand
        if not z.umgeschaltet:
            raise RuntimeError(
                "Die robuste Formulierung wurde vor der Umschaltung ausgewertet; das darf "
                "die Schleife nicht."
            )
        schranke = z.schranke_dil
        if nachfuehren:
            if schranke is None or z.aufrufe % self.konstanten.schranke_alle == 0:
                schranke = schranke_dilatiert(self.ziel, v_dil, v_int)
            self.zustand = replace(z, schranke_dil=schranke, aufrufe=z.aufrufe + 1)
        if schranke is None:
            raise RuntimeError(
                "Die Volumenschranke V*_dil ist noch nicht gesetzt; die erste Auswertung "
                "nach der Umschaltung muss nachführen."
            )
        return schranke

    # ------------------------------------------------------------------ #
    # Auswertung
    # ------------------------------------------------------------------ #

    def _beta_angleichen(self) -> None:
        # Die Schleife setzt beta nur an der mittleren Projektion.
        self._ero_projektion.beta = self._projektion.beta
        self._dil_projektion.beta = self._projektion.beta

    def auswerten(
        self,
        x: np.ndarray,
        strafexponent: float,
        nachfuehren: bool = True,
        *,
        mit_ableitung: bool = True,
    ) -> Iterationswerte:
        """Eine Iteration nach b1n. `mit_ableitung` wie bei `Funktionale.auswerten`.

        Nachgiebigkeit und Festigkeit am erodierten Entwurf aus **einer**
        FE-Loesung; ihre Ableitungen gehen zusammen durch die erodierte Kette.
        Volumen am dilatierten Entwurf ohne Ueberhangfilter, gehalten gegen
        V*_dil (`Iterationswerte.volumenschranke`). Der mittlere Entwurf nur
        vorwaerts: Er liefert die gedruckte Dichte, V_int fuer Gl. 13 und den
        Grauanteil. `nachfuehren` wie bei `Funktionale.auswerten`; zusaetzlich
        steht damit auch V*_dil still (fuer einen Differenzenquotienten).
        """
        f = self.funktionale
        werte = f._pruefe(x)
        self._beta_angleichen()
        gewichte = np.array([lastfall.gewicht for lastfall in f.lastfaelle])
        mitschrift: list = []
        f._mitschrift = mitschrift

        d_ero = self.ero.forward(werte)
        kraefte = self._kraefte_ohne_lose(d_ero)
        try:
            # Der erodierte Entwurf ist der, nach dem optimiert wird: Seine Lösung führt die
            # Kontaktmenge am Bolzen nach (`fem/kontakt.py`).
            ergebnis = f._zustand(d_ero, kraefte, gewichte, strafexponent, nachfuehren)
            loeser, loesungen, c_ero, d_dichte = ergebnis
        except RuntimeError as fehler:
            # Scheitert der Loeser am erodierten Entwurf, ist meist der Lastweg gerissen
            # (Kopfhalter, 17.11.2026, R1): Die Meldung nennt dann Ursache und Abhilfe.
            raise self._fehler_mit_ursache(fehler, d_ero) from fehler
        loeser = als_adjungiert(loeser)
        festigkeit: tuple = ()
        ableitungen: list = []
        if f.bedingungen:
            werte_g, ableitungen = f._festigkeit(
                d_ero, kraefte, strafexponent, nachfuehren, loeser, loesungen
            )
            festigkeit = tuple(werte_g)
        n_fest = len(ableitungen)
        verformung: tuple = ()
        if f.verformungen:
            werte_u, d_u = f._verformung(
                d_ero,
                kraefte,
                strafexponent,
                nachfuehren,
                loeser,
                loesungen,
                ohne=self._entlastet,
            )
            verformung = tuple(werte_u)
            ableitungen = [*ableitungen, *d_u]
        frequenz, d_f = f._frequenz(d_ero, strafexponent, loeser, ohne=self._entlastet)
        if d_f is not None:
            ableitungen = [*ableitungen, d_f]
        auftraege: list[tuple[np.ndarray, int | None]] = [(d_dichte, None)]
        auftraege += [(a, None) for a in ableitungen]
        # **Stuetzbedarf und Zonenstuetze im selben Gang** (Durchsicht 29.11.2026): Mit "erst
        # drucken, dann erodieren" liegt die gedruckte Dichte des mittleren Entwurfs als Stufe in
        # der erodierten Kette; die Ableitung steigt dort ein und spart einen ganzen Gang durch den
        # Ueberhangfilter (Fontblock: 7,0 s je Iteration, bitgleich). Ohne diese Stufe (alte
        # Reihenfolge) geht sie wie bisher durch die mittlere Kette.
        stuetzen: list = [None, None]
        if self._stufe_gedruckt_ero is not None:
            stuetzen = f.stuetzwerte(self.ero.zwischenwert(self._stufe_gedruckt_ero))
            auftraege += [(s[1], self._stufe_gedruckt_ero) for s in stuetzen if s is not None]
        zurueck = self.ero.backward_many(auftraege) if mit_ableitung else [None] * len(auftraege)
        n_alle = len(ableitungen)
        d_festigkeit = tuple(zurueck[1 : 1 + n_fest])
        d_verformung = tuple(zurueck[1 + n_fest : 1 + n_fest + len(verformung)])
        d_frequenz = None if frequenz is None else zurueck[n_alle]
        stuetz_paare = zuordnen(stuetzen, zurueck[1 + n_alle :])

        n = f.n_aktiv
        self.dil.forward(werte)
        v_dil = float(self.dil.zwischenwert(self._stufe_dil).mean())
        d_v_dil = (
            self.dil.backward(np.full(n, 1.0 / n), von_stufe=self._stufe_dil)
            if mit_ableitung
            else None
        )

        dichte = f.kette.forward(werte)
        rho = f.kette.zwischenwert(f._stufe_volumen)
        v_int = float(rho.mean())
        schranke = self._schranke(v_dil, v_int, nachfuehren)
        if self._stufe_gedruckt_ero is None:
            stuetzen = f.stuetzwerte(rho)
            gaenge = [(s[1], f._stufe_volumen) for s in stuetzen if s is not None]
            stuetz_paare = zuordnen(
                stuetzen,
                f.kette.backward_many(gaenge) if gaenge and mit_ableitung else [None] * len(gaenge),
            )
        (stuetzbedarf, d_stuetzbedarf), (zonenstuetze, d_zonenstuetze) = stuetz_paare

        return Iterationswerte(
            nachgiebigkeit=c_ero,
            d_nachgiebigkeit=zurueck[0],
            volumenanteil=v_dil,
            d_volumenanteil=d_v_dil,
            dichte=dichte,
            grauanteil=grauanteil(rho),
            festigkeit=festigkeit,
            d_festigkeit=d_festigkeit,
            verformung=verformung,
            d_verformung=d_verformung,
            frequenz=frequenz,
            d_frequenz=d_frequenz,
            loesungen=tuple(mitschrift),
            volumenschranke=schranke,
            volumen_gedruckt=v_int,
            stuetzbedarf=stuetzbedarf,
            d_stuetzbedarf=d_stuetzbedarf,
            zonenstuetze=zonenstuetze,
            d_zonenstuetze=d_zonenstuetze,
        )

    def volumen_dilatiert_exakt(self, x: np.ndarray) -> float:
        """Volumen am dilatierten Entwurf **mit** Ueberhangfilter, nur vorwaerts.

        Nicht in der Schleife: Der Ueberhangfilter kostet bei 1 mm rund 8 s je
        Iteration; gebraucht wird der Wert nur zum Ausweisen [A: Naeherung
        gemessen -0,3 % bis +0,02 % am Beispielbauteil].
        """
        self._beta_angleichen()
        self.dil_exakt.forward(self.funktionale._pruefe(x))
        return float(self.dil_exakt.zwischenwert(self._stufe_dil_exakt).mean())

    def abschluss(
        self, x: np.ndarray, strafexponent: float, werte: Iterationswerte
    ) -> RobusterAbschluss:
        """Die Zahlen fuer den Bericht nach der letzten Auswertung `werte` an `x`.

        Die Nachgiebigkeit des gedruckten Entwurfs kostet **eine** FE-Loesung.
        Sie startet bei einer Kopie des Warmstartgedaechtnisses, damit der Zustand des Laufs
        danach derselbe ist wie vorher.
        """
        if werte.volumenschranke is None or werte.volumen_gedruckt is None:
            raise ValueError("Der Abschluss braucht eine Auswertung nach b1n.")
        f = self.funktionale
        kraefte = f.lasten_bei(werte.dichte)
        gewichte = np.array([lastfall.gewicht for lastfall in f.lastfaelle])
        eigen, eigene_schrift = f.warmstart, f._mitschrift
        # **Mit einer Kopie des Gedaechtnisses** (29.11.2026): Die Loesung am erodierten Entwurf
        # ist ein guter Startwert fuer den gedruckten; die Kopie laesst den Zustand des Laufs
        # unberuehrt. Kalt kostete die Loesung am Fontblock 26 s.
        kopie = None if eigen is None else Warmstart.aus_feldern(eigen.felder())
        f.warmstart, f._mitschrift = kopie, []
        try:
            _, _, c_mitte, _ = f._zustand(
                werte.dichte, kraefte, gewichte, strafexponent, nachfuehren=False
            )
        finally:
            f.warmstart, f._mitschrift = eigen, eigene_schrift
        return RobusterAbschluss(
            nachgiebigkeit_erodiert=float(werte.nachgiebigkeit),
            nachgiebigkeit_gedruckt=float(c_mitte),
            v_int=float(werte.volumen_gedruckt),
            v_dil=float(werte.volumenanteil),
            v_dil_exakt=self.volumen_dilatiert_exakt(x),
            schranke_dil=float(werte.volumenschranke),
        )
