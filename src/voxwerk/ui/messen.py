# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Messen am Netz: Ecke, Kante, Fläche, Bohrung und Zapfen, und der Abstand zweier davon.

Die Rechnung steht hier, ohne Qt, damit sie sich an Körpern mit bekannten Maßen prüfen lässt
(`tests/test_messen.py`). Das Fenster zeigt nur, was `Messung` sagt.

**Kanten sind die Grenzen zwischen zwei Flächen.** Eine Netzkante gehört zu einer Bauteilkante,
wenn die beiden Dreiecke an ihr zu verschiedenen Flächen gehören (`Flaechenwissen.marken`: aus
dem CAD, wenn es das gibt, sonst aus dem Knickwinkel) oder wenn sie nur ein Dreieck hat. Eine Kante
ist die zusammenhängende Kette solcher Netzkanten zwischen **demselben Flächenpaar**: Der Rand
eines Loches in einer Ebene ist so eine Kette, ebenso die Kante eines Quaders. An Ecken endet sie,
weil dort das Flächenpaar wechselt. Passt eine geschlossene Kette auf einen Kreis, gibt es den
Durchmesser.

**Zwischen zwei Merkmalen** zählt der kürzeste Abstand, nicht die angeklickten Stellen (Nutzer,
01.01.2027; `ui/abstand.py`). Runde Merkmale (Bohrung, Zapfen, Kreiskante) geben dazu den Abstand
ihrer Mitte oder Achse (Nutzer, 21.11.2026).

Zahlen mit Komma (Anzeige, wie überall im Programm).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

from voxwerk.ui import einheiten as eh
from voxwerk.ui import zahlen
from voxwerk.ui.abstand import kuerzeste_verbindung
from voxwerk.ui.flaechen import (
    KREIS_SAUBER,
    Flaechenwissen,
    _kreis,
    finde_ebene,
    finde_zylinder,
)

MINDESTPUNKTE_KREIS = 8
"""Weniger Punkte ergeben keinen belastbaren Kreis (ein Sechseck ist kein Loch)."""

EBEN = 0.02
"""Verhältnis dritter zu erstem Singulärwert, unter dem eine Punktwolke als eben gilt."""

GERADE = 0.01
"""Verhältnis zweiter zu erstem Singulärwert, unter dem eine Punktwolke als gerade gilt."""

ECKE_GRAD = 30.0
"""Laufen zwei Kanten mit weniger Knick ineinander, ist dort keine Ecke: So liegen die Teilstücke
eines Kreises im Netz aneinander. [A]"""

EPS_MM = 1e-6
"""Kürzer ist kein Abstand mehr, die beiden Stellen berühren sich."""

RUNDEN = 50
"""Höchstens so oft rücken die Enden auf den Kreis nach; meist reichen wenige."""

PARALLEL = 0.02
"""Betrag des Kreuzprodukts zweier Einheitsachsen, unter dem sie als parallel gelten."""


@dataclass(frozen=True)
class Messung:
    """Was eine Messung zeigt: ein Text, ein Maß und was im Bild hervorgehoben wird."""

    art: str
    """`flaeche`, `bohrung`, `zapfen`, `kante`, `kreiskante`, `bogen`, `ecke` oder
    `paar` (zwei Merkmale)."""
    angaben: tuple[tuple[str, str], ...]
    """Je Maß der Name in Worten und der Wert mit Einheit."""
    wert_mm: float
    """Das Hauptmaß: Abstand, Fläche in mm², Durchmesser oder Länge."""
    ort: np.ndarray
    """Der angeklickte Punkt, bei einer Ecke sie selbst; dort steht A oder B."""
    dreiecke: tuple[int, ...] = ()
    """Die hervorgehobene Fläche, als Dreiecke des Netzes."""
    ecken: np.ndarray | None = None
    """Die Ecken dieser Dreiecke, Form `(k, 3, 3)`."""
    segmente: np.ndarray | None = None
    """Hervorgehobene Linien, Form `(k, 2, 3)`."""
    von_nach: np.ndarray | None = None
    """Bei einem Paar: wo die kürzeste Verbindung auf beiden liegt, Form `(2, 3)`; dort stehen dann
    A und B."""
    mitte: np.ndarray | None = None
    """Bei einem runden Merkmal: der Mittelpunkt (auch bei einem Bogen)."""
    achse: np.ndarray | None = None
    """Bei einem runden Merkmal: die Achse (Einheitsvektor)."""
    radius_mm: float = 0.0
    laenge_mm: float = 0.0
    """Bei einer Bohrung oder einem Zapfen: die Länge längs der Achse (Kreiskante: 0)."""
    normale: np.ndarray | None = None
    """Bei einer ebenen Fläche: die Normale."""

    def form(self) -> np.ndarray:
        """Dreiecke, Strecken oder ein Punkt, Form `(k, m, 3)` (`ui/abstand.py`)."""
        if self.ecken is not None:
            return self.ecken
        return self.ort[None, None] if self.segmente is None else self.segmente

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


def messe_zwischen(a: Messung, b: Messung, laenge: eh.Einheit = MM) -> Messung:
    """Der kürzeste Abstand zweier Merkmale, nicht der Abstand der angeklickten Stellen.

    Dazu kommt bei Rundem der Abstand der Mitten oder Achsen (`_zur_mitte`). Zwei parallele ebene
    Flächen geben ihren Abstand senkrecht dazu, auch wenn sie versetzt liegen.
    """
    if _parallel(a.normale, b.normale):
        weg = float((b.ort - a.ort) @ a.normale)
        if abs(weg) > EPS_MM:
            linie = np.stack([a.ort, a.ort + a.normale * weg])
            return Messung(
                "paar",
                (("Abstand der Flächen", _l(abs(weg), laenge)),),
                abs(weg),
                linie.mean(axis=0),
                segmente=linie[None],
            )
    mitten = _zur_mitte(a, b)
    linie = _auf_die_rundung(a, b, kuerzeste_verbindung(a.form(), b.form()))
    masse = [*mitten, ("Kleinster Abstand", linie)]
    angaben = [(name, _l(float(np.linalg.norm(z[1] - z[0])), laenge)) for name, z in masse]
    if a.ist_rund and b.ist_rund and not _parallel(a.achse, b.achse):
        winkel = np.degrees(np.arcsin(min(1.0, np.linalg.norm(np.cross(a.achse, b.achse)))))
        angaben.insert(0, ("Winkel der Achsen", f"{_zahl(float(winkel), 1)}°"))
    return Messung(
        "paar",
        tuple(angaben),
        float(np.linalg.norm(masse[0][1][1] - masse[0][1][0])),
        linie.mean(axis=0),
        segmente=np.stack([z for _name, z in masse]),
        von_nach=linie if np.linalg.norm(linie[1] - linie[0]) > EPS_MM else None,
    )


def _parallel(a: np.ndarray | None, b: np.ndarray | None) -> bool:
    return a is not None and b is not None and bool(np.linalg.norm(np.cross(a, b)) < PARALLEL)


def _zur_mitte(a: Messung, b: Messung) -> list[tuple[str, np.ndarray]]:
    """Was man an Rundem außerdem wissen will: Abstand der Mitten, der Achsen oder zur Mitte.

    Leer, wenn es dort nichts zu messen gibt, etwa von einer Bohrung zur Fläche, in der sie sitzt.
    """
    if a.ist_rund and b.ist_rund:
        kreuz, weg = np.cross(a.achse, b.achse), b.mitte - a.mitte
        if np.linalg.norm(kreuz) < PARALLEL:
            # Was längs der Achse versetzt ist, zählt für den Mittenabstand nicht.
            quer = weg - (weg @ a.achse) * a.achse
            return [("Abstand der Mitten", np.stack([a.mitte, a.mitte + quer]))]
        # Geneigte oder windschiefe Achsen: das gemeinsame Lot der beiden Geraden.
        s = np.linalg.det(np.stack([weg, b.achse, kreuz])) / (kreuz @ kreuz)
        t = np.linalg.det(np.stack([weg, a.achse, kreuz])) / (kreuz @ kreuz)
        return [("Abstand der Achsen", np.stack([a.mitte + s * a.achse, b.mitte + t * b.achse]))]
    if b.mitte is None:
        a, b = b, a
    if b.mitte is None or b.achse is None or a.mitte is not None:
        return []
    lang = b.laenge_mm > 0.0
    name = "Abstand zur Achse" if lang else "Abstand zur Mitte"
    if a.art == "flaeche":
        if a.normale is None or abs(float(a.normale @ b.achse)) > PARALLEL:
            return []
        linie = np.stack([b.mitte, b.mitte + ((a.ort - b.mitte) @ a.normale) * a.normale])
    elif lang:
        # Die Achse so weit verlängert, wie `a` reicht: gemessen wird quer zu ihr.
        hoehen = np.append((a.form().reshape(-1, 3) - b.mitte) @ b.achse, 0.0)
        ende = b.mitte + np.outer([hoehen.min() - 1.0, hoehen.max() + 1.0], b.achse)
        linie = np.stack(kuerzeste_verbindung(ende[None], a.form()))
    else:
        linie = np.stack(kuerzeste_verbindung(b.mitte[None, None], a.form()))
    return [(name, linie)] if np.linalg.norm(linie[1] - linie[0]) > EPS_MM else []


def _auf_die_rundung(a: Messung, b: Messung, paar) -> np.ndarray:
    """Im Netz ist Rundes ein Vieleck; hier rücken die Enden auf den wirklichen Kreis.

    Abwechselnd sucht jedes Ende den nächsten Punkt zum anderen, bis sich nichts mehr bewegt.
    """
    linie = np.stack(paar)
    if (a.mitte is None and b.mitte is None) or np.linalg.norm(linie[1] - linie[0]) <= EPS_MM:
        return linie
    for _ in range(RUNDEN):
        neu = np.stack([_naechster(linie[1], a), _naechster(linie[0], b)])
        fertig = np.abs(neu - linie).max() < EPS_MM
        linie = neu
        if fertig:
            break
    return linie


def _naechster(p: np.ndarray, m: Messung) -> np.ndarray:
    """Der Punkt auf `m`, der `p` am nächsten liegt; auf Rundem der auf dem wirklichen Kreis."""
    im_netz = kuerzeste_verbindung(p[None, None], m.form())[1]
    if m.mitte is None or m.achse is None:
        return im_netz
    hoehe = float((p - m.mitte) @ m.achse)
    quer = p - m.mitte - hoehe * m.achse
    if np.linalg.norm(quer) <= EPS_MM:
        return im_netz
    hoehe = float(np.clip(hoehe, -0.5 * m.laenge_mm, 0.5 * m.laenge_mm))
    aussen = quer / np.linalg.norm(quer)
    rund = m.mitte + hoehe * m.achse + 0.5 * m.wert_mm * aussen
    # Nur, wo die Fläche oder der Bogen auch ist: Dort liegt das Netz fast genau darunter.
    rest = rund - kuerzeste_verbindung(rund[None, None], m.form())[1]
    radial = abs(float(rest @ aussen))
    neben = float(np.linalg.norm(rest - (rest @ aussen) * aussen))
    return rund if neben <= 0.3 * radial + EPS_MM else im_netz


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


def ecke_an(
    punkte: np.ndarray, kanten: Kanten, nummer: int, ort: np.ndarray, toleranz_mm: float
) -> np.ndarray | None:
    """Die Ecke am näheren Ende des Segments `nummer`; `None`, wenn sie zu weit vom Klick liegt oder
    die Kante dort nur weiterläuft."""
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
    return punkte[i]


def ecke_unter_klick(
    punkte: np.ndarray, scharfe: Kanten, ort: np.ndarray, toleranz_mm: float
) -> np.ndarray | None:
    """Die Ecke, die ein Klick beim Messen wählt. An kurzen Kanten nur das äußere Viertel, sonst
    ließe sich die Kante selbst nicht anklicken."""
    nummer = naechste_kante(punkte, scharfe, ort, toleranz_mm)
    if nummer is None:
        return None
    weg = np.diff(punkte[scharfe.segmente[_kette(scharfe, nummer)]], axis=1)
    lang = float(np.linalg.norm(weg, axis=2).sum())
    return ecke_an(punkte, scharfe, nummer, ort, min(toleranz_mm, 0.25 * lang))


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

    lang = ("Länge", _l(laenge, einheit))
    if len(p) >= 2 and s[0] > 0 and (len(s) < 2 or s[1] / s[0] < GERADE):
        return Messung("kante", (lang,), laenge, ort, segmente=segmente)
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
                    (("Durchmesser", _l(2 * radius, einheit)),),
                    2.0 * radius,
                    ort,
                    segmente=segmente,
                    mitte=kreis_3d,
                    achse=achse,
                    radius_mm=float(radius),
                )
            return Messung(
                "bogen",
                (("Radius", _l(radius, einheit)), lang),
                2.0 * radius,
                ort,
                segmente=segmente,
                mitte=kreis_3d,
                achse=achse,
            )
    return Messung("kante", (lang,), laenge, ort, segmente=segmente)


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
        achse = np.asarray(z.achse, dtype=np.float64)
        return Messung(
            was,
            (
                ("Durchmesser", _l(2 * z.radius_mm, laenge)),
                ("Länge", _l(z.laenge_mm, laenge)),
            ),
            2.0 * z.radius_mm,
            ort,
            dreiecke=tuple(gebiet),
            ecken=ecken,
            mitte=np.asarray(z.mittelpunkt_mm, dtype=np.float64),
            achse=achse / np.linalg.norm(achse),
            radius_mm=float(z.radius_mm),
            laenge_mm=float(z.laenge_mm),
        )
    try:
        e = finde_ebene(punkte, dreiecke, zelle, wissen=wissen)
        normale = np.asarray(e.normale, dtype=np.float64)
    except ValueError:
        normale = None
    return Messung(
        "flaeche",
        (("Flächeninhalt", _a(inhalt, laenge)),),
        inhalt,
        ort,
        dreiecke=tuple(gebiet),
        ecken=ecken,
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
    scharfe: Kanten | None = None,
) -> Messung:
    """Das Merkmal unter dem Klick: eine Ecke oder Kante, wenn eine nah genug liegt, sonst die
    Fläche.

    Args:
        zelle: Das getroffene Dreieck.
        ort: Der getroffene Punkt.
        kantentoleranz_mm: Bis zu diesem Abstand zu einer Bauteilkante gilt der Klick als Kante.
        kanten: Die vorab gerechneten Kanten des Netzes; ohne Angabe werden sie hier gebaut.
        scharfe: Nur die scharfen Kanten (`bezug.scharfe_kanten`); ohne Angabe gibt es keine Ecken.

    Returns:
        Bei einer Bohrung oder Kreiskante den Durchmesser, bei einer Fläche den Inhalt, bei
        einer Kante die Länge.
    """
    punkte = np.asarray(punkte, dtype=np.float64)
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    ort = np.asarray(ort, dtype=np.float64)
    if scharfe is not None:
        ecke = ecke_unter_klick(punkte, scharfe, ort, kantentoleranz_mm)
        if ecke is not None:
            return Messung("ecke", (), 0.0, ecke)
    if kanten is None:
        kanten = baue_kanten(dreiecke, wissen.marken)
    nummer = naechste_kante(punkte, kanten, ort, kantentoleranz_mm)
    if nummer is not None:
        return kante_bei(punkte, kanten, nummer, ort, laenge)
    return _flaeche(punkte, dreiecke, int(zelle), ort, wissen, laenge)
