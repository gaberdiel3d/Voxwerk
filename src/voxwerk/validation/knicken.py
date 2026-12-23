# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Knicken am Tetraedernetz des Nachweises.

Gesucht ist je Lastfall der **Knickfaktor** λ: das Vielfache seiner Lasten, bei dem das Bauteil
seitlich ausweichen kann, (K + λ K_σ) φ = 0. K_σ ist die Spannungssteifigkeit aus den Spannungen des
Lastfalls. Gerechnet wird am geraden Bauteil und linear; ein krummes knickt früher.
Regel: docs/konzept.md, Abschnitt „Nachweis“.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np

FAKTOR_GRENZE = 1.0
"""Darunter knickt das Bauteil unter der angegebenen Last: beanstandet."""

FAKTOR_HINWEIS = 3.0
"""Darunter steht ein Hinweis, kein Mangel (Nutzer, 22.12.2026). [A]: eine Vorsichtsgrenze für nicht
ganz gerade Druckteile, kein Datenblattwert."""

FAKTOR_OFFEN = 100.0
"""Darüber wird nicht weitergerechnet; angezeigt wird dann `OFFEN_TEXT`."""

OFFEN_TEXT = "über 100"

LOESERTOLERANZ = 1e-6
"""CG-Toleranz je Lösung. K q wird aus den rechten Seiten fortgeschrieben, nicht neu gerechnet;
deshalb enger als bei den Resonanzfrequenzen."""

FORMTOLERANZ = 1e-3
"""Residuum relativ zum Eigenwert; der Fehler des Faktors ist etwa das Quadrat."""

BLOCK = 2
"""Quadratische Streben haben je Faktor zwei Knickformen."""

KEIM = 20261222
LOESUNGEN_MAX = 90
MINDESTVEKTOREN = 12
"""So groß muss der Unterraum sein, bevor „über 100“ gilt."""

ELEMENTBLOCK = 20_000


@dataclass(frozen=True)
class Knickfall:
    """Der kleinste Knickfaktor eines Lastfalls."""

    lastfall: str
    faktor: float | None
    """None: über `FAKTOR_OFFEN`."""
    ort_mm: tuple[float, float, float] | None = None
    """Wo das Bauteil am stärksten ausweicht (CAD); None ohne Knickform."""


@dataclass(frozen=True)
class Knickbefund:
    """Was der Bericht über das Knicken sagt."""

    faelle: tuple[Knickfall, ...] = ()
    loesungen: int = 0
    sekunden: float = 0.0
    hinweis: str = ""
    """Warum es keine Faktoren gibt; leer: gerechnet."""

    @property
    def kleinster(self) -> Knickfall | None:
        """Der Lastfall mit dem kleinsten Faktor; None, wenn nichts gerechnet ist."""
        return min(
            self.faelle, key=lambda f: np.inf if f.faktor is None else f.faktor, default=None
        )


class Spannungssteifigkeit:
    """K_σ x ohne gespeicherte Matrix: u^T K_σ v = ∫ σ_ij (∂_i u_k) (∂_j v_k) dV.

    Je Tetraeder und Punkt liegt nur w |J| J⁻¹ σ J⁻ᵀ. Die Punktregel ist bis Grad 3 genau; mehr hat
    der Integrand bei quadratischen Ansätzen und geraden Kanten nicht.
    """

    def __init__(self, basis: Any, verschiebung: np.ndarray, c_matrix: np.ndarray) -> None:
        from skfem.quadrature import get_quadrature

        x, w = get_quadrature(basis.elem.refdom, 3)
        skalar = basis.elem.elem
        g = np.stack([np.asarray(skalar.lbasis(x, i)[1]) for i in range(basis.Nbfun // 3)])
        # (Ansatzfunktionen, Punkte * Richtungen)
        self._g = np.ascontiguousarray(g.transpose(0, 2, 1).reshape(len(g), -1))
        self._punktzahl = len(w)
        self._punkte = np.ascontiguousarray(np.asarray(basis.dofs.element_dofs)[::3].T // 3)
        self._anzahl = basis.N // 3
        ecken = np.asarray(basis.mesh.p.T)[np.asarray(basis.mesh.t.T)]
        jacobi = (ecken[:, 1:] - ecken[:, :1]).transpose(0, 2, 1)  # Spalten: Kanten
        self._t = np.empty((len(ecken), len(w), 3, 3))
        u = np.asarray(verschiebung, dtype=np.float64).reshape(-1, 3)
        c = np.asarray(c_matrix, dtype=np.float64)
        for teil in self._bloecke():
            inv = np.linalg.inv(jacobi[teil])[:, None]
            du = self._gradient(u[self._punkte[teil]]) @ inv  # du[k, i] = ∂u_k / ∂x_i
            eps = np.stack(
                [
                    du[..., 0, 0],
                    du[..., 1, 1],
                    du[..., 2, 2],
                    du[..., 1, 2] + du[..., 2, 1],
                    du[..., 0, 2] + du[..., 2, 0],
                    du[..., 0, 1] + du[..., 1, 0],
                ],
                axis=-1,
            )
            s = eps @ c.T
            sigma = s[..., [0, 5, 4, 5, 1, 3, 4, 3, 2]].reshape(*s.shape[:-1], 3, 3)
            gewicht = np.abs(np.linalg.det(jacobi[teil]))[:, None] * w
            self._t[teil] = gewicht[..., None, None] * (inv @ sigma @ inv.transpose(0, 1, 3, 2))

    def _bloecke(self) -> list[slice]:
        return [
            slice(a, min(a + ELEMENTBLOCK, len(self._punkte)))
            for a in range(0, len(self._punkte), ELEMENTBLOCK)
        ]

    def _gradient(self, werte: np.ndarray) -> np.ndarray:
        """Gradienten auf dem Referenztetraeder, Form (Elemente, Punkte, 3, 3)."""
        roh = werte.transpose(0, 2, 1) @ self._g
        return roh.reshape(len(werte), 3, self._punktzahl, 3).transpose(0, 2, 1, 3)

    def __matmul__(self, x: np.ndarray) -> np.ndarray:
        feld = np.asarray(x, dtype=np.float64).reshape(-1, 3)
        y = np.zeros_like(feld)
        for teil in self._bloecke():
            punkte = self._punkte[teil]
            h = self._gradient(feld[punkte]) @ self._t[teil]
            zurueck = h.transpose(0, 2, 1, 3).reshape(len(punkte), 3, -1) @ self._g.T
            for d in range(3):
                y[:, d] += np.bincount(
                    punkte.ravel(), weights=zurueck[:, d].ravel(), minlength=self._anzahl
                )
        return y.ravel()


def kleinster_faktor(
    loese: Callable[[np.ndarray], np.ndarray], k_sigma: Any, n: int
) -> tuple[float | None, np.ndarray | None, int]:
    """Kleinstes positives λ mit seiner Form und die Zahl der Lösungen; None: über `FAKTOR_OFFEN`.

    Block-Lanczos für −K⁻¹ K_σ φ = μ φ mit μ = 1 / λ im Skalarprodukt von K. K_σ ist indefinit,
    deshalb nicht umgekehrt; gesucht ist das größte μ. Negative μ gehören zur umgekehrten Last.

    Raises:
        RuntimeError: wenn der Faktor nach der Höchstzahl an Lösungen nicht feststeht.
    """
    zufall = np.random.default_rng(KEIM)
    v: list[np.ndarray] = []
    kv: list[np.ndarray] = []
    h = np.zeros((LOESUNGEN_MAX + 2 * BLOCK, LOESUNGEN_MAX + 2 * BLOCK))
    loesungen = 0

    def nimm_auf(f: np.ndarray) -> tuple[np.ndarray, float]:
        """K⁻¹ f gegen alle v; der normierte Rest kommt dazu, falls etwas übrig bleibt."""
        nonlocal loesungen
        w, kw = loese(f), f
        loesungen += 1
        anteile = np.zeros(len(v))
        laenge = float(np.sqrt(max(w @ kw, 0.0)))
        for _ in range(2):
            for i, (q, kq) in enumerate(zip(v, kv, strict=True)):
                a = float(kq @ w)
                anteile[i] += a
                w = w - a * q
                kw = kw - a * kq
        rest = float(np.sqrt(max(w @ kw, 0.0)))
        if rest <= 1e-9 * laenge or rest == 0.0:
            return anteile, 0.0
        v.append(w / rest)
        kv.append(kw / rest)
        return anteile, rest

    block: list[int] = []
    for _ in range(BLOCK):
        if nimm_auf(zufall.normal(size=n))[1] > 0.0:
            block.append(len(v) - 1)
    if not v:
        raise RuntimeError("Für das Knicken ist kein freier Punkt da.")
    gerechnet = 0
    while True:
        neu: list[int] = []
        for j in block:
            vorher = len(v)
            anteile, rest = nimm_auf(-(k_sigma @ v[j]))
            h[:vorher, j] = anteile
            if rest > 0.0:
                h[vorher, j] = rest
                neu.append(vorher)
        gerechnet += len(block)
        t = h[:gerechnet, :gerechnet]
        werte, s = np.linalg.eigh(0.5 * (t + t.T))
        mu, z = float(werte[-1]), s[:, -1]
        residuum = float(np.linalg.norm(h[gerechnet : len(v), :gerechnet] @ z))
        weit_weg = gerechnet >= MINDESTVEKTOREN and mu + residuum < 1.0 / FAKTOR_OFFEN
        if weit_weg or not neu and mu < 1.0 / FAKTOR_OFFEN:
            return None, None, loesungen
        if not neu or (mu > 0.0 and residuum <= FORMTOLERANZ * mu):
            break
        if loesungen >= LOESUNGEN_MAX:
            raise RuntimeError(f"Der Knickfaktor stand nach {loesungen} Lösungen noch nicht fest.")
        block = neu
    if mu < 1.0 / FAKTOR_OFFEN:
        return None, None, loesungen
    form = z @ np.stack(v[:gerechnet])
    return 1.0 / mu, form / np.linalg.norm(form.reshape(-1, 3), axis=1).max(), loesungen


def rechne_knicken(
    basis: Any,
    c_matrix: np.ndarray,
    verschiebung: np.ndarray,
    gesperrt: np.ndarray,
    *,
    federn: Any | None = None,
    schraeg: tuple[np.ndarray, np.ndarray] | None = None,
    vorrat: dict[str, Any] | None = None,
) -> tuple[float | None, np.ndarray | None, int]:
    """Knickfaktor und Knickform (Druckkoordinaten, größter Ausschlag 1) zu einer gelösten Last.

    `verschiebung`: die Lösung des Lastfalls mit denselben Lagern. `vorrat`: der Aufbau des
    iterativen Lösers dazu (`loese_tetraeder_mehrere`); leer oder None: hier neu gebaut.
    """
    from voxwerk.validation.tetraeder_fe import loese_tetraeder_mehrere

    aufbau: dict[str, Any] = {} if vorrat is None else vorrat

    def loese(f: np.ndarray) -> np.ndarray:
        return loese_tetraeder_mehrere(
            basis,
            c_matrix,
            gesperrt,
            [f],
            loeser="iterativ",
            federn=federn,
            schraeg=schraeg,
            toleranz=LOESERTOLERANZ,
            vorrat=aufbau,
        )[0].verschiebung

    return kleinster_faktor(
        loese, Spannungssteifigkeit(basis, verschiebung, c_matrix), int(basis.N)
    )
