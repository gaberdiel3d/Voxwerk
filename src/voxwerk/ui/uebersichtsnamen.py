# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lesbare Namen: „Kraft 4“, in der Übersicht mit Wert „Kraft 4 · 250 N“ (Nutzer, 27.12.2026).

Neue Einträge heißen von Anfang an so, in der Sprache des Programms (Nutzer, 01.01.2027). Ältere
Projekte tragen noch „kraft4“; die Übersicht zeigt jede dieser Formen in der jetzigen Sprache. In
der Projektdatei, im Bericht und in Meldungen bleibt der gespeicherte Name.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterable

import numpy as np

from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.bearbeiten import zonennummer
from voxwerk.ui.lagerung import NAMEN, gleitachse, vorwahl_von
from voxwerk.ui.lasten import Zeile
from voxwerk.ui.sprache import fassungen, uebersetze

VERGEBENE = {
    "kraft": "Kraft",
    "druck": "Druck",
    "moment": "Moment",
    "torsion": "Torsion",
    "punktmasse": "Punktmasse",
    "lager": "Lager",
    "feder": "Federlager",
    "geschuetzt": "Schutzbereich",
    "symmetrie": "Symmetrie",
    "beschleunigung": "Beschleunigung",
    "frequenzbereich": "Frequenzbereich",
}
"""Die Arten von Einträgen und das Wort in ihrem Namen (`neuer_name`)."""

_NUMMER = r"(\d+)(?:[._](\d+))?"
"""Die Nummer; mehrere Schutzbereiche aus einer Festlegung heißen 1.1, 1.2 (früher 1_1)."""

NACHKOMMASTELLEN = 2


def anzeigename(name: str) -> str:
    """Ein vom Programm vergebener Name in Worten; ein eigener Name bleibt, wie er ist."""
    for basis, wort in VERGEBENE.items():
        treffer = _muster(basis).fullmatch(name)
        if treffer is not None:
            stelle = f".{treffer[2]}" if treffer[2] else ""
            return f"{uebersetze(wort)} {treffer[1]}{stelle}"
    return name


@functools.cache
def _muster(basis: str) -> re.Pattern[str]:
    """Alle Formen eines vergebenen Namens: „kraft1“ (bis 0.12.0), „Kraft 1“, „Force 1“."""
    worte = "|".join(re.escape(w) for w in sorted(fassungen(VERGEBENE[basis])))
    return re.compile(rf"(?:{basis}|(?:{worte}) ){_NUMMER}", re.IGNORECASE)


def neuer_name(basis: str, belegt: Iterable[str]) -> str:
    """„Kraft 1“ in der jetzigen Sprache, mit der kleinsten Nummer, die noch frei ist.

    Jede Form eines Namens belegt seine Nummer, sonst stünden in der Übersicht zwei gleiche.
    """
    namen = list(belegt)
    wort = uebersetze(VERGEBENE[basis])
    nummern = {int(t[1]) for n in namen if (t := _muster(basis).fullmatch(n)) is not None}
    vorhanden = {n.casefold() for n in namen}
    n = 1
    while n in nummern or f"{wort} {n}".casefold() in vorhanden:
        n += 1
    return f"{wort} {n}"


def beschriftung(zeile: Zeile, einheiten: eh.Einheitenwahl) -> str:
    """Name und wichtigster Wert eines Eintrags."""
    return _mit_wert(anzeigename(zeile.name), _wert(zeile, einheiten))


def zonenname(zone: Zeile, besitzer: str, einheiten: eh.Einheitenwahl) -> str:
    """Ein Schutzbereich unter seinem Lager oder seiner Kraft (`zonen_zu`)."""
    nummer = zonennummer(besitzer, zone.name)
    return _mit_wert(f"{uebersetze('Schutzbereich')} {nummer}".rstrip(), _wert(zone, einheiten))


def _mit_wert(name: str, wert: str) -> str:
    return f"{name} · {wert}" if wert else name


def _wert(zeile: Zeile, einheiten: eh.Einheitenwahl) -> str:
    def mit_einheit(intern: float, groesse: str) -> str:
        einheit = einheiten.einheit(groesse)
        return f"{_knapp(eh.nach_anzeige(intern, einheit))} {einheit.name}"

    if zeile.art == "lager":
        vorwahl = vorwahl_von(
            zeile.richtungen, zeile.ist_bohrungslager, gleitachse(zeile.quelle.auswahlen)
        )
        return uebersetze(NAMEN[vorwahl])
    if zeile.ist_zone:
        # Beim vollen Zylinder ist die Zahl ein Radius (`OFFSET_BEDEUTUNG`), keine Dicke.
        if zeile.offset_mm is None or zeile.quelle.auswahl.art == "zylinder":
            return ""
        return mit_einheit(zeile.offset_mm, "laenge")
    if not zeile.ist_kraft:
        return ""
    if zeile.masse_g is not None:
        return mit_einheit(zeile.masse_g * eh.GRAMM_IN_T, "masse")
    werte = (
        (_betrag(zeile.kraft_N), "kraft"),
        (zeile.druck_MPa, "spannung"),
        (_betrag(zeile.moment_Nmm), "moment"),
        (zeile.torsion_Nmm, "moment"),
    )
    return " + ".join(mit_einheit(wert, groesse) for wert, groesse in werte if wert)


def _betrag(vektor: np.ndarray | None) -> float:
    return 0.0 if vektor is None else float(np.linalg.norm(vektor))


def _knapp(wert: float) -> str:
    """Höchstens zwei Nachkommastellen ohne Nullen am Ende; kleine Werte mit drei Ziffern."""
    if wert and abs(wert) < 1.0:
        return zahlen.kurz(float(f"{wert:.3g}"))
    text = f"{wert:.{NACHKOMMASTELLEN}f}".rstrip("0").rstrip(".")
    return text.replace(".", zahlen.dezimal())
