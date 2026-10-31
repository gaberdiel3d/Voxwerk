"""Isolierter MTOP-Versuch: feiner Entwurf, grobe Voxel-FE-Rechnung."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import scipy.sparse as sp

from strukturoptimierer.core.problem import Aufgabe, Gitter, Lastfall, Zonen
from strukturoptimierer.design.stufen import Entwurfskette
from strukturoptimierer.fem.loeser import SUCHTOLERANZ, Warmstart
from strukturoptimierer.fem.operator import FEOperator
from strukturoptimierer.material import steifigkeit
from strukturoptimierer.optimize.funktionale import Funktionale
from strukturoptimierer.optimize.lauf import baue_entwurfskette, baue_festigkeitsbedingungen
from strukturoptimierer.strength.bedingung import Bedingungswert, Festigkeitsbedingung


def _achsenabbildung(fein: Gitter, grob: Gitter, achse: int) -> sp.csr_matrix:
    zeilen: list[int] = []
    spalten: list[int] = []
    werte: list[float] = []
    for grob_index in range(grob.abmessungen[achse]):
        grob_anfang = grob.ursprung_mm[achse] + grob_index * grob.h_mm
        grob_ende = grob_anfang + grob.h_mm
        fein_anfang = max(
            0,
            int(np.floor((grob_anfang - fein.ursprung_mm[achse]) / fein.h_mm)) - 1,
        )
        fein_ende = min(
            fein.abmessungen[achse] - 1,
            int(np.ceil((grob_ende - fein.ursprung_mm[achse]) / fein.h_mm)),
        )
        ueberlappungen: list[tuple[int, float]] = []
        for fein_index in range(fein_anfang, fein_ende + 1):
            anfang = fein.ursprung_mm[achse] + fein_index * fein.h_mm
            ende = anfang + fein.h_mm
            laenge = min(grob_ende, ende) - max(grob_anfang, anfang)
            if laenge > 0.0:
                ueberlappungen.append((fein_index, laenge))
        for fein_index, laenge in ueberlappungen:
            zeilen.append(grob_index)
            spalten.append(fein_index)
            werte.append(laenge / grob.h_mm)
    return sp.coo_matrix(
        (
            np.asarray(werte, dtype=np.float64),
            (np.asarray(zeilen, dtype=np.int64), np.asarray(spalten, dtype=np.int64)),
        ),
        shape=(grob.abmessungen[achse], fein.abmessungen[achse]),
    ).tocsr()


class Volumenabbildung:
    """Volumenmittelung fein nach grob und ihre exakte Transponierte."""

    def __init__(self, fein: Gitter, grob: Gitter) -> None:
        self.fein = fein
        self.grob = grob
        x = _achsenabbildung(fein, grob, 0)
        y = _achsenabbildung(fein, grob, 1)
        z = _achsenabbildung(fein, grob, 2)
        self.matrix = sp.kron(z, sp.kron(y, x, format="csr"), format="csr")

    def _feld(self, werte: np.ndarray, gitter: Gitter) -> np.ndarray:
        feld = np.asarray(werte, dtype=np.float64).ravel()
        if feld.size != gitter.nel:
            raise ValueError(
                f"Das Feld muss {gitter.nel} Elemente haben, angegeben sind {feld.size}."
            )
        return feld

    def vorwaerts(self, dichte: np.ndarray) -> np.ndarray:
        return np.asarray(self.matrix @ self._feld(dichte, self.fein))

    def rueckwaerts(self, gradient: np.ndarray) -> np.ndarray:
        return np.asarray(self.matrix.T @ self._feld(gradient, self.grob))


class MTOPFunktionale(Funktionale):
    """Funktionale mit feiner Entwurfskette und grobem FE-Operator."""

    def __init__(
        self,
        zonen_fein: Zonen,
        zonen_grob: Zonen,
        kette: Entwurfskette,
        operator: FEOperator,
        lastfaelle: Sequence[Lastfall],
        abbildung: Volumenabbildung,
        e_min: float = 1e-9,
        verfahren: str = "automatisch",
        bedingungen: Sequence[Festigkeitsbedingung] | None = None,
        toleranz: float | None = None,
        warmstart: Warmstart | None = None,
        hierarchie_halten: bool = False,
    ) -> None:
        super().__init__(
            zonen_grob,
            kette,
            operator,
            lastfaelle,
            e_min=e_min,
            verfahren=verfahren,
            bedingungen=bedingungen,
            toleranz=toleranz,
            warmstart=warmstart,
            hierarchie_halten=hierarchie_halten,
        )
        self.zonen = zonen_fein
        self.abbildung = abbildung

    def _zustand(
        self,
        dichte: np.ndarray,
        kraefte: list[np.ndarray],
        gewichte: np.ndarray,
        strafexponent: float,
    ) -> tuple[object, list[np.ndarray], float, np.ndarray]:
        grob = self.abbildung.vorwaerts(dichte)
        loeser, loesungen, nachgiebigkeit, d_grob = super()._zustand(
            grob, kraefte, gewichte, strafexponent
        )
        return loeser, loesungen, nachgiebigkeit, self.abbildung.rueckwaerts(d_grob)

    def _festigkeit(
        self,
        dichte: np.ndarray,
        kraefte: list[np.ndarray],
        strafexponent: float,
        nachfuehren: bool,
        loeser: object,
        loesungen: list[np.ndarray],
    ) -> tuple[list[Bedingungswert], list[np.ndarray]]:
        werte, ableitungen = super()._festigkeit(  # type: ignore[no-untyped-call]
            self.abbildung.vorwaerts(dichte),
            kraefte,
            strafexponent,
            nachfuehren,
            loeser,
            loesungen,
        )
        return werte, [self.abbildung.rueckwaerts(a) for a in ableitungen]


def baue_mtop_funktionale(
    fein: Aufgabe,
    grob: Aufgabe,
    kette: Entwurfskette | None = None,
    verfahren: str = "automatisch",
    e_min: float = 1e-9,
    mit_festigkeit: bool = False,
    suche_grob: bool = False,
    warmstart: bool = False,
    warmstartvektoren: Warmstart | None = None,
    hierarchie_halten: bool = False,
) -> MTOPFunktionale:
    """Baut den isolierten Versuch, ohne den produktiven Lauf zu veraendern."""
    operator = FEOperator(grob.gitter, steifigkeit(grob.material.steifigkeit), grob.gesperrte_dofs)
    return MTOPFunktionale(
        fein.zonen,
        grob.zonen,
        kette if kette is not None else baue_entwurfskette(fein),
        operator,
        grob.lastfaelle,
        Volumenabbildung(fein.gitter, grob.gitter),
        e_min=e_min,
        verfahren=verfahren,
        bedingungen=baue_festigkeitsbedingungen(grob) if mit_festigkeit else None,
        toleranz=SUCHTOLERANZ if suche_grob else None,
        warmstart=(warmstartvektoren or Warmstart()) if warmstart else None,
        hierarchie_halten=hierarchie_halten,
    )
