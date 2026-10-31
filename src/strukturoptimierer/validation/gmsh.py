"""Adapter fuer Gmsh -- als eigenes Programm, nicht als Modul.

Konzept, "Externe Bausteine hinter Adaptern": "Gmsh (Netz) ... Jeder Adapter
bekommt einen Test mit einer Beispieldatei. Ohne diese Bausteine laeuft der
Kern weiter."

**Warum Programm und nicht Modul.** Gmsh steht unter GPL-2+. Die Ausnahme in
seiner Lizenz erlaubt nur, Gmsh mit Netgen, METIS, OpenCASCADE und ParaView zu
verbinden -- nicht mit beliebigem eigenem Code. Als Python-Modul im selben
Prozess eingebunden waere unser Programm ein abgeleitetes Werk und muesste
beim Weitergeben selbst unter die GPL. Zwei getrennte Programme, die Dateien
austauschen, sind das nicht. Entschieden am 04.10.2026; siehe
`docs/befunde.md`.

Daraus folgen drei Regeln fuer dieses Modul:

1. **Kein `import gmsh`.** Ein Test prueft das am Quelltext.
2. Gesteuert wird ueber die Kommandozeile und ueber `.geo`-Skripte.
   Ein `.geo` ist Eingabedatei fuer Gmsh, kein gelinkter Code -- so wie eine
   Konfigurationsdatei.
3. Aufruf **mit Argumentliste und ohne Shell**, wie beim CalculiX-Adapter.
   Nur so gehen Pfade mit Leerzeichen und Umlauten.

Zwei Eigenheiten des Programms, die beim Messen aufgefallen sind:

- **Ohne eine Dimensionsoption oeffnet Gmsh seine Oberflaeche** und wartet auf
  den Nutzer. Jeder Aufruf braucht `-0`, `-1`, `-2` oder `-3`; `-nopopup`
  kommt zur Sicherheit dazu.
- **Gmsh faerbt seine Meldungen ein.** Wer die Ausgabe parst, ohne die
  Escape-Folgen abzustreifen, liest Muell.
"""

from __future__ import annotations

import functools
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np

# Netze koennen gross werden; der Vernetzer darf dafuer Zeit haben.
GMSH_ZEIT_S = 600

# Ohne eine dieser Optionen oeffnet Gmsh seine Oberflaeche und wartet.
_DIMENSIONSOPTIONEN = {"-0", "-1", "-2", "-3", "-refine", "-check", "-version", "-info", "-help"}

_FARBCODES = re.compile(r"\x1b\[[0-9;]*m")


class GmshFehlt(RuntimeError):
    """Gmsh ist nicht da oder antwortet nicht."""


def ohne_farbcodes(text: str) -> str:
    """Streift die ANSI-Escape-Folgen aus einer Gmsh-Ausgabe."""
    return _FARBCODES.sub("", text)


def finde_gmsh() -> Path | None:
    """Sucht die Gmsh-Anwendung im Suchpfad und in der Umgebung des Python.

    Bevorzugt wird ein eigenstaendiges `gmsh.exe`. Das PyPI-Paket bringt
    stattdessen den Starter mit, den Gmsh selbst ausliefert: ein kurzes
    Python-Skript unter `Scripts/` beziehungsweise `bin/`, das die Anwendung
    startet. Auch das ist ein eigenes Programm -- wir fuehren es aus, statt
    `gmsh` in unseren Prozess zu laden.

    Die Begleitdatei `gmsh.bat` wird **nicht** genommen: Sie ruft
    schlicht `python` aus dem Suchpfad auf, und das ist nicht
    zwangslaeufig das Python der Umgebung. Genommen wird das Skript selbst,
    gestartet mit `sys.executable` (siehe `_startbefehl`).

    `sys.prefix` ist wichtig: Es stimmt auch dann, wenn die Umgebung nicht
    aktiviert wurde, sondern ihre python.exe unmittelbar aufgerufen wird.
    """
    gefunden = shutil.which("gmsh.exe") or shutil.which("gmsh")
    if gefunden is not None and Path(gefunden).suffix.lower() != ".bat":
        return Path(gefunden)

    wurzeln = [Path(sys.prefix)]
    aus_umgebung = os.environ.get("CONDA_PREFIX")
    if aus_umgebung is not None and Path(aus_umgebung) not in wurzeln:
        wurzeln.append(Path(aus_umgebung))

    for wurzel in wurzeln:
        for ordner in (wurzel / "Scripts", wurzel / "bin", wurzel / "Library" / "bin", wurzel):
            for endung in (".exe", ""):
                kandidat = ordner / f"gmsh{endung}"
                if kandidat.is_file():
                    return kandidat
    return None


def _startbefehl(pfad: Path) -> list[str]:
    """Wie die gefundene Anwendung gestartet wird.

    Ein `.exe` laeuft unmittelbar. Der Starter aus dem PyPI-Paket ist ein
    Python-Skript und braucht einen Interpreter; genommen wird der, unter dem
    die Engine selbst laeuft, damit er das Gmsh-Paket sicher findet.
    """
    if pfad.suffix.lower() == ".exe":
        return [str(pfad)]
    return [sys.executable, str(pfad)]


@functools.lru_cache(maxsize=1)
def gmsh_benutzbar() -> str | None:
    """Prueft, ob Gmsh wirklich antwortet. Gibt den Grund zurueck, wenn nicht.

    Vorhanden ist nicht dasselbe wie benutzbar -- dieselbe Erfahrung wie bei
    CalculiX, wo Smart App Control ein vorhandenes Programm zeitweise
    blockierte.

    Returns:
        None, wenn Gmsh laeuft; sonst eine kurze Begruendung.
    """
    pfad = finde_gmsh()
    if pfad is None:
        return "Gmsh wurde nicht gefunden"
    try:
        lauf = subprocess.run(  # noqa: S603 - fester Pfad, Argumentliste, keine Shell
            [*_startbefehl(pfad), "-version"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except Exception as fehler:  # noqa: BLE001
        return f"Gmsh ließ sich nicht aufrufen: {type(fehler).__name__}: {fehler}"
    ausgabe = ohne_farbcodes(lauf.stdout + lauf.stderr).strip()
    if not ausgabe:
        return (
            f"Gmsh antwortet nicht (Rückgabewert {lauf.returncode}). Auf diesem Rechner ist "
            "das das Muster einer Blockade durch Smart App Control; siehe docs/umgebung.md"
        )
    return None


def rufe_gmsh(
    argumente: list[str], arbeitsordner: Path | str, zeit_s: int = GMSH_ZEIT_S
) -> subprocess.CompletedProcess[str]:
    """Ruft Gmsh als eigenes Programm auf.

    Args:
        argumente: Die Kommandozeile ohne das Programm selbst. Muss eine
            Dimensions- oder Abfrageoption enthalten, sonst wartet Gmsh mit
            geoeffneter Oberflaeche.
        arbeitsordner: Arbeitsverzeichnis des Aufrufs.
        zeit_s: Zeitgrenze.

    Raises:
        GmshFehlt: wenn Gmsh nicht antwortet.
        ValueError: wenn keine Dimensionsoption dabei ist.
        RuntimeError: wenn Gmsh mit einem Fehler abbricht.
    """
    grund = gmsh_benutzbar()
    if grund is not None:
        raise GmshFehlt(
            f"{grund}. Gmsh wird für das Vernetzen gebraucht. Es gehört zur Umgebung; "
            "prüfe sie mit 'python spikes/umgebung_pruefen.py'."
        )
    if not _DIMENSIONSOPTIONEN.intersection(argumente):
        raise ValueError(
            "Dem Gmsh-Aufruf fehlt eine Dimensionsoption (-0, -1, -2 oder -3). Ohne sie "
            "öffnet Gmsh seine Oberfläche und wartet auf eine Eingabe, die nie kommt."
        )
    pfad = finde_gmsh()
    assert pfad is not None  # von gmsh_benutzbar bereits geprueft

    befehl = [*_startbefehl(pfad), *argumente]
    if "-nopopup" not in befehl:
        befehl.append("-nopopup")
    lauf = subprocess.run(  # noqa: S603 - fester Pfad, Argumentliste, keine Shell
        befehl,
        capture_output=True,
        text=True,
        timeout=zeit_s,
        check=False,
        cwd=str(arbeitsordner),
    )
    ausgabe = ohne_farbcodes(lauf.stdout + lauf.stderr)
    if lauf.returncode != 0:
        raise RuntimeError(
            f"Gmsh brach mit dem Rückgabewert {lauf.returncode} ab.\n"
            f"Aufruf: {' '.join(argumente)}\n{ausgabe.strip()[-2000:]}"
        )
    return subprocess.CompletedProcess(befehl, lauf.returncode, ausgabe, "")


# --------------------------------------------------------------------------- #
# STEP: Kenndaten des CAD-Kerns
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class StepKenndaten:
    """Was der CAD-Kern ueber einen Koerper weiss, bevor er vernetzt wird."""

    anzahl_koerper: int
    volumen_mm3: float
    bbox_min_mm: tuple[float, float, float]
    bbox_max_mm: tuple[float, float, float]

    @property
    def diagonale_mm(self) -> float:
        """Raumdiagonale des Begrenzungsquaders -- Bezug fuer die Netzfeinheit."""
        return float(np.linalg.norm(np.array(self.bbox_max_mm) - np.array(self.bbox_min_mm)))


def _zahl_aus(ausgabe: str, marke: str) -> list[float]:
    """Liest die Zahlen hinter einer Marke aus der Gmsh-Ausgabe."""
    for zeile in ausgabe.splitlines():
        text = zeile.strip()
        if text.startswith(marke):
            return [float(w) for w in text[len(marke) :].split()]
    raise RuntimeError(
        f"In der Ausgabe von Gmsh fehlt die Angabe '{marke}'. Das deutet auf eine andere "
        f"Gmsh-Fassung hin.\n{ausgabe.strip()[-1500:]}"
    )


def lies_step_kenndaten(step: Path | str) -> StepKenndaten:
    """Volumen und Begrenzungsquader eines STEP-Koerpers, exakt aus dem CAD-Kern.

    Das Volumen stammt aus OpenCASCADE und nicht aus einem Netz -- es ist also
    der genaue Wert. Das Konzept braucht ihn als Bezug fuer die Abweichung des
    Voxelmodells: "Das Voxelvolumen weicht vom CAD-Volumen ab; die Abweichung
    steht im Bericht."

    Gerechnet wird in einem `.geo`-Skript, das Gmsh selbst auswertet. Das ist
    Eingabedatei, kein eingebundener Code.
    """
    pfad = Path(step)
    if not pfad.is_file():
        raise FileNotFoundError(f"Die Datei '{pfad}' ist nicht vorhanden.")

    with tempfile.TemporaryDirectory(prefix="so_gmsh_") as ordner:
        skript = Path(ordner) / "kenndaten.geo"
        skript.write_text(
            'SetFactory("OpenCASCADE");\n'
            'Geometry.OCCTargetUnit = "MM";\n'
            f'Merge "{pfad.resolve().as_posix()}";\n'
            'v() = Volume "*";\n'
            'Printf("SO_KOERPER %g", #v());\n'
            "gesamt = 0;\n"
            "For i In {0 : #v()-1}\n"
            "  gesamt += Mass Volume { v(i) };\n"
            "EndFor\n"
            'Printf("SO_VOLUMEN %.12g", gesamt);\n'
            "bb() = BoundingBox Volume { v() };\n"
            'Printf("SO_BBOX %.12g %.12g %.12g %.12g %.12g %.12g",'
            " bb(0),bb(1),bb(2),bb(3),bb(4),bb(5));\n",
            encoding="utf-8",
        )
        lauf = rufe_gmsh([str(skript), "-0", "-v", "3"], ordner)

    anzahl = int(_zahl_aus(lauf.stdout, "SO_KOERPER")[0])
    if anzahl < 1:
        raise ValueError(
            f"'{pfad.name}' enthält keinen Volumenkörper, nur Flächen oder Kurven. "
            "Der Entwurfsraum muss ein geschlossener Körper sein."
        )
    volumen = _zahl_aus(lauf.stdout, "SO_VOLUMEN")[0]
    bbox = _zahl_aus(lauf.stdout, "SO_BBOX")
    return StepKenndaten(
        anzahl_koerper=anzahl,
        volumen_mm3=float(volumen),
        bbox_min_mm=(bbox[0], bbox[1], bbox[2]),
        bbox_max_mm=(bbox[3], bbox[4], bbox[5]),
    )


# --------------------------------------------------------------------------- #
# Vernetzen
# --------------------------------------------------------------------------- #


def _pruefe_groesse(elementgroesse_mm: float) -> float:
    if not math.isfinite(elementgroesse_mm) or elementgroesse_mm <= 0.0:
        raise ValueError(f"Die Elementgröße muss positiv sein, angegeben ist {elementgroesse_mm}.")
    return float(elementgroesse_mm)


def vernetze_step_oberflaeche(
    step: Path | str, ziel_stl: Path | str, elementgroesse_mm: float
) -> Path:
    """Vernetzt die Oberflaeche eines STEP-Koerpers und schreibt sie als STL.

    OpenCASCADE rechnet beim Einlesen auf Millimeter um; die Einheit aus dem
    Dateikopf wird deshalb **nicht** noch einmal angewendet.
    """
    quelle = Path(step)
    if not quelle.is_file():
        raise FileNotFoundError(f"Die Datei '{quelle}' ist nicht vorhanden.")
    groesse = _pruefe_groesse(elementgroesse_mm)
    ziel = Path(ziel_stl)
    ziel.parent.mkdir(parents=True, exist_ok=True)

    rufe_gmsh(
        [
            str(quelle.resolve()),
            "-2",
            "-o",
            str(ziel.resolve()),
            "-format",
            "stl",
            "-clmax",
            repr(groesse),
            "-clmin",
            repr(groesse / 10.0),
            "-setstring",
            "Geometry.OCCTargetUnit",
            "MM",
            "-v",
            "1",
        ],
        ziel.parent,
    )
    if not ziel.is_file():
        raise RuntimeError(f"Gmsh hat kein Netz nach '{ziel}' geschrieben.")
    return ziel


def vernetze_tetraeder(stl: Path | str, ziel_msh: Path | str, elementgroesse_mm: float) -> Path:
    """Fuellt ein geschlossenes Dreiecksnetz mit Tetraedern.

    Das Dreiecksnetz wird als Haut uebernommen und nicht veraendert; der
    Vernetzer fuegt nur im Inneren Knoten hinzu. Deshalb hat das
    Tetraedernetz genau das Volumen der Oberflaeche -- geprueft im Test.
    """
    quelle = Path(stl)
    if not quelle.is_file():
        raise FileNotFoundError(f"Die Datei '{quelle}' ist nicht vorhanden.")
    groesse = _pruefe_groesse(elementgroesse_mm)
    ziel = Path(ziel_msh)
    ziel.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="so_gmsh_") as ordner:
        skript = Path(ordner) / "volumen.geo"
        skript.write_text(
            f'Merge "{quelle.resolve().as_posix()}";\n'
            "Surface Loop(1) = {1};\n"
            "Volume(1) = {1};\n",
            encoding="utf-8",
        )
        rufe_gmsh(
            [
                str(skript),
                "-3",
                "-o",
                str(ziel.resolve()),
                "-format",
                "msh2",
                "-clmax",
                repr(groesse),
                "-v",
                "1",
            ],
            ordner,
        )
    if not ziel.is_file():
        raise RuntimeError(f"Gmsh hat kein Netz nach '{ziel}' geschrieben.")
    return ziel


def vernetze_tetraeder_adaptiv(
    stl: Path | str,
    ziel_msh: Path | str,
    groessenfeld_pos: Path | str,
    min_kante_mm: float,
    max_kante_mm: float,
) -> Path:
    """Füllt eine unveränderte STL-Haut mit einem räumlichen Größenfeld."""
    quelle = Path(stl)
    feld = Path(groessenfeld_pos)
    if not quelle.is_file() or not feld.is_file():
        raise FileNotFoundError("STL und Gmsh-Größenfeld müssen vorhanden sein.")
    mindest = _pruefe_groesse(min_kante_mm)
    groesste = _pruefe_groesse(max_kante_mm)
    if mindest > groesste:
        raise ValueError("Die Mindestkante darf nicht größer als die Höchstkante sein.")
    ziel = Path(ziel_msh)
    ziel.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="so_gmsh_") as ordner:
        skript = Path(ordner) / "adaptiv.geo"
        skript.write_text(
            "Mesh.MeshSizeFromPoints = 0;\n"
            "Mesh.MeshSizeFromParametricPoints = 0;\n"
            "Mesh.MeshSizeFromCurvature = 0;\n"
            "Mesh.MeshSizeExtendFromBoundary = 0;\n"
            "Field[1] = PostView;\n"
            "Field[1].ViewTag = 0;\n"
            "Background Field = 1;\n"
            f"Mesh.MeshSizeMin = {mindest:.17g};\n"
            f"Mesh.MeshSizeMax = {groesste:.17g};\n"
            f'Merge "{quelle.resolve().as_posix()}";\n'
            f'Merge "{feld.resolve().as_posix()}";\n'
            "Surface Loop(1) = {1};\n"
            "Volume(1) = {1};\n",
            encoding="ascii",
        )
        rufe_gmsh(
            [str(skript), "-3", "-o", str(ziel.resolve()), "-format", "msh2", "-v", "1"],
            ordner,
        )
    if not ziel.is_file():
        raise RuntimeError(f"Gmsh hat kein Netz nach '{ziel}' geschrieben.")
    knoten, tetraeder = lies_msh_tetraeder(ziel)
    volumen = tetraedervolumen(knoten, tetraeder)
    if np.any(volumen <= 1e-12):
        raise RuntimeError(
            f"Das adaptive Netz enthält {np.count_nonzero(volumen <= 1e-12)} degenerierte "
            "Tetraeder; die FE-Rechnung wird nicht gestartet."
        )
    return ziel


# --------------------------------------------------------------------------- #
# MSH lesen
# --------------------------------------------------------------------------- #

# Elementtyp 4 ist der lineare Tetraeder (Gmsh-Nummerierung).
_TETRAEDER = 4
_DREIECK = 2


def vernetze_step_flaechen(
    step: Path | str, ziel_msh: Path | str, elementgroesse_mm: float
) -> Path:
    """Wie `vernetze_step_oberflaeche`, aber als MSH **mit Flaechennummern**.

    **Der Unterschied ist das Format, nicht die Rechnung.** STL kennt nur
    Dreiecke; welche davon zu derselben CAD-Flaeche gehoeren, steht dort
    nicht mehr drin. Das MSH-Format fuehrt je Element die elementare
    Entitaet mit -- und das ist genau die Flaeche aus dem STEP.

    Gemessen am Testteil (`examples/Test 1.step`, Elementgroesse 1 mm):
    84.249 Dreiecke auf **9 Flaechen**, in 4,2 s. Das STL derselben
    Rechnung hat 329.968 Dreiecke und keine Flaechen; die Information
    entsteht also ohnehin und wurde bisher beim Schreiben weggeworfen.

    Geschrieben wird die Fassung **2.2**: Sie legt die Elemente flach
    hintereinander, je Zeile mit ihren Marken, und `lies_msh_dreiecke`
    liest sie wie `lies_msh_tetraeder` ohne weiteren Aufwand.
    """
    quelle = Path(step)
    if not quelle.is_file():
        raise FileNotFoundError(f"Die Datei '{quelle}' ist nicht vorhanden.")
    groesse = _pruefe_groesse(elementgroesse_mm)
    ziel = Path(ziel_msh)
    ziel.parent.mkdir(parents=True, exist_ok=True)

    rufe_gmsh(
        [
            str(quelle.resolve()),
            "-2",
            "-o",
            str(ziel.resolve()),
            "-format",
            "msh2",
            "-clmax",
            repr(groesse),
            "-clmin",
            repr(groesse / 10.0),
            "-setstring",
            "Geometry.OCCTargetUnit",
            "MM",
            "-v",
            "1",
        ],
        ziel.parent,
    )
    if not ziel.is_file():
        raise RuntimeError(f"Gmsh hat kein Netz nach '{ziel}' geschrieben.")
    return ziel


def _msh_grundlage(msh: Path | str) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Knoten, die Umsetzung ihrer Kennungen und die Elementzeilen.

    Der gemeinsame Teil von `lies_msh_dreiecke` und
    `lies_msh_tetraeder`: Gmsh nummeriert Knoten nicht zwangslaeufig
    fortlaufend, und beide Leser brauchen dieselbe Umsetzung auf
    Zeilennummern des Knotenfelds.
    """
    pfad = Path(msh)
    if not pfad.is_file():
        raise FileNotFoundError(f"Die Datei '{pfad}' ist nicht vorhanden.")
    text = pfad.read_text(encoding="utf-8", errors="replace")

    def block(name: str) -> list[str]:
        anfang = f"${name}"
        ende = f"$End{name}"
        if anfang not in text or ende not in text:
            raise ValueError(
                f"In '{pfad.name}' fehlt der Abschnitt '{anfang}'. Erwartet wird das "
                "MSH-Format der Fassung 2.2."
            )
        roh = text.split(anfang, 1)[1].split(ende, 1)[0]
        return [z for z in (s.strip() for s in roh.splitlines()) if z]

    knotenzeilen = block("Nodes")
    anzahl = int(knotenzeilen[0])
    kennungen = np.empty(anzahl, dtype=np.int64)
    punkte = np.empty((anzahl, 3), dtype=np.float64)
    for i, zeile in enumerate(knotenzeilen[1 : anzahl + 1]):
        teile = zeile.split()
        kennungen[i] = int(teile[0])
        punkte[i] = (float(teile[1]), float(teile[2]), float(teile[3]))

    # Kennung -> Zeilennummer, ohne Python-Schleife ueber die Elemente.
    zuordnung = np.full(int(kennungen.max()) + 1, -1, dtype=np.int64)
    zuordnung[kennungen] = np.arange(anzahl)
    return punkte, zuordnung, block("Elements")


def lies_msh_dreiecke(msh: Path | str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Knoten, Dreiecke und die CAD-Flaeche je Dreieck.

    Returns:
        Knoten der Form (n, 3), Dreiecke der Form (m, 3) mit
        nullbasierten Verweisen, und je Dreieck die Nummer seiner
        CAD-Flaeche (Form (m,), fortlaufend ab 0).

    Raises:
        ValueError: wenn die Datei keine Dreiecke enthaelt.
    """
    punkte, zuordnung, elementzeilen = _msh_grundlage(msh)

    dreiecke: list[tuple[int, int, int]] = []
    entitaeten: list[int] = []
    for zeile in elementzeilen[1:]:
        teile = zeile.split()
        if len(teile) < 4 or int(teile[1]) != _DREIECK:
            continue
        marken = int(teile[2])
        # Die **zweite** Marke ist die elementare Entitaet -- die CAD-Flaeche.
        # Die erste ist die physikalische Gruppe, die wir nicht setzen.
        entitaeten.append(int(teile[4]) if marken >= 2 else 0)
        dreiecke.append(tuple(int(k) for k in teile[3 + marken : 3 + marken + 3]))  # type: ignore[arg-type]

    if not dreiecke:
        raise ValueError(
            f"'{Path(msh).name}' enthält keine Dreiecke. Hat die Vernetzung eine "
            "Oberfläche gefunden?"
        )
    verweise = zuordnung[np.asarray(dreiecke, dtype=np.int64)]
    if np.any(verweise < 0):
        raise ValueError(f"'{Path(msh).name}' verweist auf Knoten, die nicht in der Datei stehen.")

    # Die Entitaetsnummern von gmsh sind beliebig; hier werden sie auf
    # 0, 1, 2 ... gebracht, damit sie sich als Index verwenden lassen.
    _werte, flaeche = np.unique(np.asarray(entitaeten, dtype=np.int64), return_inverse=True)
    return punkte, verweise, flaeche.astype(np.int64)


def lies_msh_tetraeder(msh: Path | str) -> tuple[np.ndarray, np.ndarray]:
    """Liest Knoten und Tetraeder aus einer MSH-Datei der Fassung 2.2.

    Gmsh nummeriert Knoten nicht zwangslaeufig fortlaufend. Die
    Elementverweise werden deshalb auf Zeilennummern des zurueckgegebenen
    Knotenfelds umgesetzt.

    Returns:
        Knoten der Form (n, 3) und Tetraeder der Form (m, 4) mit
        nullbasierten Verweisen.
    """
    punkte, zuordnung, elementzeilen = _msh_grundlage(msh)
    tetraeder: list[tuple[int, int, int, int]] = []
    for zeile in elementzeilen[1:]:
        teile = zeile.split()
        if len(teile) < 4 or int(teile[1]) != _TETRAEDER:
            continue
        marken = int(teile[2])
        knoten = teile[3 + marken : 3 + marken + 4]
        tetraeder.append(tuple(int(k) for k in knoten))  # type: ignore[arg-type]

    if not tetraeder:
        raise ValueError(
            f"'{Path(msh).name}' enthält keine Tetraeder. Hat die Vernetzung einen "
            "Volumenkörper gefunden?"
        )
    verweise = zuordnung[np.asarray(tetraeder, dtype=np.int64)]
    if np.any(verweise < 0):
        raise ValueError(f"'{Path(msh).name}' verweist auf Knoten, die nicht in der Datei stehen.")
    return punkte, verweise


def tetraedervolumen(knoten: np.ndarray, tetraeder: np.ndarray) -> np.ndarray:
    """Volumen je Tetraeder, als Betrag des Spatprodukts geteilt durch sechs."""
    p = np.asarray(knoten, dtype=np.float64)
    t = np.asarray(tetraeder, dtype=np.int64)
    a = p[t[:, 1]] - p[t[:, 0]]
    b = p[t[:, 2]] - p[t[:, 0]]
    c = p[t[:, 3]] - p[t[:, 0]]
    return np.abs(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6.0
