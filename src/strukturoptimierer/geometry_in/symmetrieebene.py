"""Hilfen, um eine Symmetrieebene zu bestimmen: Mittelebene, Fläche, Mitte des Bauraums.

Alles in CAD-Koordinaten (mm); das Ergebnis ist Punkt und Normale, wie `symmetrie:` sie erwartet.
Die Hilfen sind rein rechnerisch; das Anklicken der Flächen gehört zur Oberfläche.
"""

from __future__ import annotations

import math

import numpy as np

PARALLEL_TOLERANZ_GRAD = 1.0
"""Wie weit zwei Flächennormalen voneinander abweichen dürfen und noch als parallel gelten."""


def _normiert(normale, wo: str) -> np.ndarray:
    n = np.asarray(normale, dtype=np.float64).ravel()
    laenge = float(np.linalg.norm(n))
    if n.shape != (3,) or laenge < 1e-12:
        raise ValueError(f"Die Normale {wo} braucht drei Werte und darf nicht null sein.")
    return n / laenge


def mittelebene(punkt_a, normale_a, punkt_b, normale_b) -> tuple[np.ndarray, np.ndarray]:
    """Die Ebene genau zwischen zwei parallelen Flächen.

    Die Normalen dürfen entgegengesetzt zeigen (zwei Außenflächen eines Stegs) oder gleich
    (zwei Flächen derselben Richtung); die Mittelebene liegt in beiden Fällen in der Mitte des
    Abstands entlang der Normalen.

    Returns:
        (Punkt, Normale) der Mittelebene; die Normale ist die der ersten Fläche.

    Raises:
        ValueError: wenn die Flächen nicht parallel sind (Winkel über `PARALLEL_TOLERANZ_GRAD`) oder
            in derselben Ebene liegen (keine Mitte dazwischen).
    """
    na = _normiert(normale_a, "der ersten Fläche")
    nb = _normiert(normale_b, "der zweiten Fläche")
    pa = np.asarray(punkt_a, dtype=np.float64).ravel()
    pb = np.asarray(punkt_b, dtype=np.float64).ravel()
    if abs(float(na @ nb)) < math.cos(math.radians(PARALLEL_TOLERANZ_GRAD)):
        winkel = math.degrees(math.acos(min(1.0, abs(float(na @ nb)))))
        raise ValueError(
            f"Die beiden Flächen sind nicht parallel (Winkel {winkel:.3g} Grad, erlaubt "
            f"{PARALLEL_TOLERANZ_GRAD:g}). Eine Mittelebene gibt es nur zwischen parallelen "
            "Flächen."
        )
    abstand = float((pb - pa) @ na)
    if abs(abstand) < 1e-9:
        raise ValueError(
            "Die beiden Flächen liegen in derselben Ebene; dazwischen gibt es keine Mitte."
        )
    return pa + 0.5 * abstand * na, na


def bauraummitte(minimum_mm, maximum_mm, achse: int) -> tuple[np.ndarray, np.ndarray]:
    """Die Ebene in der Mitte des Bauraums, senkrecht zur Achse 0 (x), 1 (y) oder 2 (z)."""
    if achse not in (0, 1, 2):
        raise ValueError(f"Die Achse muss 0, 1 oder 2 sein, angegeben ist {achse}.")
    lo = np.asarray(minimum_mm, dtype=np.float64).ravel()
    hi = np.asarray(maximum_mm, dtype=np.float64).ravel()
    if lo.shape != (3,) or hi.shape != (3,) or np.any(hi <= lo):
        raise ValueError(
            "Der Bauraum braucht je drei Werte, und das Maximum muss über dem Minimum liegen."
        )
    punkt = 0.5 * (lo + hi)
    normale = np.zeros(3)
    normale[achse] = 1.0
    return punkt, normale


def _linie(punkt_a, punkt_b) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Anfang, Ende und Einheitsrichtung der Linie zwischen zwei Punkten."""
    a = np.asarray(punkt_a, dtype=np.float64).ravel()
    b = np.asarray(punkt_b, dtype=np.float64).ravel()
    if a.shape != (3,) or b.shape != (3,):
        raise ValueError("Ein Punkt braucht drei Koordinaten.")
    laenge = float(np.linalg.norm(b - a))
    if laenge < 1e-9:
        raise ValueError(
            "Die beiden Punkte liegen aufeinander; zwischen ihnen gibt es keine Linie und "
            "damit keine Richtung."
        )
    return a, b, (b - a) / laenge


def senkrechte_ebene(punkt_a, punkt_b) -> tuple[np.ndarray, np.ndarray]:
    """Die Ebene in der Mitte der Linie zwischen zwei Punkten, senkrecht zur Linie.

    Returns:
        (Mitte der Strecke, Einheitsrichtung von a nach b) als Punkt und Normale.

    Raises:
        ValueError: wenn die Punkte aufeinander liegen.
    """
    a, b, richtung = _linie(punkt_a, punkt_b)
    return 0.5 * (a + b), richtung


def ebene_durch_linie(
    punkt_a, punkt_b, winkel_grad: float = 0.0, bezug=(0.0, 0.0, 1.0)
) -> tuple[np.ndarray, np.ndarray]:
    """Eine Ebene, die die Linie zwischen zwei Punkten enthält, um die Linie gedreht.

    Bei 0 Grad enthält die Ebene zusätzlich die Richtung `bezug` (Vorgabe: die CAD-z-Achse, also
    die senkrechte Ebene durch die Linie). Die weiteren Winkel drehen die Ebene um die Linie
    (Rechte-Hand-Regel um die Richtung a nach b); 90 Grad steht senkrecht auf der Ebene bei 0 Grad.
    Verläuft die Linie parallel zu `bezug`, gilt ersatzweise die x-, sonst die y-Achse.

    Returns:
        (Punkt auf der Linie in der Mitte, Normale der Ebene).

    Raises:
        ValueError: wenn die Punkte aufeinander liegen oder der Winkel keine Zahl ist.
    """
    a, b, d = _linie(punkt_a, punkt_b)
    if not math.isfinite(float(winkel_grad)):
        raise ValueError(f"Der Drehwinkel muss eine Zahl sein, angegeben ist {winkel_grad}.")
    kandidaten = [
        np.asarray(bezug, dtype=np.float64).ravel(),
        np.array([1.0, 0.0, 0.0]),
        np.array([0.0, 1.0, 0.0]),
    ]
    n0 = None
    for e in kandidaten:
        kreuz = np.cross(d, e)
        if np.linalg.norm(kreuz) > 1e-6 * max(1.0, np.linalg.norm(e)):
            n0 = kreuz / np.linalg.norm(kreuz)
            break
    assert n0 is not None  # die Kandidaten stehen nicht alle parallel zu d
    w = math.radians(float(winkel_grad))
    normale = n0 * math.cos(w) + np.cross(d, n0) * math.sin(w)
    return 0.5 * (a + b), normale / np.linalg.norm(normale)
