"""Gemeinsame Hilfen fuer die Spike-Skripte.

Kein Teil der Engine. Was sich hier bewaehrt, wandert spaeter nach
`src/strukturoptimierer/validation/` (Adapter fuer CalculiX und Gmsh).
"""

from __future__ import annotations

import functools
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


def finde_programm(name: str) -> Path | None:
    """Sucht ein Programm im Suchpfad und in der Umgebung des laufenden Python.

    conda legt Programme unter <Umgebung>/Library/bin ab; das steht unter
    Windows nicht immer im Suchpfad.

    Gesucht wird in dieser Reihenfolge: Suchpfad, `sys.prefix`, `CONDA_PREFIX`.
    `sys.prefix` ist wichtig, weil es auch dann stimmt, wenn die Umgebung nicht
    aktiviert wurde, sondern ihre python.exe unmittelbar aufgerufen wird --
    `CONDA_PREFIX` ist dann naemlich gar nicht gesetzt.
    """
    gefunden = shutil.which(name)
    if gefunden is not None:
        return Path(gefunden)

    wurzeln = [Path(sys.prefix)]
    aus_umgebung = os.environ.get("CONDA_PREFIX")
    if aus_umgebung is not None and Path(aus_umgebung) not in wurzeln:
        wurzeln.append(Path(aus_umgebung))

    for wurzel in wurzeln:
        for ordner in (wurzel / "Library" / "bin", wurzel / "bin", wurzel / "Scripts", wurzel):
            for endung in (".exe", ""):
                kandidat = ordner / f"{name}{endung}"
                if kandidat.is_file():
                    return kandidat
    return None


def umgebung_mit_bibliothekspfad(programm: Path) -> dict[str, str]:
    """Baut die Umgebungsvariablen so, dass ein conda-Programm seine DLLs findet.

    Ohne das bricht `ccx.exe` unter Windows mit dem Rueckgabewert 3221225781
    (0xC0000135, "DLL nicht gefunden") ab und schreibt gar keine Ausgabe -- und
    zwar immer dann, wenn die Umgebung nicht aktiviert wurde. Die Engine darf
    sich nicht darauf verlassen, dass jemand vorher `conda activate` getippt hat.
    """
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
    """Prueft, ob CalculiX wirklich laeuft. Gibt den Grund zurueck, wenn nicht.

    Vorhanden ist nicht dasselbe wie benutzbar: Auf diesem Rechner blockiert
    Smart App Control zeitweise Bibliotheken, die `ccx.exe` laedt. Das Programm
    liegt dann an seinem Platz, bricht aber mit Rueckgabewert 3236495362 und
    ohne jede Ausgabe ab. Tests sollen in diesem Fall uebersprungen werden und
    nicht fehlschlagen -- der Fehler liegt nicht im Code.

    Returns:
        None, wenn ccx laeuft; sonst eine kurze Begruendung.
    """
    pfad = finde_programm("ccx")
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
        return f"CalculiX liess sich nicht aufrufen: {type(fehler).__name__}: {fehler}"
    if not (lauf.stdout + lauf.stderr).strip():
        return (
            f"CalculiX antwortet nicht (Rueckgabewert {lauf.returncode}). "
            "Das ist auf diesem Rechner das Muster einer Blockade durch Smart App Control; "
            "siehe docs/umgebung.md"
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


def rufe_ccx(eingabedatei: Path, zeitgrenze_s: float = 300.0) -> CcxLauf:
    """Ruft CalculiX fuer eine .inp-Datei auf.

    Der Aufruf erfolgt mit Argumentliste und ohne Shell, und das Arbeitsverzeichnis
    wird auf den Ordner der Eingabedatei gesetzt. Beides ist noetig, damit Pfade
    mit Leerzeichen und Umlauten nicht zum Problem werden (Konzept, "Typische
    Fehler").

    Raises:
        FileNotFoundError: wenn ccx nicht gefunden wird.
    """
    ccx = finde_programm("ccx")
    if ccx is None:
        raise FileNotFoundError(
            "CalculiX (ccx) wurde nicht gefunden. Umgebung aktivieren mit "
            "'conda activate so' oder Einrichtung pruefen: "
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
    """Liest einen Ergebnisblock aus einer CalculiX-.dat-Datei.

    Die Datei besteht aus Abschnitten, die mit einer Ueberschriftszeile beginnen
    (zum Beispiel "stresses (elem, integ.pnt.,sxx,syy,szz,sxy,sxz,syz) for set ...")
    und bis zur naechsten Leerzeile oder Ueberschrift laufen.

    Args:
        dat: Pfad zur .dat-Datei.
        stichwort: Text, der in der Ueberschriftszeile vorkommt, etwa "stresses".

    Returns:
        Je Datenzeile eine Liste von Zahlen, Kennziffern am Zeilenanfang eingeschlossen.
    """
    if not dat.is_file():
        raise FileNotFoundError(f"CalculiX hat keine Ergebnisdatei geschrieben: {dat}")

    zeilen = dat.read_text(encoding="utf-8", errors="replace").splitlines()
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
            # Eine einzelne Leerzeile trennt Ueberschrift und Daten; erst nach
            # gelesenen Daten beendet sie den Block.
            if werte:
                break
            continue
        # Bei gesetzter *ORIENTATION haengt CalculiX an jede Spannungs- und
        # Dehnungszeile den Namen des Koordinatensystems an (etwa "OR1").
        # Solche Nicht-Zahlen werden uebergangen, nicht als Blockende gewertet.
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
