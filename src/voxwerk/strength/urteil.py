# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was "hält" heisst -- abgestuft nach dem, was die Kennwerte hergeben.

## Warum es das gibt

Im Bericht stand ein nacktes "hält", entschieden mit dem mittleren
Materialwert. Bei `datenqualitaet: 1` -- angesetzte Werte, nicht
gemessene -- ist das keine konservative Aussage, sondern eine Zusage,
die niemand decken kann. Aufgefallen bei einer Durchsicht von aussen
(24.10.2026).

## Was sich **nicht** aendert

Das Kriterium. Das Konzept legt fest: entschieden wird mit der
mittleren Stufe, gewarnt mit der niedrigen. Daran zu drehen waere eine
Konzeptabweichung und braucht Messungen, keine Meinung.

Geaendert wird nur, **was dasteht**. Das kostet nichts: Alle drei
Materialstufen werden ohnehin gerechnet, und die Datenqualitaet steht
im Profil. Die Zahlen lagen also schon vor -- nur zusammengefasst
wurden sie zu einem Wort, das mehr versprach als sie hergeben.
"""

from __future__ import annotations

from typing import Any

from voxwerk.strength.pruefung import GRENZE

UEBERSCHRITTEN = "überschritten"
"""Der mittlere Materialwert reisst die Grenze. Das ist das Urteil."""

ABHAENGIG = "eingehalten, hängt an der Materialstreuung"
"""Mit dem mittleren Wert haelt es, mit dem niedrigen nicht mehr."""

MIT_UNGUENSTIGEN = "eingehalten, auch mit ungünstigen Werten"
"""Die staerkste Aussage, die dieses Programm machen kann."""

EINGEHALTEN = "Grenze eingehalten -- keine belastbare Festigkeitsaussage"
"""Die Zahlen halten, aber die Kennwerte sind angesetzt, nicht gemessen."""

#: Was die drei Stufen von `datenqualitaet` bedeuten, in einem Satz.
HERKUNFT: dict[int, str] = {
    1: (
        "Die Kennwerte sind **angesetzt**, nicht gemessen -- aus einer Materialklasse "
        "abgeleitet oder geschätzt. Eine Festigkeitsaussage ist damit nicht belastbar, "
        "egal wie die Zahlen aussehen. Was fehlt, sind Zugproben aus dem eigenen "
        "Drucker mit den eigenen Einstellungen."
    ),
    2: (
        "Die Kennwerte sind aus Herstellerangaben **abgeleitet**: Ein Teil ist gemessen, "
        "der Rest über die Materialklasse ergänzt. Das Probenprofil im Werkstoffabschnitt "
        "sagt, welche Angaben das waren."
    ),
    3: "",
}


def festigkeitsurteil(pruefung: Any, profil: Any) -> tuple[str, str]:
    """Das Urteil in einem Wort und seine Begruendung.

    Args:
        pruefung: Die Festigkeitspruefung -- gebraucht wird `bereich`,
            also die Auslastung mit niedrigem, mittlerem und hohem
            Materialwert.
        profil: Das Werkstoffprofil -- gebraucht wird `datenqualitaet`.

    Returns:
        (Wort, Begruendung). Das Wort ist eine der vier Konstanten
        dieses Moduls.

    Raises:
        ValueError: bei einer unbekannten Datenqualitaet. Sie still als
            "gemessen" zu behandeln waere die gefaehrlichste Richtung.
    """
    qualitaet = int(getattr(profil, "datenqualitaet", 0))
    if qualitaet not in HERKUNFT:
        raise ValueError(
            f"Unbekannte datenqualitaet {qualitaet}. Erlaubt sind 1 (angesetzt), "
            "2 (abgeleitet) und 3 (gemessen)."
        )
    niedrig, mittel, _hoch = pruefung.bereich
    vorbehalt = HERKUNFT[qualitaet]
    if getattr(profil, "ist_isotrop", False):
        # Isotroper Modus: kein Drucker, keine Druckeinstellungen.
        vorbehalt = vorbehalt.replace(
            "aus dem eigenen Drucker mit den eigenen Einstellungen", "vom eigenen Werkstoff"
        )

    if mittel > GRENZE:
        # **Schlechte Daten machen aus einem Riss keine Unsicherheit.**
        # Wenn schon der mittlere Wert die Grenze sprengt, ist das die
        # Aussage -- der Vorbehalt kommt hinten dran, nicht statt ihrer.
        grund = (
            f"Die Auslastung {_z(mittel)} liegt über der Grenze 1,0, entschieden mit dem "
            "mittleren Materialwert."
        )
        return UEBERSCHRITTEN, _mit(grund, vorbehalt)

    if qualitaet == 1:
        grund = f"Die Auslastung {_z(mittel)} liegt unter der Grenze 1,0."
        return EINGEHALTEN, _mit(grund, vorbehalt)

    if niedrig <= GRENZE:
        grund = (
            f"Auch mit dem niedrigen Materialwert bleibt die Auslastung bei {_z(niedrig)} "
            "unter der Grenze 1,0. Die Streuung trägt das Urteil damit nicht."
        )
        return MIT_UNGUENSTIGEN, _mit(grund, vorbehalt)

    grund = (
        f"Mit dem mittleren Materialwert hält es ({_z(mittel)}), mit dem niedrigen nicht "
        f"mehr ({_z(niedrig)}). Ob das Bauteil hält, entscheidet damit die Streuung des "
        "Werkstoffs -- nicht die Rechnung."
    )
    return ABHAENGIG, _mit(grund, vorbehalt)


def _z(wert: float) -> str:
    from voxwerk.ui.zahlen import zahl

    return zahl(wert, 3)


def _mit(grund: str, vorbehalt: str) -> str:
    return f"{grund} {vorbehalt}".strip() if vorbehalt else grund
