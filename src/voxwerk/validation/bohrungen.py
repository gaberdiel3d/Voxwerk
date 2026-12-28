# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Wie schief sich belastete Bohrungen stellen, aus der Lösung des Nachweises am Netz.

Konzept, „Nachweis“, Absatz „Schiefstellung belasteter Bohrungen“ (Nutzer, 28.12.2026: am U-Halter
lag fast alles Material auf einer Seite, sackt die Last dort ab?).

Der Bewegung der Bohrungswand wird die nächste **starre** Bewegung angepasst (kleinste Quadrate,
nach Fläche gewichtet). Schiefstellung ist der Teil ihrer Drehung quer zur Achse. Dass die Kraft
die Bohrung örtlich oval drückt, geht so nicht ein; an einzelnen Knoten abgelesen täte es das.

Gemessen wird gegen die Lage ohne Last. Ein langer Arm, der sich als Ganzes durchbiegt, stellt
seine Bohrung also auch schief.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from voxwerk.geometry_in.auswahl import Zylinder
from voxwerk.validation.lagerkraefte import Dreier, _tupel

SCHIEF_AB_GRAD = 0.5
"""Ab hier steht im Bericht ein Hinweis; ein Urteil ist es nicht.

Angenommen [A], kein Normwert: 0,5 Grad sind 0,09 mm auf 10 mm und 0,44 mm auf 50 mm Länge.
"""


@dataclass(frozen=True)
class Bohrung:
    """Die Wand einer belasteten Bohrung auf den Ecken des Netzes (Druckkoordinaten)."""

    name: str
    ecken: np.ndarray
    gewichte: np.ndarray
    """Fläche je Ecke, in mm^2."""
    achse: np.ndarray


@dataclass(frozen=True)
class Schiefstellung:
    """Wie weit sich die Achse einer Bohrung in einem Lastfall neigt."""

    lastfall: str
    stelle: str
    winkel_grad: float
    laenge_mm: float
    mitte_mm: Dreier
    """Mitte der Bohrungsachse am unverformten Bauteil (CAD)."""

    @property
    def versatz_mm(self) -> float:
        """So weit verschieben sich die beiden Enden der Achse gegeneinander."""
        return math.radians(self.winkel_grad) * self.laenge_mm

    @property
    def deutlich(self) -> bool:
        return self.winkel_grad >= SCHIEF_AB_GRAD

    def meldung(self) -> str:
        """Die Zeile für das Protokoll."""
        return (
            f"  Lastfall {self.lastfall}: Die Bohrung '{self.stelle}' stellt sich um "
            f"{self.winkel_grad:.2f} Grad schief, ihre Enden verschieben sich um "
            f"{self.versatz_mm:.2f} mm gegeneinander."
        )


def bohrung_aus(basis: Any, auswahl: Zylinder, toleranz_mm: float) -> Bohrung | None:
    """Die Wand einer Zylinderauswahl, oder None, wenn sie außen liegt (Zapfen, Welle)."""
    from voxwerk.validation.tetraeder_fe import randfacetten_nahe

    netz = basis.mesh
    facetten = randfacetten_nahe(basis, auswahl.abstand, toleranz_mm)
    if facetten.size == 0:
        return None
    dreiecke = netz.facets[:, facetten]  # (3, Facetten)
    a, b, c = (netz.p[:, dreiecke[i]].T for i in range(3))
    kreuz = np.cross(b - a, c - a)
    flaeche = 0.5 * np.linalg.norm(kreuz, axis=1)
    mitten = (a + b + c) / 3.0
    # Nach außen heißt: weg vom Tetraeder, zu dem die Facette gehört.
    innen = netz.p[:, netz.t[:, netz.f2t[0, facetten]]].mean(axis=1).T
    kreuz *= np.sign(np.einsum("ij,ij->i", kreuz, mitten - innen))[:, None]
    # Aus dem Material zeigt die Normale bei einer Bohrung zur Achse, bei einem Zapfen von ihr weg.
    if np.einsum("ij,ij->", kreuz, mitten - np.asarray(auswahl.mittelpunkt_mm)) >= 0.0:
        return None
    ecken, stelle = np.unique(dreiecke, return_inverse=True)
    gewichte = np.bincount(stelle.ravel(), weights=np.tile(flaeche / 3.0, 3))
    return Bohrung(auswahl.name, ecken, gewichte, np.asarray(auswahl.achse, dtype=np.float64))


def verschiedene_bohrungen(
    basis: Any, auswahlen: Iterable[Any], toleranz_mm: float
) -> list[Bohrung]:
    """Die Bohrungen unter den Auswahlen, jede einmal (mehrere Kräfte an derselben Wand)."""
    gefunden: dict[bytes, Bohrung] = {}
    for auswahl in auswahlen:
        if isinstance(auswahl, Zylinder):
            bohrung = bohrung_aus(basis, auswahl, toleranz_mm)
            if bohrung is not None:
                gefunden.setdefault(bohrung.ecken.tobytes(), bohrung)
    return list(gefunden.values())


def lastbohrungen_am_netz(
    konfiguration: Any, system: Any, basis: Any, toleranz_mm: float
) -> list[Bohrung]:
    """Die Bohrungen, an denen Kräfte oder Punktmassen angreifen."""
    from voxwerk.config.lesen import auswahlen_von, wirkende_kraefte
    from voxwerk.geometry_in.aufbau import _flaechenauswahl, auswahlname

    return verschiedene_bohrungen(
        basis,
        (
            _flaechenauswahl(roh, auswahlname(angabe.name, i), system, "Die Kraft")
            for angabe in wirkende_kraefte(konfiguration)
            for i, roh in enumerate(auswahlen_von(angabe))
        ),
        toleranz_mm,
    )


def schiefstellung_von(
    lastfall: str, bohrung: Bohrung, basis: Any, u: np.ndarray, system: Any
) -> Schiefstellung:
    """Die Schiefstellung einer Bohrung bei der Verschiebung `u` (alle Freiheitsgrade)."""
    ort = basis.mesh.p[:, bohrung.ecken].T
    bewegung = np.asarray(u).ravel()[basis.nodal_dofs[:, bohrung.ecken]].T
    w = bohrung.gewichte / bohrung.gewichte.sum()
    laengs = ort @ bohrung.achse
    unten, oben = float(laengs.min()), float(laengs.max())
    schwerpunkt = w @ ort
    r = ort - schwerpunkt
    # Summe w |v - drehung x r|^2 am kleinsten: Trägheitsmatrix mal Drehung = Drall.
    traegheit = (w @ np.einsum("ij,ij->i", r, r)) * np.eye(3) - (w[:, None] * r).T @ r
    drehung = np.linalg.solve(traegheit, w @ np.cross(r, bewegung - w @ bewegung))
    quer = drehung - (drehung @ bohrung.achse) * bohrung.achse
    mitte = schwerpunkt + (0.5 * (unten + oben) - schwerpunkt @ bohrung.achse) * bohrung.achse
    return Schiefstellung(
        lastfall,
        bohrung.name,
        math.degrees(float(np.linalg.norm(quer))),
        oben - unten,
        _tupel(system.punkt_zurueck(mitte)),
    )


def groesste(werte: Sequence[Schiefstellung]) -> Schiefstellung | None:
    """Die größte Schiefstellung über alle Bohrungen und Lastfälle; None ohne Bohrung."""
    return max(werte, key=lambda s: s.winkel_grad, default=None)
