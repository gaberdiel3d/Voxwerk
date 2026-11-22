# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Schnellanalyse neben die Konfiguration schreiben und wieder lesen.

Der Lauf (`rechne`) liest sie für den Bericht: Schätzung, Diagramm und der Vergleich mit dem
Ergebnis des Laufs. Sie liegt neben der Konfigurationsdatei als `<name>.schnellanalyse.json`
(für die versteckte Datei des Fensters `.oberflaeche.schnellanalyse.json`) und trägt den
Schlüssel der Aufgabe; gehört sie nicht zur aktuellen Aufgabe, wird sie nicht benutzt
(`analyse_schluessel`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from voxwerk.analyse.ablauf import Analyseergebnis
from voxwerk.analyse.schnell import Haltegrenze, Stuetzpunkt

VERSION = 2
"""Ab Version 2 sind alle ausgewerteten Stützpunkte auf die Lastanbindung geprüft."""

ENDUNG = ".schnellanalyse.json"


def analyse_pfad(konfigurationsdatei: str | Path) -> Path:
    """Wo die Schnellanalyse zu dieser Konfigurationsdatei liegt."""
    p = Path(konfigurationsdatei)
    return p.with_name(p.stem + ENDUNG)


def _grenze_als_daten(g: Haltegrenze) -> dict[str, Any]:
    return {
        "urteil": g.urteil,
        "reduktion_prozent": g.reduktion_prozent,
        "spanne_prozent": None if g.spanne_prozent is None else list(g.spanne_prozent),
        "text": g.text,
    }


def _grenze_aus_daten(d: dict[str, Any]) -> Haltegrenze:
    spanne = d["spanne_prozent"]
    return Haltegrenze(
        urteil=str(d["urteil"]),
        reduktion_prozent=None if d["reduktion_prozent"] is None else float(d["reduktion_prozent"]),
        spanne_prozent=None if spanne is None else (float(spanne[0]), float(spanne[1])),
        text=str(d["text"]),
    )


def schreibe_analyse(pfad: str | Path, ergebnis: Analyseergebnis) -> Path:
    """Schreibt das Ergebnis als JSON."""
    ziel = Path(pfad)
    daten: dict[str, Any] = {
        "version": VERSION,
        "schluessel": ergebnis.schluessel,
        "erstellt": ergebnis.erstellt,
        "haltegrenze": _grenze_als_daten(ergebnis.haltegrenze),
        "auslastung_voll": ergebnis.auslastung_voll,
        "auslastung_voll_gitter_mm": ergebnis.auslastung_voll_gitter_mm,
        "stuetzpunkte": [[p.reduktion_prozent, p.r] for p in ergebnis.stuetzpunkte],
        "voxelkante_mm": ergebnis.voxelkante_mm,
        "elemente": ergebnis.elemente,
        "sicherheit": ergebnis.sicherheit,
        "sicherheit_werkstoff": ergebnis.sicherheit_werkstoff,
        "sekunden": ergebnis.sekunden,
        "sicherheiten": list(ergebnis.sicherheiten),
        "grenzen": [_grenze_als_daten(g) for g in ergebnis.grenzen],
    }
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps(daten, indent=1, ensure_ascii=False), encoding="utf-8")
    return ziel


def lies_analyse(pfad: str | Path) -> Analyseergebnis:
    """Liest eine geschriebene Schnellanalyse.

    Raises:
        FileNotFoundError: wenn es die Datei nicht gibt.
        ValueError: bei kaputtem JSON, fremder Version oder einem fehlenden Feld (mit Namen).
    """
    p = Path(pfad)
    if not p.is_file():
        raise FileNotFoundError(f"Die Schnellanalyse '{p}' gibt es nicht.")
    try:
        daten = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as fehler:
        raise ValueError(
            f"Die Schnellanalyse '{p.name}' ist kein gültiges JSON: {fehler}"
        ) from fehler
    version = daten.get("version") if isinstance(daten, dict) else None
    if version == 1:
        raise ValueError(
            f"Die Schnellanalyse '{p.name}' stammt aus Version 1 ohne Prüfung der "
            "Lastanbindung im binarisierten Modell. Bitte die Schnellanalyse erneut rechnen."
        )
    if version != VERSION:
        raise ValueError(
            f"Die Schnellanalyse '{p.name}' hat die Version {version!r}, erwartet wird {VERSION}."
        )
    try:
        return Analyseergebnis(
            haltegrenze=_grenze_aus_daten(daten["haltegrenze"]),
            auslastung_voll=float(daten["auslastung_voll"]),
            stuetzpunkte=tuple(
                Stuetzpunkt(float(r), None if w is None else float(w))
                for r, w in daten["stuetzpunkte"]
            ),
            voxelkante_mm=float(daten["voxelkante_mm"]),
            elemente=int(daten["elemente"]),
            sicherheit=float(daten["sicherheit"]),
            sekunden=float(daten["sekunden"]),
            auslastung_voll_gitter_mm=float(daten["auslastung_voll_gitter_mm"]),
            sicherheiten=tuple(float(s) for s in daten["sicherheiten"]),
            grenzen=tuple(_grenze_aus_daten(g) for g in daten["grenzen"]),
            sicherheit_werkstoff=float(daten["sicherheit_werkstoff"]),
            schluessel=str(daten["schluessel"]),
            erstellt=str(daten["erstellt"]),
        )
    except KeyError as fehler:
        raise ValueError(
            f"In der Schnellanalyse '{p.name}' fehlt das Feld {fehler.args[0]}."
        ) from fehler
