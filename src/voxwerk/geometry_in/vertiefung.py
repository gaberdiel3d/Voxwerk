# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein Schutzbereich um mehrere Flächen zugleich: Senkung, Sechskant, Bohrung (30.12.2026).

Wunsch des Nutzers: Wer die Flächen einer Senkung mit Strg wählt, bekommt **einen** Bereich. In
jeder Höhe längs der Achse gilt der Umriss der Flächen, rundherum um den Offset größer; die Höhe ist
die der Flächen. Ein gewählter Boden wird um denselben Offset ins Material dicker, und an beiden
Enden lässt sich der Bereich verlängern.

Der Bereich ist die Vereinigung konvexer **Abschnitte** (zwischen zwei Höhen, an denen Flächen
anfangen oder enden). Er enthält auch den Hohlraum; dort ist kein Material, also zählt er nicht.
Die Punkte stehen ohne Offset in der Datei, damit sich Offset und Verlängerung später ändern lassen.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

import numpy as np

from voxwerk.geometry_in.auswahl import Volumenauswahl, _normierte_achse, _pruefe_positiv

RICHTUNGEN_JE_KREIS = 48
"""Stützstellen des Kreises, um den der Umriss wächst (Abweichung unter 0,3 % des Offsets)."""

BODEN_KOSINUS = 0.94
"""Flächen, deren Normale höchstens 20 Grad von der Achse abweicht, gelten als Boden. [A]"""

HOEHENTOLERANZ_MM = 0.02
"""Höhen, die näher beieinander liegen, sind dieselbe."""

WOELBUNGSTOLERANZ_MM = 0.05
"""So weit dürfen Punkte einer Fläche innerhalb ihres Umrisses liegen."""

GROESSTE_LUECKE_GRAD = 150.0
"""Die Seitenflächen müssen rundherum liegen: Ein Dreieck hat Lücken von 120 Grad, zwei
gegenüberliegende Wände von 180. [A]"""

KREISTOLERANZ = 1e-3
"""Relative Abweichung vom Kreis, bis zu der ein Abschnitt ein Zylinder oder Kegel ist."""


def querachsen(achse: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Zwei Einheitsvektoren senkrecht zur Achse und zueinander."""
    u = np.cross(achse, np.eye(3)[int(np.argmin(np.abs(achse)))])
    u = u / np.linalg.norm(u)
    return u, np.cross(achse, u)


@dataclass(frozen=True)
class Vertiefung(Volumenauswahl):
    """Der gemeinsame Schutzbereich (Modulbeschreibung).

    `abschnitte` nennt je Eckpunkt die Nummer seines Abschnitts. `boden` hat je Abschnitt eine Zahl:
    0 für Seitenflächen, sonst +1 oder -1 für einen Boden, der in diese Richtung der Achse dicker
    wird.
    """

    name: str
    achse: np.ndarray
    eckpunkte_mm: np.ndarray
    abschnitte: np.ndarray
    boden: np.ndarray
    offset_mm: float
    verlaengern_vor_mm: float = 0.0
    verlaengern_zurueck_mm: float = 0.0
    kuerzen_mm: float = 0.0
    """Beide Enden um so viel kürzer (nur für die Überlappung beim Vereinigen)."""
    _koerper: tuple = field(init=False, repr=False, compare=False, default=())

    def __post_init__(self) -> None:
        punkte = np.asarray(self.eckpunkte_mm, dtype=np.float64)
        nummern = np.asarray(self.abschnitte)
        boden = np.asarray(self.boden)
        if punkte.ndim != 2 or punkte.shape[1] != 3 or not np.all(np.isfinite(punkte)):
            raise ValueError("Die Eckpunkte einer Vertiefung brauchen je drei endliche Zahlen.")
        if nummern.shape != (len(punkte),) or not np.array_equal(
            np.unique(nummern), np.arange(boden.size)
        ):
            raise ValueError(
                "Bei einer Vertiefung braucht jeder Eckpunkt die Nummer seines Abschnitts (ab 0, "
                "ohne Lücke), und 'boden' je Abschnitt eine Zahl."
            )
        if boden.ndim != 1 or not np.all(np.isin(boden, (-1, 0, 1))):
            raise ValueError("'boden' einer Vertiefung kennt nur die Werte -1, 0 und 1.")
        for feld in ("verlaengern_vor_mm", "verlaengern_zurueck_mm"):
            wert = float(getattr(self, feld))
            if not np.isfinite(wert) or wert < 0.0:
                raise ValueError(f"'{feld}' darf nicht negativ sein, angegeben ist {wert}.")
            object.__setattr__(self, feld, wert)
        object.__setattr__(self, "achse", _normierte_achse(self.achse))
        object.__setattr__(self, "offset_mm", _pruefe_positiv(self.offset_mm, "offset_mm"))
        object.__setattr__(self, "eckpunkte_mm", punkte)
        object.__setattr__(self, "abschnitte", nummern.astype(np.int64))
        object.__setattr__(self, "boden", boden.astype(np.int64))
        object.__setattr__(self, "_koerper", tuple(_huelle(p) for p in self._punktmengen()))

    def _beschreibung(self) -> str:
        return (
            f"gemeinsamer Bereich aus {self.boden.size} Abschnitten, Offset {self.offset_mm} mm, "
            f"Mitte {np.round(self.eckpunkte_mm.mean(axis=0), 2).tolist()}"
        )

    def grundpunkte(self) -> list[np.ndarray]:
        """Je Abschnitt die Punkte ohne Offset, aber mit Bodendicke und Verlängerung."""
        a = self.achse
        teile = []
        for i, seite in enumerate(self.boden):
            p = self.eckpunkte_mm[self.abschnitte == i]
            teile.append(np.vstack([p, p + seite * self.offset_mm * a]) if seite else p)
        hoehen = self.eckpunkte_mm @ a
        for richtung, weiter in (
            (1.0, self.verlaengern_vor_mm),
            (-1.0, self.verlaengern_zurueck_mm),
        ):
            ende = float(np.max(richtung * hoehen))
            if self.kuerzen_mm > 0.0:
                grenze = max(float(np.max(richtung * (t @ a))) for t in teile) - self.kuerzen_mm
                for i, t in enumerate(teile):
                    h = richtung * (t @ a)
                    if h.max() > grenze > h.min():
                        # Abschneiden, nicht verschieben: Eine Fase behält ihre Schräge.
                        koerper = _huelle(t)
                        teile[i] = _geschnitten(
                            (koerper.ecken, koerper.dreiecke), richtung * a, h.min(), grenze
                        )
            if weiter <= 0.0:
                continue
            # Der Umriss am Ende, gerade weitergeführt.
            am_ende = self.eckpunkte_mm[richtung * hoehen >= ende - HOEHENTOLERANZ_MM]
            if len(am_ende) < 3 or np.linalg.matrix_rank(am_ende - am_ende[0], tol=1e-6) < 2:
                letzter = int(self.abschnitte[int(np.argmax(richtung * hoehen))])
                am_ende = self.eckpunkte_mm[self.abschnitte == letzter]
            am_ende = am_ende - (am_ende @ a - richtung * ende)[:, None] * a
            teile.append(np.vstack([am_ende, am_ende + richtung * weiter * a]))
        return teile

    def _punktmengen(self) -> list[np.ndarray]:
        u, v = querachsen(self.achse)
        w = np.linspace(0.0, 2.0 * np.pi, RICHTUNGEN_JE_KREIS, endpoint=False)
        mengen = []
        for p in self.grundpunkte():
            winkel = np.concatenate([w, _kantenwinkel(p, u, v)])
            kreis = self.offset_mm * (np.outer(np.cos(winkel), u) + np.outer(np.sin(winkel), v))
            mengen.append((p[:, None, :] + kreis[None, :, :]).reshape(-1, 3))
        return mengen

    def huellen(self) -> list[tuple[np.ndarray, np.ndarray]]:
        """Je konvexem Körper seine Eckpunkte und die Dreiecke, Normalen nach außen."""
        return [(k.ecken, k.dreiecke) for k in self._koerper]

    def kreiskegel(self) -> list[tuple[np.ndarray, float, float, float] | None]:
        """Je Körper (Anfangspunkt, Radius dort, Radius am Ende, Länge) mit Offset, wenn er rund
        ist; sonst `None`. Daraus werden im CAD echte Zylinder und Kegel."""
        return [_kreiskegel(p, self.achse, self.offset_mm) for p in self.grundpunkte()]

    def enthaelt(self, punkte: np.ndarray) -> np.ndarray:
        p = np.atleast_2d(np.asarray(punkte, dtype=np.float64))
        drin = np.zeros(len(p), dtype=bool)
        for k in self._koerper:
            nah = np.flatnonzero(
                ~drin & np.all((p >= k.unten - 1e-9) & (p <= k.oben + 1e-9), axis=1)
            )
            if nah.size:
                drin[nah] = np.all(p[nah] @ k.normalen.T + k.abstaende <= 1e-9, axis=1)
        return drin

    def huellzylinder(self) -> list[tuple[np.ndarray, float, float]]:
        """Je Körper der Zylinder um die Achse, in dem er liegt: (Mitte, Radius, Länge)."""
        aus = []
        for k in self._koerper:
            h = k.ecken @ self.achse
            quer = k.ecken - np.outer(h, self.achse)
            mitte = 0.5 * (quer.min(axis=0) + quer.max(axis=0))
            mitte = mitte - (mitte @ self.achse) * self.achse
            radius = float(np.linalg.norm(quer - mitte, axis=1).max())
            aus.append((mitte + 0.5 * (h.min() + h.max()) * self.achse, radius, float(np.ptp(h))))
        return aus

    def eingerueckt(self, strecke_mm: float) -> Vertiefung:
        """Derselbe Bereich, an den Seiten und an beiden Enden um `strecke_mm` kleiner."""
        return replace(self, offset_mm=self.offset_mm - strecke_mm, kuerzen_mm=strecke_mm)


@dataclass(frozen=True)
class _Huelle:
    ecken: np.ndarray
    dreiecke: np.ndarray
    normalen: np.ndarray
    abstaende: np.ndarray
    unten: np.ndarray
    oben: np.ndarray


def _huelle(punkte: np.ndarray) -> _Huelle:
    from scipy.spatial import ConvexHull, QhullError

    try:
        h = ConvexHull(punkte)
    except QhullError:
        raise ValueError("Ein Abschnitt der Vertiefung hat keine Ausdehnung.") from None
    neu = np.full(len(punkte), -1, dtype=np.int64)
    neu[h.vertices] = np.arange(len(h.vertices))
    ecken, dreiecke = punkte[h.vertices], neu[h.simplices]
    a, b, c = (ecken[dreiecke[:, i]] for i in range(3))
    verkehrt = np.einsum("ij,ij->i", np.cross(b - a, c - a), h.equations[:, :3]) < 0.0
    dreiecke[verkehrt] = dreiecke[verkehrt][:, ::-1]
    ebenen = np.unique(np.round(h.equations, 10), axis=0)
    return _Huelle(
        ecken, dreiecke, ebenen[:, :3], ebenen[:, 3], ecken.min(axis=0), ecken.max(axis=0)
    )


def _kantenwinkel(punkte: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Die Richtungen senkrecht zu den Kanten des Umrisses: Eine gerade Wand rückt damit genau um
    den Offset nach außen und bleibt eben."""
    from scipy.spatial import ConvexHull, QhullError

    eben = np.column_stack([punkte @ u, punkte @ v])
    try:
        gleichungen = ConvexHull(eben).equations
    except (QhullError, ValueError):
        return np.empty(0)
    return np.unique(np.round(np.arctan2(gleichungen[:, 1], gleichungen[:, 0]), 9))


def _kreiskegel(punkte: np.ndarray, achse: np.ndarray, offset: float):
    h = punkte @ achse
    unten, oben = float(h.min()), float(h.max())
    if oben - unten <= HOEHENTOLERANZ_MM:
        return None
    u, v = querachsen(achse)
    eben = np.column_stack([punkte @ u, punkte @ v])
    enden = (h <= unten + HOEHENTOLERANZ_MM, h >= oben - HOEHENTOLERANZ_MM)
    if not np.all(enden[0] | enden[1]):
        return None
    kreise = []
    for ende in enden:
        p = eben[ende]
        if len(p) < 12:
            return None
        links = np.column_stack([2.0 * p, np.ones(len(p))])
        mx, my, c = np.linalg.lstsq(links, np.sum(p * p, axis=1), rcond=None)[0]
        r = float(np.sqrt(max(c + mx * mx + my * my, 0.0)))
        abweichung = np.abs(np.hypot(p[:, 0] - mx, p[:, 1] - my) - r)
        winkel = np.sort(np.arctan2(p[:, 1] - my, p[:, 0] - mx))
        luecke = np.max(np.diff(np.append(winkel, winkel[0] + 2.0 * np.pi)))
        if r <= 0.0 or abweichung.max() > KREISTOLERANZ * r or luecke > np.pi / 3.0:
            return None
        kreise.append((mx, my, r))
    (x0, y0, r0), (x1, y1, r1) = kreise
    if np.hypot(x1 - x0, y1 - y0) > KREISTOLERANZ * max(r0, r1):
        return None
    return x0 * u + y0 * v + unten * achse, r0 + offset, r1 + offset, oben - unten


# --------------------------------------------------------------------------- #
# Aus Flächen
# --------------------------------------------------------------------------- #

Flaeche = tuple[np.ndarray, np.ndarray]
"""Eckpunkte (n, 3) und Dreiecke (m, 3) einer Fläche, Normalen aus dem Material heraus."""


def _gueltig(flaeche: Flaeche) -> np.ndarray:
    p, d = flaeche
    return (
        np.linalg.norm(np.cross(p[d[:, 1]] - p[d[:, 0]], p[d[:, 2]] - p[d[:, 0]]), axis=1) > 2e-12
    )


def _normalen(flaeche: Flaeche) -> tuple[np.ndarray, np.ndarray]:
    p, d = flaeche
    kreuz = 0.5 * np.cross(p[d[:, 1]] - p[d[:, 0]], p[d[:, 2]] - p[d[:, 0]])
    inhalt = np.linalg.norm(kreuz, axis=1)
    gut = _gueltig(flaeche)
    return kreuz[gut] / inhalt[gut][:, None], inhalt[gut]


def achse_der_flaechen(flaechen: Sequence[Flaeche]) -> np.ndarray:
    """Die Richtung, um die die Flächen rundherum liegen; bei mehreren die, zu der die meiste
    Fläche parallel ist.

    Raises:
        ValueError: wenn es keine gibt.
    """
    teile = [_normalen(f) for f in flaechen]
    n = np.vstack([t[0] for t in teile])
    inhalt = np.concatenate([t[1] for t in teile])
    rund = np.round(n * np.where(n[:, [int(np.argmax(np.abs(n).sum(axis=0)))]] < 0, -1, 1), 3)
    _, erste, gruppe = np.unique(rund, axis=0, return_index=True, return_inverse=True)
    gewicht = np.bincount(gruppe.ravel(), weights=inhalt)
    beste = n[erste[np.argsort(-gewicht)[:24]]]
    i, j = np.triu_indices(len(beste), 1)
    kandidaten = np.vstack([np.cross(beste[i], beste[j]), beste])
    laenge = np.linalg.norm(kandidaten, axis=1)
    kandidaten = kandidaten[laenge > 0.1] / laenge[laenge > 0.1][:, None]
    parallel = (np.abs(n @ kandidaten.T) < 0.02).T @ inhalt
    for k in np.argsort(-parallel):
        if parallel[k] > 0.0 and _groesste_luecke(n, kandidaten[k]) <= GROESSTE_LUECKE_GRAD:
            achse = kandidaten[k]
            break
    else:
        raise ValueError("Die Flächen liegen nicht rundherum um eine gemeinsame Achse.")
    # Die Normalen der Seitenflächen legen die Achse genauer fest als zwei von ihnen.
    seiten = np.abs(n @ achse) < 0.02
    # `full_matrices` nur bei weniger als drei Zeilen: Sonst legt numpy eine Matrix Dreiecke mal
    # Dreiecke an (300.000 Dreiecke: 128 GB).
    gewichtet = n[seiten] * np.sqrt(inhalt[seiten])[:, None]
    achse = np.linalg.svd(gewichtet, full_matrices=len(gewichtet) < 3)[2][-1]
    return achse * np.sign(achse[int(np.argmax(np.abs(achse)))])


def _groesste_luecke(normalen: np.ndarray, achse: np.ndarray) -> float:
    """Der größte Winkel (Grad) um die Achse, in dem keine Seitenfläche steht."""
    seiten = normalen[np.abs(normalen @ achse) <= BODEN_KOSINUS]
    if not len(seiten):
        return 360.0
    u, v = querachsen(achse)
    winkel = np.sort(np.degrees(np.arctan2(seiten @ v, seiten @ u)))
    return float(np.max(np.diff(np.append(winkel, winkel[0] + 360.0))))


def _nach_aussen(f: Flaeche, seiten: Sequence[Flaeche], u: np.ndarray, v: np.ndarray) -> bool:
    """Ob die Fläche von der Mitte aller Seitenflächen wegzeigt."""
    alle = np.vstack([p[np.unique(d)] for p, d in seiten])
    quer = np.vstack([u, v])
    mitte = 0.5 * ((alle @ quer.T).min(axis=0) + (alle @ quer.T).max(axis=0))
    p, d = f
    n, inhalt = _normalen(f)
    ecken = p[d].mean(axis=1)[_gueltig(f)] @ quer.T - mitte
    return bool(np.einsum("ij,ij->i", ecken, n @ quer.T) @ inhalt >= 0.0)


def _geschnitten(flaeche: Flaeche, achse: np.ndarray, unten: float, oben: float) -> np.ndarray:
    """Die Punkte der Fläche zwischen zwei Höhen, mit den Schnittpunkten auf beiden Höhen."""
    p, d = flaeche
    h = p @ achse
    kanten = np.unique(np.sort(np.vstack([d[:, [0, 1]], d[:, [1, 2]], d[:, [2, 0]]])), axis=0)
    benutzt = np.unique(d)
    innen = benutzt[(h[benutzt] >= unten - 1e-9) & (h[benutzt] <= oben + 1e-9)]
    teile = [p[innen]]
    for hoehe in (unten, oben):
        a, b = kanten[:, 0], kanten[:, 1]
        schneidet = (h[a] - hoehe) * (h[b] - hoehe) < 0.0
        a, b = a[schneidet], b[schneidet]
        t = (hoehe - h[a]) / (h[b] - h[a])
        teile.append(p[a] + t[:, None] * (p[b] - p[a]))
    return np.vstack(teile)


def _stufen(werte: np.ndarray) -> list[float]:
    """Sortierte Höhen, nahe beieinander liegende zusammengefasst."""
    aus: list[float] = []
    for w in np.sort(werte):
        if not aus or w - aus[-1] > HOEHENTOLERANZ_MM:
            aus.append(float(w))
    return aus


def vertiefung_aus_flaechen(flaechen: Sequence[Flaeche], offset_mm: float = 1.0) -> Vertiefung:
    """Der gemeinsame Bereich um zusammenhängende Flächen rund um eine Achse.

    Raises:
        ValueError: wenn die Flächen keinen geschlossenen, überall nach außen gewölbten Umriss
            haben; dann passt ein gemeinsamer Bereich nicht.
    """
    achse = achse_der_flaechen(flaechen)
    seiten, boeden = [], []
    for f in flaechen:
        n, inhalt = _normalen(f)
        laengs = n @ achse
        if np.all(np.abs(laengs) > BODEN_KOSINUS):
            # Die Normale zeigt aus dem Material, dicker wird der Boden also gegen sie.
            boeden.append((f[0][np.unique(f[1])], -int(np.sign(laengs @ inhalt))))
        else:
            seiten.append(f)
    u, v = querachsen(achse)

    if any(_nach_aussen(f, seiten, u, v) for f in seiten):
        # Um einen Körper herum hieße der Umriss: alles darin schützen.
        raise ValueError("Unter den Flächen ist eine Außenseite, keine Wand einer Vertiefung.")

    spannen = []
    for p, d in seiten:
        h = p[np.unique(d)] @ achse
        spannen.append((float(h.min()), float(h.max())))
    stufen = _stufen(np.ravel(spannen))
    punkte, nummern, boden = [], [], []

    def dazu(p: np.ndarray, seite: int) -> None:
        nummern.append(np.full(len(p), len(boden)))
        punkte.append(p)
        boden.append(seite)

    for unten, oben in zip(stufen[:-1], stufen[1:], strict=True):
        teile = [
            _geschnitten(f, achse, unten, oben)
            for f, (von, bis) in zip(seiten, spannen, strict=True)
            if min(bis, oben) - max(von, unten) > HOEHENTOLERANZ_MM
        ]
        if teile:
            dazu(_ausgeduennt(np.vstack(teile), achse, unten, oben), 0)
    alle = np.vstack(punkte)
    for p, seite in boeden:
        if not _liegt_im_umriss(p, alle, u, v):
            raise ValueError("Der Boden reicht über die Seitenflächen hinaus.")
        dazu(_umriss(p, u, v), seite)
    return Vertiefung(
        name="?",
        achse=achse,
        eckpunkte_mm=np.vstack(punkte),
        abschnitte=np.concatenate(nummern),
        boden=np.array(boden),
        offset_mm=offset_mm,
    )


def _umriss(p: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    from scipy.spatial import ConvexHull, QhullError

    try:
        return p[ConvexHull(np.column_stack([p @ u, p @ v])).vertices]
    except (QhullError, ValueError):
        raise ValueError("Eine Fläche hat von der Achse aus gesehen keine Ausdehnung.") from None


def _ausgeduennt(p: np.ndarray, achse: np.ndarray, unten: float, oben: float) -> np.ndarray:
    """Nur die Ecken des Umrisses an beiden Enden, wenn der Abschnitt überall nach außen gewölbt
    ist.

    Raises:
        ValueError: wenn Flächen innerhalb des Umrisses liegen (Stern, Nut).
    """
    from scipy.spatial import ConvexHull, QhullError

    try:
        huelle = ConvexHull(p)
    except QhullError:
        raise ValueError("Die Seitenflächen umschließen keinen Raum.") from None
    # Zur Seite hin muss jeder Punkt außen liegen; Deckel und Boden der Hülle zählen dabei nicht.
    mantel = huelle.equations[np.abs(huelle.equations[:, :3] @ achse) < 0.999]
    tiefe = -np.max(p @ mantel[:, :3].T + mantel[:, 3], axis=1)
    if tiefe.max() > WOELBUNGSTOLERANZ_MM:
        raise ValueError("Der Umriss der Flächen ist nicht überall nach außen gewölbt.")
    ecken = p[huelle.vertices]
    h = ecken @ achse
    # Zwischenpunkte auf geraden Seiten tragen nichts bei; fast gleiche Höhen werden dieselben.
    nah_unten, nah_oben = h <= unten + HOEHENTOLERANZ_MM, h >= oben - HOEHENTOLERANZ_MM
    ziel = np.where(nah_unten, unten, np.where(nah_oben, oben, h))
    return ecken + (ziel - h)[:, None] * achse


def _liegt_im_umriss(p: np.ndarray, alle: np.ndarray, u: np.ndarray, v: np.ndarray) -> bool:
    from scipy.spatial import ConvexHull

    h = ConvexHull(np.column_stack([alle @ u, alle @ v])).equations
    eben = np.column_stack([p @ u, p @ v])
    return bool(np.max(eben @ h[:, :2].T + h[:, 2]) <= WOELBUNGSTOLERANZ_MM)


def vertiefung_aus_kreisen(
    mitte: np.ndarray, achse: np.ndarray, laenge: float, radien: tuple[float, float]
) -> Vertiefung:
    """Der Bereich um eine Bohrung, einen Zapfen oder eine einzelne Senkung (Offset 1 mm).

    `radien` gelten bei `mitte - achse * laenge / 2` und am anderen Ende.
    """
    a = _normierte_achse(achse)
    groesste = int(np.argmax(np.abs(a)))
    if a[groesste] < 0.0:
        a, radien = -a, radien[::-1]
    u, v = querachsen(a)
    w = np.linspace(0.0, 2.0 * np.pi, RICHTUNGEN_JE_KREIS, endpoint=False)
    kreis = np.outer(np.cos(w), u) + np.outer(np.sin(w), v)
    m = np.asarray(mitte, dtype=np.float64)
    punkte = np.vstack(
        [m + s * 0.5 * laenge * a + r * kreis for s, r in zip((-1.0, 1.0), radien, strict=True)]
    )
    return Vertiefung(
        name="?",
        achse=a,
        eckpunkte_mm=punkte,
        abschnitte=np.zeros(len(punkte), dtype=np.int64),
        boden=np.zeros(1, dtype=np.int64),
        offset_mm=1.0,
    )


def zusammenhaengende(flaechen: Sequence[Flaeche], toleranz_mm: float = 1e-3) -> list[list[int]]:
    """Welche Flächen aneinandergrenzen (gemeinsame Kante): Gruppen von Nummern, aufsteigend."""
    from scipy.spatial import cKDTree

    baeume = [cKDTree(p[np.unique(d)]) for p, d in flaechen]
    gruppen: list[list[int]] = []
    for i, baum in enumerate(baeume):
        nachbarn = [
            g for g in gruppen if any(baum.count_neighbors(baeume[j], toleranz_mm) >= 2 for j in g)
        ]
        gruppen = [g for g in gruppen if g not in nachbarn]
        gruppen.append(sorted([i, *(j for g in nachbarn for j in g)]))
    return sorted(gruppen)
