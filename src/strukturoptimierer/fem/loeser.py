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

# **Der Keim, mit dem die AMG-Hierarchie entsteht.**
#
# `pyamg.smoothed_aggregation_solver` glaettet die Prolongation mit Jacobi
# und braucht dafuer den Spektralradius. `approximate_spectral_radius`
# schaetzt ihn mit Lanczos und nimmt dazu laut eigener Dokumentation "a
# random initial guess", wenn keiner uebergeben wird. Der geschaetzte
# Radius schwankt leicht, damit die Daempfung, damit der ganze weitere Weg.
#
# Gemessen an einem eingespannten Quader, dreimal geloest:
#
#   ohne Keim   0,037691919403119493 / ...195 / ...542
#   mit Keim    0,037691919403119473  (dreimal gleich)
#
# Fuer sich genommen sind das 1e-16. Das Abbruchkriterium der Schleife
# liegt aber mit 5e-3 im Bereich seiner eigenen Schwankung -- zwei
# Durchgaenge desselben Laufs brachen bei 113 und bei 114 Iterationen ab
# und endeten zwei Prozent auseinander. Aufgefallen ist es, weil ein
# Vergleich zweier Einstellungen dadurch wertlos wurde.
#
# CLAUDE.md verlangt "Zufall nur mit festem Seed". Das galt fuer den
# eigenen Code; hier unterlief es eine Abhaengigkeit.
#
# **Die Zahl selbst ist beliebig** -- gebraucht wird, dass sie feststeht.
LOESER_KEIM = 0

# **Womit die Optimierung sucht, nicht womit sie nachweist.** Das Konzept
# fuehrt die Loeser-Toleranz als interne Konstante mit [A] ("Startwerte,
# M2 stimmt sie ab"). Abgestimmt wurde sie am Bauteil aus `examples`,
# 40 Iterationen auf 3 mm Voxelkante:
#
#   Toleranz   Zeit     Krylov je Loesung   Nachgiebigkeit
#   1e-8      181,9 s         33,9            9,510673
#   1e-6      153,8 s         26,6            9,510029
#   1e-4      125,2 s         18,7            9,508738
#   1e-2       91,8 s          9,4            9,507390
#
# Volumen und Grauanteil bleiben ueber alle Faelle gleich, die
# Nachgiebigkeit weicht bei 1e-4 um 0,02 Prozent ab. Gewaehlt ist 1e-4 und
# nicht 1e-2: Der Gewinn von 1e-4 auf 1e-2 ist ein knappes Drittel, der
# Abstand zur geprueften Genauigkeit aber vier Groessenordnungen, und das
# Residuum bliebe nur noch eine Stelle unter dem, was die Spannungen
# tragen muessen.
#
# Amir, Aage und Lazarov (2014) messen denselben Faktor zwei an einem
# 3D-Kragarm (364 auf 183 s) und begruenden ihn: Solange der Entwurf sich
# bewegt, genuegt eine Naeherung. Amir (IJNME 2021) zeigt dasselbe mit
# Spannungsnebenbedingungen.
#
# **Der Nachweis bleibt bei STANDARD_TOLERANZ.** `nachrechnung.py` und
# `planer.py` fordern hier nichts an; was im Bericht steht, ist auf acht
# Stellen gerechnet.
SUCHTOLERANZ = 1e-4

# Um wie viel das **echte** Residuum die angeforderte Toleranz ueberschreiten
# darf, bevor die Loesung verworfen wird. Gemessen an einem Kragbalken mit
# 20x10x10 Elementen erreicht der AMG bei einer Toleranz von 1e-8 ein echtes
# Residuum von 5,2e-9, liegt also schon von sich aus darunter. Der Faktor
# zehn laesst Luft fuer schlechter konditionierte Aufgaben, ohne eine
# unbrauchbare Loesung durchzulassen.
RESIDUUM_FAKTOR = 10.0


class Loeser(Protocol):
    """Ein faktorisierter oder vorbereiteter Loeser fuer eine feste Matrix."""

    def solve(self, rechte_seite: np.ndarray, start: np.ndarray | None = None) -> np.ndarray:
        """Loest K u = rechte_seite, wahlweise von `start` aus."""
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

    def solve(self, rechte_seite: np.ndarray, start: np.ndarray | None = None) -> np.ndarray:
        """Loest K u = rechte_seite.

        `start` wird entgegengenommen und **nicht benutzt**: Eine Zerlegung
        kennt keinen Startwert. Das Argument steht hier, damit beide Loeser
        dieselbe Schnittstelle haben und die Schleife nicht unterscheiden
        muss, welcher gerade rechnet.
        """
        del start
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
                f"Die Starrkörpermoden müssen die Form ({k.shape[0]}, 6) haben, "
                f"angegeben ist {moden.shape}."
            )
        if not np.isfinite(toleranz) or toleranz <= 0.0:
            raise ValueError(
                f"Die Toleranz des Lösers muss positiv und endlich sein, angegeben ist {toleranz}."
            )
        self._matrix = sp.csr_matrix(k)
        # **Der Keim wird gesetzt und danach zurueckgegeben.** pyamg greift
        # auf die Vorgabequelle von NumPy zu; sie dauerhaft umzustellen
        # waere ein Eingriff in den Zufall des Aufrufers, und das Konzept
        # verlangt reine Funktionen ohne globalen Zustand. Gesichert wird
        # deshalb der Zustand, nicht nur der Keim.
        #
        # **NPY002 gilt hier nicht**, und das ist keine Bequemlichkeit: Ruff
        # verlangt zu Recht `np.random.Generator` statt der alten globalen
        # Quelle -- aber pyamg greift genau auf diese zu, und ein eigener
        # Generator bliebe wirkungslos. Zu steuern ist die Quelle, die die
        # Abhaengigkeit benutzt, nicht die, die uns lieber waere.
        zustand = np.random.get_state()  # noqa: NPY002
        try:
            np.random.seed(LOESER_KEIM)  # noqa: NPY002
            self._hierarchie = pyamg.smoothed_aggregation_solver(self._matrix, B=moden)
        finally:
            np.random.set_state(zustand)  # noqa: NPY002
        self._toleranz = toleranz
        self._maxit = maxit
        self.iterationen: int | None = None
        self.residuum: float | None = None
        """Das echte Residuum der letzten Lösung, ||K u - b|| / ||b||."""

    def solve(self, rechte_seite: np.ndarray, start: np.ndarray | None = None) -> np.ndarray:
        """Loest K u = rechte_seite und prueft das Ergebnis nach.

        **Mit `start` beginnt CG dort, wo die vorige Iteration aufgehoert
        hat.** Von einem Entwurfsschritt zum naechsten aendert sich das
        Verschiebungsfeld wenig; Wang, de Sturler und Paulino bauen darauf
        ihr Krylov-Recycling, und der einfachste Fall davon ist der
        Startvektor. Gemessen am Bauteil aus `examples`: 33,9 statt 30,7
        Iterationen je Loesung bei 1e-8, zusammen mit der Suchtoleranz
        181,9 auf 112,2 s. Auf die **Loesung** wirkt er nicht, nur auf den
        Weg dorthin -- die Nachpruefung unten gilt unveraendert.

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
        x0 = None
        if start is not None:
            x0 = np.asarray(start, dtype=np.float64)
            if x0.shape != b.shape:
                raise ValueError(
                    f"Der Startvektor muss die Form {b.shape} haben, angegeben ist {x0.shape}."
                )
        verlauf: list[float] = []
        u = np.asarray(
            self._hierarchie.solve(
                b,
                x0=x0,
                tol=self._toleranz,
                accel="cg",
                residuals=verlauf,
                maxiter=self._maxit,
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
                f"Der AMG-Löser hat nach {self.iterationen} Iterationen ein Residuum von "
                f"{self.residuum:.3e} statt der geforderten {grenze:.3e}. Die Lösung ist "
                "unbrauchbar und wird nicht zurückgegeben. "
                "Häufige Ursachen: freischwebende Materialinseln ohne Anbindung an ein "
                "Lager, eine zu niedrige Iterationsgrenze, oder ein E_min, das zu klein "
                "für die Kondition der Aufgabe ist."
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
            f"Die Knotenkoordinaten müssen die Form (nknoten, 3) haben, "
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
    toleranz: float | None = None,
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
            f"Unbekanntes Löserverfahren '{verfahren}'. Möglich sind 'automatisch', "
            "'direkt' und 'amg'."
        )
    if verfahren == "automatisch":
        verfahren = "direkt" if k.shape[0] < GRENZE_DIREKT_NDOF else "amg"

    if verfahren == "direkt":
        return DirekterLoeser(k)

    if knotenkoordinaten is None:
        raise ValueError(
            "AMG braucht die Knotenkoordinaten für die Starrkörpermoden; es wurden keine übergeben."
        )
    return AmgLoeser(
        k,
        starrkoerpermoden(knotenkoordinaten),
        toleranz=STANDARD_TOLERANZ if toleranz is None else float(toleranz),
    )


class Warmstart:
    """Haelt die letzte Loesung je Aufgabe als Startvektor fuer die naechste.

    Der Loeser selbst kann das nicht: Er wird je Iteration neu gebaut, weil
    die Matrix sich geaendert hat. Das Gedaechtnis muss also eine Ebene
    hoeher sitzen -- bei dem, der die Iterationen zaehlt.

    Die Marke unterscheidet, **welche** Aufgabe gemeint ist: der Zustand
    eines Lastfalls oder die adjungierte Aufgabe der Festigkeitsbedingung.
    Beide haben voellig verschiedene Loesungen, und sie zu verwechseln
    waere schlimmer als gar kein Startwert.
    """

    def __init__(self) -> None:
        self._letzte: dict[tuple[str, int], np.ndarray] = {}

    def start(self, marke: str, nummer: int) -> np.ndarray | None:
        """Die zuletzt gemerkte Loesung, oder `None` in der ersten Iteration."""
        return self._letzte.get((marke, int(nummer)))

    def merke(self, marke: str, nummer: int, loesung: np.ndarray) -> None:
        """Legt eine **Kopie** ab -- der Aufrufer darf sein Feld weiterbenutzen."""
        self._letzte[(marke, int(nummer))] = np.array(loesung, dtype=np.float64, copy=True)

    def felder(self) -> dict[str, np.ndarray]:
        """Das Gedaechtnis als benannte Felder, fuer den Checkpoint.

        **Warum das in den Checkpoint gehoert:** Mit dem Warmstart haengt
        `x_{k+1}` nicht mehr nur an `x_k`, sondern an der Vorgeschichte der
        Verschiebungsfelder. Ein fortgesetzter Lauf, der kalt beginnt, folgt
        dem durchgehenden deshalb nicht mehr -- dieselbe Art Luecke wie
        seinerzeit beim Bezugswert, beim Optimiererzustand und bei den
        Normierungen.
        """
        return {f"{marke}|{nummer}": feld for (marke, nummer), feld in self._letzte.items()}

    @classmethod
    def aus_feldern(cls, felder: dict[str, np.ndarray]) -> Warmstart:
        """Die Umkehrung von `felder`."""
        gedaechtnis = cls()
        for schluessel, feld in felder.items():
            marke, _, nummer = schluessel.rpartition("|")
            gedaechtnis.merke(marke, int(nummer), feld)
        return gedaechtnis
