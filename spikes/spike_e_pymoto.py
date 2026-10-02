"""Spike E: Taugt pyMOTO als Geruest?

Konzept, M0: "Framework-Pruefung mit pyMOTO: 3D-Beispiel laufen lassen, feste und
leere Zonen setzen, Zeit auf deinem Rechner messen (die orthotrope Elementmatrix
ist vorab geprueft); bei Misserfolg torch-fem oder eigener Kern."

Die orthotrope Elementmatrix ist laut Konzept bereits geprueft (Spike E, Teil 1)
und wird hier nicht noch einmal nachgerechnet. Geprueft wird das, was offen ist:

Teil 1  Ein 3D-Beispiel laeuft durch (Kragbalken, SIMP, Nachgiebigkeit).
Teil 2  Feste und leere Zonen lassen sich sauber einhaengen.
Teil 3  Zeitmessung auf diesem Rechner.
Teil 4  Ein kurzer MMA-Lauf mit Zonen konvergiert und laesst die Zonen in Ruhe.

Der Kern von Teil 2 ist das Modul `ZonenMaske` weiter unten. Es ist der Beleg
dafuer, dass sich eigene Stufen in die Kette von pyMOTO einhaengen lassen -- und
damit die eigentliche Frage, die dieser Spike beantworten soll.

Aufruf (PowerShell, in der Umgebung "so"):
    python spikes/spike_e_pymoto.py
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
import pymoto as pym

E_MIN = 1e-9
STRAFEXPONENT = 3.0
VOLUMENANTEIL = 0.3


# --------------------------------------------------------------------------- #
# Eigene Stufen der Entwurfskette
# --------------------------------------------------------------------------- #


class ZonenMaske(pym.Module):
    """Setzt die volle Dichte aus den Entwurfsvariablen der aktiven Elemente.

    Konzept, "Konventionen (verbindlich)":
    "aktiv = Entwurfsvariable. fest (geschuetzt) = bleibt im FE-Modell mit Dichte 1,
    ist keine Variable, zaehlt nicht zum Volumen und nicht zum Filter.
    leer = Dichte 0, keine Variable."

    Eingang: Vektor der Laenge n_aktiv.
    Ausgang: Vektor der Laenge nel mit fest = 1 und leer = 0.

    Die Rueckwaertsableitung schneidet entsprechend zu: Was auf feste oder leere
    Elemente entfaellt, hat keine Entwurfsvariable und faellt weg.
    """

    def __init__(self, aktiv: np.ndarray, fest: np.ndarray) -> None:
        if aktiv.dtype != bool or fest.dtype != bool:
            raise ValueError("Die Zonenmasken muessen boolesche Felder sein.")
        if aktiv.shape != fest.shape:
            raise ValueError(
                f"Die Zonenmasken haben verschiedene Laengen: {aktiv.shape} und {fest.shape}."
            )
        if np.any(aktiv & fest):
            raise ValueError(
                f"{int(np.sum(aktiv & fest))} Elemente sind gleichzeitig aktiv und fest. "
                "Die Zonen muessen sich ausschliessen."
            )
        self.aktiv = aktiv
        self.fest = fest
        self.nel = int(aktiv.size)

    def __call__(self, x: np.ndarray) -> np.ndarray:
        """Streut die Entwurfsvariablen in das volle Dichtefeld."""
        if x.size != int(np.count_nonzero(self.aktiv)):
            raise ValueError(
                f"Es wurden {x.size} Entwurfsvariablen uebergeben, erwartet werden "
                f"{int(np.count_nonzero(self.aktiv))} (eine je aktivem Element)."
            )
        rho = np.zeros(self.nel, dtype=np.float64)
        rho[self.aktiv] = x
        rho[self.fest] = 1.0
        return rho

    def _sensitivity(self, drho: np.ndarray) -> np.ndarray:
        """Nimmt nur den Anteil der aktiven Elemente mit."""
        if drho is None:
            return None
        return drho[self.aktiv]


class Volumenanteil(pym.Module):
    """Mittlere Dichte ueber die aktiven Elemente.

    Konzept: "Volumen und Zielmasse zaehlen nur aktive Elemente; die geschuetzte
    Masse wird erst im Bericht addiert." Feste Elemente duerfen hier also nicht
    mitgezaehlt werden, obwohl sie im Dichtefeld mit 1 stehen.
    """

    def __init__(self, aktiv: np.ndarray) -> None:
        self.aktiv = aktiv
        self.n_aktiv = int(np.count_nonzero(aktiv))
        if self.n_aktiv == 0:
            raise ValueError("Es gibt kein aktives Element; das Volumen waere nicht definiert.")

    def __call__(self, rho: np.ndarray) -> float:
        """Mittelwert der Dichte ueber die aktiven Elemente."""
        return float(np.sum(rho[self.aktiv]) / self.n_aktiv)

    def _sensitivity(self, dv: float) -> np.ndarray:
        """Verteilt die Ableitung gleichmaessig auf die aktiven Elemente."""
        if dv is None:
            return None
        drho = np.zeros(self.aktiv.size, dtype=np.float64)
        drho[self.aktiv] = dv / self.n_aktiv
        return drho


# --------------------------------------------------------------------------- #
# Aufgabenstellung: Kragbalken
# --------------------------------------------------------------------------- #


@dataclass
class Kragbalken:
    """Ein 3D-Kragbalken mit optionalen festen und leeren Zonen."""

    nelx: int
    nely: int
    nelz: int
    mit_zonen: bool = False

    domain: pym.VoxelDomain = field(init=False)
    aktiv: np.ndarray = field(init=False)
    fest: np.ndarray = field(init=False)
    leer: np.ndarray = field(init=False)
    feste_dofs: np.ndarray = field(init=False)
    kraft: np.ndarray = field(init=False)

    def __post_init__(self) -> None:
        self.domain = pym.VoxelDomain(self.nelx, self.nely, self.nelz)
        dom = self.domain

        # Einspannung: die ganze Flaeche x = 0, alle drei Freiheitsgrade.
        j, k = np.meshgrid(np.arange(dom.nely + 1), np.arange(dom.nelz + 1), indexing="ij")
        knoten = dom.get_nodenumber(0, j.ravel(), k.ravel())
        self.feste_dofs = np.repeat(knoten * 3, 3) + np.tile([0, 1, 2], knoten.size)

        # Last: nach unten, an der Mitte der freien Stirnflaeche.
        self.kraft = np.zeros(dom.nnodes * 3, dtype=np.float64)
        last_knoten = dom.get_nodenumber(dom.nelx, 0, dom.nelz // 2)
        self.kraft[last_knoten * 3 + 1] = -1.0

        self.aktiv = np.ones(dom.nel, dtype=bool)
        self.fest = np.zeros(dom.nel, dtype=bool)
        self.leer = np.zeros(dom.nel, dtype=bool)
        if self.mit_zonen:
            self._setze_zonen()

    def _setze_zonen(self) -> None:
        """Legt einen festen Block an der Lasteinleitung und ein Loch in die Mitte."""
        dom = self.domain
        i, j, k = (a.ravel() for a in dom.get_element_indices())

        # Geschuetzt: die beiden aeussersten Elementlagen um die Lasteinleitung.
        self.fest = (i >= dom.nelx - 2) & (np.abs(k - dom.nelz // 2) <= 1) & (j <= 1)
        # Leer: ein quaderfoermiger Freiraum in der Mitte, wie im CAD ausgespart.
        self.leer = (
            (np.abs(i - dom.nelx // 2) <= max(1, dom.nelx // 10))
            & (np.abs(j - dom.nely // 2) <= max(1, dom.nely // 10))
            & (np.abs(k - dom.nelz // 2) <= max(1, dom.nelz // 10))
        )
        self.leer &= ~self.fest
        self.aktiv = ~(self.fest | self.leer)

    @property
    def n_aktiv(self) -> int:
        """Zahl der Entwurfsvariablen."""
        return int(np.count_nonzero(self.aktiv))

    def baue(self) -> tuple[pym.Network, pym.Signal, pym.Signal, pym.Signal, pym.Signal]:
        """Baut die Rechenkette und gibt Netzwerk und die wichtigen Signale zurueck.

        Kette: x (aktiv) -> Zonenmaske -> volle Dichte -> SIMP -> K -> u -> c,
        daneben die Volumenbedingung auf der vollen Dichte, aber nur ueber die
        aktiven Elemente gemittelt.
        """
        s_x = pym.Signal("x", np.full(self.n_aktiv, VOLUMENANTEIL))
        s_f = pym.Signal("f", self.kraft)

        with pym.Network() as fn:
            s_rho = ZonenMaske(self.aktiv, self.fest)(s_x)
            s_rho.tag = "rho"
            s_skal = pym.MathExpression(
                f"{E_MIN} + inp0^{STRAFEXPONENT}*(1-{E_MIN})",
            )(s_rho)
            s_k = pym.AssembleStiffness(
                self.domain, bc=self.feste_dofs, e_modulus=1.0, poisson_ratio=0.3
            )(s_skal)
            s_u = pym.LinSolve()(s_k, s_f)
            s_c = pym.EinSum("i,i->")(s_f, s_u)
            s_c.tag = "Nachgiebigkeit"
            s_v = Volumenanteil(self.aktiv)(s_rho)
            s_g = pym.MathExpression(f"inp0/{VOLUMENANTEIL} - 1")(s_v)
            s_g.tag = "Volumenbedingung"
        return fn, s_x, s_rho, s_c, s_g


# --------------------------------------------------------------------------- #
# Die vier Teile des Spikes
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Zeitmessung:
    """Laufzeiten fuer eine Gittergroesse."""

    nel: int
    ndof: int
    aufbau_s: float
    antwort_s: float
    ableitung_s: float

    @property
    def iteration_s(self) -> float:
        """Zeit fuer eine vollstaendige Iteration."""
        return self.antwort_s + self.ableitung_s


# Groessen fuer die Zeitmessung. Bewusst nach oben begrenzt: Der direkte Loeser
# von SciPy brauchte bei 60x30x30 (54.000 Elemente, 172.000 Freiheitsgrade) mehr
# als 11,8 GB Arbeitsspeicher und war nach zehn Minuten nicht fertig -- gemessen
# am 02.10.2026, siehe docs/befunde.md. Das Vermessen grosser Gitter und der
# Vergleich der Loeser sind Spike A, nicht Spike E.
GROESSEN: tuple[tuple[int, int, int], ...] = ((20, 10, 10), (30, 15, 15), (40, 20, 20))
ZEITGRENZE_S = 60.0


def teil_1_und_3_beispiel_und_zeit() -> tuple[list[Zeitmessung], bool]:
    """3D-Beispiel laufen lassen und dabei die Zeit messen."""
    print("Teil 1 und 3: 3D-Beispiel und Zeitmessung", flush=True)
    print("-" * 78, flush=True)
    messungen: list[Zeitmessung] = []
    ok = True
    for nelx, nely, nelz in GROESSEN:
        aufgabe = Kragbalken(nelx, nely, nelz)
        print(
            f"  rechne {aufgabe.domain.nel} Elemente "
            f"({aufgabe.domain.nnodes * 3} Freiheitsgrade) ...",
            flush=True,
        )
        t0 = time.perf_counter()
        fn, s_x, _s_rho, s_c, _s_g = aufgabe.baue()
        t1 = time.perf_counter()
        try:
            fn.response()
            t2 = time.perf_counter()
            s_c.sensitivity = 1.0
            fn.sensitivity()
            t3 = time.perf_counter()
        except MemoryError:
            print(f"{aufgabe.domain.nel:>9} Elemente: Speicher reicht nicht (direkter Loeser).")
            ok = False
            continue

        if not np.all(s_x.sensitivity < 0.0):
            print(
                f"{aufgabe.domain.nel:>9} Elemente: FEHLER -- nicht alle Sensitivitaeten sind "
                "negativ. Mehr Material muss steifer machen."
            )
            ok = False

        messungen.append(
            Zeitmessung(
                nel=aufgabe.domain.nel,
                ndof=aufgabe.domain.nnodes * 3,
                aufbau_s=t1 - t0,
                antwort_s=t2 - t1,
                ableitung_s=t3 - t2,
            )
        )
        messung = messungen[-1]
        print(
            f"{aufgabe.domain.nel:>9} Elemente, {aufgabe.domain.nnodes * 3:>8} Freiheitsgrade: "
            f"Aufbau {t1 - t0:6.2f} s, Antwort {t2 - t1:6.2f} s, "
            f"Ableitung {t3 - t2:6.2f} s, Nachgiebigkeit {s_c.state:.6g}",
            flush=True,
        )
        if messung.iteration_s > ZEITGRENZE_S:
            print(
                f"  Abbruch der Messreihe: eine Iteration dauert laenger als "
                f"{ZEITGRENZE_S:.0f} s. Groessere Gitter gehoeren zu Spike A.",
                flush=True,
            )
            break
    print(flush=True)
    return messungen, ok


def teil_2_zonen() -> bool:
    """Feste und leere Zonen setzen und nachpruefen, dass sie sich richtig verhalten."""
    print("Teil 2: feste und leere Zonen", flush=True)
    print("-" * 78)
    aufgabe = Kragbalken(24, 12, 12, mit_zonen=True)
    dom = aufgabe.domain
    print(
        f"{dom.nel} Elemente: {aufgabe.n_aktiv} aktiv, "
        f"{int(np.count_nonzero(aufgabe.fest))} fest, {int(np.count_nonzero(aufgabe.leer))} leer"
    )
    if int(np.count_nonzero(aufgabe.fest)) == 0 or int(np.count_nonzero(aufgabe.leer)) == 0:
        print("FEHLER: Der Testfall enthaelt gar keine festen oder leeren Elemente.")
        return False

    fn, s_x, s_rho, s_c, s_g = aufgabe.baue()
    fn.response()

    pruefungen: list[tuple[str, bool, str]] = []

    pruefungen.append(
        (
            "Entwurfsvariablen nur fuer aktive Elemente",
            s_x.state.size == aufgabe.n_aktiv,
            f"{s_x.state.size} Variablen bei {aufgabe.n_aktiv} aktiven Elementen",
        )
    )
    pruefungen.append(
        (
            "feste Elemente haben Dichte 1",
            bool(np.all(s_rho.state[aufgabe.fest] == 1.0)),
            f"kleinster Wert {s_rho.state[aufgabe.fest].min():.6f}",
        )
    )
    pruefungen.append(
        (
            "leere Elemente haben Dichte 0",
            bool(np.all(s_rho.state[aufgabe.leer] == 0.0)),
            f"groesster Wert {s_rho.state[aufgabe.leer].max():.6f}",
        )
    )
    pruefungen.append(
        (
            "Volumen zaehlt nur aktive Elemente",
            abs((s_g.state + 1.0) * VOLUMENANTEIL - VOLUMENANTEIL) < 1e-12,
            f"Volumenanteil {(s_g.state + 1.0) * VOLUMENANTEIL:.6f}, erwartet {VOLUMENANTEIL}",
        )
    )

    s_c.sensitivity = 1.0
    fn.sensitivity()
    pruefungen.append(
        (
            "feste und leere Elemente haben keine Sensitivitaet",
            s_x.sensitivity.size == aufgabe.n_aktiv,
            f"{s_x.sensitivity.size} Ableitungen bei {aufgabe.n_aktiv} aktiven Elementen",
        )
    )
    pruefungen.append(
        (
            "alle Sensitivitaeten sind negativ",
            bool(np.all(s_x.sensitivity < 0.0)),
            f"groesster Wert {s_x.sensitivity.max():.3e}",
        )
    )

    breite = max(len(p[0]) for p in pruefungen)
    for name, bestanden, auskunft in pruefungen:
        print(f"  [{'OK   ' if bestanden else 'FEHLT'}] {name.ljust(breite)}  {auskunft}")

    # Gradiententest ueber die ganze Kette, mit Zonen.
    print("\n  Gradiententest gegen Differenzenquotient (ganze Kette, mit Zonen):")
    klein = Kragbalken(8, 4, 4, mit_zonen=True)
    fn_k, s_xk, _s_rhok, s_ck, s_gk = klein.baue()
    fn_k.response()
    rng = np.random.default_rng(0)
    s_xk.state = rng.uniform(0.3, 0.9, size=klein.n_aktiv)
    try:
        pym.finite_difference(
            function=fn_k, fromsig=s_xk, tosig=[s_ck, s_gk], dx=1e-6, tol=1e-4, verbose=False
        )
        gradient_ok = True
        print("  [OK   ] bestanden")
    except Exception as fehler:  # noqa: BLE001
        gradient_ok = False
        print(f"  [FEHLT] {fehler}")

    print()
    return all(p[1] for p in pruefungen) and gradient_ok


def teil_4_optimierung() -> bool:
    """Kurzer MMA-Lauf: Konvergiert es, und bleiben die Zonen unangetastet?"""
    print("Teil 4: kurzer MMA-Lauf mit Zonen", flush=True)
    print("-" * 78)
    aufgabe = Kragbalken(24, 12, 12, mit_zonen=True)
    fn, s_x, s_rho, s_c, s_g = aufgabe.baue()
    fn.response()
    c_start = float(s_c.state)

    t0 = time.perf_counter()
    pym.minimize_mma(s_x, [s_c, s_g], fn, maxit=20, move=0.2, verbosity=0)
    dauer = time.perf_counter() - t0

    fn.response()
    c_ende = float(s_c.state)
    volumen = (float(s_g.state) + 1.0) * VOLUMENANTEIL
    grau = float(np.mean(4.0 * s_x.state * (1.0 - s_x.state)))

    pruefungen = [
        ("Nachgiebigkeit sinkt", c_ende < c_start, f"{c_start:.4g} -> {c_ende:.4g}"),
        (
            "Volumenvorgabe eingehalten",
            volumen <= VOLUMENANTEIL * 1.02,
            f"{volumen:.4f} bei Vorgabe {VOLUMENANTEIL}",
        ),
        (
            "feste Elemente immer noch 1",
            bool(np.all(s_rho.state[aufgabe.fest] == 1.0)),
            f"kleinster Wert {s_rho.state[aufgabe.fest].min():.6f}",
        ),
        (
            "leere Elemente immer noch 0",
            bool(np.all(s_rho.state[aufgabe.leer] == 0.0)),
            f"groesster Wert {s_rho.state[aufgabe.leer].max():.6f}",
        ),
        (
            "Entwurfsvariablen bleiben in [0, 1]",
            bool(np.all(s_x.state >= -1e-9) and np.all(s_x.state <= 1.0 + 1e-9)),
            f"Spanne {s_x.state.min():.4f} bis {s_x.state.max():.4f}",
        ),
    ]
    breite = max(len(p[0]) for p in pruefungen)
    for name, bestanden, auskunft in pruefungen:
        print(f"  [{'OK   ' if bestanden else 'FEHLT'}] {name.ljust(breite)}  {auskunft}")
    print(f"  20 Iterationen in {dauer:.2f} s ({dauer / 20:.2f} s je Iteration)")
    print(f"  Grauanteil 4*rho*(1-rho) im Mittel: {grau:.4f}")
    print()
    return all(p[1] for p in pruefungen)


def main() -> int:
    """Fuehrt Spike E aus."""
    print("Spike E: Taugt pyMOTO als Geruest?")
    print(f"pyMOTO {pym.__version__ if hasattr(pym, '__version__') else '2.0.1'}")
    print("=" * 78)

    # Reihenfolge bewusst: erst das Inhaltliche, dann die Zeitmessung. Die
    # Zeitmessung kann lange dauern, und ihre Ergebnisse sind weniger wichtig
    # als die Frage, ob Zonen und Optimierer ueberhaupt gehen.
    zonen_ok = teil_2_zonen()
    opt_ok = teil_4_optimierung()
    messungen, zeit_ok = teil_1_und_3_beispiel_und_zeit()

    print("=" * 78)
    if messungen:
        print("Zeiten je vollstaendiger Iteration (Antwort und Ableitung):")
        for m in messungen:
            print(
                f"  {m.nel:>7} Elemente, {m.ndof:>8} Freiheitsgrade: {m.iteration_s:6.2f} s "
                f"-> 150 Iterationen waeren {m.iteration_s * 150 / 60:6.1f} min"
            )
    bestanden = zeit_ok and zonen_ok and opt_ok
    print()
    print("Spike E bestanden." if bestanden else "Spike E NICHT bestanden.")
    return 0 if bestanden else 1


if __name__ == "__main__":
    raise SystemExit(main())
