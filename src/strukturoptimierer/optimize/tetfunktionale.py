"""Die Optimierung mit Entwurf auf Voxeln und FE auf Tetraedern.

Versuchszweig `versuch/tetraeder`, Variante B. Die Entwurfsvariablen, die
Dichtekette und der Überhangfilter bleiben auf dem Voxelgitter -- der Filter
rechnet in Schichten und braucht ein strukturiertes Gitter. Nur die
FE-Rechnung läuft auf einem körperangepassten Tetraedernetz.

Gemessen (`spikes/tet_genauigkeit.py`, Kragbalken): Tetraeder mit
quadratischen Ansätzen bei 3 mm sind in der Nachgiebigkeit genauer als das
Voxelgitter bei 1 mm (-0,5 gegen -0,75 Prozent) und in der Spannung deutlich
(+3,4 gegen -8,3 Prozent), mit einem Drittel der Freiheitsgrade.

**Was ersetzt wird:** die Zustandsgleichung und die Nachgiebigkeit
(`Funktionale._zustand`) sowie Spannungen und Adjungierte der Festigkeit
(`Funktionale._festigkeit`). Alles andere -- Kette vorwärts und rückwärts,
Volumen, Grauanteil -- ist dieselbe Klasse.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from strukturoptimierer.core.problem import Aufgabe, Lastfall, Zonen
from strukturoptimierer.design.stufen import Entwurfskette
from strukturoptimierer.design.tetabbildung import Tetabbildung
from strukturoptimierer.fem.loeser import (
    STANDARD_TOLERANZ,
    Vorkonditionierer,
    Warmstart,
    starrkoerpermoden,
)
from strukturoptimierer.fem.operator import simp_skalierung
from strukturoptimierer.fem.tetoperator import TetOperator
from strukturoptimierer.optimize.funktionale import Funktionale


@dataclass(frozen=True)
class _Entwurfshuelle:
    """Was `Funktionale.__init__` vom Operator prüft: Elementzahl und Freiheitsgrade.

    `nel` ist hier die Zahl der **Entwurfselemente** (Voxel), nicht der
    Tetraeder -- die Prüfung fragt, ob die Zonen zum Operator passen, und die
    Zonen leben auf dem Voxelgitter. `ndof` sind die Freiheitsgrade des
    Tetraedernetzes, auf denen die Lasten stehen.
    """

    nel: int
    ndof: int


class TetFunktionale(Funktionale):
    """`Funktionale` mit der FE-Rechnung auf einem Tetraedernetz."""

    def __init__(
        self,
        zonen: Zonen,
        kette: Entwurfskette,
        tetoperator: TetOperator,
        abbildung: Tetabbildung,
        lastfaelle: Sequence[Lastfall],
        e_min: float = 1e-9,
        toleranz: float | None = None,
        warmstart: Warmstart | None = None,
        bedingungen=None,
    ) -> None:
        super().__init__(
            zonen,
            kette,
            _Entwurfshuelle(nel=zonen.nel, ndof=tetoperator.ndof),  # type: ignore[arg-type]
            lastfaelle,
            e_min=e_min,
            toleranz=toleranz,
            warmstart=warmstart,
            bedingungen=bedingungen,
        )
        self.tetoperator = tetoperator
        self.abbildung = abbildung
        # Die Hierarchie über Entwurfsschritte halten, wie beim Voxelmodell
        # (siehe `fem.loeser.Vorkonditionierer`).
        self._tet_vorkonditionierer = Vorkonditionierer(
            starrkoerpermoden(tetoperator.dof_orte[::3]),
            toleranz=STANDARD_TOLERANZ if toleranz is None else toleranz,
        )
        for bedingung in self.bedingungen:
            ausgeschlossen = self.abbildung.vorwaerts(
                (~bedingung.bewertbar).astype(np.float64)
            ).any(axis=1)
            bedingung.bewertbar = ~ausgeschlossen
            bedingung.nel = tetoperator.anzahl_tetraeder

    def _festigkeit(self, dichte, kraefte, strafexponent, nachfuehren, loeser, loesungen):
        from strukturoptimierer.optimize.tetfestigkeit import tetfestigkeit_und_ableitung

        return tetfestigkeit_und_ableitung(
            self.tetoperator,
            self.abbildung,
            dichte,
            kraefte,
            self.bedingungen,
            e_min=self.e_min,
            strafexponent=strafexponent,
            nachfuehren=nachfuehren,
            loeser=loeser,
            loesungen=loesungen,
            warmstart=self.warmstart,
        )

    def _zustand(
        self,
        dichte: np.ndarray,
        kraefte: list[np.ndarray],
        gewichte: np.ndarray,
        strafexponent: float,
    ) -> tuple[object, list[np.ndarray], float, np.ndarray]:
        # Dichte an den Stützpunkten, SIMP dort, dann das Mittel: Voigt statt
        # Mittelung vor der Potenz (siehe `design.tetabbildung`).
        rho_punkte = self.abbildung.vorwaerts(dichte)
        s_punkte = simp_skalierung(rho_punkte, e_min=self.e_min, strafexponent=strafexponent)
        skalierung = self.abbildung.mittel(s_punkte)

        matrix = self.tetoperator.zusammenbauen(skalierung)
        loeser = self._mitschreiben(self._tet_vorkonditionierer.fuer(matrix))

        loesungen = []
        for nummer, f in enumerate(kraefte):
            start = None if self.warmstart is None else self.warmstart.start("zustand", nummer)
            u = loeser.solve(f, start=start)
            if self.warmstart is not None:
                self.warmstart.merke("zustand", nummer, u)
            loesungen.append(u)

        nachgiebigkeit = 0.0
        energie = np.zeros(self.tetoperator.anzahl_tetraeder)
        for gewicht, f, u in zip(gewichte, kraefte, loesungen, strict=True):
            nachgiebigkeit += float(gewicht) * float(f @ u)
            energie += float(gewicht) * self.tetoperator.elementenergie(u)

        # dc/ds_e = -u_e^T K_e0 u_e (selbstadjungiert, keine zweite Lösung).
        # Danach zurück durch das Mittel und die SIMP-Potenz auf die Dichte
        # an den Stützpunkten, und von dort durch die Abbildung auf die Voxel.
        d_punkte = self.abbildung.mittel_rueckwaerts(-energie)
        with np.errstate(divide="ignore", invalid="ignore"):
            d_skalierung = strafexponent * rho_punkte ** (strafexponent - 1.0) * (1.0 - self.e_min)
        d_skalierung = np.where(np.isfinite(d_skalierung), d_skalierung, 0.0)
        d_dichte = self.abbildung.rueckwaerts(d_punkte * d_skalierung)
        return loeser, loesungen, nachgiebigkeit, d_dichte


def baue_tetfunktionale(
    aufgabe: Aufgabe,
    kette: Entwurfskette,
    knoten_druck_mm: np.ndarray,
    tetraeder: np.ndarray,
    gesperrte_dofs: np.ndarray,
    lasten: dict[int, np.ndarray],
    *,
    ordnung: int = 2,
    suche_grob: bool = False,
    warmstart: bool = False,
    mit_festigkeit: bool = False,
) -> TetFunktionale:
    """Verbindet Aufgabe, Tetraedernetz und Randbedingungen.

    Args:
        aufgabe: Die Voxelaufgabe (Zonen, Werkstoff, Drucker, Ziel).
        kette: Die Entwurfskette auf dem Voxelgitter.
        knoten_druck_mm: Die Knoten **im Druckkoordinatensystem**. Wer ein
            Netz aus der CAD-Datei hat, bringt es vorher mit
            `Druckkoordinatensystem.punkt_hin` dorthin.
        tetraeder: Elementverweise, Form (m, 4).
        gesperrte_dofs: Die Lager auf den Freiheitsgraden des Netzes.
        lasten: Je Lastfallnummer der Kraftvektor auf den Freiheitsgraden des
            Netzes -- dieselbe Form, die `randbedingungen_am_netz` liefert.
        suche_grob, warmstart: Wie bei `baue_funktionale`.
        mit_festigkeit: Ob je Lastfall eine Festigkeitsbedingung mitgerechnet wird.

    Raises:
        ValueError: wenn zu einem Lastfall kein Kraftvektor da ist.
    """
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.optimize.lauf import SUCHTOLERANZ, baue_festigkeitsbedingungen

    operator = TetOperator(
        knoten_druck_mm,
        tetraeder,
        steifigkeit(aufgabe.material.steifigkeit),
        gesperrte_dofs,
        ordnung=ordnung,
    )
    abbildung = Tetabbildung(aufgabe.gitter, aufgabe.zonen.leer, knoten_druck_mm, tetraeder)

    lastfaelle = []
    for lf in aufgabe.lastfaelle:
        if lf.nummer not in lasten:
            raise ValueError(
                f"Zu Lastfall {lf.nummer} gibt es auf dem Tetraedernetz keinen Kraftvektor."
            )
        lastfaelle.append(replace(lf, kraft_N=np.asarray(lasten[lf.nummer], dtype=np.float64)))

    return TetFunktionale(
        aufgabe.zonen,
        kette,
        operator,
        abbildung,
        lastfaelle,
        toleranz=SUCHTOLERANZ if suche_grob else None,
        warmstart=Warmstart() if warmstart else None,
        bedingungen=baue_festigkeitsbedingungen(aufgabe) if mit_festigkeit else None,
    )
