# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die niedrigste Resonanzfrequenz als Bedingung der Optimierung (Nutzer, 31.12.2026).

Mit K φ_i = λ_i M φ_i, φ_i^T M φ_i = 1 und der verlangten Frequenz f*, λ* = (2π f*)², gilt

    G = (Σ_i (λ*/λ_i)^P)^(1/P) <= 1

über die `ANZAHL` tiefsten Schwingungen. Die P-Norm steht für den größten Wert und bleibt
ableitbar, auch wenn zwei Frequenzen zusammenfallen (dann ist jede für sich es nicht mehr); sie
liegt nie darunter, G <= 1 heißt also immer λ_1 >= λ*. Die Ableitung braucht keine adjungierte
Lösung: dλ_i/dρ_e = s'(ρ_e) φ_e^T K_e,0 φ_e − λ_i φ_e^T (dM_e/dρ_e) φ_e.

**Masse.** Je Element ρ_e · Dichte · Volumen, zu gleichen Teilen auf seine acht Knoten. Unter
`DUENN` sinkt sie mit ρ^6 statt mit ρ: Sonst sind fast leere Elemente im Verhältnis zu ihrer
Steifigkeit (ρ³) schwer, und die tiefsten Schwingungen wären solche der Luft.

**Verfahren.** Unterraumiteration mit dem Löser der Iteration: Y = K⁻¹ M X, danach das kleine
Eigenwertproblem in span(Y). Von einem Entwurfsschritt zum nächsten ändern sich die Formen wenig;
mit gemerkten Formen genügt ein Durchgang, ohne sie wird bis `GENAU` gerechnet.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from voxwerk.core.frequenz import Punktmasse
from voxwerk.fem.lasten import knotenkraefte
from voxwerk.fem.loeser import Warmstart
from voxwerk.fem.operator import FEOperator

ANZAHL = 4
P_FREQUENZ = 8
DUENN = 0.1
GENAU = 1e-10
DURCHGAENGE_MAX = 60
KEIM = 20261231
MARKE = "frequenz"


@dataclass(frozen=True)
class Frequenzwert:
    """Was eine Auswertung der Bedingung liefert."""

    wert: float
    """`G`, die Grenze ist 1."""
    frequenzen_Hz: tuple[float, ...]
    verlangt_Hz: float

    @property
    def niedrigste_Hz(self) -> float:  # noqa: N802 -- Einheit im Namen
        return self.frequenzen_Hz[0]


def massenfaktor(rho: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Anteil der vollen Masse je Element und seine Ableitung nach der Dichte."""
    r = np.asarray(rho, dtype=np.float64).ravel()
    duenn = r < DUENN
    c = DUENN**-5
    return np.where(duenn, c * r**6, r), np.where(duenn, 6.0 * c * r**5, 1.0)


class Frequenzbedingung:
    """Die Bedingung mit allem, was sie über das Bauteil wissen muss; ohne eigenen Zustand."""

    def __init__(
        self,
        verlangt_Hz: float,
        dichte_t_mm3: float,
        elementvolumen_mm3: float,
        punktmassen: Sequence[Punktmasse] = (),
    ) -> None:
        if not math.isfinite(verlangt_Hz) or verlangt_Hz <= 0.0:
            raise ValueError(
                f"Die verlangte Frequenz muss positiv sein, angegeben ist {verlangt_Hz}."
            )
        self.verlangt_Hz = float(verlangt_Hz)
        self.elementmasse_t = float(dichte_t_mm3) * float(elementvolumen_mm3)
        self.punktmassen = tuple(punktmassen)
        self._verteilungen: dict[bytes, list[tuple[float, np.ndarray, np.ndarray]]] = {}

    def _verteilung(
        self, operator: FEOperator, ohne: np.ndarray | None
    ) -> list[tuple[float, np.ndarray, np.ndarray]]:
        """Je Punktmasse Masse, Freiheitsgrade und D: die Last einer Einheitskraft in ihrem
        Schwerpunkt, verteilt wie die statische. `ohne`: Knoten, die im erodierten Entwurf lose
        sind; eine Masse daran schwänge fast ohne Steifigkeit."""
        lose = np.empty(0, dtype=np.int64) if ohne is None else np.asarray(ohne, dtype=np.int64)
        schluessel = lose.tobytes()
        if schluessel not in self._verteilungen:
            orte = operator.knotenkoordinaten()
            liste = []
            for m in self.punktmassen:
                knoten = np.setdiff1d(m.knoten, lose)
                if knoten.size < 3:
                    knoten = np.asarray(m.knoten)
                spalten = [
                    _einheitslast(orte[knoten], e, m.schwerpunkt_mm).ravel() for e in np.eye(3)
                ]
                dofs = (3 * knoten[:, None] + np.arange(3)).ravel()
                liste.append((m.masse_t, dofs, np.column_stack(spalten)))
            self._verteilungen = {schluessel: liste}  # nur die zuletzt gebrauchte
        return self._verteilungen[schluessel]

    def auswerten(
        self,
        operator: FEOperator,
        dichte: np.ndarray,
        loeser,
        *,
        e_min: float,
        strafexponent: float,
        warmstart: Warmstart | None = None,
        ohne: np.ndarray | None = None,
    ) -> tuple[Frequenzwert, np.ndarray]:
        """Wert und Ableitung nach der Dichte; `loeser` ist der fertige Löser dieser Dichte."""
        rho = np.asarray(dichte, dtype=np.float64).ravel()
        dofs = operator.dofzuordnung
        faktor, d_faktor = massenfaktor(rho)
        je_knoten = self.elementmasse_t / 8.0
        # Je Knoten genügt eine der drei Richtungen (die ersten Freiheitsgrade seiner Elemente).
        summe = np.bincount(
            dofs[:, ::3].ravel() // 3, np.repeat(je_knoten * faktor, 8), operator.ndof // 3
        )
        diagonale = np.repeat(summe, 3)
        verteilung = self._verteilung(operator, ohne)

        def masse(x: np.ndarray) -> np.ndarray:
            y = diagonale * x
            for m, stellen, d in verteilung:
                y[stellen] += d @ (m * (d.T @ x[stellen]))
            return operator.sperre(y)

        gemerkt = None
        if warmstart is not None:
            gemerkt = [warmstart.start(MARKE, i) for i in range(ANZAHL)]
            if any(y is None for y in gemerkt):
                gemerkt = None
        # y ist X/λ, X auf M = 1: aus y folgt M X, und y ist zugleich der Startwert für K⁻¹ M X.
        if gemerkt is None:
            zufall = np.random.default_rng(KEIM)
            y = np.stack(
                [operator.sperre(zufall.normal(size=operator.ndof)) for _ in range(ANZAHL)]
            )
        else:
            y = np.stack(gemerkt)
        rauschen = gemerkt is None
        my = np.stack([masse(v) for v in y])
        lam: np.ndarray | None = None
        for _ in range(DURCHGAENGE_MAX):
            laengen = np.sqrt(np.einsum("ij,ij->i", y, my))
            b = my / laengen[:, None]
            z = np.stack(
                [
                    loeser.solve(b_i, start=None if rauschen else y_i)
                    for b_i, y_i in zip(b, y, strict=True)
                ]
            )
            rauschen = False
            mz = np.stack([masse(v) for v in z])
            a = z @ b.T  # Z^T K Z = Z^T M X
            c = np.linalg.cholesky(_symmetrisch(z @ mz.T))
            ci = np.linalg.inv(c)
            neu, v = np.linalg.eigh(ci @ _symmetrisch(a) @ ci.T)
            drehung = v.T @ ci
            formen, m_formen = drehung @ z, drehung @ mz
            y, my = formen / neu[:, None], m_formen / neu[:, None]
            fertig = gemerkt is not None or (
                lam is not None and bool(np.all(np.abs(neu / lam - 1.0)[:2] <= GENAU))
            )
            lam = neu
            if fertig:
                break
        assert lam is not None
        if warmstart is not None:
            for i, v_i in enumerate(y):
                warmstart.merke(MARKE, i, v_i)

        verhaeltnis = (2.0 * math.pi * self.verlangt_Hz) ** 2 / lam
        hoechstes = float(verhaeltnis.max())  # die Potenz bleibt so im Zahlenbereich
        norm = float(((verhaeltnis / hoechstes) ** P_FREQUENZ).sum() ** (1.0 / P_FREQUENZ))
        wert = hoechstes * norm
        d_s = strafexponent * rho ** (strafexponent - 1.0) * (1.0 - e_min)
        ableitung = np.zeros_like(rho)
        for v_i, lam_i, phi in zip(verhaeltnis, lam, formen, strict=True):
            bewegung = np.einsum("ij,ij->i", phi[dofs], phi[dofs])
            d_lam = d_s * operator.elementenergie(phi) - lam_i * je_knoten * d_faktor * bewegung
            ableitung -= wert * (v_i / wert) ** P_FREQUENZ / lam_i * d_lam
        frequenzen = tuple(float(f) for f in np.sqrt(lam) / (2.0 * math.pi))
        return Frequenzwert(wert, frequenzen, self.verlangt_Hz), ableitung


def _einheitslast(orte: np.ndarray, richtung: np.ndarray, punkt: np.ndarray) -> np.ndarray:
    """Eine Kraft 1 N im Punkt, auf die Knoten verteilt; Form (n, 3)."""
    kraft = tuple(float(w) for w in richtung)
    try:
        return knotenkraefte(orte, kraft_N=kraft, angriffspunkt=tuple(punkt))
    except ValueError:
        # Knoten auf einer Linie halten die Masse um diese Linie nicht; der Hebelarm entfällt.
        return knotenkraefte(orte, kraft_N=kraft)


def _symmetrisch(a: np.ndarray) -> np.ndarray:
    return 0.5 * (a + a.T)
