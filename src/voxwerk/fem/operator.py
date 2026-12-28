# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Zusammenbau der Steifigkeitsmatrix auf dem Voxelgitter.

Konzept, "Code-Architektur": "`FEOperator`: `assemble(scale)`, `factorize(K)`,
`element_energy(u)`. Die Matrix wird aus einem festen Nichtnullmuster und einem
neuen Wertevektor gebildet."

Der Zusammenbau laeuft ueber `fem/zusammenbau.py`, bitgleich zu pyMOTOs
`AssembleGeneral(..., reuse_sparsity=True)`, aber ohne dessen Speicherspitze
beim Aufbau des Musters (Herleitung und Messung dort). pyMOTO liefert weiter
das Gitter und die Zuordnung der Freiheitsgrade: Spike E hat gezeigt, dass
pyMOTOs Nummerierung mit unserer uebereinstimmt, und
`tests/test_fem_operator.py` rechnet den Zusammenbau zusaetzlich unabhaengig
nach. Nichtnullmuster und Indexlisten entstehen nur einmal, je Iteration nur
der Wertevektor (Konzeptregel).
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any

import numpy as np
import scipy.ndimage as ndi
import scipy.sparse as sp

from voxwerk.core.problem import Gitter
from voxwerk.core.rechenkern import waehle_kern
from voxwerk.fem.hexaeder import elementsteifigkeit
from voxwerk.fem.kontakt import (
    KONTAKT_ZWISCHENTOLERANZ,
    Bolzenkontakt,
    gleiche_aus,
    kontaktzustand,
)
from voxwerk.fem.lasten import vielfache_lasten
from voxwerk.fem.loeser import GRENZE_DIREKT_NDOF, STANDARD_TOLERANZ, Loeser, waehle_loeser
from voxwerk.fem.matrixfrei import MatrixfreieMatrix, freimaske, lebende_knoten
from voxwerk.fem.schraeg import (
    LASTANTEIL_TOLERANZ,
    Sperren,
    blockmatrix,
    freie_starrkoerperbewegung,
    gesperrter_anteil,
    knotenbloecke,
    projektor,
    projiziere,
    pruefe_sperren,
    sperr_dofs,
    sperrdiagonale,
)
from voxwerk.fem.zusammenbau import Zusammenbauer, indexdtyp, pruefe_maske


def _pruefe_federn(
    federn: tuple[np.ndarray, np.ndarray] | None, gesperrt: np.ndarray, ndof: int
) -> tuple[np.ndarray, np.ndarray]:
    """Die Federn sortiert und geprueft: endlich, positiv, im Bereich, ohne Doppelte, ungesperrt."""
    if federn is None:
        return np.empty(0, dtype=np.int64), np.empty(0, dtype=np.float64)
    dofs = np.asarray(federn[0], dtype=np.int64).ravel()
    werte = np.asarray(federn[1], dtype=np.float64).ravel()
    if dofs.shape != werte.shape:
        raise ValueError(
            f"Die Federsteifigkeit hat {werte.size} Werte für {dofs.size} Freiheitsgrade."
        )
    if dofs.size == 0:
        return dofs, werte
    reihenfolge = np.argsort(dofs, kind="stable")
    dofs, werte = dofs[reihenfolge], werte[reihenfolge]
    if dofs[0] < 0 or dofs[-1] >= ndof:
        raise ValueError(f"Federn liegen außerhalb der Freiheitsgrade 0 bis {ndof - 1}.")
    if np.any(np.diff(dofs) == 0):
        raise ValueError("Ein Freiheitsgrad hat die Feder doppelt.")
    if not np.all(np.isfinite(werte)) or np.any(werte <= 0.0):
        raise ValueError("Die Federsteifigkeit muss endlich und größer als null sein.")
    if np.intersect1d(dofs, gesperrt).size:
        raise ValueError(
            "Eine Feder sitzt an einem gesperrten Freiheitsgrad; dort hielte das Lager "
            "ohnehin fest."
        )
    return dofs, werte


def _diagonalplaetze(muster, dofs: np.ndarray) -> np.ndarray:
    """Die Stelle der Diagonale je Freiheitsgrad im Datenfeld der CSR-Matrix (einmal gesucht)."""
    if dofs.size == 0:
        return np.empty(0, dtype=np.int64)
    breite = int(np.max(np.diff(muster.indptr)))
    start = muster.indptr[dofs]
    ende = muster.indptr[dofs + 1]
    kandidaten = start[:, None] + np.arange(breite)[None, :]
    gueltig = kandidaten < ende[:, None]
    spalte = muster.indices[np.minimum(kandidaten, muster.indices.size - 1)]
    treffer = gueltig & (spalte == dofs[:, None])
    if not np.all(treffer.any(axis=1)):
        raise ValueError("Im Nichtnullmuster fehlt ein Diagonalplatz; die Feder hat keinen Platz.")
    return kandidaten[np.arange(dofs.size), treffer.argmax(axis=1)]


def _alle_diagonalplaetze(muster, ndof: int, block: int = 50_000) -> np.ndarray:
    """Die Diagonalplaetze aller Freiheitsgrade, blockweise (der Suchspeicher bleibt klein).

    Ein Block hat `block * Zeilenbreite` Kandidaten (bei 81 Nichtnullen je Zeile 32 MB); alle
    Zeilen auf einmal waeren bei 1 mm rund 650 MB.
    """
    teile = [
        _diagonalplaetze(muster, np.arange(a, min(a + block, ndof), dtype=np.int64))
        for a in range(0, ndof, block)
    ]
    return np.concatenate(teile)


def _knotenmarke(marke: np.ndarray) -> np.ndarray:
    """Je Knoten das Maximum der Marken der (bis zu acht) Elemente an ihm.

    `marke` hat die Form (nelz, nely, nelx); der Knoten (ix, iy, iz) grenzt an die Elemente
    ix-1..ix, iy-1..iy, iz-1..iz. Rueckgabe: flach in der Knotennummerierung (x am schnellsten).
    """
    nz, ny, nx = marke.shape
    rand = np.zeros((nz + 2, ny + 2, nx + 2), dtype=marke.dtype)
    rand[1:-1, 1:-1, 1:-1] = marke
    knoten = np.zeros((nz + 1, ny + 1, nx + 1), dtype=marke.dtype)
    for cz in (0, 1):
        for cy in (0, 1):
            for cx in (0, 1):
                np.maximum(
                    knoten, rand[cz : cz + nz + 1, cy : cy + ny + 1, cx : cx + nx + 1], out=knoten
                )
    return knoten.ravel()


def _lose_elemente(gitter: Gitter, aktiv: np.ndarray, stuetz_knoten: np.ndarray) -> np.ndarray:
    """Maske der aktiven Elemente, die zu einem Teil ohne Lager und ohne Feder gehoeren.

    Ein Teil sind aktive Elemente, die ueber gemeinsame Knoten zusammenhaengen (26er-
    Nachbarschaft der Voxel). Ohne ein gesperrtes oder gefedertes Knotenpaar im Teil schwebt es,
    seine Steifigkeitsmatrix ist singulaer. Frueher hielt es die E_min-Steifigkeit der leeren
    Elemente ringsum; mit der Maske (Testliste S4) gibt es diese Kopplung nicht mehr.
    """
    marken, anzahl = ndi.label(
        aktiv.reshape(gitter.nelz, gitter.nely, gitter.nelx),
        structure=np.ones((3, 3, 3), dtype=int),
    )
    knotenmarke = _knotenmarke(marken.astype(np.int32))
    traegt = np.zeros(anzahl + 1, dtype=bool)
    traegt[knotenmarke[stuetz_knoten]] = True
    traegt[0] = True
    return aktiv & ~traegt[marken.ravel()]


def erzeuge_operator(
    gitter: Gitter,
    konstitutivmatrix: np.ndarray,
    gesperrte_dofs: np.ndarray,
    federn: tuple[np.ndarray, np.ndarray] | None = None,
    vorlage: FEOperator | None = None,
    aktiv: np.ndarray | None = None,
    schraeg: Sperren | None = None,
    kontakt: Bolzenkontakt | None = None,
) -> FEOperator:
    """Ein Operator; mit passender `vorlage` teilt er deren Festes, sonst wird er frisch gebaut.

    Eine Vorlage, die nicht zu Gitter, Lagern, Federn und Elementmaske passt, wird **nicht**
    benutzt (es kommt ein frischer Operator): Das ist nur eine Abkuerzung und darf nie ein anderes
    Ergebnis geben.
    """
    if vorlage is not None and vorlage.passt_zu(
        gitter, gesperrte_dofs, federn, aktiv, schraeg, kontakt
    ):
        return vorlage.mit_werkstoff(konstitutivmatrix)
    return FEOperator(
        gitter,
        konstitutivmatrix,
        gesperrte_dofs,
        federn=federn,
        aktiv=aktiv,
        schraeg=schraeg,
        kontakt=kontakt,
    )


class FEOperator:
    """Baut die Steifigkeitsmatrix und wertet Elementgroessen aus.

    Args:
        gitter: Das Voxelgitter.
        konstitutivmatrix: C (6, 6) in Voigt-Reihenfolge, in MPa.
        gesperrte_dofs: Die Freiheitsgrade der Lager.
        federn: Federlager als (Freiheitsgrade, Steifigkeit in N/mm) oder None. Die Federn kommen
            als Diagonalterm auf die Matrix: K_gesamt = K(s) + D. Sie sind von der Dichte
            unabhängig und ändern darum die Ableitung der Nachgiebigkeit nicht. Mit Federn darf
            `gesperrte_dofs` leer sein (das Bauteil hängt dann nur an den Federn).
        aktiv: Maske der Elemente im FE-System (Form (nel,), bool) oder None für alle (Testliste
            S4, 18.11.2026). Leere Zonen gehören nicht hinein: Sie tragen weder zur Matrix noch zu
            den Grobmatrizen bei, ihre `skalierung` wird ignoriert. Knoten ohne aktives
            Nachbarelement sind **tot** (`tote_dofs`): Zeile und Spalte null, Lösung null. Aktive
            Teile ohne Lager und Feder werden wie leer behandelt (`lose_elemente`), weil ihre
            Matrix singulär wäre; früher hielt sie die E_min-Steifigkeit der leeren Elemente.
        schraeg: Schräge Sperren (Knoten, Projektoren Q auf die gesperrten Richtungen) oder None
            (`fem/schraeg.py`, Bolzenlager). Gelöst wird dann mit A = Π K Π + b Q, exakt wie ein
            Lager in schräger Richtung; ein Sperrknoten darf in keinem Lager liegen.
        kontakt: Der Bolzenkontakt (`fem/kontakt.py`, Weg B) zu genau diesen schrägen Sperren oder
            None. Dann hält der Bolzen radial nur auf Druck: `loese_mehrere` führt je Lastfall die
            Menge der anliegenden Wandknoten nach, bis sie stillsteht. `zusammenbauen` und
            `faktorisieren` rechnen weiter mit allen Sperren (Weg A); die Optimierung führt die
            Menge selbst (`optimize/funktionale.py`).
    """

    def __init__(
        self,
        gitter: Gitter,
        konstitutivmatrix: np.ndarray,
        gesperrte_dofs: np.ndarray,
        federn: tuple[np.ndarray, np.ndarray] | None = None,
        aktiv: np.ndarray | None = None,
        schraeg: Sperren | None = None,
        kontakt: Bolzenkontakt | None = None,
    ) -> None:
        from voxwerk.pymoto_laden import lade  # noqa: PLC0415

        pym = lade()

        self.gitter = gitter
        # Die Konstitutivmatrix des **vollen** Werkstoffs. Sie steht hier, weil
        # der Operator genau durch (Gitter, C, Lager) festgelegt ist -- und
        # weil die Spannungsrechnung sie braucht (`strength/spannung.py`). Sie
        # ein zweites Mal durchzureichen waere eine zweite Wahrheit.
        self.konstitutivmatrix = np.asarray(konstitutivmatrix, dtype=np.float64)
        self.elementmatrix = elementsteifigkeit(konstitutivmatrix, gitter.h_mm)
        self.gesperrte_dofs = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64).ravel())
        self._feder_dofs, self._feder_k = _pruefe_federn(federn, self.gesperrte_dofs, gitter.ndof)
        self._schraeg = pruefe_sperren(schraeg, gitter.ndof, self.gesperrte_dofs)
        if kontakt is not None and not (
            np.array_equal(kontakt.knoten, self._schraeg[0])
            and np.allclose(kontakt.voll, self._schraeg[1], atol=1e-9)
        ):
            raise ValueError(
                "Der Bolzenkontakt passt nicht zu den schrägen Sperren: Er braucht dieselben "
                "Knoten mit denselben Projektoren."
            )
        self._kontakt = kontakt if kontakt is not None and kontakt.hat_kontakt else None
        # Die zuletzt stillstehende Kontaktmenge je Lastfall (Nummer in `loese_mehrere`). Sie ist
        # nur der Anfang der nächsten Rechnung, ändert also nie das Ergebnis, nur die Zahl der
        # Lösungen. `mit_werkstoff` teilt sie (Prüfung in drei Materialstufen, Nachläufe).
        self._kontakt_gedaechtnis: dict[int, np.ndarray] = {}
        # Je Lastfall der Zug, der zuletzt am Bolzen hängen blieb (`fem/kontakt.Ausgleich`).
        self._kontakt_zugrest: dict[int, float] = {}
        if np.intersect1d(self._feder_dofs, sperr_dofs(self._schraeg)).size:
            raise ValueError(
                "Eine Feder sitzt an einem schräg gesperrten Knoten (Bolzenlager); ein Knoten ist "
                "gefedert oder gesperrt, nicht beides."
            )
        if (
            self.gesperrte_dofs.size == 0
            and self._feder_dofs.size == 0
            and self._schraeg[0].size == 0
        ):
            # Ohne Lager ist die Aufgabe nicht loesbar. (pyMOTOs
            # `AssembleGeneral` scheiterte frueher hier unverstaendlich mit
            # "zero-size array to reduction operation maximum".)
            raise ValueError(
                "Das FE-Modell braucht mindestens einen gesperrten Freiheitsgrad. Ohne Lager "
                "ist die Steifigkeitsmatrix singulär."
            )
        if self.gesperrte_dofs.size and (
            self.gesperrte_dofs.min() < 0 or self.gesperrte_dofs.max() >= gitter.ndof
        ):
            raise ValueError(
                f"Gesperrte Freiheitsgrade liegen außerhalb von 0 bis {gitter.ndof - 1}."
            )

        self._domain = pym.VoxelDomain(
            gitter.nelx,
            gitter.nely,
            gitter.nelz,
            unitx=gitter.h_mm,
            unity=gitter.h_mm,
            unitz=gitter.h_mm,
        )
        if self._domain.nel != gitter.nel or self._domain.nnodes * 3 != gitter.ndof:
            raise ValueError(
                "Das Gitter von pyMOTO passt nicht zu unserem: "
                f"{self._domain.nel} gegen {gitter.nel} Elemente."
            )

        # int32, solange die Freiheitsgrade hineinpassen (10.12.2026: 0,10 GB je Mio. Elemente
        # weniger; jede Rechnung damit wandelt vorher selbst nach int64, siehe `nichtnullmuster`).
        self._dofzuordnung = np.asarray(
            self._domain.get_dofconnectivity(3), dtype=indexdtyp(gitter.ndof)
        )
        # Elementmaske (Testliste S4): eingegeben, wirksam (ohne lose Teile), tote Freiheitsgrade.
        self._aktiv_eingabe = pruefe_maske(aktiv, gitter.nel)
        if self._aktiv_eingabe is not None:
            self._aktiv_eingabe = self._aktiv_eingabe.copy()
        self.aktiv, self.lose_elemente, self.tote_dofs, self._lose_dofs = self._maske_wirksam(
            self._aktiv_eingabe
        )
        if np.intersect1d(self._schraeg[0], self.tote_dofs // 3).size:
            raise ValueError(
                "Ein Knoten des Bolzenlagers hat kein Material; alle Elemente um ihn sind leer."
            )
        if np.intersect1d(self._feder_dofs, self.tote_dofs).size:
            raise ValueError(
                "Eine Feder sitzt an einem Knoten ohne Material; alle Elemente um ihn sind leer."
            )
        # Nur Federn, kein Lager: Muster ohne Sperrplaetze.
        self._mit_lagern = Zusammenbauer(
            gitter.abmessungen,
            self._dofzuordnung,
            self.elementmatrix,
            self.gesperrte_dofs if self.gesperrte_dofs.size else None,
            aktiv=self.aktiv,
            # Das Muster und `datamap` braucht nur der CSR-Zusammenbau; der matrixfreie
            # Feinoperator nie (Speicher, 22.11.2026 `datamap`, 10.12.2026 ganzes Muster: rund
            # 1 GB je Million Elemente, `docs/arbeitsstand.md`).
            datamap_sofort=False,
            muster_sofort=False,
        )
        # Die Diagonalplaetze der Federn im CSR-Muster, beim ersten CSR-Zusammenbau.
        self._feder_plaetze: np.ndarray | None = None
        # Der Zusammenbauer ohne Lager entsteht erst, wenn er gebraucht wird.
        # Er kostet so viel wie der erste (bleibend vor allem `datamap`,
        # nel·576·8 Byte) und wird nur fuer die Reaktionskraftprobe benoetigt,
        # also nicht in der Optimierungsschleife.
        self._ohne_lager: Zusammenbauer | None = None
        # Das Feste des geometrischen Mehrgitters (Grobgitter, Muster,
        # Prolongationen), erst beim ersten `faktorisieren`, das das Mehrgitter
        # waehlt ("mehrgitter" oder "automatisch" oberhalb der Grenze).
        # Es haengt nur an Gitter, Lagern und Werkstoff -- wie dieser Operator
        # -- und kostet bei 1 mm einmalig rund 2 s.
        self._mehrgitter = None
        # Ein Teiloperator aus `mit_sperren` leitet seine Struktur von der dieses Operators ab
        # (`fem/mehrgitter.mit_sperren`): Gitterstufen und Muster sind geteilt.
        self._mehrgitter_vorlage: FEOperator | None = None
        self._freimaske: np.ndarray | None = None
        # Hängen nur an Gitter und Elementmaske; Kopien (`mit_sperren`, `mit_werkstoff`) teilen sie.
        self._elemente_um: dict[bytes, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        self._koordinaten: list[np.ndarray] = []

    def _maske_wirksam(
        self, eingabe: np.ndarray | None
    ) -> tuple[np.ndarray | None, int, np.ndarray, np.ndarray]:
        """Wirksame Maske (ohne lose Teile), deren Zahl, tote und lose Freiheitsgrade."""
        leer = np.empty(0, dtype=np.int64)
        if eingabe is None:
            return None, 0, leer, leer
        stuetz_knoten = np.unique(self.stuetz_dofs // 3)
        lose = _lose_elemente(self.gitter, eingabe, stuetz_knoten)
        wirksam = eingabe & ~lose
        if not wirksam.any():
            raise ValueError(
                "Kein aktives Element hängt an einem Lager oder einer Feder. Das FE-System wäre "
                "leer; prüfe die Lager und die leeren Zonen."
            )

        def beruehrt(maske: np.ndarray) -> np.ndarray:
            feld = np.zeros(self.ndof, dtype=bool)
            feld[self._dofzuordnung[maske].ravel()] = True
            return feld

        mit_material = beruehrt(wirksam)
        lose_dofs = leer
        if lose.any():
            lose_dofs = np.flatnonzero(beruehrt(lose) & ~mit_material)
        return wirksam, int(lose.sum()), np.flatnonzero(~mit_material), lose_dofs

    def pruefe_kraefte(self, kraefte: Sequence[np.ndarray]) -> None:
        """Lehnt Kraefte an Knoten ohne Material und an losen Teilen ab (klare Meldung).

        Dort gibt es keine Steifigkeit; die Last wuerde sonst still in die Diagonale des Knotens
        laufen und eine falsche Nachgiebigkeit ergeben.

        Raises:
            ValueError: bei einer Kraft ungleich null an einem toten Freiheitsgrad.
        """
        if self.tote_dofs.size == 0:
            return
        for kraft in kraefte:
            wert = np.asarray(kraft, dtype=np.float64)
            if self._lose_dofs.size and np.any(wert[self._lose_dofs] != 0.0):
                raise ValueError(
                    "Eine Last greift an einem losen Teil an, das an keinem Lager und keiner "
                    "Feder hängt. Das Gleichungssystem wäre dort singulär; meist ist der "
                    "Entwurfsraum durch eine leere Zone oder die Lager getrennt."
                )
            if np.any(wert[self.tote_dofs] != 0.0):
                raise ValueError(
                    "Eine Last greift an einem Knoten ohne Material an: Alle Elemente um ihn sind "
                    "leer. Prüfe die Lastfläche und die leeren Zonen."
                )

    @property
    def stuetz_dofs(self) -> np.ndarray:
        """Alle Freiheitsgrade, die am Boden haengen: Lager, Federlager und schräge Sperren."""
        return np.union1d(np.union1d(self.gesperrte_dofs, self._feder_dofs), self._sperr_dofs)

    @property
    def _sperr_dofs(self) -> np.ndarray:
        return sperr_dofs(self._schraeg)

    @property
    def schraeg(self) -> Sperren | None:
        """Die schrägen Sperren (Knoten, Projektoren) oder None."""
        return self._schraeg if self._schraeg[0].size else None

    def sperre(self, v: np.ndarray) -> np.ndarray:
        """Eine Kopie von `v` ohne Anteile in gesperrten Richtungen (Lager und schräge Sperren).

        Für die rechte Seite einer adjungierten Lösung: Wo die Verschiebung vorgegeben ist, trägt
        die Ableitung nichts.
        """
        w = projiziere(v, self._schraeg)
        w[self.gesperrte_dofs] = 0.0
        return w

    def passt_zu(
        self,
        gitter: Gitter,
        gesperrte_dofs: np.ndarray,
        federn: tuple[np.ndarray, np.ndarray] | None = None,
        aktiv: np.ndarray | None = None,
        schraeg: Sperren | None = None,
        kontakt: Bolzenkontakt | None = None,
    ) -> bool:
        """Haengt dieser Operator am selben Gitter, an denselben Lagern, Federn und Elementen?

        Nur dann darf `mit_werkstoff` sein Festes (Muster, Mehrgitter-Uebertragungen) weitergeben.
        Verglichen wird nach Inhalt: Abmessungen, Voxelkante, die Lager als Menge, die Federn und
        die Elementmaske (beide keine, oder gleich).
        """
        if gitter.abmessungen != self.gitter.abmessungen or gitter.h_mm != self.gitter.h_mm:
            return False
        if (aktiv is None) != (self._aktiv_eingabe is None):
            return False
        if aktiv is not None and not np.array_equal(np.asarray(aktiv), self._aktiv_eingabe):
            return False
        lager = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64).ravel())
        if not np.array_equal(lager, self.gesperrte_dofs):
            return False
        dofs, k = _pruefe_federn(federn, lager, gitter.ndof)
        if not (np.array_equal(dofs, self._feder_dofs) and np.array_equal(k, self._feder_k)):
            return False
        knoten, q = pruefe_sperren(schraeg, gitter.ndof, lager)
        if not (np.array_equal(knoten, self._schraeg[0]) and np.array_equal(q, self._schraeg[1])):
            return False
        mit = kontakt if kontakt is not None and kontakt.hat_kontakt else None
        if (mit is None) != (self._kontakt is None):
            return False
        return mit is None or np.array_equal(mit.radial, self._kontakt.radial)

    def mit_sperren(self, schraeg: Sperren | None) -> FEOperator:
        """Derselbe Operator mit anderen schrägen Sperren (Kontaktmenge, `fem/kontakt.py`).

        Die neuen Sperrknoten müssen eine Teilmenge der bisherigen sein: Dann bleiben Elementmaske,
        lose Teile und tote Freiheitsgrade gültig (sie wurden mit allen Bolzenknoten als Stütze
        bestimmt). Neu gebaut wird nur, was an den Sperren hängt: die Mehrgitter-Struktur.
        Dieser Operator bleibt unverändert.

        Raises:
            ValueError: bei einem Sperrknoten, der hier nicht gesperrt ist, oder ohne jede Lagerung.
        """
        sperren = pruefe_sperren(schraeg, self.ndof, self.gesperrte_dofs)
        if not np.isin(sperren[0], self._schraeg[0]).all():
            raise ValueError(
                "Die neuen schrägen Sperren liegen an Knoten, die dieser Operator nicht schräg "
                "sperrt; nur eine Teilmenge ist erlaubt."
            )
        if self.gesperrte_dofs.size == 0 and self._feder_dofs.size == 0 and sperren[0].size == 0:
            raise ValueError(
                "Ohne Lager, Feder und anliegenden Bolzen ist die Steifigkeitsmatrix singulär."
            )
        neu = copy.copy(self)
        neu._schraeg = sperren
        neu._mehrgitter = None
        neu._mehrgitter_vorlage = self._mehrgitter_vorlage or self
        neu._kontakt = None
        return neu

    def mit_werkstoff(self, konstitutivmatrix: np.ndarray) -> FEOperator:
        """Derselbe Operator mit anderem Werkstoff -- das Feste wird geteilt statt neu gebaut.

        **Gleich bleibt, was nur an Gitter, Lagern und Federn haengt:** das Nichtnullmuster, die
        Zuordnung der Freiheitsgrade, das Gitter von pyMOTO und die Mehrgitter-Struktur samt
        Prolongationen. **Neu ist, was am Werkstoff haengt:** Konstitutiv- und Elementmatrix und die
        Elementmatrix in der Mehrgitter-Struktur. Das Ergebnis ist bitgleich zu einem frisch
        gebauten Operator (Test `test_operator_teilen.py`); dieser Operator bleibt unveraendert.

        Gemessen: Ein Operator kostet 1,1 s (2 mm) bzw. 7,5 s (1 mm), fast alles davon ist das
        Muster; nach der Schleife entstehen neun davon.
        """
        neu = copy.copy(self)
        # **Eigenes Kontaktgedächtnis** (16.12.2026): Die flache Kopie teilte es; jede Rechnung
        # mit dem neuen Operator schrieb in das der Vorlage. So überschrieb die Prüfung des vollen
        # Entwurfsraums die Kontaktmenge des optimierten Teils, und der Nachweis am Netz begann
        # bei der falschen (11 statt 7 Lösungen, U-Halter). Die Kopie beginnt bei der Vorlage.
        neu._kontakt_gedaechtnis = dict(self._kontakt_gedaechtnis)
        neu._kontakt_zugrest = {}
        neu.konstitutivmatrix = np.asarray(konstitutivmatrix, dtype=np.float64)
        neu.elementmatrix = elementsteifigkeit(konstitutivmatrix, self.gitter.h_mm)
        neu._mit_lagern = self._mit_lagern.mit_elementmatrix(neu.elementmatrix)
        if self._ohne_lager is not None:
            neu._ohne_lager = self._ohne_lager.mit_elementmatrix(neu.elementmatrix)
        if self._mehrgitter is not None:
            from voxwerk.fem.mehrgitter import mit_elementmatrix  # noqa: PLC0415

            neu._mehrgitter = mit_elementmatrix(self._mehrgitter, neu.elementmatrix)
        return neu

    @property
    def nel(self) -> int:
        """Zahl der Elemente."""
        return self.gitter.nel

    @property
    def ndof(self) -> int:
        """Zahl der Freiheitsgrade."""
        return self.gitter.ndof

    @property
    def dofzuordnung(self) -> np.ndarray:
        """Die 24 Freiheitsgrade je Element, Form (nel, 24)."""
        return self._dofzuordnung

    def elemente_um(self, knoten: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Die Elemente im FE-System um `knoten`, je Knotenliste einmal gesucht.

        Zurück kommen ihre Nummern (aufsteigend), ihre Freiheitsgrade (m, 24) und dazu die Stelle
        `3 * i + richtung` in `knoten`; Freiheitsgrade anderer Knoten zeigen auf `3 * knoten.size`.

        Gemessen an Halter1 0,7 mm (28.12.2026): Die Suche über alle Elemente kostete je Lastfall
        und Auswertung 0,12 s, über den ganzen Lauf 70 s.
        """
        nummern = np.asarray(knoten, dtype=np.int64)
        schluessel = nummern.tobytes()
        if schluessel not in self._elemente_um:
            stelle = np.full(self.ndof // 3, -1, dtype=np.int64)
            stelle[nummern] = np.arange(nummern.size)
            trifft = (stelle[self._dofzuordnung[:, ::3] // 3] >= 0).any(axis=1)
            if self.aktiv is not None:
                trifft &= self.aktiv
            elemente = np.flatnonzero(trifft)
            dofs = self._dofzuordnung[elemente].astype(np.int64)
            lokal = stelle[dofs // 3]
            lokal = np.where(lokal >= 0, 3 * lokal + dofs % 3, 3 * nummern.size)
            self._elemente_um[schluessel] = (elemente, dofs, lokal)
        return self._elemente_um[schluessel]

    def knotenkoordinaten(self) -> np.ndarray:
        """`Gitter.knotenkoordinaten`, einmal gerechnet; nur lesen."""
        if not self._koordinaten:
            self._koordinaten.append(self.gitter.knotenkoordinaten())
        return self._koordinaten[0]

    def _pruefe_skalierung(self, skalierung: np.ndarray) -> np.ndarray:
        werte = np.asarray(skalierung, dtype=np.float64)
        if werte.shape != (self.nel,):
            raise ValueError(
                f"Die Skalierung muss die Form ({self.nel},) haben, angegeben ist {werte.shape}."
            )
        if not np.all(np.isfinite(werte)):
            raise ValueError("Die Skalierung enthält einen nicht endlichen Wert.")
        if np.any(werte <= 0.0):
            raise ValueError(
                "Die Skalierung enthält Werte kleiner oder gleich null. Leere Elemente "
                "brauchen E_min (etwa 1e-9), sonst wird die Matrix singulär."
            )
        return werte

    @property
    def federn(self) -> tuple[np.ndarray, np.ndarray] | None:
        """Die Federn (Freiheitsgrade, N/mm) oder None."""
        if self._feder_dofs.size == 0:
            return None
        return self._feder_dofs, self._feder_k

    def zusammenbauen(self, skalierung: np.ndarray) -> sp.csr_matrix:
        """Steifigkeitsmatrix mit eingebauten Lagern und Federn: K = Summe s_e K_e + D."""
        k = self._mit_lagern(self._pruefe_skalierung(skalierung))
        if self._feder_dofs.size:
            if self._feder_plaetze is None:
                self._feder_plaetze = _diagonalplaetze(self._mit_lagern.muster, self._feder_dofs)
            # `k.data` ist ein frisches Feld dieses Aufrufs; die Federn kommen auf die Diagonale.
            k.data[self._feder_plaetze] += self._feder_k
        if self._schraeg[0].size:
            # A = Π K Π + B Q (`fem/schraeg.py`), B je Knoten Spur(K_nn) / 3.
            pi = projektor(self.ndof, self._schraeg)
            b = sperrdiagonale(self._knotenbloecke(skalierung))
            k = (pi @ k @ pi + blockmatrix(self.ndof, self._schraeg, b)).tocsr()
        return k

    def _knotenbloecke(self, skalierung: np.ndarray) -> np.ndarray:
        """Die Diagonalblöcke K_nn der Steifigkeit an den Sperrknoten, Form (m, 3, 3)."""
        s = np.asarray(skalierung, dtype=np.float64)
        wirksam = s if self.aktiv is None else np.where(self.aktiv, s, 0.0)
        return knotenbloecke(self.gitter.abmessungen, self.elementmatrix, wirksam, self._schraeg[0])

    def zusammenbauen_matrixfrei(self, skalierung: np.ndarray) -> MatrixfreieMatrix:
        """Dieselbe Matrix wie `zusammenbauen`, aber ohne sie zu bauen (Testliste S5).

        Das Produkt `K x` entsteht je Aufruf aus den Elementmatrizen (`fem/matrixfrei.py`); der
        Zusammenbau je Iteration, `datamap` und die CSR-Matrix entfallen. Für den Rückfall auf
        AMG liefert `tocsr()` die Matrix bei Bedarf.

        Raises:
            ValueError: bei falscher Skalierung oder ohne Numba.
        """
        s = self._pruefe_skalierung(skalierung)
        wirksam = s if self.aktiv is None else np.where(self.aktiv, s, 0.0)
        # Freimaske und Knotenliste hängen an Lagern, toten Knoten und `aktiv`, nicht an den
        # schrägen Sperren: Ein Teiloperator aus `mit_sperren` (Kontaktmenge) teilt sie mit seiner
        # Vorlage. Gemessen am U-Halter 1,2 mm, Weg B: 1,1 s je Iteration für `union1d`
        # (15.12.2026).
        quelle = self._mehrgitter_vorlage or self
        if quelle._freimaske is None:
            quelle._freimaske = freimaske(
                quelle.ndof, np.union1d(quelle.gesperrte_dofs, quelle.tote_dofs)
            )
        if not hasattr(quelle, "_lebende_knoten"):
            # Einmal je Operator: die Elemente im System (`aktiv`, ohne lose Teile) liegen fest.
            quelle._lebende_knoten = (
                None
                if quelle.aktiv is None
                else lebende_knoten(quelle.gitter.abmessungen, quelle.aktiv)
            )
        self._freimaske = quelle._freimaske
        self._lebende_knoten = quelle._lebende_knoten
        return MatrixfreieMatrix(
            self.gitter.abmessungen,
            self.elementmatrix,
            wirksam,
            self._freimaske,
            float(np.max(self.elementmatrix)),
            self._feder_dofs,
            self._feder_k,
            lambda: self.zusammenbauen(s),
            lebende_knoten=self._lebende_knoten,
            schraeg=self.schraeg,
            schraeg_bloecke=None if self.schraeg is None else self._knotenbloecke(s),
        )

    def matrix_zum_loesen(
        self, skalierung: np.ndarray, verfahren: str = "automatisch"
    ) -> sp.csr_matrix | MatrixfreieMatrix:
        """Die Matrix fuer eine Loesung: matrixfrei, wenn das Mehrgitter rechnet und Numba da ist.

        Dieselbe Wahl wie in der Optimierungsschleife (Testliste S5, `Funktionale`): mit dem
        Mehrgitter und Numba das matrixfreie Produkt, sonst die CSR-Matrix. **Fuer die Nachlaeufe
        (10.12.2026):** Festigkeitspruefung, voller Entwurfsraum, Spannungsbild und Nachrechnung
        bauten bis dahin je Loesung die CSR-Matrix samt `datamap`; gemessen lag die Prozessspitze
        dort bei 9,3 bis 9,9 GB je Million Elemente gegen rund 5 in der Schleife. Der direkte
        Loeser unterhalb von `GRENZE_DIREKT_NDOF` und AMG brauchen die Matrix und bekommen sie.
        """
        mit_mehrgitter = verfahren == "mehrgitter" or (
            verfahren == "automatisch" and self.ndof >= GRENZE_DIREKT_NDOF
        )
        if mit_mehrgitter and waehle_kern("automatisch") == "numba":
            return self.zusammenbauen_matrixfrei(skalierung)
        return self.zusammenbauen(skalierung)

    def federkraefte(self, u: np.ndarray) -> np.ndarray:
        """Die Kraefte der Federn auf das Bauteil, -D u (Form (ndof,), in N).

        Sie halten dem Bauteil das Gleichgewicht: Summe der Federkraefte plus Reaktionen der Lager
        plus Lasten gleich null.
        """
        kraefte = np.zeros(self.ndof)
        verschiebung = np.asarray(u, dtype=np.float64)
        kraefte[self._feder_dofs] = -self._feder_k * verschiebung[self._feder_dofs]
        return kraefte

    def zusammenbauen_ohne_lager(self, skalierung: np.ndarray) -> sp.csr_matrix:
        """Dieselbe Matrix ohne Lager.

        Gebraucht fuer die Probe "Summe der Reaktionskraefte gleich Summe der
        Lasten", die das Konzept nach jeder Loesung verlangt. Mit eingebauten
        Lagern waeren die Reaktionen nicht mehr ablesbar, weil Zeile und Spalte
        dort genullt sind.

        Der Zusammenbauer dafuer entsteht beim ersten Aufruf und nicht schon
        beim Erzeugen des Operators -- siehe die Begruendung dort.
        """
        if self._ohne_lager is None:
            self._ohne_lager = Zusammenbauer(
                self.gitter.abmessungen,
                self._dofzuordnung,
                self.elementmatrix,
                None,
                aktiv=self.aktiv,
            )
        return self._ohne_lager(self._pruefe_skalierung(skalierung))

    def faktorisieren(
        self,
        k: sp.spmatrix,
        verfahren: str = "automatisch",
        toleranz: float | None = None,
        skalierung: np.ndarray | None = None,
    ) -> Loeser:
        """Bereitet einen Loeser fuer die Matrix vor.

        Ohne `toleranz` gilt `STANDARD_TOLERANZ`. Die Optimierungsschleife
        reicht `SUCHTOLERANZ` durch; Nachrechnung und Planer tun das
        bewusst nicht (siehe die Begruendung bei `SUCHTOLERANZ`).

        `skalierung` ist die, aus der `k` zusammengebaut wurde. Nur das
        Mehrgitter braucht sie (elementweises Galerkin); die anderen
        Verfahren ignorieren sie. **Mit ihr waehlt "automatisch" oberhalb
        von `GRENZE_DIREKT_NDOF` das Mehrgitter, ohne sie AMG** (siehe
        `waehle_loeser`).
        """
        mehrgitter = None
        if verfahren == "mehrgitter" and skalierung is None:
            raise ValueError(
                "Das Mehrgitter braucht die Skalierung, aus der die Matrix zusammengebaut "
                "wurde; es wurde keine übergeben."
            )
        # Die Struktur nur bauen, wenn sie gebraucht wird: unterhalb der
        # Grenze waehlt "automatisch" den direkten Loeser.
        if verfahren == "mehrgitter" or (
            verfahren == "automatisch"
            and skalierung is not None
            and k.shape[0] >= GRENZE_DIREKT_NDOF
        ):
            mehrgitter = (self.mehrgitterstruktur(), self._pruefe_skalierung(skalierung))
        return waehle_loeser(
            k, self.knotenkoordinaten(), verfahren, toleranz, mehrgitter=mehrgitter
        )

    def mehrgitterstruktur(self):
        """Das Feste des geometrischen Mehrgitters, einmal je Operator gebaut."""
        if self._mehrgitter is None and self._mehrgitter_vorlage is not None:
            from voxwerk.fem.mehrgitter import mit_elementmatrix, mit_sperren  # noqa: PLC0415

            vorlage = self._mehrgitter_vorlage.mehrgitterstruktur()
            if not np.array_equal(vorlage.elementmatrix, self.elementmatrix):
                vorlage = mit_elementmatrix(vorlage, self.elementmatrix)
            self._mehrgitter = mit_sperren(vorlage, self.schraeg, self._feder_diagonale())
        if self._mehrgitter is None:
            from voxwerk.fem.mehrgitter import (  # noqa: PLC0415
                GROBSTE_NDOF,
                baue_struktur,
            )

            gesperrt = np.zeros(self.ndof, dtype=bool)
            gesperrt[self.gesperrte_dofs] = True
            gesperrt[self.tote_dofs] = True  # Knoten ohne aktives Element (Testliste S4)
            self._mehrgitter = baue_struktur(
                (self.gitter.nelx, self.gitter.nely, self.gitter.nelz),
                self._dofzuordnung,
                gesperrt,
                self.elementmatrix,
                grobste_ndof=GROBSTE_NDOF,
                feder_diagonale=self._feder_diagonale(),
                schraeg=self.schraeg,
                # Die festen Diagonalplaetze dienen nur der CSR-Matrix. Mit Numba rechnet das
                # Mehrgitter matrixfrei (`matrix_zum_loesen`); sie wuerden dort das ganze feine
                # Muster erzwingen. Eine CSR-Matrix bekommt dann `k.diagonal()` (gleiche Werte).
                diagonalplaetze=(
                    None
                    if waehle_kern("automatisch") == "numba"
                    else _alle_diagonalplaetze(self._mit_lagern.muster, self.ndof)
                ),
                aktiv=self.aktiv,
            )
        return self._mehrgitter

    def _feder_diagonale(self) -> np.ndarray | None:
        """Die Federsteifigkeit je Freiheitsgrad (null ohne Feder) oder None ohne Federn."""
        if not self._feder_dofs.size:
            return None
        feder = np.zeros(self.ndof)
        feder[self._feder_dofs] = self._feder_k
        return feder

    def elementenergie(self, u: np.ndarray, zweite: np.ndarray | None = None) -> np.ndarray:
        """`u_e^T K_e,0 v_e` je Element, Form (nel,). Ohne `zweite` ist `v = u`.

        Das ist die Groesse, aus der die Sensitivitaet der Nachgiebigkeit folgt;
        K_e,0 ist die Elementmatrix ohne Dichteskalierung.

        **Mit `zweite` wird daraus die Kreuzenergie** `lambda_e^T K_e,0 u_e`,
        die jede adjungierte Sensitivitaet braucht: Nur die Nachgiebigkeit ist
        selbstadjungiert und kommt mit `v = u` aus. Die Festigkeitsbedingung
        hat ihr eigenes `lambda` (siehe `strength/sensitivitaet.py`).
        """
        verschiebung = np.asarray(u, dtype=np.float64)
        if verschiebung.shape != (self.ndof,):
            raise ValueError(
                f"Der Verschiebungsvektor muss die Form ({self.ndof},) haben, angegeben "
                f"ist {verschiebung.shape}."
            )
        ue = verschiebung[self._dofzuordnung]  # (nel, 24)
        if zweite is None:
            ve = ue
        else:
            anderer = np.asarray(zweite, dtype=np.float64)
            if anderer.shape != (self.ndof,):
                raise ValueError(
                    f"Der zweite Vektor muss die Form ({self.ndof},) haben, angegeben "
                    f"ist {anderer.shape}."
                )
            ve = anderer[self._dofzuordnung]
        return np.einsum("ij,jk,ik->i", ue, self.elementmatrix, ve, optimize=True)

    def reaktionskraefte(self, skalierung: np.ndarray, u: np.ndarray) -> np.ndarray:
        """Knotenkraefte aus der Verschiebung, ohne Lager gerechnet: K u."""
        k_ohne = self.zusammenbauen_ohne_lager(skalierung)
        return np.asarray(k_ohne @ np.asarray(u, dtype=np.float64))

    def loese(
        self, skalierung: np.ndarray, kraft: np.ndarray, verfahren: str = "automatisch"
    ) -> np.ndarray:
        """Baut, faktorisiert und loest in einem Schritt.

        Fuer Tests und einzelne Rechnungen. In der Optimierungsschleife werden
        Zusammenbau, Faktorisierung und Loesen getrennt aufgerufen, damit sich
        mehrere Lastfaelle eine Faktorisierung teilen.
        """
        return self.loese_mehrere(skalierung, [kraft], verfahren)[0]

    def loese_mehrere(
        self,
        skalierung: np.ndarray,
        kraefte: Sequence[np.ndarray],
        verfahren: str = "automatisch",
        starts: Sequence[np.ndarray | None] | None = None,
        toleranz: float | None = None,
    ) -> list[np.ndarray]:
        """Loest mehrere Lastfaelle mit **einem** Zusammenbau und **einer** Faktorisierung.

        Je Kraftvektor kommt die Verschiebung zurueck, in der Reihenfolge von `kraefte`. Ohne
        Kraefte gibt es eine leere Liste und keine Rechnung.

        `starts`: je Kraftvektor ein Startwert fuer den iterativen Loeser (oder `None`), etwa die
        Loesung einer benachbarten Materialstufe (Warmstart der Festigkeitspruefung). Ein direkter
        Loeser uebergeht ihn; das Ergebnis aendert er nur im Rahmen der Loesertoleranz.

        `toleranz`: wie bei `faktorisieren`; ohne Angabe `STANDARD_TOLERANZ`.
        """
        if starts is not None and len(starts) != len(kraefte):
            raise ValueError(
                f"Es gibt {len(kraefte)} Kraftvektoren, aber {len(starts)} Startwerte."
            )
        vektoren = []
        for kraft in kraefte:
            kraftvektor = np.asarray(kraft, dtype=np.float64)
            if kraftvektor.shape != (self.ndof,):
                raise ValueError(
                    f"Der Kraftvektor muss die Form ({self.ndof},) haben, angegeben ist "
                    f"{kraftvektor.shape}."
                )
            if np.any(kraftvektor[self.gesperrte_dofs] != 0.0):
                raise ValueError(
                    "Es greifen Kräfte an gesperrten Freiheitsgraden an. Dort laufen sie "
                    "unmittelbar ins Lager und bleiben wirkungslos."
                )
            if self._schraeg[0].size and np.max(
                np.abs(gesperrter_anteil(kraftvektor, self._schraeg)), initial=0.0
            ) > LASTANTEIL_TOLERANZ * max(float(np.max(np.abs(kraftvektor))), 1e-300):
                raise ValueError(
                    "Es greifen Kräfte am Bolzenlager in gesperrter Richtung an. Dort laufen sie "
                    "unmittelbar in den Bolzen und bleiben wirkungslos."
                )
            vektoren.append(kraftvektor)
        if not vektoren:
            return []
        self.pruefe_kraefte(vektoren)
        if self._kontakt is not None:
            return self._loese_mit_kontakt(skalierung, vektoren, verfahren, starts, toleranz)
        k = self.matrix_zum_loesen(skalierung, verfahren)
        loeser = self.faktorisieren(k, verfahren, toleranz, skalierung=skalierung)
        loesungen: list[np.ndarray] = []
        for i, vielfaches in enumerate(vielfache_lasten(vektoren)):
            if vielfaches is not None:
                loesungen.append(vielfaches[1] * loesungen[vielfaches[0]])
            elif starts is None:
                loesungen.append(loeser.solve(vektoren[i]))
            else:
                loesungen.append(loeser.solve(vektoren[i], starts[i]))
        return loesungen

    @property
    def kontakt(self) -> Bolzenkontakt | None:
        """Der Bolzenkontakt (Weg B) oder None."""
        return self._kontakt

    def kontaktmenge(self, nummer: int) -> np.ndarray | None:
        """Die zuletzt stillstehende Kontaktmenge des Lastfalls `nummer` oder None."""
        menge = self._kontakt_gedaechtnis.get(nummer)
        return None if menge is None else menge.copy()

    def kontakt_zugrest(self) -> float:
        """Der größte Zug in N, der bei der letzten Kontaktrechnung am Bolzen hängen blieb, weil
        sein Lösen das Bauteil frei beweglich machte (0: alle Kontaktbedingungen erfüllt)."""
        return max(self._kontakt_zugrest.values(), default=0.0)

    def merke_kontaktmenge(self, nummer: int, anliegend: np.ndarray) -> None:
        """Legt den Anfang der nächsten Kontaktrechnung für Lastfall `nummer` fest."""
        if self._kontakt is None:
            return
        menge = np.asarray(anliegend, dtype=bool)
        if menge.shape != self._kontakt.knoten.shape:
            raise ValueError(
                f"Die Kontaktmenge hat {menge.size} Einträge für {self._kontakt.knoten.size} "
                "Knoten."
            )
        self._kontakt_gedaechtnis[nummer] = menge.copy()

    def lagerung_haelt(self, sperren: Sperren) -> bool:
        """Ob Lager, Federn und diese schrägen Sperren zusammen jede Starrkörperbewegung hemmen."""
        return (
            freie_starrkoerperbewegung(
                self.knotenkoordinaten(),
                np.union1d(self.gesperrte_dofs, self._feder_dofs),
                sperren,
            )
            is None
        )

    def _loese_mit_kontakt(
        self,
        skalierung: np.ndarray,
        vektoren: list[np.ndarray],
        verfahren: str,
        starts: Sequence[np.ndarray | None] | None,
        toleranz: float | None,
    ) -> list[np.ndarray]:
        """Je Lastfall: Kontaktmenge nachführen, bis sie stillsteht (`fem/kontakt.gleiche_aus`).

        Anfang ist die zuletzt stillstehende Menge des Lastfalls (sonst alle anliegend); jede
        weitere Lösung beginnt bei der vorigen. Das Ergebnis hängt davon nicht ab: Die Aufgabe
        ist konvex, ihre Lösung eindeutig.
        """
        kontakt = self._kontakt
        assert kontakt is not None
        # Zwischenmengen grob (`fem/kontakt.KONTAKT_ZWISCHENTOLERANZ`), nur iterativ und nur, wenn
        # die verlangte Toleranz feiner ist; direkt gelöst ist jede Lösung genau.
        iterativ = verfahren in ("amg", "mehrgitter") or (
            verfahren == "automatisch" and self.ndof >= GRENZE_DIREKT_NDOF
        )
        genau = STANDARD_TOLERANZ if toleranz is None else toleranz
        grob = iterativ and genau < KONTAKT_ZWISCHENTOLERANZ
        ergebnisse = []
        for nummer, f in enumerate(vektoren):
            anfang = self._kontakt_gedaechtnis.get(nummer)
            if anfang is not None and not self.lagerung_haelt(kontakt.sperren(anfang)):
                anfang = None
            erster = None if starts is None else starts[nummer]

            def loese(anliegend, start, genau=toleranz, f=f, erster=erster):
                sperren = kontakt.sperren(anliegend)
                teil = self.mit_sperren(sperren)
                vorgabe = start if start is not None else erster
                if vorgabe is not None:
                    vorgabe = projiziere(vorgabe, sperren)
                u = teil.loese_mehrere(
                    skalierung, [f], verfahren, None if vorgabe is None else [vorgabe], genau
                )[0]
                return u, kontaktzustand(kontakt, self, skalierung, u, f)

            ausgleich = gleiche_aus(
                kontakt,
                loese,
                anfang,
                self.lagerung_haelt,
                loese_grob=loese if grob else None,
            )
            self._kontakt_gedaechtnis[nummer] = ausgleich.anliegend
            self._kontakt_zugrest[nummer] = ausgleich.zug_rest
            ergebnisse.append(ausgleich.u)
        return ergebnisse


# Der Ueberhangfilter liefert Dichten, die **knapp ueber 1** liegen koennen.
# Das ist kein Fehler, sondern der Formulierung eigen: Das glatte Minimum
# laesst bei ungleichen Eingaben `sqrt(eps)/2` stehen, mit dem Vorgabewert
# eps = 1e-4 also 0,005. Langelaar (2017) nennt dieselbe Schranke ("maximum
# density overshoot remaining below 0,5 %") und begrenzt die Dichten erst bei
# der Auswertung.
#
# **Abschneiden waere hier falsch.** Ein volles Element kommt mit 1,0044 aus
# dem Filter; auf 1 gekappt waere seine Ableitung exakt null, und der
# Optimierer koennte genau die vollen Elemente nie mehr veraendern. Deshalb
# laeuft der Ueberschwinger durch, Wert und Ableitung bleiben zueinander
# konsistent, und der Fehler ist beziffert: 0,5 % in der Dichte sind mit p = 3
# rund 1,5 % in der Steifigkeit, und nur fuer Elemente an der Schranke.
#
# Der Spielraum ist doppelt so gross wie die Schranke. Wird eps veraendert,
# gehoert er nachgezogen.
DICHTE_SPIELRAUM = 0.01


def simp_skalierung(
    dichte: np.ndarray, e_min: float = 1e-9, strafexponent: float = 3.0
) -> np.ndarray:
    """SIMP-Interpolation: s = E_min + rho^p (1 - E_min).

    Konzept, M2, Ablauf einer Iteration: "s = E_min + rho^p (1 - E_min)".
    """
    rho = np.asarray(dichte, dtype=np.float64)
    if np.any(rho < -1e-12) or np.any(rho > 1.0 + DICHTE_SPIELRAUM):
        raise ValueError(
            f"Die Dichte muss zwischen 0 und {1.0 + DICHTE_SPIELRAUM} liegen, angegeben ist "
            f"der Bereich {rho.min():.4g} bis {rho.max():.4g}."
        )
    if not (0.0 < e_min < 1.0):
        raise ValueError(f"E_min muss zwischen 0 und 1 liegen, angegeben ist {e_min}.")
    return e_min + np.clip(rho, 0.0, None) ** strafexponent * (1.0 - e_min)


def nachgiebigkeit_und_ableitung(
    operator: FEOperator,
    dichte: np.ndarray,
    kraefte: list[np.ndarray] | tuple[np.ndarray, ...],
    gewichte: np.ndarray | None = None,
    e_min: float = 1e-9,
    strafexponent: float = 3.0,
    verfahren: str = "automatisch",
) -> tuple[float, np.ndarray]:
    """Nachgiebigkeit und ihre Ableitung nach der Dichte.

    Konzept, M2, "Ablauf einer Iteration (verbindlich)", Schritte 3 bis 5:

        s = E_min + rho^p (1 - E_min);  K = Summe s_e KE0
        je Lastfall: u = K^-1 f,  c_k = f^T u,  ce_k = u_e^T KE0 u_e
        c = Summe w_k c_k
        dc/drho_e = -p rho^(p-1) (1 - E_min) Summe w_k ce_k

    Mehrere Lastfaelle teilen sich eine Faktorisierung, wie das Konzept es
    unter "Regeln fuer die Numerik" verlangt.

    Die Nachgiebigkeit ist selbstadjungiert -- es braucht keine zusaetzliche
    Loesung fuer die Ableitung. Das Vorzeichen ist negativ: Mehr Material macht
    steifer.

    Args:
        operator: Der FE-Operator.
        dichte: Volle Dichte je Element, Form (nel,), Werte in [0, 1].
        kraefte: Ein Kraftvektor je Lastfall.
        gewichte: Gewichte der Lastfaelle. Ohne Angabe alle 1, wie im Konzept
            fuer Version 1 festgelegt.
        e_min: Steifigkeit leerer Elemente als Anteil.
        strafexponent: Der SIMP-Exponent p.
        verfahren: Loeserwahl, siehe `waehle_loeser`.

    Returns:
        Die gewichtete Nachgiebigkeit und ihre Ableitung nach der Dichte,
        Form (nel,).
    """
    rho = np.asarray(dichte, dtype=np.float64)
    if rho.shape != (operator.nel,):
        raise ValueError(
            f"Die Dichte muss die Form ({operator.nel},) haben, angegeben ist {rho.shape}."
        )
    lastfaelle = [np.asarray(f, dtype=np.float64) for f in kraefte]
    if not lastfaelle:
        raise ValueError("Es wurde kein Lastfall übergeben.")
    w = (
        np.ones(len(lastfaelle))
        if gewichte is None
        else np.asarray(gewichte, dtype=np.float64).ravel()
    )
    if w.size != len(lastfaelle):
        raise ValueError(f"Es gibt {len(lastfaelle)} Lastfälle, aber {w.size} Gewichte.")

    skalierung = simp_skalierung(rho, e_min=e_min, strafexponent=strafexponent)
    k = operator.matrix_zum_loesen(skalierung, verfahren)
    loeser = operator.faktorisieren(k, verfahren, skalierung=skalierung)
    loesungen = [loeser.solve(f) for f in lastfaelle]
    return nachgiebigkeit_aus_loesungen(
        operator,
        rho,
        lastfaelle,
        loesungen,
        gewichte=w,
        e_min=e_min,
        strafexponent=strafexponent,
    )


def nachgiebigkeit_aus_loesungen(
    operator: FEOperator,
    dichte: np.ndarray,
    kraefte: Sequence[np.ndarray],
    loesungen: Sequence[np.ndarray],
    gewichte: np.ndarray | None = None,
    e_min: float = 1e-9,
    strafexponent: float = 3.0,
    volumen: Sequence[Any] | None = None,
) -> tuple[float, np.ndarray]:
    """Nachgiebigkeit und Ableitung aus **fertigen** Loesungen.

    `volumen` ist je Lastfall die Matrix V der Volumenlast (Form (ndof, nel)) oder None; `kraefte`
    sind dann die Lasten bei dieser Dichte (`f = f_fest + V rho`). Die Last haengt von der Dichte
    ab, also kommt zur Ableitung `+2 V^T u` dazu:
    `dc/drho = -s'(rho) u_e^T K_e u_e + 2 (V^T u)_e`.

    **Warum getrennt.** Die Faktorisierung ist der teure Teil einer Iteration,
    und das Konzept verlangt, dass die adjungierte Loesung der
    Festigkeitsbedingung dieselbe benutzt. Wer beide Groessen braucht, baut
    einmal zusammen, faktorisiert einmal, loest einmal je Lastfall und ruft
    dann diese Funktion und `strength.sensitivitaet.festigkeit_und_ableitung`
    mit denselben Loesungen. `nachgiebigkeit_und_ableitung` bleibt die bequeme
    Fassung fuer Tests und einzelne Rechnungen.
    """
    rho = np.asarray(dichte, dtype=np.float64)
    w = (
        np.ones(len(loesungen))
        if gewichte is None
        else np.asarray(gewichte, dtype=np.float64).ravel()
    )
    nachgiebigkeit = 0.0
    energie = np.zeros(operator.nel, dtype=np.float64)
    lastterm = np.zeros(operator.nel, dtype=np.float64)
    matrizen = [None] * len(loesungen) if volumen is None else list(volumen)
    if len(matrizen) != len(loesungen):
        raise ValueError(f"Es gibt {len(loesungen)} Lastfälle, aber {len(matrizen)} Volumenlasten.")
    for gewicht, f, u, v in zip(w, kraefte, loesungen, matrizen, strict=True):
        nachgiebigkeit += float(gewicht) * float(np.asarray(f) @ u)
        energie += float(gewicht) * operator.elementenergie(u)
        if v is not None:
            lastterm += float(gewicht) * 2.0 * np.asarray(v.T @ u)

    # d s / d rho = p rho^(p-1) (1 - E_min); die Kette ergibt das Minuszeichen.
    with np.errstate(divide="ignore", invalid="ignore"):
        ableitung_der_skalierung = strafexponent * rho ** (strafexponent - 1.0) * (1.0 - e_min)
    ableitung_der_skalierung = np.where(
        np.isfinite(ableitung_der_skalierung), ableitung_der_skalierung, 0.0
    )
    return nachgiebigkeit, -ableitung_der_skalierung * energie + lastterm
