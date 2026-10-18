"""Lineare Loeser hinter einer gemeinsamen Schnittstelle.

Konzept, "Austauschbare Schnittstellen": "`LinearSolver`: `factorize(K)` und
`solve(rhs)`. Implementierungen: direkter Sparse-Loeser, vorkonditioniertes CG,
Multigrid, spaeter GPU. Die Wahl richtet sich nach Groesse und Speicher; was auf
deinem Rechner gewinnt, entscheidet M0."

M0 hat entschieden (Spike A, siehe docs/befunde.md): **AMG mit den
Starrkoerpermoden als Nahnullraum**. Nicht weil es bei jeder Groesse das
schnellste ist, sondern weil seine Iterationszahl ueber die Groessen flach
bleibt (15 / 19 / 18 bei 16.000 / 57.344 / 153.600 Elementen), waehrend sie bei
CG mit Jacobi waechst (231 / 329 / 500). Der direkte Loeser braucht bei 16.000
Elementen bereits 45 s und 2 GB und scheidet darueber aus.
"""

from __future__ import annotations

from typing import Protocol

import numpy as np
import scipy.sparse as sp

# Bis zu dieser Zahl an Freiheitsgraden ist der direkte Loeser schneller als der
# Aufbau einer AMG-Hierarchie (gemessen in Spike A: bei 7.623 Freiheitsgraden
# 0,55 s direkt). Darueber waechst er zu stark.
GRENZE_DIREKT_NDOF = 12_000

STANDARD_TOLERANZ = 1e-8
STANDARD_MAXIT = 2000

# Um wie viel das **echte** Residuum die angeforderte Toleranz ueberschreiten
# darf, bevor die Loesung verworfen wird. Gemessen an einem Kragbalken mit
# 20x10x10 Elementen erreicht der AMG bei einer Toleranz von 1e-8 ein echtes
# Residuum von 5,2e-9, liegt also schon von sich aus darunter. Der Faktor
# zehn laesst Luft fuer schlechter konditionierte Aufgaben, ohne eine
# unbrauchbare Loesung durchzulassen.
RESIDUUM_FAKTOR = 10.0


class Loeser(Protocol):
    """Ein faktorisierter oder vorbereiteter Loeser fuer eine feste Matrix."""

    def solve(self, rechte_seite: np.ndarray) -> np.ndarray:
        """Loest K u = rechte_seite."""
        ...

    def speicher_bytes(self) -> int:
        """Wie viele Bytes die eigenen Datenstrukturen belegen.

        **Gezaehlt, nicht gemessen.** Der Planer soll den Speicher vor dem
        Lauf nennen (Konzept, "Regeln fuer die Numerik"). Der
        Prozessspeicher waere die ehrlichere Groesse, aber er haengt an der
        Speicherbereinigung und an allem, was vorher lief -- zweimal
        dieselbe Aufgabe ergibt zwei Zahlen. Gezaehlte Felder sind
        wiederholbar und nachrechenbar. Was fehlt, sind Zwischenergebnisse
        und der Rest des Prozesses; der Loeser ist bei dieser Aufgabe
        jedoch der groesste Posten.
        """
        ...


class DirekterLoeser:
    """Direkte Zerlegung mit SciPy (SuperLU).

    Genau, aber Speicher und Zeit wachsen stark. Fuer kleine Aufgaben und als
    Gegenprobe in Tests.
    """

    def __init__(self, k: sp.spmatrix) -> None:
        from scipy.sparse.linalg import splu  # noqa: PLC0415

        self._zerlegung = splu(sp.csc_matrix(k))

    def solve(self, rechte_seite: np.ndarray) -> np.ndarray:
        """Loest K u = rechte_seite."""
        return np.asarray(self._zerlegung.solve(np.asarray(rechte_seite, dtype=np.float64)))

    def speicher_bytes(self) -> int:
        """Die Bytes von L und U samt Zeigern und Permutationen.

        Gerechnet aus `nnz` statt aus `L` und `U` selbst: Der Zugriff auf
        diese beiden Eigenschaften baut die Matrizen jedes Mal neu auf und
        wuerde den Speicher, den wir schaetzen wollen, zwischenzeitlich
        verdoppeln.

        Je Nichtnull ein Wert (8 Byte) und ein Zeilenindex (4 Byte), dazu
        je Matrix ein Spaltenzeiger und die beiden Permutationen.
        """
        n = int(self._zerlegung.shape[0])
        return int(self._zerlegung.nnz) * 12 + 2 * (n + 1) * 4 + 2 * n * 4


class AmgLoeser:
    """CG mit algebraischem Mehrgitter (pyamg, smoothed aggregation).

    Die Starrkoerpermoden gehen als Nahnullraum ein. Das ist bei elastischen
    Problemen der uebliche Weg und der Grund, warum die Iterationszahl mit der
    Groesse nicht waechst.

    Hinweis: Die Randbedingungen stecken bereits in K (Zeile und Spalte genullt,
    ein Wert auf der Diagonalen). Die Starrkoerpermoden liegen damit nicht mehr
    exakt im Nullraum; als Naeherung sind sie trotzdem richtig und wirksam.
    """

    def __init__(
        self,
        k: sp.spmatrix,
        starrkoerpermoden: np.ndarray,
        toleranz: float = STANDARD_TOLERANZ,
        maxit: int = STANDARD_MAXIT,
    ) -> None:
        import pyamg  # noqa: PLC0415

        moden = np.asarray(starrkoerpermoden, dtype=np.float64)
        if moden.ndim != 2 or moden.shape[0] != k.shape[0]:
            raise ValueError(
                f"Die Starrkoerpermoden muessen die Form ({k.shape[0]}, 6) haben, "
                f"angegeben ist {moden.shape}."
            )
        self._matrix = sp.csr_matrix(k)
        self._hierarchie = pyamg.smoothed_aggregation_solver(self._matrix, B=moden)
        self._toleranz = toleranz
        self._maxit = maxit
        self.iterationen: int | None = None
        self.residuum: float | None = None
        """Das echte Residuum der letzten Loesung, ||K u - b|| / ||b||."""

    def solve(self, rechte_seite: np.ndarray) -> np.ndarray:
        """Loest K u = rechte_seite und prueft das Ergebnis nach.

        **Die Nachpruefung ist kein Zierrat.** Ein iterativer Loeser, der seine
        Iterationsgrenze erreicht, gibt zurueck, was er bis dahin hat -- ohne
        Fehler. Nachgemessen an einem Kragbalken: Mit einer Grenze von einer
        einzigen Iteration liefert er eine Nachgiebigkeit von 10,135 statt
        10,570, also 4 % daneben, und sagt nichts. In einer
        Optimierungsschleife wuerde das nicht nur den Zielwert verfaelschen,
        sondern auch alle Ableitungen, und der ganze Lauf waere wertlos.

        Geprueft wird am **echten** Residuum ||K u - b|| / ||b||, nicht am
        Abbruchkriterium des Loesers. Genau diese Verwechslung hat in M0 schon
        einmal zu einer um Faktor 400 falschen Zeitmessung gefuehrt (Fehler 4
        in `docs/arbeitsstand.md`).

        Raises:
            RuntimeError: wenn das Residuum die Toleranz um mehr als den
                Faktor `RESIDUUM_FAKTOR` verfehlt.
        """
        b = np.asarray(rechte_seite, dtype=np.float64)
        verlauf: list[float] = []
        u = np.asarray(
            self._hierarchie.solve(
                b, tol=self._toleranz, accel="cg", residuals=verlauf, maxiter=self._maxit
            )
        )
        self.iterationen = max(len(verlauf) - 1, 0)

        norm_b = float(np.linalg.norm(b))
        if norm_b == 0.0:
            self.residuum = 0.0
            return u
        self.residuum = float(np.linalg.norm(self._matrix @ u - b) / norm_b)
        grenze = RESIDUUM_FAKTOR * self._toleranz
        if self.residuum > grenze:
            raise RuntimeError(
                f"Der AMG-Loeser hat nach {self.iterationen} Iterationen ein Residuum von "
                f"{self.residuum:.3e} statt der geforderten {grenze:.3e}. Die Loesung ist "
                "unbrauchbar und wird nicht zurueckgegeben. "
                "Haeufige Ursachen: freischwebende Materialinseln ohne Anbindung an ein "
                "Lager, eine zu niedrige Iterationsgrenze, oder ein E_min, das zu klein "
                "fuer die Kondition der Aufgabe ist."
            )
        return u

    def speicher_bytes(self) -> int:
        """Die Bytes aller Ebenen der Hierarchie.

        Je Ebene die Systemmatrix, die beiden Uebertragungen und der
        Nahnullraum. **Die Systemmatrix der feinsten Ebene ist mitgezaehlt**
        -- sie ist Teil dessen, was die Hierarchie haelt, und der Planer
        weist den Speicher der Matrix daneben noch einmal fuer sich aus.
        """
        summe = 0
        for ebene in self._hierarchie.levels:
            for name in ("A", "P", "R"):
                feld = getattr(ebene, name, None)
                if feld is not None and hasattr(feld, "data"):
                    summe += int(feld.data.nbytes + feld.indices.nbytes + feld.indptr.nbytes)
            nahnullraum = getattr(ebene, "B", None)
            if nahnullraum is not None:
                summe += int(np.asarray(nahnullraum).nbytes)
        return summe


def starrkoerpermoden(knotenkoordinaten: np.ndarray) -> np.ndarray:
    """Die sechs Starrkoerperbewegungen als Spalten eines (ndof, 6)-Feldes.

    Drei Verschiebungen und drei Drehungen um den Ursprung. Freiheitsgrad =
    3 * Knoten + Richtung.
    """
    koord = np.asarray(knotenkoordinaten, dtype=np.float64)
    if koord.ndim != 2 or koord.shape[1] != 3:
        raise ValueError(
            f"Die Knotenkoordinaten muessen die Form (nknoten, 3) haben, "
            f"angegeben ist {koord.shape}."
        )
    ndof = 3 * koord.shape[0]
    moden = np.zeros((ndof, 6), dtype=np.float64)
    for richtung in range(3):
        moden[richtung::3, richtung] = 1.0
    for achse in range(3):
        omega = np.zeros(3)
        omega[achse] = 1.0
        moden[:, 3 + achse] = np.cross(omega, koord).ravel()
    return moden


def waehle_loeser(
    k: sp.spmatrix,
    knotenkoordinaten: np.ndarray | None = None,
    verfahren: str = "automatisch",
) -> Loeser:
    """Baut den Loeser fuer eine Matrix.

    Args:
        k: Die Systemmatrix, Randbedingungen bereits eingebaut.
        knotenkoordinaten: Form (nknoten, 3); noetig fuer AMG.
        verfahren: "automatisch", "direkt" oder "amg".

    Die automatische Wahl folgt der Messung aus Spike A: unterhalb von
    GRENZE_DIREKT_NDOF Freiheitsgraden der direkte Loeser, darueber AMG.

    Raises:
        ValueError: bei unbekanntem Verfahren oder fehlenden Koordinaten.
    """
    if verfahren not in ("automatisch", "direkt", "amg"):
        raise ValueError(
            f"Unbekanntes Loeserverfahren '{verfahren}'. Moeglich sind 'automatisch', "
            "'direkt' und 'amg'."
        )
    if verfahren == "automatisch":
        verfahren = "direkt" if k.shape[0] < GRENZE_DIREKT_NDOF else "amg"

    if verfahren == "direkt":
        return DirekterLoeser(k)

    if knotenkoordinaten is None:
        raise ValueError(
            "AMG braucht die Knotenkoordinaten fuer die Starrkoerpermoden; es wurden keine "
            "uebergeben."
        )
    return AmgLoeser(k, starrkoerpermoden(knotenkoordinaten))
