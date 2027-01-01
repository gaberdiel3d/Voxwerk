# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Messen am Netz: Abstand zweier Punkte, Fläche, Kante, Bohrung und Zapfen, und zwei Merkmale.

Die Rechnung steht hier, ohne Qt, damit sie sich an Körpern mit bekannten Maßen prüfen lässt
(`tests/test_messen.py`). Das Fenster zeigt nur, was `Messung` sagt.

**Kanten sind die Grenzen zwischen zwei Flächen.** Eine Netzkante gehört zu einer Bauteilkante,
wenn die beiden Dreiecke an ihr zu verschiedenen Flächen gehören (`Flaechenwissen.marken`: aus
dem CAD, wenn es das gibt, sonst aus dem Knickwinkel) oder wenn sie nur ein Dreieck hat. Eine Kante
ist die zusammenhängende Kette solcher Netzkanten zwischen **demselben Flächenpaar**: Der Rand
eines Loches in einer Ebene ist so eine Kette, ebenso die Kante eines Quaders. An Ecken endet sie,
weil dort das Flächenpaar wechselt. Passt eine geschlossene Kette auf einen Kreis, gibt es den
Durchmesser.

**Zwei runde Merkmale** (Bohrung, Zapfen, Kreiskante) geben zwei Werte (Nutzer, 21.11.2026): den
Abstand der Mitten, gemessen zwischen den Achsen, und den kleinsten Abstand von Kante zu Kante.

Zahlen mit Komma (Anzeige, wie überall im Programm).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.flaechen import (
    KREIS_SAUBER,
    Flaechenwissen,
    _kreis,
    finde_ebene,
    finde_zylinder,
)
from voxwerk.ui.sprache import uebersetze

MINDESTPUNKTE_KREIS = 8
"""Weniger Punkte ergeben keinen belastbaren Kreis (ein Sechseck ist kein Loch)."""

EBEN = 0.02
"""Verhältnis dritter zu erstem Singulärwert, unter dem eine Punktwolke als eben gilt."""

GERADE = 0.01
"""Verhältnis zweiter zu erstem Singulärwert, unter dem eine Punktwolke als gerade gilt."""

PARALLEL = 0.02
"""Betrag des Kreuzprodukts zweier Einheitsachsen, unter dem sie als parallel gelten."""


@dataclass(frozen=True)
class Messung:
    """Was eine Messung zeigt: ein Text, ein Maß und was im Bild hervorgehoben wird."""

    art: str
    """`abstand`, `flaeche`, `bohrung`, `zapfen`, `kante`, `kreiskante`, `bogen` oder `paar`."""
    text: str
    wert_mm: float
    """Das Hauptmaß: Abstand, Fläche in mm², Durchmesser oder Länge."""
    ort: np.ndarray
    """Wo der Text steht."""
    dreiecke: tuple[int, ...] = ()
    """Die hervorgehobene Fläche, als Dreiecke des Netzes."""
    segmente: np.ndarray | None = None
    """Hervorgehobene Linien, Form `(k, 2, 3)`."""
    mitte: np.ndarray | None = None
    """Bei einem runden Merkmal: der Mittelpunkt (auch bei einem Bogen)."""
    achse: np.ndarray | None = None
    """Bei einem runden Merkmal: die Achse (Einheitsvektor)."""
    radius_mm: float = 0.0
    laenge_mm: float = 0.0
    """Bei einer Bohrung oder einem Zapfen: die Länge längs der Achse (Kreiskante: 0)."""
    normale: np.ndarray | None = None
    """Bei einer ebenen Fläche: die Normale."""

    @property
    def ist_rund(self) -> bool:
        return self.mitte is not None and self.achse is not None and self.radius_mm > 0.0


MM = eh.einheit("laenge", "mm")


def _zahl(wert: float, stellen: int = 2) -> str:
    """Eine Zahl mit dem eingestellten Dezimaltrennzeichen (Audit B27: vorher immer Komma)."""
    return zahlen.zahl(wert, stellen)


def _l(wert_mm: float, laenge: eh.Einheit) -> str:
    """Eine Länge in der eingestellten Einheit (Audit B27: vorher immer mm)."""
    return eh.formatiere(wert_mm, laenge, 0.01)


def _a(wert_mm2: float, laenge: eh.Einheit) -> str:
    """Ein Flächeninhalt in der Einheit zum Quadrat."""
    return eh.formatiere_flaeche(wert_mm2, laenge, 1 if laenge.faktor == 1.0 else 3)


def messe_abstand(a: np.ndarray, b: np.ndarray, laenge: eh.Einheit = MM) -> Messung:
    """Der Abstand zweier Punkte, dazu die Anteile je Achse."""
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    d = b - a
    betrag = float(np.linalg.norm(d))
    text = f"l = {_l(betrag, laenge)}"
    return Messung(
        art="abstand",
        text=text,
        wert_mm=betrag,
        ort=0.5 * (a + b),
        segmente=np.stack([a, b])[None],
    )


def messe_zwischen(a: Messung, b: Messung, laenge: eh.Einheit = MM) -> Messung:
    """Der Abstand zweier Merkmale.

    Zwei runde Merkmale geben **zwei Werte**: den Abstand der Mitten (zwischen den Achsen) und
    den kleinsten Abstand von Kante zu Kante. Zwei parallele ebene Flächen geben ihren Abstand.
    Alles andere: der Abstand der beiden Textorte.
    """
    if a.ist_rund and b.ist_rund:
        return _zwischen_rund(a, b, laenge)
    if (
        a.normale is not None
        and b.normale is not None
        and np.linalg.norm(np.cross(a.normale, b.normale)) < PARALLEL
    ):
        abstand = abs(float((b.ort - a.ort) @ a.normale))
        return Messung(
            "paar",
            f"l = {_l(abstand, laenge)}",
            abstand,
            0.5 * (a.ort + b.ort),
            segmente=np.stack([a.ort, a.ort + a.normale * float((b.ort - a.ort) @ a.normale)])[
                None
            ],
        )
    p = messe_abstand(a.ort, b.ort, laenge)
    return Messung(
        "paar",
        p.text,
        p.wert_mm,
        p.ort,
        segmente=p.segmente,
    )


def _zwischen_rund(a: Messung, b: Messung, laenge: eh.Einheit = MM) -> Messung:
    achse_a, achse_b = np.asarray(a.achse), np.asarray(b.achse)
    verbindung = np.asarray(b.mitte) - np.asarray(a.mitte)
    kreuz = np.cross(achse_a, achse_b)
    if np.linalg.norm(kreuz) < PARALLEL:
        # Achsen parallel: Abstand senkrecht zur Achse; was längs der Achse versetzt ist, zählt
        # für den Mittenabstand nicht.
        achse = achse_a
        axial = float(verbindung @ achse)
        quer = verbindung - axial * achse
        mittenabstand = float(np.linalg.norm(quer))
        spalt_radial = mittenabstand - a.radius_mm - b.radius_mm
        spalt_axial = max(0.0, abs(axial) - 0.5 * (a.laenge_mm + b.laenge_mm))
        kante = float(np.hypot(max(spalt_radial, 0.0), spalt_axial))
        punkt_a = np.asarray(a.mitte) + (quer / mittenabstand * a.radius_mm if mittenabstand else 0)
        punkt_b = (
            np.asarray(b.mitte)
            - axial * achse
            - (quer / mittenabstand * b.radius_mm if mittenabstand else 0)
        )
        zeilen = [
            f"l1 = {_l(mittenabstand, laenge)}",
            f"l2 = {_l(kante, laenge)}"
            + (uebersetze(" (schneiden sich)") if spalt_radial < 0 and spalt_axial == 0 else ""),
        ]
        segmente = np.stack(
            [
                np.stack([np.asarray(a.mitte), np.asarray(a.mitte) + quer]),
                np.stack([punkt_a, punkt_b + axial * achse]),
            ]
        )
        return Messung(
            "paar",
            "\n".join(zeilen),
            mittenabstand,
            0.5 * (np.asarray(a.mitte) + np.asarray(b.mitte)),
            segmente=segmente,
        )
    # Achsen geneigt oder windschief: kleinster Abstand der beiden Geraden und der Winkel.
    n = kreuz / np.linalg.norm(kreuz)
    achsabstand = abs(float(verbindung @ n))
    winkel = float(np.degrees(np.arcsin(min(1.0, np.linalg.norm(kreuz)))))
    text = f"α = {_zahl(winkel, 1)}°\nl = {_l(achsabstand, laenge)}"
    return Messung(
        "paar",
        text,
        achsabstand,
        0.5 * (np.asarray(a.mitte) + np.asarray(b.mitte)),
        segmente=np.stack([np.asarray(a.mitte), np.asarray(b.mitte)])[None],
    )


@dataclass(frozen=True)
class Kanten:
    """Die Netzkanten, die Bauteilkanten sind, je mit dem Paar ihrer Flächen."""

    segmente: np.ndarray
    """Knotenpaare, Form `(k, 2)`."""
    paare: np.ndarray
    """Flächenpaar je Segment, Form `(k, 2)` (kleinere Nummer zuerst; `-1` für offenen Rand)."""
    dreiecke: np.ndarray
    """Die zwei Dreiecke an jedem Segment, Form `(k, 2)` (`-1` als zweites für offenen Rand)."""


def baue_kanten(dreiecke: np.ndarray, marken: np.ndarray) -> Kanten:
    """Findet die Netzkanten zwischen verschiedenen Flächen und die offenen Ränder.

    Einmal je Netz rechnen, nicht je Klick.
    """
    dreiecke = np.asarray(dreiecke, dtype=np.int64).reshape(-1, 3)
    marken = np.asarray(marken, dtype=np.int64)
    if not len(dreiecke):
        # Ein leeres Netz hat keine Kanten; die Indizes unten liefen sonst ins Leere (Audit B27).
        leer = np.zeros((0, 2), dtype=np.int64)
        return Kanten(segmente=leer, paare=leer.copy(), dreiecke=leer.copy())
    kanten = np.concatenate([dreiecke[:, [0, 1]], dreiecke[:, [1, 2]], dreiecke[:, [2, 0]]])
    dreieck = np.tile(np.arange(len(dreiecke)), 3)
    schluessel = np.sort(kanten, axis=1)
    ordnung = np.lexsort((schluessel[:, 1], schluessel[:, 0]))
    s, t = schluessel[ordnung], dreieck[ordnung]
    gleich = np.all(s[1:] == s[:-1], axis=1)
    vorn = np.concatenate([gleich, [False]])  # Kante i teilt sich mit i+1
    hinten = np.concatenate([[False], gleich])  # Kante i teilt sich mit i-1

    gepaart = np.flatnonzero(vorn)
    unterschied = marken[t[gepaart]] != marken[t[gepaart + 1]]
    gepaart = gepaart[unterschied]
    rand = np.flatnonzero(~vorn & ~hinten)

    segmente = np.concatenate([s[gepaart], s[rand]])
    erste = np.concatenate([marken[t[gepaart]], marken[t[rand]]])
    zweite = np.concatenate([marken[t[gepaart + 1]], np.full(rand.size, -1, dtype=np.int64)])
    paare = np.sort(np.stack([erste, zweite], axis=1), axis=1)
    an = np.stack(
        [np.concatenate([t[gepaart], t[rand]]), np.concatenate([t[gepaart + 1], 0 * rand - 1])],
        axis=1,
    )
    return Kanten(segmente=segmente, paare=paare, dreiecke=an)


def _abstand_zu_segmenten(ort: np.ndarray, punkte: np.ndarray, segmente: np.ndarray) -> np.ndarray:
    a, b = punkte[segmente[:, 0]], punkte[segmente[:, 1]]
    ab = b - a
    laenge2 = np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-300)
    t = np.clip(np.einsum("ij,ij->i", ort - a, ab) / laenge2, 0.0, 1.0)
    return np.linalg.norm(a + t[:, None] * ab - ort, axis=1)


def naechste_kante(
    punkte: np.ndarray, kanten: Kanten, ort: np.ndarray, toleranz_mm: float
) -> int | None:
    """Die Nummer des Segments am nächsten bei `ort`; `None`, wenn keins nah genug liegt."""
    if not len(kanten.segmente):
        return None
    abstand = _abstand_zu_segmenten(ort, punkte, kanten.segmente)
    nummer = int(np.argmin(abstand))
    return nummer if abstand[nummer] <= toleranz_mm else None


def _kette(kanten: Kanten, nummer: int) -> np.ndarray:
    """Die Segmente der Kette, zu der das Segment `nummer` gehört (gleiches Flächenpaar)."""
    paar = kanten.paare[nummer]
    gleiches = np.flatnonzero(np.all(kanten.paare == paar, axis=1))
    seg = kanten.segmente[gleiches]
    knoten, umgekehrt = np.unique(seg, return_inverse=True)
    umgekehrt = umgekehrt.reshape(seg.shape)
    n = knoten.size
    graph = coo_matrix(
        (np.ones(len(seg)), (umgekehrt[:, 0], umgekehrt[:, 1])), shape=(n, n)
    ).tocsr()
    _anzahl, etikett = connected_components(graph, directed=False)
    gesucht = etikett[np.searchsorted(knoten, kanten.segmente[nummer, 0])]
    return gleiches[etikett[umgekehrt[:, 0]] == gesucht]


def kante_bei(
    punkte: np.ndarray, kanten: Kanten, nummer: int, ort: np.ndarray, einheit: eh.Einheit = MM
) -> Messung:
    """Die Kante, zu der das Segment `nummer` gehört, mit Länge oder Durchmesser."""
    kette = _kette(kanten, nummer)
    seg = kanten.segmente[kette]
    ecken = np.unique(seg)
    p = punkte[ecken]
    segmente = np.stack([punkte[seg[:, 0]], punkte[seg[:, 1]]], axis=1)
    laenge = float(np.linalg.norm(segmente[:, 1] - segmente[:, 0], axis=1).sum())

    grad = np.bincount(seg.ravel(), minlength=len(punkte))[ecken]
    geschlossen = bool(np.all(grad == 2))
    mitte = p.mean(axis=0)
    _u, s, vt = np.linalg.svd(p - mitte, full_matrices=False)

    if len(p) >= 2 and s[0] > 0 and (len(s) < 2 or s[1] / s[0] < GERADE):
        return Messung("kante", f"l = {_l(laenge, einheit)}", laenge, ort, segmente=segmente)
    ebene = len(s) == 3 and s[2] / s[0] < EBEN
    if ebene and len(p) >= MINDESTPUNKTE_KREIS:
        zwei_d = (p - mitte) @ vt[:2].T
        kreis_mitte, radius, streuung = _kreis(zwei_d)
        if radius > 0 and streuung / radius < KREIS_SAUBER:
            kreis_3d = mitte + kreis_mitte @ vt[:2]
            achse = vt[2] / np.linalg.norm(vt[2])
            if geschlossen:
                return Messung(
                    "kreiskante",
                    f"d = {_l(2 * radius, einheit)}",
                    2.0 * radius,
                    kreis_3d,
                    segmente=segmente,
                    mitte=kreis_3d,
                    achse=achse,
                    radius_mm=float(radius),
                )
            return Messung(
                "bogen",
                f"r = {_l(radius, einheit)}, l = {_l(laenge, einheit)}",
                2.0 * radius,
                ort,
                segmente=segmente,
                mitte=kreis_3d,
                achse=achse,
            )
    return Messung("kante", f"l = {_l(laenge, einheit)}", laenge, ort, segmente=segmente)


def _flaeche(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    ort: np.ndarray,
    wissen: Flaechenwissen,
    laenge: eh.Einheit = MM,
) -> Messung:
    gebiet = wissen.flaeche_um(zelle)
    ecken = punkte[dreiecke[gebiet]]
    kreuz = np.cross(ecken[:, 1] - ecken[:, 0], ecken[:, 2] - ecken[:, 0])
    inhalt = float(0.5 * np.linalg.norm(kreuz, axis=1).sum())
    try:
        z = finde_zylinder(punkte, dreiecke, zelle, wissen=wissen)
    except ValueError:
        z = None
    if z is not None:
        was = "bohrung" if z.loch else "zapfen"
        text = f"d = {_l(2 * z.radius_mm, laenge)}, l = {_l(z.laenge_mm, laenge)}"
        achse = np.asarray(z.achse, dtype=np.float64)
        return Messung(
            was,
            text,
            2.0 * z.radius_mm,
            ort,
            dreiecke=tuple(gebiet),
            mitte=np.asarray(z.mittelpunkt_mm, dtype=np.float64),
            achse=achse / np.linalg.norm(achse),
            radius_mm=float(z.radius_mm),
            laenge_mm=float(z.laenge_mm),
        )
    try:
        e = finde_ebene(punkte, dreiecke, zelle, wissen=wissen)
        text = f"A = {_a(inhalt, laenge)}"
        normale = np.asarray(e.normale, dtype=np.float64)
        mitte = np.asarray(e.mittelpunkt_mm, dtype=np.float64)
    except ValueError:
        text = f"A = {_a(inhalt, laenge)}"
        normale, mitte = None, None
    return Messung(
        "flaeche",
        text,
        inhalt,
        mitte if mitte is not None else ort,
        dreiecke=tuple(gebiet),
        normale=normale,
    )


def messe_merkmal(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    ort: np.ndarray,
    wissen: Flaechenwissen,
    kantentoleranz_mm: float,
    kanten: Kanten | None = None,
    laenge: eh.Einheit = MM,
) -> Messung:
    """Das Merkmal unter dem Klick: eine Kante, wenn eine nah genug liegt, sonst die Fläche.

    Args:
        zelle: Das getroffene Dreieck.
        ort: Der getroffene Punkt.
        kantentoleranz_mm: Bis zu diesem Abstand zu einer Bauteilkante gilt der Klick als Kante.
        kanten: Die vorab gerechneten Kanten des Netzes; ohne Angabe werden sie hier gebaut.

    Returns:
        Bei einer Bohrung oder Kreiskante den Durchmesser, bei einer Fläche den Inhalt, bei
        einer Kante die Länge.
    """
    punkte = np.asarray(punkte, dtype=np.float64)
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    ort = np.asarray(ort, dtype=np.float64)
    if kanten is None:
        kanten = baue_kanten(dreiecke, wissen.marken)
    nummer = naechste_kante(punkte, kanten, ort, kantentoleranz_mm)
    if nummer is not None:
        return kante_bei(punkte, kanten, nummer, ort, laenge)
    return _flaeche(punkte, dreiecke, int(zelle), ort, wissen, laenge)
