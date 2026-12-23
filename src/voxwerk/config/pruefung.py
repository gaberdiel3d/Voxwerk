# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Gemeinsame Helfer zum Pruefen gelesener YAML-Daten.

Konzept, "Regeln fuer die Numerik": "Keine stillen Annahmen bei Nutzereingaben:
Fehlende oder widersprüchliche Angaben fuehren zu einer klaren Meldung und zu
Abbruch, nicht zu einem Standardwert."

Jede Meldung nennt das Feld und den Ort, damit man weiss, wo man nachsehen
muss -- das Konzept verlangt ausdruecklich "eine Meldung mit Feldnamen".
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from voxwerk.core.problem import STUETZMODI


def lies_yaml(pfad: Path) -> dict[str, Any]:
    """Liest eine YAML-Datei und prueft, dass oben eine Zuordnung steht."""
    if not pfad.is_file():
        raise ValueError(f"Die Datei '{pfad}' gibt es nicht.")
    try:
        inhalt = yaml.safe_load(pfad.read_text(encoding="utf-8"))
    except yaml.YAMLError as fehler:
        raise ValueError(f"Die Datei '{pfad}' ist kein gültiges YAML: {fehler}") from fehler
    if not isinstance(inhalt, dict):
        raise ValueError(
            f"Die Datei '{pfad}' muss oben eine Zuordnung von Feldern enthalten, gelesen "
            f"wurde {type(inhalt).__name__}."
        )
    return inhalt


def pruefe_felder(daten: dict[str, Any], bekannt: tuple[str, ...], wo: str) -> None:
    """Meldet unbekannte Felder.

    Konzept, Pruefregeln: "unbekannte Felder werden gemeldet". Ein Tippfehler
    im Feldnamen wuerde sonst dazu fuehren, dass der Wert stillschweigend
    ignoriert und mit etwas anderem gerechnet wird.
    """
    unbekannt = sorted(set(daten) - set(bekannt))
    if unbekannt:
        raise ValueError(
            f"Unbekannte Felder in {wo}: {', '.join(unbekannt)}. "
            f"Erlaubt sind: {', '.join(sorted(bekannt))}."
        )


GLAETTUNG_STANDARD = 10
"""Voreinstellung der Taubin-Schritte; dieselbe Zahl wie `postprocess.netz.GLAETTUNGSSCHRITTE`
(ein Test hält sie gleich). Hier steht sie, weil `config` nichts aus `postprocess` importiert."""

GLAETTUNG_MAX = 50
"""Obergrenze der Taubin-Schritte. [A] -- gewählt, nicht gemessen: Darüber verschiebt die Glättung
dünne Stege und Kanten spürbar, ohne dass das Netz noch glatter wird."""


def lies_glaettungsschritte(experte: dict[str, Any]) -> tuple[int, bool]:
    """Die Zahl der Taubin-Schritte aus `experte.glaettungsschritte` (Roadmap 1.3).

    Returns:
        ``(Schritte, war_voreinstellung)``. Fehlt die Angabe, gilt `GLAETTUNG_STANDARD` und der
        zweite Wert ist True (der Bericht sagt es).

    Raises:
        ValueError: bei etwas anderem als einer ganzen Zahl von 0 bis `GLAETTUNG_MAX`.
    """
    if "glaettungsschritte" not in experte:
        return GLAETTUNG_STANDARD, True
    wert = experte["glaettungsschritte"]
    if isinstance(wert, bool) or not isinstance(wert, int) or wert < 0:
        raise ValueError(
            "Das Feld 'experte.glaettungsschritte' muss eine ganze Zahl ab 0 sein, angegeben ist "
            f"{wert!r}."
        )
    if wert > GLAETTUNG_MAX:
        raise ValueError(
            f"Das Feld 'experte.glaettungsschritte' darf höchstens {GLAETTUNG_MAX} sein, "
            f"angegeben ist {wert}."
        )
    return wert, False


RESONANZEN_STANDARD = 6
"""So viele Resonanzfrequenzen schlägt das Fenster vor (Nutzer, 22.12.2026)."""

RESONANZEN_MAX = 20
"""Obergrenze der Anzahl; je Frequenz kommen etwa vier Lösungen am Netz dazu."""


RESONANZ_BIS_STANDARD_HZ = 500.0
"""So weit sucht das Fenster, wenn statt der Anzahl eine Frequenz gilt (30.000 U/min)."""

RESONANZ_BIS_MAX_HZ = 100_000.0


def pruefe_resonanz_bis(bis_Hz: Any, anzahl: int = 0) -> float:
    """Die Frequenz, bis zu der alle Resonanzfrequenzen gesucht werden; 0: keine solche Grenze.

    Raises:
        ValueError: außerhalb von 0 bis `RESONANZ_BIS_MAX_HZ` oder zusammen mit einer Anzahl.
    """
    if (
        isinstance(bis_Hz, bool)
        or not isinstance(bis_Hz, int | float)
        or not 0.0 <= bis_Hz <= RESONANZ_BIS_MAX_HZ
    ):
        raise ValueError(
            "Die Frequenzgrenze der Resonanzfrequenzen ('resonanz_bis_Hz') muss eine Zahl von 0 "
            f"bis {RESONANZ_BIS_MAX_HZ:g} sein, angegeben ist {bis_Hz!r}."
        )
    if bis_Hz and anzahl:
        raise ValueError(
            "Für die Resonanzfrequenzen gilt entweder eine Anzahl ('resonanzfrequenzen') oder eine "
            "Grenze ('resonanz_bis_Hz'), nicht beides."
        )
    return float(bis_Hz)


def pruefe_resonanzen(anzahl: Any) -> int:
    """Die Anzahl der Resonanzfrequenzen, 0 (keine) bis `RESONANZEN_MAX`.

    Raises:
        ValueError: bei etwas anderem als einer ganzen Zahl in diesem Bereich.
    """
    if isinstance(anzahl, bool) or not isinstance(anzahl, int) or not 0 <= anzahl <= RESONANZEN_MAX:
        raise ValueError(
            "Die Anzahl der Resonanzfrequenzen ('resonanzfrequenzen') muss eine ganze Zahl von 0 "
            f"bis {RESONANZEN_MAX} sein, angegeben ist {anzahl!r}."
        )
    return anzahl


FELDGLAETTUNG_STANDARD = 1.5
"""Voreinstellung der Feldglättung in Voxelkanten; dieselbe Zahl wie
`postprocess.netz.FELDGLAETTUNG_VOXEL` (ein Test hält sie gleich). Entscheidung des Nutzers
28.11.2026 nach Bildern."""

FELDGLAETTUNG_MAX = 3.0
"""Obergrenze der Feldglättung in Voxelkanten. [A] -- gewählt, nicht gemessen: Gemessen sind 0, 1,0
und 1,5 (`docs/arbeitsstand.md`, 28.11.2026); darüber verlieren dünne Stege ihre Form."""


def lies_feldglaettung(experte: dict[str, Any]) -> tuple[float, bool]:
    """Die Breite der Feldglättung aus `experte.feldglaettung_voxel`, in Voxelkanten.

    Returns:
        ``(Breite, war_voreinstellung)``. Fehlt die Angabe, gilt `FELDGLAETTUNG_STANDARD` und der
        zweite Wert ist True (der Bericht sagt es).

    Raises:
        ValueError: bei etwas anderem als einer Zahl von 0 bis `FELDGLAETTUNG_MAX`.
    """
    if "feldglaettung_voxel" not in experte:
        return FELDGLAETTUNG_STANDARD, True
    wert = experte["feldglaettung_voxel"]
    if (
        isinstance(wert, bool)
        or not isinstance(wert, int | float)
        or not math.isfinite(wert)
        or wert < 0
    ):
        raise ValueError(
            "Das Feld 'experte.feldglaettung_voxel' muss eine Zahl ab 0 sein, angegeben ist "
            f"{wert!r}."
        )
    if wert > FELDGLAETTUNG_MAX:
        raise ValueError(
            f"Das Feld 'experte.feldglaettung_voxel' darf höchstens {FELDGLAETTUNG_MAX:g} sein, "
            f"angegeben ist {wert:g}."
        )
    return float(wert), False


def lies_haken(daten: dict[str, Any], wo: str) -> tuple[bool, bool, bool]:
    """Die Haken `bruecke_aktiv` und `support_aktiv` eines Druckerabschnitts.

    Beide fehlen: Migrationsregel, beide gelten als an (wie vor den Haken); der
    dritte Wert ist dann True und der Hinweis erscheint. Nur einer fehlt oder
    ein Wert ist kein Wahrheitswert: Fehler.

    Returns:
        (bruecke_aktiv, support_aktiv, haken_fehlten)
    """
    namen = ("bruecke_aktiv", "support_aktiv")
    vorhanden = [n for n in namen if n in daten]
    if not vorhanden:
        return True, True, True
    for n in namen:
        if n not in daten:
            raise ValueError(
                f"Das Feld '{n}' fehlt in {wo}. Die beiden Haken 'bruecke_aktiv' und "
                "'support_aktiv' stehen immer zusammen (true oder false)."
            )
        if not isinstance(daten[n], bool):
            raise ValueError(
                f"Das Feld '{n}' in {wo} muss true oder false sein, angegeben ist {daten[n]!r}."
            )
    return bool(daten["bruecke_aktiv"]), bool(daten["support_aktiv"]), False


def lies_stuetzvorgaben(daten: dict[str, Any], wo: str) -> tuple[bool, bool, bool, str | None]:
    """Neuer Modus mit optionaler Brückenvorgabe, sonst die unveränderte alte Leseregel."""
    if "stuetzmodus" not in daten:
        bruecke, support, fehlten = lies_haken(daten, wo)
        return bruecke, support, fehlten, None

    modus = daten["stuetzmodus"]
    if not isinstance(modus, str) or modus not in STUETZMODI:
        raise ValueError(
            f"Ungültiger 'stuetzmodus' in {wo}: {modus!r}. Erlaubt: {', '.join(STUETZMODI)}."
        )
    bruecke = daten.get("bruecke_aktiv", True)
    if not isinstance(bruecke, bool):
        raise ValueError(f"Das Feld 'bruecke_aktiv' in {wo} muss true oder false sein.")
    aktiv = modus != "unbeschraenkt"
    if "support_aktiv" in daten and daten["support_aktiv"] is not aktiv:
        raise ValueError(f"'support_aktiv' widerspricht dem 'stuetzmodus' in {wo}.")
    return bruecke, aktiv, False, modus


def lies_haken_mindestdicke(daten: dict[str, Any], wo: str) -> tuple[bool, bool]:
    """Der Haken `mindestdicke_aktiv` eines Druckerabschnitts.

    Getrennt von `lies_haken`: Brücke und Support stehen immer zusammen, der Haken
    Mindestdicke kam später (14.11.2026). Dateien von dazwischen haben die beiden ersten und
    nicht diesen; sie zusammenzuzwingen machte diese Dateien unlesbar.

    Fehlt er: Migrationsregel, er gilt als an (wie vor dem Haken); der zweite Wert ist dann
    True und der Hinweis erscheint. Kein Wahrheitswert: Fehler.

    Returns:
        (mindestdicke_aktiv, haken_fehlte)
    """
    feld = "mindestdicke_aktiv"
    if feld not in daten:
        return True, True
    if not isinstance(daten[feld], bool):
        raise ValueError(
            f"Das Feld '{feld}' in {wo} muss true oder false sein, angegeben ist {daten[feld]!r}."
        )
    return bool(daten[feld]), False


MINDESTDICKE_FELDER = ("min_durchmesser_xy_mm", "wandzahl", "wandbreite_mm")
"""Die Felder, aus denen die Mindestdicke stammt (direkt oder Wandzahl mit Wandbreite)."""


def ohne_mindestdicke(daten: dict[str, Any], mindestdicke_aktiv: bool) -> bool:
    """True, wenn die Mindestdicke fehlen darf und fehlt: Haken aus und keines ihrer Felder.

    Dann gilt `min_durchmesser_xy_mm = 0.0` ("nicht angegeben", siehe
    `DruckerVorgaben.mindestdicke_angegeben`). Bei Haken an bleibt das Fehlen ein Fehler; den
    meldet der jeweilige Leser wie bisher.
    """
    return not mindestdicke_aktiv and not any(f in daten for f in MINDESTDICKE_FELDER)


def zahl(daten: dict[str, Any], feld: str, wo: str, pflicht: bool = True) -> float | None:
    """Holt eine endliche Zahl. Wahrheitswerte gelten nicht als Zahl."""
    if feld not in daten:
        if pflicht:
            raise ValueError(f"Das Feld '{feld}' fehlt in {wo}.")
        return None
    wert = daten[feld]
    if isinstance(wert, bool) or not isinstance(wert, int | float):
        raise ValueError(
            f"Das Feld '{feld}' in {wo} muss eine Zahl sein, angegeben ist "
            f"{wert!r} ({type(wert).__name__})."
        )
    if not math.isfinite(float(wert)):
        raise ValueError(f"Das Feld '{feld}' in {wo} ist keine endliche Zahl.")
    return float(wert)


def positive_zahl(daten: dict[str, Any], feld: str, wo: str) -> float:
    """Konzept, Pruefregeln: "Alle Masse positiv"."""
    wert = zahl(daten, feld, wo)
    assert wert is not None
    if wert <= 0.0:
        raise ValueError(f"Das Feld '{feld}' in {wo} muss positiv sein, angegeben ist {wert}.")
    return wert


def vektor(daten: dict[str, Any], feld: str, wo: str) -> np.ndarray:
    """Holt eine Liste aus genau drei Zahlen."""
    if feld not in daten:
        raise ValueError(f"Das Feld '{feld}' fehlt in {wo}.")
    wert = daten[feld]
    if not isinstance(wert, list | tuple) or len(wert) != 3:
        raise ValueError(
            f"Das Feld '{feld}' in {wo} muss eine Liste aus drei Zahlen sein, angegeben ist "
            f"{wert!r}."
        )
    for einzeln in wert:
        if isinstance(einzeln, bool) or not isinstance(einzeln, int | float):
            raise ValueError(f"Das Feld '{feld}' in {wo} enthält etwas, das keine Zahl ist.")
    werte = np.array(wert, dtype=np.float64)
    if not np.all(np.isfinite(werte)):
        raise ValueError(f"Das Feld '{feld}' in {wo} enthält Werte, die keine Zahlen sind.")
    return werte


def abschnitt(daten: dict[str, Any], feld: str, wo: str) -> dict[str, Any]:
    """Holt einen Unterabschnitt."""
    if feld not in daten:
        raise ValueError(f"Der Abschnitt '{feld}' fehlt in {wo}.")
    wert = daten[feld]
    if not isinstance(wert, dict):
        raise ValueError(
            f"Der Abschnitt '{feld}' in {wo} muss eine Zuordnung sein, angegeben ist "
            f"{type(wert).__name__}."
        )
    return wert


def liste(daten: dict[str, Any], feld: str, wo: str) -> list[Any]:
    """Holt eine Liste."""
    if feld not in daten:
        raise ValueError(f"Die Liste '{feld}' fehlt in {wo}.")
    wert = daten[feld]
    if not isinstance(wert, list):
        raise ValueError(
            f"'{feld}' in {wo} muss eine Liste sein, angegeben ist {type(wert).__name__}."
        )
    return wert


def name_von(daten: dict[str, Any], wo: str) -> str:
    """Holt das Feld 'name'. Namen erscheinen in Fehlermeldungen und im Bericht."""
    if "name" not in daten:
        raise ValueError(f"Das Feld 'name' fehlt in {wo}. Namen stehen in Fehlermeldungen.")
    wert = daten["name"]
    if not isinstance(wert, str) or not wert.strip():
        raise ValueError(f"Das Feld 'name' in {wo} muss ein nicht leerer Text sein.")
    return wert


def pruefe_namen_eindeutig(namen: list[str], wo: str) -> None:
    """Doppelte Namen machen Fehlermeldungen unbrauchbar."""
    doppelt = sorted({n for n in namen if namen.count(n) > 1})
    if doppelt:
        raise ValueError(
            f"Doppelte Namen in {wo}: {', '.join(doppelt)}. Namen müssen eindeutig sein, "
            "sonst sind Meldungen und Berichtszeilen nicht zuzuordnen."
        )
