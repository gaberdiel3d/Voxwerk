# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Verformung und Lagerkräfte aus der Lösung des Nachweises am Netz.

Konzept, „Nachweis“, Absatz „Verformung und Lagerkräfte“ (Nutzer, 22.12.2026). Der Nachweis
kennt die Verschiebung schon; hier werden daraus die Zahlen für den Bericht. Alles, was dieses Modul
herausgibt, steht in CAD-Koordinaten; gerechnet wird im Druckkoordinatensystem.

**Lagerstelle** heißt jede Auswahl eines Lagers einzeln, also jede Schraube. Angegeben ist die Kraft
**des Bauteils auf das Lager**: -(K u - f) an den gesperrten Freiheitsgraden, bei einer Feder F u.
Eine gesperrte Richtung eines Knotens zählt bei der ersten Stelle, die sie sperrt; teilen sich zwei
Stellen welche, sagt es der Bericht (die Aufteilung zwischen ihnen ist dann willkürlich, die Summe
nicht).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

SUMME_TOLERANZ = 1e-3
"""Wie weit die Summe der Lagerkräfte (und ihr Moment) von der Last abweichen darf, bezogen auf die
Kräfte (Moment: mal Bauteillänge). Darüber steht im Bericht eine Meldung statt der Zahlen."""

SUMME_STIMMT_NICHT = (
    "Die Summe der Lagerkräfte ergibt nicht die Last; die Lagerkräfte werden deshalb nicht "
    "angegeben."
)

Dreier = tuple[float, float, float]


@dataclass(frozen=True)
class Verformung:
    """Die größte Verschiebung eines Lastfalls."""

    lastfall: str
    """Name wie in den Meldungen (`config.lesen.lastfallname`)."""
    groesste_mm: float
    ort_mm: Dreier
    """Wo sie auftritt, am unverformten Bauteil (CAD)."""
    an_lasten_mm: float | None = None
    """Die größte an den Lastflächen; nur mit Verformungsgrenze, sonst None."""
    ort_lasten_mm: Dreier | None = None


@dataclass(frozen=True)
class Lagerkraft:
    """Was das Bauteil in einem Lastfall auf eine Lagerstelle ausübt (CAD-Koordinaten)."""

    lastfall: str
    stelle: str
    kraft_N: Dreier
    moment_Nmm: Dreier
    """Um `mitte_mm`."""
    mitte_mm: Dreier
    """Flächenschwerpunkt der Stelle, bei einer Bohrung auf deren Achse gelegt."""
    laengs_N: float | None = None
    """Bei einer Bohrung: Betrag der Kraft längs der Achse, sonst None."""
    quer_N: float | None = None

    @property
    def betrag_N(self) -> float:
        return float(np.linalg.norm(self.kraft_N))

    @property
    def betrag_Nmm(self) -> float:
        return float(np.linalg.norm(self.moment_Nmm))


@dataclass(frozen=True)
class Lagerstelle:
    """Eine Auswahl eines Lagers oder einer Feder auf den Punkten des Netzes (Druckkoordinaten)."""

    name: str
    punkte: np.ndarray
    """Knotennummern."""
    anteil: np.ndarray
    """``(m, 3)`` wahr, wo die Richtung des Knotens dieser Stelle gehört."""
    mitte: np.ndarray
    achse: np.ndarray | None
    feder: Any | None = None
    """Bei einem Federlager die Matrix der ganzen Feder, sonst None."""


def _mitte_und_achse(
    basis: Any, facetten: np.ndarray, auswahl: Any
) -> tuple[np.ndarray, np.ndarray | None]:
    from skfem import FacetBasis

    from voxwerk.validation.tetraeder_fe import _randmass

    mitte = _randmass(FacetBasis(basis.mesh, basis.elem, facets=facetten))[3]
    achse = getattr(auswahl, "achse", None)
    if achse is None:
        return mitte, None
    achse = np.asarray(achse, dtype=np.float64)
    achse = achse / np.linalg.norm(achse)
    fuss = np.asarray(auswahl.mittelpunkt_mm, dtype=np.float64)
    return fuss + achse * float((mitte - fuss) @ achse), achse


def lagerstellen_am_netz(
    konfiguration: Any, system: Any, basis: Any, toleranz_mm: float
) -> tuple[list[Lagerstelle], bool]:
    """Die Lagerstellen der Aufgabe und ob sich zwei feste Stellen eine gesperrte Richtung teilen.

    Dieselben Auswahlobjekte und dieselbe Facettenregel wie bei den Randbedingungen
    (`am_netz.randbedingungen_am_netz`, `bolzen_am_netz`, `federn_am_netz`); die haben schon
    geprüft, dass jede Auswahl eine Randfläche trifft. Ein Knoten, den ein Lager sperrt, gehört
    nicht zum Bolzenlager, wie dort.
    """
    from voxwerk.config.lesen import auswahlen_von
    from voxwerk.geometry_in.aufbau import _flaechenauswahl, auswahlname, druckachsen
    from voxwerk.validation.am_netz import federmatrix_der_angabe
    from voxwerk.validation.tetraeder_fe import randfacetten_nahe

    anzahl = basis.N // 3
    vergeben = np.zeros((anzahl, 3), dtype=bool)
    geteilt = False
    stellen: list[Lagerstelle] = []

    def treffer(angabe: Any, nummer: int, roh: Any, wofuer: str):
        name = auswahlname(angabe.name, nummer)
        auswahl = _flaechenauswahl(roh, name, system, wofuer)
        facetten = randfacetten_nahe(basis, auswahl.abstand, toleranz_mm)
        punkte = np.unique(basis.get_dofs(facetten).all() // 3)
        return name, punkte, *_mitte_und_achse(basis, facetten, auswahl)

    fest = [g for g in konfiguration.lager if not g.ist_bolzenlager]
    bolzen = [g for g in konfiguration.lager if g.ist_bolzenlager]
    for angabe in fest:
        achsen = list(druckachsen(system, angabe.richtungen))
        for i, roh in enumerate(auswahlen_von(angabe)):
            name, punkte, mitte, achse = treffer(angabe, i, roh, "Das Lager")
            anteil = np.zeros((punkte.size, 3), dtype=bool)
            anteil[:, achsen] = True
            geteilt |= bool(np.any(anteil & vergeben[punkte]))
            anteil &= ~vergeben[punkte]
            vergeben[punkte] |= anteil
            stellen.append(Lagerstelle(name, punkte, anteil, mitte, achse))
    am_lager = vergeben.any(axis=1)
    for angabe in bolzen:
        for i, roh in enumerate(auswahlen_von(angabe)):
            name, punkte, mitte, achse = treffer(angabe, i, roh, "Das Bolzenlager")
            frei = ~vergeben[punkte].any(axis=1)
            geteilt |= bool(np.any(~frei & ~am_lager[punkte]))
            anteil = np.repeat(frei[:, None], 3, axis=1)
            vergeben[punkte[frei]] = True
            stellen.append(Lagerstelle(name, punkte, anteil, mitte, achse))
    for angabe in getattr(konfiguration, "federn", ()) or ():
        matrix = federmatrix_der_angabe(angabe, system, basis, toleranz_mm)
        schon = np.zeros(anzahl, dtype=bool)
        for i, roh in enumerate(auswahlen_von(angabe)):
            name, punkte, mitte, achse = treffer(angabe, i, roh, "Die Feder")
            anteil = np.repeat(~schon[punkte][:, None], 3, axis=1)
            schon[punkte] = True
            stellen.append(Lagerstelle(name, punkte, anteil, mitte, achse, matrix))
    return stellen, geteilt


def reaktionspunkte(stellen: Sequence[Lagerstelle]) -> np.ndarray:
    """Die Knoten aller festen Lagerstellen, sortiert, jeder einmal."""
    feste = [s.punkte for s in stellen if s.feder is None]
    return np.unique(np.concatenate(feste)) if feste else np.empty(0, dtype=np.int64)


def verformung_von(
    lastfall: str,
    punkte: np.ndarray,
    u: np.ndarray,
    system: Any,
    lastknoten: np.ndarray | None = None,
) -> Verformung:
    """Die größte Verschiebung über alle Knoten (Ecken und Kantenmitten).

    `lastknoten`: die Knoten der Lastflächen, wenn auch die größte Verschiebung dort gefragt ist.
    """
    betrag = np.linalg.norm(np.asarray(u).reshape(-1, 3), axis=1)

    def groesste(knoten: np.ndarray) -> tuple[float, Dreier]:
        stelle = int(knoten[np.argmax(betrag[knoten])])
        return float(betrag[stelle]), _tupel(system.punkt_zurueck(punkte[stelle]))

    ueberall = groesste(np.arange(betrag.size))
    an_lasten = (None, None) if lastknoten is None else groesste(lastknoten)
    return Verformung(lastfall, *ueberall, *an_lasten)


def lagerkraefte_von(
    lastfall: str,
    stellen: Sequence[Lagerstelle],
    punkte: np.ndarray,
    last: np.ndarray,
    ergebnis: Any,
    system: Any,
) -> tuple[Lagerkraft, ...] | None:
    """Die Lagerkräfte eines Lastfalls, oder None, wenn ihre Summe nicht die Last ergibt.

    Args:
        punkte: ``(n, 3)`` alle Knoten des Netzes (Druckkoordinaten).
        last: Die Knotenkräfte des Lastfalls über alle Freiheitsgrade.
        ergebnis: `TetErgebnis`, dessen `reaktion` an `reaktionspunkte(stellen)` steht.
    """
    an = reaktionspunkte(stellen)
    werte: list[Lagerkraft] = []
    orte: list[np.ndarray] = []
    kraefte: list[np.ndarray] = []
    federn: dict[int, np.ndarray] = {}
    for s in stellen:
        if s.feder is None:
            je_knoten = -ergebnis.reaktion[np.searchsorted(an, s.punkte)]
        else:
            if id(s.feder) not in federn:
                federn[id(s.feder)] = (s.feder @ ergebnis.verschiebung).reshape(-1, 3)
            je_knoten = federn[id(s.feder)][s.punkte]
        je_knoten = np.where(s.anteil, je_knoten, 0.0)
        ort = punkte[s.punkte]
        orte.append(ort)
        kraefte.append(je_knoten)
        kraft = je_knoten.sum(axis=0)
        moment = np.cross(ort - s.mitte, je_knoten).sum(axis=0)
        laengs = quer = None
        if s.achse is not None:
            laengs = abs(float(kraft @ s.achse))
            quer = float(np.linalg.norm(kraft - (kraft @ s.achse) * s.achse))
        werte.append(
            Lagerkraft(
                lastfall,
                s.name,
                _tupel(system.richtung_zurueck(kraft)),
                # Die Lage im Druck ist eine Drehung ohne Spiegelung, das Moment dreht also mit.
                _tupel(system.richtung_zurueck(moment)),
                _tupel(system.punkt_zurueck(s.mitte)),
                laengs,
                quer,
            )
        )
    if not werte or not summe_stimmt(
        punkte, np.asarray(last).reshape(-1, 3), np.concatenate(orte), np.concatenate(kraefte)
    ):
        return None
    return tuple(werte)


def summe_stimmt(
    punkte: np.ndarray, last: np.ndarray, orte: np.ndarray, kraefte: np.ndarray
) -> bool:
    """Ob die Kräfte auf die Lager zusammen Kraft und Moment der Last ergeben."""
    bezug = punkte.mean(axis=0)
    laenge = float(np.linalg.norm(np.ptp(punkte, axis=0)))
    kraft = last.sum(axis=0)
    moment = np.cross(punkte - bezug, last).sum(axis=0)
    # Ein reines Moment hat keine Kraftsumme; seine Größe über der Länge ist dann der Maßstab.
    massstab = max(float(np.linalg.norm(kraft)), float(np.linalg.norm(moment)) / laenge)
    if massstab == 0.0:
        massstab = float(np.abs(kraefte).sum())
    fehler_kraft = float(np.linalg.norm(kraefte.sum(axis=0) - kraft))
    fehler_moment = float(np.linalg.norm(np.cross(orte - bezug, kraefte).sum(axis=0) - moment))
    grenze = SUMME_TOLERANZ * massstab
    return fehler_kraft <= grenze and fehler_moment <= grenze * laenge


def _tupel(vektor: np.ndarray) -> Dreier:
    x, y, z = (float(w) for w in np.asarray(vektor, dtype=np.float64).ravel())
    return x, y, z
