# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

EBENEN_TOLERANZ_MM: float = 0.05
"""Größte Abweichung eines Knotens von der Ausgleichsebene. So groß wie der Fehler der
Vereinfachung (`vereinfachen.py`, 0,05 mm): Eine ebene Fläche, die die Vereinfachung leicht
verbeult hat, soll wieder eine Ebene werden. Gemessen am 0,8-mm-Ergebnis: mit 0,02 mm werden
19,7 %, mit 0,05 mm 54,8 % der Oberfläche zu gültigen Ebenen."""

EBENEN_MINDESTFLAECHE_MM2: float = 10.0
"""Kleinere Gebiete bleiben Dreiecke. Gemessen nach der Vereinfachung: Mit 2 mm² gab es 1.267
Gebiete, im Median zwei Dreiecke (Flicken in Freiformflächen, für CAD ohne Wert); mit 20 mm²
97 Gebiete."""

EBENEN_MAX_VERSCHIEBUNG_MM: float = 0.1
"""Größte Verschiebung eines Knotens bei der Projektion. Fast parallele Ebenen an einem Knoten
schneiden sich weit weg (gemessen: Verschiebungen von 35 bis 116 mm); solche Gebiete bleiben
Dreiecke."""

EBENEN_REST_ANTEIL: float = 0.5
"""Ein Gebiet, das die Toleranz überschreitet, wird am Rand abgetragen. Es bleibt nur, wenn
mindestens dieser Anteil seiner Fläche übrig bleibt; sonst war es keine Ebene mit einem Saum,
sondern eine gekrümmte Fläche (Kugel: bleibt ohne Ebene). [A] -- der Anteil ist gewählt."""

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


EBENEN_GLEICH_WINKEL_GRAD: float = 3.0
"""Gebiete, die sich berühren und deren Ebenen um weniger als das gegeneinander geneigt sind,
gelten als dieselbe Ebene, wenn eine gemeinsame Ausgleichsebene ihre Knoten innerhalb der
Toleranz trifft. Gemessen am 0,8-mm-Ergebnis stießen 87 + 47 Knoten an zwei Ebenen unter 3 Grad,
fast alle mit Verschiebungen über 0,1 mm; es waren Teile derselben Fläche."""


def _ebene_der_gruppe(netz, marke: np.ndarray, gruppe: int):
    ids = np.flatnonzero(marke == gruppe)
    return _ausgleichsebene(netz.vertices[np.unique(netz.faces[ids])])


def _beschneide(netz, ids: np.ndarray, toleranz_mm: float, mindestflaeche_mm2: float):
    """Trägt den Rand eines Gebiets ab, bis seine Knoten in der Toleranz liegen.

    Ein Gebiet hängt über Nachbarwinkel unter dem Grenzwinkel zusammen, auch wenn sich diese
    Winkel über viele Dreiecke zu einer leichten Krümmung summieren: eine große Ebene mit einem
    sanft gebogenen Saum. Als Ganzes hält sie die Toleranz nicht, und früher fiel sie
    komplett heraus (gemessen: 3941 mm² Ebene wegen 0,005 mm). Jetzt fallen die Dreiecke mit
    Knoten außerhalb der Toleranz weg; der größte zusammenhängende Rest wird neu angepasst.

    Returns:
        Die Dreiecke des Rests, oder ``None``, wenn nichts Ebenes bleibt (zu wenig Fläche).
    """
    ursprung = float(netz.area_faces[ids].sum())
    for _ in range(25):
        knoten_ids = np.unique(netz.faces[ids])
        n, mitte, abw = _ausgleichsebene(netz.vertices[knoten_ids])
        if abw <= toleranz_mm:
            return ids
        abstand = np.zeros(len(netz.vertices))
        abstand[knoten_ids] = np.abs((netz.vertices[knoten_ids] - mitte) @ n)
        behalten = ids[abstand[netz.faces[ids]].max(axis=1) <= toleranz_mm]
        if len(behalten) < 2:
            return None
        # größter zusammenhängender Rest (über Kanten)
        adj = netz.face_adjacency
        in_rest = np.zeros(len(netz.faces), dtype=bool)
        in_rest[behalten] = True
        kante = in_rest[adj[:, 0]] & in_rest[adj[:, 1]]
        graph = sp.coo_matrix(
            (np.ones(int(kante.sum())), (adj[kante, 0], adj[kante, 1])),
            shape=(len(netz.faces), len(netz.faces)),
        )
        _, etikett = connected_components(graph, directed=False)
        zahl = np.bincount(etikett[behalten], weights=netz.area_faces[behalten])
        bester = int(np.argmax(zahl))
        neu = behalten[etikett[behalten] == bester]
        flaeche = float(netz.area_faces[neu].sum())
        if len(neu) < 2 or flaeche < max(mindestflaeche_mm2, EBENEN_REST_ANTEIL * ursprung):
            return None
        if len(neu) == len(ids):
            return None
        ids = neu
    return None


def _gleiche_ebenen(netz, regionen: list[np.ndarray], toleranz_mm: float) -> np.ndarray:
    """Gruppennummer je Gebiet: Berührende Gebiete mit gemeinsamer Ebene bekommen dieselbe."""
    n = len(regionen)
    ebene = [_ausgleichsebene(netz.vertices[np.unique(netz.faces[r])]) for r in regionen]
    normalen = np.array([e[0] for e in ebene])
    knoten_von = [np.unique(netz.faces[r]) for r in regionen]
    je_knoten: dict[int, list[int]] = {}
    for i, k in enumerate(knoten_von):
        for v in k:
            je_knoten.setdefault(int(v), []).append(i)
    paare: set[tuple[int, int]] = set()
    for liste in je_knoten.values():
        for a in range(len(liste)):
            for b in range(a + 1, len(liste)):
                paare.add((liste[a], liste[b]))
    kandidaten = []
    for i, j in paare:
        w = np.degrees(np.arccos(np.clip(abs(normalen[i] @ normalen[j]), -1.0, 1.0)))
        if w < EBENEN_GLEICH_WINKEL_GRAD:
            kandidaten.append((w, i, j))
    kandidaten.sort()
    eltern = list(range(n))

    def wurzel(x: int) -> int:
        while eltern[x] != x:
            eltern[x] = eltern[eltern[x]]
            x = eltern[x]
        return x

    mitglieder = {i: [i] for i in range(n)}
    for _, i, j in kandidaten:
        ri, rj = wurzel(i), wurzel(j)
        if ri == rj:
            continue
        gemeinsam = np.unique(
            np.concatenate([knoten_von[m] for m in mitglieder[ri] + mitglieder[rj]])
        )
        _, _, abw = _ausgleichsebene(netz.vertices[gemeinsam])
        if abw <= toleranz_mm:
            eltern[rj] = ri
            mitglieder[ri] = mitglieder[ri] + mitglieder.pop(rj)
    return np.array([wurzel(i) for i in range(n)])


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
    regionen: list[np.ndarray] = []
    for g in np.flatnonzero(zahl >= 2):
        ids = np.flatnonzero(etikett == g)
        if float(netz.area_faces[ids].sum()) < 0.25 * mindestflaeche_mm2:
            continue
        rest = _beschneide(netz, ids, toleranz_mm, mindestflaeche_mm2)
        if rest is not None:
            regionen.append(rest)
    if not regionen:
        return []
    gruppe = _gleiche_ebenen(netz, regionen, toleranz_mm)

    # Dreiecke tragen die Nummer ihrer Ebenengruppe; Gebiete sind die Zusammenhangsgebiete
    # (über Kanten) innerhalb einer Gruppe.
    marke = np.full(n, -1, dtype=np.int64)
    for ids, g in zip(regionen, gruppe, strict=True):
        marke[ids] = g
    gleich = (marke[adj[:, 0]] == marke[adj[:, 1]]) & (marke[adj[:, 0]] >= 0)
    graph2 = sp.coo_matrix(
        (np.ones(int(gleich.sum())), (adj[gleich, 0], adj[gleich, 1])), shape=(n, n)
    )
    _, etikett2 = connected_components(graph2, directed=False)
    ebenen: list[Ebene] = []
    for g2 in np.unique(etikett2[marke >= 0]):
        ids = np.flatnonzero((etikett2 == g2) & (marke >= 0))
        if len(ids) < 2 or float(netz.area_faces[ids].sum()) < mindestflaeche_mm2:
            continue
        knoten = netz.vertices[np.unique(netz.faces[ids])]
        normale, punkt, abw = _ebene_der_gruppe(netz, marke, int(marke[ids[0]]))
        if float(np.abs((knoten - punkt) @ normale).max()) > toleranz_mm:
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
        # Verträglichkeit prüfen: exakt in der Ebene und keine große Verschiebung. Wo ein Knoten
        # nicht passt, fällt das **kleinste** seiner Gebiete heraus -- die großen, eigentlichen
        # Flächen bleiben, und die Prüfung läuft ohne das Gebiet neu.
        schritt = np.linalg.norm(neu - knoten, axis=1)
        schlechte_knoten = set()
        for i in aktiv:
            ids = np.unique(dreiecke[ebenen[i].dreiecke])
            ungenau = np.abs(neu[ids] @ ebenen[i].normale - abstaende[i]) > EXAKT_MM
            zu_weit = schritt[ids] > EBENEN_MAX_VERSCHIEBUNG_MM
            schlechte_knoten.update(int(v) for v in ids[ungenau | zu_weit])
        if not schlechte_knoten:
            verschiebung = float(schritt.max())
            return neu, [ebenen[i] for i in aktiv], verschiebung
        flaeche = {i: len(ebenen[i].dreiecke) for i in aktiv}
        faellt = set()
        for v in schlechte_knoten:
            pos = int(np.searchsorted(eindeutig, v))
            beteiligt = [int(e) for e in paare_e[anfang[pos] : anfang[pos] + anzahl[pos]]]
            if beteiligt:
                faellt.add(min(beteiligt, key=lambda i: flaeche[i]))
        aktiv = [i for i in aktiv if i not in faellt]
    return np.array(knoten, dtype=np.float64, copy=True), [], 0.0


def _beruehrungsknoten(netz, dreiecke: np.ndarray) -> list[int]:
    """Knoten, an denen der Rand des Gebiets sich selbst berührt (mehrere ausgehende Randkanten)."""
    f = netz.faces[dreiecke]
    kanten = np.stack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]], axis=1).reshape(-1, 2)
    vorhanden = {(int(a), int(b)) for a, b in kanten}
    zaehler: dict[int, int] = {}
    for a, b in vorhanden:
        if (b, a) not in vorhanden:
            zaehler[a] = zaehler.get(a, 0) + 1
    return sorted(a for a, n in zaehler.items() if n > 1)


def entschaerfe(netz, dreiecke: np.ndarray) -> np.ndarray | None:
    """Nimmt an jedem Berührungsknoten den kleineren Fächer weg, bis der Rand einfach ist.

    Ein Gebiet, dessen Rand sich an einem Knoten berührt, hat keine einfache Randschleife
    und blieb bisher lauter Dreiecke -- gemessen die größte Ebene eines Ergebnisses (4704 mm²).
    Am Berührungsknoten stoßen zwei (oder mehr) Fächer aus Dreiecken des Gebiets zusammen;
    behalten wird der mit der größten Fläche, die übrigen Dreiecke bleiben Dreiecke (sie liegen
    ohnehin in der Ebene). Danach zählt der größte Zusammenhang.

    Returns:
        Die Dreiecke des Rests, oder ``None``, wenn nichts übrig bleibt.
    """
    ids = np.asarray(dreiecke)
    adj = netz.face_adjacency
    for _ in range(50):
        knoten = _beruehrungsknoten(netz, ids)
        if not knoten:
            return ids
        weg: set[int] = set()
        for v in knoten:
            lokal = ids[(netz.faces[ids] == v).any(axis=1)]
            gruppen: list[set[int]] = []
            for t in (int(x) for x in lokal):
                ecken = set(int(x) for x in netz.faces[t]) - {v}
                treffer = [
                    g for g in gruppen if any(ecken & set(int(x) for x in netz.faces[u]) for u in g)
                ]
                neu = {t}
                for g in treffer:
                    neu |= g
                    gruppen.remove(g)
                gruppen.append(neu)
            if len(gruppen) < 2:
                continue
            flaechen = [float(netz.area_faces[list(g)].sum()) for g in gruppen]
            beste = int(np.argmax(flaechen))
            for i, g in enumerate(gruppen):
                if i != beste:
                    weg |= g
        if not weg:
            return None
        rest = np.array([t for t in ids if int(t) not in weg], dtype=ids.dtype)
        if len(rest) < 2:
            return None
        in_rest = np.zeros(len(netz.faces), dtype=bool)
        in_rest[rest] = True
        kante = in_rest[adj[:, 0]] & in_rest[adj[:, 1]]
        graph = sp.coo_matrix(
            (np.ones(int(kante.sum())), (adj[kante, 0], adj[kante, 1])),
            shape=(len(netz.faces), len(netz.faces)),
        )
        _, etikett = connected_components(graph, directed=False)
        zahl = np.bincount(etikett[rest], weights=netz.area_faces[rest])
        ids = rest[etikett[rest] == int(np.argmax(zahl))]
    return None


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
