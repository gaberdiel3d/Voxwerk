# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lesbare Namen für die Projektübersicht: „Kraft 4 · 250 N“ statt „kraft4“ (Nutzer, 27.12.2026).

Nur Anzeige: In der Projektdatei, im Bericht und in Meldungen bleibt der gespeicherte Name.
"""

from __future__ import annotations

import re

import numpy as np

from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.lagerung import NAMEN, gleitachse, vorwahl_von
from voxwerk.ui.lasten import Zeile
from voxwerk.ui.sprache import uebersetze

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
"""Was das Fenster als Namen vorschlägt (`_freier_name`), und wie es in der Übersicht steht."""

_VERGEBEN = re.compile(rf"({'|'.join(VERGEBENE)})(\d+)")

NACHKOMMASTELLEN = 2


def anzeigename(name: str) -> str:
    """Ein vom Programm vergebener Name in Worten; ein eigener Name bleibt, wie er ist."""
    treffer = _VERGEBEN.fullmatch(name)
    if treffer is None:
        return name
    return f"{uebersetze(VERGEBENE[treffer[1]])} {treffer[2]}"


def beschriftung(zeile: Zeile, einheiten: eh.Einheitenwahl) -> str:
    """Name und wichtigster Wert eines Eintrags."""
    return _mit_wert(anzeigename(zeile.name), _wert(zeile, einheiten))


def zonenname(zone: Zeile, besitzer: str, einheiten: eh.Einheitenwahl) -> str:
    """Ein Schutzbereich unter seinem Lager oder seiner Kraft (`<besitzer>_zone<n>`)."""
    nummer = zone.name.removeprefix(f"{besitzer}_zone")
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
