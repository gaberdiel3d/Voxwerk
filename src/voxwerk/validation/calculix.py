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


def lies_dat_block(dat: Path, stichwort: str) -> list[list[float]]:
    """Liest einen Ergebnisblock aus einer .dat-Datei.

    Bei gesetzter `*ORIENTATION` haengt CalculiX an jede Spannungs- und
    Dehnungszeile den Namen des Koordinatensystems an. Solche Nicht-Zahlen
    werden uebergangen, nicht als Blockende gewertet.
    """
    if not dat.is_file():
        raise FileNotFoundError(f"CalculiX hat keine Ergebnisdatei geschrieben: {dat}")

    werte: list[list[float]] = []
    im_block = False
    for zeile in dat.read_text(encoding="utf-8", errors="replace").splitlines():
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


def schreibe_inp(
    ziel: Path,
    gitter: Gitter,
    kennwerte: OrthotropeKennwerte,
    gesperrte_dofs: np.ndarray,
    kraft: np.ndarray,
    ueberschrift: str = "Voxwerk: Gegenprobe",
) -> None:
    """Schreibt das Voxelmodell als CalculiX-Eingabedatei.

    Es wird ein einziges Material fuer alle Elemente geschrieben; die
    Gegenprobe in M1 laeuft am vollen Bauraum. Zwischendichten kaemen erst mit
    dem Nachweis am binarisierten Ergebnis ins Spiel, und der laeuft auf einem
    Tetraedernetz.

    Die Knotennummern von CalculiX beginnen bei 1, unsere bei 0.
    """
    knoten = gitter.knotenkoordinaten()
    elemente = gitter.elementknoten()[:, list(C3D8_REIHENFOLGE)]

    zeilen = ["*HEADING", ueberschrift, "*NODE"]
    zeilen += [f"{i + 1}, {x:.10f}, {y:.10f}, {z:.10f}" for i, (x, y, z) in enumerate(knoten)]
    zeilen.append("*ELEMENT, TYPE=C3D8, ELSET=EALL")
    zeilen += [
        f"{e + 1}, " + ", ".join(str(k + 1) for k in ecken) for e, ecken in enumerate(elemente)
    ]

    e1, e2, e3, nu12, nu13, nu23, g12, g13, g23 = engineering_constants(kennwerte)
    zeilen += [
        "*MATERIAL, NAME=WERKSTOFF",
        "*ELASTIC, TYPE=ENGINEERING CONSTANTS",
        # Acht Werte in der ersten Zeile, G23 allein in der zweiten.
        f"{e1}, {e2}, {e3}, {nu12}, {nu13}, {nu23}, {g12}, {g13}",
        f"{g23}",
        "*SOLID SECTION, ELSET=EALL, MATERIAL=WERKSTOFF",
        "*NSET, NSET=NALL, GENERATE",
        f"1, {len(knoten)}, 1",
        "*STEP",
        "*STATIC",
        "*BOUNDARY",
    ]
    for dof in np.sort(np.asarray(gesperrte_dofs, dtype=np.int64).ravel()):
        zeilen.append(f"{dof // 3 + 1}, {dof % 3 + 1}, {dof % 3 + 1}, 0.0")

    belegt = np.flatnonzero(np.asarray(kraft, dtype=np.float64) != 0.0)
    if belegt.size:
        zeilen.append("*CLOAD")
        zeilen += [f"{d // 3 + 1}, {d % 3 + 1}, {kraft[d]:.10e}" for d in belegt]

    zeilen += ["*NODE PRINT, NSET=NALL", "U", "*END STEP", ""]
    ziel.write_text("\n".join(zeilen), encoding="utf-8")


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
