# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Rechnung hinter den Drehringen im Bild -- ohne Qt.

Der Nutzer wollte Offset-Bereiche und Kräfte von Hand drehen, schon während er sie festlegt, wie
mit „Verschieben“ in Fusion und Move in SolidCraft (20. und 21.12.2026). Es gibt zwei Arten Ringe:

* **Offset-Bereich auf einer ebenen Fläche:** ein Ring in der Ebene der Fläche. Gedreht wird nur um
  die Dicke, so wie die Spalte „Drehung“ der Lastenliste (`ui/lasten.py`, `drehung_von` und
  `mit_drehung`); Mitte, Kanten und Dicke bleiben.
* **Kraft:** drei Ringe um den Angriffspunkt, x, y und z, jeder mit eigenem Winkel. Null heißt bei
  allen dreien: senkrecht in die Fläche hinein. Ein Zug zählt vom gemerkten Winkel weiter, und ein
  getippter Winkel gibt immer dieselbe Richtung, egal in welcher Reihenfolge (`kraftrichtung`).

**Gerechnet wird im Bild**, also im Druckkoordinatensystem. Das ist eine echte Drehung des
CAD-Systems; ein Winkel um eine Achse ist in beiden derselbe, mit demselben Drehsinn (geprüft in
`tests/test_drehgriff.py`). Die Ringe messen deshalb nur Winkeländerungen; gedreht wird im CAD.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

RASTER_GRAD = 15.0
"""Mit gedrückter Strg-Taste rastet der Winkel in diesen Schritten ein (Nutzer, 20.12.2026)."""

RINGZUGABE = 1.15
"""Der Ring einer Zone liegt um diesen Faktor außerhalb ihrer halben Diagonale in der Ebene."""

KRAFTRINGZUGABE = 1.2
"""Der Radius der Kraftringe als Vielfaches der Pfeillänge: Der Griff sitzt hinter dem Pfeil."""

GRIFFPLATZ_GRAD = 45.0
"""Platz der Griffe auf den Kraftringen bei Winkel null, vom Pfeilende aus. Am Pfeilende selbst
kreuzen sich die Ringe: Dort lägen die Griffe übereinander, und man erwischte den falschen (gemessen
mit echten Mausereignissen, 21.12.2026)."""


@dataclass(frozen=True)
class Ring:
    """Ein Drehring im Bild (Druckkoordinaten)."""

    mitte: np.ndarray
    normale: np.ndarray
    """Drehachse, Einheitsvektor; gedreht wird rechtsdrehend um sie."""
    nullrichtung: np.ndarray
    """Einheitsvektor in der Ringebene: Dort sitzt der Griff, bevor gezogen wird."""
    radius: float
    start_grad: float
    """Der ganze Winkel beim Griff in Nullstellung; er bestimmt, wo das Raster einrastet."""


def ebenenwinkel(mitte, normale, nullrichtung, punkt) -> float | None:
    """Der Winkel von `punkt` um `normale` durch `mitte`, gemessen von `nullrichtung`, in Grad.

    Rechtsdrehend um die Normale, in (-180, 180]; `None`, wenn der Punkt auf der Achse liegt (dort
    gibt es keinen Winkel).
    """
    n = np.asarray(normale, dtype=float)
    n = n / np.linalg.norm(n)
    d = np.asarray(punkt, dtype=float) - np.asarray(mitte, dtype=float)
    d = d - (d @ n) * n
    if np.linalg.norm(d) < 1e-12:
        return None
    u = np.asarray(nullrichtung, dtype=float)
    u = u - (u @ n) * n
    return math.degrees(math.atan2(float(np.cross(u, d) @ n), float(u @ d)))


def winkelschritt(vorher: float, jetzt: float) -> float:
    """Der kleinste Schritt von `vorher` nach `jetzt` in Grad, in (-180, 180].

    Beim Ziehen springt der gemessene Winkel an der Naht von 180 auf -180; aufsummiert werden
    deshalb nur die Schritte.
    """
    schritt = (jetzt - vorher + 180.0) % 360.0 - 180.0
    return 180.0 if schritt == -180.0 else schritt


def halbkreis(grad: float) -> float:
    """Ein Winkel in (-90, 90] wie `drehung_von`: Um 180° gedreht ist es derselbe Quader."""
    w = (grad + 90.0) % 180.0 - 90.0
    return 90.0 if math.isclose(w, -90.0, abs_tol=1e-9) else w


def vollkreis(grad: float) -> float:
    """Ein Winkel in (-180, 180]."""
    return winkelschritt(0.0, grad)


def eingerastet(start_grad: float, zug_grad: float, raster_grad: float | None) -> float:
    """Um wie viel gedreht wird, wenn um `zug_grad` gezogen ist.

    Mit Raster rastet der **ganze** Winkel (Start plus Zug) auf ein Vielfaches ein, nicht der Zug:
    Aus 4° werden so 15°, 30°, 45° und nicht 19°, 34°, 49°.
    """
    if not raster_grad:
        return zug_grad
    return raster_grad * round((start_grad + zug_grad) / raster_grad) - start_grad


def drehmatrix(achse, grad: float) -> np.ndarray:
    """3x3-Drehung um `achse` (Einheitslänge nicht nötig), rechtsdrehend (Rodrigues)."""
    n = np.asarray(achse, dtype=float)
    n = n / np.linalg.norm(n)
    w = math.radians(grad)
    k = np.array([[0.0, -n[2], n[1]], [n[2], 0.0, -n[0]], [-n[1], n[0], 0.0]])
    return np.eye(3) + math.sin(w) * k + (1.0 - math.cos(w)) * (k @ k)


def drehe(vektor, achse, grad: float) -> np.ndarray:
    """`vektor`, um `achse` gedreht."""
    return drehmatrix(achse, grad) @ np.asarray(vektor, dtype=float)


def schnitt_mit_ebene(ursprung, richtung, mitte, normale) -> np.ndarray | None:
    """Wo der Strahl die Ebene trifft; `None`, wenn er parallel läuft oder von ihr wegzeigt."""
    o = np.asarray(ursprung, dtype=float)
    r = np.asarray(richtung, dtype=float)
    n = np.asarray(normale, dtype=float)
    nenner = float(r @ n)
    if abs(nenner) < 1e-12 * float(np.linalg.norm(r)):
        return None
    t = float((np.asarray(mitte, dtype=float) - o) @ n) / nenner
    if t < 0.0:
        return None
    return o + t * r


def abstand_zum_linienzug(punkt, linienzug: np.ndarray) -> float:
    """Der kleinste Abstand eines Punkts zu einem Linienzug (n x 2, Bildpunkte)."""
    p = np.asarray(punkt, dtype=float)
    a, b = np.asarray(linienzug[:-1], dtype=float), np.asarray(linienzug[1:], dtype=float)
    ab = b - a
    laenge2 = np.maximum((ab * ab).sum(axis=1), 1e-300)
    t = np.clip(((p - a) * ab).sum(axis=1) / laenge2, 0.0, 1.0)
    return float(np.linalg.norm(a + t[:, None] * ab - p, axis=1).min())


def ring_um_quader(mitte, achsen, halbe_kanten, drehung_grad: float) -> Ring:
    """Der Ring um eine Offset-Zone: in der Ebene der Fläche, um die Dicke (dritte Achse)."""
    a = np.asarray(achsen, dtype=float)
    n = a[2] / np.linalg.norm(a[2])
    u = a[0] - (a[0] @ n) * n
    h = np.asarray(halbe_kanten, dtype=float)
    return Ring(
        mitte=np.asarray(mitte, dtype=float),
        normale=n,
        nullrichtung=u / np.linalg.norm(u),
        radius=RINGZUGABE * float(math.hypot(h[0], h[1])),
        start_grad=float(drehung_grad),
    )


def kraftdrehung(winkel) -> np.ndarray:
    """Die Drehung aus den drei Ringwinkeln: erst um x, dann um y, dann um z (feste Achsen).

    Die Reihenfolge ist fest, damit drei Zahlen genau eine Richtung sind. Ändert man nur einen
    Winkel, dreht sich die Kraft genau um die Achse, die der Ring im Bild zeigt (`kraftringe`).
    """
    x, y, z = np.eye(3)
    a, b, c = winkel
    return drehmatrix(z, c) @ drehmatrix(y, b) @ drehmatrix(x, a)


def kraftrichtung(bezug, winkel) -> np.ndarray:
    """Die Kraftrichtung (CAD): `bezug`, um die drei Ringwinkel gedreht."""
    # Drehreste wie 6e-17 stünden sonst als -0,00 in den Feldern.
    return np.round(kraftdrehung(winkel) @ np.asarray(bezug, dtype=float), 12) + 0.0


def kraftwinkel(bezug, richtung) -> tuple[float, float, float]:
    """Ringwinkel, die `bezug` in `richtung` drehen (beides Einheitsvektoren, CAD).

    Gebraucht, wenn die Richtung aus den Feldern oder aus einer Datei kommt. Eine Richtung hat nur
    zwei Freiheiten, es gibt also viele Lösungen; genommen wird die mit einem Winkel null und den
    kleinsten Beträgen. Wer einen Ring dreht, bekommt dadurch genau diesen Winkel zurück.
    """
    u, d = np.asarray(bezug, dtype=float), np.asarray(richtung, dtype=float)
    if np.allclose(u, d, atol=1e-9):
        return (0.0, 0.0, 0.0)
    achsen = np.eye(3)
    beste: tuple[float, float, tuple[float, float, float]] | None = None
    # Erst um `erst`, dann um `dann`: Die zweite Drehung ändert den Anteil längs `dann` nicht, die
    # erste muss ihn also schon richtig stellen: p*cos + q*sin = Zielanteil.
    for erst, dann in ((0, 2), (1, 2), (0, 1)):
        e, n = achsen[erst], achsen[dann]
        p, q = float(u @ n), float(np.cross(e, u) @ n)
        laenge = math.hypot(p, q)
        mitte = math.atan2(q, p)
        oeffnung = math.acos(min(1.0, max(-1.0, float(d @ n) / laenge))) if laenge > 1e-9 else 0.0
        for w in (mitte + oeffnung, mitte - oeffnung) if laenge > 1e-9 else (0.0,):
            winkel = [0.0, 0.0, 0.0]
            winkel[erst] = vollkreis(math.degrees(w))
            zwischen = drehe(u, e, winkel[erst])
            quer = zwischen - (zwischen @ n) * n
            if np.linalg.norm(quer) > 1e-9:
                winkel[dann] = ebenenwinkel(np.zeros(3), n, quer, d) or 0.0
            fehler = float(np.linalg.norm(kraftdrehung(winkel) @ u - d))
            # Bei einer Rundung auf 1e-6 zählen beide als genau; dann entscheiden kleine Winkel.
            mass = (round(fehler, 6), round(sum(abs(x) for x in winkel), 6))
            if beste is None or mass < beste[:2]:
                beste = (*mass, (winkel[0], winkel[1], winkel[2]))
    assert beste is not None
    a, b, c = (0.0 if abs(x) < 1e-9 else x for x in beste[2])
    return (a, b, c)


def kraftringe(anker, pfeilende, winkel, achsen, pfeillaenge: float) -> list[Ring]:
    """Die drei Ringe um einen Kraftpfeil, für x, y und z.

    Args:
        anker: Der Angriffspunkt, an dem die Pfeilspitze sitzt (Bild).
        pfeilende: Wohin das Pfeilende bei Winkel null zeigt (CAD, Einheitsvektor).
        winkel: Die drei Ringwinkel.
        achsen: Die CAD-Achsen im Bild, als Zeilen.
        pfeillaenge: Die Länge des Pfeils in mm.

    Es gibt immer alle drei, auch den um die Achse der Kraft selbst: Er dreht den Pfeil nur um
    sich, bis ein anderer Ring ihn gekippt hat (Nutzer, 21.12.2026: „die grüne Achse sieht man
    nicht“). Der Griff steht dort, wohin er gezogen wurde.
    """
    x, y, z = np.eye(3)
    a, b, c = winkel
    um_z, um_yz = drehmatrix(z, c), drehmatrix(z, c) @ drehmatrix(y, b)
    lage = (um_yz, um_z, np.eye(3))  # was nach der eigenen Drehung noch kommt
    ende = np.asarray(pfeilende, dtype=float)
    ringe = []
    for k, e in enumerate((x, y, z)):
        quer = ende - (ende @ e) * e
        laenge = float(np.linalg.norm(quer))
        null = quer / laenge if laenge > 0.1 else np.eye(3)[(k + 1) % 3]
        griff = drehe(null, e, GRIFFPLATZ_GRAD + (a, b, c)[k])
        ringe.append(
            Ring(
                mitte=np.asarray(anker, dtype=float),
                normale=(lage[k] @ e) @ np.asarray(achsen, dtype=float),
                nullrichtung=(lage[k] @ griff) @ np.asarray(achsen, dtype=float),
                radius=KRAFTRINGZUGABE * float(pfeillaenge),
                start_grad=float((a, b, c)[k]),
            )
        )
    return ringe


def ringpunkt(ring: Ring, winkel_grad: float) -> np.ndarray:
    """Der Punkt auf dem Ring beim Winkel `winkel_grad`, gemessen von der Nullrichtung."""
    v = np.cross(ring.normale, ring.nullrichtung)
    w = math.radians(winkel_grad)
    return ring.mitte + ring.radius * (math.cos(w) * ring.nullrichtung + math.sin(w) * v)
