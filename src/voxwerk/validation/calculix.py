# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Adapter fuer CalculiX.

Konzept, "Externe Bausteine hinter Adaptern": "CalculiX (Eingabedatei
schreiben, Ergebnisdatei lesen) ... Jeder Adapter bekommt einen Test mit einer
Beispieldatei. Ohne diese Bausteine laeuft der Kern weiter."

Der letzte Satz ist hier woertlich zu nehmen: Seit der Entscheidung zu OP-7
laeuft der Nachweis ueber scikit-fem, und CalculiX ist die zusaetzliche,
vollstaendig unabhaengige Gegenprobe. Smart App Control blockiert es auf
diesem Rechner zeitweise -- deshalb prueft `ccx_benutzbar`, ob es wirklich
antwortet, und nicht nur, ob die Datei da ist.

Konventionen, die hier wichtig sind:

- Aufruf **mit Argumentliste und ohne Shell**, Arbeitsverzeichnis auf den
  Ordner der Eingabedatei. Nur so gehen Pfade mit Leerzeichen und Umlauten.
- `PATH` wird um die Bibliotheksordner der Umgebung ergaenzt. Ohne das bricht
  `ccx.exe` mit dem Rueckgabewert 3221225781 ab und schreibt keine Ausgabe.
- Material ueber `*ELASTIC, TYPE=ENGINEERING CONSTANTS`. `TYPE=ORTHO` erwartet
  Steifigkeitsterme; eine Verwechslung wirft keinen Fehler und liefert falsche
  Ergebnisse (Konzept).
"""

from __future__ import annotations

import functools
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from voxwerk.core.problem import Gitter
from voxwerk.material import OrthotropeKennwerte, engineering_constants

# Unsere lokale Knotenreihenfolge ist x am schnellsten, dann y, dann z.
# CalculiX erwartet bei C3D8 die untere Flaeche gegen den Uhrzeigersinn,
# danach die obere in derselben Reihenfolge.
C3D8_REIHENFOLGE = (0, 1, 3, 2, 4, 5, 7, 6)


def finde_ccx() -> Path | None:
    """Sucht ccx im Suchpfad und in der Umgebung des laufenden Python.

    `sys.prefix` ist wichtig: Es stimmt auch dann, wenn die Umgebung nicht
    aktiviert wurde, sondern ihre python.exe unmittelbar aufgerufen wird --
    `CONDA_PREFIX` ist dann gar nicht gesetzt.
    """
    gefunden = shutil.which("ccx")
    if gefunden is not None:
        return Path(gefunden)

    wurzeln = [Path(sys.prefix)]
    aus_umgebung = os.environ.get("CONDA_PREFIX")
    if aus_umgebung is not None and Path(aus_umgebung) not in wurzeln:
        wurzeln.append(Path(aus_umgebung))

    for wurzel in wurzeln:
        for ordner in (wurzel / "Library" / "bin", wurzel / "bin", wurzel / "Scripts", wurzel):
            for endung in (".exe", ""):
                kandidat = ordner / f"ccx{endung}"
                if kandidat.is_file():
                    return kandidat
    return None


def umgebung_mit_bibliothekspfad(programm: Path) -> dict[str, str]:
    """Umgebungsvariablen, mit denen ein conda-Programm seine DLLs findet."""
    umgebung = os.environ.copy()
    ordner = [programm.parent]
    wurzel = Path(sys.prefix)
    for zusatz in (
        wurzel / "Library" / "bin",
        wurzel / "Library" / "mingw-w64" / "bin",
        wurzel / "Library" / "usr" / "bin",
        wurzel / "bin",
        wurzel,
    ):
        if zusatz.is_dir() and zusatz not in ordner:
            ordner.append(zusatz)
    vorher = umgebung.get("PATH", "")
    umgebung["PATH"] = os.pathsep.join([str(o) for o in ordner] + ([vorher] if vorher else []))
    return umgebung


@functools.lru_cache(maxsize=1)
def ccx_benutzbar() -> str | None:
    """Prueft, ob CalculiX wirklich antwortet. Gibt den Grund zurueck, wenn nicht.

    Vorhanden ist nicht dasselbe wie benutzbar. Am 03.10.2026 blockierte Smart
    App Control eine Bibliothek, die ccx laedt; das Programm lag an seinem
    Platz, brach aber ohne jede Ausgabe ab. Zwei Stunden spaeter lief es
    wieder. Wer CalculiX benutzt, muss das abfangen.

    Returns:
        None, wenn ccx laeuft; sonst eine kurze Begruendung.
    """
    pfad = finde_ccx()
    if pfad is None:
        return "CalculiX (ccx) wurde nicht gefunden"
    try:
        lauf = subprocess.run(  # noqa: S603 - fester Pfad, Argumentliste, keine Shell
            [str(pfad), "-v"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            env=umgebung_mit_bibliothekspfad(pfad),
        )
    except Exception as fehler:  # noqa: BLE001
        return f"CalculiX ließ sich nicht aufrufen: {type(fehler).__name__}: {fehler}"
    if not (lauf.stdout + lauf.stderr).strip():
        return (
            f"CalculiX antwortet nicht (Rückgabewert {lauf.returncode}). Auf diesem Rechner "
            "ist das das Muster einer Blockade durch Smart App Control; siehe "
            "docs/umgebung.md"
        )
    return None


@dataclass(frozen=True)
class CcxLauf:
    """Ergebnis eines CalculiX-Laufs."""

    rueckgabe: int
    ausgabe: str
    dat: Path

    @property
    def erfolgreich(self) -> bool:
        """Wahr, wenn ccx durchlief und eine Ergebnisdatei schrieb."""
        return self.rueckgabe == 0 and self.dat.is_file()


def rufe_ccx(eingabedatei: Path, zeitgrenze_s: float = 600.0) -> CcxLauf:
    """Ruft CalculiX fuer eine .inp-Datei auf.

    Raises:
        FileNotFoundError: wenn ccx nicht gefunden wird.
    """
    ccx = finde_ccx()
    if ccx is None:
        raise FileNotFoundError(
            "CalculiX (ccx) wurde nicht gefunden. Der Nachweis läuft über scikit-fem; "
            "CalculiX ist die zusätzliche Gegenprobe. Einrichtung prüfen: "
            "powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1"
        )
    arbeitsordner = eingabedatei.parent
    auftrag = eingabedatei.stem
    lauf = subprocess.run(  # noqa: S603 - fester Pfad, Argumentliste, keine Shell
        [str(ccx), "-i", auftrag],
        cwd=str(arbeitsordner),
        env=umgebung_mit_bibliothekspfad(ccx),
        capture_output=True,
        text=True,
        timeout=zeitgrenze_s,
        check=False,
    )
    return CcxLauf(
        rueckgabe=lauf.returncode,
        ausgabe=(lauf.stdout + lauf.stderr),
        dat=arbeitsordner / f"{auftrag}.dat",
    )


def lies_dat_block(dat: Path, stichwort: str, letzter: bool = False) -> list[list[float]]:
    """Liest einen Ergebnisblock aus einer .dat-Datei.

    Bei gesetzter `*ORIENTATION` haengt CalculiX an jede Spannungs- und
    Dehnungszeile den Namen des Koordinatensystems an. Solche Nicht-Zahlen
    werden uebergangen, nicht als Blockende gewertet.

    `letzter`: den letzten Block dieses Stichworts statt des ersten. Nichtlinear (NLGEOM, Kontakt)
    schreibt CalculiX jedes Inkrement; das Ergebnis ist das letzte.
    """
    if not dat.is_file():
        raise FileNotFoundError(f"CalculiX hat keine Ergebnisdatei geschrieben: {dat}")

    zeilen = dat.read_text(encoding="utf-8", errors="replace").splitlines()
    if letzter:
        koepfe = [i for i, z in enumerate(zeilen) if stichwort in z and "(" in z]
        if koepfe:
            zeilen = zeilen[koepfe[-1] :]
    werte: list[list[float]] = []
    im_block = False
    for zeile in zeilen:
        nackt = zeile.strip()
        if stichwort in zeile and "(" in zeile:
            im_block = True
            continue
        if not im_block:
            continue
        if not nackt:
            if werte:
                break
            continue
        zahlen: list[float] = []
        for teil in nackt.split():
            try:
                zahlen.append(float(teil))
            except ValueError:
                continue
        if not zahlen:
            break
        werte.append(zahlen)
    if not werte:
        raise ValueError(f"In {dat.name} wurde kein Block zu '{stichwort}' gefunden.")
    return werte


# --------------------------------------------------------------------------- #
# Allgemeines Modell (Eichsatz, 14.12.2026)
# --------------------------------------------------------------------------- #

# CalculiX gibt Spannungen als xx, yy, zz, xy, xz, yz aus; unsere Voigt-Reihenfolge ist
# xx, yy, zz, yz, xz, xy.
CCX_NACH_VOIGT = (0, 1, 2, 5, 4, 3)

# C3D10: Ecken 1-4, dann die Kantenmitten 1-2, 2-3, 1-3, 1-4, 2-4, 3-4 (CalculiX-Handbuch).
KANTEN_C3D10 = ((0, 1), (1, 2), (0, 2), (0, 3), (1, 3), (2, 3))

# Seiten des C3D10 nach der Ecke, die nicht dazugehört (Handbuch: Seite 1 = 1-2-3,
# 2 = 1-4-2, 3 = 2-4-3, 4 = 3-4-1).
SEITE_OHNE_ECKE_C3D10 = {3: 1, 2: 2, 0: 3, 1: 4}

SPALT_STEIFIGKEIT_N_MM = 1e7
"""Strafsteifigkeit der GAPUNI-Elemente (einseitiger Kontakt). Gemessen an der Platte des
Eichsatzes (Voxel 1 mm, Knotensteifigkeit um E h ~ 3e3 N/mm, 14.12.2026): Mit 1e9 bricht CalculiX
bei voller Last ab ("too many cutbacks"); mit 1e7 und 1e6 trifft es dieselbe Kontaktmenge wie
`fem/kontakt.py` (133 von 336 Knoten). Eine auf ein Tausendstel verkleinerte Last taugt **nicht**:
Dann legt CalculiX 170 Knoten an, seine Kontakttoleranzen sind offenbar absolut."""

_ZAHL = "{:.10e}"
"""Zahlenformat in der Eingabedatei: CalculiX liest Felder nur bis etwa 20 Zeichen (bei längeren
bricht `*EQUATION` mit "ERROR reading" ab, 14.12.2026)."""


@dataclass(frozen=True)
class CcxLast:
    """Ein Lastfall für CalculiX. Druck, Schwerkraft und Fliehkraft baut CalculiX selbst auf.

    Das ist der Sinn der Gegenprobe: Wo CalculiX die Last aus der Beschreibung (Fläche und Druck,
    Beschleunigung, Drehachse) selbst bildet, prüft es auch unsere Lastverteilung, nicht nur den
    Löser.
    """

    knotenkraft: np.ndarray | None = None
    """Knotenkräfte in N, Form (Knotenzahl des Modells, 3), oder None."""
    druck: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
    """(Elemente 0-basiert, Seiten nach CalculiX 1-basiert, Druck in MPa); positiv drückt ins
    Teil."""
    beschleunigung_mm_s2: np.ndarray | None = None
    """Schwerkraft als Beschleunigungsvektor in mm/s^2."""
    drehung: tuple[float, np.ndarray, np.ndarray] | None = None
    """Fliehkraft: (Winkelgeschwindigkeit in rad/s, Punkt der Achse in mm, Achsrichtung)."""


@dataclass(frozen=True)
class CcxModell:
    """Ein lineares Festkörpermodell aus C3D8 oder C3D10 für CalculiX.

    Knoten- und Elementnummern sind 0-basiert wie bei uns; geschrieben wird +1. Geschrieben werden
    nur Knoten, die ein Element benutzt; Sperren an anderen Knoten entfallen (dort ist kein
    Material), Lasten dort müssen null sein.
    """

    knoten: np.ndarray
    """Form (n, 3), mm."""
    elemente: np.ndarray
    """Form (m, 8) für C3D8 oder (m, 10) für C3D10, in der Knotenreihenfolge von CalculiX."""
    kennwerte: OrthotropeKennwerte
    dichte_t_mm3: float | None = None
    """Nur für Schwer- und Fliehkraft gebraucht."""
    werkstoffachsen: np.ndarray | None = None
    """(3, 3): Zeile i ist die Werkstoffachse i+1 im Modell (3 = Druckrichtung). None: die
    Modellachsen selbst."""
    bindungen: tuple[np.ndarray, np.ndarray] | None = None
    """(Knoten (k,), Richtungen (k, 3)): je Zeile die Bedingung richtung . u = 0 an dem Knoten.
    Achsparallel wird es `*BOUNDARY`, sonst `*EQUATION`."""
    federn: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
    """(Knoten, Achse 0..2, Steifigkeit N/mm): eine Feder gegen die Einspannung (SPRING1)."""
    spalte: tuple[np.ndarray, np.ndarray] | None = None
    """(Knoten, Richtung (k, 3)): einseitiger Kontakt ohne Spiel gegen einen festen Knoten am
    selben Ort (GAPUNI); erlaubt ist richtung . u >= 0. Macht die Rechnung nichtlinear."""
    spalt_steifigkeit_N_mm: float = SPALT_STEIFIGKEIT_N_MM
    """Strafsteifigkeit der Spalte."""

    @property
    def elementtyp(self) -> str:
        """C3D8 oder C3D10, aus der Zahl der Knoten je Element."""
        typen = {8: "C3D8", 10: "C3D10"}
        if self.elemente.ndim != 2 or self.elemente.shape[1] not in typen:
            raise ValueError(
                f"Elemente der Form {self.elemente.shape}: erwartet sind 8 (C3D8) oder 10 (C3D10) "
                "Knoten je Element."
            )
        return typen[self.elemente.shape[1]]


@dataclass(frozen=True)
class CcxErgebnis:
    """Ergebnis eines Lastfalls, in der Knotennummerierung des Modells."""

    verschiebung: np.ndarray
    """Form (n, 3); null an Knoten, die nicht geschrieben wurden."""
    reaktion: np.ndarray
    """Form (n, 3): die Knotenkräfte, die CalculiX als RF ausgibt."""
    spannung: np.ndarray
    """Form (m, 6), Voigt-Reihenfolge des Projekts: Mittel über die Integrationspunkte."""
    zeit_s: float


def _bindungszeilen(
    bindungen: tuple[np.ndarray, np.ndarray] | None, benutzt: np.ndarray
) -> tuple[list[str], list[str]]:
    """`*BOUNDARY`- und `*EQUATION`-Zeilen aus den Bindungen.

    Je Knoten werden die Richtungen auf reduzierte Stufenform gebracht: Jede Zeile hat dann einen
    eigenen Leit-Freiheitsgrad, der in keiner anderen Zeile vorkommt. CalculiX verlangt genau das
    (der erste Term einer Gleichung ist abhängig und darf nirgends sonst abhängig oder gesperrt
    sein). Eine Zeile mit nur einem Eintrag wird `*BOUNDARY`.
    """
    if bindungen is None or len(bindungen[0]) == 0:
        return [], []
    knoten = np.asarray(bindungen[0], dtype=np.int64)
    richtungen = np.asarray(bindungen[1], dtype=np.float64)
    if richtungen.shape != (knoten.size, 3):
        raise ValueError(
            f"Bindungen: {knoten.size} Knoten, aber Richtungen der Form {richtungen.shape}."
        )
    rand: list[str] = []
    gleichung: list[str] = []
    for n in np.unique(knoten):
        if not benutzt[n]:
            continue
        a = richtungen[knoten == n].copy()
        zeilen_rang = 0
        leit: list[int] = []
        for spalte in range(3):
            if zeilen_rang == a.shape[0]:
                break
            p = zeilen_rang + int(np.argmax(np.abs(a[zeilen_rang:, spalte])))
            if abs(a[p, spalte]) < 1e-10:
                continue
            a[[zeilen_rang, p]] = a[[p, zeilen_rang]]
            a[zeilen_rang] /= a[zeilen_rang, spalte]
            for i in range(a.shape[0]):
                if i != zeilen_rang:
                    a[i] -= a[i, spalte] * a[zeilen_rang]
            leit.append(spalte)
            zeilen_rang += 1
        if zeilen_rang < a.shape[0]:
            raise ValueError(
                f"Die Bindungen am Knoten {n} sind linear abhängig ({a.shape[0]} Richtungen, "
                f"Rang {zeilen_rang}); fasse sie vorher zusammen."
            )
        for zeile, spalte in zip(a, leit, strict=True):
            zeile[np.abs(zeile) < 1e-12] = 0.0
            terme = [spalte] + [r for r in range(3) if r != spalte and zeile[r] != 0.0]
            if len(terme) == 1:
                rand.append(f"{n + 1}, {spalte + 1}, {spalte + 1}, 0.0")
            else:
                gleichung.append(str(len(terme)))
                gleichung.append(
                    ", ".join(f"{n + 1}, {r + 1}, {_ZAHL.format(zeile[r])}" for r in terme)
                )
    return rand, gleichung


def schreibe_modell(
    ziel: Path,
    modell: CcxModell,
    last: CcxLast,
    ueberschrift: str = "Voxwerk: Gegenprobe",
    spannungen: bool = True,
) -> None:
    """Schreibt Modell und **einen** Lastfall als CalculiX-Eingabedatei.

    Ein Lastfall je Datei: In einer nichtlinearen Rechnung (Kontakt) begänne ein zweiter Schritt
    beim Zustand des ersten.
    """
    typ = modell.elementtyp
    knoten = np.asarray(modell.knoten, dtype=np.float64)
    elemente = np.asarray(modell.elemente, dtype=np.int64)
    n = knoten.shape[0]
    benutzt = np.zeros(n, dtype=bool)
    benutzt[elemente.ravel()] = True

    zeilen = ["*HEADING", ueberschrift, "*NODE"]
    zeilen += [
        f"{k + 1}, {_ZAHL.format(x)}, {_ZAHL.format(y)}, {_ZAHL.format(z)}"
        for k, (x, y, z) in zip(np.flatnonzero(benutzt), knoten[benutzt], strict=True)
    ]
    spalt_knoten = np.empty(0, dtype=np.int64)
    if modell.spalte is not None and len(modell.spalte[0]):
        spalt_knoten = np.asarray(modell.spalte[0], dtype=np.int64)
        if not benutzt[spalt_knoten].all():
            raise ValueError("Ein Kontaktknoten gehört zu keinem Element.")
        # Die festen Gegenknoten liegen am selben Ort, nummeriert hinter dem Modell.
        zeilen += [
            f"{n + i + 1}, {_ZAHL.format(x)}, {_ZAHL.format(y)}, {_ZAHL.format(z)}"
            for i, (x, y, z) in enumerate(knoten[spalt_knoten])
        ]
    zeilen.append(f"*ELEMENT, TYPE={typ}, ELSET=EALL")
    zeilen += [f"{e + 1}, " + ", ".join(str(k + 1) for k in el) for e, el in enumerate(elemente)]

    e1, e2, e3, nu12, nu13, nu23, g12, g13, g23 = engineering_constants(modell.kennwerte)
    zeilen += [
        "*MATERIAL, NAME=WERKSTOFF",
        "*ELASTIC, TYPE=ENGINEERING CONSTANTS",
        # Acht Werte in der ersten Zeile, G23 allein in der zweiten.
        ", ".join(_ZAHL.format(w) for w in (e1, e2, e3, nu12, nu13, nu23, g12, g13)),
        _ZAHL.format(g23),
    ]
    if modell.dichte_t_mm3 is not None:
        zeilen += ["*DENSITY", _ZAHL.format(modell.dichte_t_mm3)]
    abschnitt = "*SOLID SECTION, ELSET=EALL, MATERIAL=WERKSTOFF"
    if modell.werkstoffachsen is not None:
        achsen = np.asarray(modell.werkstoffachsen, dtype=np.float64)
        if not np.allclose(achsen @ achsen.T, np.eye(3), atol=1e-10):
            raise ValueError("Die Werkstoffachsen müssen orthonormal sein.")
        zeilen += [
            "*ORIENTATION, NAME=WERKSTOFFACHSEN, SYSTEM=RECTANGULAR",
            ", ".join(_ZAHL.format(w) for w in (*achsen[0], *achsen[1])),
        ]
        abschnitt += ", ORIENTATION=WERKSTOFFACHSEN"
    zeilen.append(abschnitt)

    erstes = elemente.shape[0] + 1
    if modell.federn is not None and len(modell.federn[0]):
        fk, fa, fs = (np.asarray(x) for x in modell.federn)
        for i, (k, a, s) in enumerate(zip(fk, fa, fs, strict=True)):
            if not benutzt[int(k)]:
                raise ValueError(f"Die Feder am Knoten {int(k)} hängt an keinem Element.")
            zeilen += [
                f"*ELEMENT, TYPE=SPRING1, ELSET=F{i}",
                f"{erstes + i}, {int(k) + 1}",
                f"*SPRING, ELSET=F{i}",
                f"{int(a) + 1}",
                _ZAHL.format(float(s)),
            ]
        erstes += len(fk)
    spalt_richtung = (
        np.asarray(modell.spalte[1], dtype=np.float64)
        if modell.spalte is not None and spalt_knoten.size
        else np.empty((0, 3))
    )
    for i, (k, d) in enumerate(zip(spalt_knoten, spalt_richtung, strict=True)):
        zeilen += [
            f"*ELEMENT, TYPE=GAPUNI, ELSET=G{i}",
            f"{erstes + i}, {n + i + 1}, {int(k) + 1}",
            f"*GAP, ELSET=G{i}",
            f"0.0, {_ZAHL.format(d[0])}, {_ZAHL.format(d[1])}, {_ZAHL.format(d[2])}, , "
            f"{_ZAHL.format(modell.spalt_steifigkeit_N_mm)}",
        ]

    rand, gleichung = _bindungszeilen(modell.bindungen, benutzt)
    if gleichung:
        zeilen += ["*EQUATION", *gleichung]
    zeilen += ["*NSET, NSET=NALL"]
    # Die festen Gegenknoten der Spalte gehören dazu: Bei ihnen steht die Kontaktkraft (RF).
    alle = np.concatenate([np.flatnonzero(benutzt), n + np.arange(spalt_knoten.size)])
    zeilen += [", ".join(str(k + 1) for k in alle[i : i + 16]) for i in range(0, alle.size, 16)]

    nichtlinear = spalt_knoten.size > 0
    if nichtlinear:
        # GAPUNI wirkt nur nichtlinear; linear rechnet CalculiX den Spalt als geschlossen.
        zeilen += ["*STEP, NLGEOM, INC=1000", "*STATIC", "0.05, 1.0, 1e-6, 0.1"]
    else:
        zeilen += ["*STEP", "*STATIC"]
    if rand or spalt_knoten.size:
        zeilen.append("*BOUNDARY")
        zeilen += rand
        zeilen += [f"{n + i + 1}, 1, 3, 0.0" for i in range(spalt_knoten.size)]

    if last.knotenkraft is not None:
        kraft = np.asarray(last.knotenkraft, dtype=np.float64).reshape(n, 3)
        if np.any(kraft[~benutzt]):
            raise ValueError("Eine Knotenkraft greift an einem Knoten ohne Element an.")
        belegt = np.argwhere(kraft != 0.0)
        if belegt.size:
            zeilen.append("*CLOAD")
            zeilen += [f"{k + 1}, {r + 1}, {_ZAHL.format(kraft[k, r])}" for k, r in belegt]
    verteilt: list[str] = []
    if last.druck is not None:
        el, seite, p = (np.asarray(x) for x in last.druck)
        verteilt += [
            f"{int(e) + 1}, P{int(s)}, {_ZAHL.format(float(w))}"
            for e, s, w in zip(el, seite, p, strict=True)
        ]
    if last.beschleunigung_mm_s2 is not None:
        g = np.asarray(last.beschleunigung_mm_s2, dtype=np.float64)
        betrag = float(np.linalg.norm(g))
        r = g / betrag
        verteilt.append(
            f"EALL, GRAV, {_ZAHL.format(betrag)}, " + ", ".join(_ZAHL.format(w) for w in r)
        )
    if last.drehung is not None:
        omega, punkt, achse = last.drehung
        a = np.asarray(achse, dtype=np.float64)
        a = a / np.linalg.norm(a)
        verteilt.append(
            f"EALL, CENTRIF, {_ZAHL.format(float(omega) ** 2)}, "
            + ", ".join(_ZAHL.format(w) for w in (*np.asarray(punkt, dtype=np.float64), *a))
        )
    if verteilt:
        if (last.beschleunigung_mm_s2 is not None or last.drehung is not None) and (
            modell.dichte_t_mm3 is None
        ):
            raise ValueError("Schwer- und Fliehkraft brauchen die Dichte des Modells.")
        zeilen += ["*DLOAD", *verteilt]

    zeilen += ["*NODE PRINT, NSET=NALL", "U, RF"]
    if spannungen:
        zeilen += ["*EL PRINT, ELSET=EALL", "S"]
    zeilen += ["*END STEP", ""]
    ziel.write_text("\n".join(zeilen), encoding="utf-8")


def rechne_modell(
    modell: CcxModell,
    lasten: list[CcxLast],
    ordner: Path | None = None,
    spannungen: bool = True,
    zeitgrenze_s: float = 3600.0,
) -> list[CcxErgebnis]:
    """Rechnet jeden Lastfall in einem eigenen CalculiX-Lauf.

    Raises:
        RuntimeError: wenn CalculiX nicht benutzbar ist oder abbricht.
    """
    import time  # noqa: PLC0415

    grund = ccx_benutzbar()
    if grund is not None:
        raise RuntimeError(f"CalculiX ist nicht benutzbar: {grund}")
    eigener_ordner = ordner is None
    basis = Path(tempfile.mkdtemp(prefix="ccx_")) if ordner is None else Path(ordner)
    n = modell.knoten.shape[0]
    m = modell.elemente.shape[0]
    ergebnisse: list[CcxErgebnis] = []
    try:
        for nummer, last in enumerate(lasten, start=1):
            inp = basis / f"lastfall_{nummer}.inp"
            schreibe_modell(inp, modell, last, spannungen=spannungen)
            beginn = time.perf_counter()
            lauf = rufe_ccx(inp, zeitgrenze_s=zeitgrenze_s)
            dauer = time.perf_counter() - beginn
            if not lauf.erfolgreich:
                letzte = "\n".join(lauf.ausgabe.strip().splitlines()[-12:])
                raise RuntimeError(
                    f"CalculiX brach in Lastfall {nummer} ab (Rückgabe {lauf.rueckgabe}).\n"
                    f"Letzte Ausgabe:\n{letzte}"
                )
            u = np.zeros((n, 3))
            for zeile in lies_dat_block(lauf.dat, "displacements", letzter=True):
                k = int(zeile[0]) - 1
                if k < n:
                    u[k] = zeile[1:4]
            rf = np.zeros((n, 3))
            spalt = None if modell.spalte is None else np.asarray(modell.spalte[0])
            for zeile in lies_dat_block(lauf.dat, "forces", letzter=True):
                k = int(zeile[0]) - 1
                if k < n:
                    rf[k] += zeile[1:4]
                elif spalt is not None:
                    # Die Kraft im Spalt hält der feste Gegenknoten; sie gehört zum Wandknoten.
                    rf[spalt[k - n]] += zeile[1:4]
            s = np.zeros((m, 6))
            if spannungen:
                summe = np.zeros((m, 6))
                zahl = np.zeros(m)
                for zeile in lies_dat_block(lauf.dat, "stresses", letzter=True):
                    e = int(zeile[0]) - 1
                    summe[e] += np.asarray(zeile[2:8])[list(CCX_NACH_VOIGT)]
                    zahl[e] += 1
                s = summe / np.maximum(zahl, 1)[:, None]
            ergebnisse.append(CcxErgebnis(u, rf, s, dauer))
    finally:
        if eigener_ordner:
            shutil.rmtree(basis, ignore_errors=True)
    return ergebnisse


def c3d8_elemente(gitter: Gitter, aktiv: np.ndarray | None = None) -> np.ndarray:
    """Die Elemente des Voxelgitters (nur `aktiv`, wenn angegeben) in der Reihenfolge von C3D8."""
    elemente = gitter.elementknoten()
    if aktiv is not None:
        elemente = elemente[np.asarray(aktiv, dtype=bool)]
    return elemente[:, list(C3D8_REIHENFOLGE)]


def c3d10_aus_basis(basis: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Knoten und C3D10-Elemente einer quadratischen Tetraederbasis (scikit-fem).

    Returns:
        Knoten (n, 3), je Ort einer; Elemente (t, 10) in der Reihenfolge von CalculiX; und je
        Knoten der x-Freiheitsgrad der Basis (y und z folgen unmittelbar).

    Raises:
        ValueError: wenn eine Kantenmitte keinen Knoten der Basis trifft.
    """
    from scipy.spatial import cKDTree  # noqa: PLC0415

    orte = basis.doflocs.T
    richtung = np.tile(np.arange(3), basis.N // 3)
    x_dofs = np.flatnonzero(richtung == 0)
    if not (
        np.allclose(orte[x_dofs], orte[x_dofs + 1]) and np.allclose(orte[x_dofs], orte[x_dofs + 2])
    ):
        raise ValueError("Die Freiheitsgrade eines Knotens liegen nicht hintereinander (x, y, z).")
    knoten = orte[x_dofs]
    baum = cKDTree(knoten)
    ecken = basis.mesh.p.T[basis.mesh.t.T]  # (t, 4, 3)
    punkte = [ecken[:, i] for i in range(4)] + [
        0.5 * (ecken[:, a] + ecken[:, b]) for a, b in KANTEN_C3D10
    ]
    treffer = [baum.query(p) for p in punkte]
    abstand = max(float(np.max(d)) for d, _ in treffer)
    massstab = float(np.ptp(knoten, axis=0).max())
    if abstand > 1e-9 * massstab:
        raise ValueError(f"Eine Kantenmitte trifft keinen Knoten der Basis ({abstand:.2e} mm).")
    return knoten, np.stack([i for _, i in treffer], axis=1), x_dofs


def c3d10_seiten(basis: Any, facetten: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Je Randfacette das Element und die Seitennummer nach CalculiX (für `*DLOAD`, P1 bis P4)."""
    facetten = np.asarray(facetten, dtype=np.int64)
    element = basis.mesh.f2t[0, facetten]
    ecken = basis.mesh.t[:, element].T  # (k, 4)
    auf_facette = basis.mesh.facets[:, facetten].T  # (k, 3)
    fehlt = np.array(
        [int(np.flatnonzero(~np.isin(e, f))[0]) for e, f in zip(ecken, auf_facette, strict=True)]
    )
    return element, np.array([SEITE_OHNE_ECKE_C3D10[i] for i in fehlt])


def schreibe_inp(
    ziel: Path,
    gitter: Gitter,
    kennwerte: OrthotropeKennwerte,
    gesperrte_dofs: np.ndarray,
    kraft: np.ndarray,
    ueberschrift: str = "Voxwerk: Gegenprobe",
) -> None:
    """Schreibt das Voxelmodell (voller Bauraum) als CalculiX-Eingabedatei.

    Es wird ein einziges Material fuer alle Elemente geschrieben; die
    Gegenprobe in M1 laeuft am vollen Bauraum. Zwischendichten kaemen erst mit
    dem Nachweis am binarisierten Ergebnis ins Spiel, und der laeuft auf einem
    Tetraedernetz.
    """
    gesperrt = np.sort(np.asarray(gesperrte_dofs, dtype=np.int64).ravel())
    modell = CcxModell(
        knoten=gitter.knotenkoordinaten(),
        elemente=c3d8_elemente(gitter),
        kennwerte=kennwerte,
        bindungen=(gesperrt // 3, np.eye(3)[gesperrt % 3]),
    )
    last = CcxLast(knotenkraft=np.asarray(kraft, dtype=np.float64).reshape(-1, 3))
    schreibe_modell(ziel, modell, last, ueberschrift, spannungen=False)


def loese(
    gitter: Gitter,
    kennwerte: OrthotropeKennwerte,
    gesperrte_dofs: np.ndarray,
    kraft: np.ndarray,
    ordner: Path | None = None,
) -> np.ndarray:
    """Loest das Voxelmodell mit CalculiX und gibt die Verschiebungen zurueck.

    Returns:
        Verschiebungen, Form (ndof,), in derselben Nummerierung wie bei uns.

    Raises:
        RuntimeError: wenn CalculiX nicht laeuft oder keine Loesung liefert.
    """
    grund = ccx_benutzbar()
    if grund is not None:
        raise RuntimeError(f"CalculiX ist nicht benutzbar: {grund}")

    eigener_ordner = ordner is None
    basis = Path(tempfile.mkdtemp(prefix="ccx_")) if eigener_ordner else Path(ordner)
    try:
        inp = basis / "gegenprobe.inp"
        schreibe_inp(inp, gitter, kennwerte, gesperrte_dofs, kraft)
        lauf = rufe_ccx(inp)
        if not lauf.erfolgreich:
            letzte = "\n".join(lauf.ausgabe.strip().splitlines()[-12:])
            raise RuntimeError(
                f"CalculiX brach ab (Rückgabe {lauf.rueckgabe}).\nLetzte Ausgabe:\n{letzte}"
            )
        zeilen = lies_dat_block(lauf.dat, "displacements")
        u = np.zeros(gitter.ndof, dtype=np.float64)
        for zeile in zeilen:
            knoten = int(zeile[0]) - 1
            u[3 * knoten : 3 * knoten + 3] = zeile[1:4]
        return u
    finally:
        if eigener_ordner:
            shutil.rmtree(basis, ignore_errors=True)
