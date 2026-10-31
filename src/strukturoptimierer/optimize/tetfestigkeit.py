"""Festigkeit und adjungierte Ableitung auf dem Tetraedernetz.

Die Dichte wird an denselben vier Stützpunkten entspannt wie bei der
Steifigkeitsmittelung. Zustand und Adjungierte verwenden dieselbe Matrix.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from strukturoptimierer.design.tetabbildung import Tetabbildung
from strukturoptimierer.fem.operator import simp_skalierung
from strukturoptimierer.fem.tetoperator import TetOperator
from strukturoptimierer.strength.bedingung import Bedingungswert, Festigkeitsbedingung
from strukturoptimierer.strength.sensitivitaet import ANTEILE, _ableitung_der_spannungsskalierung
from strukturoptimierer.strength.spannung import SPANNUNGSEXPONENT


def tetfestigkeit_und_ableitung(
    operator: TetOperator,
    abbildung: Tetabbildung,
    dichte: np.ndarray,
    kraefte: Sequence[np.ndarray],
    bedingungen: Sequence[Festigkeitsbedingung],
    *,
    e_min: float = 1e-9,
    strafexponent: float = 3.0,
    spannungsexponent: float = SPANNUNGSEXPONENT,
    nachfuehren: bool = True,
    loeser=None,
    loesungen: Sequence[np.ndarray] | None = None,
    nur: str = "beide",
    warmstart=None,
) -> tuple[list[Bedingungswert], list[np.ndarray]]:
    """Wert und Ableitung jeder Festigkeitsbedingung bis auf die Voxel."""
    if nur not in ANTEILE:
        raise ValueError(f"`nur` muss eines von {ANTEILE} sein, angegeben ist '{nur}'.")
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    if rho.size != abbildung.gitter.nel:
        raise ValueError(f"Die Dichte braucht {abbildung.gitter.nel} Werte.")
    lasten = [np.asarray(f, dtype=np.float64).ravel() for f in kraefte]
    if len(bedingungen) != len(lasten):
        raise ValueError("Je Lastfall gehört genau eine Festigkeitsbedingung.")

    rho_punkte = abbildung.vorwaerts(rho)
    s_punkte = simp_skalierung(rho_punkte, e_min=e_min, strafexponent=strafexponent)
    if loeser is None:
        from strukturoptimierer.fem.loeser import Vorkonditionierer, starrkoerpermoden

        vor = Vorkonditionierer(starrkoerpermoden(operator.dof_orte[::3]))
        loeser = vor.fuer(operator.zusammenbauen(abbildung.mittel(s_punkte)))
    if loesungen is None:
        loesungen = [loeser.solve(f) for f in lasten]
    elif len(loesungen) != len(lasten):
        raise ValueError("Die Zahl der Lösungen passt nicht zu den Lastfällen.")

    rho_q = np.clip(rho_punkte, 0.0, 1.0)
    s_spannung = rho_q**spannungsexponent
    d_s_spannung = _ableitung_der_spannungsskalierung(rho_q, spannungsexponent)
    with np.errstate(divide="ignore", invalid="ignore"):
        d_s_steif = strafexponent * rho_punkte ** (strafexponent - 1.0) * (1.0 - e_min)
    d_s_steif = np.where(np.isfinite(d_s_steif), d_s_steif, 0.0)

    werte: list[Bedingungswert] = []
    ableitungen: list[np.ndarray] = []
    for nummer, (bedingung, u) in enumerate(zip(bedingungen, loesungen, strict=True)):
        roh = operator.spannungen(u)
        wert = bedingung.auswerten(
            (s_spannung[..., None] * roh).mean(axis=1), nachfuehren=nachfuehren
        )
        d_sigma = wert.ableitung
        ableitung = np.zeros(rho_punkte.shape, dtype=np.float64)

        if nur in ("beide", "unmittelbar"):
            ableitung += np.einsum("mk,mpk,mp->mp", d_sigma, roh, d_s_spannung) / 4.0

        if nur in ("beide", "mittelbar"):
            dg_du = operator.spannungen_rueckwaerts(d_sigma, s_spannung)
            lam = loeser.solve(
                -dg_du,
                start=None if warmstart is None else warmstart.start("adjungiert", nummer),
            )
            if warmstart is not None:
                warmstart.merke("adjungiert", nummer, lam)
            ableitung += d_s_steif * abbildung.mittel_rueckwaerts(operator.elementenergie(lam, u))

        werte.append(wert)
        ableitungen.append(abbildung.rueckwaerts(ableitung))
    return werte, ableitungen
