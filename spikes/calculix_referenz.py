"""CalculiX (C3D10) als unabhaengige Referenz fuer den Nachweis am Tetraedernetz.

Frage: Welcher Nachweis am fertigen Netz liegt dem Bauteil naeher? Der Nachweis
des Programms (fTetWild, `validation/am_netz.nachweis_am_netz`) und der fruehere
mit Gmsh unterscheiden sich in der Auslastung um den Faktor 3,5. Hier rechnet
CalculiX mit quadratischen Tetraedern (C3D10) auf **denselben gespeicherten
Netzen** mit **denselben Randbedingungen**, ueber mehrere Netzfeinheiten.

Aufbau wie `nachweis_am_netz` (vorhandene Funktionen, nichts nachgebaut):
Haut -> `vergroebere_fuer_nachweis` -> `_lies_haut` -> fTetWild ->
`baue_basis(ordnung=2)` -> `randbedingungen_am_netz(RAND_TOLERANZ_MM)`.

**Randbedingungen fuer C3D10.** Die P2-Lagrange-Ansaetze von scikit-fem und die
Ansatzfunktionen des C3D10 sind derselbe Raum (Ecken plus Kantenmitten,
vollstaendig quadratisch). Deshalb werden **die Knoten und der Lastvektor des
Programms unveraendert uebernommen**: gesperrt sind alle Knoten (Ecken und
Kantenmitten) der Lagerfacetten in allen drei Richtungen, die Last steht als
`*CLOAD` mit den konsistenten Knotenkraeften aus `flaechenlast_aus_auswahl`.
Ein `*DLOAD`-Druck wuerde fuer eine gleichmaessige Traktion dieselben Integrale
liefern, nicht aber fuer eine ungleichmaessige (Bolzenpressung) -- und er waere
eine zweite Herleitung derselben Last.

**Nachgiebigkeit** wie im Programm (`loese_tetraeder`): c = F . u, ohne 1/2.

Modi (Umgebungen siehe .claude/skills/netzvergleich-spike/SKILL.md):

    quader   <ordner>                      Kontrolltest Material (PARDISO-Umgebung)
    netze    <ordner> <h_mm>...            fTetWild-Netze, vergroeberte Haut (PARDISO)
    gmsh     <ordner> <h_mm>...            Gmsh-Netze auf derselben Haut (Umgebung so)
    programm <ordner> <netz.npz>...        Programm-FE P2 mit PARDISO (PARDISO)
    ccx      <ordner> <netz.npz>...        CalculiX C3D10, SPOOLES (PARDISO-Umgebung)
    ccx-iter <ordner> <netz.npz>...        CalculiX C3D10, ITERATIVE CHOLESKY
    tabelle  <ordner>                      alle Ergebnisse als Tabelle

Beispiel (PowerShell):

    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\calculix_referenz.py netze $ordner 3 2
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any

import numpy as np

WURZEL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WURZEL / "spikes"))

LAUF = Path(
    r"C:\Users\<user>\AppData\Local\Temp\claude\e--Projekte-strukturoptimierer"
    r"\8bdde739-ceab-430c-aacb-6bfb1d5e01b3\scratchpad\lauf1mm"
)
KONFIG = LAUF / "konfig.yaml"
HAUT = LAUF / "ergebnis" / "ergebnis.stl"
CCX = Path(r"C:\Users\<user>\miniforge3\envs\so\Library\bin\ccx.exe")
FADEN = "6"

# C3D10: Kantenmitten in der Reihenfolge (1,2), (2,3), (3,1), (1,4), (2,4), (3,4).
C3D10_KANTEN = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))


# --------------------------------------------------------------------------- #
# Hilfen
# --------------------------------------------------------------------------- #


def spitzenspeicher_gb() -> float:
    """Hoechster Arbeitssatz dieses Prozesses in GB (Windows, ohne psutil)."""

    class Zaehler(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    z = Zaehler()
    z.cb = ctypes.sizeof(z)
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(z), z.cb)
    return z.PeakWorkingSetSize / 1024**3


def aufbau() -> tuple[Any, Any, Any]:
    """Konfiguration, Druckkoordinatensystem und Aufgabe wie im Lauf."""
    from strukturoptimierer.config.lesen import lies_konfiguration
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    if not KONFIG.is_file():
        raise SystemExit(f"Konfiguration fehlt: {KONFIG}")
    konf = lies_konfiguration(KONFIG)
    gebaut = baue_aufgabe(konf, bettflaeche=konf.richtung_wahl)
    return konf, gebaut.system, gebaut.aufgabe


def netzguete(knoten: np.ndarray, tetraeder: np.ndarray) -> np.ndarray:
    """Formguete je Tetraeder: 6*sqrt(2)*V / l_rms^3, 1 fuer den regelmaessigen."""
    from strukturoptimierer.validation.tetraeder_fe import tetraedervolumen

    p = knoten[tetraeder]
    l2 = np.zeros(len(tetraeder))
    for i, j in C3D10_KANTEN:
        l2 += np.sum((p[:, i] - p[:, j]) ** 2, axis=1)
    lrms = np.sqrt(l2 / 6.0)
    return 6.0 * np.sqrt(2.0) * tetraedervolumen(knoten, tetraeder) / lrms**3


def speichere_netz(ziel: Path, knoten: np.ndarray, tetraeder: np.ndarray, **info: Any) -> None:
    q = netzguete(knoten, tetraeder)
    from strukturoptimierer.validation.tetraeder_fe import tetraedervolumen

    info.update(
        tetraeder=int(len(tetraeder)),
        knoten=int(len(knoten)),
        volumen_mm3=float(tetraedervolumen(knoten, tetraeder).sum()),
        q_min=float(q.min()),
        anteil_q_unter_0_1=float(np.mean(q < 0.1)),
    )
    np.savez(ziel, knoten=knoten, tetraeder=tetraeder, info=json.dumps(info))
    print(f"  gespeichert {ziel.name}: {json.dumps(info)}", flush=True)


def lade_netz(pfad: Path) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    daten = np.load(pfad)
    return (
        np.asarray(daten["knoten"], dtype=np.float64),
        np.asarray(daten["tetraeder"], dtype=np.int64),
        json.loads(str(daten["info"])),
    )


def schreibe_ergebnis(ordner: Path, schluessel: str, werte: dict[str, Any]) -> None:
    datei = ordner / "ergebnisse.json"
    alle = json.loads(datei.read_text(encoding="utf-8")) if datei.is_file() else {}
    alle[schluessel] = werte
    datei.write_text(json.dumps(alle, indent=1), encoding="utf-8")


def auswertung(
    spannungen: np.ndarray, basis: Any, profil: Any, konf: Any, system: Any, h_voxel: float
) -> dict[str, Any]:
    """Dieselbe Vorschrift wie `nachweis_am_netz`: Glaettung R = h, Zone 3h."""
    from strukturoptimierer.strength.auswertung import NACHBARLAGEN
    from strukturoptimierer.strength.versagen import auslastung
    from strukturoptimierer.validation.am_netz import _ausgenommen_um_auswahl
    from strukturoptimierer.validation.festigkeit_netz import (
        glaette_im_radius,
        tetmittelpunkte,
        tetvolumen,
    )

    mitten, volumen = tetmittelpunkte(basis), tetvolumen(basis)
    roh = auslastung(spannungen, profil)
    geglaettet = glaette_im_radius(roh, mitten, volumen, radius_mm=h_voxel)
    bewertbar = ~_ausgenommen_um_auswahl(konf, system, mitten, zone_mm=(NACHBARLAGEN + 1) * h_voxel)
    innen = np.flatnonzero(bewertbar)
    # Diagnose: Formguete am Hoechstwert und Hoechstwert ohne Splitter (q < 0,1).
    q = netzguete(basis.mesh.p.T, basis.mesh.t[:4].T)
    gut = innen[q[innen] >= 0.1]
    diagnose = {
        "q_am_hoechstwert_geglaettet": float(q[innen[int(np.argmax(geglaettet[innen]))]]),
        "q_am_hoechstwert_roh": float(q[innen[int(np.argmax(roh[innen]))]]),
        "auslastung_roh_ohne_q_unter_0_1": float(roh[gut].max()),
        "auslastung_geglaettet_ohne_q_unter_0_1": float(geglaettet[gut].max()),
        "nachbarn_im_radius_median": float(
            np.median([len(n) for n in _baum_nachbarn(mitten[innen], h_voxel)])
        ),
    }
    ig = innen[int(np.argmax(geglaettet[innen]))]
    ir = innen[int(np.argmax(roh[innen]))]
    ia = int(np.argmax(roh))
    return {
        "auslastung_geglaettet": float(geglaettet[ig]),
        "ort_geglaettet": [float(w) for w in mitten[ig]],
        "auslastung_roh_bewertbar": float(roh[ir]),
        "ort_roh_bewertbar": [float(w) for w in mitten[ir]],
        "auslastung_roh_alle": float(roh[ia]),
        "ort_roh_alle": [float(w) for w in mitten[ia]],
        "bewertet": int(innen.size),
        "radius_mm": float(h_voxel),
        "zone_mm": float((NACHBARLAGEN + 1) * h_voxel),
        **diagnose,
    }


def _baum_nachbarn(orte: np.ndarray, radius: float) -> list[list[int]]:
    """Wie viele Tetraedermitten im Glaettungsradius liegen (eigene mitgezaehlt)."""
    from scipy.spatial import cKDTree

    return cKDTree(orte).query_ball_point(orte, radius)


def gleichgewicht(orte: np.ndarray, kraft: np.ndarray, reaktion: np.ndarray) -> dict[str, Any]:
    """Resultierende und Moment (um den Ursprung) von Last und Lagerreaktion.

    `kraft` und `reaktion` haben die Form (Knoten, 3).
    """
    fl = kraft.sum(axis=0)
    fr = reaktion.sum(axis=0)
    ml = np.cross(orte, kraft).sum(axis=0)
    mr = np.cross(orte, reaktion).sum(axis=0)
    return {
        "last_N": fl.tolist(),
        "reaktion_N": fr.tolist(),
        "rest_N": float(np.linalg.norm(fl + fr)),
        "last_moment_Nmm": ml.tolist(),
        "reaktion_moment_Nmm": mr.tolist(),
        "rest_moment_Nmm": float(np.linalg.norm(ml + mr)),
    }


# --------------------------------------------------------------------------- #
# CalculiX
# --------------------------------------------------------------------------- #


def c3d10_verbindung(basis: Any) -> tuple[np.ndarray, np.ndarray]:
    """Knoten und C3D10-Elemente aus einer P2-Basis, positiv orientiert.

    Der Knoten k traegt die Freiheitsgrade 3k, 3k+1, 3k+2 (geprueft).

    Returns:
        Knotenkoordinaten (n, 3) und Elemente (m, 10), nullbasiert.
    """
    from strukturoptimierer.validation.tetraeder_fe import doflagen

    edofs = np.asarray(basis.element_dofs, dtype=np.int64)  # (30, m)
    if edofs.shape[0] != 30:
        raise ValueError(f"Erwartet 30 Freiheitsgrade je Element, gefunden {edofs.shape[0]}.")
    knoten_el = edofs[0::3] // 3
    for d in (1, 2):
        if not np.array_equal(edofs[d::3], 3 * knoten_el + d):
            raise ValueError("Die Freiheitsgrade liegen nicht als x, y, z je Knoten vor.")
    orte = doflagen(basis)[::3]
    if not np.array_equal(knoten_el[:4], basis.mesh.t):
        raise ValueError("Die ersten vier Knoten je Element sind nicht die Ecken.")

    # Kantenmitte zu jedem Eckpaar: M[e, i, j]
    ecken = orte[knoten_el[:4]]  # (4, m, 3)
    m = knoten_el.shape[1]
    mitte = np.full((m, 4, 4), -1, dtype=np.int64)
    zeilen = np.arange(m)
    for zeile in range(4, 10):
        p = orte[knoten_el[zeile]]
        abst = np.stack(
            [np.linalg.norm(p - 0.5 * (ecken[i] + ecken[j]), axis=1) for i, j in C3D10_KANTEN]
        )
        wahl = np.argmin(abst, axis=0)
        if float(abst[wahl, zeilen].max()) > 1e-9:
            raise ValueError("Ein Kantenmittenknoten liegt nicht auf einer Kantenmitte.")
        paare = np.asarray(C3D10_KANTEN)[wahl]
        mitte[zeilen, paare[:, 0], paare[:, 1]] = knoten_el[zeile]
        mitte[zeilen, paare[:, 1], paare[:, 0]] = knoten_el[zeile]
    oben = np.triu_indices(4, 1)
    if np.any(mitte[:, oben[0], oben[1]] < 0):
        raise ValueError("Nicht jede Kante hat einen Mittenknoten.")

    reihen = np.tile(np.arange(4), (m, 1))
    a, b, c = (ecken[i] - ecken[0] for i in (1, 2, 3))
    negativ = np.einsum("ij,ij->i", a, np.cross(b, c)) < 0.0
    reihen[negativ, 1], reihen[negativ, 2] = 2, 1
    eck = knoten_el[:4].T[zeilen[:, None], reihen]
    mid = np.stack([mitte[zeilen, reihen[:, i], reihen[:, j]] for i, j in C3D10_KANTEN], axis=1)
    elemente = np.hstack([eck, mid])

    p = orte[elemente[:, :4]]
    vol = np.einsum("ij,ij->i", p[:, 1] - p[:, 0], np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 0]))
    if np.any(vol <= 0.0):
        raise ValueError("Nach dem Umordnen sind nicht alle Elemente positiv orientiert.")
    return orte, elemente


def schreibe_inp(
    ziel: Path,
    orte: np.ndarray,
    elemente: np.ndarray,
    kennwerte: Any,
    gesperrte_dofs: np.ndarray,
    kraft: np.ndarray,
    spannungen: bool = True,
    statik: str = "*STATIC",
) -> None:
    """CalculiX-Eingabe: C3D10, ENGINEERING CONSTANTS, *BOUNDARY, *CLOAD.

    `*BOUNDARY` je Freiheitsgrad (Knoten, Richtung), wie im Programm; NFIX sind
    die Knoten mit mindestens einem gesperrten Freiheitsgrad (fuer RF).
    """
    from strukturoptimierer.material import engineering_constants

    e1, e2, e3, nu12, nu13, nu23, g12, g13, g23 = engineering_constants(kennwerte)
    with ziel.open("w", encoding="utf-8") as f:
        f.write("*HEADING\nCalculiX-Referenz C3D10\n*NODE, NSET=NALL\n")
        for i, (x, y, z) in enumerate(orte):
            f.write(f"{i + 1},{x:.12e},{y:.12e},{z:.12e}\n")
        f.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n")
        for e, kn in enumerate(elemente + 1):
            f.write(f"{e + 1}," + ",".join(map(str, kn)) + "\n")
        f.write("*NSET, NSET=NFIX\n")
        for k in np.unique(gesperrte_dofs // 3) + 1:
            f.write(f"{k}\n")
        f.write(
            "*MATERIAL, NAME=WERKSTOFF\n*ELASTIC, TYPE=ENGINEERING CONSTANTS\n"
            f"{e1:.12g},{e2:.12g},{e3:.12g},{nu12:.12g},{nu13:.12g},{nu23:.12g},{g12:.12g},{g13:.12g}\n{g23:.12g}\n"
            "*SOLID SECTION, ELSET=EALL, MATERIAL=WERKSTOFF\n"
            "*STEP\n"
            f"{statik}\n"
            "*BOUNDARY\n"
        )
        for d in gesperrte_dofs:
            f.write(f"{d // 3 + 1},{d % 3 + 1},{d % 3 + 1},0.0\n")
        f.write("*CLOAD\n")
        for d in np.flatnonzero(kraft != 0.0):
            f.write(f"{d // 3 + 1},{d % 3 + 1},{kraft[d]:.12e}\n")
        f.write("*NODE PRINT, NSET=NALL\nU\n*NODE PRINT, NSET=NFIX\nRF\n")
        if spannungen:
            f.write("*EL PRINT, ELSET=EALL\nS\n")
        f.write("*END STEP\n")


def rufe_ccx(inp: Path, zeitgrenze_s: float = 7200.0) -> tuple[int, str, float]:
    """Ruft ccx mit Argumentliste; Bibliotheksordner der conda-Umgebung in PATH."""
    if not CCX.is_file():
        raise SystemExit(f"CalculiX fehlt: {CCX}")
    wurzel = CCX.parents[2]
    ordner = [CCX.parent] + [
        p
        for p in (
            wurzel / "Library" / "mingw-w64" / "bin",
            wurzel / "Library" / "usr" / "bin",
            wurzel / "bin",
            wurzel,
        )
        if p.is_dir()
    ]
    umgebung = os.environ.copy()
    umgebung["PATH"] = os.pathsep.join([str(o) for o in ordner] + [umgebung.get("PATH", "")])
    umgebung["OMP_NUM_THREADS"] = FADEN
    umgebung["CCX_NPROC_EQUATION_SOLVER"] = FADEN
    beginn = time.perf_counter()
    lauf = subprocess.run(  # noqa: S603 - fester Pfad, Argumentliste, keine Shell
        [str(CCX), "-i", inp.stem],
        cwd=str(inp.parent),
        env=umgebung,
        capture_output=True,
        text=True,
        timeout=zeitgrenze_s,
        check=False,
    )
    return lauf.returncode, lauf.stdout + lauf.stderr, time.perf_counter() - beginn


def lies_bloecke(dat: Path) -> dict[str, np.ndarray]:
    """Liest die Bloecke 'displacements', 'forces' und 'stresses' einer .dat."""
    zeilen = dat.read_text(encoding="utf-8", errors="replace").splitlines()
    bloecke: dict[str, np.ndarray] = {}
    i = 0
    while i < len(zeilen):
        kopf = zeilen[i].strip()
        name = next(
            (n for n in ("displacements", "forces", "stresses") if kopf.startswith(n)), None
        )
        if name is None:
            i += 1
            continue
        i += 1
        while i < len(zeilen) and not zeilen[i].strip():
            i += 1
        anfang = i
        while i < len(zeilen) and zeilen[i].strip():
            i += 1
        werte = np.array(" ".join(zeilen[anfang:i]).split(), dtype=np.float64)
        spalten = len(zeilen[anfang].split())
        bloecke[name] = werte.reshape(-1, spalten)
    return bloecke


def loese_ccx(
    arbeitsordner: Path,
    name: str,
    orte: np.ndarray,
    elemente: np.ndarray,
    kennwerte: Any,
    gesperrte_dofs: np.ndarray,
    kraft: np.ndarray,
    spannungen: bool = True,
    statik: str = "*STATIC",
) -> dict[str, Any]:
    """Schreibt, rechnet und liest einen CalculiX-Lauf."""
    arbeitsordner.mkdir(parents=True, exist_ok=True)
    inp = arbeitsordner / f"{name}.inp"
    beginn = time.perf_counter()
    schreibe_inp(
        inp, orte, elemente, kennwerte, np.unique(gesperrte_dofs), kraft, spannungen, statik
    )
    t_schreiben = time.perf_counter() - beginn
    rueck, ausgabe, t_ccx = rufe_ccx(inp)
    (arbeitsordner / f"{name}.ausgabe.txt").write_text(ausgabe, encoding="utf-8")
    dat = arbeitsordner / f"{name}.dat"
    if rueck != 0 or not dat.is_file():
        letzte = "\n".join(ausgabe.strip().splitlines()[-15:])
        raise RuntimeError(f"CalculiX brach ab (Rueckgabe {rueck}). Letzte Ausgabe:\n{letzte}")
    beginn = time.perf_counter()
    bl = lies_bloecke(dat)
    u = np.zeros(3 * len(orte))
    knr = bl["displacements"][:, 0].astype(np.int64) - 1
    for d in range(3):
        u[3 * knr + d] = bl["displacements"][:, 1 + d]
    rf = np.zeros((len(orte), 3))
    rnr = bl["forces"][:, 0].astype(np.int64) - 1
    rf[rnr] = bl["forces"][:, 1:4]
    erg: dict[str, Any] = {"u": u, "rf": rf}
    if spannungen:
        s = bl["stresses"]  # elem, ip, sxx, syy, szz, sxy, sxz, syz
        enr = s[:, 0].astype(np.int64) - 1
        summe = np.zeros((len(elemente), 6))
        zahl = np.zeros(len(elemente))
        np.add.at(summe, enr, s[:, 2:8])
        np.add.at(zahl, enr, 1.0)
        if np.any(zahl == 0):
            raise ValueError("Zu einigen Elementen fehlen Spannungen in der .dat.")
        mittel = summe / zahl[:, None]
        # CalculiX: xx, yy, zz, xy, xz, yz -> Projekt: xx, yy, zz, yz, xz, xy
        erg["spannungen"] = mittel[:, [0, 1, 2, 5, 4, 3]]
        erg["ip_je_element"] = float(zahl.mean())
    erg["loeser_zeile"] = [z for z in ausgabe.splitlines() if "solver" in z.lower()][:3]
    erg["zeit_ccx_s"] = t_ccx
    erg["zeit_schreiben_s"] = t_schreiben
    erg["zeit_lesen_s"] = time.perf_counter() - beginn
    if not (arbeitsordner / "behalten").exists():
        for endung in (".inp", ".dat", ".frd"):
            (arbeitsordner / f"{name}{endung}").unlink(missing_ok=True)
    return erg


# --------------------------------------------------------------------------- #
# Modi
# --------------------------------------------------------------------------- #


def modus_quader(ordner: Path) -> None:
    """Quader unter Zug in x und in z: E aus CalculiX gegen E1 und E3."""
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.validation.tetraeder_fe import (
        baue_basis,
        doflagen,
        flaechenlast,
        freiheitsgrade_in,
        loese_tetraeder,
        quadernetz,
    )

    _konf, _system, aufgabe = aufbau()
    kw = aufgabe.material.steifigkeit
    c = steifigkeit(kw)
    sigma = 10.0
    print(
        f"Material {aufgabe.material.name if hasattr(aufgabe.material, 'name') else ''}: "
        f"E1 {kw.E1_MPa}, E3 {kw.E3_MPa}, nu12 {kw.nu12}, nu13 {kw.nu13}, G13 {kw.G13_MPa}",
        flush=True,
    )
    zeilen = {}
    for achse, masse in ((0, (20.0, 10.0, 10.0)), (2, (10.0, 10.0, 20.0))):
        knoten, tet = quadernetz(masse, (4, 2, 2) if achse == 0 else (2, 2, 4))
        basis = baue_basis(knoten, tet, ordnung=2)
        lage = doflagen(basis)
        # Symmetrielager: u_i = 0 auf der Ebene x_i = 0 (exakt bei achsparalleler Orthotropie).
        gesperrt = np.concatenate(
            [freiheitsgrade_in(basis, np.isclose(lage[:, i], 0.0), (i,)) for i in range(3)]
        )
        laenge = masse[achse]
        t = np.zeros(3)
        t[achse] = sigma
        kraft = flaechenlast(basis, lambda p, a=achse, L=laenge: np.isclose(p[a], L), t)
        orte, elemente = c3d10_verbindung(basis)
        erg = loese_ccx(ordner / "quader", f"quader_{achse}", orte, elemente, kw, gesperrt, kraft)
        prog = loese_tetraeder(basis, c, gesperrt, kraft, loeser="superlu").verschiebung
        stirn = np.isclose(orte[:, achse], laenge)
        quer = [i for i in range(3) if i != achse]
        for name, u in (("ccx", erg["u"]), ("programm", prog)):
            eps = u[3 * np.flatnonzero(stirn) + achse].mean() / laenge
            querd = {
                q: u[3 * np.flatnonzero(np.isclose(orte[:, q], masse[q])) + q].mean() / masse[q]
                for q in quer
            }
            zeilen[f"{name}_zug_{'xyz'[achse]}"] = {
                "E_MPa": sigma / eps,
                **{f"-eps_{'xyz'[q]}/eps_{'xyz'[achse]}": -querd[q] / eps for q in quer},
            }
    soll = {
        "E1": kw.E1_MPa,
        "E3": kw.E3_MPa,
        "nu12": kw.nu12,
        "nu13": kw.nu13,
        "nu31 = nu13*E3/E1": kw.nu13 * kw.E3_MPa / kw.E1_MPa,
    }
    print(json.dumps({"soll": soll, "gemessen": zeilen}, indent=1), flush=True)
    schreibe_ergebnis(ordner, "quader", {"soll": soll, "gemessen": zeilen})


def modus_netze(ordner: Path, kanten: list[float]) -> None:
    """fTetWild-Netze auf der vergroeberten Haut, wie `nachweis_am_netz`."""
    from strukturoptimierer.validation.am_netz import _lies_haut
    from strukturoptimierer.validation.ftetwild import vernetze_tetraeder_ftetwild
    from strukturoptimierer.validation.netz_vergroebern import vergroebere_fuer_nachweis

    for h in kanten:
        haut = ordner / f"haut_{h:g}.stl"
        vorbereitet = vergroebere_fuer_nachweis(HAUT, haut, h)
        print(f"h = {h:g} mm: {vorbereitet.als_text() or 'nicht vergroebert'}", flush=True)
        if not vorbereitet.vergroebert and vorbereitet.pfad != haut:
            haut.write_bytes(Path(vorbereitet.pfad).read_bytes())
        hk, hf = _lies_haut(haut)
        beginn = time.perf_counter()
        knoten, tet = vernetze_tetraeder_ftetwild(hk, hf, h)
        dauer = time.perf_counter() - beginn
        speichere_netz(
            ordner / f"ftet_{h:g}.npz",
            knoten,
            tet,
            vernetzer="fTetWild",
            h_mm=h,
            zeit_vernetzen_s=dauer,
            haut_dreiecke=int(len(hf)),
            spitze_gb=spitzenspeicher_gb(),
        )


def modus_gmsh(ordner: Path, kanten: list[float]) -> None:
    """Gmsh-Netze auf derselben vergroeberten Haut (nur Vergleich, GPL)."""
    from gmsh_adapter import lies_msh_tetraeder, vernetze_tetraeder

    from strukturoptimierer.validation.ftetwild import positiv_orientiert

    for h in kanten:
        haut = ordner / f"haut_{h:g}.stl"
        if not haut.is_file():
            raise SystemExit(f"Haut fehlt ({haut}); zuerst 'netze' in der PARDISO-Umgebung.")
        msh = ordner / f"gmsh_{h:g}.msh"
        beginn = time.perf_counter()
        vernetze_tetraeder(haut, msh, h)
        knoten, tet = lies_msh_tetraeder(msh)
        dauer = time.perf_counter() - beginn
        # Gmsh liefert am Bauteil je Netz ein flaches Tetraeder (Volumen exakt 0,
        # vier Knoten in einer Ebene); es macht die Steifigkeitsmatrix singulaer
        # (NaN). Entfernt, das aendert das Volumen nicht.
        from strukturoptimierer.validation.tetraeder_fe import tetraedervolumen

        flach = tetraedervolumen(knoten, tet) <= 0.0
        print(f"  Gmsh {h:g} mm: {int(flach.sum())} Tetraeder mit Volumen 0 entfernt", flush=True)
        tet = tet[~flach]
        benutzt, neu = np.unique(tet, return_inverse=True)
        knoten = np.ascontiguousarray(knoten[benutzt], dtype=np.float64)
        tet = positiv_orientiert(knoten, neu.reshape(tet.shape).astype(np.int64))
        speichere_netz(
            ordner / f"gmsh_{h:g}.npz",
            knoten,
            tet,
            vernetzer="Gmsh",
            h_mm=h,
            zeit_vernetzen_s=dauer,
        )
        msh.unlink(missing_ok=True)


def _basis_und_rand(netzdatei: Path) -> tuple[Any, ...]:
    from strukturoptimierer.validation.am_netz import RAND_TOLERANZ_MM, randbedingungen_am_netz
    from strukturoptimierer.validation.tetraeder_fe import baue_basis

    konf, system, aufgabe = aufbau()
    knoten, tet, info = lade_netz(netzdatei)
    beginn = time.perf_counter()
    basis = baue_basis(knoten, tet, ordnung=2)
    gesperrt, lasten = randbedingungen_am_netz(konf, system, basis, RAND_TOLERANZ_MM)
    if len(lasten) != 1:
        raise SystemExit(f"Erwartet ein Lastfall, gefunden {len(lasten)}.")
    kraft = next(iter(lasten.values()))
    return konf, system, aufgabe, basis, gesperrt, kraft, info, time.perf_counter() - beginn


def modus_programm(ordner: Path, netze: list[Path]) -> None:
    """Programm-FE (P2, scikit-fem, PARDISO) mit derselben Vorschrift."""
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.validation.tetraeder_fe import (
        doflagen,
        loese_tetraeder,
        steifigkeitsmatrix,
        tetspannungen,
    )

    for netzdatei in netze:
        beginn = time.perf_counter()
        konf, system, aufgabe, basis, gesperrt, kraft, info, t_rand = _basis_und_rand(netzdatei)
        c = steifigkeit(aufgabe.material.steifigkeit)
        t0 = time.perf_counter()
        erg = loese_tetraeder(basis, c, gesperrt, kraft, loeser="pardiso")
        t_loesen = time.perf_counter() - t0
        u = erg.verschiebung
        spannungen = tetspannungen(basis, u, c)
        werte = auswertung(spannungen, basis, aufgabe.material, konf, system, aufgabe.gitter.h_mm)
        k = steifigkeitsmatrix(basis, c)
        r = k @ u - kraft
        frei = np.ones(basis.N, dtype=bool)
        frei[gesperrt] = False
        orte = doflagen(basis)[::3]
        reaktion = r.reshape(-1, 3) * (~frei).reshape(-1, 3)
        werte.update(
            netz=netzdatei.name,
            loeser="Programm P2 (scikit-fem, PARDISO)",
            info=info,
            tetraeder=int(erg.anzahl_tetraeder),
            dof=int(erg.ndof),
            dof_frei=int(frei.sum()),
            gesperrte_knoten=int(len(gesperrt) // 3),
            nachgiebigkeit=float(erg.nachgiebigkeit),
            u_max=float(np.linalg.norm(u.reshape(-1, 3), axis=1).max()),
            residuum_frei=float(np.linalg.norm(r[frei]) / np.linalg.norm(kraft)),
            gleichgewicht=gleichgewicht(orte, kraft.reshape(-1, 3), reaktion),
            zeit_rand_s=t_rand,
            zeit_loesen_s=t_loesen,
            zeit_gesamt_s=time.perf_counter() - beginn,
            spitze_gb=spitzenspeicher_gb(),
        )
        print(json.dumps(werte, indent=1), flush=True)
        schreibe_ergebnis(ordner, f"programm|{netzdatei.stem}", werte)
        np.save(ordner / f"u_programm_{netzdatei.stem}.npy", u)


def modus_ccx(ordner: Path, netze: list[Path], iterativ: bool = False) -> None:
    """CalculiX C3D10 auf demselben Netz, mit denselben Randbedingungen.

    `iterativ`: `*STATIC, SOLVER=ITERATIVE CHOLESKY` statt SPOOLES. Gebraucht ab
    1,5 mm: SPOOLES brach dort mit Zugriffsverletzung (0xC0000005) bei 14,4 GB ab.
    """
    statik = "*STATIC, SOLVER=ITERATIVE CHOLESKY" if iterativ else "*STATIC"
    kennung = "ccxit" if iterativ else "ccx"
    for netzdatei in netze:
        beginn = time.perf_counter()
        konf, system, aufgabe, basis, gesperrt, kraft, info, t_rand = _basis_und_rand(netzdatei)
        orte, elemente = c3d10_verbindung(basis)
        erg = loese_ccx(
            ordner / "ccx",
            f"{kennung}_{netzdatei.stem}",
            orte,
            elemente,
            aufgabe.material.steifigkeit,
            gesperrt,
            kraft,
            statik=statik,
        )
        u = erg["u"]
        werte = auswertung(
            erg["spannungen"], basis, aufgabe.material, konf, system, aufgabe.gitter.h_mm
        )
        vergleich = ordner / f"u_programm_{netzdatei.stem}.npy"
        up = np.load(vergleich) if vergleich.is_file() else None
        if up is not None and up.shape == u.shape and np.all(np.isfinite(up)):
            werte["u_abweichung_zum_programm_rel"] = float(
                np.linalg.norm(u - up) / np.linalg.norm(up)
            )
            # Prueft auch die Spaltenfolge der Schubspannungen (xy gegen yz).
            from strukturoptimierer.material import steifigkeit
            from strukturoptimierer.validation.tetraeder_fe import tetspannungen

            sp = tetspannungen(basis, up, steifigkeit(aufgabe.material.steifigkeit))
            werte["spannung_abweichung_je_komponente_rel"] = [
                float(np.linalg.norm(erg["spannungen"][:, k] - sp[:, k]) / np.linalg.norm(sp[:, k]))
                for k in range(6)
            ]
        werte.update(
            netz=netzdatei.name,
            loeser=f"CalculiX C3D10 ({statik})",
            info=info,
            tetraeder=int(len(elemente)),
            dof=int(3 * len(orte)),
            gesperrte_knoten=int(len(gesperrt) // 3),
            nachgiebigkeit=float(kraft @ u),
            u_max=float(np.linalg.norm(u.reshape(-1, 3), axis=1).max()),
            gleichgewicht=gleichgewicht(orte, kraft.reshape(-1, 3), erg["rf"]),
            integrationspunkte_je_element=erg["ip_je_element"],
            loeser_ausgabe=erg["loeser_zeile"],
            zeit_rand_s=t_rand,
            zeit_ccx_s=erg["zeit_ccx_s"],
            zeit_schreiben_s=erg["zeit_schreiben_s"],
            zeit_lesen_s=erg["zeit_lesen_s"],
            zeit_gesamt_s=time.perf_counter() - beginn,
            spitze_gb_python=spitzenspeicher_gb(),
        )
        print(json.dumps(werte, indent=1), flush=True)
        schreibe_ergebnis(ordner, f"{kennung}|{netzdatei.stem}", werte)


def modus_tabelle(ordner: Path) -> None:
    alle = json.loads((ordner / "ergebnisse.json").read_text(encoding="utf-8"))
    kopf = (
        f"{'Loeser':<10}{'Netz':<11}{'Tetraeder':>10}{'DOF':>10}{'c (N*mm)':>10}"
        f"{'u_max':>9}{'gegl.':>8}{'roh bew.':>9}{'roh alle':>9}{'q_min':>7}"
        f"{'Vol mm3':>10}{'Zeit s':>8}"
    )
    print(kopf)
    for schluessel, w in sorted(alle.items()):
        if schluessel == "quader":
            continue
        loeser, netz = schluessel.split("|")
        print(
            f"{loeser:<10}{netz:<11}{w['tetraeder']:>10}{w['dof']:>10}"
            f"{w['nachgiebigkeit']:>10.4f}{w['u_max']:>9.4f}{w['auslastung_geglaettet']:>8.4f}"
            f"{w['auslastung_roh_bewertbar']:>9.4f}{w['auslastung_roh_alle']:>9.4f}"
            f"{w['info']['q_min']:>7.3f}{w['info']['volumen_mm3']:>10.0f}{w['zeit_gesamt_s']:>8.0f}"
        )


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    modus, ordner = sys.argv[1], Path(sys.argv[2])
    ordner.mkdir(parents=True, exist_ok=True)
    rest = sys.argv[3:]
    if modus == "quader":
        modus_quader(ordner)
    elif modus == "netze":
        modus_netze(ordner, [float(h) for h in rest])
    elif modus == "gmsh":
        modus_gmsh(ordner, [float(h) for h in rest])
    elif modus == "programm":
        modus_programm(ordner, [Path(p) for p in rest])
    elif modus == "ccx":
        modus_ccx(ordner, [Path(p) for p in rest])
    elif modus == "ccx-iter":
        modus_ccx(ordner, [Path(p) for p in rest], iterativ=True)
    elif modus == "tabelle":
        modus_tabelle(ordner)
    else:
        print(f"Unbekannter Modus '{modus}'.\n{__doc__}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
