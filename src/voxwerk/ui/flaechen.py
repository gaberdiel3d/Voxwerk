# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Aus einem angeklickten Dreieck eine Zylinderfläche bestimmen.

Konzept, "Oberfläche": "**Modellansicht:** 3D-Fenster, in dem Kräfte,
Lager, **geschützte Bereiche** und Bettflächen durch Anklicken markiert
werden." Lager, Kräfte und Bettflächen entstehen aus einem Klick als
Ebene. Für einen geschützten Bereich reicht das nicht: Die Wandung um
eine Bohrung ist ein Hohlzylinder, und der braucht Achse, Mittelpunkt,
Radius und Länge. Aus einem einzelnen Punkt sind die nicht zu haben --
aus der **Fläche**, auf der der Punkt liegt, schon.

## Wie

1. Vom getroffenen Dreieck aus über die Nachbarn wachsen, solange der
   Knick zwischen zwei Dreiecken klein bleibt. Eine Bohrungswand ist
   fein facettiert (Nachbarn ein paar Grad auseinander), der Übergang
   zur Deckfläche ist eine Kante von etwa 90 Grad. Das Wachstum bleibt
   deshalb von selbst auf der Zylinderfläche stehen.
2. Die Normalen einer Zylinderfläche stehen **alle senkrecht zur
   Achse**. Sie spannen also eine Ebene auf, und die Achse ist das, was
   auf dieser Ebene senkrecht steht -- der kleinste Singulärvektor.
   Zugleich ist das die Probe: Bei einer ebenen Fläche zeigen alle
   Normalen in dieselbe Richtung, es gibt keine zweite, und die Achse
   wäre geraten. Bei einer Kugel gibt es drei, und eine Achse gibt es
   nicht.
3. Die Punkte der Fläche auf die Ebene senkrecht zur Achse werfen und
   einen Kreis anpassen (Kåsa). Radius und Mittelpunkt folgen daraus,
   die Länge aus der Ausdehnung längs der Achse.

## Was hier **nicht** entschieden wird

Die **Wandstärke**. Sie steht in keiner Geometrie: Wie viel Material um
eine Bohrung stehen bleiben soll, ist eine Entscheidung des Nutzers.
Sie zu raten wäre genau der stille Vorgabewert, den die Projektregeln
verbieten -- und sie bestimmt mit, wie viel Masse die Optimierung nicht
anfassen darf.

Ob die Fläche ein **Loch** oder ein **Zapfen** ist, steht dagegen in der
Geometrie: Bei einem Loch zeigen die Normalen zur Achse hin (das
Material liegt außen), bei einem Zapfen von ihr weg.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

KNICKWINKEL_GRAD = 40.0
"""Bis zu diesem Knick zwischen Nachbardreiecken gilt die Fläche als eine.

Gemessen an der Testgeometrie (`spikes/m8_zylinderfit.py`): Die Facetten
einer Bohrungswand liegen dort wenige Grad auseinander, der Übergang zur
Deckfläche bei 90. Dazwischen ist viel Platz; 40 Grad nimmt auch grob
facettierte Löcher mit (ein Achteck springt um 45 Grad und fällt heraus
-- das ist gewollt, denn aus acht Facetten einen Radius zu bestimmen
hieße raten).
"""

MINDESTENS_DREIECKE = 6
"""Weniger ergibt keinen belastbaren Kreis."""

ZWEITE_RICHTUNG = 0.1
"""Wie stark die Normalen mindestens **zwei** Richtungen haben müssen.

Verhältnis des zweiten zum ersten Singulärwert. Darunter ist die Fläche
eben, und eine Achse wäre geraten.
"""

ACHSE_SAUBER = 0.15
"""Wie flach die Normalen längs der Achse liegen müssen (dritter zu erstem
Singulärwert). Darüber ist es keine Zylinderfläche -- eine Kugel etwa
hat drei gleich starke Richtungen."""

KREIS_SAUBER = 0.05
"""Zulässige Abweichung vom Kreis, bezogen auf den Radius."""


@dataclass(frozen=True)
class Zylinderfund:
    """Eine gefundene Zylinderfläche, im System der übergebenen Punkte."""

    achse: np.ndarray
    mittelpunkt_mm: np.ndarray
    radius_mm: float
    laenge_mm: float
    loch: bool
    abweichung_mm: float
    dreiecke: int

    def __str__(self) -> str:
        was = "Loch" if self.loch else "Zapfen"
        return (
            f"{was}, r = {self.radius_mm:.3f} mm, Länge {self.laenge_mm:.3f} mm, "
            f"Achse {np.round(self.achse, 4).tolist()}, "
            f"Mitte {np.round(self.mittelpunkt_mm, 3).tolist()}, "
            f"Abweichung {self.abweichung_mm:.4f} mm aus {self.dreiecke} Dreiecken"
        )


def _normalen(punkte: np.ndarray, dreiecke: np.ndarray) -> np.ndarray:
    """Flächennormalen, auf Länge eins. Entartete Dreiecke werden null."""
    a = punkte[dreiecke[:, 0]]
    b = punkte[dreiecke[:, 1]]
    c = punkte[dreiecke[:, 2]]
    n = np.cross(b - a, c - a)
    laenge = np.linalg.norm(n, axis=1)
    gut = laenge > 0.0
    n[gut] /= laenge[gut, None]
    n[~gut] = 0.0
    return n


@dataclass(frozen=True)
class Kantennachbarn:
    """Welche Dreiecke sich eine Kante teilen, als zusammenhaengende Felder.

    **Warum kein Woerterbuch mehr.** Die alte Fassung baute ein
    `dict[int, list[int]]` in einer Python-Schleife ueber alle
    Kantenpaare. Gemessen am Testteil (329.968 Dreiecke): **874 ms** --
    und zwar bei jedem Klick neu, denn gespeichert wurde nichts. Das
    waren 70 Prozent der 1,25 s, die eine Flaechensuche kostete, und
    der Grund, warum eine Hervorhebung beim Hovern nicht zu machen war.

    Hier liegen die Nachbarn hintereinander in **einem** Feld, dazu je
    Dreieck der Anfang seines Abschnitts -- dieselbe Form wie bei einer
    duennbesetzten Matrix. Gebaut wird sie ohne Python-Schleife, und
    `von()` gibt einen Blick darauf zurueck, mit dem sich vektorisiert
    weiterrechnen laesst.
    """

    start: np.ndarray
    """Anfang und Ende je Dreieck, Form (m+1,)."""

    nachbar: np.ndarray
    """Die Nachbarn aller Dreiecke hintereinander."""

    def von(self, dreieck: int) -> np.ndarray:
        """Die Nachbarn eines Dreiecks."""
        return self.nachbar[self.start[dreieck] : self.start[dreieck + 1]]


def _kantennachbarn(dreiecke: np.ndarray) -> Kantennachbarn:
    """Welche Dreiecke teilen sich eine Kante.

    Ueber die sortierten Kantenpaare: Zwei Dreiecke mit derselben Kante
    sind Nachbarn. Der ganze Weg laeuft in numpy, auch das Einsortieren
    -- siehe `Kantennachbarn`.
    """
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    m = len(dreiecke)
    if m == 0:
        return Kantennachbarn(
            start=np.zeros(1, dtype=np.int64), nachbar=np.zeros(0, dtype=np.int64)
        )

    kanten = np.concatenate([dreiecke[:, [0, 1]], dreiecke[:, [1, 2]], dreiecke[:, [2, 0]]], axis=0)
    kanten = np.sort(kanten, axis=1)
    gehoert_zu = np.tile(np.arange(m, dtype=np.int64), 3)

    reihenfolge = np.lexsort((kanten[:, 1], kanten[:, 0]))
    kanten = kanten[reihenfolge]
    gehoert_zu = gehoert_zu[reihenfolge]

    # **Auch Kanten mit mehr als zwei Dreiecken.** In echten STL kommen
    # sie vor; die alte Fassung sah nur aufeinanderfolgende Paare an und
    # verband bei drei Dreiecken nur zwei der drei Paare. Hier werden je
    # Kantengruppe alle Paare gebildet.
    gleich = np.all(kanten[1:] == kanten[:-1], axis=1)
    gruppenanfang = np.flatnonzero(np.concatenate(([True], ~gleich)))
    laengen = np.diff(np.concatenate((gruppenanfang, [len(kanten)])))

    links: list[np.ndarray] = []
    rechts: list[np.ndarray] = []
    for groesse in np.unique(laengen[laengen > 1]):
        anfaenge = gruppenanfang[laengen == groesse]
        # (Gruppen, Groesse) -- je Zeile die Dreiecke an einer Kante.
        mitglieder = gehoert_zu[anfaenge[:, None] + np.arange(groesse)]
        a, b = np.triu_indices(int(groesse), k=1)
        links.append(mitglieder[:, a].ravel())
        rechts.append(mitglieder[:, b].ravel())

    if not links:
        return Kantennachbarn(
            start=np.zeros(m + 1, dtype=np.int64), nachbar=np.zeros(0, dtype=np.int64)
        )

    a = np.concatenate(links)
    b = np.concatenate(rechts)
    echt = a != b
    quelle = np.concatenate([a[echt], b[echt]])
    ziel = np.concatenate([b[echt], a[echt]])

    ordnung = np.argsort(quelle, kind="stable")
    start = np.concatenate(([0], np.cumsum(np.bincount(quelle, minlength=m))))
    return Kantennachbarn(start=start.astype(np.int64), nachbar=ziel[ordnung])


def _wachse(
    normalen: np.ndarray,
    nachbarn: Kantennachbarn,
    start: int,
    grenze: float,
) -> list[int]:
    """Alle Dreiecke, die über flache Kanten mit dem Start verbunden sind.

    **Keine Breitensuche mehr.** Die Frage "welche Dreiecke hängen über
    flache Kanten zusammen" ist für **alle** Startdreiecke dieselbe:
    Man wirft die geknickten Kanten weg und sucht die
    Zusammenhangskomponenten des Rests. Das rechnet scipy in einem
    Rutsch; die gesuchte Fläche ist dann die Komponente des
    Startdreiecks.

    **Gemessen, und zwar zweimal.** Am Testteil (329.968 Dreiecke,
    Fläche aus 34.830):

    | Fassung | Zeit |
    |---|---|
    | Breitensuche mit Wörterbuch und Mengen | 81 ms |
    | Breitensuche mit numpy je Knoten | 478 ms |
    | Zusammenhangskomponenten | siehe `befunde.md` |

    Die mittlere Zeile ist ein eigener Fehler und steht hier als
    Warnung: numpy auf Feldern mit drei Einträgen -- einmal je Knoten
    -- kostet mehr Verwaltung, als es an Rechnung spart. Erst der
    Verzicht auf die Schleife bringt etwas.
    """
    marken = _flaechenmarken(normalen, nachbarn, grenze)
    return np.flatnonzero(marken == marken[int(start)]).tolist()


def _flaechenmarken(normalen: np.ndarray, nachbarn: Kantennachbarn, grenze: float) -> np.ndarray:
    """Je Dreieck die Nummer seines Flächenstücks.

    Zwei Dreiecke tragen dieselbe Nummer, wenn sie über Kanten
    verbunden sind, an denen sich die Fläche nicht knickt.
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    m = len(normalen)
    if m == 0:
        return np.zeros(0, dtype=np.int64)

    # Aus der Nachbarschaft die Kantenpaare zurueckgewinnen -- je Kante
    # steht sie zweimal drin, einmal je Richtung. Fuer den Graphen
    # genuegt eine Richtung.
    quelle = np.repeat(np.arange(m, dtype=np.int64), np.diff(nachbarn.start))
    ziel = nachbarn.nachbar
    eine_richtung = quelle < ziel
    quelle, ziel = quelle[eine_richtung], ziel[eine_richtung]
    if not quelle.size:
        return np.arange(m, dtype=np.int64)

    flach = np.einsum("ij,ij->i", normalen[quelle], normalen[ziel]) >= grenze
    quelle, ziel = quelle[flach], ziel[flach]
    graph = coo_matrix((np.ones(quelle.size, dtype=np.int8), (quelle, ziel)), shape=(m, m)).tocsr()
    _anzahl, marken = connected_components(graph, directed=False)
    return marken.astype(np.int64)


def _kreis(punkte_2d: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Kreisanpassung nach Kåsa; gibt Mitte, Radius und Streuung zurück.

    Linear und damit ohne Startwert: Aus `x^2 + y^2 = 2 x_m x + 2 y_m y +
    (r^2 - x_m^2 - y_m^2)` wird ein Gleichungssystem in drei Unbekannten.
    """
    x = punkte_2d[:, 0]
    y = punkte_2d[:, 1]
    a = np.column_stack([2.0 * x, 2.0 * y, np.ones_like(x)])
    b = x**2 + y**2
    loesung, *_ = np.linalg.lstsq(a, b, rcond=None)
    mitte = loesung[:2]
    radius = float(np.sqrt(max(loesung[2] + mitte @ mitte, 0.0)))
    abstand = np.linalg.norm(punkte_2d - mitte, axis=1)
    return mitte, radius, float(np.std(abstand - radius))


def _abstand_zu_strecke(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Abstand eines Punktes zu Strecken, auf das Ende begrenzt."""
    ab = b - a
    laenge = np.einsum("ij,ij->i", ab, ab)
    anteil = np.where(
        laenge > 0.0, np.einsum("ij,ij->i", p - a, ab) / np.where(laenge > 0, laenge, 1.0), 0.0
    )
    anteil = np.clip(anteil, 0.0, 1.0)
    return np.linalg.norm(p - (a + anteil[:, None] * ab), axis=1)


def abstand_zu_dreieck(ecken: np.ndarray, punkt: np.ndarray) -> float:
    """Der kürzeste Abstand eines Punktes zu **einem** Dreieck, in mm.

    Dieselbe Rechnung wie in `naechstes_dreieck`, nur für ein einziges
    Dreieck -- gebraucht, um die Zellennummer des Pickers zu prüfen,
    bevor man ihr glaubt. Zwei Herleitungen desselben Abstands wären
    zwei Gelegenheiten, ihn verschieden falsch zu machen (Lektion 27);
    deshalb ruft sie `naechstes_dreieck` mit einem Netz aus einem
    Dreieck auf und liest den Abstand ab.
    """
    ecken = np.asarray(ecken, dtype=np.float64).reshape(3, 3)
    return float(
        _abstaende(ecken, np.array([[0, 1, 2]], dtype=np.int64), np.asarray(punkt, float))[0]
    )


def naechstes_dreieck(punkte: np.ndarray, dreiecke: np.ndarray, ort) -> int:
    """Das Dreieck mit dem kleinsten Abstand zu `ort`.

    **Der echte Abstand zur Flaeche, nicht der zur Dreiecksmitte.** Ein
    Mantel aus langen, schmalen Dreiecken hat seine Mitten weit weg vom
    getroffenen Punkt -- am Zylinder der Tests 3,3 mm --, und das
    naechste Mittel kann zu einer ganz anderen Flaeche gehoeren.

    Gerechnet wird in zwei Schritten: Liegt der Lotpunkt in der
    Dreiecksflaeche, ist der Abstand der zur Ebene; sonst der kleinste
    Abstand zu den drei Kanten. Das ist genau und kommt ohne Fallbaum
    aus.
    """
    return int(np.argmin(_abstaende(punkte, dreiecke, ort)))


def _abstaende(punkte: np.ndarray, dreiecke: np.ndarray, ort) -> np.ndarray:
    """Der kuerzeste Abstand von `ort` zu jedem Dreieck, in mm.

    Die Rechnung steht hier und nur hier: `naechstes_dreieck` nimmt das
    Kleinste davon, `abstand_zu_dreieck` den einen Wert.
    """
    punkte = np.asarray(punkte, dtype=np.float64)
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    p = np.asarray(ort, dtype=np.float64)

    a = punkte[dreiecke[:, 0]]
    b = punkte[dreiecke[:, 1]]
    c = punkte[dreiecke[:, 2]]
    n = np.cross(b - a, c - a)
    flaeche2 = np.linalg.norm(n, axis=1)
    sicher = np.where(flaeche2 > 0.0, flaeche2, 1.0)
    einheit = n / sicher[:, None]

    abstand_ebene = np.abs(np.einsum("ij,ij->i", p - a, einheit))
    lot = (
        p
        - abstand_ebene[:, None] * einheit * np.sign(np.einsum("ij,ij->i", p - a, einheit))[:, None]
    )

    # Baryzentrisch: Liegt der Lotpunkt innerhalb des Dreiecks?
    def anteil(x: np.ndarray, y: np.ndarray) -> np.ndarray:
        return np.einsum("ij,ij->i", np.cross(x, y), einheit)

    u = anteil(c - b, lot - b)
    v = anteil(a - c, lot - c)
    w = anteil(b - a, lot - a)
    drinnen = (u >= 0.0) & (v >= 0.0) & (w >= 0.0) & (flaeche2 > 0.0)

    kanten = np.minimum(
        np.minimum(_abstand_zu_strecke(p, a, b), _abstand_zu_strecke(p, b, c)),
        _abstand_zu_strecke(p, c, a),
    )
    return np.where(drinnen, abstand_ebene, kanten)


@dataclass(frozen=True)
class Flaechenwissen:
    """Was an einem Netz einmal gerechnet und dann wiederverwendet wird.

    **Der Anlass ist eine Messung.** Nachbarschaft und Flächenmarken
    hängen nur am Netz, nicht an der angeklickten Stelle -- sie bei
    jedem Klick neu zu rechnen ist reine Wiederholung. Am Testteil
    (329.968 Dreiecke) kostet das 298 ms je Klick, und eine
    Hervorhebung beim Hovern wäre damit nicht zu machen.

    Gebaut wird es einmal je geladenem Bauteil; `finde_ebene` und
    `finde_zylinder` nehmen es entgegen und rechnen dann nur noch die
    Fläche selbst aus.
    """

    marken: np.ndarray
    """Je Dreieck die Nummer seines Flächenstücks."""

    knickwinkel_grad: float

    aus_dem_cad: bool = False
    """Ob die Marken aus dem CAD kommen statt aus dem Knickwinkel.

    **Der Unterschied ist nicht nur Geschwindigkeit.** Aus dem CAD sind
    es die Flächen, die der Konstrukteur gezeichnet hat; aus dem
    Knickwinkel sind es Flächenstücke, die ein Schwellwert
    zusammenfasst. Zwei tangential anschließende Flächen -- eine Ebene
    und die Rundung daran -- wären für den Knickwinkel eine, für das
    CAD zwei.
    """

    arten: tuple[str, ...] | None = None
    """Je Flächenmarke die Art der CAD-Fläche (nur aus dem CAD), sonst `None`."""

    def art_bei(self, zelle: int) -> str | None:
        """Die CAD-Art der Fläche unter `zelle`, wenn bekannt."""
        if self.arten is None:
            return None
        return self.arten[int(self.marken[int(zelle)])]

    def flaeche_um(self, zelle: int) -> list[int]:
        """Die Dreiecke des Flächenstücks, auf dem `zelle` liegt."""
        return np.flatnonzero(self.marken == self.marken[int(zelle)]).tolist()


def sammle_flaechenwissen(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    *,
    knickwinkel_grad: float = KNICKWINKEL_GRAD,
    flaechennummer: np.ndarray | None = None,
    flaechenart=None,
) -> Flaechenwissen:
    """Die Flächeneinteilung eines Netzes, einmal gerechnet.

    Args:
        flaechennummer: Je Dreieck die CAD-Fläche, falls bekannt. Dann
            **wird nichts gerechnet** -- die Einteilung steht schon da.
            Bei STL gibt es sie nicht; dort wächst die Fläche über den
            Knickwinkel, und das ist dort auch richtig.
        flaechenart: Je Flächennummer die CAD-Art (`occ_step._flaechenart`), nur mit
            `flaechennummer`.
    """
    if flaechennummer is not None:
        marken = np.asarray(flaechennummer, dtype=np.int64).ravel()
        if marken.shape != (len(dreiecke),):
            raise ValueError(
                f"Es gibt {len(dreiecke)} Dreiecke, aber {marken.size} Flächennummern."
            )
        arten = None if flaechenart is None else tuple(str(x) for x in flaechenart)
        if arten is not None and len(arten) <= int(marken.max(initial=-1)):
            raise ValueError(
                f"Es gibt {int(marken.max()) + 1} Flächennummern, aber {len(arten)} Flächenarten."
            )
        return Flaechenwissen(
            marken=marken,
            knickwinkel_grad=float(knickwinkel_grad),
            aus_dem_cad=True,
            arten=arten,
        )

    normalen = _normalen(punkte, dreiecke)
    nachbarn = _kantennachbarn(dreiecke)
    grenze = float(np.cos(np.radians(knickwinkel_grad)))
    return Flaechenwissen(
        marken=_flaechenmarken(normalen, nachbarn, grenze),
        knickwinkel_grad=float(knickwinkel_grad),
    )


ANALYTISCHE_ARTEN = ("ebene", "zylinder", "kegel", "kugel", "torus")
"""CAD-Flächenarten, die festlegen, was eine Fläche ist. Eine Freiform (B-Spline) kann trotzdem
eine Ebene oder ein Zylinder sein; manche CAD-Programme schreiben sie so. Dort entscheidet die
Geometrie."""


def _pruefe_cad_art(wissen, zelle: int, erwartet: str) -> None:
    """Bricht ab, wenn die CAD-Art der Fläche bekannt ist und nicht `erwartet` ist (27.11.2026).

    Anlass: Eine flache Kugelkappe (R = 200 mm, Stich 1 mm) passte geometrisch als Kegel mit
    173 Grad Öffnung, senkrecht zur Fläche auf 0,03 mm. Die CAD-Art sagt es genau.
    """
    art = None if wissen is None else wissen.art_bei(zelle)
    if art in ANALYTISCHE_ARTEN and art != erwartet:
        raise ValueError(
            f"Die angeklickte CAD-Fläche ist eine Fläche der Art '{art}', nicht '{erwartet}'."
        )


def _gebiet(punkte, dreiecke, zelle: int, knickwinkel_grad: float, wissen) -> list[int]:
    """Das Flächenstück um `zelle` -- aus dem Vorrat oder frisch gerechnet.

    Ein Vorrat zu einem anderen Knickwinkel wird **nicht** benutzt: Er
    beschreibt eine andere Einteilung, und sie stillschweigend zu
    nehmen hiesse, die Frage des Aufrufers zu übergehen.
    """
    if wissen is not None and (
        wissen.aus_dem_cad or wissen.knickwinkel_grad == float(knickwinkel_grad)
    ):
        return wissen.flaeche_um(zelle)
    normalen = _normalen(punkte, dreiecke)
    grenze = float(np.cos(np.radians(knickwinkel_grad)))
    return _wachse(normalen, _kantennachbarn(dreiecke), int(zelle), grenze)


def finde_zylinder(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    *,
    knickwinkel_grad: float = KNICKWINKEL_GRAD,
    wissen: Flaechenwissen | None = None,
) -> Zylinderfund:
    """Die Zylinderfläche, auf der das Dreieck `zelle` liegt.

    Args:
        punkte: Netzknoten, `(N, 3)`.
        dreiecke: Dreiecke als Knotennummern, `(M, 3)`.
        zelle: Das getroffene Dreieck.
        knickwinkel_grad: Bis zu diesem Knick gilt die Fläche als eine.

    Raises:
        ValueError: wenn dort keine Zylinderfläche liegt. Die Meldung
            sagt, **was** stattdessen gefunden wurde -- "geht nicht"
            allein hilft niemandem, der gerade auf ein Loch geklickt hat.
    """
    punkte = np.asarray(punkte, dtype=np.float64)
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    if dreiecke.ndim != 2 or dreiecke.shape[1] != 3:
        raise ValueError(f"Es werden Dreiecke erwartet, übergeben ist {dreiecke.shape}.")
    if not 0 <= zelle < len(dreiecke):
        raise ValueError(f"Das Dreieck {zelle} gibt es in diesem Netz nicht.")

    _pruefe_cad_art(wissen, int(zelle), "zylinder")
    gebiet = _gebiet(punkte, dreiecke, int(zelle), knickwinkel_grad, wissen)
    normalen = _normalen(punkte, dreiecke)
    if len(gebiet) < MINDESTENS_DREIECKE:
        raise ValueError(
            f"Die angeklickte Fläche besteht nur aus {len(gebiet)} Dreiecken. "
            "Daraus lässt sich kein Radius bestimmen -- entweder ist das keine "
            "Bohrung, oder das Netz ist dort zu grob."
        )

    n = normalen[gebiet]
    _u, s, vt = np.linalg.svd(n - 0.0, full_matrices=False)
    if s[1] / s[0] < ZWEITE_RICHTUNG:
        raise ValueError(
            "Die angeklickte Fläche ist eben: Ihre Normalen zeigen alle in dieselbe "
            "Richtung. Ein geschützter Bereich um eine Bohrung braucht eine "
            "Zylinderfläche -- klicke auf die Wandung des Lochs, nicht auf die "
            "Deckfläche daneben."
        )
    if s[2] / s[0] > ACHSE_SAUBER:
        raise ValueError(
            "Die angeklickte Fläche ist gekrümmt, aber kein Zylinder "
            f"(Abweichung {s[2] / s[0]:.2f} gegen die Grenze {ACHSE_SAUBER:g}). "
            "Eine Kugel oder eine Verrundung hat keine Achse; so ein Bereich lässt "
            "sich nur in der Konfigurationsdatei angeben."
        )
    achse = np.asarray(vt[2], dtype=np.float64)
    achse /= np.linalg.norm(achse)

    knoten = np.unique(dreiecke[gebiet].reshape(-1))
    p = punkte[knoten]
    # Ein Paar Richtungen senkrecht zur Achse, um in der Ebene zu rechnen.
    hilfs = np.array([1.0, 0.0, 0.0]) if abs(achse[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(achse, hilfs)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(achse, e1)

    laengs = p @ achse
    eben = np.column_stack([p @ e1, p @ e2])
    mitte_2d, radius, streuung = _kreis(eben)
    if radius <= 0.0 or streuung / radius > KREIS_SAUBER:
        raise ValueError(
            f"Die angeklickte Fläche ist kein Kreiszylinder: Die Punkte streuen um "
            f"{streuung:.3f} mm um einen Radius von {radius:.3f} mm."
        )

    mitte = mitte_2d[0] * e1 + mitte_2d[1] * e2 + 0.5 * (laengs.min() + laengs.max()) * achse

    # **Loch oder Zapfen.** Bei einem Loch liegt das Material aussen, die
    # Normalen zeigen also zur Achse hin.
    mitten_der_dreiecke = punkte[dreiecke[gebiet]].mean(axis=1)
    nach_innen = mitte - mitten_der_dreiecke
    nach_innen -= np.outer(nach_innen @ achse, achse)
    laenge = np.linalg.norm(nach_innen, axis=1)
    gut = laenge > 1e-12
    zeigt_hin = np.sum(n[gut] * (nach_innen[gut] / laenge[gut, None]), axis=1)

    return Zylinderfund(
        achse=achse,
        mittelpunkt_mm=mitte,
        radius_mm=radius,
        laenge_mm=float(laengs.max() - laengs.min()),
        loch=bool(np.mean(zeigt_hin) > 0.0),
        abweichung_mm=streuung,
        dreiecke=len(gebiet),
    )


KEGEL_ZYLINDER_GRENZE = 0.05
"""Ab welchem |n . a| eine Drehfläche als Kegel gilt und nicht als Zylinder.

Beim Zylinder steht jede Normale senkrecht zur Achse (n . a = 0), beim Kegel mit dem halben
Öffnungswinkel beta ist n . a = sin(beta) für alle Normalen. 0,05 sind knapp 3 Grad: Flacher
geneigte Flächen (Entformungsschrägen) sind für das Fenster Zylinder.
"""

KEGEL_STEIGUNG_SAUBER = 0.05
"""Wie gut der Winkel aus den Normalen und der aus den Radien übereinstimmen müssen (in sin beta).

Die Probe, dass es wirklich ein Kegel ist: Die Normalen geben sin(beta), die Gerade r(t) gibt
tan(beta). Bei einer Kugelzone oder Verrundung passt beides nicht zusammen.
"""


@dataclass(frozen=True)
class Kegelfund:
    """Eine gefundene Kegelfläche (Senkung oder kegeliger Zapfen), im System der Punkte.

    `radius_anfang_mm` gilt bei `mittelpunkt - achse * laenge / 2`, `radius_ende_mm` bei
    `mittelpunkt + achse * laenge / 2` -- dieselbe Festlegung wie bei der Auswahl `kegel`.
    """

    achse: np.ndarray
    mittelpunkt_mm: np.ndarray
    radius_anfang_mm: float
    radius_ende_mm: float
    laenge_mm: float
    loch: bool
    abweichung_mm: float
    dreiecke: int

    @property
    def halbwinkel_grad(self) -> float:
        """Der halbe Öffnungswinkel; bei einer 90-Grad-Senkung 45."""
        return math.degrees(
            math.atan(abs(self.radius_ende_mm - self.radius_anfang_mm) / self.laenge_mm)
        )

    def wand_senkrecht_mm(self, offset_mm: float) -> float:
        """Wie dick die Schale senkrecht zur Kegelfläche ist, bei radialem Offset (Loft).

        Der Offset gilt radial an beiden Kreisen (Entscheidung des Nutzers, 26.11.2026); senkrecht
        zur Fläche ist das `offset * cos(beta)`, bei 90 Grad 0,71-mal so viel.
        """
        return float(offset_mm) * math.cos(math.radians(self.halbwinkel_grad))

    def __str__(self) -> str:
        was = "Senkung" if self.loch else "kegeliger Zapfen"
        return (
            f"{was}, r = {self.radius_anfang_mm:.3f} bis {self.radius_ende_mm:.3f} mm, "
            f"{2.0 * self.halbwinkel_grad:.1f} Grad, Länge {self.laenge_mm:.3f} mm, "
            f"Achse {np.round(self.achse, 4).tolist()}, "
            f"Mitte {np.round(self.mittelpunkt_mm, 3).tolist()}, "
            f"Abweichung {self.abweichung_mm:.4f} mm aus {self.dreiecke} Dreiecken"
        )


def finde_kegel(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    *,
    knickwinkel_grad: float = KNICKWINKEL_GRAD,
    wissen: Flaechenwissen | None = None,
) -> Kegelfund:
    """Die Kegelfläche, auf der das Dreieck `zelle` liegt -- etwa eine Senkung.

    Wie bei `finde_zylinder`, nur mit der Eigenschaft des Kegels:

    1. **Alle Normalen bilden mit der Achse denselben Winkel**, n . a = sin(beta). Sie liegen
       damit auf einer Ebene, die nicht durch den Ursprung geht; die Achse ist der kleinste
       Singulärvektor der **zentrierten** Normalen.
    2. **Jede Normale einer Drehfläche schneidet die Achse.** Die Lage der Achse folgt deshalb
       linear aus den Normalengeraden (kleinste Quadrate in der Ebene senkrecht zur Achse).
    3. Der Radius über der Lage längs der Achse ist eine Gerade; ihre Steigung tan(beta) muss zu
       sin(beta) aus Schritt 1 passen. Das ist die Probe, dass es ein Kegel ist.

    Raises:
        ValueError: wenn dort keine Kegelfläche liegt; die Meldung sagt, was stattdessen.
    """
    punkte = np.asarray(punkte, dtype=np.float64)
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    if dreiecke.ndim != 2 or dreiecke.shape[1] != 3:
        raise ValueError(f"Es werden Dreiecke erwartet, übergeben ist {dreiecke.shape}.")
    if not 0 <= zelle < len(dreiecke):
        raise ValueError(f"Das Dreieck {zelle} gibt es in diesem Netz nicht.")

    _pruefe_cad_art(wissen, int(zelle), "kegel")
    gebiet = _gebiet(punkte, dreiecke, int(zelle), knickwinkel_grad, wissen)
    if len(gebiet) < MINDESTENS_DREIECKE:
        raise ValueError(
            f"Die angeklickte Fläche besteht nur aus {len(gebiet)} Dreiecken. Daraus lässt sich "
            "kein Kegel bestimmen -- entweder ist das keine Senkung, oder das Netz ist dort "
            "zu grob."
        )
    n = _normalen(punkte, dreiecke)[gebiet]
    n = n[np.linalg.norm(n, axis=1) > 0.0]
    mittel = n.mean(axis=0)
    _u, s, vt = np.linalg.svd(n - mittel, full_matrices=False)
    if s[0] <= 1e-12 * len(n) or s[1] / s[0] < ZWEITE_RICHTUNG:
        raise ValueError(
            "Die angeklickte Fläche ist eben: Ihre Normalen zeigen alle in dieselbe Richtung. "
            "Eine Senkung ist eine Kegelfläche -- klicke auf die Schräge, nicht auf die "
            "Deckfläche daneben."
        )
    if s[2] / s[0] > ACHSE_SAUBER:
        raise ValueError(
            "Die angeklickte Fläche ist gekrümmt, aber kein Kegel "
            f"(Abweichung {s[2] / s[0]:.2f} gegen die Grenze {ACHSE_SAUBER:g}). Eine Kugel oder "
            "Verrundung hat keine Achse; so ein Bereich lässt sich nur in der "
            "Konfigurationsdatei angeben."
        )
    achse = np.asarray(vt[2], dtype=np.float64)
    achse /= np.linalg.norm(achse)
    sin_beta = float(abs(mittel @ achse))
    if sin_beta < KEGEL_ZYLINDER_GRENZE:
        raise ValueError(
            "Die angeklickte Fläche ist ein Zylinder, kein Kegel: Ihre Normalen stehen senkrecht "
            "zur Achse."
        )

    # Die Achse in der Ebene senkrecht dazu: Schnitt der Normalengeraden durch die Dreiecksmitten.
    hilfs = np.array([1.0, 0.0, 0.0]) if abs(achse[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(achse, hilfs)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(achse, e1)
    alle = _normalen(punkte, dreiecke)[gebiet]
    gut = np.linalg.norm(alle, axis=1) > 0.0
    mitten = punkte[dreiecke[gebiet]].mean(axis=1)[gut]
    q = np.column_stack([mitten @ e1, mitten @ e2])
    m = np.column_stack([alle[gut] @ e1, alle[gut] @ e2])
    m /= np.linalg.norm(m, axis=1)[:, None]
    # Je Gerade P = I - m m^T; (Summe P) c = Summe P q
    summe_p = len(m) * np.eye(2) - m.T @ m
    rechts = q.sum(axis=0) - m.T @ np.einsum("ij,ij->i", m, q)
    mitte_2d = np.linalg.solve(summe_p, rechts)

    knoten = np.unique(dreiecke[gebiet].reshape(-1))
    pk = punkte[knoten]
    laengs = pk @ achse
    radial = np.linalg.norm(np.column_stack([pk @ e1, pk @ e2]) - mitte_2d, axis=1)
    steigung, r0 = np.polyfit(laengs, radial, 1)
    streuung = float(np.std(radial - (steigung * laengs + r0)))
    if streuung / float(np.mean(radial)) > KREIS_SAUBER:
        raise ValueError(
            f"Die angeklickte Fläche ist kein Kreiskegel: Die Punkte streuen um {streuung:.3f} mm "
            f"um die angepasste Mantellinie."
        )
    if abs(abs(steigung) / math.hypot(1.0, steigung) - sin_beta) > KEGEL_STEIGUNG_SAUBER:
        raise ValueError(
            "Die angeklickte Fläche ist gekrümmt, aber kein Kegel: Der Winkel aus den Normalen "
            f"({math.degrees(math.asin(min(sin_beta, 1.0))):.1f} Grad) passt nicht zur Neigung "
            f"der Fläche ({math.degrees(math.atan(abs(steigung))):.1f} Grad)."
        )

    t0, t1 = float(laengs.min()), float(laengs.max())
    mitte = mitte_2d[0] * e1 + mitte_2d[1] * e2 + 0.5 * (t0 + t1) * achse

    # Senkung oder Zapfen: Bei einer Senkung liegt das Material außen, die Normalen zeigen
    # (in der Ebene senkrecht zur Achse) zur Achse hin.
    zur_achse = mitte_2d - q
    zeigt_hin = np.einsum("ij,ij->i", m, zur_achse)
    return Kegelfund(
        achse=achse,
        mittelpunkt_mm=mitte,
        radius_anfang_mm=float(steigung * t0 + r0),
        radius_ende_mm=float(steigung * t1 + r0),
        laenge_mm=t1 - t0,
        loch=bool(np.mean(zeigt_hin) > 0.0),
        abweichung_mm=streuung,
        dreiecke=len(gebiet),
    )


@dataclass(frozen=True)
class Ebenenfund:
    """Ein gefundenes ebenes Flächenstück, im System der übergebenen Punkte.

    `achse1` und `achse2` liegen in der Fläche, `normale` steht darauf.
    Die drei stehen paarweise senkrecht und sind auf eins normiert --
    sie gehen so in einen `Quader`, und der prüft das.
    """

    normale: np.ndarray
    achse1: np.ndarray
    achse2: np.ndarray
    mittelpunkt_mm: np.ndarray
    halbe_kanten_mm: np.ndarray
    abweichung_mm: float
    dreiecke: int

    def __str__(self) -> str:
        kanten = 2.0 * np.asarray(self.halbe_kanten_mm)
        return (
            f"Ebene {kanten[0]:.2f} x {kanten[1]:.2f} mm, "
            f"Normale {np.round(self.normale, 4).tolist()}, "
            f"Mitte {np.round(self.mittelpunkt_mm, 3).tolist()}, "
            f"Abweichung {self.abweichung_mm:.4f} mm aus {self.dreiecke} Dreiecken"
        )


GLEICHSTAND = 0.005
"""Relativer Flächenunterschied, unter dem eine Lage nach den Bezugsachsen der kleinsten vorgeht."""


def _kleinstes_rechteck(eben: np.ndarray, bezug_u: np.ndarray, bezug_v: np.ndarray) -> float:
    """Der Winkel der längeren Kante des kleinsten umschließenden Rechtecks in der Ebene.

    Geprüft werden die Richtungen der Kanten der konvexen Hülle (eine davon trägt das kleinste
    Rechteck) und die der Bezugsachsen, projiziert in die Ebene (`bezug_u`, `bezug_v` je Achse).
    Eine Bezugslage gewinnt, wenn ihre Fläche höchstens `GLEICHSTAND` über der kleinsten liegt.
    """
    from scipy.spatial import ConvexHull, QhullError

    try:
        huelle = eben[ConvexHull(eben).vertices]
        kanten = np.roll(huelle, -1, axis=0) - huelle
        kandidaten = np.arctan2(kanten[:, 1], kanten[:, 0])
    except (QhullError, ValueError):  # alle Punkte auf einer Linie
        richtung = eben[np.argmax(np.linalg.norm(eben - eben[0], axis=1))] - eben[0]
        kandidaten = np.array([np.arctan2(richtung[1], richtung[0])])
    lang = np.hypot(bezug_u, bezug_v) > 0.3  # Achsen fast entlang der Normalen sagen nichts
    bezugswinkel = np.arctan2(bezug_v[lang], bezug_u[lang])
    alle = np.concatenate([kandidaten, bezugswinkel]) % (0.5 * np.pi)
    c, s = np.cos(alle), np.sin(alle)
    u = eben[:, 0, None] * c + eben[:, 1, None] * s
    v = -eben[:, 0, None] * s + eben[:, 1, None] * c
    breite_u = u.max(axis=0) - u.min(axis=0)
    breite_v = v.max(axis=0) - v.min(axis=0)
    flaeche = breite_u * breite_v
    kleinste = float(flaeche.min())
    bezugsnummern = np.arange(len(kandidaten), len(alle))
    gut = bezugsnummern[flaeche[bezugsnummern] <= kleinste * (1.0 + GLEICHSTAND) + 1e-12]
    wahl = int(gut[np.argmin(flaeche[gut])]) if gut.size else int(np.argmin(flaeche))
    w = float(alle[wahl])
    return w if breite_u[wahl] >= breite_v[wahl] else w + 0.5 * np.pi


def finde_ebene(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    *,
    knickwinkel_grad: float = KNICKWINKEL_GRAD,
    wissen: Flaechenwissen | None = None,
    bezugsachsen: np.ndarray | None = None,
) -> Ebenenfund:
    """Das ebene Flächenstück, auf dem das Dreieck `zelle` liegt.

    Gebraucht für den **Offset** um ein Lager oder eine Kraft: Der
    Nutzer markiert eine Fläche und sagt, wie weit die geschützte Zone
    darüber hinausreichen soll -- "wie eine symmetrische Extrusion im
    CAD". Dafür braucht es die Ausdehnung der Fläche; aus einem Punkt
    und einer Normalen folgt keine Kiste.

    **Die Achsen in der Fläche kommen aus ihrer eigenen Form**, nicht aus den
    Koordinatenachsen. Eine um 30 Grad gedrehte Fläche achsparallel zu fassen,
    machte die Kiste größer als das, was der Nutzer angeklickt hat -- und eine
    geschützte Zone, die stillschweigend wächst, nimmt Material aus der
    Optimierung, das niemand bestellt hat.

    **Seit dem 13.12.2026 das kleinste umschließende Rechteck** statt des zweiten
    Moments. Bei einer fast quadratischen Fläche sagt das zweite Moment nichts über
    die Richtung, und der Quader lag verdreht da (Discord-Meldung, Bodenfläche
    77 x 77 mm). Haben mehrere Lagen fast dieselbe Fläche (`GLEICHSTAND`), gewinnt
    die nach `bezugsachsen` (Zeilen, im System der Punkte; ohne Angabe die
    Koordinatenachsen, im Fenster die CAD-Achsen).

    Raises:
        ValueError: wenn dort keine ebene Fläche liegt.
    """
    punkte = np.asarray(punkte, dtype=np.float64)
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    if not 0 <= zelle < len(dreiecke):
        raise ValueError(f"Das Dreieck {zelle} gibt es in diesem Netz nicht.")

    _pruefe_cad_art(wissen, int(zelle), "ebene")
    gebiet = _gebiet(punkte, dreiecke, int(zelle), knickwinkel_grad, wissen)
    normalen = _normalen(punkte, dreiecke)
    if len(gebiet) < 2:
        raise ValueError(
            f"Die angeklickte Fläche besteht nur aus {len(gebiet)} Dreieck(en). "
            "Daraus lässt sich keine Ausdehnung bestimmen."
        )

    n = normalen[gebiet]
    _u, s, _vt = np.linalg.svd(n, full_matrices=False)
    if s[1] / s[0] > ZWEITE_RICHTUNG:
        raise ValueError(
            "Die angeklickte Fläche ist nicht eben, sie ist gekrümmt: Ihre Normalen "
            f"zeigen in mehrere Richtungen (Anteil {s[1] / s[0]:.2f}). Für die Wandung "
            "einer Bohrung gibt es den geschützten Bereich als Hohlzylinder; eine "
            "Kiste wäre dort das Falsche."
        )

    normale = n.mean(axis=0)
    normale /= np.linalg.norm(normale)

    knoten = np.unique(dreiecke[gebiet].reshape(-1))
    p = punkte[knoten]
    mitte = 0.5 * (p.min(axis=0) + p.max(axis=0))
    # Der Kasten liegt nach den Achsen; steht die Fläche schräg, liegt seine Mitte daneben.
    hoehe = (p - mitte) @ normale
    mitte = mitte + 0.5 * (hoehe.min() + hoehe.max()) * normale

    # **Die Achsen aus der Form der Flaeche.** Das zweite Moment der
    # Punkte in der Ebene liefert die Hauptrichtungen; bei einem Rechteck
    # sind das seine Kanten.
    hilfs = np.array([1.0, 0.0, 0.0]) if abs(normale[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(normale, hilfs)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(normale, e1)

    eben = np.column_stack([(p - mitte) @ e1, (p - mitte) @ e2])
    bezug = np.eye(3) if bezugsachsen is None else np.asarray(bezugsachsen, dtype=np.float64)
    winkel = _kleinstes_rechteck(eben, bezug @ e1, bezug @ e2)
    achse1 = np.cos(winkel) * e1 + np.sin(winkel) * e2
    achse2 = np.cross(normale, achse1)

    laengs = np.column_stack([(p - mitte) @ achse1, (p - mitte) @ achse2])
    halbe = 0.5 * (laengs.max(axis=0) - laengs.min(axis=0))
    mitte = (
        mitte
        + 0.5 * (laengs[:, 0].max() + laengs[:, 0].min()) * achse1
        + 0.5 * (laengs[:, 1].max() + laengs[:, 1].min()) * achse2
    )

    abweichung = float(np.max(np.abs((p - mitte) @ normale)))
    if wissen is not None and wissen.aus_dem_cad and abweichung > EBEN_WOELBUNG_MM:
        # **Eine CAD-Fläche ist eben oder nicht** (27.11.2026). Eine leicht gewölbte Fläche
        # bestand die Probe der Normalen; als Ebene fing ein Lager darauf nur einen Streifen um
        # die Mittelebene. Sie wird ein Flächenstück (`finde_flaechenstueck`).
        raise ValueError(
            f"Die angeklickte CAD-Fläche ist nicht eben, sie ist um {abweichung:.3f} mm gewölbt."
        )
    return Ebenenfund(
        normale=normale,
        achse1=achse1,
        achse2=achse2,
        mittelpunkt_mm=mitte,
        halbe_kanten_mm=halbe,
        abweichung_mm=abweichung,
        dreiecke=len(gebiet),
    )


EBEN_WOELBUNG_MM = 0.01
"""Eine CAD-Fläche gilt als eben, wenn kein Punkt weiter als 0,01 mm neben ihrer Ebene liegt.
Gemessen an allen Beispielteilen (27.11.2026): Ebene CAD-Flächen weichen 0 bis 4e-15 mm ab; die
Kugelkappe des Probekörpers (R = 200 mm, Stich 1 mm) rund 1 mm. Nur bei Flächen aus dem CAD; bei
STL bleibt es bei der Probe der Normalen."""


@dataclass(frozen=True)
class Flaechenstueckfund:
    """Eine gewölbte CAD-Fläche, die weder Ebene noch Zylinder noch Kegel ist: ihre Dreiecke.

    Im System der übergebenen Punkte; die Dreiecke zählen in `punkte_mm`, ihre Normalen zeigen
    nach außen wie im Bauteilnetz.
    """

    punkte_mm: np.ndarray
    dreiecke: np.ndarray

    def _flaechenvektoren(self) -> np.ndarray:
        e = self.punkte_mm[self.dreiecke]
        return 0.5 * np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0])

    @property
    def flaeche_mm2(self) -> float:
        return float(np.linalg.norm(self._flaechenvektoren(), axis=1).sum())

    @property
    def normale(self) -> np.ndarray:
        """Die mittlere Normale (Vektorfläche, normiert); null bei einer geschlossenen Form."""
        summe = self._flaechenvektoren().sum(axis=0)
        laenge = float(np.linalg.norm(summe))
        return summe / laenge if laenge > 1e-12 * max(self.flaeche_mm2, 1.0) else np.zeros(3)

    @property
    def mittelpunkt_mm(self) -> np.ndarray:
        """Der Flächenschwerpunkt."""
        gewicht = np.linalg.norm(self._flaechenvektoren(), axis=1)
        mitten = self.punkte_mm[self.dreiecke].mean(axis=1)
        return (gewicht[:, None] * mitten).sum(axis=0) / gewicht.sum()

    @property
    def stich_mm(self) -> float:
        """Wie weit die Fläche aus der Ebene durch ihre Randpunkte heraussteht (Wölbung)."""
        n = self.normale
        if not n.any():
            return float("nan")
        h = (self.punkte_mm - self.mittelpunkt_mm) @ n
        return float(h.max() - h.min())

    def __str__(self) -> str:
        return (
            f"gewölbte Fläche, {self.flaeche_mm2:.1f} mm², Stich {self.stich_mm:.2f} mm, "
            f"{len(self.dreiecke)} Dreiecke"
        )


def finde_flaechenstueck(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    *,
    knickwinkel_grad: float = KNICKWINKEL_GRAD,
    wissen: Flaechenwissen | None = None,
) -> Flaechenstueckfund:
    """Die CAD-Fläche unter `zelle` als Flächenstück -- nur bei Flächen aus dem CAD (STEP).

    Der Rückfall nach Zylinder, Kegel und Ebene. Bei STL gibt es keine CAD-Flächen; das Stück wüchse
    über den Knickwinkel und könnte an einem organischen Teil das ganze Bauteil sein.

    Raises:
        ValueError: ohne Flächen aus dem CAD.
    """
    del knickwinkel_grad  # die Einteilung kommt aus dem CAD; Schnittstelle wie die anderen Suchen
    if wissen is None or not wissen.aus_dem_cad:
        raise ValueError(
            "Eine gewölbte Fläche lässt sich nur bei einem STEP-Bauteil als Ganzes wählen: Dort "
            "ist bekannt, wo die CAD-Fläche endet. Bei STL eine ebene Fläche, eine Bohrung oder "
            "eine Senkung anklicken."
        )
    if not 0 <= int(zelle) < len(dreiecke):
        raise ValueError(f"Das Dreieck {zelle} gibt es in diesem Netz nicht.")
    gebiet = np.asarray(wissen.flaeche_um(int(zelle)), dtype=np.int64)
    knoten, neu = np.unique(np.asarray(dreiecke)[gebiet], return_inverse=True)
    return Flaechenstueckfund(
        punkte_mm=np.asarray(punkte, dtype=np.float64)[knoten],
        dreiecke=neu.reshape(-1, 3).astype(np.int64),
    )
