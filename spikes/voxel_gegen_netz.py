"""Voxel gegen echte Geometrie: das fertige Netz voxelisiert, c(h) gegen die Netzreferenz.

Frage (Merkliste Punkt 5, docs/arbeitsstand.md, "CalculiX-Referenz für den
Nachweis am Netz"): Das Voxelmodell rechnet bei 1 mm c um 2,7 bis 3,3 %
kleiner (steifer) als die konvergierte Netzreferenz (CalculiX auf fTetWild
1,25 mm, c = 9,0404 N*mm). Woher kommt der Rest -- Treppenstufen,
Schublocking der vollintegrierten Hexaeder, andere Geometrie (Dichtefeld mit
CAD gegen glatte STL) oder die Auswahl von Lager und Last?

Weg: Die **fertige Netzgeometrie** des Laufs (`ergebnis.stl`, Druckkoordinaten,
dieselbe Haut, die der Netznachweis vernetzt) wird bei einer wählbaren
Voxelkante h binär voxelisiert und mit dem Voxel-FE des Produkts gerechnet.
Bei fester Geometrie zeigt c(h), ob die Voxel-c gegen die Netzreferenz läuft
(dann ist der Rest Diskretisierung) oder eine Lücke bleibt (dann Geometrie
oder Randbedingung).

Was aus dem Produkt kommt (nichts davon nachgebaut):

* Gitter, Zonen, Lager, Kraft: `baue_aufgabe` mit `voxelgroesse_mm = h`. Nur die
  Voxelisierung wird im Prozess des Spikes ersetzt: Das **Gitter** entsteht
  auf dem Produktweg (`_voxelisiere_guenstig`, Lage und Rasterung wie im Lauf;
  dessen CAD-Voxelisierung wird dabei übersprungen), belegt wird es mit
  `voxelisiere(stl, gitter)` -- Mittelpunkttest, am Rand die Regel "mindestens
  halbes Volumen" über 27 Stützstellen, wie im Produkt. Damit leitet
  `baue_aufgabe` geschützte Zone (`Auswahl.elemente & im_koerper`), Lager
  (`Flaechenauswahl.freiheitsgrade`, Knoten materieller Elemente bis h von der
  Fläche) und Kraft (`knoten`, `knotenkraefte`) aus der **STL-Belegung** ab.
* Rechnung und Auswertung wie die entscheidende Stufe von `pruefe_festigkeit`:
  `FEOperator`, `simp_skalierung` (E_min 1e-9), Löser "automatisch",
  `elementspannungen`, `auslastung` (Stufe "mittel"), `bewerte_spitzen`
  (26-Nachbar-Glättung, Lasteinleitungszone = getroffene Elemente + 2 Lagen,
  geschützte Zone ausgenommen). Zusätzlich die Auslastung bei einer
  **mm-Zone von 4 mm** (Elementmittelpunkt höchstens 4 mm von einer Lager- oder
  Kraftfläche, `Auswahl.abstand`), weil die Lagenzone mit h wächst und nur die
  mm-Zone über h vergleichbar ist; Netzreferenz dafür 0,0493 (Zone 4 mm,
  R = 1 mm, 8 Netze, Abschnitt "Auslastung am Netz gegen Zonenweite").

Schalter:

* `--teilvolumen`: zusätzliche Zeile mit Elementsteifigkeit nach dem Anteil des
  Körpers im Voxel (`volumenanteil` des Produkts, 4x4x4 Stützstellen, für die
  Randelemente `randelemente` der Binärbelegung; innen 1, außen 0), linear
  (`simp_skalierung` mit Exponent 1). Lager und Kraft wie in der Binärzeile.
  Die Auslastung dieser Zeile ist mit der Binärmaske und den Spannungen des
  vollen Werkstoffs gerechnet und nur ein Anhaltspunkt. Linear im Anteil ist
  die obere (Voigt-)Schranke der Steifigkeit eines angeschnittenen Elements;
  dazu tragen Elemente mit Anteil > 0 außerhalb der Binärbelegung mit, auch
  in den Bohrungen neben den gesperrten Knoten. Die Zeile ist deshalb kein
  reines Maß des Treppenfehlers.
* `--lagerzone`: zusätzliche Zeile je Auswahl: Voxelknoten (alle, davon an der
  Oberfläche), Fläche der freiliegenden Elementflächen mit allen vier Knoten
  in der Auswahl; dagegen die Facettenregel des Netznachweises
  (`RAND_TOLERANZ_MM`, Mittelpunkt der Facette höchstens 0,5 mm von der
  Auswahl), **angewandt auf die Dreiecke der STL** -- die Haut, die fTetWild
  vernetzt; die Randfacetten des Tetraedernetzes selbst liegen hier nicht vor.
* `--schlank`: das Nichtnullmuster aus `spikes/feinste_voxel.py` (gleiches
  Muster, ohne die Aufbauspitze von pyMOTO), nur im Kindprozess. Bei 3 und
  2 mm geprüft: c und Auslastung bitgleich, Spitze 2,47 -> 1,23 GB bei 2 mm.
  **Für 1 mm nötig**: Der Produktpfad braucht dort rund 14 GB Aufbauspitze,
  mit rund 8 GB Grundlast liegt das über `GRENZE_SYSTEM_GB`.

Je h ein **eigener Prozess**. Der Elternprozess fragt alle 0,5 s den
Arbeitssatz des Kindes und den belegten Systemspeicher ab (ctypes,
`K32GetProcessMemoryInfo` und `GlobalMemoryStatusEx`) und beendet das Kind,
wenn der Systemspeicher über `GRENZE_SYSTEM_GB` steigt; die Reihe bricht dann
ab. h unter 1 mm lehnt der Spike ab.

Ausgabe: je Zeile ein JSON-Objekt in `<ausgabe>/voxel_gegen_netz.jsonl` (und
auf der Konsole). Erste Zeile `art = "referenz"` mit den Vergleichswerten,
dann je h `art = "binaer"`, ggf. `"teilvolumen"` und `"lagerzone"`; bei
Abbruch `art = "abbruch"`.

Aufruf (PowerShell, Interpreter `so`):
    $py = "C:\\Users\\<user>\\miniforge3\\envs\\so\\python.exe"
    $lauf = "C:\\Users\\<user>\\AppData\\Local\\Temp\\claude\\e--Projekte-strukturoptimierer\\" +
        "8bdde739-ceab-430c-aacb-6bfb1d5e01b3\\scratchpad\\lauf1mm"
    & $py -u spikes\\voxel_gegen_netz.py --lauf $lauf --ausgabe <ordner> `
        --h 3 2 1.5 1.25 1.0 [--teilvolumen] [--lagerzone] [--schlank]
"""

from __future__ import annotations

import argparse
import ctypes
import dataclasses
import hashlib
import json
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any

import numpy as np

GB = 1024.0**3
GRENZE_SYSTEM_GB = 21.0
KLEINSTE_KANTE_MM = 1.0
ABFRAGE_S = 0.5
STUETZSTELLEN_TEILVOLUMEN = 4
ZONE_MM = 4.0

# Vergleichswerte (docs/arbeitsstand.md, 02.11. und 03.11.2026).
C_NETZ = 9.0404
C_NETZ_QUELLE = "CalculiX auf fTetWild 1,25 mm (konvergiert: 9,0071 / 9,0229 / 9,0352 / 9,0404)"
AUSLASTUNG_NETZ_ZONE4 = 0.0493
AUSLASTUNG_NETZ_QUELLE = "Programm, fTetWild 2 mm, Zone 4 mm, R = 1 mm, Mittel aus 8 Netzen"
C_VOXEL_FRUEHER = {"CAD eingesetzt (1 mm)": 8.74, "Dichtefeld (1 mm)": 8.7961}


# --------------------------------------------------------------------------- #
# Speicher (ctypes, ohne psutil)
# --------------------------------------------------------------------------- #


class _Prozesszaehler(ctypes.Structure):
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


class _Systemspeicher(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


def _kernel32():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    k32.GlobalMemoryStatusEx.argtypes = [ctypes.c_void_p]
    return k32


def _prozessspeicher_gb(handle=None) -> tuple[float, float]:
    """(Arbeitssatz, Spitzenarbeitssatz) in GB; ohne Handle der eigene Prozess."""
    k32 = _kernel32()
    z = _Prozesszaehler()
    z.cb = ctypes.sizeof(z)
    h = k32.GetCurrentProcess() if handle is None else handle
    if not k32.K32GetProcessMemoryInfo(h, ctypes.byref(z), z.cb):
        return float("nan"), float("nan")
    return z.WorkingSetSize / GB, z.PeakWorkingSetSize / GB


def _system_belegt_gb() -> tuple[float, float]:
    """(belegt, gesamt) physischer Speicher in GB."""
    s = _Systemspeicher()
    s.dwLength = ctypes.sizeof(s)
    if not _kernel32().GlobalMemoryStatusEx(ctypes.byref(s)):
        raise OSError("GlobalMemoryStatusEx ist fehlgeschlagen.")
    return (s.ullTotalPhys - s.ullAvailPhys) / GB, s.ullTotalPhys / GB


def _sha256(pfad: Path) -> str:
    return hashlib.sha256(pfad.read_bytes()).hexdigest()


# --------------------------------------------------------------------------- #
# Kind: Aufbau, Rechnung, Auswertung
# --------------------------------------------------------------------------- #


def _melde(zeile: dict[str, Any]) -> None:
    print("@@" + json.dumps(zeile), flush=True)


def _lies_stl(pfad: Path):
    import trimesh

    netz = trimesh.load(str(pfad), force="mesh")
    if not isinstance(netz, trimesh.Trimesh):
        raise ValueError(f"'{pfad}' enthält kein Dreiecksnetz.")
    netz.merge_vertices()
    if not netz.is_watertight:
        raise ValueError(f"'{pfad}' ist nicht wasserdicht; innen und außen sind nicht festgelegt.")
    return netz


def _aufbau_auf_stl(konfiguration: Any, stl: Any, netzfeinheit_mm: float) -> Any:
    """`baue_aufgabe` mit der STL als Belegung des Produktgitters.

    Ersetzt werden im Modul `aufbau` nur zwei Namen, für die Dauer des
    Aufrufs: `voxelisiere` liefert für die CAD-Voxelisierung eine volle
    Platzhaltermaske (das Gitter entsteht trotzdem auf dem Produktweg, die
    teure Punktabfrage am CAD entfällt), und `_voxelisiere_guenstig` belegt das
    so entstandene Gitter mit der echten Voxelisierung der STL.
    """
    import strukturoptimierer.geometry_in.aufbau as aufbau_modul
    from strukturoptimierer.geometry_in.voxel import Voxelisierung

    echt_guenstig = aufbau_modul._voxelisiere_guenstig
    echt_voxelisiere = aufbau_modul.voxelisiere

    def platzhalter(netz, gitter, genau: bool = True):
        return Voxelisierung(
            gitter=gitter,
            im_koerper=np.ones(gitter.nel, dtype=bool),
            netzvolumen_mm3=float(netz.volume),
        )

    def guenstig(netz, system, h, referenz=None):
        gitter, _ = echt_guenstig(netz, system, h, referenz)
        unten = np.asarray(gitter.ursprung_mm)
        oben = unten + h * np.array([gitter.nelx, gitter.nely, gitter.nelz])
        if np.any(stl.bounds[0] < unten - 1e-9) or np.any(stl.bounds[1] > oben + 1e-9):
            raise ValueError(
                f"Die STL ({stl.bounds.tolist()}) ragt aus dem Produktgitter "
                f"({unten.tolist()} bis {oben.tolist()}); liegt sie in Druckkoordinaten?"
            )
        return gitter, echt_voxelisiere(stl, gitter)

    aufbau_modul.voxelisiere = platzhalter
    aufbau_modul._voxelisiere_guenstig = guenstig
    try:
        return aufbau_modul.baue_aufgabe(
            konfiguration, bettflaeche=None, netzfeinheit_mm=netzfeinheit_mm
        )
    finally:
        aufbau_modul.voxelisiere = echt_voxelisiere
        aufbau_modul._voxelisiere_guenstig = echt_guenstig


def _auswahlen(konfiguration: Any, system: Any) -> list[tuple[str, str, Any]]:
    """Lager und Kräfte als (Art, Name, Auswahl), Reihenfolge wie im Produkt."""
    from strukturoptimierer.geometry_in.aufbau import _flaechenauswahl

    liste = []
    for art, angaben in (("Lager", konfiguration.lager), ("Kraft", konfiguration.kraefte)):
        for angabe in angaben:
            liste.append(
                (art, angabe.name, _flaechenauswahl(angabe.auswahl, angabe.name, system, art))
            )
    return liste


def _ort(punkt: np.ndarray, auswahlen: list[tuple[str, str, Any]]) -> dict[str, Any]:
    abst = [float(a.abstand(punkt[None, :])[0]) for _, _, a in auswahlen]
    k = int(np.argmin(abst))
    return {
        "ort_mm": [round(float(x), 3) for x in punkt],
        "naechste_auswahl": auswahlen[k][1],
        "abstand_mm": round(abst[k], 3),
    }


def _auswertung(
    operator: Any,
    u: np.ndarray,
    werkstoff: Any,
    aufgabe: Any,
    materiell: np.ndarray,
    abstand_min: np.ndarray,
    auswahlen: list[tuple[str, str, Any]],
) -> dict[str, Any]:
    """Auslastung nach der Produktvorschrift und bei mm-Zone 4 mm."""
    from strukturoptimierer.strength.auswertung import (
        bewerte_spitzen,
        glaette_elementwerte,
        lasteinleitungszone_der_aufgabe,
    )
    from strukturoptimierer.strength.spannung import elementspannungen
    from strukturoptimierer.strength.versagen import auslastung

    gitter = aufgabe.gitter
    fest = np.asarray(aufgabe.zonen.fest, dtype=bool)
    g = auslastung(elementspannungen(operator, u), werkstoff) * materiell
    lagenzone = lasteinleitungszone_der_aufgabe(aufgabe)
    spitze = bewerte_spitzen(g, gitter, materiell, lagenzone | fest)
    glatt = glaette_elementwerte(g, gitter, materiell)
    mitten = gitter.elementmittelpunkte()
    bewertbar = materiell & ~fest & (abstand_min > ZONE_MM)
    kandidaten = np.flatnonzero(bewertbar)
    k = int(kandidaten[np.argmax(glatt[kandidaten])])
    # Wie weit reicht die Lagenzone in mm? (Abstand der Elementmitte zur Fläche)
    aus = materiell & lagenzone
    return {
        "auslastung_produkt": spitze.wert,
        "produkt": _ort(np.asarray(spitze.ort_mm), auswahlen),
        "lagenzone_bis_mm": round(float(abstand_min[aus].max()), 3) if aus.any() else None,
        "lagenzone_bewertet_ab_mm": round(
            float(abstand_min[materiell & ~lagenzone & ~fest].min()), 3
        ),
        f"auslastung_zone{ZONE_MM:g}mm": float(glatt[k]),
        f"zone{ZONE_MM:g}mm": _ort(mitten[k], auswahlen),
        "auslastung_roh_max_bewertbar": float(g[bewertbar].max()),
    }


def _freiliegende_flaechen(gitter: Any, materiell: np.ndarray) -> np.ndarray:
    """Knoten (n, 4) jeder Elementfläche zwischen Material und Leere bzw. Gitterrand."""
    nx, ny, nz = gitter.nelx, gitter.nely, gitter.nelz
    mat = materiell.reshape(nz, ny, nx)
    gepolstert = np.pad(mat, 1, constant_values=False)
    flaechen = []
    # Achse im Feld (0 = z, 1 = y, 2 = x), Seite -1/+1
    for achse in range(3):
        for seite in (-1, 1):
            nachbar = np.roll(gepolstert, -seite, axis=achse)[1:-1, 1:-1, 1:-1]
            k, j, i = np.nonzero(mat & ~nachbar)
            ecke = [k, j, i]
            ecke[achse] = ecke[achse] + (1 if seite > 0 else 0)
            a, b = (x for x in range(3) if x != achse)
            knoten = []
            for da in (0, 1):
                for db in (0, 1):
                    idx = list(ecke)
                    idx[a] = idx[a] + da
                    idx[b] = idx[b] + db
                    # Knotennummer: x am schnellsten, dann y, dann z
                    knoten.append(idx[2] + idx[1] * (nx + 1) + idx[0] * (nx + 1) * (ny + 1))
            flaechen.append(np.stack(knoten, axis=1))
    return np.concatenate(flaechen, axis=0).astype(np.int64)


def _lagerzone(
    aufgabe: Any,
    materiell: np.ndarray,
    stl: Any,
    auswahlen: list[tuple[str, str, Any]],
) -> dict[str, Any]:
    """Auswahl im Voxelmodell gegen die Facettenregel auf der STL-Haut."""
    from strukturoptimierer.validation.am_netz import RAND_TOLERANZ_MM

    gitter = aufgabe.gitter
    h = gitter.h_mm
    flaechen = _freiliegende_flaechen(gitter, materiell)
    oberflaechenknoten = np.zeros(gitter.nknoten, dtype=bool)
    oberflaechenknoten[flaechen.ravel()] = True
    mitten_stl = np.asarray(stl.triangles_center)
    flaeche_stl = np.asarray(stl.area_faces)
    koordinaten = gitter.knotenkoordinaten()
    ergebnis: dict[str, Any] = {}
    for art, name, auswahl in auswahlen:
        knoten = auswahl.knoten(gitter, materiell)  # dieselbe Funktion wie baue_aufgabe
        drin = np.zeros(gitter.nknoten, dtype=bool)
        drin[knoten] = True
        voll = drin[flaechen].all(axis=1)
        facetten = auswahl.abstand(mitten_stl) <= RAND_TOLERANZ_MM
        eintrag: dict[str, Any] = {
            "art": art,
            "voxel_knoten": int(knoten.size),
            "voxel_knoten_oberflaeche": int(np.count_nonzero(drin & oberflaechenknoten)),
            "voxel_flaechen": int(np.count_nonzero(voll)),
            "voxel_flaeche_mm2": float(np.count_nonzero(voll) * h * h),
            "voxel_band_max_mm": float(auswahl.abstand(koordinaten[knoten]).max()),
            "stl_facetten": int(np.count_nonzero(facetten)),
            "stl_eckpunkte": int(np.unique(np.asarray(stl.faces)[facetten]).size),
            "stl_flaeche_mm2": float(flaeche_stl[facetten].sum()),
            "toleranz_netz_mm": RAND_TOLERANZ_MM,
        }
        if hasattr(auswahl, "radius_mm"):
            eintrag["zylinder_nennflaeche_mm2"] = float(
                2.0 * np.pi * auswahl.radius_mm * auswahl.laenge_mm
            )
        ergebnis[name] = eintrag
    return ergebnis


def kind(args: argparse.Namespace) -> int:
    beginn = time.perf_counter()
    if args.schlank:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from feinste_voxel import schlank_einsetzen

        schlank_einsetzen()

    from strukturoptimierer.fem.operator import FEOperator, simp_skalierung
    from strukturoptimierer.geometry_in.voxel import randelemente, volumenanteil
    from strukturoptimierer.material import steifigkeit
    from strukturoptimierer.projekt import _lies
    from strukturoptimierer.strength.pruefung import ENTSCHEIDENDE_STUFE

    h = float(args.h[0])
    pfad_stl = args.lauf / "ergebnis" / "ergebnis.stl"
    original = _lies(args.lauf / "konfig.yaml")
    konfiguration = dataclasses.replace(original, voxelgroesse_mm=h)
    stl = _lies_stl(pfad_stl)
    # Die CAD-Vernetzung bestimmt nur die Lage des Gitters; sie bleibt die des Laufs.
    aufbau = _aufbau_auf_stl(konfiguration, stl, netzfeinheit_mm=original.voxelgroesse_mm / 2.0)
    aufgabe, system = aufbau.aufgabe, aufbau.system
    gitter = aufgabe.gitter
    materiell = np.asarray(aufgabe.zonen.materiell, dtype=bool)
    auswahlen = _auswahlen(konfiguration, system)
    mitten = gitter.elementmittelpunkte()
    abstand_min = np.min(np.stack([a.abstand(mitten) for _, _, a in auswahlen]), axis=0)
    kraft = aufgabe.lastfaelle[0].kraft_N
    if len(aufgabe.lastfaelle) != 1:
        raise ValueError("Der Spike erwartet genau einen Lastfall, wie im Beispiel.")
    aufbau_s = time.perf_counter() - beginn

    werkstoff = aufgabe.material.mit_streuung(ENTSCHEIDENDE_STUFE)
    t0 = time.perf_counter()
    operator = FEOperator(gitter, steifigkeit(werkstoff.steifigkeit), aufgabe.gesperrte_dofs)
    operator_s = time.perf_counter() - t0

    gemeinsam = {
        "h": h,
        "gitter": [gitter.nelx, gitter.nely, gitter.nelz],
        "ursprung_mm": list(gitter.ursprung_mm),
        "elemente_gitter": int(gitter.nel),
        "elemente_material": int(np.count_nonzero(materiell)),
        "elemente_fest": int(np.count_nonzero(aufgabe.zonen.fest)),
        "freiheitsgrade": int(gitter.ndof),
        "freiheitsgrade_gesperrt": int(aufgabe.gesperrte_dofs.size),
        "kraftknoten": int(np.count_nonzero(kraft.reshape(-1, 3).any(axis=1))),
        "kraft_summe_N": [round(float(x), 9) for x in kraft.reshape(-1, 3).sum(axis=0)],
        "volumen_stl_mm3": float(stl.volume),
        "stl_dreiecke": int(len(stl.faces)),
        "stl_sha256": _sha256(pfad_stl),
        "c_netz": C_NETZ,
        "auslastung_netz_zone4": AUSLASTUNG_NETZ_ZONE4,
    }

    # --- binär ----------------------------------------------------------- #
    t0 = time.perf_counter()
    u = operator.loese(simp_skalierung(materiell.astype(np.float64)), kraft)
    loesen_s = time.perf_counter() - t0
    c = float(kraft @ u)
    t0 = time.perf_counter()
    werte = _auswertung(operator, u, werkstoff, aufgabe, materiell, abstand_min, auswahlen)
    auswertung_s = time.perf_counter() - t0
    volumen = float(np.count_nonzero(materiell) * gitter.elementvolumen_mm3)
    _melde(
        {
            "art": "binaer",
            **gemeinsam,
            "volumen_voxel_mm3": volumen,
            "volumenabweichung": volumen / float(stl.volume) - 1.0,
            "c": c,
            "c_gegen_netz": c / C_NETZ - 1.0,
            **werte,
            "zeiten_s": {
                "aufbau_mit_voxelisierung": round(aufbau_s, 2),
                "operator": round(operator_s, 2),
                "loesen": round(loesen_s, 2),
                "auswertung": round(auswertung_s, 2),
                "gesamt": round(time.perf_counter() - beginn, 2),
            },
            "spitze_arbeitssatz_gb": round(_prozessspeicher_gb()[1], 3),
        }
    )

    # --- Teilvolumen ------------------------------------------------------ #
    if args.teilvolumen:
        t0 = time.perf_counter()
        rand = randelemente(materiell, gitter)
        anteil = materiell.astype(np.float64)
        teil = volumenanteil(stl, gitter, stuetzstellen=STUETZSTELLEN_TEILVOLUMEN, nur=rand)
        anteil[rand] = teil[rand]
        anteil_s = time.perf_counter() - t0
        t0 = time.perf_counter()
        u_t = operator.loese(simp_skalierung(anteil, strafexponent=1.0), kraft)
        loesen_t = time.perf_counter() - t0
        c_t = float(kraft @ u_t)
        werte_t = _auswertung(operator, u_t, werkstoff, aufgabe, materiell, abstand_min, auswahlen)
        volumen_t = float(anteil.sum() * gitter.elementvolumen_mm3)
        _melde(
            {
                "art": "teilvolumen",
                **gemeinsam,
                "stuetzstellen_je_achse": STUETZSTELLEN_TEILVOLUMEN,
                "randelemente": int(np.count_nonzero(rand)),
                "elemente_teilweise": int(np.count_nonzero((anteil > 0.0) & (anteil < 1.0))),
                "elemente_anteil_ausserhalb_binaer": int(
                    np.count_nonzero((anteil > 0) & ~materiell)
                ),
                "volumen_voxel_mm3": volumen_t,
                "volumenabweichung": volumen_t / float(stl.volume) - 1.0,
                "c": c_t,
                "c_gegen_netz": c_t / C_NETZ - 1.0,
                "c_gegen_binaer": c_t / c - 1.0,
                **werte_t,
                "hinweis_auslastung": "Binaermaske, Spannung des vollen Werkstoffs; Anhaltspunkt",
                "zeiten_s": {"anteil": round(anteil_s, 2), "loesen": round(loesen_t, 2)},
                "spitze_arbeitssatz_gb": round(_prozessspeicher_gb()[1], 3),
            }
        )

    # --- Lagerzone -------------------------------------------------------- #
    if args.lagerzone:
        _melde(
            {
                "art": "lagerzone",
                "h": h,
                "auswahlen": _lagerzone(aufgabe, materiell, stl, auswahlen),
            }
        )
    return 0


# --------------------------------------------------------------------------- #
# Eltern: ein Prozess je h, Speicherwache
# --------------------------------------------------------------------------- #


def _kind_starten(args: argparse.Namespace, h: float, log: Path) -> dict[str, Any]:
    befehl = [
        sys.executable,
        "-u",
        str(Path(__file__).resolve()),
        "--kind",
        "--lauf",
        str(args.lauf),
        "--ausgabe",
        str(args.ausgabe),
        "--h",
        repr(h),
        *(["--teilvolumen"] if args.teilvolumen else []),
        *(["--lagerzone"] if args.lagerzone else []),
        *(["--schlank"] if args.schlank else []),
    ]
    k32 = _kernel32()
    beginn = time.perf_counter()
    max_wset = max_system = 0.0
    abbruch = None
    with log.open("w", encoding="utf-8") as datei:
        prozess = subprocess.Popen(befehl, stdout=datei, stderr=subprocess.STDOUT)
        # PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ
        handle = k32.OpenProcess(0x1000 | 0x0010, False, prozess.pid)
        try:
            while prozess.poll() is None:
                wset = _prozessspeicher_gb(handle)[0] if handle else float("nan")
                system = _system_belegt_gb()[0]
                max_wset = max(max_wset, wset)
                max_system = max(max_system, system)
                if system > GRENZE_SYSTEM_GB:
                    abbruch = (
                        f"Systemspeicher belegt {system:.2f} GB > {GRENZE_SYSTEM_GB} GB "
                        f"(Kind {wset:.2f} GB); Kind beendet."
                    )
                    prozess.kill()
                    break
                time.sleep(ABFRAGE_S)
            rueckgabe = prozess.wait()
            spitze_kind = _prozessspeicher_gb(handle)[1] if handle else float("nan")
        finally:
            if handle:
                k32.CloseHandle(handle)
    zeilen = [
        json.loads(z[2:])
        for z in log.read_text(encoding="utf-8", errors="replace").splitlines()
        if z.startswith("@@")
    ]
    return {
        "zeilen": zeilen,
        "rueckgabe": rueckgabe,
        "abbruch": abbruch,
        "wand_s": time.perf_counter() - beginn,
        "max_arbeitssatz_kind_gb": max_wset,
        "spitze_arbeitssatz_kind_gb": spitze_kind,
        "max_system_gb": max_system,
    }


def eltern(args: argparse.Namespace) -> int:
    for h in args.h:
        if not h >= KLEINSTE_KANTE_MM:
            raise SystemExit(
                f"Die Voxelkante {h} mm liegt unter {KLEINSTE_KANTE_MM} mm. Das lehnt der Spike "
                "ab (Speicher: schon 1 mm braucht im Produktpfad rund 14 GB)."
            )
    pfad_stl = args.lauf / "ergebnis" / "ergebnis.stl"
    for pfad in (args.lauf / "konfig.yaml", pfad_stl):
        if not pfad.is_file():
            raise SystemExit(f"Die Datei '{pfad}' gibt es nicht.")
    args.ausgabe.mkdir(parents=True, exist_ok=True)
    ziel = args.ausgabe / "voxel_gegen_netz.jsonl"

    def schreibe(zeile: dict[str, Any]) -> None:
        with ziel.open("a", encoding="utf-8") as f:
            f.write(json.dumps(zeile) + "\n")
        print(json.dumps(zeile), flush=True)

    belegt, gesamt = _system_belegt_gb()
    schreibe(
        {
            "art": "referenz",
            "lauf": str(args.lauf),
            "stl_sha256": _sha256(pfad_stl),
            "c_netz": C_NETZ,
            "c_netz_quelle": C_NETZ_QUELLE,
            "auslastung_netz_zone4": AUSLASTUNG_NETZ_ZONE4,
            "auslastung_netz_quelle": AUSLASTUNG_NETZ_QUELLE,
            "c_voxel_frueher": C_VOXEL_FRUEHER,
            "system_belegt_gb": round(belegt, 2),
            "system_gesamt_gb": round(gesamt, 2),
            "grenze_system_gb": GRENZE_SYSTEM_GB,
            "h_liste": args.h,
            "teilvolumen": args.teilvolumen,
            "lagerzone": args.lagerzone,
            "schlank": args.schlank,
        }
    )
    for h in args.h:
        print(f"h = {h} mm: Kindprozess startet (System belegt {_system_belegt_gb()[0]:.1f} GB)")
        lauf = _kind_starten(args, h, args.ausgabe / f"kind_h{h:g}.log")
        prozess = {
            "wand_s": round(lauf["wand_s"], 2),
            "spitze_arbeitssatz_kind_gb": round(lauf["spitze_arbeitssatz_kind_gb"], 3),
            "max_arbeitssatz_kind_gb_abgefragt": round(lauf["max_arbeitssatz_kind_gb"], 3),
            "max_system_gb": round(lauf["max_system_gb"], 2),
        }
        for zeile in lauf["zeilen"]:
            schreibe({**zeile, "prozess": prozess})
        if lauf["abbruch"] or lauf["rueckgabe"] != 0 or not lauf["zeilen"]:
            schreibe(
                {
                    "art": "abbruch",
                    "h": h,
                    "grund": lauf["abbruch"]
                    or f"Kind endete mit {lauf['rueckgabe']}; siehe kind_h{h:g}.log",
                    "prozess": prozess,
                }
            )
            return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lauf", type=Path, required=True, help="Laufordner mit konfig.yaml")
    parser.add_argument("--ausgabe", type=Path, required=True, help="Ordner fuer JSONL und Logs")
    parser.add_argument("--h", type=float, nargs="+", required=True, help="Voxelkanten in mm")
    parser.add_argument("--teilvolumen", action="store_true")
    parser.add_argument("--lagerzone", action="store_true")
    parser.add_argument("--schlank", action="store_true")
    parser.add_argument("--kind", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    args.lauf = args.lauf.resolve()
    args.ausgabe = args.ausgabe.resolve()
    if args.kind:
        return kind(args)
    return eltern(args)


if __name__ == "__main__":
    raise SystemExit(main())
