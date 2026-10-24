"""Die Ausgabedateien eines Laufs schreiben und wieder lesen.

Konzept, "Ausgabe":

    ergebnis.stl        das druckbare Netz
    bericht.html        der Bericht
    konfiguration.yaml  Kopie der Eingaben mit Hash
    dichtefeld.npz      das Dichtefeld, damit sich ein Lauf fortsetzen oder
                        neu auswerten laesst
    verlauf.jsonl       Nachgiebigkeit, Volumen, Grauanteil und Aenderung je
                        Iteration

Zwei Regeln, die hier durchgehalten werden:

1. **Kein stilles Schreiben eines kaputten Ergebnisses.** Vor dem STL wird das
   Netz geprueft. Ist es nicht wasserdicht oder besteht es aus mehreren
   losen Teilen, wird es trotzdem geschrieben -- aber der Befund kommt
   zurueck und gehoert in den Bericht. Ein Bauteil zu verschweigen, das der
   Drucker nicht annimmt, waere schlimmer als eine Meldung.
2. **Was geschrieben wird, laesst sich auch wieder lesen.** Das Dichtefeld
   traegt das Gitter mit, sonst waere es nur eine Zahlenreihe ohne Massstab.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

from strukturoptimierer.core.problem import Gitter
from strukturoptimierer.postprocess.netz import Netzbefund, pruefe_netz

ERGEBNIS_STL = "ergebnis.stl"
BERICHT_HTML = "bericht.html"
# Konzept, "Oberflaeche": Die Pruefansicht "wird mit dem Ergebnis gespeichert".
# Sie entsteht **vor** dem Lauf und sagt, womit gerechnet wurde -- auch dann,
# wenn der Lauf abbricht und es nie einen Bericht gibt.
PRUEFANSICHT_HTML = "pruefansicht.html"
KONFIGURATION_YAML = "konfiguration.yaml"
DICHTEFELD_NPZ = "dichtefeld.npz"
VERLAUF_JSONL = "verlauf.jsonl"


def _vorbereiten(pfad: Path | str) -> Path:
    ziel = Path(pfad)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    return ziel


def schreibe_stl(netz, pfad: Path | str) -> Netzbefund:
    """Schreibt das druckbare Netz und gibt den Pruefbefund zurueck.

    Der Befund wird **nicht** zur Ausnahme: Auch ein Netz mit Maengeln kann
    man ansehen wollen. Er gehoert aber in den Bericht, und der Aufrufer muss
    ihn in der Hand haben.

    **Geschrieben wird im Druckkoordinatensystem**, also mit z als
    Druckrichtung, nicht in der Lage der CAD-Datei. Das weicht von der
    Konvention ab ("zurueckgedreht wird erst beim Export") und ist
    Absicht: Der Abnehmer des STL ist der Slicer, und dort soll das Teil
    so liegen, wie es gedruckt wird. Zurueckdrehen muesste, wer es ins
    CAD zurueckbringen will -- die Bauteillage steht dafuer im Bericht.
    Die Abweichung stand bis zum 24.10.2026 nirgends; das war der
    eigentliche Fehler, nicht die Wahl.
    """
    ziel = _vorbereiten(pfad)
    if len(netz.faces) == 0:
        raise ValueError("Das Netz hat keine Dreiecke -- es gibt nichts zu schreiben.")
    befund = pruefe_netz(netz)
    netz.export(str(ziel))
    return befund


def schreibe_dichtefeld(pfad: Path | str, dichte: np.ndarray, gitter: Gitter) -> Path:
    """Legt das Dichtefeld samt Gitter ab.

    Konzept: "damit sich ein Lauf fortsetzen oder neu auswerten laesst".
    """
    werte = np.asarray(dichte, dtype=np.float64).ravel()
    if werte.size != gitter.nel:
        raise ValueError(
            f"Das Dichtefeld hat {werte.size} Werte, das Gitter {gitter.nel} Elemente."
        )
    ziel = _vorbereiten(pfad)
    np.savez_compressed(
        ziel,
        dichte=werte,
        nelx=np.int64(gitter.nelx),
        nely=np.int64(gitter.nely),
        nelz=np.int64(gitter.nelz),
        h_mm=np.float64(gitter.h_mm),
        ursprung_mm=np.asarray(gitter.ursprung_mm, dtype=np.float64),
    )
    return ziel


def lies_dichtefeld(pfad: Path | str) -> tuple[np.ndarray, Gitter]:
    """Liest ein abgelegtes Dichtefeld samt Gitter zurueck."""
    quelle = Path(pfad)
    if not quelle.is_file():
        raise FileNotFoundError(f"Die Datei '{quelle}' ist nicht vorhanden.")
    with np.load(quelle) as daten:
        fehlend = {"dichte", "nelx", "nely", "nelz", "h_mm", "ursprung_mm"} - set(daten.files)
        if fehlend:
            raise ValueError(
                f"In '{quelle.name}' fehlen die Angaben {sorted(fehlend)}. Stammt die Datei "
                "aus diesem Programm?"
            )
        gitter = Gitter(
            int(daten["nelx"]),
            int(daten["nely"]),
            int(daten["nelz"]),
            h_mm=float(daten["h_mm"]),
            ursprung_mm=tuple(float(v) for v in daten["ursprung_mm"]),
        )
        return np.array(daten["dichte"], dtype=np.float64), gitter


def schreibe_verlauf(pfad: Path | str, protokoll) -> Path:
    """Schreibt den Iterationsverlauf als JSON-Zeilen.

    Dieselbe Form, die `optimize.optimiere` waehrend des Laufs schreiben kann
    -- hier fuer den Fall, dass der Verlauf erst am Ende abgelegt wird.
    """
    ziel = _vorbereiten(pfad)
    with ziel.open("w", encoding="utf-8") as datei:
        for zeile in protokoll:
            datei.write(zeile.als_json() + "\n")
    return ziel


def kopiere_konfiguration(quelle: Path | str, pfad: Path | str) -> tuple[Path, str]:
    """Legt die Eingabedatei neben das Ergebnis und gibt ihren Hash zurueck.

    Konzept, "Reproduzierbarkeit": "Konfigurations-Hash im Ergebnis".

    Returns:
        Der Pfad der Kopie und der Hash des Textes.
    """
    from strukturoptimierer.config.lesen import schreibe_konfiguration_hash

    herkunft = Path(quelle)
    if not herkunft.is_file():
        raise FileNotFoundError(f"Die Konfigurationsdatei '{herkunft}' ist nicht vorhanden.")
    ziel = _vorbereiten(pfad)
    shutil.copyfile(herkunft, ziel)
    return ziel, schreibe_konfiguration_hash(herkunft)


def lies_verlauf(pfad: Path | str) -> list[dict]:
    """Liest einen Verlauf aus JSON-Zeilen zurueck."""
    quelle = Path(pfad)
    if not quelle.is_file():
        raise FileNotFoundError(f"Die Datei '{quelle}' ist nicht vorhanden.")
    zeilen = []
    for nummer, text in enumerate(quelle.read_text(encoding="utf-8").splitlines(), start=1):
        if not text.strip():
            continue
        try:
            zeilen.append(json.loads(text))
        except json.JSONDecodeError as fehler:
            raise ValueError(
                f"Zeile {nummer} von '{quelle.name}' ist kein gültiges JSON: {fehler}"
            ) from fehler
    return zeilen
