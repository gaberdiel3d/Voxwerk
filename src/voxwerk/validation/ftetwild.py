# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Adapter fuer fTetWild -- der Tetraedervernetzer des Nachweises.

Konzept, "Externe Bausteine hinter Adaptern": Jeder Adapter bekommt einen Test,
ohne den Baustein laeuft der Kern weiter. Fehlt fTetWild, faellt der Nachweis
mit Grund aus (`ftetwild_benutzbar`), der Lauf bleibt.

**Warum fTetWild.** Bis zum 01.11.2026 vernetzte Gmsh den Nachweis. Gmsh steht
unter GPL-2+ und sperrt den Verkauf (docs/stueckliste.md). fTetWild steht unter
MPL-2.0 und kommt als PyPI-Wheel `pytetwild` (Lizenz und mitgelieferte
Bibliotheken: docs/stueckliste.md). Es laeuft **im selben Prozess**; MPL-2.0
verlangt die Offenlegung der MPL-Dateien bei Weitergabe, nicht die des eigenen
Programms.

**Was fTetWild anders macht als Gmsh.** Gmsh uebernahm die Eingabehaut
unveraendert und verfeinerte nur innen -- bei grober Haut mit Splittern
(q_min 0,000 am Bauteil). fTetWild vernetzt auch die Oberflaeche neu und haelt
sie dabei innerhalb einer Huelle der Breite `HUELLE_RELATIV * Diagonale`.
Gemessen am Bauteil (docs/arbeitsstand.md, "Warum rechnet fTetWild weicher als
Gmsh"): Randknoten im Mittel 0,0001 mm von der Haut, hoechstens 0,09 mm,
Volumen +0,04 %, q_min 0,23 bis 0,6, keine Splitter. **Das Volumen ist deshalb
nicht exakt das der Haut**, sondern auf die Huelle genau (Tests).

**fTetWild ist nicht deterministisch, und das laesst sich nicht abstellen.**
Gemessen am 01.11.2026 mit pytetwild 0.4.2: Dieselbe Haut ergibt bei jedem
Aufruf ein anderes Netz, auch mit einem Faden und in frischen Prozessen
(10-mm-Wuerfel, h = 2 mm: 694 bis 831 Knoten). Die Schnittstelle bietet keinen
Startwert an. Das widerspricht der Projektregel "Zufall nur mit festem Seed".
Gemessen ist die Wirkung auf den Nachweis am Bauteil aus `examples` (Entwurf A,
1 mm Voxel, Kante 2 mm, drei Laeufe, PARDISO): 189.657 bis 192.807 Tetraeder,
Nachgiebigkeit 9,0349 / 9,0497 / 9,0369 N*mm (Spanne 0,16 %), Auslastung
0,0557 / 0,0554 / 0,0552 (Spanne 0,9 %).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

HUELLE_RELATIV = 1e-3
"""Breite der Huelle um die Eingabehaut, relativ zur Diagonale des Begrenzungsquaders.

Der Vorgabewert von fTetWild (`epsilon`), hier ausdrücklich gesetzt: Mit ihm
sind alle Messungen gemacht (Bauteil, Quader, Rohr; docs/arbeitsstand.md).
Am Bauteil (Diagonale rund 160 mm) sind das 0,16 mm; gemessen lagen die
Randknoten hoechstens 0,09 mm von der Haut.
"""

OPTIMIEREN = True
"""fTetWild verbessert die Elementguete nach dem Einfuegen (`optimize`).

Ohne diese Stufe entstehen die Splitter, die das Gmsh-Netz hatte; gemessen
ist nur mit ihr.
"""

VEREINFACHEN = False
"""fTetWild vereinfacht die Eingabehaut nicht vorab (`simplify`).

Die Haut kommt bereits auf die Nachweiskante vergroebert an
(`validation.netz_vergroebern`); eine zweite, unkontrollierte Vereinfachung
würde die Geometrie ohne Ausweis veraendern. Gemessen ist nur so.
"""


class FTetWildFehlt(RuntimeError):
    """fTetWild ist nicht installiert oder laesst sich nicht laden."""


def ftetwild_benutzbar() -> str | None:
    """Prueft, ob fTetWild geladen werden kann. Gibt den Grund zurueck, wenn nicht.

    Unterschieden wird ein **fehlendes** Paket von einem, das da ist, aber nicht
    laedt (etwa eine von Smart App Control blockierte DLL, docs/umgebung.md) --
    die Abhilfe ist eine andere.

    Returns:
        None, wenn fTetWild laedt; sonst eine kurze deutsche Begruendung.
    """
    try:
        import pytetwild  # noqa: F401
    except ModuleNotFoundError as fehler:
        if fehler.name in (None, "pytetwild"):
            return "Das Paket pytetwild ist nicht installiert (pip install pytetwild)"
        # **pytetwild 0.4.2 laedt pyvista beim Import**, fuehrt es aber nur als
        # Extra (`pytetwild[all]`). Gemessen am 01.11.2026 in einer Umgebung
        # ohne pyvista; deshalb steht pyvista in pyproject.toml bei `export`.
        return (
            f"Das Paket pytetwild lässt sich nicht laden, weil das Paket {fehler.name} "
            f"fehlt, das es beim Import braucht (pip install {fehler.name})"
        )
    except (ImportError, OSError) as fehler:
        return (
            f"Das Paket pytetwild lässt sich nicht laden: {type(fehler).__name__}: {fehler}. "
            "Wird eine DLL blockiert (Smart App Control), siehe docs/umgebung.md"
        )
    return None


def _pruefe_kante(elementgroesse_mm: float) -> float:
    if not math.isfinite(elementgroesse_mm) or elementgroesse_mm <= 0.0:
        raise ValueError(
            f"Die Elementgröße muss positiv und endlich sein, angegeben ist {elementgroesse_mm}."
        )
    return float(elementgroesse_mm)


def _pruefe_haut(haut_knoten: Any, haut_flaechen: Any) -> tuple[np.ndarray, np.ndarray]:
    """Form, Wertebereich und Dichtheit der Eingabehaut.

    **Dicht** heisst hier: Jede Kante gehoert zu genau zwei Dreiecken. Das ist die
    Bedingung, unter der eine Oberflaeche einen Koerper umschliesst; ein offenes
    Netz würde fTetWild zwar fuellen, aber nach eigenem Ermessen schliessen.
    """
    knoten = np.asarray(haut_knoten, dtype=np.float64)
    flaechen = np.asarray(haut_flaechen)
    if knoten.size == 0 or flaechen.size == 0:
        raise ValueError(
            "Die Oberfläche ist leer: Ohne Knoten und Dreiecke gibt es nichts zu vernetzen."
        )
    if knoten.ndim != 2 or knoten.shape[1] != 3:
        raise ValueError(f"Die Knoten müssen die Form (n, 3) haben, angegeben ist {knoten.shape}.")
    if flaechen.ndim != 2 or flaechen.shape[1] != 3:
        raise ValueError(
            f"Die Dreiecke müssen die Form (m, 3) haben, angegeben ist {flaechen.shape}."
        )
    if not np.issubdtype(flaechen.dtype, np.integer):
        raise ValueError(f"Die Dreiecke müssen Knotennummern sein, angegeben ist {flaechen.dtype}.")
    if not np.all(np.isfinite(knoten)):
        raise ValueError("Die Knotenkoordinaten müssen endlich sein; es stehen NaN oder ∞ darin.")
    flaechen = flaechen.astype(np.int64)
    if flaechen.min() < 0 or flaechen.max() >= len(knoten):
        raise ValueError(
            f"Die Dreiecke verweisen auf Knoten, die es nicht gibt (Nummern {flaechen.min()} "
            f"bis {flaechen.max()}, vorhanden 0 bis {len(knoten) - 1})."
        )

    kanten = np.sort(flaechen[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
    _einzeln, anzahl = np.unique(kanten, axis=0, return_counts=True)
    offen = int(np.count_nonzero(anzahl != 2))
    if offen:
        raise ValueError(
            f"Die Oberfläche ist nicht dicht: {offen} Kanten gehören nicht zu genau zwei "
            "Dreiecken. Ein Tetraedernetz lässt sich nur in eine geschlossene Oberfläche "
            "füllen."
        )
    return knoten, flaechen


def positiv_orientiert(knoten: np.ndarray, tetraeder: np.ndarray) -> np.ndarray:
    """Dreht negativ orientierte Tetraeder um (Tausch der Knoten 1 und 2).

    pytetwild 0.4.2 liefert durchweg negativ orientierte Tetraeder (gemessen:
    alle 3.210 am 10-mm-Wuerfel). Die FE-Rechnung braucht eine einheitliche
    Orientierung; die Nachgiebigkeit aendert das Umdrehen nicht (gemessen am
    Bauteil, docs/arbeitsstand.md, "fTetWild: Orientierung ist nicht die Ursache").
    """
    elemente = np.array(tetraeder, dtype=np.int64)
    a, b, c = (knoten[elemente[:, i]] - knoten[elemente[:, 0]] for i in (1, 2, 3))
    negativ = np.einsum("ij,ij->i", a, np.cross(b, c)) < 0.0
    elemente[negativ, 1], elemente[negativ, 2] = (
        elemente[negativ, 2].copy(),
        elemente[negativ, 1].copy(),
    )
    return elemente


def vernetze_tetraeder_ftetwild(
    haut_knoten: Any, haut_flaechen: Any, elementgroesse_mm: float
) -> tuple[np.ndarray, np.ndarray]:
    """Fuellt eine geschlossene Dreieckshaut mit linearen Tetraedern.

    Args:
        haut_knoten: Knoten der Haut in mm, Form (n, 3).
        haut_flaechen: Dreiecke als nullbasierte Knotennummern, Form (m, 3).
        elementgroesse_mm: Angestrebte Tetraederkante in mm (`edge_length_abs`).

    Returns:
        Knoten (float64, Form (k, 3)) und Tetraeder (int64, Form (t, 4)),
        positiv orientiert, jeder Knoten von mindestens einem Tetraeder benutzt.

    Raises:
        ValueError: bei leerer, falsch geformter oder nicht dichter Haut oder
            unbrauchbarer Elementgroesse.
        FTetWildFehlt: wenn pytetwild fehlt oder nicht laedt.
        RuntimeError: wenn fTetWild kein brauchbares Netz liefert.
    """
    kante = _pruefe_kante(elementgroesse_mm)
    knoten, flaechen = _pruefe_haut(haut_knoten, haut_flaechen)
    if len(knoten) > np.iinfo(np.int32).max:
        raise ValueError(f"Die Oberfläche hat zu viele Knoten für fTetWild ({len(knoten)}).")

    grund = ftetwild_benutzbar()
    if grund is not None:
        raise FTetWildFehlt(
            f"fTetWild ist nicht benutzbar ({grund}). Es vernetzt den Nachweis am fertigen Netz."
        )
    from pytetwild.pytetwild import tetrahedralize

    roh_knoten, roh_tetraeder = tetrahedralize(
        knoten,
        flaechen.astype(np.int32),
        edge_length_abs=kante,
        optimize=OPTIMIEREN,
        simplify=VEREINFACHEN,
        epsilon=HUELLE_RELATIV,
        quiet=True,
    )
    punkte = np.asarray(roh_knoten, dtype=np.float64)
    elemente = np.asarray(roh_tetraeder, dtype=np.int64)
    if elemente.ndim != 2 or elemente.shape[1] != 4 or len(elemente) == 0:
        raise RuntimeError(
            f"fTetWild hat keine Tetraeder erzeugt (Form {elemente.shape}). Umschließt die "
            "Oberfläche einen Körper?"
        )

    # Unbenutzte Knoten entfernen und fortlaufend nummerieren, ohne Schleife.
    benutzt, neu = np.unique(elemente, return_inverse=True)
    punkte = np.ascontiguousarray(punkte[benutzt])
    elemente = neu.reshape(elemente.shape).astype(np.int64)

    elemente = positiv_orientiert(punkte, elemente)
    a, b, c = (punkte[elemente[:, i]] - punkte[elemente[:, 0]] for i in (1, 2, 3))
    if np.any(np.einsum("ij,ij->i", a, np.cross(b, c)) <= 0.0):
        raise RuntimeError("fTetWild hat entartete Tetraeder ohne Volumen geliefert.")
    return punkte, np.ascontiguousarray(elemente)
