# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wie ein Lauf in der Oberfläche heißt: Zeit, Masse und Ersparnis statt `lauf_004`."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from voxwerk.report.kennzahlen import Kennzahlen
from voxwerk.ui.sprache import sprache, uebersetze
from voxwerk.ui.zahlen import zahl

_MONATE = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def zeitpunkt(zeit: datetime) -> str:
    """Tag und Uhrzeit, kurz genug für die Projektübersicht."""
    if sprache() == "de":
        return f"{zeit.day}.{zeit.month}. {zeit:%H:%M}"
    return f"{zeit.day} {_MONATE[zeit.month - 1]} {zeit:%H:%M}"


def gramm(wert_g: float) -> str:
    """Die Masse gerundet: unter 10 g mit einer Nachkommastelle."""
    return zahl(wert_g, 0 if wert_g >= 10.0 else 1, "g")


def laufname(
    name: str, zeit: datetime, k: Kennzahlen, masse: Callable[[float], str] = gramm
) -> str:
    """„8.12. 17:19 · 70 g · 80 % leichter“; der eigene Name ersetzt die Zeit."""
    teile = [name or zeitpunkt(zeit)]
    if k.masse_nachher_g is not None:
        teile.append(masse(k.masse_nachher_g))
    leichter = k.leichter_prozent
    if leichter is not None and leichter >= 0.5:
        teile.append(f"{zahl(leichter, 0)} % {uebersetze('leichter')}")
    return " · ".join(teile)
