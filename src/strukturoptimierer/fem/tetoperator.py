"""Steifigkeitsmatrix auf einem Tetraedernetz, mit festem Nichtnullmuster.

Versuchszweig `versuch/tetraeder`. skfem braucht für den Zusammenbau einer
quadratischen Steifigkeitsmatrix 91 s bei 54.000 Tetraedern und 318 s bei
162.000 -- je Iteration nicht tragbar. Die Elementmatrizen ändern sich aber
nicht, nur ihre Skalierung. Dieser Operator berechnet sie einmal und baut je
Iteration nur den Wertevektor neu (CLAUDE.md: Nichtnullmuster und Indexlisten
einmal, je Iteration nur die Werte).

**Wie der Zusammenbau läuft.** skfem liefert die Elementmatrizen als flache
Liste in der Reihenfolge `(Spalte, Zeile, Element)`. Die Skalierung wirkt
über die letzte Achse und braucht kein Nachschlagen. Eingesammelt wird mit
`np.bincount` über eine einmal berechnete Zuordnung "Eintrag -> Platz in der
CSR-Matrix". Einträge, die ein Lager berühren, zeigen auf einen Papierkorb-
Platz hinter dem Muster und fallen so ohne Multiplikation heraus.

**Lager** sind Zeile und Spalte genullt und die Diagonale gleich eins, wie im
Voxelmodell (`FEOperator`).
"""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp

from strukturoptimierer.validation.tetraeder_fe import (
    baue_basis,
    doflagen,
    steifigkeitsform,
)


class TetOperator:
    """Die Steifigkeit eines Tetraedernetzes als Funktion der Skalierung je Tetraeder.

    Args:
        knoten: Knotenkoordinaten in mm, Form (n, 3).
        tetraeder: Elementverweise, Form (m, 4), nullbasiert.
        c_matrix: Konstitutivmatrix des vollen Werkstoffs, 6x6, in MPa.
        gesperrte_dofs: Die Freiheitsgrade der Lager.
        ordnung: 1 oder 2. Für die Optimierung ist 2 der Normalfall; 1 ist laut
            Messung für Spannungen unbrauchbar ungenau.

    Raises:
        ValueError: ohne Lager, oder bei falschen Formen.
    """

    def __init__(
        self,
        knoten: np.ndarray,
        tetraeder: np.ndarray,
        c_matrix: np.ndarray,
        gesperrte_dofs: np.ndarray,
        ordnung: int = 2,
    ) -> None:
        gesperrt = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64).ravel())
        if gesperrt.size == 0:
            raise ValueError(
                "Das FE-Modell braucht mindestens einen gesperrten Freiheitsgrad. Ohne Lager "
                "ist die Aufgabe nicht lösbar -- das Bauteil könnte sich frei bewegen."
            )

        self.konstitutivmatrix = np.asarray(c_matrix, dtype=np.float64)
        self.knoten = np.asarray(knoten, dtype=np.float64)
        self.tetraeder = np.asarray(tetraeder, dtype=np.int64)
        self.basis = baue_basis(self.knoten, self.tetraeder, ordnung)
        self.ordnung = ordnung
        self.ndof = int(self.basis.N)
        self.anzahl_tetraeder = int(self.tetraeder.shape[0])
        self.element_dofs = np.asarray(self.basis.element_dofs, dtype=np.int64)
        self.dof_orte = doflagen(self.basis)

        if gesperrt.min() < 0 or gesperrt.max() >= self.ndof:
            raise ValueError(
                f"Die gesperrten Freiheitsgrade müssen zwischen 0 und {self.ndof - 1} liegen."
            )
        self.gesperrte_dofs = gesperrt
        self.freie_dofs = np.setdiff1d(np.arange(self.ndof), gesperrt)

        self._baue_muster(c_matrix)
        self._baue_spannungsbasis()

    def _baue_spannungsbasis(self) -> None:
        """B und C·B an den vier Stützpunkten der Dichtemittelung."""
        from skfem import Basis
        from skfem.helpers import sym_grad

        from strukturoptimierer.design.tetabbildung import _BARYZENTRISCH, ANZAHL_STUETZPUNKTE
        from strukturoptimierer.validation.tetraeder_fe import _SCHUB_AB, _VOIGT

        basis = Basis(
            self.basis.mesh,
            self.basis.elem,
            quadrature=(_BARYZENTRISCH[:, 1:].T, np.full(ANZAHL_STUETZPUNKTE, 1.0 / 24.0)),
        )
        matrix = []
        for j in range(basis.Nbfun):
            eps = sym_grad(basis.basis[j][0])
            matrix.append(
                [(2.0 if k >= _SCHUB_AB else 1.0) * eps[i, j] for k, (i, j) in enumerate(_VOIGT)]
            )
        self._b_spannung = np.asarray(matrix).swapaxes(0, 1)
        self._cb_spannung = np.einsum("ik,kjme->ijme", self.konstitutivmatrix, self._b_spannung)

    def spannungen(self, verschiebung: np.ndarray) -> np.ndarray:
        """Spannungen an den vier Stützpunkten, Form (Tetraeder, 4, 6)."""
        u = np.asarray(verschiebung, dtype=np.float64)
        if u.shape != (self.ndof,):
            raise ValueError(
                f"Der Verschiebungsvektor muss die Form ({self.ndof},) haben, "
                f"angegeben ist {u.shape}."
            )
        dehnung = np.einsum("kjme,jm->mke", self._b_spannung, u[self.element_dofs])
        return np.einsum("ij,mjk->mik", self.konstitutivmatrix, dehnung).transpose(0, 2, 1)

    def spannungen_rueckwaerts(self, d_sigma: np.ndarray, s_q: np.ndarray) -> np.ndarray:
        """Adjungierte der gemittelten Spannungsabbildung `mean(s_q * C B u)`."""
        d_sigma = np.asarray(d_sigma, dtype=np.float64)
        s_q = np.asarray(s_q, dtype=np.float64)
        if d_sigma.shape != (self.anzahl_tetraeder, 6):
            raise ValueError(f"d_sigma braucht die Form ({self.anzahl_tetraeder}, 6).")
        if s_q.shape != (self.anzahl_tetraeder, 4):
            raise ValueError(f"s_q braucht die Form ({self.anzahl_tetraeder}, 4).")
        je_element = np.einsum("mi,mp,ijmp->jm", d_sigma, s_q, self._cb_spannung) / 4.0
        ergebnis = np.zeros(self.ndof, dtype=np.float64)
        np.add.at(ergebnis, self.element_dofs, je_element)
        ergebnis[self.gesperrte_dofs] = 0.0
        return ergebnis

    def _baue_muster(self, c_matrix: np.ndarray) -> None:
        """Elementmatrizen und Zuordnung zur CSR-Matrix, einmal."""
        m, lokal = self.anzahl_tetraeder, self.element_dofs.shape[0]
        coo = steifigkeitsform(c_matrix).coo_data(self.basis)
        daten = np.asarray(coo.data, dtype=np.float64)
        zeilen = np.asarray(coo.indices[0], dtype=np.int64)
        spalten = np.asarray(coo.indices[1], dtype=np.int64)

        # **Die Reihenfolge ist (Spalte, Zeile, Element)**, nicht (Zeile,
        # Spalte, Element), wie man zuerst annimmt -- gemessen, indem alle
        # sechs Achsenfolgen gegen die Indexlisten gehalten wurden. Bei einer
        # symmetrischen Matrix bliebe die Verwechslung folgenlos und wäre
        # trotzdem falsch dokumentiert. Geprüft wird bei jedem Aufbau und
        # nicht nur einmal von Hand: Es ist skfems Vereinbarung, keine
        # Zusicherung, und stimmt sie nicht, wäre jede Skalierung still dem
        # falschen Tetraeder zugeordnet.
        stelle = np.arange(daten.size)
        element = stelle % m
        spalte_lokal = (stelle // m) // lokal
        zeile_lokal = (stelle // m) % lokal
        if not (
            np.array_equal(zeilen, self.element_dofs[zeile_lokal, element])
            and np.array_equal(spalten, self.element_dofs[spalte_lokal, element])
        ):
            raise RuntimeError(
                "skfem liefert die Elementmatrizen nicht in der Reihenfolge "
                "(Spalte, Zeile, Element), von der der Zusammenbau ausgeht."
            )

        self._ke = daten.reshape(lokal, lokal, m)

        schluessel = zeilen * self.ndof + spalten
        muster, zuordnung = np.unique(schluessel, return_inverse=True)
        self._muster_groesse = int(muster.size)

        fest = np.zeros(self.ndof, dtype=bool)
        fest[self.gesperrte_dofs] = True
        beruehrt = fest[zeilen] | fest[spalten]
        # Papierkorb: ein Platz hinter dem Muster.
        self._zuordnung = np.where(beruehrt, self._muster_groesse, zuordnung).astype(np.int64)

        diagonale = self.gesperrte_dofs * self.ndof + self.gesperrte_dofs
        platz = np.searchsorted(muster, diagonale)
        if not np.array_equal(muster[platz], diagonale):
            raise RuntimeError("Ein gesperrter Freiheitsgrad steht in keinem Element.")
        self._diagonale_fest = platz

        self._indptr = np.concatenate(
            [[0], np.cumsum(np.bincount(muster // self.ndof, minlength=self.ndof))]
        ).astype(np.int64)
        self._indices = (muster % self.ndof).astype(np.int32)

    def zusammenbauen(self, skalierung: np.ndarray) -> sp.csr_matrix:
        """K = Summe s_e K_e,0 mit eingebauten Lagern.

        Args:
            skalierung: Ein Faktor je Tetraeder, Form (m,), alle positiv. Leere
                Bereiche brauchen E_min (etwa 1e-9), sonst wird die Matrix
                singulär.

        Raises:
            ValueError: bei falscher Form oder nichtpositiven Werten.
        """
        s = np.asarray(skalierung, dtype=np.float64)
        if s.shape != (self.anzahl_tetraeder,):
            raise ValueError(
                f"Die Skalierung braucht einen Wert je Tetraeder ({self.anzahl_tetraeder}), "
                f"angegeben ist die Form {s.shape}."
            )
        if not np.all(np.isfinite(s)) or np.any(s <= 0.0):
            raise ValueError(
                "Die Skalierung muss überall positiv und endlich sein. Leere Tetraeder "
                "brauchen E_min (etwa 1e-9), sonst wird die Matrix singulär."
            )
        gewichtet = (self._ke * s).ravel()
        werte = np.bincount(self._zuordnung, weights=gewichtet, minlength=self._muster_groesse + 1)[
            : self._muster_groesse
        ]
        werte[self._diagonale_fest] = 1.0
        return sp.csr_matrix((werte, self._indices, self._indptr), shape=(self.ndof, self.ndof))

    def elementenergie(self, u: np.ndarray, zweite: np.ndarray | None = None) -> np.ndarray:
        """`u_e^T K_e,0 v_e` je Tetraeder, ohne `zweite` mit `v = u`."""
        verschiebung = np.asarray(u, dtype=np.float64)
        if verschiebung.shape != (self.ndof,):
            raise ValueError(
                f"Der Verschiebungsvektor muss die Form ({self.ndof},) haben, angegeben "
                f"ist {verschiebung.shape}."
            )
        ue = verschiebung[self.element_dofs]
        if zweite is None:
            ve = ue
        else:
            anderer = np.asarray(zweite, dtype=np.float64)
            if anderer.shape != (self.ndof,):
                raise ValueError(
                    f"Der zweite Vektor muss die Form ({self.ndof},) haben, angegeben "
                    f"ist {anderer.shape}."
                )
            ve = anderer[self.element_dofs]
        return np.einsum("ie,ije,je->e", ue, self._ke, ve, optimize=True)
