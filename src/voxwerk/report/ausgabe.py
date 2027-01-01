# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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
from typing import TYPE_CHECKING

import numpy as np

from voxwerk.config.lesen import auswahlen_von
from voxwerk.core.problem import Gitter
from voxwerk.postprocess.netz import Netzbefund, pruefe_netz

if TYPE_CHECKING:
    from voxwerk.config.lesen import Konfiguration

ERGEBNIS_STL = "ergebnis.stl"
ERGEBNIS_OPTIMIERT_STL = "ergebnis_optimiert.stl"
SPANNUNG_NETZ_NPZ = "spannung_netz.npz"
"""Von Mises je Tetraeder am Netz des Nachweises (`strength/netzspannung.py`), nur bei Nachweis."""
VERFORMUNG_NPZ = "verformung.npz"
"""Verschiebung je Lastfall am Netz des Nachweises (`strength/verformungsbild.py`)."""
BRUCHGEFAHR_NPZ = "bruchgefahr.npz"
"""Auslastung und schwächste Stelle am Netz des Nachweises (`strength/bruchgefahr.py`)."""
RESONANZ_NPZ = "resonanz.npz"
KNICKEN_NPZ = "knicken.npz"
"""Die Schwingungen am Netz des Nachweises (`strength/resonanzbild.py`), nur auf Wunsch."""
SPANNUNGSBILD_NPZ = "spannungsbild.npz"
"""Von Mises je Element am Original und am optimierten Teil (`strength/spannungsbild.py`)."""
EXPORT_INFO_JSON = "export_info.json"
"""Was der STEP-Export braucht: Bauteildatei, Lage, Konfiguration (Kopie im Ordner)."""
"""Das optimierte Netz vor dem Einsetzen der CAD-Geometrie; nur wenn der Boolean lief."""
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
    from voxwerk.config.lesen import schreibe_konfiguration_hash

    herkunft = Path(quelle)
    if not herkunft.is_file():
        raise FileNotFoundError(f"Die Konfigurationsdatei '{herkunft}' ist nicht vorhanden.")
    ziel = _vorbereiten(pfad)
    shutil.copyfile(herkunft, ziel)
    return ziel, schreibe_konfiguration_hash(herkunft)


MARKER_EXTERN = "marker_extern"


def _gleicher_inhalt(a: Path, b: Path) -> bool:
    return a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()


def kopiere_markerdateien(konfiguration: Konfiguration, ergebnisordner: Path | str) -> list[str]:
    """Legt die Markerdateien so neben die Kopie der Konfiguration, dass sie allein laeuft.

    Die Kopie `konfiguration.yaml` steht im Ergebnisordner; relative Pfade
    der Markerdateien gelten dort vom Ergebnisordner aus. Deshalb gilt:

    * Eine Markerdatei, die relativ angegeben ist und innerhalb des Ordners
      der Konfiguration liegt (kein `..` hinaus), kommt unter **demselben
      relativen Pfad** in den Ergebnisordner (Unterordner werden angelegt).
    * Alles andere -- absoluter Pfad, Ziel ausserhalb des Konfigurations-
      ordners, oder eine dort schon liegende Datei mit anderem Inhalt, etwa
      `ergebnis.stl` -- kann die Kopie nicht allein lauffaehig machen. Die
      Datei kommt dann nur zur Dokumentation nach `marker_extern/<Name>`
      (bei gleichem Namen mit Nummer eindeutig gemacht), und es gibt eine
      Warnung.

    Die Pfade kommen aus `AuswahlAngabe.markerpfad()`; hier wird nichts ein
    zweites Mal hergeleitet. Ohne Markerdateien passiert nichts (auch kein
    Ordner).

    Returns:
        Die deutschen Warnungen fuer den Bericht, leer wenn alles in Ordnung ist.

    Raises:
        FileNotFoundError: wenn eine Markerdatei fehlt.
    """
    ziel_ordner = Path(ergebnisordner)
    warnungen: list[str] = []
    fertig: set[Path] = set()  # bereits behandelte Quellen (Lager und Kraft koennen sich teilen)
    belegt: dict[Path, Path] = {}  # Ziel in marker_extern -> Quelle

    for eintraege in (
        konfiguration.lager,
        getattr(konfiguration, "federn", ()),
        konfiguration.kraefte,
        konfiguration.geschuetzt,
    ):
        for eintrag in eintraege:
            for auswahl in auswahlen_von(eintrag):
                quelle = auswahl.markerpfad()
                if quelle is None:
                    continue
                if not quelle.is_file():
                    raise FileNotFoundError(f"Die Markerdatei '{quelle}' ist nicht vorhanden.")
                aufgeloest = quelle.resolve()
                if aufgeloest in fertig:
                    continue
                fertig.add(aufgeloest)

                # Relativ und innerhalb des Konfigurationsordners? `relative_to` auf den
                # aufgeloesten Pfaden schliesst ein `..` hinaus ebenso aus wie Verknuepfungen.
                relativ: Path | None = None
                angabe = Path(auswahl.werte["datei"])
                basis = auswahl.basis
                if not angabe.is_absolute() and basis is not None:
                    try:
                        relativ = aufgeloest.relative_to(basis.resolve())
                    except ValueError:
                        relativ = None

                if relativ is not None:
                    ziel = ziel_ordner / relativ
                    if ziel.exists() and ziel.resolve() == aufgeloest:
                        continue  # Ergebnisordner ist der Konfigurationsordner
                    if not ziel.exists() or _gleicher_inhalt(aufgeloest, ziel):
                        ziel.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(aufgeloest, ziel)
                        continue
                    grund = (
                        f"Am Zielpfad '{relativ.as_posix()}' im Ergebnisordner liegt schon eine "
                        "andere Datei."
                    )
                else:
                    grund = (
                        "Sie ist mit absolutem Pfad angegeben oder liegt nicht unterhalb des "
                        "Ordners der Konfiguration."
                    )

                extern = ziel_ordner / MARKER_EXTERN
                extern.mkdir(parents=True, exist_ok=True)
                ziel = extern / aufgeloest.name
                nummer = 1
                while ziel in belegt or ziel.exists():
                    nummer += 1
                    ziel = extern / f"{aufgeloest.stem}_{nummer}{aufgeloest.suffix}"
                belegt[ziel] = aufgeloest
                shutil.copyfile(aufgeloest, ziel)
                warnungen.append(
                    f"Die Markerdatei '{quelle}' kann nicht an ihrem Pfad in den Ergebnisordner "
                    f"kopiert werden. {grund} Sie liegt zur Dokumentation unter "
                    f"'{MARKER_EXTERN}/{ziel.name}'; die Kopie der Konfiguration verweist aber "
                    "weiter auf den ursprünglichen Pfad und ist deshalb nicht allein lauffähig."
                )
    return warnungen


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


def schreibe_export_info(ziel: Path | str, konfiguration: Konfiguration, system) -> Path:
    """Legt ab, womit das Ergebnis entstand, damit der STEP-Export es wiederfindet.

    Das Netz im Ergebnisordner liegt im Druckkoordinatensystem **einer**
    Bauteillage. Die Datei ist **in sich vollständig**: Bauteildatei (absoluter
    Pfad), Drehung und Bettpunkt der Lage und die geschützten Bereiche, alles im
    CAD-System. Der Export muss die Konfiguration nicht noch einmal lesen
    (ihre Pfade gelten vom Ordner der Konfiguration aus, nicht vom
    Ergebnisordner).
    """
    import json

    pfad = Path(ziel) / EXPORT_INFO_JSON
    daten = {
        "bauraum": str(Path(konfiguration.bauraum_datei).resolve()),
        "lage": system.name,
        "drehmatrix": np.asarray(system.drehmatrix).tolist(),
        "bettpunkt_cad_mm": np.asarray(system.bettpunkt_cad_mm).tolist(),
        "geschuetzt": [
            {"name": g.name, "art": g.auswahl.art, "werte": _jsonfaehig(g.auswahl.werte)}
            for g in konfiguration.geschuetzt
        ],
    }
    pfad.write_text(json.dumps(daten, indent=2, ensure_ascii=False), encoding="utf-8")
    return pfad


def _jsonfaehig(wert):
    """Zahlenfelder und Zahlen aus NumPy in Listen und Python-Zahlen."""
    if isinstance(wert, dict):
        return {k: _jsonfaehig(v) for k, v in wert.items()}
    if isinstance(wert, np.ndarray):
        return wert.tolist()
    if isinstance(wert, list | tuple):
        return [_jsonfaehig(v) for v in wert]
    if isinstance(wert, np.generic):
        return wert.item()
    return wert
