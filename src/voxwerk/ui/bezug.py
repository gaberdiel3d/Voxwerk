# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was ein Klick als Drehachse oder als Punkt liefert: Fläche, Kante oder Ecke.

Runde Teile haben nicht immer eine Bohrung (Nutzer, 01.01.2027). Eine **Achse** geben deshalb auch
eine runde Außenfläche, ein Kegel und eine runde Kante; ein **Punkt** ist eine Ecke, die Mitte einer
Kante, einer Fläche oder einer Bohrung. Liegt nah am Klick eine Kante, gilt sie vor der Fläche, eine
Ecke vor der Kante. Ohne Qt; die Kanten kommen aus `ui/messen.py`.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from voxwerk.ui.flaechen import Flaechenwissen, finde_ebene, finde_kegel, finde_zylinder
from voxwerk.ui.messen import GERADE, Kanten, kante_bei, naechste_kante

SCHARF_GRAD = 30.0
"""Erst ab diesem Knick zählt die Grenze zweier Flächen als Kante. Darunter liegen die Naht einer
geteilten Bohrung und der glatte Übergang in eine Rundung; im Netz sind beide leicht geknickt.
[A]"""

ECKE_GRAD = 30.0
"""Laufen zwei Kanten mit weniger Knick ineinander, ist dort keine Ecke: So liegen die Teilstücke
eines Kreises im Netz aneinander. [A]"""


@dataclass(frozen=True)
class Bezug:
    """Das Gewählte, im System der übergebenen Punkte."""

    name: str
    """Für die Anzeige: „Bohrung“, „Runde Außenfläche“, „Kegel“, „Runde Kante“, „Kante“, „Ecke“
    oder „Fläche“."""
    punkt_mm: np.ndarray
    """Die Mitte; bei einer Ecke sie selbst."""
    achse: np.ndarray | None = None
    segmente: np.ndarray | None = None
    """Die gewählte Kante zum Hervorheben, Form `(k, 2, 3)`; sonst gilt die Fläche."""


def scharfe_kanten(punkte: np.ndarray, dreiecke: np.ndarray, kanten: Kanten) -> Kanten:
    """Nur die Kanten mit deutlichem Knick, dazu offene Ränder. Einmal je Netz rechnen."""
    e = punkte[dreiecke]
    n = np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-300)[:, None]
    a, b = kanten.dreiecke.T
    scharf = (b < 0) | (np.einsum("ij,ij->i", n[a], n[b]) < np.cos(np.radians(SCHARF_GRAD)))
    return Kanten(kanten.segmente[scharf], kanten.paare[scharf], kanten.dreiecke[scharf])


def _rund(punkte, dreiecke, zelle: int, wissen: Flaechenwissen) -> Bezug | None:
    """Bohrung, runde Außenfläche oder Kegel unter dem Klick."""
    for suche in (finde_zylinder, finde_kegel):
        try:
            fund = suche(punkte, dreiecke, zelle, wissen=wissen)
        except ValueError:
            continue
        name = "Kegel" if suche is finde_kegel else "Runde Außenfläche"
        if suche is finde_zylinder and fund.loch:
            name = "Bohrung"
        return Bezug(name, np.asarray(fund.mittelpunkt_mm), np.asarray(fund.achse))
    return None


def _runde_kante(punkte, kanten: Kanten, nummer: int, ort) -> Bezug | None:
    k = kante_bei(punkte, kanten, nummer, ort)
    if k.mitte is None or k.achse is None:
        return None
    return Bezug("Runde Kante", np.asarray(k.mitte), np.asarray(k.achse), k.segmente)


def achse_unter_klick(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    ort: np.ndarray,
    wissen: Flaechenwissen,
    kanten: Kanten,
    toleranz_mm: float,
) -> Bezug | None:
    """Die Drehachse unter dem Klick; `None`, wenn dort nichts rund ist.

    Args:
        kanten: Die scharfen Kanten des Netzes (`scharfe_kanten`).
        toleranz_mm: So nah am Klick muss eine Kante liegen.
    """
    nummer = naechste_kante(punkte, kanten, ort, toleranz_mm)
    if nummer is not None:
        kante = _runde_kante(punkte, kanten, nummer, ort)
        if kante is not None:
            return kante
    return _rund(punkte, dreiecke, zelle, wissen)


def _ecke(punkte, kanten: Kanten, nummer: int, ort, toleranz_mm: float) -> Bezug | None:
    knoten = kanten.segmente[nummer]
    i = int(knoten[np.argmin(np.linalg.norm(punkte[knoten] - ort, axis=1))])
    if np.linalg.norm(punkte[i] - ort) > toleranz_mm:
        return None
    an = kanten.segmente[np.any(kanten.segmente == i, axis=1)]
    weg = punkte[np.where(an[:, 0] == i, an[:, 1], an[:, 0])] - punkte[i]
    weg /= np.maximum(np.linalg.norm(weg, axis=1), 1e-300)[:, None]
    if len(weg) < 2 or (
        len(weg) == 2 and weg[0] @ weg[1] < -np.cos(np.radians(ECKE_GRAD))  # geradeaus weiter
    ):
        return None
    return Bezug("Ecke", punkte[i], segmente=np.repeat(punkte[i][None], 2, axis=0)[None])


def punkt_unter_klick(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    ort: np.ndarray,
    wissen: Flaechenwissen,
    kanten: Kanten,
    toleranz_mm: float,
) -> Bezug:
    """Der Punkt zum Klick: Ecke, Mitte einer Kante, einer Bohrung oder einer ebenen Fläche, sonst
    der angeklickte Punkt selbst. Argumente wie bei `achse_unter_klick`."""
    ort = np.asarray(ort, dtype=np.float64)
    nummer = naechste_kante(punkte, kanten, ort, toleranz_mm)
    if nummer is not None:
        ecke = _ecke(punkte, kanten, nummer, ort, toleranz_mm)
        if ecke is not None:
            return ecke
        rund = _runde_kante(punkte, kanten, nummer, ort)
        if rund is not None:
            return rund
        segmente = kante_bei(punkte, kanten, nummer, ort).segmente
        p = segmente.reshape(-1, 3)
        _u, s, vt = np.linalg.svd(p - p.mean(axis=0), full_matrices=False)
        if s[0] > 0 and s[1] / s[0] < GERADE:
            laengs = p @ vt[0]
            mitte = 0.5 * (p[np.argmin(laengs)] + p[np.argmax(laengs)])
            return Bezug("Kante", mitte, segmente=segmente)
    runde = _rund(punkte, dreiecke, zelle, wissen)
    if runde is not None:
        return runde
    try:
        return Bezug("Fläche", finde_ebene(punkte, dreiecke, zelle, wissen=wissen).mittelpunkt_mm)
    except ValueError:
        return Bezug("Punkt", ort)
