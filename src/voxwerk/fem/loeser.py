# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

**Seit dem 03.11.2026 geaendert** (vom Nutzer freigegeben): Auf dem
Voxelgitter ist oberhalb von `GRENZE_DIREKT_NDOF` das geometrische Mehrgitter
(`fem/mehrgitter.py`, Rueckfall auf AMG) der Standard; siehe `VERFAHREN`.
AMG bleibt waehlbar und ist der Standard, wo das Mehrgitter nicht moeglich ist.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np
import scipy.sparse as sp

# Bis zu dieser Zahl an Freiheitsgraden ist der direkte Loeser schneller als der
# Aufbau einer AMG-Hierarchie (gemessen in Spike A: bei 7.623 Freiheitsgraden
# 0,55 s direkt). Darueber waechst er zu stark. Gemessen gegen AMG; dass die
# Grenze auch gegen das Mehrgitter richtig liegt, ist nicht gemessen [A].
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
# CONTRIBUTING.md verlangt "Zufall nur mit festem Seed". Das galt fuer den
# eigenen Code; hier unterlief es eine Abhaengigkeit.
#
# **Die Zahl selbst ist beliebig** -- gebraucht wird, dass sie feststeht.
LOESER_KEIM = 0

# **Wie lange eine AMG-Hierarchie gehalten werden darf.**
#
# Der Aufbau kostet bei 1 mm Voxelkante 20,75 s je Iteration -- 26 Prozent
# der ganzen Iteration -- obwohl sich die Dichten von einem Entwurfsschritt
# zum naechsten kaum aendern. Gemessen am Bauteil aus `examples`, wie die
# Krylov-Zahl mit dem Alter waechst:
#
#   Alter (Entwurfsschritte)   0    1    3    5   10   20
#   CG-Iterationen            27   31   33   36   41   51
#
# Fuenf Schritte kosten rund 15 Prozent mehr Krylov-Iterationen und sparen
# vier Fuenftel der Aufbauzeit. Das Hoechstalter ist die Schranke fuer den
# Fall, dass die Krylov-Zahl nicht auffaellt, die Hierarchie aber trotzdem
# veraltet; `KRYLOV_ANSTIEG` greift frueher, wenn sich der Entwurf
# sprunghaft aendert.
HOECHSTALTER = 5

# Ab welchem Vielfachen der Krylov-Zahl **nach frischem Aufbau** eine neue
# Hierarchie faellig ist. 1,3 laesst den gemessenen Anstieg bis etwa fuenf
# Schritte zu und greift bei einem Sprung sofort. Unter 1 wuerde jede
# Iteration neu bauen, bei genau 1 schon das Rauschen.
KRYLOV_ANSTIEG = 1.3

# **Wie viele CG-Schritte eine gehaltene Hierarchie hoechstens bekommt**, als
# Vielfaches der Krylov-Zahl nach frischem Aufbau. `KRYLOV_ANSTIEG` greift
# erst **nach** dem Loesen; das Loesen selbst war bis dahin nur durch
# `STANDARD_MAXIT` begrenzt. Gemessen im vollen 1-mm-Lauf (150 Iterationen,
# `ergebnisse/amg_150_*_verlauf.jsonl`): gehalten 16.827 s gegen 12.505 s
# frisch, und 13 Ausreisser trugen 7.036 s davon -- vor allem die
# Iterationen direkt nach den beta-Spruengen (2.059 s, 1.610 s, 1.002 s;
# ein CG-Schritt kostet dort rund 0,95 s). An einem Kragbalken nachgestellt
# (15.717 Freiheitsgrade, Suchtoleranz 1e-4, glattes Feld -> 0/1-Feld):
# frisch 13 Schritte, mit der alten Hierarchie 1.304 -- und es **kommt an**,
# der Rueckfall in `_ueberwache` greift also nie, es ist nur hundertmal so
# teuer. Mit dem Deckel kostet ein Fehlschlag hoechstens drei Krylov-Zahlen,
# danach baut der Rueckfall frisch.
#
# 3 laesst den gemessenen Anstieg bis HOECHSTALTER (27 -> 36, Faktor 1,33)
# mit Abstand zu; ueber 1,3 hinaus baut `KRYLOV_ANSTIEG` ohnehin beim
# naechsten Mal neu. Die Untergrenze haelt sehr kleine Krylov-Zahlen (ein
# guter Startvektor braucht manchmal zwei Schritte) davon ab, den Deckel so
# eng zu machen, dass schon Rauschen ihn reisst.
DECKEL_FAKTOR = 3.0
DECKEL_UNTERGRENZE = 30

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

    # Fuer das Verlaufsprotokoll (`Mitschrift`), gleichlautend mit dem
    # Mehrgitter, das das Verfahren je Loesung wechseln kann.
    verfahren_zuletzt = "direkt"

    def __init__(self, k: sp.spmatrix) -> None:
        self._zerlegung = zerlege_spd(k)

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


def zerlege_spd(k: sp.spmatrix):  # noqa: ANN201 -- SuperLU-Objekt von scipy
    """SuperLU-Zerlegung einer symmetrisch positiv definiten Matrix.

    Ordnung MMD auf A^T + A und Pivot auf der Diagonale (`SymmetricMode`), wie die
    SuperLU-Anleitung es fuer symmetrische Matrizen empfiehlt; ohne Zeilentausch, den eine
    positiv definite Matrix nicht braucht. Die Vorgabe COLAMD ordnet nur nach A^T A und fuellt
    bei der Steifigkeitsmatrix deutlich mehr auf: gemessen am 11.12.2026 bei 56.511
    Freiheitsgraden 49,2 s und 150,8 Mio. Nichtnullen gegen 12,0 s und 92,6 Mio., Residuum
    4,4e-13 gegen 2,6e-13.

    Raises:
        RuntimeError: von SuperLU, wenn die Matrix singulaer ist.
    """
    from scipy.sparse.linalg import splu  # noqa: PLC0415

    return splu(
        sp.csc_matrix(k),
        permc_spec="MMD_AT_PLUS_A",
        diag_pivot_thresh=0.0,
        options={"SymmetricMode": True},
    )


STAGNATIONSFENSTER = 50
"""So viele Iterationen darf das beste Residuum des AMG-CG stehen bleiben, bevor er aufgibt.

Gemessen an einem schlecht gestellten System (halb optimiertes Bauteil, `x_achse_lastarten`, 60.984
Elemente, 203.205 Freiheitsgrade): Das Residuum fiel in 30 Iterationen von 11 auf 2e-3 und stieg
danach stetig (7e-3 bei 110, 2e-1 bei 270, 2 bei 400) -- 2000 Iterationen kosteten 337 s und endeten
bei 9,5e11. Ein gesunder AMG-CG unterbietet sein bestes Residuum in kurzen Abständen; 50 Iterationen
ohne neues Bestes (oder ein Viertel der bisherigen, wenn das mehr ist) sind kein Warten mehr.
Die Zahl ist eine interne Programmkonstante (wie `MEHRGITTER_DECKEL`); Begründung hier und im
Arbeitsstand vom 15.11.2026.
"""


class _Aussichtslos(Exception):  # noqa: N818 -- kein Fehler, sondern ein Abbruchsignal
    """Der Rückruf des AMG-CG bricht damit die Iteration ab (siehe `STAGNATIONSFENSTER`)."""


def _sa_hierarchie(  # noqa: ANN202
    pyamg,  # noqa: ANN001
    matrix: sp.csr_matrix,
    moden: np.ndarray,
    **optionen: object,
):
    """Die pyamg-Hierarchie (smoothed aggregation) mit festem Keim.

    Ohne `optionen` gelten die Vorgabeparameter von pyamg; der Nachweis am Netz übergibt
    `improve_candidates=None` (siehe `ParallelerAmgLoeser`).
    """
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
        return pyamg.smoothed_aggregation_solver(matrix, B=moden, **optionen)
    finally:
        np.random.set_state(zustand)  # noqa: NPY002


class AmgLoeser:
    """CG mit algebraischem Mehrgitter (pyamg, smoothed aggregation).

    Die Starrkoerpermoden gehen als Nahnullraum ein. Das ist bei elastischen
    Problemen der uebliche Weg und der Grund, warum die Iterationszahl mit der
    Groesse nicht waechst.

    Hinweis: Die Randbedingungen stecken bereits in K (Zeile und Spalte genullt,
    ein Wert auf der Diagonalen). Die Starrkoerpermoden liegen damit nicht mehr
    exakt im Nullraum; als Naeherung sind sie trotzdem richtig und wirksam.
    """

    # Fuer das Verlaufsprotokoll (`Mitschrift`), wie beim direkten Loeser.
    verfahren_zuletzt = "amg"

    def __init__(
        self,
        k: sp.spmatrix,
        starrkoerpermoden: np.ndarray,
        toleranz: float = STANDARD_TOLERANZ,
        maxit: int = STANDARD_MAXIT,
        hierarchie=None,
    ) -> None:
        """Mit `hierarchie` wird eine vorhandene **wiederverwendet**.

        Sie dient dann nur als Vorkonditionierer; geloest wird gegen `k`,
        die aktuelle Matrix. Siehe `Vorkonditionierer` -- und die Warnung
        bei `solve`, warum das kein Detail ist.
        """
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
        # Aufbau mit festem Keim: `_sa_hierarchie`.
        if hierarchie is not None:
            self._hierarchie = hierarchie
            self.neu_gebaut = False
        else:
            self._hierarchie = _sa_hierarchie(pyamg, self._matrix, moden)
            self.neu_gebaut = True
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
        if self.neu_gebaut:
            bestes = {"wert": np.inf, "stelle": 0, "x": x0}

            def beobachte(x: np.ndarray) -> None:
                """Gibt auf, wenn das beste Residuum lange nicht mehr unterboten wurde."""
                bestes["x"] = x
                if not verlauf:
                    return
                n = len(verlauf)
                if verlauf[-1] < bestes["wert"]:
                    bestes["wert"], bestes["stelle"] = verlauf[-1], n
                elif n - bestes["stelle"] >= max(STAGNATIONSFENSTER, n // 4):
                    raise _Aussichtslos

            try:
                u = np.asarray(
                    self._hierarchie.solve(
                        b,
                        x0=x0,
                        tol=self._toleranz,
                        accel="cg",
                        residuals=verlauf,
                        maxiter=self._maxit,
                        callback=beobachte,
                    )
                )
            except _Aussichtslos:
                self.iterationen = max(len(verlauf) - 1, 0)
                letzte = bestes["x"]
                norm_b = float(np.linalg.norm(b))
                self.residuum = (
                    float(np.linalg.norm(self._matrix @ np.asarray(letzte) - b) / norm_b)
                    if letzte is not None and norm_b > 0.0
                    else None
                )
                raise RuntimeError(
                    f"Der AMG-Löser ist nach {self.iterationen} Iterationen nicht mehr "
                    f"vorangekommen: Das beste Residuum {bestes['wert']:.3e} (bei Iteration "
                    f"{bestes['stelle']}) wurde seit mehr als {STAGNATIONSFENSTER} Iterationen "
                    "nicht unterboten, die Lösung wird nicht zurückgegeben. "
                    "Häufige Ursachen: freischwebende Materialinseln oder Gelenke ohne "
                    "Anbindung an ein Lager (das System ist dann praktisch singulär), oder ein "
                    "E_min, das zu klein für die Kondition der Aufgabe ist."
                ) from None
        else:
            # **Eine gehaltene Hierarchie loest nicht, sie konditioniert
            # vor.** `hierarchie.solve(b)` loest `A x = b` mit dem `A`, aus
            # dem sie gebaut wurde -- also der **alten** Matrix. Beim
            # ersten Versuch lag das Residuum dadurch bei 1,5 und fiel nur
            # auf, weil es nachgeprueft wird. Hier geht die aktuelle Matrix
            # in CG und die alte Hierarchie nur als `M`.
            from scipy.sparse.linalg import cg  # noqa: PLC0415

            zaehler = {"n": 0}

            def mitzaehlen(_x: np.ndarray) -> None:
                zaehler["n"] += 1

            u, _ = cg(
                self._matrix,
                b,
                x0=x0,
                M=self._hierarchie.aspreconditioner(),
                rtol=self._toleranz,
                maxiter=self._maxit,
                callback=mitzaehlen,
            )
            u = np.asarray(u)
            verlauf = [0.0] * (zaehler["n"] + 1)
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


NACHWEIS_GLAETTUNGSGRAD = 1
"""Grad des Tschebyschow-Glätters auf dem feinsten Niveau von `ParallelerAmgLoeser`.

Gemessen am Wandwinkel2 (26.11.2026, Netz aus Lauf e, 244.323 P2-Tetraeder, 1.133.343 freie
Freiheitsgrade, 89,4 Mio. Nichtnullen, Toleranz 1e-8; Skript und Zahlen im Arbeitsstand):

| Verfahren | CG-Schritte | Lösen | je Schritt |
|---|---|---|---|
| pyamg, Gauss-Seidel (bisher) | 171 | 194,5 s | 1138 ms |
| parallel, Grad 4 | 166 | 109,2 s | 658 ms |
| parallel, Grad 3 | 170 | 89,2 s | 524 ms |
| parallel, Grad 2 | 176 | 69,1 s | 393 ms |
| **parallel, Grad 1** | **182** | **47,4 s** | **260 ms** |

Die Schrittzahl hängt kaum am Glätter (die groben Niveaus bestimmen sie: pyamg vergröbert
1,13 Mio. auf 24.504 Unbekannte), jeder weitere Grad kostet zwei Matrixprodukte je Schritt. Die
Nachgiebigkeit war in allen Fällen auf zehn Stellen gleich.
"""


class ParallelerAmgLoeser:
    """CG mit der pyamg-Hierarchie als Vorkonditionierer, das feinste Niveau parallel (26.11.2026).

    **Warum.** In `AmgLoeser` rechnen CG und der Gauss-Seidel-Glätter von pyamg auf einem Kern;
    am Wandwinkel2 kostete ein Schritt 1,14 s, das Lösen des Nachweises 195 s. Hier bleibt der
    Aufbau derselbe (`_sa_hierarchie`, gleicher Keim), aber auf dem feinsten Niveau, das 94 % der
    Nichtnullen trägt, glättet ein Jacobi-Polynom (`mehrgitter.tschebyschow`,
    `NACHWEIS_GLAETTUNGSGRAD`) über das parallele Matrixprodukt (`parallel.parallelisiere`). Die
    gröberen Niveaus rechnet pyamg wie bisher in einem V-Zyklus. Außen läuft `mehrgitter.pcg`
    mit derselben parallelen Matrix.

    **Symmetrisch.** Vor- und Nachglätter sind dasselbe Polynom in D^-1 A, die Grobkorrektur ist
    der symmetrische V-Zyklus von pyamg mit R = P^T; der Vorkonditionierer ist damit symmetrisch
    und positiv definit, wie CG es verlangt (`tests/test_paralleler_amg.py`).

    Schnittstelle wie `AmgLoeser` (`solve`, `iterationen`, `residuum`); die Prüfung am echten
    Residuum ist dieselbe (Grenze `RESIDUUM_FAKTOR * toleranz`).
    """

    verfahren_zuletzt = "amg"

    def __init__(
        self,
        k: sp.spmatrix,
        starrkoerpermoden: np.ndarray,
        toleranz: float = STANDARD_TOLERANZ,
        maxit: int = STANDARD_MAXIT,
    ) -> None:
        import pyamg  # noqa: PLC0415

        from voxwerk.fem.mehrgitter import lambda_max  # noqa: PLC0415
        from voxwerk.fem.parallel import parallelisiere  # noqa: PLC0415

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
        # **Kandidaten ohne Nachglättung (16.12.2026).** pyamg glättet die Starrkörpermoden
        # in der Vorgabe mit 4 symmetrischen Gauss-Seidel-Durchläufen nach (einkernig). Am
        # U-Halter (2,0 Mio. freie Freiheitsgrade) kostete das 15,6 s je Aufbau; ohne:
        # Aufbau 50,0 -> 34,3 s, CG-Schritte 149 -> 149, Lösung um 6e-10 anders bei
        # Toleranz 1e-8. Vom Nutzer freigegeben.
        self._hierarchie = _sa_hierarchie(pyamg, self._matrix, moden, improve_candidates=None)
        self.niveaus = len(self._hierarchie.levels)
        self._a = self._a_glaetter = parallelisiere(self._matrix)
        self._toleranz = toleranz
        self._maxit = maxit
        self.iterationen: int | None = None
        self.residuum: float | None = None
        """Das echte Residuum der letzten Lösung, ||K u - b|| / ||b||."""
        if self.niveaus < 2:
            # Nur ein Niveau: pyamg löst es direkt, es gibt nichts zu glätten.
            self._ganz = self._hierarchie.aspreconditioner(cycle="V")
            return
        fein = self._hierarchie.levels[0]
        self._p = parallelisiere(sp.csr_matrix(fein.P))
        self._r = parallelisiere(sp.csr_matrix(fein.R))
        grob = pyamg.multilevel.MultilevelSolver(
            self._hierarchie.levels[1:], coarse_solver=self._hierarchie.coarse_solver
        )
        self._grob = grob.aspreconditioner(cycle="V")
        self._dinv = 1.0 / self._matrix.diagonal()
        self._lmax = lambda_max(self._a, self._dinv, np.random.default_rng(LOESER_KEIM))

    def _grobkorrektur(self, r: np.ndarray) -> np.ndarray:
        """Die genäherte Lösung auf dem nächstgröberen Niveau, symmetrisch."""
        return np.asarray(self._grob @ r)

    def vorkonditioniere(self, r: np.ndarray) -> np.ndarray:
        """Ein V-Zyklus z = M r: glätten, grob korrigieren, glätten."""
        if self.niveaus < 2:
            return np.asarray(self._ganz @ r)
        from voxwerk.fem.mehrgitter import tschebyschow  # noqa: PLC0415

        grad = NACHWEIS_GLAETTUNGSGRAD
        a = self._a_glaetter
        r = r.astype(self._dinv.dtype, copy=False)
        x = tschebyschow(a, self._dinv, self._lmax, r, None, grad)
        rest = r - a @ x
        x += self._p @ self._grobkorrektur(self._r @ rest)
        x = tschebyschow(a, self._dinv, self._lmax, r, x, grad)
        return x.astype(np.float64, copy=False)

    def solve(
        self,
        rechte_seite: np.ndarray,
        start: np.ndarray | None = None,
        toleranz: float | None = None,
    ) -> np.ndarray:
        """Löst K u = rechte_seite und prüft das Ergebnis am echten Residuum nach.

        `toleranz` gilt nur für diese Lösung (sonst die des Aufbaus); der Bolzenkontakt rechnet
        damit seine Zwischenmengen grob (`fem/kontakt.KONTAKT_ZWISCHENTOLERANZ`).

        **Es entscheidet das echte Residuum, nicht der Abbruchgrund**, wie beim `AmgLoeser`:
        Endet CG an der Schrittgrenze, ist die Lösung brauchbar, solange sie die Toleranz um
        höchstens `RESIDUUM_FAKTOR` verfehlt. Bis zum 26.11.2026 verlangte dieser Löser zusätzlich
        „konvergiert“ und verwarf am Fontblock eine Lösung mit 2,1e-8 (Grenze 1e-7).

        Raises:
            RuntimeError: wenn das echte Residuum die Toleranz um mehr als `RESIDUUM_FAKTOR`
                verfehlt.
        """
        from voxwerk.fem.mehrgitter import pcg  # noqa: PLC0415

        b = np.asarray(rechte_seite, dtype=np.float64)
        if start is not None and np.shape(start) != b.shape:
            raise ValueError(
                f"Der Startvektor muss die Form {b.shape} haben, angegeben ist {np.shape(start)}."
            )
        if toleranz is None:
            toleranz = self._toleranz
        elif not np.isfinite(toleranz) or toleranz <= 0.0:
            raise ValueError(
                f"Die Toleranz des Lösers muss positiv und endlich sein, angegeben ist {toleranz}."
            )
        u, schritte, grund = pcg(self._a, b, self.vorkonditioniere, start, toleranz, self._maxit)
        self.iterationen = int(schritte)
        norm_b = float(np.linalg.norm(b))
        self.residuum = (
            0.0 if norm_b == 0.0 else float(np.linalg.norm(self._matrix @ u - b) / norm_b)
        )
        grenze = RESIDUUM_FAKTOR * toleranz
        if not self.residuum <= grenze:  # auch NaN ist ein Fehler
            raise RuntimeError(
                f"Der AMG-Löser hat nach {self.iterationen} Iterationen ein Residuum von "
                f"{self.residuum:.3e} statt der geforderten {grenze:.3e} "
                f"(Abbruch: {grund}). Die Lösung ist unbrauchbar und wird nicht zurückgegeben. "
                "Häufige Ursachen: freischwebende Materialinseln ohne Anbindung an ein "
                "Lager oder eine zu niedrige Iterationsgrenze."
            )
        return u


NACHWEIS_VORKONDITIONIERER = np.float32
"""Zahlenart, in der `PMehrgitterLoeser` auf dem P2-Netz glättet (17.12.2026).

Das Matrixprodukt hängt an der Speicherbandbreite, und drei der vier Produkte je CG-Schritt
gehören zum Vorkonditionierer. Wie im Voxel-Mehrgitter (`mehrgitter.EINFACHER_ZYKLUS`) bleiben CG
und die Prüfung am Residuum in float64; die Genauigkeit der Lösung hängt nicht daran.
"""


class PMehrgitterLoeser(ParallelerAmgLoeser):
    """CG auf dem P2-Netz mit p-Mehrgitter: glätten auf P2, AMG nur auf den Ecken (17.12.2026).

    **Warum.** Quadratische Tetraeder haben rund siebenmal so viele Unbekannte wie ihr Netz
    Eckfreiheitsgrade und vierzehnmal so viele Nichtnullen. Der einkernige pyamg-Aufbau auf der
    ganzen Matrix war je Kontaktmenge der größte Posten. Hier ist die erste Vergröberung der
    Wechsel auf lineare Ansätze (`uebertragung`, Galerkin `P^T K P`); erst diese kleine Matrix
    geht an `ParallelerAmgLoeser`, dessen V-Zyklus die Grobkorrektur ist.

    Glätter, CG und die Prüfung am echten Residuum sind die der Basisklasse. Der Vorkonditionierer
    bleibt symmetrisch und positiv definit: derselbe Glätter davor und danach, R = P^T, und der
    grobe V-Zyklus ist es selbst.

    Gemessen am U-Halter 1,2 mm, ganzer Nachweis mit Bolzenkontakt: 725 auf 326 s (2,03 Mio.
    Unbekannte, 11 Lösungen), am Original 1576 auf 583 s (5,96 Mio., 7 Lösungen); Auslastung bis
    auf 4e-12 gleich.

    Args:
        uebertragung: P, Form (Unbekannte, Grobunbekannte), mit vollem Spaltenrang; sonst ist die
            Grobmatrix singulär (`tetraeder_fe.eckenuebertragung` sichert das).
        grobmoden: Die Starrkörpermoden an den Grobunbekannten.
    """

    def __init__(
        self,
        k: sp.spmatrix,
        uebertragung: sp.spmatrix,
        grobmoden: np.ndarray,
        toleranz: float = STANDARD_TOLERANZ,
        maxit: int = STANDARD_MAXIT,
    ) -> None:
        from voxwerk.fem.mehrgitter import lambda_max  # noqa: PLC0415
        from voxwerk.fem.parallel import parallelisiere  # noqa: PLC0415

        p = sp.csr_matrix(uebertragung)
        if p.shape[0] != k.shape[0] or not 0 < p.shape[1] < p.shape[0]:
            raise ValueError(
                f"Die Übertragung des p-Mehrgitters muss {k.shape[0]} Zeilen und weniger Spalten "
                f"als Zeilen haben, angegeben ist {p.shape}."
            )
        if not np.isfinite(toleranz) or toleranz <= 0.0:
            raise ValueError(
                f"Die Toleranz des Lösers muss positiv und endlich sein, angegeben ist {toleranz}."
            )
        self._matrix = sp.csr_matrix(k)
        r = p.T.tocsr()
        self._grobloeser = ParallelerAmgLoeser(
            (r @ (self._matrix @ p)).tocsr(), np.ascontiguousarray(grobmoden)
        )
        self.niveaus = 1 + self._grobloeser.niveaus
        self._a = self._a_glaetter = parallelisiere(self._matrix)
        genau = NACHWEIS_VORKONDITIONIERER
        if genau != np.float64:
            # Nur die Werte doppelt, die Indexlisten geteilt (Zuweisung statt Konstruktor, der
            # kopiert).
            einfach = sp.csr_matrix(self._matrix.shape, dtype=genau)
            einfach.data = self._matrix.data.astype(genau)
            einfach.indices, einfach.indptr = self._matrix.indices, self._matrix.indptr
            self._a_glaetter = parallelisiere(einfach)
        self._p, self._r = parallelisiere(p.astype(genau)), parallelisiere(r.astype(genau))
        self._toleranz = toleranz
        self._maxit = maxit
        self.iterationen = None
        self.residuum = None
        dinv = 1.0 / self._matrix.diagonal()
        self._lmax = lambda_max(self._a, dinv, np.random.default_rng(LOESER_KEIM))
        self._dinv = dinv.astype(genau)

    def _grobkorrektur(self, r: np.ndarray) -> np.ndarray:
        z = self._grobloeser.vorkonditioniere(r.astype(np.float64, copy=False))
        return z.astype(self._dinv.dtype, copy=False)


LOESUNGSARTEN = ("zustand", "adjungiert")


@dataclass(frozen=True)
class Loesungsbericht:
    """Was eine einzelne Loesung fuer das Verlaufsprotokoll hinterlaesst.

    `verfahren` ist das, mit dem **diese** Loesung gerechnet wurde ("direkt",
    "amg" oder "mehrgitter"); nach einem Rueckfall des Mehrgitters "amg".
    `iterationen` sind die CG-Schritte, `None` beim direkten Loeser.
    `rueckfall` ist der Grund, wenn **diese** Loesung den Rueckfall des
    Mehrgitters auf AMG ausgeloest hat, sonst `None` -- auch fuer die weiteren
    Loesungen derselben Matrix, die danach schon mit AMG rechnen.
    """

    art: str
    verfahren: str | None
    iterationen: int | None
    rueckfall: str | None


class Mitschrift:
    """Huelle um einen Loeser, die jede Loesung als `Loesungsbericht` mitschreibt.

    Anlass: Rueckfaelle des Mehrgitters standen nur am Loeser, der je
    Iteration neu entsteht und danach verschwindet (Plan Multigrid, vor
    Stufe 3). Die Huelle aendert an der Rechnung nichts; sie liest nach jeder
    Loesung `verfahren_zuletzt`, `iterationen` und `rueckfaelle` ab.

    Ein Rueckfall wird der Loesung zugeschrieben, waehrend der `rueckfaelle`
    gestiegen ist. Loeser ohne diese Angabe (direkt, AMG) fallen nie zurueck.
    `als` gibt eine Huelle um denselben Loeser mit anderer Art und derselben
    Liste -- so teilen Zustand und Adjungierte eine Faktorisierung, wie es das
    Konzept verlangt, und werden doch getrennt gezaehlt.
    """

    def __init__(self, loeser, art: str, eintraege: list[Loesungsbericht]) -> None:
        if art not in LOESUNGSARTEN:
            raise ValueError(
                f"Unbekannte Art der Lösung '{art}'. Möglich sind {', '.join(LOESUNGSARTEN)}."
            )
        self.roh = loeser
        self.art = art
        self.eintraege = eintraege

    def als(self, art: str) -> Mitschrift:
        """Dieselbe Huelle fuer eine andere Art von Loesung."""
        return Mitschrift(self.roh, art, self.eintraege)

    def solve(self, rechte_seite: np.ndarray, start: np.ndarray | None = None) -> np.ndarray:
        vorher = getattr(self.roh, "rueckfaelle", 0)
        u = self.roh.solve(rechte_seite, start=start)
        gestiegen = getattr(self.roh, "rueckfaelle", 0) > vorher
        iterationen = getattr(self.roh, "iterationen", None)
        self.eintraege.append(
            Loesungsbericht(
                art=self.art,
                verfahren=getattr(self.roh, "verfahren_zuletzt", None),
                iterationen=None if iterationen is None else int(iterationen),
                rueckfall=getattr(self.roh, "rueckfallgrund", None) if gestiegen else None,
            )
        )
        return u

    def __getattr__(self, name: str):
        # Nur fuer Namen, die die Huelle selbst nicht hat (`speicher_bytes`,
        # `residuum`, ...): Wer den Loeser abfragt, soll keinen Unterschied
        # merken. `roh` selbst nie weiterreichen, sonst laeuft eine halb
        # gebaute Huelle (Kopieren) in eine Endlosschleife.
        if name == "roh":
            raise AttributeError(name)
        return getattr(self.roh, name)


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


# Die Verfahren, die `waehle_loeser` kennt. **Die automatische Wahl ist seit
# dem 03.11.2026 direkt/Mehrgitter statt direkt/AMG** (Aenderung der
# M0-Entscheidung, vom Nutzer freigegeben nach Stufe 3 des Plans Multigrid:
# voller 1-mm-Lauf in 49,6 % der AMG-Laufzeit, c -0,034 %, 0 Rueckfaelle in
# 302 Loesungen; `docs/arbeitsstand.md`). Das Mehrgitter braucht das Gitter
# und die Skalierung (`mehrgitter=`); wer sie nicht liefern kann (ein Aufruf
# ohne Skalierung, das Tetraedernetz), bekommt oberhalb der Grenze weiter AMG.
VERFAHREN = ("automatisch", "direkt", "amg", "mehrgitter")


def waehle_loeser(
    k: sp.spmatrix,
    knotenkoordinaten: np.ndarray | None = None,
    verfahren: str = "automatisch",
    toleranz: float | None = None,
    mehrgitter: tuple | None = None,
) -> Loeser:
    """Baut den Loeser fuer eine Matrix.

    Args:
        k: Die Systemmatrix, Randbedingungen bereits eingebaut.
        knotenkoordinaten: Form (nknoten, 3); noetig fuer AMG und fuer den
            Rueckfall des Mehrgitters auf AMG.
        verfahren: Eines von `VERFAHREN`.
        mehrgitter: Fuer "mehrgitter" Pflicht, fuer "automatisch" wahlweise:
            (Struktur, Skalierung), also das Feste des Gitters
            (`fem.mehrgitter.MehrgitterStruktur`) und die
            Steifigkeitsskalierung, aus der `k` entstand. Der Weg dorthin
            ist `FEOperator.faktorisieren(..., skalierung=...)`.

    Die automatische Wahl: unterhalb von GRENZE_DIREKT_NDOF Freiheitsgraden
    der direkte Loeser (Messung aus Spike A), darueber das Mehrgitter, wenn
    `mehrgitter` angegeben ist, sonst AMG.

    Raises:
        ValueError: bei unbekanntem Verfahren oder fehlenden Angaben.
    """
    if verfahren not in VERFAHREN:
        raise ValueError(
            f"Unbekanntes Löserverfahren '{verfahren}'. Möglich sind 'automatisch', "
            "'direkt', 'amg' und 'mehrgitter'."
        )
    if verfahren == "automatisch":
        if k.shape[0] < GRENZE_DIREKT_NDOF:
            verfahren = "direkt"
        else:
            verfahren = "amg" if mehrgitter is None else "mehrgitter"
    if verfahren != "mehrgitter" and getattr(k, "matrixfrei", False):
        k = k.tocsr()  # nur das Mehrgitter rechnet mit dem matrixfreien Feinoperator

    if verfahren == "direkt":
        return DirekterLoeser(k)

    if knotenkoordinaten is None:
        raise ValueError(
            "AMG braucht die Knotenkoordinaten für die Starrkörpermoden; es wurden keine übergeben."
        )
    if verfahren == "mehrgitter":
        if mehrgitter is None:
            raise ValueError(
                "Das Mehrgitter braucht das Gitter und die Skalierung, aus der die Matrix "
                "entstand; es wurden keine übergeben. Aufruf über "
                "FEOperator.faktorisieren(k, 'mehrgitter', skalierung=...)."
            )
        from voxwerk.fem.mehrgitter import MehrgitterLoeser  # noqa: PLC0415

        struktur, skalierung = mehrgitter
        return MehrgitterLoeser(
            k,
            skalierung,
            struktur,
            knotenkoordinaten,
            toleranz=STANDARD_TOLERANZ if toleranz is None else float(toleranz),
        )
    return AmgLoeser(
        k,
        starrkoerpermoden(knotenkoordinaten),
        toleranz=STANDARD_TOLERANZ if toleranz is None else float(toleranz),
    )


class Vorkonditionierer:
    """Haelt die AMG-Hierarchie ueber mehrere Entwurfsschritte.

    Der Aufbau ist bei feinem Netz der zweitgroesste Posten einer
    Iteration (20,75 s von 80,3 s bei 1 mm), und die Matrix aendert sich
    zwischen zwei Entwurfsschritten nur wenig. Eine gehaltene Hierarchie
    ist dann kein exakter Mehrgitterloeser mehr, aber ein sehr guter
    **Vorkonditionierer** -- siehe `HOECHSTALTER` fuer die Messung.

    Neu gebaut wird in drei Faellen:

    1. beim ersten Mal,
    2. wenn die Krylov-Zahl `KRYLOV_ANSTIEG`-mal ueber der liegt, die
       direkt nach dem letzten Aufbau noetig war,
    3. nach `HOECHSTALTER` Verwendungen, als Schranke,
    4. sofort, wenn das CG mit gehaltener Hierarchie am Deckel
       (`DECKEL_FAKTOR`) scheitert -- dann gegen dieselbe Matrix noch einmal.

    Dazu auf Verlangen (`frisch=True`) -- das braucht die Schlussrechnung,
    deren Zahlen im Bericht stehen.

    **Die Sicherheit liegt nicht in dieser Regel, sondern in der
    Nachpruefung.** Geloest wird immer gegen die aktuelle Matrix, und
    `AmgLoeser.solve` prueft das echte Residuum. Eine zu alte Hierarchie
    macht die Rechnung langsam, nicht falsch.
    """

    def __init__(
        self,
        starrkoerpermoden: np.ndarray,
        toleranz: float = STANDARD_TOLERANZ,
        maxit: int = STANDARD_MAXIT,
    ) -> None:
        self._moden = np.asarray(starrkoerpermoden, dtype=np.float64)
        self._toleranz = toleranz
        self._maxit = maxit
        self._hierarchie = None
        self._alter = 0
        self._krylov_frisch: int | None = None
        self.aufbauten = 0
        """Wie oft wirklich gebaut wurde -- fuer Messungen und Tests."""

    def fuer(self, k: sp.spmatrix, frisch: bool = False) -> AmgLoeser:
        """Ein Loeser fuer `k`, mit gehaltener oder neuer Hierarchie."""
        if self._hierarchie is None or frisch or self._alter >= HOECHSTALTER:
            return self._neu(k)
        loeser = AmgLoeser(k, self._moden, self._toleranz, self._maxit, hierarchie=self._hierarchie)
        self._alter += 1
        _ueberwache(self, loeser)
        return loeser

    def _neu(self, k: sp.spmatrix) -> AmgLoeser:
        loeser = AmgLoeser(k, self._moden, self._toleranz, self._maxit)
        self._hierarchie = loeser._hierarchie
        self._alter = 0
        self._krylov_frisch = None
        self.aufbauten += 1
        _ueberwache(self, loeser)
        return loeser


def _ueberwache(vorkonditionierer: Vorkonditionierer, loeser: AmgLoeser) -> None:
    """Haengt sich an `solve`, um die Krylov-Zahl zu bewerten.

    Die Zahl steht erst **nach** dem Loesen fest; die Entscheidung ueber
    einen Neuaufbau faellt deshalb fuer die naechste Verwendung.
    """
    echt = loeser.solve

    def beobachtet(rechte_seite, start=None):
        if not loeser.neu_gebaut and vorkonditionierer._krylov_frisch is not None:
            # **Der Deckel, siehe `DECKEL_FAKTOR`.** Nur fuer die gehaltene
            # Hierarchie; ohne bekannte Krylov-Zahl nach frischem Aufbau gibt
            # es keinen Massstab, dann gilt die Grenze des Aufrufers. Ein
            # gedeckeltes CG, das nicht ankommt, faellt durch die
            # Residuumpruefung in `AmgLoeser.solve` -- weder scipy noch pyamg
            # werfen bei `maxiter` selbst -- und landet im Rueckfall unten.
            loeser._maxit = min(
                vorkonditionierer._maxit,
                max(DECKEL_UNTERGRENZE, int(DECKEL_FAKTOR * vorkonditionierer._krylov_frisch)),
            )
        try:
            u = echt(rechte_seite, start)
        except RuntimeError:
            if loeser.neu_gebaut:
                # Frisch gebaut und trotzdem gescheitert: Das ist ein Befund
                # ueber die Aufgabe -- freischwebende Inseln, eine zu niedrige
                # Iterationsgrenze -- und kein Fehler der Hierarchie.
                raise
            # **Der gehaltene Weg darf nie der Grund sein, dass ein Lauf stirbt.**
            # Gehalten wird die Hierarchie, um Zeit zu sparen; nach einem
            # grossen Sprung des Entwurfs (ein beta-Schritt, ein anderer
            # Checkpoint) taugt sie nicht mehr als Vorkonditionierer, und das
            # CG kommt nicht an. Aufgefallen ist es bei der Kreuzbewertung zweier
            # Entwuerfe, die sich in 12 Prozent der Zellen unterscheiden:
            # 2000 Iterationen, Residuum 10,55, Abbruch. Die Regel "bei
            # steigender Krylov-Zahl neu bauen" greift erst **nach** dem
            # Loesen, und das Loesen selbst war es, das scheiterte.
            #
            # Einmal frisch, gegen dieselbe Matrix. Scheitert auch das, bleibt
            # der Fehler.
            frisch = AmgLoeser(
                loeser._matrix,
                vorkonditionierer._moden,
                vorkonditionierer._toleranz,
                vorkonditionierer._maxit,
            )
            loeser._hierarchie = frisch._hierarchie
            loeser.neu_gebaut = True
            # Frisch heisst ohne Deckel -- auch fuer die weiteren Loesungen
            # dieses Loesers (Lastfaelle, Adjungierte).
            loeser._maxit = vorkonditionierer._maxit
            vorkonditionierer._hierarchie = frisch._hierarchie
            vorkonditionierer._alter = 0
            vorkonditionierer._krylov_frisch = None
            vorkonditionierer.aufbauten += 1
            u = echt(rechte_seite, start)
        zahl = loeser.iterationen or 0
        if loeser.neu_gebaut:
            vorkonditionierer._krylov_frisch = zahl
        elif (
            vorkonditionierer._krylov_frisch
            and zahl > KRYLOV_ANSTIEG * vorkonditionierer._krylov_frisch
        ):
            # Die Hierarchie traegt nicht mehr; beim naechsten Mal neu.
            vorkonditionierer._alter = HOECHSTALTER
        return u

    loeser.solve = beobachtet  # type: ignore[method-assign]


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
