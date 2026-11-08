"""Ebenen im Dreiecksnetz erkennen: Dreiecke in einer Ebene werden **eine** CAD-Fläche.

Nutzer (08.11.2026): Dreiecke, die alle in derselben Ebene liegen, zu einer CAD-Fläche zu
machen ist für CAD sehr gut (auswählen, bemaßen, Skizzenebene), auch wenn die Datei dadurch
kaum kleiner wird. Gemessen am 0,8-mm-Ergebnis (`spikes/b_ebenen_zylinder.py`):
Ebenen 9 bis 21 % der Fläche bei strenger, bis 42 % bei lockerer Auslegung; Zylinder
praktisch keine (die Zonenwände und Bohrungen sind schon exakte Zylinder aus dem Zonenweg).

Dieses Modul ist der reine Teil (NumPy, keine CAD-Bibliothek); die Flächen baut
`postprocess/cad_koerper.py`.

**Was es tut:**

1. `finde_ebenen`: Gebiete aus Dreiecken, die über Kanten zusammenhängen, deren Nachbarwinkel
   höchstens `EBENEN_WINKEL_GRAD` beträgt, und deren Knoten höchstens `EBENEN_TOLERANZ_MM` von der
   Ausgleichsebene abweichen. Kleine Gebiete (unter `EBENEN_MINDESTFLAECHE_MM2` oder mit nur einem
   Dreieck) gewinnen nichts und bleiben Dreiecke.
2. `projiziere_auf_ebenen`: Damit die Fläche **exakt** eben ist, rücken die Knoten des Gebiets in
   die Ebene (höchstens um die Toleranz). Ein Knoten an mehreren Ebenen geht auf die Schnittgerade
   oder den Schnittpunkt (kleinste Korrektur, die alle Ebenen erfüllt); die Nachbardreiecke
   bewegen sich mit, das Netz bleibt dicht. Treffen sich Ebenen an einem Knoten nicht in einem
   Punkt, werden die betroffenen Gebiete fallengelassen und bleiben Dreiecke.
3. `randschleifen`: der Rand je Gebiet als geordnete Knotenfolgen, außen zuerst (gegen den
   Uhrzeigersinn um die Normale), Löcher danach. Berührt sich ein Gebiet an einem Knoten selbst,
   gibt es keine Schleife und das Gebiet bleibt Dreiecke.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

EBENEN_WINKEL_GRAD: float = 1.0
"""Größter Winkel zwischen benachbarten Dreiecken eines Gebiets (Messung: 1 Grad streng)."""

EBENEN_TOLERANZ_MM: float = 0.02
"""Größte Abweichung eines Knotens von der Ausgleichsebene; darunter der Vereinfachungsfehler
von 0,05 mm (`vereinfachen.py`)."""

EBENEN_MINDESTFLAECHE_MM2: float = 10.0
"""Kleinere Gebiete bleiben Dreiecke. Gemessen nach der Vereinfachung: Mit 2 mm² gab es 1.267
Gebiete, im Median zwei Dreiecke (Flicken in Freiformflächen, für CAD ohne Wert); mit 20 mm²
97 Gebiete."""

EBENEN_MAX_VERSCHIEBUNG_MM: float = 0.05
"""Größte Verschiebung eines Knotens bei der Projektion. Fast parallele Ebenen an einem Knoten
schneiden sich weit weg (gemessen: Verschiebungen von 35 bis 116 mm); solche Gebiete bleiben
Dreiecke."""

EXAKT_MM: float = 1e-9
"""Wie genau die Knoten nach der Projektion in ihrer Ebene liegen müssen."""


@dataclass(frozen=True)
class Ebene:
    """Ein ebenes Gebiet: Dreiecke, Ebene (Normale nach außen, Punkt)."""

    dreiecke: np.ndarray
    normale: np.ndarray
    punkt: np.ndarray

    def abweichung(self, netz) -> tuple[np.ndarray, np.ndarray, float]:
        """(Normale, Punkt, größte Abweichung der Knoten in mm) für dieses Netz."""
        p = netz.vertices[np.unique(netz.faces[self.dreiecke])]
        return self.normale, self.punkt, float(np.abs((p - self.punkt) @ self.normale).max())


def _ausgleichsebene(knoten: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    mitte = knoten.mean(axis=0)
    _, _, vt = np.linalg.svd(knoten - mitte, full_matrices=False)
    n = vt[-1]
    return n, mitte, float(np.abs((knoten - mitte) @ n).max())


def finde_ebenen(
    netz,
    winkel_grad: float = EBENEN_WINKEL_GRAD,
    toleranz_mm: float = EBENEN_TOLERANZ_MM,
    mindestflaeche_mm2: float = EBENEN_MINDESTFLAECHE_MM2,
) -> list[Ebene]:
    """Die ebenen Gebiete eines Netzes (trimesh), nach dem ersten Dreieck geordnet."""
    adj = netz.face_adjacency
    winkel = np.degrees(netz.face_adjacency_angles)
    ok = winkel < winkel_grad
    n = len(netz.faces)
    graph = sp.coo_matrix((np.ones(int(ok.sum())), (adj[ok, 0], adj[ok, 1])), shape=(n, n))
    _, etikett = connected_components(graph, directed=False)
    zahl = np.bincount(etikett)
    ebenen: list[Ebene] = []
    for g in np.flatnonzero(zahl >= 2):
        ids = np.flatnonzero(etikett == g)
        if float(netz.area_faces[ids].sum()) < mindestflaeche_mm2:
            continue
        normale, punkt, abw = _ausgleichsebene(netz.vertices[np.unique(netz.faces[ids])])
        if abw > toleranz_mm:
            continue
        mittel = (netz.face_normals[ids] * netz.area_faces[ids][:, None]).sum(axis=0)
        if normale @ mittel < 0.0:
            normale = -normale
        ebenen.append(Ebene(ids, normale, punkt))
    return ebenen


def projiziere_auf_ebenen(
    knoten: np.ndarray, dreiecke: np.ndarray, ebenen: list[Ebene]
) -> tuple[np.ndarray, list[Ebene], float]:
    """Rückt die Knoten der Gebiete exakt in ihre Ebenen.

    Returns:
        ``(neue Knoten, gültige Ebenen, größte Verschiebung in mm)``. Gebiete, deren Ebenen sich
        an einem Knoten nicht vertragen, fehlen in der Liste; die übrigen sind danach exakt eben
        (Abweichung unter `EXAKT_MM`).
    """
    aktiv = list(range(len(ebenen)))
    for _ in range(len(ebenen) + 1):
        neu = np.array(knoten, dtype=np.float64, copy=True)
        if not aktiv:
            return neu, [], 0.0
        paare_v = np.concatenate([np.unique(dreiecke[ebenen[i].dreiecke]) for i in aktiv])
        paare_e = np.concatenate(
            [np.full(len(np.unique(dreiecke[ebenen[i].dreiecke])), i) for i in aktiv]
        )
        reihenfolge = np.argsort(paare_v, kind="stable")
        paare_v, paare_e = paare_v[reihenfolge], paare_e[reihenfolge]
        eindeutig, anfang, anzahl = np.unique(paare_v, return_index=True, return_counts=True)
        normalen = np.array([e.normale for e in ebenen])
        abstaende = np.array([e.normale @ e.punkt for e in ebenen])
        for c in np.unique(anzahl):
            sel = np.flatnonzero(anzahl == c)
            idx = anfang[sel][:, None] + np.arange(c)[None, :]
            plane = paare_e[idx]  # (m, c)
            n = normalen[plane]  # (m, c, 3)
            d = abstaende[plane]  # (m, c)
            x = neu[eindeutig[sel]]  # (m, 3)
            rest = np.einsum("mck,mk->mc", n, x) - d
            gram = np.einsum("mck,mjk->mcj", n, n)
            korrektur = np.linalg.pinv(gram, rcond=1e-9) @ rest[..., None]
            neu[eindeutig[sel]] = x - np.einsum("mck,mc->mk", n, korrektur[..., 0])
        # Verträglichkeit prüfen: exakt in der Ebene und keine große Verschiebung
        schritt = np.linalg.norm(neu - knoten, axis=1)
        schlecht = []
        for i in aktiv:
            ids = np.unique(dreiecke[ebenen[i].dreiecke])
            p = neu[ids]
            if (
                np.abs(p @ ebenen[i].normale - abstaende[i]).max() > EXAKT_MM
                or schritt[ids].max() > EBENEN_MAX_VERSCHIEBUNG_MM
            ):
                schlecht.append(i)
        if not schlecht:
            verschiebung = float(schritt.max())
            return neu, [ebenen[i] for i in aktiv], verschiebung
        aktiv = [i for i in aktiv if i not in set(schlecht)]
    return np.array(knoten, dtype=np.float64, copy=True), [], 0.0


def randschleifen(netz, dreiecke: np.ndarray) -> list[list[int]] | None:
    """Der Rand eines Gebiets als Knotenfolgen: außen zuerst, danach die Löcher.

    Der Umlaufsinn folgt den Dreiecken: Das Gebiet liegt links, die Außenschleife läuft also
    gegen den Uhrzeigersinn um die Normale, Löcher im Uhrzeigersinn.

    Returns:
        Die Schleifen, oder ``None``, wenn sich der Rand an einem Knoten berührt, es mehr als
        eine Außenschleife gibt oder ein Rand nicht schließt.
    """
    f = netz.faces[dreiecke]
    kanten = np.stack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], axis=1).reshape(-1, 2)
    vorhanden = {(int(a), int(b)) for a, b in kanten}
    rand = [(a, b) for a, b in vorhanden if (b, a) not in vorhanden]
    folge: dict[int, int] = {}
    for a, b in rand:
        if a in folge:
            return None  # Knoten, an dem sich der Rand berührt
        folge[a] = b
    schleifen: list[list[int]] = []
    besucht: set[int] = set()
    for start in sorted(folge):
        if start in besucht:
            continue
        schleife = [start]
        besucht.add(start)
        k = folge[start]
        while k != start:
            if k in besucht or k not in folge:
                return None
            schleife.append(k)
            besucht.add(k)
            k = folge[k]
        schleifen.append(schleife)

    mittel = (netz.face_normals[dreiecke] * netz.area_faces[dreiecke][:, None]).sum(axis=0)
    mittel /= np.linalg.norm(mittel)
    aussen, loecher = [], []
    for s in schleifen:
        p = netz.vertices[s]
        flaeche = 0.5 * float((np.cross(p, np.roll(p, -1, axis=0)) @ mittel).sum())
        (aussen if flaeche > 0.0 else loecher).append((abs(flaeche), s))
    if len(aussen) != 1:
        return None
    return [aussen[0][1]] + [s for _, s in sorted(loecher, reverse=True)]
