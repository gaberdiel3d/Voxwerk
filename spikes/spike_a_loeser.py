"""Spike A: Welcher Loeser gewinnt auf diesem Rechner?

Konzept, M0: "Spike A, Loeser (`spikes/loeser_messung.py`): Quader mit zentralem
Balken aus 30 % Material, Rest mit E_min = 1e-9 * E0, Festeinspannung an einer
Seite, Last an der Stirnseite. Loeser: SciPy-LU, CG mit Jacobi-Vorkonditionierer,
PARDISO (nur mit MKL), AMG mit Starrkoerpermoden als Nahnullraum. Groessen etwa
16.000, 57.000 und 150.000 Elemente. Ausgabe: Tabelle mit Zeit je Loesung,
Iterationen und Spitzenspeicher."

Aufbau
------
Jede einzelne Messung laeuft in einem **eigenen Prozess**. Das hat zwei Gruende:

1. Ein Loeser, der den Arbeitsspeicher sprengt, reisst nicht die ganze Messreihe
   mit. Beim ersten Versuch hielt SciPys direkter Loeser bei 54.000 Elementen
   ueber 11,8 GB und musste von Hand abgebrochen werden.
2. Der Spitzenspeicher laesst sich nur je Prozess sauber ablesen. Innerhalb
   eines Prozesses bleibt der Hoechststand des ersten Laufs stehen.

Jede Loesung wird ueber das **echte Residuum** ||K u - f|| / ||f|| geprueft.
Ein iterativer Loeser, der sein Abbruchkriterium erfuellt, kann trotzdem falsch
liegen -- siehe docs/befunde.md, Abschnitt zur Vorabmessung.

Aufruf (PowerShell, in der Umgebung "so"):
    python spikes/spike_a_loeser.py
    python spikes/spike_a_loeser.py --nur cg_mehrgitter --groesse 40 20 20
"""

from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import json
import platform
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

E_MIN = 1e-9
STRAFEXPONENT = 3.0
MATERIALANTEIL = 0.3
CG_TOLERANZ = 1e-8
RESIDUUM_GRENZE = 1e-6  # Ab hier gilt eine Loesung als unbrauchbar.
ZEITGRENZE_S = 900.0

# Etwa 16.000, 57.000 und 150.000 Elemente, wie im Konzept verlangt.
# Alle Kantenzahlen durch 8 teilbar (ausser 20): Das geometrische Mehrgitter von
# pyMOTO bricht sonst mit "Domain sizes must be divisible by 2" ab, weil es das
# Gitter vergroebern muss. Ein erster Anlauf mit 60x31x31 und 85x42x42 verlor
# dadurch genau den Loeser, auf den es ankam.
GROESSEN: tuple[tuple[int, int, int], ...] = ((40, 20, 20), (56, 32, 32), (96, 40, 40))

LOESER_NAMEN: tuple[str, ...] = (
    "direkt_lu",
    "cg_jacobi",
    "cg_mehrgitter",
    "amg_starrkoerper",
    "pardiso",
)


# --------------------------------------------------------------------------- #
# Spitzenspeicher unter Windows, ohne zusaetzliches Paket
# --------------------------------------------------------------------------- #


class _SpeicherZaehler(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.wintypes.DWORD),
        ("PageFaultCount", ctypes.wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def spitzenspeicher_mb() -> float:
    """Hoechster Arbeitsspeicher dieses Prozesses in MB.

    Nutzt die Windows-Schnittstelle GetProcessMemoryInfo. `tracemalloc` taugt
    hier nicht: Es sieht nur, was Python selbst anfordert, und der grosse
    Verbrauch entsteht in C-Bibliotheken wie SuperLU.

    Die Typangaben (`argtypes`, `restype`) sind Pflicht. Ohne sie gibt ctypes
    das Prozess-Handle als 32-Bit-Zahl weiter, der Aufruf schlaegt still fehl
    und liefert 0.
    """
    if platform.system() != "Windows":
        return float("nan")
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel32.GetCurrentProcess.restype = ctypes.wintypes.HANDLE
    kernel32.GetCurrentProcess.argtypes = []
    psapi.GetProcessMemoryInfo.argtypes = [
        ctypes.wintypes.HANDLE,
        ctypes.POINTER(_SpeicherZaehler),
        ctypes.wintypes.DWORD,
    ]
    psapi.GetProcessMemoryInfo.restype = ctypes.wintypes.BOOL

    zaehler = _SpeicherZaehler()
    zaehler.cb = ctypes.sizeof(_SpeicherZaehler)
    if not psapi.GetProcessMemoryInfo(
        kernel32.GetCurrentProcess(), ctypes.byref(zaehler), zaehler.cb
    ):
        return float("nan")
    return zaehler.PeakWorkingSetSize / 1e6


# --------------------------------------------------------------------------- #
# Aufgabenstellung
# --------------------------------------------------------------------------- #


def baue_aufgabe(nelx: int, nely: int, nelz: int):
    """Quader mit zentralem Balken, eingespannt links, Last an der Stirnseite.

    Der Balken fuellt rund MATERIALANTEIL des Quaders; der Rest bekommt E_min.
    Die Last sitzt in der Mitte der freien Stirnflaeche, also **auf dem Balken**.
    Sie darf nicht in einem leeren Element sitzen: Dort waere die Verschiebung
    riesig, und das relative Abbruchkriterium eines iterativen Loesers waere
    trivial erfuellt, lange bevor die Loesung brauchbar ist.
    """
    import pymoto as pym  # noqa: PLC0415 - erst im Messprozess laden

    dom = pym.VoxelDomain(nelx, nely, nelz)

    j, k = np.meshgrid(np.arange(nely + 1), np.arange(nelz + 1), indexing="ij")
    knoten = dom.get_nodenumber(0, j.ravel(), k.ravel())
    bc = np.repeat(knoten * 3, 3) + np.tile([0, 1, 2], knoten.size)

    # Querschnitt des Balkens so waehlen, dass sein Volumen etwa dem
    # Materialanteil entspricht: (by/nely) * (bz/nelz) = MATERIALANTEIL.
    anteil_je_achse = float(np.sqrt(MATERIALANTEIL))
    _i, jj, kk = (a.ravel() for a in dom.get_element_indices())
    balken = (np.abs(jj + 0.5 - nely / 2) <= anteil_je_achse * nely / 2) & (
        np.abs(kk + 0.5 - nelz / 2) <= anteil_je_achse * nelz / 2
    )
    rho = np.where(balken, 1.0, 0.0)
    skal = E_MIN + rho**STRAFEXPONENT * (1.0 - E_MIN)

    f = np.zeros(dom.nnodes * 3, dtype=np.float64)
    f[dom.get_nodenumber(nelx, nely // 2, nelz // 2) * 3 + 1] = -1.0
    f[bc] = 0.0
    return dom, bc, f, skal, float(np.count_nonzero(balken)) / dom.nel


class ZaehlenderVorkonditionierer:
    """Huelle um einen Vorkonditionierer, die seine Anwendungen zaehlt.

    pyMOTOs CG gibt die Iterationszahl nur auf der Konsole aus und legt sie
    nirgends ab. Der Vorkonditionierer wird je Iteration genau einmal
    angewendet, dazu einmal davor -- die Zahl der Anwendungen ist also die
    Iterationszahl plus eins und zugleich das aussagekraeftigere Kostenmass.
    """

    def __init__(self, innen) -> None:
        self.innen = innen
        self.anwendungen = 0

    def update(self, A):
        return self.innen.update(A)

    def solve(self, rhs, x0=None, trans="N"):
        self.anwendungen += 1
        return (
            self.innen.solve(rhs, x0=x0, trans=trans)
            if x0 is not None
            else self.innen.solve(rhs, trans=trans)
        )

    def __getattr__(self, name):
        return getattr(self.innen, name)


# --------------------------------------------------------------------------- #
# Eine einzelne Messung
# --------------------------------------------------------------------------- #


@dataclass
class Ergebnis:
    """Ergebnis einer einzelnen Messung."""

    loeser: str
    nel: int
    ndof: int
    aufbau_s: float | None = None
    loesen_s: float | None = None
    iterationen: int | None = None
    speicher_mb: float | None = None
    residuum: float | None = None
    nachgiebigkeit: float | None = None
    bemerkung: str = ""

    @property
    def brauchbar(self) -> bool:
        """Lief der Loeser durch und ist die Loesung richtig?"""
        return (
            self.loesen_s is not None
            and self.residuum is not None
            and self.residuum < RESIDUUM_GRENZE
        )


def messe_einzeln(loeser_name: str, nelx: int, nely: int, nelz: int) -> Ergebnis:
    """Baut die Aufgabe, loest sie einmal und misst dabei."""
    import pymoto as pym  # noqa: PLC0415
    from pymoto.solvers import CG, DampedJacobi, GeometricMultigrid, SolverSparseLU  # noqa: PLC0415

    dom, bc, f, skal, _anteil = baue_aufgabe(nelx, nely, nelz)
    erg = Ergebnis(loeser=loeser_name, nel=dom.nel, ndof=dom.nnodes * 3)

    t0 = time.perf_counter()
    s_s = pym.Signal("s", skal)
    k = pym.AssembleStiffness(dom, bc=bc, e_modulus=1.0, poisson_ratio=0.3)(s_s).state
    erg.aufbau_s = time.perf_counter() - t0

    zaehler: ZaehlenderVorkonditionierer | None = None
    try:
        if loeser_name == "direkt_lu":
            loeser = SolverSparseLU()
        elif loeser_name == "cg_jacobi":
            zaehler = ZaehlenderVorkonditionierer(DampedJacobi(w=0.5))
            loeser = CG(preconditioner=zaehler, tol=CG_TOLERANZ, maxit=50000)
        elif loeser_name == "cg_mehrgitter":
            zaehler = ZaehlenderVorkonditionierer(GeometricMultigrid(dom))
            loeser = CG(preconditioner=zaehler, tol=CG_TOLERANZ, maxit=5000)
        elif loeser_name == "pardiso":
            from pymoto.solvers import SolverSparsePardiso  # noqa: PLC0415

            loeser = SolverSparsePardiso()
        elif loeser_name == "amg_starrkoerper":
            return _messe_amg(dom, k, f, erg)
        else:
            raise ValueError(f"Unbekannter Loeser: {loeser_name}")
    except Exception as fehler:  # noqa: BLE001
        erg.bemerkung = f"nicht verfuegbar: {type(fehler).__name__}: {str(fehler)[:90]}"
        return erg

    t0 = time.perf_counter()
    try:
        loeser.update(k)
        u = loeser.solve(f)
    except Exception as fehler:  # noqa: BLE001
        erg.bemerkung = f"fehlgeschlagen: {type(fehler).__name__}: {str(fehler)[:90]}"
        erg.speicher_mb = spitzenspeicher_mb()
        return erg
    erg.loesen_s = time.perf_counter() - t0

    erg.residuum = float(np.linalg.norm(k @ u - f) / np.linalg.norm(f))
    erg.nachgiebigkeit = float(f @ u)
    erg.speicher_mb = spitzenspeicher_mb()
    if zaehler is not None:
        erg.iterationen = zaehler.anwendungen - 1
    return erg


def _messe_amg(dom, k, f, erg: Ergebnis) -> Ergebnis:
    """AMG mit den Starrkoerpermoden als Nahnullraum, wie im Konzept verlangt.

    Hinweis: Die Randbedingungen sind in K bereits eingebaut (Zeile und Spalte
    genullt, Wert auf der Diagonalen). Die Starrkoerpermoden liegen damit nicht
    mehr exakt im Nullraum; sie bleiben aber eine gute Naeherung und genau so
    werden sie bei elastischen Problemen ueblicherweise benutzt.
    """
    try:
        import pyamg  # noqa: PLC0415
    except Exception as fehler:  # noqa: BLE001
        erg.bemerkung = f"nicht verfuegbar: {fehler}"
        return erg

    starrkoerper = np.asarray(dom.get_rigid_body_modes())
    t0 = time.perf_counter()
    try:
        hierarchie = pyamg.smoothed_aggregation_solver(k.tocsr(), B=starrkoerper)
        rest: list[float] = []
        u = hierarchie.solve(f, tol=CG_TOLERANZ, accel="cg", residuals=rest, maxiter=2000)
    except Exception as fehler:  # noqa: BLE001
        erg.bemerkung = f"fehlgeschlagen: {type(fehler).__name__}: {str(fehler)[:90]}"
        erg.speicher_mb = spitzenspeicher_mb()
        return erg
    erg.loesen_s = time.perf_counter() - t0
    erg.iterationen = max(len(rest) - 1, 0)
    erg.residuum = float(np.linalg.norm(k @ u - f) / np.linalg.norm(f))
    erg.nachgiebigkeit = float(f @ u)
    erg.speicher_mb = spitzenspeicher_mb()
    return erg


# --------------------------------------------------------------------------- #
# Messreihe
# --------------------------------------------------------------------------- #


def starte_messung(loeser: str, groesse: tuple[int, int, int]) -> Ergebnis:
    """Startet eine Messung in einem eigenen Prozess."""
    befehl = [
        sys.executable,
        "-u",
        str(Path(__file__).resolve()),
        "--nur",
        loeser,
        "--groesse",
        *[str(g) for g in groesse],
        "--als-json",
    ]
    try:
        lauf = subprocess.run(  # noqa: S603 - eigener Pfad, Argumentliste, keine Shell
            befehl, capture_output=True, text=True, timeout=ZEITGRENZE_S, check=False
        )
    except subprocess.TimeoutExpired:
        nelx, nely, nelz = groesse
        return Ergebnis(
            loeser=loeser,
            nel=nelx * nely * nelz,
            ndof=(nelx + 1) * (nely + 1) * (nelz + 1) * 3,
            bemerkung=f"abgebrochen nach {ZEITGRENZE_S:.0f} s",
        )

    for zeile in reversed(lauf.stdout.splitlines()):
        if zeile.startswith("{"):
            return Ergebnis(**json.loads(zeile))
    nelx, nely, nelz = groesse
    kurz = (lauf.stderr.strip().splitlines() or ["keine Ausgabe"])[-1][:90]
    return Ergebnis(
        loeser=loeser,
        nel=nelx * nely * nelz,
        ndof=(nelx + 1) * (nely + 1) * (nelz + 1) * 3,
        bemerkung=f"Prozess beendet mit {lauf.returncode}: {kurz}",
    )


def zeile(erg: Ergebnis) -> str:
    """Eine Tabellenzeile."""
    zeit = f"{erg.loesen_s:8.2f}" if erg.loesen_s is not None else "       -"
    iters = f"{erg.iterationen:>6}" if erg.iterationen is not None else "     -"
    speicher = f"{erg.speicher_mb:8.0f}" if erg.speicher_mb is not None else "       -"
    rest = f"{erg.residuum:.1e}" if erg.residuum is not None else "      -"
    urteil = "ok" if erg.brauchbar else (erg.bemerkung or "Residuum zu gross")
    return f"  {erg.loeser:<18}{zeit} s{iters}{speicher} MB   {rest}   {urteil}"


def main() -> int:
    """Fuehrt die Messreihe aus oder, mit --nur, eine einzelne Messung."""
    zerleger = argparse.ArgumentParser(description="Spike A: Loesermessung")
    zerleger.add_argument("--nur", choices=LOESER_NAMEN, default=None)
    zerleger.add_argument("--groesse", nargs=3, type=int, default=None, metavar=("NX", "NY", "NZ"))
    zerleger.add_argument("--als-json", action="store_true")
    argumente = zerleger.parse_args()

    if argumente.nur is not None:
        groesse = tuple(argumente.groesse or GROESSEN[0])
        erg = messe_einzeln(argumente.nur, *groesse)
        if argumente.als_json:
            print(json.dumps(asdict(erg)))
        else:
            print(zeile(erg))
        return 0

    print("Spike A: Loesermessung")
    print(f"System: {platform.platform()}, Python {platform.python_version()}")
    print(
        f"Aufgabe: Quader mit zentralem Balken aus {MATERIALANTEIL:.0%} Material, "
        f"Rest E_min = {E_MIN:g}, links eingespannt, Last an der Stirnseite."
    )
    print(f"CG-Toleranz {CG_TOLERANZ:g}, Zeitgrenze je Messung {ZEITGRENZE_S:.0f} s")
    print("=" * 92)

    alle: list[Ergebnis] = []
    direkt_aufgeben = False
    for groesse in GROESSEN:
        nelx, nely, nelz = groesse
        print(f"\n{nelx * nely * nelz} Elemente ({nelx}x{nely}x{nelz})", flush=True)
        print(f"  {'Loeser':<18}{'Zeit':>10}{'Iter.':>6}{'Speicher':>11}   {'Residuum':<9}  Urteil")
        print("  " + "-" * 88)
        for name in LOESER_NAMEN:
            if name == "direkt_lu" and direkt_aufgeben:
                print(f"  {'direkt_lu':<18}       -     -          -         -   uebersprungen")
                continue
            erg = starte_messung(name, groesse)
            alle.append(erg)
            print(zeile(erg), flush=True)
            # Der direkte Loeser waechst so stark, dass eine weitere Groesse
            # den Rechner lahmlegen wuerde. Rechtzeitig aussteigen.
            if name == "direkt_lu" and (
                not erg.brauchbar or (erg.speicher_mb or 0) > 2500 or (erg.loesen_s or 0) > 30
            ):
                direkt_aufgeben = True

    print("\n" + "=" * 92)
    brauchbare = [e for e in alle if e.brauchbar]
    if not brauchbare:
        print("Kein Loeser hat eine brauchbare Loesung geliefert.")
        return 1
    groesste = max(e.nel for e in brauchbare)
    beste = min(
        (e for e in brauchbare if e.nel == groesste), key=lambda e: e.loesen_s or float("inf")
    )
    print(
        f"Schnellster brauchbarer Loeser bei {groesste} Elementen: {beste.loeser} "
        f"mit {beste.loesen_s:.2f} s und {beste.speicher_mb:.0f} MB."
    )
    print(
        f"Hochgerechnet auf 150 Iterationen: {beste.loesen_s * 150 / 60:.1f} min "
        "je Optimierungslauf (eine Loesung je Iteration, ein Lastfall)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
