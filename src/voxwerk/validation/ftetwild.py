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
Randknoten höchstens 0,09 mm von der Haut.
"""

OPTIMIEREN = True
"""fTetWild verbessert die Elementguete nach dem Einfuegen (`optimize`).

Ohne diese Stufe entstehen die Splitter, die das Gmsh-Netz hatte; gemessen
ist nur mit ihr.
"""

VEREINFACHEN = True
"""fTetWild vereinfacht die Eingabehaut vorab innerhalb seiner Huelle (`simplify`).

Bis zum 17.12.2026 aus. Die Vergroeberung davor (`validation.netz_vergroebern`) lässt an
Bohrungen Nadeldreiecke stehen (U-Halter: bis 48 mm lang, 0,04 bis 0,2 mm breit). fTetWild
bleibt daran manchmal haengen: 1342 statt rund 500 s, danach Tetraeder fast ohne Volumen, an
denen der iterative Loeser scheiterte; mit 1,4-mm-Kante war es nach 47 min nicht fertig. Mit
Vereinfachung (61.116 auf 15.276 Dreiecke) sind die Nadeln weg. Gemessen am U-Halter
(docs/arbeitsstand.md, "Vernetzen im Nachweis"): 224 statt 765 s, Streuung der Auslastung
1,4 statt 7 %.
"""

AUSSEN_FAKTOR = 2.0
"""Wie viel groeber das Netz im leeren Raum um das Bauteil werden darf, als Vielfaches der Kante.

fTetWild vernetzt den ganzen Begrenzungsquader und wirft das Aeussere am Ende weg; am U-Halter
lagen nur 14 % der 3,1 Mio. Tetraeder im Bauteil. Mehr als 2 bringt kaum Zeit (4, 6 und 20 mm:
467, 477 und 404 s) und facettiert Rundungen groeber, weil fTetWild bis kurz vor Schluss mit der
größten Kante arbeitet.
"""

AUSSEN_RASTER = 2.5
"""Rasterweite des Groessenfeldes als Vielfaches der Kante (so gemessen)."""

AUSSEN_STEIGUNG = 1.0
"""Zunahme der erlaubten Kante je mm Abstand vom Bauteil (so gemessen)."""

GUETE_MINDEST = 0.1
"""Unter dieser Guete q = 12 (3V)^(2/3) / Summe l^2 gilt ein Tetraeder als entartet.

Gemessen am U-Halter: 23 brauchbare Netze ohne ein einziges unter 0,3; das eine, an dem der
Loeser scheiterte, hatte 247 unter 0,1.
"""

KRUEMEL_ANTEIL = 1e-3
"""Bis zu diesem Anteil am Volumen des größten Teils gilt ein loses Netzteil als Krümel.

Gemessen am Wandwinkel (01.01.2027): je Netz vier bis sieben Krümel, der größte 1e-4. [A] Die Grenze
liegt zehnmal darüber. Größere lose Teile bleiben im Netz und stehen im Hinweis.
"""

ABWEICHUNG_HUELLEN = 2.0
"""So viele Huellen darf die Eingabehaut höchstens neben dem fertigen Netz liegen.

fTetWild haelt nur das Netz an der Haut, nicht umgekehrt: Ein Span an einer scharfen Kante kann
ganz fehlen. Gemessen am U-Halter (Huelle 0,31 mm): gute Netze höchstens 0,29 mm, das eine mit
fehlendem Span 0,74 bis 1,05 mm.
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


def _groessenfeld(
    knoten: np.ndarray, flaechen: np.ndarray, kante: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Erlaubte Kantenlaenge im Begrenzungsquader: innen und an der Haut `kante`, aussen mehr.

    Ein regelmaessiges Raster, jeder Wuerfel in sechs Tetraeder geteilt (Kuhn). Groeber wird ein
    Rasterpunkt nur, wenn er **ausserhalb** liegt und weiter als eine Rasterdiagonale von der Haut
    weg ist; jedes Feldtetraeder, das das Bauteil beruehrt, traegt so an allen Ecken genau `kante`.

    Returns:
        Punkte (n, 3), Tetraeder (m, 4, int32) und Wert je Punkt; None, wenn nirgends groeber
        vernetzt werden darf (kompaktes oder kleines Bauteil).
    """
    import trimesh
    from scipy.spatial import cKDTree

    raster = AUSSEN_RASTER * kante
    unten, oben = knoten.min(axis=0), knoten.max(axis=0)
    # fTetWild vernetzt etwas mehr als den Begrenzungsquader; das Feld muss ihn ueberdecken.
    rand = 0.15 * float(np.linalg.norm(oben - unten))
    unten, oben = unten - rand, oben + rand
    anzahl = np.ceil((oben - unten) / raster).astype(int) + 1
    achsen = [unten[i] + raster * np.arange(anzahl[i]) for i in range(3)]
    z, y, x = np.meshgrid(achsen[2], achsen[1], achsen[0], indexing="ij")
    punkte = np.column_stack([x.ravel(), y.ravel(), z.ravel()])

    # Abstand zur dicht abgetasteten Haut; minus Abtastweite ist er nie zu gross.
    ecken, dreiecke = trimesh.remesh.subdivide_to_size(
        knoten, flaechen, max_edge=kante, max_iter=30
    )
    wolke = np.vstack([ecken, ecken[dreiecke].mean(axis=1)])
    abstand = cKDTree(wolke).query(punkte, workers=-1)[0] - kante
    frei = raster * math.sqrt(3.0)
    weit = np.flatnonzero(abstand > frei)
    haut = trimesh.Trimesh(knoten, flaechen, process=False)
    aussen = weit[~haut.contains(punkte[weit])] if len(weit) else weit
    if len(aussen) == 0:
        return None
    werte = np.full(len(punkte), kante)
    werte[aussen] = np.minimum(
        AUSSEN_FAKTOR * kante, kante + AUSSEN_STEIGUNG * (abstand[aussen] - frei)
    )

    k, j, i = np.meshgrid(*(np.arange(n - 1) for n in anzahl[::-1]), indexing="ij")
    ecke = (i + anzahl[0] * (j + anzahl[1] * k)).ravel()
    schritt = (1, int(anzahl[0]), int(anzahl[0] * anzahl[1]))
    tetraeder = np.vstack(
        [
            np.column_stack(
                [ecke, ecke + schritt[a], ecke + schritt[a] + schritt[b], ecke + sum(schritt)]
            )
            for a in range(3)
            for b in range(3)
            if a != b
        ]
    )
    return punkte, positiv_orientiert(punkte, tetraeder).astype(np.int32), werte


def netzmangel(
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    haut_knoten: np.ndarray,
    haut_flaechen: np.ndarray,
    elementgroesse_mm: float,
) -> str:
    """Was am fertigen Netz nicht stimmt; leer, wenn es brauchbar ist.

    Geprueft werden entartete Tetraeder (`GUETE_MINDEST`) und der groesste Abstand der Eingabehaut
    zum Rand des Netzes (`ABWEICHUNG_HUELLEN`), abgetastet mit der halben Kante. fTetWild selbst
    meldet beides nicht.
    """
    import trimesh
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray, vtk_to_numpy
    from vtkmodules.vtkCommonCore import vtkDoubleArray, vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPolyData
    from vtkmodules.vtkFiltersCore import vtkImplicitPolyDataDistance

    ecken = knoten[tetraeder]
    a, b, c = (ecken[:, i] - ecken[:, 0] for i in (1, 2, 3))
    volumen = np.abs(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6.0
    quadrate = sum(
        np.sum((ecken[:, i] - ecken[:, j]) ** 2, axis=1) for i in range(4) for j in range(i)
    )
    guete = 12.0 * (3.0 * volumen) ** (2.0 / 3.0) / quadrate
    entartet = int(np.count_nonzero(guete < GUETE_MINDEST))
    if entartet:
        return f"{entartet} entartete Tetraeder"

    seiten = tetraeder[:, [[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]]].reshape(-1, 3)
    _einzeln, stelle, anzahl = np.unique(
        np.sort(seiten, axis=1), axis=0, return_index=True, return_counts=True
    )
    rand = seiten[stelle[anzahl == 1]]
    proben, _dreiecke = trimesh.remesh.subdivide_to_size(
        haut_knoten, haut_flaechen, max_edge=elementgroesse_mm / 2.0, max_iter=30
    )
    punkte = vtkPoints()
    punkte.SetData(numpy_to_vtk(np.ascontiguousarray(knoten), deep=True))
    zellen = vtkCellArray()
    zellen.ImportLegacyFormat(
        numpy_to_vtkIdTypeArray(
            np.column_stack([np.full(len(rand), 3), rand]).astype(np.int64).ravel(), deep=True
        ),
    )
    oberflaeche = vtkPolyData()
    oberflaeche.SetPoints(punkte)
    oberflaeche.SetPolys(zellen)
    messung = vtkImplicitPolyDataDistance()
    messung.SetInput(oberflaeche)
    werte = vtkDoubleArray()
    messung.FunctionValue(numpy_to_vtk(np.ascontiguousarray(proben), deep=True), werte)
    abstand = float(np.abs(vtk_to_numpy(werte)).max())
    huelle = HUELLE_RELATIV * float(np.linalg.norm(np.ptp(haut_knoten, axis=0)))
    if abstand > ABWEICHUNG_HUELLEN * huelle:
        return f"es liegt an einer Stelle {abstand:.2f} mm neben der Oberfläche des Bauteils"
    return ""


def ohne_kruemel(
    knoten: np.ndarray, tetraeder: np.ndarray
) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Nimmt winzige lose Teile aus dem Netz; was nicht über ganze Flächen hält, ist lose.

    An einer Ecke oder Kante allein hängt ein Teil wie an einem Gelenk. Ohne Lager ist die
    Steifigkeitsmatrix dort singulär: Knicken brach ab, und die Verschiebung eines Krümels ist
    beliebig. Weg kommt nur, was höchstens `KRUEMEL_ANTEIL` vom Volumen des größten Teils hat.

    Returns:
        Knoten (lückenlos nummeriert), Tetraeder, Zahl der weggelassenen Krümel und Zahl der
        größeren losen Teile neben dem größten (sie bleiben im Netz).
    """
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    anzahl = len(tetraeder)
    seiten = np.sort(tetraeder[:, [[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]]], axis=2)
    _einzeln, flaeche = np.unique(seiten.reshape(-1, 3), axis=0, return_inverse=True)
    flaeche = anzahl + flaeche.ravel()
    graph = coo_matrix(
        (np.ones(len(flaeche)), (np.repeat(np.arange(anzahl), 4), flaeche)),
        shape=(int(flaeche.max()) + 1,) * 2,
    )
    teile, marke = connected_components(graph, directed=False)
    if teile == 1:
        return knoten, tetraeder, 0, 0
    marke = marke[:anzahl]
    a, b, c = (knoten[tetraeder[:, i]] - knoten[tetraeder[:, 0]] for i in (1, 2, 3))
    volumen = np.bincount(marke, np.abs(np.einsum("ij,ij->i", a, np.cross(b, c))), teile)
    kruemel = volumen <= KRUEMEL_ANTEIL * volumen.max()
    weg = int(np.count_nonzero(kruemel))
    if weg == teile:  # kein Teil hat Volumen; das beanstandet `netzmangel`
        return knoten, tetraeder, 0, 0
    benutzt, neu = np.unique(tetraeder[~kruemel[marke]], return_inverse=True)
    return knoten[benutzt], neu.reshape(-1, 4).astype(np.int64), weg, teile - weg - 1


def vernetze_tetraeder_ftetwild(
    haut_knoten: Any, haut_flaechen: Any, elementgroesse_mm: float
) -> tuple[np.ndarray, np.ndarray]:
    """Fuellt eine geschlossene Dreieckshaut mit linearen Tetraedern.

    Args:
        haut_knoten: Knoten der Haut in mm, Form (n, 3).
        haut_flaechen: Dreiecke als nullbasierte Knotennummern, Form (m, 3).
        elementgroesse_mm: Angestrebte Tetraederkante im Bauteil in mm. Der leere Raum darum wird
            groeber vernetzt, wo es geht (`_groessenfeld`).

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

    feld = _groessenfeld(knoten, flaechen, kante)
    if feld is None:
        groessen: dict[str, Any] = {"edge_length_abs": kante}
    else:
        # fTetWild beachtet das Feld nur unterhalb von `edge_length_abs`.
        groessen = {
            "edge_length_abs": AUSSEN_FAKTOR * kante,
            "bg_vertices": feld[0],
            "bg_tets": feld[1],
            "bg_values": feld[2],
        }
    roh_knoten, roh_tetraeder = tetrahedralize(
        knoten,
        flaechen.astype(np.int32),
        **groessen,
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
