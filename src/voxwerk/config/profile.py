# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Druckerprofile aus YAML, und die Listen fuer die Auswahlmenues.

Konzept, "Oberflaeche": "Material und Druckerprofil sind Auswahlmenues
(Dropdown) mit gespeicherten Profilen, deren Werte sich ueberschreiben lassen
(beim Material auch der Sicherheitsfaktor)."

**Materialprofile gibt es seit M4** (`materials/`, gelesen von
`config/material.py`). **Druckerprofile gab es nicht** -- die Druckerwerte
standen nur einzeln im Abschnitt `druck:` der Konfigurationsdatei. Fuer ein
Auswahlmenue braucht es beides: einen Ort, an dem die Profile liegen
(`printers/`), und eine Liste dessen, was dort liegt.

`liste_profilnamen` dient **beiden** Menues. Sie liest keine Profile, sondern
nur die Dateinamen -- ein Menue soll sich oeffnen lassen, auch wenn eine der
Dateien kaputt ist; der Fehler kommt dann beim Auswaehlen und nennt die
Datei.

Die Pruefung der Werte selbst steht nicht hier, sondern in `DruckerVorgaben`.
Zwei Fassungen derselben Pruefung waeren zwei Fassungen zum Auseinanderlaufen
(Lektion 27), und die Konfigurationsdatei soll dieselben Meldungen geben wie
das Profil.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from voxwerk.config.pruefung import (
    lies_haken_mindestdicke,
    lies_stuetzvorgaben,
    lies_yaml,
    ohne_mindestdicke,
    pruefe_felder,
    zahl,
)
from voxwerk.core import DruckerVorgaben

PFLICHTFELDER = (
    "name",
    "schichthoehe_mm",
    "ueberhangwinkel_grad",
    "bruecken_laenge_mm",
)
MINDESTDICKE = "min_durchmesser_xy_mm"
"""Pflicht, außer bei `mindestdicke_aktiv: false` (dann darf es fehlen)."""
OPTIONALE_FELDER = ("bruecke_aktiv", "support_aktiv", "stuetzmodus", "mindestdicke_aktiv")


@dataclass(frozen=True)
class Druckerprofil:
    """Ein gespeicherter Satz Druckereingaben samt seinem Anzeigenamen."""

    name: str
    vorgaben: DruckerVorgaben


def druckerprofil_aus_daten(daten: dict[str, Any], wo: str = "dem Druckerprofil") -> Druckerprofil:
    """Baut ein geprueftes Druckerprofil aus bereits gelesenen Daten."""
    pruefe_felder(daten, PFLICHTFELDER + (MINDESTDICKE,) + OPTIONALE_FELDER, wo)
    mindestdicke_aktiv, mindestdicke_fehlte = lies_haken_mindestdicke(daten, wo)
    ohne = ohne_mindestdicke(daten, mindestdicke_aktiv)
    for feld in PFLICHTFELDER + (() if ohne else (MINDESTDICKE,)):
        if feld not in daten:
            raise ValueError(f"Das Feld '{feld}' fehlt in {wo}.")

    name = daten["name"]
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"Das Feld 'name' in {wo} muss ein nicht leerer Text sein.")

    bruecke_aktiv, support_aktiv, haken_fehlten, stuetzmodus = lies_stuetzvorgaben(daten, wo)
    return Druckerprofil(
        name=name.strip(),
        vorgaben=DruckerVorgaben(
            schichthoehe_mm=zahl(daten, "schichthoehe_mm", wo),
            ueberhangwinkel_grad=zahl(daten, "ueberhangwinkel_grad", wo),
            bruecken_laenge_mm=zahl(daten, "bruecken_laenge_mm", wo),
            min_durchmesser_xy_mm=0.0 if ohne else zahl(daten, MINDESTDICKE, wo),
            bruecke_aktiv=bruecke_aktiv,
            support_aktiv=support_aktiv,
            stuetzmodus=stuetzmodus,
            haken_fehlten=haken_fehlten,
            mindestdicke_aktiv=mindestdicke_aktiv,
            mindestdicke_haken_fehlte=mindestdicke_fehlte,
        ),
    )


def lies_druckerprofil(pfad: str | Path) -> Druckerprofil:
    """Liest ein Druckerprofil aus einer YAML-Datei."""
    pfad = Path(pfad)
    return druckerprofil_aus_daten(lies_yaml(pfad), f"'{pfad}'")


def finde_druckerprofil(name: str, ordner: str | Path) -> Druckerprofil:
    """Sucht ein Druckerprofil nach Dateinamen im Druckerordner.

    Raises:
        ValueError: wenn es den Ordner oder die Datei nicht gibt. Die Meldung
            nennt, was da ist.
    """
    ordner = Path(ordner)
    if not ordner.is_dir():
        raise ValueError(f"Den Druckerordner '{ordner}' gibt es nicht.")
    for endung in (".yaml", ".yml"):
        kandidat = ordner / f"{name}{endung}"
        if kandidat.is_file():
            return lies_druckerprofil(kandidat)
    vorhanden = liste_profilnamen(ordner)
    raise ValueError(
        f"Das Druckerprofil '{name}' gibt es in '{ordner}' nicht. "
        + (f"Vorhanden sind: {', '.join(vorhanden)}." if vorhanden else "Der Ordner ist leer.")
    )


def liste_profilnamen(ordner: str | Path) -> tuple[str, ...]:
    """Die Dateinamen ohne Endung, sortiert -- fuer ein Auswahlmenue.

    Dient den Menues fuer Material **und** Drucker; beide zeigen dasselbe,
    naemlich was in ihrem Ordner liegt.

    Gelesen wird nichts. Ein Menue soll sich oeffnen lassen, auch wenn eine
    der Dateien kaputt ist -- der Fehler kommt dann beim Auswaehlen und nennt
    die Datei. Ein **leerer** Ordner ist kein Fehler (der Nutzer darf seine
    Profile loeschen), ein **fehlender** schon.

    Raises:
        ValueError: wenn es den Ordner nicht gibt.
    """
    ordner = Path(ordner)
    if not ordner.is_dir():
        raise ValueError(f"Den Profilordner '{ordner}' gibt es nicht.")
    return tuple(sorted(p.stem for p in ordner.glob("*.y*ml")))
