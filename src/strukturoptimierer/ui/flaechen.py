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

from collections import deque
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


def _kantennachbarn(dreiecke: np.ndarray) -> dict[int, list[int]]:
    """Welche Dreiecke teilen sich eine Kante.

    Über die sortierten Kantenpaare: Zwei Dreiecke mit derselben Kante
    sind Nachbarn. Gebaut wird das in einem Rutsch mit numpy, weil die
    Netze der Testteile zehntausende Dreiecke haben.
    """
    m = len(dreiecke)
    kanten = np.concatenate([dreiecke[:, [0, 1]], dreiecke[:, [1, 2]], dreiecke[:, [2, 0]]], axis=0)
    kanten = np.sort(kanten, axis=1)
    gehoert_zu = np.tile(np.arange(m), 3)

    reihenfolge = np.lexsort((kanten[:, 1], kanten[:, 0]))
    kanten = kanten[reihenfolge]
    gehoert_zu = gehoert_zu[reihenfolge]

    gleich = np.all(kanten[1:] == kanten[:-1], axis=1)
    nachbarn: dict[int, list[int]] = {}
    for i in np.flatnonzero(gleich):
        links, rechts = int(gehoert_zu[i]), int(gehoert_zu[i + 1])
        if links == rechts:
            continue
        nachbarn.setdefault(links, []).append(rechts)
        nachbarn.setdefault(rechts, []).append(links)
    return nachbarn


def _wachse(
    normalen: np.ndarray,
    nachbarn: dict[int, list[int]],
    start: int,
    grenze: float,
) -> list[int]:
    """Alle Dreiecke, die über flache Kanten mit dem Start verbunden sind."""
    gesehen = {start}
    schlange = deque([start])
    while schlange:
        hier = schlange.popleft()
        for dort in nachbarn.get(hier, ()):
            if dort in gesehen:
                continue
            if float(np.dot(normalen[hier], normalen[dort])) < grenze:
                continue
            gesehen.add(dort)
            schlange.append(dort)
    return sorted(gesehen)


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
    return int(np.argmin(np.where(drinnen, abstand_ebene, kanten)))


def finde_zylinder(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    *,
    knickwinkel_grad: float = KNICKWINKEL_GRAD,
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

    normalen = _normalen(punkte, dreiecke)
    grenze = float(np.cos(np.radians(knickwinkel_grad)))
    gebiet = _wachse(normalen, _kantennachbarn(dreiecke), int(zelle), grenze)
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


def finde_ebene(
    punkte: np.ndarray,
    dreiecke: np.ndarray,
    zelle: int,
    *,
    knickwinkel_grad: float = KNICKWINKEL_GRAD,
) -> Ebenenfund:
    """Das ebene Flächenstück, auf dem das Dreieck `zelle` liegt.

    Gebraucht für den **Offset** um ein Lager oder eine Kraft: Der
    Nutzer markiert eine Fläche und sagt, wie weit die geschützte Zone
    darüber hinausreichen soll -- "wie eine symmetrische Extrusion im
    CAD". Dafür braucht es die Ausdehnung der Fläche; aus einem Punkt
    und einer Normalen folgt keine Kiste.

    **Die Achsen in der Fläche kommen aus ihrer eigenen Form** (zweites
    Moment der Punkte), nicht aus den Koordinatenachsen. Eine um 30 Grad
    gedrehte Fläche achsparallel zu fassen, machte die Kiste größer als
    das, was der Nutzer angeklickt hat -- und eine geschützte Zone, die
    stillschweigend wächst, nimmt Material aus der Optimierung, das
    niemand bestellt hat.

    Raises:
        ValueError: wenn dort keine ebene Fläche liegt.
    """
    punkte = np.asarray(punkte, dtype=np.float64)
    dreiecke = np.asarray(dreiecke, dtype=np.int64)
    if not 0 <= zelle < len(dreiecke):
        raise ValueError(f"Das Dreieck {zelle} gibt es in diesem Netz nicht.")

    normalen = _normalen(punkte, dreiecke)
    grenze = float(np.cos(np.radians(knickwinkel_grad)))
    gebiet = _wachse(normalen, _kantennachbarn(dreiecke), int(zelle), grenze)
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

    # **Die Achsen aus der Form der Flaeche.** Das zweite Moment der
    # Punkte in der Ebene liefert die Hauptrichtungen; bei einem Rechteck
    # sind das seine Kanten.
    hilfs = np.array([1.0, 0.0, 0.0]) if abs(normale[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(normale, hilfs)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(normale, e1)

    eben = np.column_stack([(p - mitte) @ e1, (p - mitte) @ e2])
    streuung = eben.T @ eben
    _eigen, richtungen = np.linalg.eigh(streuung)
    achse1 = richtungen[0, 1] * e1 + richtungen[1, 1] * e2
    achse2 = np.cross(normale, achse1)

    laengs = np.column_stack([(p - mitte) @ achse1, (p - mitte) @ achse2])
    halbe = 0.5 * (laengs.max(axis=0) - laengs.min(axis=0))
    mitte = (
        mitte
        + 0.5 * (laengs[:, 0].max() + laengs[:, 0].min()) * achse1
        + 0.5 * (laengs[:, 1].max() + laengs[:, 1].min()) * achse2
    )

    return Ebenenfund(
        normale=normale,
        achse1=achse1,
        achse2=achse2,
        mittelpunkt_mm=mitte,
        halbe_kanten_mm=halbe,
        abweichung_mm=float(np.max(np.abs((p - mitte) @ normale))),
        dreiecke=len(gebiet),
    )
