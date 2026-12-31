# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Drehsymmetrie: Der Entwurf wiederholt sich n-mal um eine Achse (Konzept, „Drehsymmetrie“).

Ein Voxelgitter ist gegen Drehungen nicht abgeschlossen (außer um 90°), eine Zuordnung Element auf
Element wie bei der Symmetrieebene gibt es deshalb nicht. Gemittelt wird über ein **Polargitter
eines Abschnitts** mit etwa einer Voxelkante Weite:

    y = W D^-1 W^T x

`W` interpoliert linear vom Polargitter auf die Elemente (je Element vier Stützstellen, Zeilensumme
eins), `D` sind die Spaltensummen. Jede Stützstelle bekommt so den Mittelwert aller Elemente, die in
irgendeinem Abschnitt an dieser Stelle liegen, und jedes Element liest ihn zurück. Die Abbildung ist
linear und symmetrisch (rückwärts ist sie dieselbe), lässt Konstanten stehen und erhält damit die
Summe, also das Volumen. Elemente ohne Gegenstück mitteln nur über das, was da ist.

Die Schichten entlang der Achse bleiben getrennt. Die Abschnitte sind etwa auf eine Voxelkante
gleich, nicht genauer.
"""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np
from scipy import ndimage, sparse

from voxwerk.core.problem import Drehsymmetrie, Gitter, Zonen
from voxwerk.design.stufen import Entwurfsstufe


def _scheiben(gitter: Gitter, dreh: Drehsymmetrie, maske: np.ndarray) -> np.ndarray:
    """Eine Elementmaske als (Schichten entlang der Achse, zweite Querachse, erste Querachse)."""
    erste, zweite = dreh.querachsen
    raum = np.asarray(maske, dtype=bool).reshape(gitter.nelz, gitter.nely, gitter.nelx)
    return raum.transpose(2 - dreh.achse, 2 - zweite, 2 - erste)


def _als_elemente(dreh: Drehsymmetrie, scheiben: np.ndarray) -> np.ndarray:
    """Zurück zur Maske je Element, Umkehrung von `_scheiben`."""
    erste, zweite = dreh.querachsen
    zurueck = np.argsort((2 - dreh.achse, 2 - zweite, 2 - erste))
    return scheiben.transpose(zurueck).ravel()


def _drehbilder(gitter: Gitter, dreh: Drehsymmetrie) -> Iterator[np.ndarray]:
    """Je Drehung (und Spiegelung): in welche Säule jede Säule entlang der Achse fällt.

    Alle Schichten drehen sich gleich, gerechnet wird deshalb nur eine. Eine Säule, die neben dem
    Gitter landet, bekommt -1.
    """
    quer = list(dreh.querachsen)
    breite, tiefe = np.array((gitter.nelx, gitter.nely, gitter.nelz))[quer]
    beginn = (np.asarray(dreh.mitte_mm) - np.asarray(gitter.ursprung_mm))[quer]
    j, i = np.mgrid[0:tiefe, 0:breite]
    lage = (np.stack([i.ravel(), j.ravel()], axis=1) + 0.5) * gitter.h_mm - beginn
    c0, s0 = np.cos(2.0 * dreh.winkel0_rad), np.sin(2.0 * dreh.winkel0_rad)
    formen = [(lage, 1)]
    if dreh.gespiegelt:
        formen.append((lage @ np.array([[c0, s0], [s0, -c0]]), 0))
    for punkte, erste in formen:
        for nummer in range(erste, dreh.anzahl):
            w = dreh.abschnitt_rad * nummer
            gedreht = punkte @ np.array([[np.cos(w), np.sin(w)], [-np.sin(w), np.cos(w)]])
            # Der winzige Zuschlag: Liegt die Achse auf einer Voxelmitte, trifft eine Drehung um
            # 90° sonst je nach Rundung diesseits oder jenseits einer Voxelkante.
            x, y = np.floor((gedreht + beginn) / gitter.h_mm + 1e-9).astype(np.int64).T
            drin = (x >= 0) & (x < breite) & (y >= 0) & (y < tiefe)
            yield np.where(drin, x + breite * y, -1)


def _saeulen(scheiben: np.ndarray) -> np.ndarray:
    """(Schichten, Säulen + 1); die letzte Säule ist leer, dorthin zeigt die Nummer -1."""
    flach = scheiben.reshape(scheiben.shape[0], -1)
    return np.concatenate([flach, np.zeros((flach.shape[0], 1), dtype=bool)], axis=1)


def ohne_gegenstueck(gitter: Gitter, zonen: Zonen, dreh: Drehsymmetrie) -> np.ndarray:
    """Maske (nel,): aktive Elemente, denen in mindestens einem Abschnitt das Gegenstück fehlt.

    Ein Nachbar quer zur Achse genügt: Am runden Rand liegt die Voxeltreppe in jedem Abschnitt
    anders, ohne dass dort etwas fehlt.
    """
    aktiv = _scheiben(gitter, dreh, zonen.aktiv)
    nahe = _saeulen(ndimage.binary_dilation(aktiv, structure=np.ones((1, 3, 3), dtype=bool)))
    ueberall = np.ones((aktiv.shape[0], nahe.shape[1] - 1), dtype=bool)
    for bild in _drehbilder(gitter, dreh):
        ueberall &= nahe[:, bild]
    return _als_elemente(dreh, aktiv & ~ueberall.reshape(aktiv.shape))


def auf_alle_abschnitte(
    gitter: Gitter, zonen: Zonen, dreh: Drehsymmetrie, maske: np.ndarray
) -> np.ndarray:
    """Eine Elementmaske samt ihren Bildern in den übrigen Abschnitten, dort nur aktive Elemente."""
    scheiben = _scheiben(gitter, dreh, maske)
    quelle = _saeulen(scheiben)
    bilder = np.zeros((scheiben.shape[0], quelle.shape[1] - 1), dtype=bool)
    # Gefragt wird umgekehrt (trifft das Bild dieses Elements die Maske?), sonst blieben Lücken.
    # Zu jeder Drehung kommt auch ihre Umkehrung vor, die Menge der Bilder ist dieselbe.
    for bild in _drehbilder(gitter, dreh):
        bilder |= quelle[:, bild]
    aktiv = _scheiben(gitter, dreh, zonen.aktiv)
    return _als_elemente(dreh, scheiben | (bilder.reshape(aktiv.shape) & aktiv))


class Drehstufe(Entwurfsstufe):
    """Mittelt die Entwurfsvariablen über alle Abschnitte (Herleitung im Modulkopf)."""

    def __init__(self, gitter: Gitter, zonen: Zonen, dreh: Drehsymmetrie) -> None:
        aktiv = np.flatnonzero(np.asarray(zonen.aktiv, dtype=bool))
        self.n_aktiv = int(aktiv.size)
        quer = list(dreh.querachsen)
        lage = gitter.elementmittelpunkte()[aktiv][:, quer] - np.asarray(dreh.mitte_mm)[quer]
        schicht = gitter.elementindizes()[dreh.achse][aktiv].astype(np.int64)
        radius = np.hypot(lage[:, 0], lage[:, 1]) / gitter.h_mm
        breite = dreh.abschnitt_rad
        winkel = np.mod(np.arctan2(lage[:, 1], lage[:, 0]) - dreh.winkel0_rad, breite)
        if dreh.gespiegelt:
            winkel = np.minimum(winkel, breite - winkel)
            breite = 0.5 * breite
        ringe = int(np.ceil(radius.max(initial=0.0))) + 2
        teile = np.maximum(1, np.round(breite * np.arange(ringe))).astype(np.int64)
        # Gespiegelt hat jeder Ring eine Stützstelle mehr: Der Abschnitt ist dort nicht rundum
        # geschlossen, beide Ränder sind Spiegellinien.
        start = np.concatenate([[0], np.cumsum(teile + int(dreh.gespiegelt))])
        spalten, werte = [], []
        innen = np.floor(radius).astype(np.int64)
        for ring, ringanteil in ((innen, innen + 1 - radius), (innen + 1, radius - innen)):
            stelle = winkel / breite * teile[ring]
            links = np.minimum(np.floor(stelle).astype(np.int64), teile[ring] - 1)
            anteil = stelle - links
            rechts = links + 1 if dreh.gespiegelt else (links + 1) % teile[ring]
            for nummer, gewicht in ((links, 1.0 - anteil), (rechts, anteil)):
                spalten.append(schicht * start[-1] + start[ring] + nummer)
                werte.append(ringanteil * gewicht)
        schichten = (gitter.nelx, gitter.nely, gitter.nelz)[dreh.achse]
        self._w = sparse.csr_matrix(
            (np.concatenate(werte), (np.tile(np.arange(self.n_aktiv), 4), np.concatenate(spalten))),
            shape=(self.n_aktiv, int(start[-1]) * schichten),
        )
        self._wt = self._w.T.tocsr()
        summe = np.asarray(self._w.sum(axis=0)).ravel()
        self._kehrwert = np.divide(1.0, summe, out=np.zeros_like(summe), where=summe > 0.0)

    def _mittle(self, werte: np.ndarray, was: str) -> np.ndarray:
        v = np.asarray(werte, dtype=np.float64)
        if v.shape != (self.n_aktiv,):
            raise ValueError(
                f"{was} muss die Form ({self.n_aktiv},) haben (eine je Entwurfsvariable), "
                f"angegeben ist {v.shape}."
            )
        return self._w @ (self._kehrwert * (self._wt @ v))

    def forward(self, x: np.ndarray) -> np.ndarray:
        """`W D^-1 W^T x`."""
        return self._mittle(x, "Die Entwurfsvariablen")

    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray:
        """Dieselbe Abbildung: Die Stufe ist linear und symmetrisch."""
        return self._mittle(g, "Die Ableitung")
