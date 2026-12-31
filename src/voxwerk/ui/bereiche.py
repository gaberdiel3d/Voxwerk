# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Aus angeklickten Flächen geschützte Bereiche: zusammenhängende gemeinsam, andere einzeln.

Zusammenhängende Flächen rund um eine Achse (Sechskant mit Fase und Boden, Senkung mit Bohrung)
ergeben **einen** Bereich (`geometry_in/vertiefung.py`, Nutzer, 30.12.2026). Alles andere bleibt,
wie es war: je Fläche ein Bereich aus `ui/klick.py`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

import numpy as np

from voxwerk.config.lesen import AuswahlAngabe
from voxwerk.geometry_in.vertiefung import (
    Flaeche,
    Vertiefung,
    vertiefung_aus_flaechen,
    vertiefung_aus_kreisen,
    zusammenhaengende,
)
from voxwerk.ui.flaechen import Ebenenfund, Flaechenstueckfund, Kegelfund, Zylinderfund
from voxwerk.ui.klick import wandung_aus_fund, zone_aus_ebene

Verlaengerung = tuple[float, float]
"""Um wie viel ein Bereich länger ist als seine Flächen: in Richtung der Achse und dagegen."""

OHNE: Verlaengerung = (0.0, 0.0)

ENDNAMEN = ("Seite 1", "Seite 2")
"""Die beiden Enden eines Bereichs, in den Feldern „Verlängern“ und im Bild."""


def zone_aus_fund(system, fund, offset_mm: float, seite: str, weiter: Verlaengerung = OHNE):
    """Der Bereich zu einer einzelnen Fläche: Wandung um eine Bohrung, sonst Quader.

    Raises:
        ValueError: wenn unter dem Klick weder Bohrung noch ebene Fläche liegt.
    """
    if isinstance(fund, Zylinderfund | Kegelfund) and weiter != OHNE:
        wandung_aus_fund(system, fund, wandstaerke_mm=offset_mm)  # lehnt kegelige Zapfen ab
        radien = (
            (fund.radius_mm, fund.radius_mm)
            if isinstance(fund, Zylinderfund)
            else (fund.radius_anfang_mm, fund.radius_ende_mm)
        )
        zone = vertiefung_aus_kreisen(
            system.punkt_zurueck(np.asarray(fund.mittelpunkt_mm, dtype=float)),
            system.richtung_zurueck(np.asarray(fund.achse, dtype=float)),
            float(fund.laenge_mm),
            (float(radien[0]), float(radien[1])),
        )
        return angepasst(_als_angabe(zone), offset_mm, weiter)
    if isinstance(fund, Zylinderfund | Kegelfund | Flaechenstueckfund):
        return wandung_aus_fund(system, fund, wandstaerke_mm=offset_mm)
    if isinstance(fund, Ebenenfund):
        return zone_aus_ebene(system, fund, offset_mm=offset_mm, seite=seite)
    raise ValueError(
        "Unter dem Klick liegt weder eine Zylinder- oder Kegelfläche noch eine ebene "
        "Fläche, aus der sich ein Bereich ableiten ließe. Klicke auf die Wandung einer "
        "Bohrung, auf eine Senkung oder auf eine ebene Fläche."
    )


def angepasst(angabe: AuswahlAngabe, offset_mm: float, weiter: Verlaengerung) -> AuswahlAngabe:
    """Ein gemeinsamer Bereich mit anderem Offset und anderer Verlängerung."""
    werte = {
        **angabe.werte,
        "offset_mm": float(offset_mm),
        "verlaengern_vor_mm": float(weiter[0]),
        "verlaengern_zurueck_mm": float(weiter[1]),
    }
    return replace(angabe, werte=werte)


def verlaengerung_von(angabe: AuswahlAngabe) -> Verlaengerung:
    if angabe.art != "vertiefung":
        return OHNE
    return (
        float(angabe.werte["verlaengern_vor_mm"]),
        float(angabe.werte["verlaengern_zurueck_mm"]),
    )


def achsname(achsen: Sequence[np.ndarray]) -> str | None:
    """Die CAD-Achse, der alle Bereiche folgen (die nächste, wenn sie schräg stehen); `None`, wenn
    sie in verschiedene Richtungen zeigen oder es keine gibt."""
    if not achsen:
        return None
    a = np.asarray(achsen, dtype=float)
    a = a / np.linalg.norm(a, axis=1)[:, None]
    if np.min(np.abs(a @ a[0])) < 0.999:
        return None
    return "xyz"[int(np.argmax(np.abs(a[0])))]


def achse_des_funds(system, fund) -> np.ndarray | None:
    """Die Achse (CAD) einer Bohrung, eines Zapfens oder einer Senkung."""
    if not isinstance(fund, Zylinderfund | Kegelfund):
        return None
    return np.asarray(system.richtung_zurueck(np.asarray(fund.achse, dtype=float)))


def enden(angabe: AuswahlAngabe) -> tuple[np.ndarray, np.ndarray] | None:
    """Die Mitten (CAD) der beiden Enden eines Bereichs, in der Reihenfolge von `Verlaengerung`;
    `None` bei Formen ohne Längsachse."""
    w = angabe.werte
    if angabe.art not in ("vertiefung", "hohlzylinder", "zylinder", "hohlkegel"):
        return None
    achse = np.asarray(w["achse"], dtype=float)
    achse = achse / np.linalg.norm(achse)
    if achse[int(np.argmax(np.abs(achse)))] < 0.0:  # dieselbe Richtung wie in `_als_angabe`
        achse = -achse
    if angabe.art != "vertiefung":
        mitte = np.asarray(w["mittelpunkt_mm"], dtype=float)
        halb = 0.5 * float(w["laenge_mm"])
        return mitte + halb * achse, mitte - halb * achse
    punkte = np.asarray(w["eckpunkte_mm"], dtype=float).reshape(-1, 3)
    mitte = 0.5 * (punkte.min(axis=0) + punkte.max(axis=0))
    lagen = (punkte - mitte) @ achse
    vor, zurueck = verlaengerung_von(angabe)
    return mitte + (lagen.max() + vor) * achse, mitte + (lagen.min() - zurueck) * achse


def _als_angabe(zone: Vertiefung) -> AuswahlAngabe:
    """Die Angabe für die Datei; die Achse zeigt in die positive Richtung ihrer CAD-Achse."""
    zeichen = 1 if zone.achse[int(np.argmax(np.abs(zone.achse)))] > 0.0 else -1
    return AuswahlAngabe(
        "vertiefung",
        {
            "achse": zeichen * zone.achse,
            "eckpunkte_mm": zone.eckpunkte_mm,
            "abschnitte": zone.abschnitte,
            "boden": zeichen * zone.boden,
            "offset_mm": zone.offset_mm,
            "verlaengern_vor_mm": 0.0,
            "verlaengern_zurueck_mm": 0.0,
        },
    )


@dataclass(frozen=True)
class Bereichsplan:
    """Welche Stellen zusammen einen Bereich ergeben; Offset und Verlängerung kommen danach."""

    system: object
    funde: tuple
    gemeinsame: tuple[tuple[tuple[int, ...], AuswahlAngabe], ...]
    """Je gemeinsamem Bereich die Nummern seiner Stellen und seine Angabe."""

    def einzelne(self) -> list[int]:
        weg = {i for nummern, _a in self.gemeinsame for i in nummern}
        return [i for i in range(len(self.funde)) if i not in weg]

    def laengsachse(self) -> str | None:
        """Die CAD-Achse, längs der sich die Bereiche verlängern lassen."""
        achsen = [a.werte["achse"] for _n, a in self.gemeinsame]
        achsen += [
            a
            for a in (achse_des_funds(self.system, self.funde[i]) for i in self.einzelne())
            if a is not None
        ]
        return achsname(achsen)

    def zonen(
        self, offset_mm: float, seite: str, weiter: Verlaengerung = OHNE
    ) -> list[tuple[int, AuswahlAngabe]]:
        """(Nummer der ersten Stelle, Bereich), nach der Nummer geordnet; Stellen ohne erkannte
        Fläche fehlen."""
        aus = [(n[0], angepasst(a, offset_mm, weiter)) for n, a in self.gemeinsame]
        aus += [
            (i, zone_aus_fund(self.system, self.funde[i], offset_mm, seite, weiter))
            for i in self.einzelne()
            if self.funde[i] is not None
        ]
        return sorted(aus, key=lambda x: x[0])


def plane_bereiche(system, funde: Sequence, flaechen: Sequence[Flaeche]) -> Bereichsplan:
    """Sucht unter den Flächen (Druckkoordinaten) die, die zusammen einen Bereich ergeben.

    Passt eine Fläche nicht dazu, etwa die Außenseite neben der Senkung, bleibt sie für sich.
    """
    gemeinsame = []
    if len(flaechen) >= 2:
        im_cad = [(np.asarray(system.punkt_zurueck(p)), d) for p, d in flaechen]
        for gruppe in zusammenhaengende(im_cad):
            gefunden = _gemeinsam(im_cad, gruppe)
            if gefunden is not None:
                gemeinsame.append(gefunden)
    return Bereichsplan(system, tuple(funde), tuple(gemeinsame))


def _gemeinsam(flaechen, gruppe: list[int]) -> tuple[tuple[int, ...], AuswahlAngabe] | None:
    for auswahl in (gruppe, *([j for j in gruppe if j != i] for i in gruppe)):
        if len(auswahl) < 2:
            continue
        try:
            zone = vertiefung_aus_flaechen([flaechen[i] for i in auswahl])
        except ValueError:
            continue
        return tuple(auswahl), _als_angabe(zone)
    return None
