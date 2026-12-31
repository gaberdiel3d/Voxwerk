# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Nachweisrechner auf Tetraedern, mit orthotropem Material.

Konzept, M3: "Kragbalken in CalculiX gegen das eigene FE." Seit der
Entscheidung zu OP-7 (03.10.2026) ist **scikit-fem auf Tetraedern** der
Normalweg des Nachweises; CalculiX bleibt die zusaetzliche, vollstaendig
unabhaengige Gegenprobe.

**Warum quadratische Tetraeder.** Gemessen in `docs/befunde.md` an einem
Kragbalken: Bei 351 Freiheitsgraden liegt P1 um 49,5 % unter der
Timoshenko-Loesung, P2 um 4,1 % -- und unser eigenes Hexaedermodell um
14,0 %. Lineare Tetraeder versteifen so stark, dass sie fuer einen Nachweis
unbrauchbar sind. Der Nachweis soll den Fehler der Optimierungs-
diskretisierung zeigen und muss dafuer selbst genauer sein als diese.

**Orthotropes Material.** scikit-fem bringt nur die isotrope Elastizitaet
mit. Hier wird die Bilinearform mit der vollen 6x6-Matrix aufgebaut, in
derselben Voigt-Reihenfolge wie im ganzen Projekt: (xx, yy, zz, yz, xz, xy)
mit technischer Schubverzerrung. Dadurch rechnen Optimierung und Nachweis mit
**derselben** Konstitutivmatrix -- das Konzept verlangt "eine Quelle fuer
Optimierung und Nachweis".
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:  # pragma: no cover -- nur fuer die Typpruefung
    # **Nicht zur Laufzeit.** scikit-fem wird erst in den Funktionen
    # geladen, damit die Engine ohne es lauffaehig bleibt; eine Einfuhr
    # hier oben haette das zunichtegemacht.
    from skfem import Basis, FacetBasis

from voxwerk.fem.lasten import Vektor3, lastsummen, summe_der_loesungen
from voxwerk.fem.loeser import STANDARD_TOLERANZ

# Voigt-Reihenfolge des Projekts. Die Eintraege 3 bis 5 sind Schubanteile und
# gehen mit dem Faktor zwei ein (technische Schubverzerrung).
_VOIGT = ((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))
_SCHUB_AB = 3


@dataclass(frozen=True)
class TetErgebnis:
    """Was eine Nachweisrechnung liefert.

    `loeser` ist das Verfahren, mit dem **tatsaechlich** gerechnet wurde
    ("pardiso", "iterativ" oder "superlu") -- bei `automatisch` also das
    gewaehlte, nicht die Anfrage. `iterationen` und `residuum` (das echte
    ||K u - f|| / ||f|| auf den freien Freiheitsgraden) gibt es nur beim
    iterativen Loeser; bei den direkten sind sie `None`.
    """

    verschiebung: np.ndarray
    nachgiebigkeit: float
    ndof: int
    anzahl_tetraeder: int
    loeser: str
    iterationen: int | None
    residuum: float | None
    reaktion: np.ndarray | None = None
    """K u - f an den Punkten `reaktionspunkte` (Form (m, 3), in xyz, N), wenn angefragt: die
    Kraft der Lager auf das Bauteil (Bolzenkontakt, `fem/kontakt.py`)."""
    anliegend: np.ndarray | None = None
    """Nur beim Bolzenkontakt: welche Punkte der Bolzenwand am Ende anliegen."""


LOESER = ("automatisch", "pardiso", "iterativ", "superlu")
"""Die Verfahren von `loese_tetraeder`.

`automatisch` nimmt PARDISO, wenn `pypardiso` installiert ist, **sonst den
iterativen Loeser**, nicht mehr SuperLU: SuperLU sprengte am Bauteil aus
`examples` bei 1 mm Voxelkante (2-mm-Nachweisnetz) die 24 GB des Rechners
("Out of memory during gssv", docs/arbeitsstand.md, 07.11.2026). SuperLU
bleibt als `superlu` waehlbar.
"""

ITERATIV_TOLERANZ = STANDARD_TOLERANZ
"""Abbruch des CG im iterativen Loeser: ||r|| <= Toleranz * ||f||.

**Dieselbe Toleranz wie jede Nachweisrechnung des Projekts**
(`fem.loeser.STANDARD_TOLERANZ` = 1e-8; "Der Nachweis bleibt bei
STANDARD_TOLERANZ"), kein eigener Wert. Gemessen am Bauteil aus `examples`
(`spikes/tet_amg_nachweis.py`, 07.11.2026, `ergebnis.stl` des 1-mm-Laufs auf
4-mm-Nachweisnetz, 48.084 Tetraeder, 235.113 freie Freiheitsgrade) gegen
SuperLU auf derselben Matrix:

| Toleranz | CG-Schritte | Zeit | c relativ | Auslastung relativ | u max relativ |
|---|---|---|---|---|---|
| 1e-6  | 106 | 21,8 s | 3,0e-12 | 4,2e-9  | 6,6e-8  |
| 1e-8  | 136 | 28,3 s | 3,0e-12 | 2,4e-11 | 5,9e-10 |
| 1e-10 | 161 | 33,1 s | 3,0e-12 | 3,9e-12 | 6,4e-12 |

Gefordert war "Nachgiebigkeit und Auslastung auf etwa 1e-6 relativ gleich";
das hielte schon 1e-6. 1e-8 lässt dazu zwei bis vier Stellen Abstand, auch
fuer schlechter konditionierte Bauteile, und kostet ein Viertel mehr
Schritte als 1e-6. SuperLU brauchte auf derselben Matrix 227 s und 7,9 GB
Arbeitssatz, der AMG-Weg (Aufbau 4,1 s plus Lösung) 1,6 GB.

Am echten Fall (2-mm-Netz des 1-mm-Laufs, 183.897 Tetraeder, 827.361 freie
Freiheitsgrade; SuperLU scheitert dort am Speicher) gegen 1e-10 als Bezug:
1e-6 100 Schritte / 85 s, 1e-8 122 / 102 s, 1e-10 147 / 130 s; c relativ
8e-14, Auslastung 1,3e-10, u 2,4e-10 bei 1e-8. Die Speicherspitze des
Prozesses (9,7 GB) lag dabei im Zusammenbau der Matrix durch scikit-fem
(Arbeitssatz 9,0 GB), nicht im Loeser (Arbeitssatz des Prozesses waehrend
des AMG-Aufbaus 4,9 GB, waehrend des CG 2,5 GB).
"""

ITERATIV_MAXIT = 2000
"""Hoechstzahl der CG-Schritte im iterativen Loeser.

Muster wie `fem.loeser.DECKEL_FAKTOR`: gut das Dreifache des Gemessenen.
Gemessen bei `ITERATIV_TOLERANZ` (`spikes/tet_amg_nachweis.py`, 07.11.2026,
Bauteil aus `examples`): 136 Schritte am 4-mm-Netz (235.113 freie
Freiheitsgrade), 122 am 2-mm-Netz des 1-mm-Laufs (827.361; etwa 0,83 s je
Schritt). **Bis zum 26.11.2026 stand hier 500**, mit der Annahme, das reiche
auch fuer zierlichere Bauteile [A]. Der Fontblock widerlegt sie: 676 Schritte
(140.671 Tetraeder, 680.997 Unbekannte, 104 s mit `ParallelerAmgLoeser`), das
Residuum faellt stetig um eine Größenordnung je rund 100 Schritte; nach 500
stand es bei 5e-7 ueber der Abnahmegrenze, und der Nachweis fiel aus. 2000
(= `STANDARD_MAXIT`) ist gut das Dreifache davon. Ein Fehlschlag kostet mit dem
parallelen Loeser (0,15 bis 0,26 s je Schritt gemessen) höchstens rund 5 bis
9 Minuten. Konvergiert CG, kostet die höhere Grenze nichts.
"""


def quadernetz(
    abmessungen_mm: Vektor3, teilung: int | Sequence[int]
) -> tuple[np.ndarray, np.ndarray]:
    """Ein Tetraedernetz fuer einen achsparallelen Quader ab dem Ursprung.

    Gebraucht fuer Pruefrechnungen mit bekanntem Ergebnis -- fuer echte
    Bauteile kommt das Netz von fTetWild (`validation.ftetwild`).

    Args:
        abmessungen_mm: Kantenlaengen (x, y, z).
        teilung: Elemente je Richtung, als eine Zahl oder als Dreiergruppe.
    """
    from skfem import MeshTet

    masse = np.asarray(abmessungen_mm, dtype=np.float64)
    if masse.shape != (3,) or np.any(masse <= 0.0):
        raise ValueError(f"Die Abmessungen müssen drei positive Zahlen sein: {abmessungen_mm}")
    zahlen = (teilung, teilung, teilung) if np.isscalar(teilung) else tuple(teilung)
    if len(zahlen) != 3 or any(int(n) < 1 for n in zahlen):
        raise ValueError(f"Die Teilung muss je Richtung mindestens 1 sein: {teilung}")
    achsen = [np.linspace(0.0, masse[i], int(zahlen[i]) + 1) for i in range(3)]
    netz = MeshTet.init_tensor(*achsen)
    return np.ascontiguousarray(netz.p.T), np.ascontiguousarray(netz.t.T)


ZUSAMMENBAU_FAEDEN = 6
"""Faeden fuer den Zusammenbau der Steifigkeit (`BilinearForm.nthreads`).

scikit-fem verteilt die Paare (i, j) der Elementmatrix auf die Faeden; jeder
Eintrag wird genau wie ohne Faeden berechnet, **das Ergebnis ist bitgleich**
(Test `TestSchnellerZusammenbau`). Gemessen am Bauteil aus `examples`
(`spikes/nachweis_zerlegung.py`, 03.11.2026, 3-mm-Netz mit 87.534 Tetraedern,
Ryzen 5 3600 mit 6 Kernen): 145 s ohne gegen 98 s mit 6 Faeden bei 11
Punkten je Tetraeder, 55 s gegen 40 s bei 4 Punkten; Speicherspitze gleich.
Mehr als etwa 1,5fach geht nicht, weil der Kern aus vielen kleinen
NumPy-Schritten besteht, zwischen denen die Faeden um die GIL anstehen.
"""


def exakter_quadraturgrad(ordnung: int) -> int:
    """Der kleinste Quadraturgrad, der die Steifigkeit exakt integriert.

    Auf geraden Tetraedern (fTetWild liefert nur solche) sind die Gradienten
    der Ansatzfunktionen Polynome vom Grad `ordnung - 1`; bei konstanter
    Konstitutivmatrix hat der Integrand also Grad `2 * (ordnung - 1)`. Fuer
    P2 genuegen deshalb 4 Punkte statt der 11, die scikit-fem mit seinem
    Standard `2 * ordnung` nimmt; fuer P1 ein Punkt (Grad 1).

    Gemessen am Bauteil aus `examples` auf demselben 3-mm-Netz
    (`spikes/nachweis_zerlegung.py`, 03.11.2026): Matrix relativ 8e-16
    verschieden, Nachgiebigkeit und Auslastung relativ unter 1e-13, Ort des
    Maximums gleich; Zusammenbau 145 s auf 55 s, Spannungen 1,7 s auf 0,8 s.

    Raises:
        ValueError: bei einer anderen Ordnung als 1 oder 2.
    """
    if ordnung not in (1, 2):
        raise ValueError(f"Die Ordnung muss 1 oder 2 sein, angegeben ist {ordnung}.")
    return max(1, 2 * (ordnung - 1))


def baue_basis(
    knoten: np.ndarray,
    tetraeder: np.ndarray,
    ordnung: int = 2,
    *,
    quadraturgrad: int | None = None,
    leicht: bool = False,
) -> Basis:
    """Baut die Ansatzfunktionen fuer ein Tetraedernetz.

    `leicht`: Die Basis trägt Netz, Nummerierung (`N`, `doflocs`, `get_dofs`) und Punktregel,
    rechnet die Werte der Ansatzfunktionen aber nur für das erste Tetraeder aus. Was sie für alle
    braucht (Steifigkeit, Volumenlasten), baut sich die Werte blockweise (`basisbloecke`).
    `element_dofs`, `nelems`, `interpolate` und `basis` gelten dann **nur für dieses eine
    Tetraeder**. Grund (12.12.2026): Am Original des U-Halters (1,43 Mio. Tetraeder, P2) belegte
    die volle Basis 6,3 GB und lag neben Matrix und Mehrgitter.

    Args:
        knoten: Knotenkoordinaten in mm, Form (n, 3).
        tetraeder: Elementverweise, Form (m, 4), nullbasiert.
        ordnung: 1 oder 2. Fuer den Nachweis ist 2 der Normalfall; 1 ist nur
            zum Vergleich da und laut Messung unbrauchbar genau.
        quadraturgrad: Grad der Punktregel je Tetraeder. `None` laesst den
            Standard von scikit-fem (`2 * ordnung`); der Nachweis am Netz gibt
            `exakter_quadraturgrad(ordnung)` an.

    Raises:
        ValueError: bei falscher Form, Ordnung oder unbrauchbarem Quadraturgrad.
    """
    from skfem import Basis, ElementTetP1, ElementTetP2, ElementVector, MeshTet

    punkte = np.asarray(knoten, dtype=np.float64)
    elemente = np.asarray(tetraeder, dtype=np.int64)
    if punkte.ndim != 2 or punkte.shape[1] != 3:
        raise ValueError(f"Die Knoten müssen die Form (n, 3) haben, angegeben ist {punkte.shape}.")
    if elemente.ndim != 2 or elemente.shape[1] != 4:
        raise ValueError(
            f"Die Tetraeder müssen die Form (m, 4) haben, angegeben ist {elemente.shape}."
        )
    if ordnung not in (1, 2):
        raise ValueError(f"Die Ordnung muss 1 oder 2 sein, angegeben ist {ordnung}.")
    if quadraturgrad is not None and (
        not isinstance(quadraturgrad, int) or isinstance(quadraturgrad, bool) or quadraturgrad < 1
    ):
        raise ValueError(
            f"Der Quadraturgrad muss eine ganze Zahl ab 1 sein, angegeben ist {quadraturgrad}."
        )

    netz = MeshTet(punkte.T, elemente.T)
    element = ElementTetP1() if ordnung == 1 else ElementTetP2()
    if leicht:
        return Basis(netz, ElementVector(element), intorder=quadraturgrad, elements=np.array([0]))
    return Basis(netz, ElementVector(element), intorder=quadraturgrad)


def basisbloecke(basis: Basis, block: int) -> Iterator[tuple[np.ndarray, Basis]]:
    """Je Block von höchstens `block` Tetraedern (Nummern, Basis nur dieser Tetraeder).

    Dieselbe Punktregel wie `basis`; je Tetraeder sind Werte, Gradienten und Gewichte bitgleich
    zur vollen Basis (scikit-fem rechnet sie je Element). Geht auch mit einer leichten Basis.
    """
    from skfem import Basis as SkfemBasis

    anzahl = int(basis.mesh.t.shape[1])
    for anfang in range(0, anzahl, block):
        teil = np.arange(anfang, min(anfang + block, anzahl))
        yield (
            teil,
            SkfemBasis(
                basis.mesh,
                basis.elem,
                quadrature=basis.quadrature,
                elements=teil,
                disable_doflocs=True,
            ),
        )


def tetraedervolumen(knoten: np.ndarray, tetraeder: np.ndarray) -> np.ndarray:
    """Volumen je Tetraeder, als Betrag des Spatprodukts geteilt durch sechs.

    Bis zum 01.11.2026 stand die Formel im Gmsh-Adapter; der Nachweis vernetzt
    seitdem mit fTetWild und bindet `validation.gmsh` nicht mehr ein.
    """
    p = np.asarray(knoten, dtype=np.float64)
    t = np.asarray(tetraeder, dtype=np.int64)
    a = p[t[:, 1]] - p[t[:, 0]]
    b = p[t[:, 2]] - p[t[:, 0]]
    c = p[t[:, 3]] - p[t[:, 0]]
    return np.abs(np.einsum("ij,ij->i", a, np.cross(b, c))) / 6.0


def doflagen(basis: Basis) -> np.ndarray:
    """Der Ort jedes Freiheitsgrads, Form (N, 3)."""
    return np.ascontiguousarray(basis.doflocs.T)


def dof_richtungen(basis: Basis) -> np.ndarray:
    """Die Richtung jedes Freiheitsgrads: 0 = x, 1 = y, 2 = z.

    `ElementVector` legt die Freiheitsgrade je Punkt hintereinander, also
    x, y, z, x, y, z und so fort.
    """
    return np.arange(basis.N) % 3


def tet_starrkoerpermoden(basis: Basis) -> np.ndarray:
    """Die sechs Starrkoerperbewegungen ueber alle Freiheitsgrade, Form (N, 6).

    **Dieselbe Formel wie auf dem Voxelgitter** (`fem.loeser.starrkoerpermoden`,
    Freiheitsgrad = 3 * Punkt + Richtung). Sie passt hier, weil `ElementVector`
    die Freiheitsgrade je Punkt als x, y, z hintereinander legt
    (`dof_richtungen`); bei P2 sind die Punkte Ecken und Kantenmitten. Das
    wird nicht vorausgesetzt, sondern an den Orten geprueft: Die drei
    Freiheitsgrade eines Punkts muessen am selben Ort sitzen. Ob die Moden
    wirklich im Nullraum liegen (K B = 0 ohne Lager), prueft
    `tests/test_pardiso_nachweis.py`.

    Raises:
        ValueError: wenn die Freiheitsgrade nicht je Punkt als x, y, z liegen.
    """
    from voxwerk.fem.loeser import starrkoerpermoden

    orte = doflagen(basis)
    if orte.shape[0] % 3 or not (
        np.array_equal(orte[0::3], orte[1::3]) and np.array_equal(orte[0::3], orte[2::3])
    ):
        raise ValueError(
            "Die Freiheitsgrade der Basis liegen nicht je Punkt als x, y, z hintereinander; "
            "die Starrkörpermoden für den iterativen Löser lassen sich so nicht bilden."
        )
    return starrkoerpermoden(orte[0::3])


def freiheitsgrade_in(
    basis: Basis, maske: np.ndarray, richtungen: Sequence[int] = (0, 1, 2)
) -> np.ndarray:
    """Die Freiheitsgrade an den markierten Orten in den genannten Richtungen.

    Args:
        basis: Die Ansatzfunktionen.
        maske: Boolesches Feld ueber alle Freiheitsgrade -- meist aus einem
            Vergleich auf `doflagen(basis)` gebildet.
        richtungen: Welche Richtungen gemeint sind.
    """
    auswahl = np.asarray(maske, dtype=bool)
    if auswahl.shape != (basis.N,):
        raise ValueError(
            f"Die Maske muss die Form ({basis.N},) haben, angegeben ist {auswahl.shape}."
        )
    richtung = dof_richtungen(basis)
    passend = np.isin(richtung, np.asarray(richtungen, dtype=np.int64))
    return np.flatnonzero(auswahl & passend)


def flaechenlast(
    basis: Basis,
    trifft: Callable[[np.ndarray], np.ndarray],
    spannung_mpa: Vektor3,
) -> np.ndarray:
    """Knotenkraefte aus einer gleichmaessigen Flaechenlast.

    **Warum nicht einfach gleich grosse Knotenkraefte.** Bei quadratischen
    Tetraedern ist die Last nicht gleichmaessig auf die Knoten einer Flaeche
    zu verteilen: Eck- und Seitenmittenknoten tragen verschiedene Anteile,
    und bei P2 sind die Anteile der Eckknoten sogar negativ. Gleich grosse
    Kraefte ergeben deshalb keinen gleichfoermigen Spannungszustand. Die
    Messung dazu steht in `tests/test_lasteinleitung_netz.py`; am groben Netz
    fehlen 14 Prozent am Modul. Richtig ist das Integral der Last ueber die
    Flaeche, und genau das rechnet diese Funktion.

    **Fuer den Nachweis am Bauteil ist `flaechenlast_aus_auswahl` zustaendig.**
    Diese Funktion hier bleibt fuer Pruefrechnungen mit bekannter Spannung.

    Args:
        basis: Die Ansatzfunktionen aus `baue_basis`.
        trifft: Eine Funktion, die zu den Mittelpunkten der Randflaechen
            (Form (3, n)) sagt, welche belastet sind.
        spannung_mpa: Der Spannungsvektor (t_x, t_y, t_z) in MPa.

    Returns:
        Der Kraftvektor ueber alle Freiheitsgrade, in Newton.
    """
    from skfem import FacetBasis, LinearForm

    t = np.asarray(spannung_mpa, dtype=np.float64)
    if t.shape != (3,):
        raise ValueError(f"Die Spannung muss drei Werte haben, angegeben ist {t.shape}.")
    facetten = basis.mesh.facets_satisfying(trifft, boundaries_only=True)
    if facetten.size == 0:
        raise ValueError(
            "Die Lastfläche trifft keine einzige Randfläche. Prüfe die Auswahl -- eine "
            "Last, die nirgends angreift, wird nicht stillschweigend übergangen."
        )
    rand = FacetBasis(basis.mesh, basis.elem, facets=facetten)

    @LinearForm
    def last(v, _w):
        return t[0] * v[0] + t[1] * v[1] + t[2] * v[2]

    return last.assemble(rand)


try:
    from numba import njit, prange

    _NUMBA_DA = True
except ImportError:  # pragma: no cover - hängt von der Umgebung ab
    _NUMBA_DA = False

if _NUMBA_DA:

    @njit(parallel=True, cache=True)
    def _elementmatrizen_kern(punkte, tets, gref, gewichte, c, aus):  # pragma: no cover - Numba
        """K_e = Summe_q w_q |det A| B^T C B je Tetraeder, parallel über die Tetraeder.

        Wie scikit-fem (`MappingAffine`, `ElementVector`): A[:, j] = p_(j+1) - p_0, der Gradient
        im Raum ist invA^T mal dem Referenzgradienten, lokal ist Freiheitsgrad 3 s + Richtung.
        """
        nb = tets.shape[0]
        nq, ns, _ = gref.shape
        n = 3 * ns
        for e in prange(nb):
            a = np.empty((3, 3))
            for i in range(3):
                for j in range(3):
                    a[i, j] = punkte[tets[e, j + 1], i] - punkte[tets[e, 0], i]
            det = (
                a[0, 0] * (a[1, 1] * a[2, 2] - a[1, 2] * a[2, 1])
                - a[0, 1] * (a[1, 0] * a[2, 2] - a[1, 2] * a[2, 0])
                + a[0, 2] * (a[1, 0] * a[2, 1] - a[1, 1] * a[2, 0])
            )
            inv = np.empty((3, 3))
            inv[0, 0] = (a[1, 1] * a[2, 2] - a[1, 2] * a[2, 1]) / det
            inv[1, 0] = (a[1, 2] * a[2, 0] - a[1, 0] * a[2, 2]) / det
            inv[2, 0] = (a[1, 0] * a[2, 1] - a[1, 1] * a[2, 0]) / det
            inv[0, 1] = (a[0, 2] * a[2, 1] - a[0, 1] * a[2, 2]) / det
            inv[1, 1] = (a[0, 0] * a[2, 2] - a[0, 2] * a[2, 0]) / det
            inv[2, 1] = (a[0, 1] * a[2, 0] - a[0, 0] * a[2, 1]) / det
            inv[0, 2] = (a[0, 1] * a[1, 2] - a[0, 2] * a[1, 1]) / det
            inv[1, 2] = (a[0, 2] * a[1, 0] - a[0, 0] * a[1, 2]) / det
            inv[2, 2] = (a[0, 0] * a[1, 1] - a[0, 1] * a[1, 0]) / det
            betrag = abs(det)
            k = aus[e]
            for i in range(n):
                for j in range(n):
                    k[i, j] = 0.0
            bm = np.zeros((6, n))
            cb = np.empty((6, n))
            for q in range(nq):
                for s in range(ns):
                    gx = (
                        gref[q, s, 0] * inv[0, 0]
                        + gref[q, s, 1] * inv[1, 0]
                        + gref[q, s, 2] * inv[2, 0]
                    )
                    gy = (
                        gref[q, s, 0] * inv[0, 1]
                        + gref[q, s, 1] * inv[1, 1]
                        + gref[q, s, 2] * inv[2, 1]
                    )
                    gz = (
                        gref[q, s, 0] * inv[0, 2]
                        + gref[q, s, 1] * inv[1, 2]
                        + gref[q, s, 2] * inv[2, 2]
                    )
                    # Voigt (xx, yy, zz, yz, xz, xy), Schub als Ingenieurs-Scherung
                    x, y, z = 3 * s, 3 * s + 1, 3 * s + 2
                    bm[0, x] = gx
                    bm[4, x] = gz
                    bm[5, x] = gy
                    bm[1, y] = gy
                    bm[3, y] = gz
                    bm[5, y] = gx
                    bm[2, z] = gz
                    bm[3, z] = gy
                    bm[4, z] = gx
                for m in range(6):
                    for j in range(n):
                        summe = 0.0
                        for r in range(6):
                            summe += c[m, r] * bm[r, j]
                        cb[m, j] = summe
                w = gewichte[q] * betrag
                for i in range(n):
                    for j in range(n):
                        summe = 0.0
                        for m in range(6):
                            summe += bm[m, i] * cb[m, j]
                        k[i, j] += w * summe

    @njit(cache=True)
    def _punkt_elemente(pe, npunkte):  # pragma: no cover - Numba
        """Je Punkt die Tetraeder, die ihn haben (aufsteigend), und seine lokale Stelle darin."""
        nel, m = pe.shape
        anfang = np.zeros(npunkte + 1, dtype=np.int64)
        for e in range(nel):
            for s in range(m):
                anfang[pe[e, s] + 1] += 1
        for p in range(npunkte):
            anfang[p + 1] += anfang[p]
        stand = anfang[:-1].copy()
        elemente = np.empty(nel * m, dtype=np.int64)
        lokal = np.empty(nel * m, dtype=np.int64)
        for e in range(nel):
            for s in range(m):
                p = pe[e, s]
                elemente[stand[p]] = e
                lokal[stand[p]] = s
                stand[p] += 1
        return anfang, elemente, lokal

    @njit(parallel=True, cache=True)
    def _nachbarn_je_punkt(
        pe, anfang, elemente, npunkte, grad, schluessel, nachbaranfang
    ):  # pragma: no cover - Numba
        """Je Punkt die Nachbarpunkte sortiert und eindeutig: zuerst ihre Zahl (`schluessel` leer),
        dann die Schlüssel p * npunkte + q an ihren Stellen."""
        m = pe.shape[1]
        zaehlen = schluessel.size == 0
        for p in prange(npunkte):
            von, bis = anfang[p], anfang[p + 1]
            q = np.empty((bis - von) * m, dtype=np.int64)
            k = 0
            for t in range(von, bis):
                e = elemente[t]
                for s in range(m):
                    q[k] = pe[e, s]
                    k += 1
            q.sort()
            zahl = 0
            for i in range(k):
                if i == 0 or q[i] != q[i - 1]:
                    if not zaehlen:
                        schluessel[nachbaranfang[p] + zahl] = p * npunkte + q[i]
                    zahl += 1
            if zaehlen:
                grad[p] = zahl

    @njit(parallel=True, cache=True)
    def _spalten_fuellen(
        spalten, schluessel, nachbaranfang, grad, npunkte
    ):  # pragma: no cover - Numba
        """Zeile 3p + a: die Spalten 3q + b aller Nachbarn q (wie `_Muster.__init__`)."""
        for p in prange(npunkte):
            g = grad[p]
            basis = 9 * nachbaranfang[p]
            for a in range(3):
                start = basis + 3 * a * g
                for k in range(g):
                    q = schluessel[nachbaranfang[p] + k] - p * npunkte
                    for b in range(3):
                        spalten[start + 3 * k + b] = 3 * q + b

    @njit(parallel=True, cache=True)
    def _addiere_parallel(
        werte,
        freiheitsgrade,
        matrizen,
        schluessel,
        nachbaranfang,
        grad,
        npunkte,
        punkte,
        anfang,
        elemente,
        lokal,
    ):  # pragma: no cover - Numba
        """Addiert die Elementmatrizen ins Muster, je Punkt (seine drei Zeilen) ein Faden.

        Die Stelle im Muster kommt aus einer binären Suche des Schlüssels p * npunkte + q unter
        den Nachbarn von p. Die Tetraeder eines Punkts kommen aufsteigend; jeder Eintrag bekommt
        seine Beiträge also in derselben Reihenfolge wie bei `np.add.at` über `stellen`
        (Element, Zeile, Spalte): bitgleich, ohne dass zwei Fäden dieselbe Stelle schreiben."""
        n = freiheitsgrade.shape[1]
        for u in prange(punkte.size):
            p = punkte[u]
            beginn = nachbaranfang[p]
            for t in range(anfang[p], anfang[p + 1]):
                e = elemente[t]
                s = lokal[t]
                for a in range(3):
                    i = 3 * s + a
                    zeile = freiheitsgrade[e, i]
                    aa = zeile - 3 * p
                    for j in range(n):
                        spalte = freiheitsgrade[e, j]
                        q = spalte // 3
                        b = spalte - 3 * q
                        gesucht = p * npunkte + q
                        lo = beginn
                        hi = beginn + grad[p]
                        while lo < hi:
                            mitte = (lo + hi) // 2
                            if schluessel[mitte] < gesucht:
                                lo = mitte + 1
                            else:
                                hi = mitte
                        stelle = 9 * beginn + 3 * aa * grad[p] + 3 * (lo - beginn) + b
                        werte[stelle] += matrizen[e, i, j]


MUSTER_BLOCK = 200_000
"""Tetraeder je Block beim Aufbau des Nichtnullmusters (`_steifigkeitsmuster`)."""

ECKSPANNUNG_BLOCK = 100_000
"""Tetraeder je Block in `eckspannungen`; begrenzt den Arbeitsspeicher der zweiten Basis."""

ZUSAMMENBAU_BLOCK = 20000
"""Tetraeder je Block im schnellen Zusammenbau (`steifigkeitsmatrix`).

Je Block entstehen die Dehnungsmatrizen `B` (Tetraeder x Punkte x 6 x Ansatzfunktionen) und die
Elementmatrizen; der Block begrenzt den Arbeitsspeicher, nicht das Ergebnis. 20.000 Tetraeder mit P2
und 4 Punkten sind rund 140 MB `B` und 145 MB Elementmatrizen [A, nicht gegen andere Größen
gemessen].
"""


def _drehe_elementmatrizen(
    matrizen: np.ndarray, freiheitsgrade: np.ndarray, stelle: np.ndarray, vektoren: np.ndarray
) -> None:
    """R^T K_e R an Ort und Stelle für die Elemente mit gedrehten Punkten.

    R ist blockdiagonal: je Punkt des Elements sein 3x3-System aus `vektoren` (über `stelle`,
    -1 = ungedreht, dann die Einheit). Die Freiheitsgrade eines Punkts liegen zu dritt
    nebeneinander (3p, 3p+1, 3p+2), wie `_Muster.addiere` es voraussetzt.
    """
    nb, n = freiheitsgrade.shape
    m = n // 3
    je_punkt = stelle[freiheitsgrade[:, 0::3] // 3]  # (nb, m)
    betroffen = np.flatnonzero((je_punkt >= 0).any(axis=1))
    if not betroffen.size:
        return
    r = np.broadcast_to(np.eye(3), (betroffen.size, m, 3, 3)).copy()
    wo = je_punkt[betroffen]
    gedreht = wo >= 0
    r[gedreht] = vektoren[wo[gedreht]]
    k = matrizen[betroffen].reshape(betroffen.size, m, 3, m, 3)
    matrizen[betroffen] = np.einsum("bpca,bpcqd,bqde->bpaqe", r, k, r, optimize=True).reshape(
        betroffen.size, n, n
    )


def steifigkeitsmatrix(
    basis: Basis,
    c_matrix: np.ndarray,
    drehung: tuple[np.ndarray, np.ndarray] | None = None,
) -> Any:
    """Baut die Steifigkeitsmatrix fuer die angegebene Konstitutivmatrix.

    `drehung` (Punkte, Systeme (m, 3, 3)): die Matrix im gedrehten System T^T K T mit
    u_p = V_p u'_p an diesen Punkten (`drehung_der_sperren`). **Im Zusammenbau** statt danach
    (16.12.2026): `T^T K T` waren zwei Produkte über die ganze Matrix und eine Umwandlung; am
    Original des U-Halters (5,9 Mio. Freiheitsgrade) rund 25 s je Kontaktmenge. Gedreht werden nur
    die Elemente an diesen Punkten; gleich bis auf Rundung (Test: relativ unter 1e-12).

    Die Energie ist das Integral von eps(u)^T C eps(v) ueber das Bauteil, mit eps in der
    Voigt-Reihenfolge des Projekts. Je Tetraeder gilt `K_e = Summe_q w_q |J| B^T C B` (`B` die
    Dehnungsmatrix an einem Quadraturpunkt, `w_q |J|` das Gewicht aus `basis.dx`). Das wird
    blockweise mit Matrixprodukten gerechnet statt mit 900 Auswertungen der Bilinearform von
    scikit-fem: **gemessen am 15.11.2026** (141.120 Tetraeder, P2, 4 Punkte, 595.593
    Freiheitsgrade) brauchte `form.assemble` 58 s, davon 54 s für die Elementmatrizen.

    **Ins Muster, nicht als Summe von Teilmatrizen (12.12.2026).** Das Nichtnullmuster folgt aus
    den Punkten, die ein Tetraeder teilen (je Punktpaar ein 3x3-Block, `_steifigkeitsmuster`);
    die Elementmatrizen jedes Blocks werden an ihre Stellen addiert. Vorher entstand die Matrix
    als fortlaufende Summe `ganz + block`; dabei lag sie zweimal im Speicher (Original des
    U-Halters: Spitze 18,9 GB bei 5,7 GB Matrix). Die Werte der Ansatzfunktionen kommen
    blockweise (`basisbloecke`), damit auch eine leichte Basis (`baue_basis(leicht=True)`) geht.

    **Dieselbe Matrix, nicht dieselben Bits:** Die Summationsreihenfolge ist eine andere, der
    Unterschied zu `steifigkeitsmatrix_skfem` liegt bei Rundungsfehlern (Tests: relativ unter
    1e-12).

    Raises:
        ValueError: wenn `c_matrix` nicht 6x6 ist.
    """
    import scipy.sparse as sp

    c = np.asarray(c_matrix, dtype=np.float64)
    if c.shape != (6, 6):
        raise ValueError(f"Die Konstitutivmatrix muss 6x6 sein, angegeben ist {c.shape}.")
    n = int(basis.Nbfun)
    punkte_je_element = n // 3
    npunkte = int(basis.N) // 3
    stelle = None
    if drehung is not None:
        gedrehte = np.asarray(drehung[0], dtype=np.int64)
        vektoren = np.asarray(drehung[1], dtype=np.float64)
        if vektoren.shape != (gedrehte.size, 3, 3) or np.any(
            (gedrehte < 0) | (gedrehte >= npunkte)
        ):
            raise ValueError(
                f"Die Drehung braucht je Punkt ein 3x3-System: {gedrehte.size} Punkte, "
                f"Systeme der Form {vektoren.shape}."
            )
        stelle = np.full(npunkte, -1, dtype=np.int64)
        stelle[gedrehte] = np.arange(gedrehte.size)
    muster = _steifigkeitsmuster(basis, npunkte)
    werte = np.zeros(muster.anzahl, dtype=np.float64)
    if _NUMBA_DA:
        # Elementmatrizen im parallelen Kern direkt aus den Knoten (15.12.2026): ohne die
        # Blockbasis von scikit-fem und ohne einfädiges matmul. Gemessen am U-Halter 1,2 mm
        # (442.550 Tetraeder, P2): siehe `docs/arbeitsstand.md`, "Matrix am Netz".
        punkte_xyz = np.ascontiguousarray(basis.mesh.p.T, dtype=np.float64)
        alle_tets = np.asarray(basis.mesh.t.T, dtype=np.int64)
        alle_dofs = np.asarray(basis.dofs.element_dofs)
        gref = _referenzgradienten(basis)
        gewichte = np.ascontiguousarray(basis.quadrature[1], dtype=np.float64)
        anzahl = alle_tets.shape[0]
        for anfang in range(0, anzahl, ZUSAMMENBAU_BLOCK):
            ende = min(anfang + ZUSAMMENBAU_BLOCK, anzahl)
            matrizen = np.empty((ende - anfang, n, n), dtype=np.float64)
            _elementmatrizen_kern(
                punkte_xyz,
                np.ascontiguousarray(alle_tets[anfang:ende]),
                gref,
                gewichte,
                c,
                matrizen,
            )
            if stelle is not None:
                _drehe_elementmatrizen(matrizen, alle_dofs[:, anfang:ende].T, stelle, vektoren)
            muster.addiere(werte, alle_dofs[:, anfang:ende].T, punkte_je_element, matrizen)
            del matrizen
        ganz = sp.csr_matrix(
            (werte, muster.spalten, muster.zeilenanfang), shape=(basis.N, basis.N), copy=False
        )
        ganz.eliminate_zeros()
        return ganz
    for _teil, block in basisbloecke(basis, ZUSAMMENBAU_BLOCK):
        nb = int(block.nelems)
        punkte = [block.basis[i][0].grad for i in range(n)]  # je (3, 3, Tetraeder, Punkte)
        q = punkte[0].shape[3]
        b = np.empty((nb, q, 6, n), dtype=np.float64)
        for i, g in enumerate(punkte):
            for k, (a, z) in enumerate(_VOIGT):
                # Voigt-Dehnung: Normalanteile eps_ii, Schub als Ingenieurs-Scherung 2 eps_ij.
                b[:, :, k, i] = g[a, z] if k < _SCHUB_AB else g[a, z] + g[z, a]
        del punkte
        gewicht = np.asarray(block.dx, dtype=np.float64)
        cb = np.matmul(c, b).reshape(nb, q * 6, n)
        bw = (b * gewicht[:, :, None, None]).reshape(nb, q * 6, n)
        del b
        elementmatrizen = np.matmul(bw.transpose(0, 2, 1), cb)  # (nb, n, n)
        del bw, cb
        freiheitsgrade = np.asarray(block.element_dofs).T  # (nb, n)
        if stelle is not None:
            _drehe_elementmatrizen(elementmatrizen, freiheitsgrade, stelle, vektoren)
        muster.addiere(werte, freiheitsgrade, punkte_je_element, elementmatrizen)
    ganz = sp.csr_matrix(
        (werte, muster.spalten, muster.zeilenanfang), shape=(basis.N, basis.N), copy=False
    )
    ganz.eliminate_zeros()  # wie scikit-fem: keine gespeicherten Nullen
    return ganz


def _referenzgradienten(basis: Basis) -> np.ndarray:
    """Die Gradienten der skalaren Ansatzfunktionen auf dem Referenztetraeder an den Punkten der
    Punktregel, Form (Punkte, Ansatzfunktionen, 3), in der Reihenfolge von scikit-fem."""
    skalar = basis.elem.elem
    x = np.asarray(basis.quadrature[0], dtype=np.float64)
    g = np.stack(
        [np.asarray(skalar.lbasis(x, i)[1], dtype=np.float64) for i in range(basis.Nbfun // 3)]
    )
    return np.ascontiguousarray(g.transpose(2, 0, 1))


class _Muster:
    """Das CSR-Muster der Steifigkeit aus 3x3-Blöcken je Punktpaar (`_steifigkeitsmuster`).

    Zeile `3p + a` enthält die Spalten `3q + b` aller Nachbarpunkte q von p (aufsteigend), je q
    die drei b. Ihr Anfang ist `9 nachbaranfang[p] + 3 a grad[p]`.
    """

    def __init__(self, schluessel: np.ndarray, npunkte: int) -> None:
        self.npunkte = npunkte
        self.schluessel = schluessel  # p * npunkte + q, aufsteigend, eindeutig
        zeile = schluessel // npunkte
        self.grad = np.bincount(zeile, minlength=npunkte).astype(np.int64)
        self.nachbaranfang = np.concatenate([[0], np.cumsum(self.grad)])
        self.anzahl = 9 * int(schluessel.size)
        typ = np.int32 if self.anzahl < np.iinfo(np.int32).max else np.int64
        a = np.arange(3)
        self.zeilenanfang = np.empty(3 * npunkte + 1, dtype=typ)
        self.zeilenanfang[:-1] = (
            9 * self.nachbaranfang[:-1, None] + 3 * a[None, :] * self.grad[:, None]
        ).ravel()
        self.zeilenanfang[-1] = self.anzahl
        # Spalten: je Punkt p dreimal (a = 0, 1, 2) die Folge 3q + b seiner Nachbarn;
        # in Teilen über die Punkte, damit kein Hilfsfeld der vollen Länge entsteht.
        self.spalten = np.empty(self.anzahl, dtype=typ)
        if _NUMBA_DA:
            _spalten_fuellen(self.spalten, schluessel, self.nachbaranfang, self.grad, npunkte)
            return
        nachbar = schluessel % npunkte
        schritt = 200_000
        for von in range(0, npunkte, schritt):
            bis = min(von + schritt, npunkte)
            s0, s1 = int(self.nachbaranfang[von]), int(self.nachbaranfang[bis])
            if s1 == s0:
                continue
            folge = (3 * nachbar[s0:s1, None] + a[None, :]).ravel()  # 3q + b je Nachbar
            laenge = 3 * self.grad[von:bis]
            # je Punkt dreimal seine Folge hintereinander
            lokal = np.repeat(laenge, 3)
            versatz = np.repeat(np.repeat(3 * (self.nachbaranfang[von:bis] - s0), 3), lokal)
            innen = np.arange(int(lokal.sum())) - np.repeat(np.cumsum(lokal) - lokal, lokal)
            self.spalten[9 * s0 : 9 * s1] = folge[versatz + innen]

    def addiere(
        self, werte: np.ndarray, freiheitsgrade: np.ndarray, m: int, matrizen: np.ndarray
    ) -> None:
        """Addiert die Elementmatrizen (nb, 3m, 3m) an ihre Stellen in `werte`.

        Mit Numba parallel je Punkt (`_addiere_parallel`), sonst `np.add.at` über `stellen`; beide
        addieren in derselben Reihenfolge (Element, Zeile, Spalte), das Ergebnis ist bitgleich
        (Test). Gemessen (12.12.2026, 192.000 Tetraeder): `stellen` und `np.add.at` 4,8 s.
        """
        if _NUMBA_DA:
            dofs = np.ascontiguousarray(freiheitsgrade, dtype=np.int64)
            pe = np.ascontiguousarray(dofs[:, 0::3] // 3)
            anfang, elemente, lokal = _punkt_elemente(pe, self.npunkte)
            punkte = np.flatnonzero(np.diff(anfang)).astype(np.int64)
            _addiere_parallel(
                werte,
                dofs,
                np.ascontiguousarray(matrizen, dtype=np.float64),
                self.schluessel,
                self.nachbaranfang,
                self.grad,
                self.npunkte,
                punkte,
                anfang,
                elemente,
                lokal,
            )
            return
        np.add.at(werte, self.stellen(freiheitsgrade, m), matrizen)

    def stellen(self, freiheitsgrade: np.ndarray, m: int) -> np.ndarray:
        """Die Stelle in den Werten je Eintrag der Elementmatrizen, Form (nb, 3m, 3m)."""
        nb = freiheitsgrade.shape[0]
        # int64: scikit-fem nummeriert in int32, und p * npunkte läuft ab rund 46.000 Punkten über
        p = freiheitsgrade[:, 0::3].astype(np.int64) // 3  # (nb, m): Punkt je Tripel
        j = np.searchsorted(
            self.schluessel, (p[:, :, None] * self.npunkte + p[:, None, :]).ravel()
        ).reshape(nb, m, m)
        basis = 9 * self.nachbaranfang[p][:, :, None] + 3 * (j - self.nachbaranfang[p][:, :, None])
        a = np.arange(3)
        stelle = (
            basis[:, :, None, :, None]
            + (3 * a[None, None, :, None, None] * self.grad[p][:, :, None, None, None])
            + a[None, None, None, None, :]
        )
        return stelle.reshape(nb, 3 * m, 3 * m)


def _steifigkeitsmuster(basis: Basis, npunkte: int) -> _Muster:
    """Die Punktpaare, die ein Tetraeder teilen, aus der Nummerierung (blockweise eindeutig)."""
    anzahl = int(basis.mesh.t.shape[1])
    if _NUMBA_DA:
        alle = np.asarray(basis.dofs.element_dofs).T
        if np.any(alle % 3 != np.arange(alle.shape[1]) % 3):
            raise ValueError(
                "Unerwartete Nummerierung der Freiheitsgrade: je Punkt x, y, z hintereinander "
                "erwartet."
            )
        pe = np.ascontiguousarray(alle[:, 0::3].astype(np.int64) // 3)
        del alle
        anfang, elemente, _lokal = _punkt_elemente(pe, npunkte)
        grad = np.zeros(npunkte, dtype=np.int64)
        leer = np.empty(0, dtype=np.int64)
        _nachbarn_je_punkt(pe, anfang, elemente, npunkte, grad, leer, leer)
        nachbaranfang = np.concatenate([[0], np.cumsum(grad)])
        schluessel = np.empty(int(nachbaranfang[-1]), dtype=np.int64)
        _nachbarn_je_punkt(pe, anfang, elemente, npunkte, grad, schluessel, nachbaranfang)
        return _Muster(schluessel, npunkte)
    teile = []
    for _teil, block in _nur_nummern(basis, anzahl):
        freiheitsgrade = block
        if np.any(freiheitsgrade % 3 != np.arange(freiheitsgrade.shape[1]) % 3):
            raise ValueError(
                "Unerwartete Nummerierung der Freiheitsgrade: je Punkt x, y, z hintereinander "
                "erwartet."
            )
        p = freiheitsgrade[:, 0::3].astype(np.int64) // 3
        teile.append(_sortiert_eindeutig((p[:, :, None] * npunkte + p[:, None, :]).ravel()))
    return _Muster(_sortiert_eindeutig(np.concatenate(teile)), npunkte)


def _sortiert_eindeutig(werte: np.ndarray) -> np.ndarray:
    """Wie `np.unique`, aber über Sortieren: NumPy 2 nimmt dort eine Hashtabelle, die am
    Muster des Zusammenbaus 10,3 von 22,9 s kostete (192.000 Tetraeder, 12.12.2026)."""
    sortiert = np.sort(werte)
    if sortiert.size == 0:
        return sortiert
    neu = np.empty(sortiert.size, dtype=bool)
    neu[0] = True
    np.not_equal(sortiert[1:], sortiert[:-1], out=neu[1:])
    return sortiert[neu]


def _nur_nummern(basis: Basis, anzahl: int) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Die globalen Freiheitsgrade je Tetraeder, blockweise, Form (Tetraeder, Nbfun)."""
    alle = np.asarray(basis.dofs.element_dofs)
    for anfang in range(0, anzahl, MUSTER_BLOCK):
        teil = np.arange(anfang, min(anfang + MUSTER_BLOCK, anzahl))
        yield teil, alle[:, teil].T


def steifigkeitsmatrix_skfem(basis: Basis, c_matrix: np.ndarray) -> Any:
    """Dieselbe Matrix über die Bilinearform von scikit-fem (Bezug für die Gleichheitsprüfung).

    Zusammengebaut wird mit `ZUSAMMENBAU_FAEDEN` Faeden; das aendert kein Bit. Langsamer als
    `steifigkeitsmatrix` (am 15.11.2026: 58 s gegen den neuen Weg, siehe dort).
    """
    form = steifigkeitsform(c_matrix)
    form.nthreads = ZUSAMMENBAU_FAEDEN
    return form.assemble(basis)


def steifigkeitsform(c_matrix: np.ndarray) -> Any:
    """Die Bilinearform der Steifigkeit, noch nicht auf ein Netz angewandt.

    Als eigene Funktion, weil der Tetraeder-Operator der Optimierung
    (ehemals `fem/tetoperator.py`, aus dem Git-Verlauf zu holen) die **Elementmatrizen** braucht
    und nicht die
    zusammengebaute Matrix: Sie aendern sich je Iteration nur in ihrer
    Skalierung und werden deshalb einmal berechnet.
    """
    from skfem import BilinearForm
    from skfem.helpers import sym_grad

    c = np.asarray(c_matrix, dtype=np.float64)
    if c.shape != (6, 6):
        raise ValueError(f"Die Konstitutivmatrix muss 6x6 sein, angegeben ist {c.shape}.")

    def als_voigt(eps):
        werte = []
        for k, (i, j) in enumerate(_VOIGT):
            faktor = 2.0 if k >= _SCHUB_AB else 1.0
            werte.append(faktor * eps[i, j])
        return werte

    # Nur die besetzten Eintraege summieren; bei orthotropem Material sind das
    # zwoelf von sechsunddreissig.
    paare = [(i, j, float(c[i, j])) for i in range(6) for j in range(6) if c[i, j] != 0.0]

    @BilinearForm
    def form(u, v, _w):
        a = als_voigt(sym_grad(u))
        b = als_voigt(sym_grad(v))
        summe = 0.0
        for i, j, wert in paare:
            summe = summe + wert * a[i] * b[j]
        return summe

    return form


def loese_tetraeder(
    basis: Basis,
    c_matrix: np.ndarray,
    gesperrte_dofs: np.ndarray,
    kraft: np.ndarray,
    loeser: str = "automatisch",
    federn: Any | None = None,
    schraeg: tuple[np.ndarray, np.ndarray] | None = None,
) -> TetErgebnis:
    """Loest ein Gleichgewicht; Einzelfall von `loese_tetraeder_mehrere` (Argumente dort)."""
    return loese_tetraeder_mehrere(
        basis, c_matrix, gesperrte_dofs, [kraft], loeser=loeser, federn=federn, schraeg=schraeg
    )[0]


def _freie(ndof: int, gesperrt: np.ndarray) -> np.ndarray:
    """Die nicht gesperrten Freiheitsgrade, aufsteigend; wie `np.setdiff1d(np.arange(ndof),
    gesperrt)`, aber über eine Maske (am Nachweis 0,8 s je Lösung gegen wenige ms)."""
    frei = np.ones(ndof, dtype=bool)
    frei[np.asarray(gesperrt, dtype=np.int64)] = False
    return np.flatnonzero(frei)


def _sperrsysteme(
    schraeg: tuple[np.ndarray, np.ndarray],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Je schräg gesperrtem Punkt sein System V_n (Spalten: gesperrte Richtungen zuerst) und der
    Rang von Q_n; die einzige Herleitung, für `drehung_der_sperren` und den Zusammenbau."""
    punkte = np.asarray(schraeg[0], dtype=np.int64)
    q = np.asarray(schraeg[1], dtype=np.float64)
    _, vektoren = np.linalg.eigh(q)  # Eigenwerte aufsteigend: freie Richtungen zuerst
    vektoren = np.ascontiguousarray(vektoren[:, :, ::-1])  # gesperrte zuerst
    rang = np.rint(np.trace(q, axis1=1, axis2=2)).astype(np.int64)
    return punkte, vektoren, rang


def drehung_der_sperren(
    ndof: int, schraeg: tuple[np.ndarray, np.ndarray]
) -> tuple[Any, np.ndarray]:
    """Die Drehung T der schräg gesperrten Punkte in ihr eigenes System und die gesperrten
    Freiheitsgrade darin.

    Je Punkt n mit Projektor Q_n (`fem/schraeg.py`) sind die Spalten von V_n die Eigenvektoren von
    Q_n, die gesperrten (Eigenwert 1) zuerst. Mit u = T u' ist u'_n = V_n^T u_n; gesperrt sind die
    ersten Rang(Q_n) Freiheitsgrade des Punkts. **Exakt wie ein Lager**: Die Matrix T^T K T wird
    wie gewohnt kondensiert, es gibt keine Straffeder. Auf dem Netz ist die Matrix ohnehin
    zusammengebaut; auf dem Voxelgitter (matrixfrei) wird stattdessen projiziert.
    """
    import scipy.sparse as sp

    punkte, vektoren, rang = _sperrsysteme(schraeg)
    basis = 3 * punkte[:, None, None]
    i = np.arange(3)
    zeilen = np.broadcast_to(basis + i[None, :, None], vektoren.shape).ravel()
    spalten = np.broadcast_to(basis + i[None, None, :], vektoren.shape).ravel()
    sperr = (3 * punkte[:, None] + i[None, :]).ravel()
    gedreht = np.zeros(ndof, dtype=bool)
    gedreht[sperr] = True
    einheit = np.flatnonzero(~gedreht)
    t = sp.csr_matrix(
        (
            np.concatenate([vektoren.ravel(), np.ones(einheit.size)]),
            (np.concatenate([zeilen, einheit]), np.concatenate([spalten, einheit])),
        ),
        shape=(ndof, ndof),
    )
    gesperrt = sperr.reshape(-1, 3)[i[None, :] < rang[:, None]]
    return t, np.sort(gesperrt)


def loese_tetraeder_mehrere(
    basis: Basis,
    c_matrix: np.ndarray,
    gesperrte_dofs: np.ndarray,
    kraefte: Sequence[np.ndarray],
    loeser: str = "automatisch",
    federn: Any | None = None,
    schraeg: tuple[np.ndarray, np.ndarray] | None = None,
    reaktionspunkte: np.ndarray | None = None,
    starts: Sequence[np.ndarray | None] | None = None,
    toleranz: float | None = None,
    vorrat: dict[str, Any] | None = None,
) -> list[TetErgebnis]:
    """Loest das Gleichgewicht fuer mehrere Lastfaelle mit **einer** Matrix und **einer** Zerlegung.

    Steifigkeit, Zerlegung (PARDISO, SuperLU) beziehungsweise Mehrgitteraufbau (iterativ) entstehen
    einmal; je Lastfall kommt nur das Loesen dazu. Je Lastfall ein `TetErgebnis`, in der
    Reihenfolge von `kraefte`.

    Args:
        basis: Die Ansatzfunktionen aus `baue_basis`.
        c_matrix: Die Konstitutivmatrix, 6x6 in Voigt-Reihenfolge.
        gesperrte_dofs: Die festgehaltenen Freiheitsgrade.
        kraefte: Knotenkraefte ueber alle Freiheitsgrade, je Lastfall ein Vektor.
        loeser: Eines von `LOESER`. `automatisch` nutzt PARDISO, wenn
            vorhanden, sonst den iterativen Loeser. `pardiso`, `iterativ` und
            `superlu` erzwingen das Verfahren.
        federn: Federlager als dünnbesetzte Matrix ueber alle Freiheitsgrade (`federmatrix`), wird
            auf die Steifigkeit addiert. Mit Federn darf `gesperrte_dofs` leer sein.
        schraeg: Bolzenlager als (Punkte, Projektoren Q) oder None: Die Punkte werden in ihr
            eigenes System gedreht und dort gesperrt (`drehung_der_sperren`).
        reaktionspunkte: Punkte (Knotennummern, jeder einmal), an denen `TetErgebnis.reaktion`
            die Kraft der Lager angibt. Dafür werden nur ihre Zeilen der Matrix behalten.
        starts: Je Lastfall ein Startvektor über alle Freiheitsgrade (in xyz) oder None, nur für
            den iterativen Löser; die direkten brauchen keinen. Er ändert die Zahl der Schritte,
            nicht die Toleranz. Gelagerte Anteile fallen beim Verkleinern weg.
        toleranz: Nur iterativ: die CG-Toleranz dieses Aufrufs, sonst `ITERATIV_TOLERANZ`.
        vorrat: Nur iterativ: ein Wörterbuch, in dem der Aufbau (kondensierte Matrix, AMG,
            Reaktionszeilen) für den nächsten Aufruf liegen bleibt. Ist es gefüllt, wird nichts
            neu gebaut. Der Aufrufer leert es, sobald sich Basis, Material, Federn, Lager oder
            Reaktionspunkte ändern; andere Sperren als die gespeicherten sind ein Fehler.
            Gebraucht vom Bolzenkontakt für die genaue Schlusslösung derselben Menge.

    **Der iterative Loeser** ist CG mit algebraischem Mehrgitter
    (`fem.loeser.AmgLoeser`, pyamg smoothed aggregation mit dessen
    Vorgabeparametern, fester Keim `LOESER_KEIM`) auf der **kondensierten**
    Matrix: Die gelagerten Freiheitsgrade sind entfernt, die Starrkoerper-
    moden (`tet_starrkoerpermoden`) als Nahnullraum auf die freien
    eingeschraenkt. Geprueft wird am echten Residuum (`AmgLoeser.solve`,
    Grenze `RESIDUUM_FAKTOR * ITERATIV_TOLERANZ`). Kommt er nicht an, gibt es
    einen Fehler und **keinen Rueckfall auf SuperLU**: Der wuerde genau dort
    gewaehlt, wo SuperLU den Speicher sprengt. Toleranz und Schrittgrenze
    mit ihren Messungen: `ITERATIV_TOLERANZ`, `ITERATIV_MAXIT`.

    Raises:
        ValueError: wenn gar nichts gelagert ist, der Kraftvektor nicht
            passt oder der Loeser unbekannt ist. Ein ungelagertes Modell hat
            keine eindeutige Loesung; das stillschweigend zu uebergehen waere
            schlimmer als ein Abbruch.
        RuntimeError: wenn PARDISO erzwungen wird, aber nicht installiert
            ist, oder wenn der iterative Loeser nicht konvergiert.
    """
    if loeser not in LOESER:
        raise ValueError(
            f"Unbekannter Löser '{loeser}'. Möglich sind {', '.join(repr(n) for n in LOESER)}."
        )
    gesperrt = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64))
    if gesperrt.size == 0 and federn is None and (schraeg is None or not len(schraeg[0])):
        raise ValueError(
            "Es ist kein Lager gesetzt. Ohne Lagerung ist das Gleichgewicht nicht "
            "eindeutig lösbar -- das Bauteil könnte sich frei bewegen."
        )
    if len(kraefte) == 0:
        raise ValueError("Es ist keine Last angegeben, es gibt nichts zu lösen.")
    fs = [np.asarray(kraft, dtype=np.float64) for kraft in kraefte]
    for f in fs:
        if f.shape != (basis.N,):
            raise ValueError(
                f"Der Kraftvektor muss die Form ({basis.N},) haben, angegeben ist {f.shape}."
            )

    pardiso = None
    verfahren = loeser
    if loeser in ("automatisch", "pardiso"):
        try:
            import pypardiso as pardiso
        except ImportError as fehler:
            if loeser == "pardiso":
                raise RuntimeError(
                    "PARDISO wurde ausgewählt, ist aber nicht installiert. "
                    "Installiere `pypardiso` mit seiner MKL oder wähle `iterativ`."
                ) from fehler
        verfahren = "iterativ" if pardiso is None else "pardiso"

    if starts is not None and len(starts) != len(fs):
        raise ValueError(
            f"Es braucht je Lastfall einen Startvektor oder None: {len(fs)} Lastfälle, "
            f"{len(starts)} Startvektoren."
        )
    summen = lastsummen(fs)
    if any(s is not None for s in summen):
        # Gegenlastfall und Stellungen einer Last: Ihre Lösung folgt aus anderen.
        eigene = [i for i, s in enumerate(summen) if s is None]
        geloest = loese_tetraeder_mehrere(
            basis,
            c_matrix,
            gesperrte_dofs,
            [fs[i] for i in eigene],
            loeser=loeser,
            federn=federn,
            schraeg=schraeg,
            reaktionspunkte=reaktionspunkte,
            starts=None if starts is None else [starts[i] for i in eigene],
            toleranz=toleranz,
            vorrat=vorrat,
        )
        je_fall = dict(zip(eigene, geloest, strict=True))
        wege = {i: e.verschiebung for i, e in je_fall.items()}
        reaktionen = {i: e.reaktion for i, e in je_fall.items()}
        for i, summe in enumerate(summen):
            if summe is None:
                continue
            quelle = je_fall[summe[0][0]]
            u = summe_der_loesungen(summe, wege)
            reaktion = None
            if quelle.reaktion is not None:
                reaktion = summe_der_loesungen(summe, reaktionen)
            je_fall[i] = replace(
                quelle,
                verschiebung=u,
                nachgiebigkeit=float(np.ravel(fs[i]) @ np.ravel(u)),
                reaktion=reaktion,
            )
        return [je_fall[i] for i in range(len(fs))]
    if toleranz is None:
        toleranz = ITERATIV_TOLERANZ
    elif not np.isfinite(toleranz) or toleranz <= 0.0:
        raise ValueError(
            f"Die Toleranz des Lösers muss positiv und endlich sein, angegeben ist {toleranz}."
        )
    if verfahren != "iterativ":
        vorrat = None
    wieder = vorrat is not None and "amg" in vorrat
    gestuetzt = gesperrt
    drehung = None
    systeme = None
    if schraeg is not None and len(schraeg[0]):
        # Bolzenlager: in das System der Sperren drehen, dort sperren, am Ende zurückdrehen.
        # Die Matrix entsteht gleich gedreht (`steifigkeitsmatrix(drehung=...)`).
        if np.intersect1d(np.asarray(schraeg[0]), gesperrt // 3).size:
            raise ValueError("Ein Punkt des Netzes ist zugleich in einem Lager und im Bolzenlager.")
        drehung, bolzen = drehung_der_sperren(basis.N, schraeg)
        systeme = _sperrsysteme(schraeg)[:2]
    k = None if wieder else steifigkeitsmatrix(basis, c_matrix, drehung=systeme)
    if federn is not None:
        import scipy.sparse as sp_feder

        feder = sp_feder.csr_matrix(federn)
        if k is not None:
            if drehung is not None:
                feder = drehung.T @ feder @ drehung
            k = (k + feder).tocsr()
        gestuetzt = np.union1d(gesperrt, np.flatnonzero(sp_feder.csr_matrix(federn).diagonal()))
    if drehung is not None:
        fs = [drehung.T @ f for f in fs]
        gesperrt = np.union1d(gesperrt, bolzen)
        gestuetzt = np.union1d(gestuetzt, bolzen)
    reaktions_dofs = None
    reaktions_zeilen = None
    if reaktionspunkte is not None:
        reaktions_dofs = (
            3 * np.asarray(reaktionspunkte, dtype=np.int64)[:, None] + np.arange(3)[None, :]
        ).ravel()
        if wieder:
            assert vorrat is not None
            reaktions_zeilen = vorrat.get("reaktions_zeilen")
            if reaktions_zeilen is None or reaktions_zeilen.shape[0] != reaktions_dofs.size:
                raise ValueError(
                    "Der Vorrat des iterativen Lösers passt nicht zu diesem Aufruf: Die "
                    "Reaktionspunkte haben sich geändert."
                )
        else:
            assert k is not None
            reaktions_zeilen = k[reaktions_dofs].tocsr()
            if vorrat is not None:
                vorrat["reaktions_zeilen"] = reaktions_zeilen
    iterationen: list[int | None] = [None] * len(fs)
    residuen: list[float | None] = [None] * len(fs)
    if verfahren == "superlu":
        from scipy.sparse.linalg import splu

        frei = _freie(basis.N, gesperrt)
        zerlegung_lu = splu(k[frei][:, frei].tocsc())
        loesungen = []
        for f in fs:
            u = np.zeros(basis.N)
            u[frei] = zerlegung_lu.solve(f[frei])
            loesungen.append(u)
    elif verfahren == "iterativ":
        # Die Matrix geht an den Löser über, der sie nach dem Verkleinern freigibt.
        uebergabe = [] if k is None else [k]
        del k
        anfaenge = None
        if starts is not None:
            anfaenge = [
                None
                if start is None
                else np.asarray(start, dtype=np.float64)
                if drehung is None
                else drehung.T @ np.asarray(start, dtype=np.float64)
                for start in starts
            ]
        einzeln = _loese_iterativ(
            basis, uebergabe, fs, gesperrt, gestuetzt, drehung, anfaenge, toleranz, vorrat
        )
        loesungen = [e[0] for e in einzeln]
        iterationen = [e[1] for e in einzeln]
        residuen = [e[2] for e in einzeln]
    else:
        import scipy.sparse as sp

        assert pardiso is not None
        # **Symmetrisch positiv definit (mtype 2), nicht `pypardiso.spsolve`.**
        # `spsolve` zerlegt immer als unsymmetrische Matrix (mtype 11, LU) und
        # haelt die Faktoren nach dem Aufruf im Speicher. Die gelagerte
        # Steifigkeit ist symmetrisch positiv definit; PARDISO braucht dafuer
        # nur das obere Dreieck. Gemessen am Bauteil aus `examples`
        # (`spikes/nachweis_zerlegung.py`, 03.11.2026, 3-mm-Netz, 418.740 freie
        # Freiheitsgrade): Faktorisierung 12,0 auf 6,2 s, Faktor 4,4 auf
        # 2,3 GB, Ergebnis relativ 1e-12 gleich (mtype 11 streut von Lauf zu
        # Lauf schon um 4e-13 bis 5e-13). Beim 2-mm-Netz ist der Faktor die
        # Speicherspitze des ganzen Nachweises.
        frei = _freie(basis.N, gesperrt)
        oben = sp.triu(k[frei][:, frei], format="csr")
        del k
        zerlegung = pardiso.PyPardisoSolver(mtype=2)
        loesungen = []
        try:
            # Die erste Loesung zerlegt, die weiteren benutzen die Zerlegung wieder (gleiche
            # Matrix, gleicher Loeser); `solve` mit einer Matrix als rechter Seite wuerde
            # alle Spalten auf einmal loesen, braucht aber den Speicher aller Loesungen zugleich.
            for f in fs:
                u = np.zeros(basis.N)
                u[frei] = np.ravel(zerlegung.solve(oben, f[frei]))
                loesungen.append(u)
        finally:
            zerlegung.free_memory(everything=True)
    reaktionen: list[np.ndarray | None] = [None] * len(fs)
    if reaktions_zeilen is not None:
        assert reaktions_dofs is not None
        # Im gedrehten System K' u' - f', dann je Punkt zurück nach xyz (T ist blockdiagonal).
        zurueck = None if drehung is None else drehung[reaktions_dofs][:, reaktions_dofs]
        for i, (f, u) in enumerate(zip(fs, loesungen, strict=True)):
            r = reaktions_zeilen @ u - f[reaktions_dofs]
            if zurueck is not None:
                r = zurueck @ r
            reaktionen[i] = np.asarray(r).reshape(-1, 3)
    if drehung is not None:
        loesungen = [drehung @ u for u in loesungen]
        fs = [drehung @ f for f in fs]  # zurück: f u ist invariant, die Kraft wieder in xyz
    return [
        TetErgebnis(
            verschiebung=u,
            nachgiebigkeit=float(f @ u),
            ndof=int(basis.N),
            anzahl_tetraeder=int(basis.mesh.t.shape[1]),
            loeser=verfahren,
            iterationen=iterationen[i],
            residuum=residuen[i],
            reaktion=reaktionen[i],
        )
        for i, (f, u) in enumerate(zip(fs, loesungen, strict=True))
    ]


def komponenten_ohne_lager(k: Any, gesperrt: np.ndarray) -> tuple[int, int, int, int]:
    """Zusammenhangskomponenten der Steifigkeitsmatrix und die, die nicht gelagert sind.

    Eine Komponente ohne gesperrten Freiheitsgrad schwebt: Ihre Matrix ist
    singulaer (Starrkoerperbewegung), das CG konvergiert dort nicht. Das ist
    die erste Frage, wenn der iterative Loeser scheitert (ein Netzteil, das
    nur ueber eine Kante haengt oder gar nicht angebunden ist).

    Gibt (Komponenten, davon ohne Lager, Groesse der kleinsten, Groesse der
    groessten Komponente ohne Lager) zurueck; die Groessen zaehlen
    Freiheitsgrade und sind 0, wenn es keine solche Komponente gibt.
    """
    from scipy.sparse.csgraph import connected_components

    anzahl, marke = connected_components(k, directed=False)
    gelagert = np.zeros(anzahl, dtype=bool)
    gelagert[marke[np.asarray(gesperrt, dtype=np.int64)]] = True
    groessen = np.bincount(marke, minlength=anzahl)[~gelagert]
    if groessen.size == 0:
        return int(anzahl), 0, 0, 0
    return int(anzahl), int(groessen.size), int(groessen.min()), int(groessen.max())


def eckenuebertragung(
    basis: Basis, frei: np.ndarray, drehung: Any | None
) -> tuple[Any, np.ndarray]:
    """Die Übertragung von linearen auf quadratische Ansätze für das p-Mehrgitter.

    Ein lineares Feld hat an der Kantenmitte das Mittel seiner beiden Ecken; das ist die ganze
    Übertragung, exakt und ohne Geometrie. Mit `drehung` (Bolzenpunkte in ihrem eigenen System,
    `drehung_der_sperren`) gilt sie zwischen den gedrehten Freiheitsgraden: T^T P T_Ecken.

    Grobunbekannte sind nur die **freien** Eckfreiheitsgrade; an einem gesperrten ist das grobe
    Feld null wie das feine. Jede Grobunbekannte kommt damit in einer Zeile allein vor, P hat
    vollen Spaltenrang, und die Galerkin-Matrix ist positiv definit, wenn die feine es ist.

    Returns:
        P als CSR, Form (freie Freiheitsgrade, Grobunbekannte), und je Grobunbekannter ihre Stelle
        in `frei`.
    """
    import scipy.sparse as sp

    ecken = np.ascontiguousarray(basis.nodal_dofs.T)  # (nv, 3): Spalte 3v + d
    kanten = basis.edge_dofs
    nv = ecken.shape[0]
    enden = (
        3 * np.asarray(basis.mesh.edges, dtype=np.int64)[None, :, :] + np.arange(3)[:, None, None]
    )
    zeilen = np.concatenate([ecken.ravel(), np.repeat(kanten[:, None, :], 2, axis=1).ravel()])
    spalten = np.concatenate([np.arange(3 * nv), enden.ravel()])
    werte = np.concatenate([np.ones(3 * nv), np.full(enden.size, 0.5)])
    p = sp.csr_matrix((werte, (zeilen, spalten)), shape=(basis.N, 3 * nv))
    if drehung is not None:
        t = sp.csr_matrix(drehung)
        p = (t.T @ p @ t[ecken.ravel()][:, ecken.ravel()]).tocsr()
    stelle = np.full(basis.N, -1, dtype=np.int64)
    stelle[frei] = np.arange(frei.size)
    an_ecken = stelle[ecken.ravel()]
    grob = np.flatnonzero(an_ecken >= 0)
    return p[frei][:, grob].tocsr(), an_ecken[grob]


def _baue_iterativen_loeser(
    basis: Basis, a: Any, moden: np.ndarray, frei: np.ndarray, drehung: Any | None
) -> Any:
    """p-Mehrgitter bei quadratischen Ansätzen; ohne Kantenmitten oder ohne freie Ecke gibt es
    keinen Grobraum, dann AMG auf der ganzen Matrix."""
    from voxwerk.fem.loeser import ParallelerAmgLoeser, PMehrgitterLoeser

    if basis.edge_dofs.size:
        p, ecken = eckenuebertragung(basis, frei, drehung)
        if 0 < p.shape[1] < p.shape[0]:
            return PMehrgitterLoeser(
                a, p, moden[ecken], toleranz=ITERATIV_TOLERANZ, maxit=ITERATIV_MAXIT
            )
    return ParallelerAmgLoeser(a, moden, toleranz=ITERATIV_TOLERANZ, maxit=ITERATIV_MAXIT)


def _loese_iterativ(
    basis: Basis,
    uebergabe: list[Any],
    fs: Sequence[np.ndarray],
    gesperrt: np.ndarray,
    gestuetzt: np.ndarray | None = None,
    drehung: Any | None = None,
    starts: Sequence[np.ndarray | None] | None = None,
    toleranz: float = ITERATIV_TOLERANZ,
    vorrat: dict[str, Any] | None = None,
) -> list[tuple[np.ndarray, int, float]]:
    """CG mit AMG auf der kondensierten Matrix; siehe `loese_tetraeder`.

    Mit `vorrat` (siehe `loese_tetraeder_mehrere`) bleibt der Aufbau für den nächsten Aufruf
    liegen; ist er schon gefüllt, ist `uebergabe` leer und es wird nichts gebaut.

    Das Mehrgitter wird einmal aufgebaut und fuer alle rechten Seiten benutzt. Je Lastfall gibt es
    die Verschiebung ueber alle Freiheitsgrade, die CG-Schritte und das echte relative Residuum.

    Seit dem 26.11.2026 `ParallelerAmgLoeser` statt `AmgLoeser`: dieselbe pyamg-Hierarchie, das
    feinste Niveau und das CG aber parallel (Wandwinkel2: Loesen 194,5 auf 47,4 s, Messung bei
    `fem.loeser.NACHWEIS_GLAETTUNGSGRAD`). Seit dem 17.12.2026 bei quadratischen Ansätzen
    `PMehrgitterLoeser`: Das AMG läuft nur noch auf den Ecken des Netzes.

    `uebergabe` ist eine Liste mit der vollen Steifigkeit als einzigem Eintrag; sie wird
    entnommen und nach dem Verkleinern freigegeben, damit sie nicht neben der kondensierten
    Matrix und dem Mehrgitter liegt. Gemessen am Original des U-Halters (6,2 Mio.
    Freiheitsgrade, zugesagter Speicher, 12.12.2026): Die volle Matrix sind 5,8 GB, und der
    Aufbau des Mehrgitters legt vorübergehend 18 GB auf den Stand davor; die Spitze des Lösens
    sank damit von 33,3 auf 27,5 GB, die Verschiebungen sind bitgleich.

    Raises:
        RuntimeError: wenn das CG die Toleranz nicht erreicht.
    """
    if vorrat is not None and "amg" in vorrat:
        if not np.array_equal(vorrat["gesperrt"], gesperrt):
            raise ValueError(
                "Der Vorrat des iterativen Lösers passt nicht zu diesem Aufruf: Die Sperren "
                "haben sich geändert. Der Aufrufer muss ihn vorher leeren."
            )
        amg, a, anker, frei = vorrat["amg"], vorrat["a"], vorrat["anker"], vorrat["frei"]
    else:
        k = uebergabe.pop()
        frei = _freie(basis.N, gesperrt)
        if not any(np.any(f[frei]) for f in fs):
            return [(np.zeros(basis.N), 0, 0.0) for _ in fs]
        moden = tet_starrkoerpermoden(basis)
        if drehung is not None:
            moden = drehung.T @ moden  # im System der Bolzenlager (`drehung_der_sperren`)
        moden = np.ascontiguousarray(moden[frei])
        anker = _verankerte_freie(k, frei, gesperrt if gestuetzt is None else gestuetzt)
        zeilen = k[frei]
        del k
        a = zeilen[:, frei].tocsr()
        del zeilen
        amg = _baue_iterativen_loeser(basis, a, moden, frei, drehung)
        if vorrat is not None:
            vorrat.update(amg=amg, a=a, anker=anker, frei=frei, gesperrt=gesperrt)
    ergebnisse: list[tuple[np.ndarray, int, float]] = []
    for nummer, f in enumerate(fs):
        u = np.zeros(basis.N)
        if not np.any(f[frei]):
            ergebnisse.append((u, 0, 0.0))
            continue
        start = None if starts is None else starts[nummer]
        try:
            u[frei] = amg.solve(
                f[frei], start=None if start is None else start[frei], toleranz=toleranz
            )
        except RuntimeError as fehler:
            raise _iterativ_fehler(amg, a, anker, toleranz) from fehler
        assert amg.iterationen is not None and amg.residuum is not None
        ergebnisse.append((u, int(amg.iterationen), float(amg.residuum)))
    return ergebnisse


def _verankerte_freie(k: Any, frei: np.ndarray, gestuetzt: np.ndarray) -> np.ndarray:
    """Die Stellen in `frei`, die gestützt sind (Feder) oder an einen gestützten Freiheitsgrad
    koppeln; an ihnen hängt eine Komponente der kondensierten Matrix an einem Lager."""
    gestuetzt = np.asarray(gestuetzt, dtype=np.int64)
    an_lager = np.diff(k[:, gestuetzt].tocsr().indptr) > 0
    an_lager[gestuetzt] = True
    return np.flatnonzero(an_lager[frei])


def _iterativ_fehler(
    amg: Any, a: Any, anker: np.ndarray, toleranz: float = ITERATIV_TOLERANZ
) -> RuntimeError:
    """Die Meldung, wenn der iterative Loeser nicht konvergiert (mit der Ursachenfrage).

    Gezählt wird an der kondensierten Matrix `a`: Eine Komponente ohne Stelle aus `anker`
    (`_verankerte_freie`) hängt an keinem Lager.
    """
    from voxwerk.fem.loeser import RESIDUUM_FAKTOR

    komponenten, ohne_lager, klein, gross = komponenten_ohne_lager(a, anker)
    return RuntimeError(
        "Der iterative Löser des Netznachweises (CG mit AMG) hat nicht konvergiert: "
        f"nach {amg.iterationen} von höchstens {ITERATIV_MAXIT} Schritten ein Residuum "
        f"von {amg.residuum:.3e} statt höchstens "
        f"{RESIDUUM_FAKTOR * toleranz:.3e}. Es wird nicht auf SuperLU "
        "ausgewichen. Abhilfe: PARDISO installieren, ausdrücklich loeser='superlu' "
        "wählen (braucht bei feinem Netz sehr viel Speicher) oder mit größerer "
        "mindestkante_mm nachweisen. Ein schlecht angebundener Netzteil (Insel, "
        "nur über eine Kante hängend) kann ebenfalls die Ursache sein. "
        f"Die Matrix hat {komponenten} Zusammenhangskomponenten, davon {ohne_lager} ohne Lager"
        + (
            f" (zwischen {klein} und {gross} Freiheitsgrade; sie schweben, "
            "die Matrix ist dort singulär)."
            if ohne_lager
            else "."
        )
    )


def tetspannungen(basis: Basis, verschiebung: np.ndarray, c_matrix: np.ndarray) -> np.ndarray:
    """Die Spannung je Tetraeder, in der Voigt-Reihenfolge des Projekts.

    Konzept, Ebene 3: "Dieselbe Festigkeitsformel wie in der Optimierung, aus
    dem Spannungstensor je Element." Dafuer braucht der Nachweis Spannungen;
    `loese_tetraeder` liefert nur Verschiebung und Nachgiebigkeit.

    **Ein Wert je Element, nicht je Knoten.** Das Konzept legt die Spannung
    am Elementmittelpunkt fest, und die Festigkeitsformel in `strength/`
    erwartet genau das: ein Feld der Form `(n, 6)`. Bei quadratischen
    Tetraedern ist die Dehnung im Element linear; der Mittelwert ueber die
    Integrationspunkte ist deshalb der Wert in der Mitte.

    **Die Ingenieursscherung wird mit demselben Code gebildet wie in
    `steifigkeitsmatrix`.** Das Konzept fuehrt die Verwechslung mit der
    Tensor-Scherung unter "typische Fehler", und sie gibt ein stilles falsches
    Ergebnis: Die Normalspannungen stimmen, nur der Schub ist um den Faktor
    zwei daneben -- und der Zwischenschichtschub ist eine der fuenf Moden des
    Versagensindex. Zwei Herleitungen desselben Faktors waeren zwei
    Gelegenheiten, ihn verschieden falsch zu machen (Lektion 27).

    Args:
        basis: Die Ansatzfunktionen aus `baue_basis`.
        verschiebung: Die Loesung, ueber alle Freiheitsgrade.
        c_matrix: Die Konstitutivmatrix, 6x6 in Voigt-Reihenfolge.

    Returns:
        Die Spannungen, Form `(anzahl_tetraeder, 6)`, in MPa.

    Raises:
        ValueError: bei falscher Form von Matrix oder Verschiebung.
    """
    c, u = _pruefe_spannungseingabe(basis, verschiebung, c_matrix)
    # (6, Elemente, Integrationspunkte) -> ueber die Punkte mitteln -> (6, n)
    je_element = _voigt_dehnung(basis, u).mean(axis=2)
    return (c @ je_element).T


def eckspannungen(basis: Basis, verschiebung: np.ndarray, c_matrix: np.ndarray) -> np.ndarray:
    """Die Spannung an den vier Ecken jedes Tetraeders, in der Voigt-Reihenfolge des Projekts.

    Konzept, Nachweis, Auswertung (Nutzerentscheidung 30.11.2026): bewertet wird die
    gemittelte Knotenspannung an der Oberflaeche. **Bei quadratischen Tetraedern ist die
    Dehnung im Element linear**, ihr Wert an den Ecken folgt also exakt aus der Loesung --
    keine Extrapolation, keine Glaettung. Gerechnet wird mit einer Punktregel, deren Punkte
    die vier Ecken des Bezugstetraeders sind; die Gewichte spielen dabei keine Rolle.

    Warum nicht die Elementmitte (`tetspannungen`): Die Spitze an einer Kerbe liegt an der
    Oberflaeche. An der Platte mit Loch lag die Elementmitte 4 bis 13 % unter der Loesung
    nach Heywood, auch bei feinem Netz (0,8 mm: -9 %); docs/arbeitsstand.md, 30.11.2026.

    Returns:
        Form `(anzahl_tetraeder, 4, 6)`, in MPa. Ecke k gehoert zum Knoten
        `basis.mesh.t[k, e]` -- nicht zwingend zur Reihenfolge des uebergebenen Netzes,
        weil scikit-fem die Eckknoten je Element umordnen darf.

    Raises:
        ValueError: bei falscher Form von Matrix oder Verschiebung.
    """
    from skfem import Basis as SkfemBasis

    c, u = _pruefe_spannungseingabe(basis, verschiebung, c_matrix)
    # Bezugstetraeder von scikit-fem: (0,0,0), (1,0,0), (0,1,0), (0,0,1), in der Reihenfolge
    # der Zeilen von `mesh.t` (der Test mit linear veraenderlicher Dehnung prueft das).
    ecken = np.array([[0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0], [0.0, 0.0, 0.0, 1.0]])
    anzahl = int(basis.mesh.t.shape[1])
    ergebnis = np.empty((anzahl, 4, 6))
    # In Blöcken (`ECKSPANNUNG_BLOCK`): je Element dieselbe Rechnung, aber nicht die ganze
    # zweite Basis auf einmal. Gemessen am Original des U-Halters (1,43 Mio. Tetraeder,
    # 12.12.2026): Spitze dieses Schritts 17,7 -> 2,5 GB, Ergebnis bitgleich (Test).
    for anfang in range(0, anzahl, ECKSPANNUNG_BLOCK):
        teil = np.arange(anfang, min(anfang + ECKSPANNUNG_BLOCK, anzahl))
        an_ecken = SkfemBasis(
            basis.mesh,
            basis.elem,
            quadrature=(ecken, np.full(4, 1.0 / 24.0)),
            elements=teil,
            disable_doflocs=True,
        )
        dehnung = _voigt_dehnung(an_ecken, u)  # (6, Elemente des Blocks, 4)
        ergebnis[teil] = np.einsum("ab,bep->epa", c, dehnung)
    return ergebnis


def _pruefe_spannungseingabe(
    basis: Basis, verschiebung: np.ndarray, c_matrix: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    c = np.asarray(c_matrix, dtype=np.float64)
    if c.shape != (6, 6):
        raise ValueError(f"Die Konstitutivmatrix muss 6x6 sein, angegeben ist {c.shape}.")
    u = np.asarray(verschiebung, dtype=np.float64)
    if u.shape != (basis.N,):
        raise ValueError(
            f"Die Verschiebung braucht einen Wert je Freiheitsgrad ({basis.N}), angegeben "
            f"sind {u.shape}."
        )
    return c, u


def _voigt_dehnung(basis: Basis, u: np.ndarray) -> np.ndarray:
    """Die Dehnung in Voigt-Form an den Punkten der Punktregel, Form (6, Elemente, Punkte)."""
    from skfem.helpers import sym_grad

    # `interpolate` liefert die Loesung an den Punkten der Regel; `sym_grad`
    # daraus den symmetrischen Gradienten, also den Dehnungstensor.
    eps = sym_grad(basis.interpolate(u))
    # Dieselbe Umrechnung wie in `steifigkeitsmatrix`: Faktor 2 auf die
    # Schubanteile, damit die Ingenieursscherung herauskommt.
    return np.stack(
        [(2.0 if k >= _SCHUB_AB else 1.0) * eps[i, j] for k, (i, j) in enumerate(_VOIGT)]
    )


# --------------------------------------------------------------------------- #
# Lasteinleitung aus einer Auswahl des Projekts
# --------------------------------------------------------------------------- #


def federmatrix(basis: Basis, facetten: np.ndarray, steifigkeit_N_mm: Vektor3) -> Any:
    """Federlager auf den Randfacetten einer Auswahl als Matrix ueber alle Freiheitsgrade.

    Die Gesamtsteifigkeit je Richtung (N/mm) wird als Flaechenfeder gleichmaessig ueber die
    Facetten verteilt: k_d / A je Flaeche, als `Integral k u_d v_d dA` zusammengesetzt. Das ist
    positiv semidefinit (anders als gleich grosse Knotenwerte auf quadratischen Tetraedern, bei
    denen Ecken negative Anteile haetten) und traegt je Richtung genau `k_d` -- die Summe aller
    Eintraege der Richtung.

    Raises:
        ValueError: bei leerer Facettenliste, negativer oder nicht endlicher Steifigkeit.
    """
    from skfem import BilinearForm, FacetBasis

    nummern = np.asarray(facetten, dtype=np.int64).ravel()
    if nummern.size == 0:
        raise ValueError(
            "Die Federfläche trifft keine einzige Randfläche. Eine Feder braucht eine Fläche, an "
            "der sie angreift."
        )
    k = np.asarray(steifigkeit_N_mm, dtype=np.float64).ravel()
    if k.shape != (3,) or not np.all(np.isfinite(k)) or np.any(k < 0.0):
        raise ValueError(
            f"Die Federsteifigkeit braucht drei endliche Werte ab null, angegeben ist {k}."
        )
    rand = FacetBasis(basis.mesh, basis.elem, facets=nummern)
    flaeche = _randmass(rand)[2]
    je_flaeche = k / flaeche

    @BilinearForm
    def feder(u, v, _w):
        return (
            je_flaeche[0] * u[0] * v[0] + je_flaeche[1] * u[1] * v[1] + je_flaeche[2] * u[2] * v[2]
        )

    return feder.assemble(rand).tocsr()


# Wie bei den Dreiecken des Voxelmodells (`geometry_in.aufbau._druckkraft`): Eine Facette zaehlt zu
# einer ebenen Auswahl, wenn ihre Normale mindestens so gut zur Ebenennormalen zeigt.
NORMALEN_KOSINUS_MIN = 0.9


def randfacetten_nahe(
    basis: Basis,
    abstand: Callable[[np.ndarray], np.ndarray],
    toleranz_mm: float,
    normale: Vektor3 | None = None,
    mit_vorzeichen: bool = False,
) -> np.ndarray:
    """Die Randfacetten, deren Mittelpunkt nahe genug an einer Auswahl liegt.

    **Nur Randfacetten.** `facets_satisfying` nimmt ohne Zutun auch
    Innenfacetten mit -- der Vorgabewert von `boundaries_only` ist False. Bei
    einer Toleranz in der Groesse einer Elementkante liegen reichlich
    Innenfacetten in der Auswahl, und eine Traktion auf einer Innenfacette ist
    keine Oberflaechenlast: Sie zoege den Werkstoff von innen auseinander.

    Args:
        basis: Die Ansatzfunktionen aus `baue_basis`.
        abstand: Eine Funktion, die zu Punkten der Form (n, 3) ihren Abstand
            zur Auswahl liefert -- genau die Schnittstelle der
            Auswahlobjekte des Projekts.
        toleranz_mm: Bis zu welchem Abstand eine Facette dazugehoert.
        normale: Bei einer **ebenen** Auswahl ihre Normale. Dann bleiben nur Facetten, deren
            Normale in diese Richtung zeigt (Kosinus mindestens `NORMALEN_KOSINUS_MIN`). Ohne
            das nimmt das Band um die Ebene die Randstreifen der Nachbarflaechen mit: Ein Druck
            auf zwei Flaechen eines Quaders ergab am Netz um bis zu 12 % falsche Kraefte
            (Gesamtanalyse der Lastarten, 13.11.2026). Das Lager nutzt das nicht -- seine Regel
            ist gemessen (`RAND_TOLERANZ_MM`) und nimmt das Band.
        mit_vorzeichen: Ob die Normale nach aussen zeigen muss, wie die Auswahl sie angibt
            (Flaechendruck), oder ob die Richtung beider Seiten zaehlt (Kraft, Moment).

    Returns:
        Die Nummern der getroffenen Randfacetten.
    """
    if not float(toleranz_mm) >= 0.0:
        raise ValueError(f"Die Toleranz darf nicht negativ sein, angegeben ist {toleranz_mm}.")

    def trifft(mittelpunkte: np.ndarray) -> np.ndarray:
        return np.asarray(abstand(np.ascontiguousarray(mittelpunkte.T))) <= float(toleranz_mm)

    facetten = np.asarray(basis.mesh.facets_satisfying(trifft, boundaries_only=True))
    if normale is None or facetten.size == 0:
        return facetten
    richtung = np.asarray(normale, dtype=np.float64).ravel()
    richtung = richtung / np.linalg.norm(richtung)
    from skfem import FacetBasis

    rand = FacetBasis(basis.mesh, basis.elem, facets=facetten)
    nach_aussen = np.asarray(rand.normals, dtype=np.float64)[:, :, 0].T  # (Facetten, 3)
    kosinus = nach_aussen @ richtung
    gilt = (
        kosinus >= NORMALEN_KOSINUS_MIN
        if mit_vorzeichen
        else np.abs(kosinus) >= NORMALEN_KOSINUS_MIN
    )
    return facetten[gilt]


def _randmass(rand: FacetBasis) -> tuple[np.ndarray, np.ndarray, float, np.ndarray]:
    """Integrationspunkte, Gewichte, Flaeche und Flaechenschwerpunkt."""
    gewichte = np.asarray(rand.dx, dtype=np.float64)
    orte = np.asarray(rand.global_coordinates(), dtype=np.float64)
    punkte = orte.reshape(3, -1).T
    flach = gewichte.ravel()
    flaeche = float(flach.sum())
    if flaeche <= 0.0:
        raise ValueError(
            "Die Lastfläche hat den Flächeninhalt null. Wählen Sie eine Fläche für die "
            "Lasteinleitung."
        )
    return punkte, flach, flaeche, (punkte * flach[:, None]).sum(axis=0) / flaeche


def _pruefe_randresultierende(
    orte: np.ndarray,
    kraefte: np.ndarray,
    mitte: np.ndarray,
    kraft: np.ndarray,
    moment: np.ndarray,
) -> None:
    """Rechnet Resultierende und Moment der zusammengebauten Kraefte nach.

    Konzept: "Pruefung: Die Summe der Knotenkraefte und ihr Moment stimmen mit
    der Eingabe ueberein." Wie `fem.lasten.pruefe_resultierende`, nur um den
    **Flaechenschwerpunkt** statt um den Schwerpunkt der Knotenmenge: Auf
    Randflaechen ist das der Punkt, in dem die Last laut Konzept angreift.

    Die Probe ist exakt moeglich, weil die Ansatzfunktionen lineare Felder
    wiedergeben: Summe x_i * phi_i(x) ist x, also ist das Moment der
    Knotenkraefte genau das Integral der Traktion.
    """
    from voxwerk.fem.lasten import TOLERANZ, TOLERANZ_MOMENT

    ist_kraft = kraefte.sum(axis=0)
    massstab = max(float(np.linalg.norm(kraft)), 1.0)
    fehler = float(np.linalg.norm(ist_kraft - kraft)) / massstab
    if fehler > TOLERANZ:
        raise ValueError(
            f"Die Summe der Flächenlast stimmt nicht mit der Vorgabe überein: "
            f"{ist_kraft} statt {kraft} N (relative Abweichung {fehler:.2e})."
        )

    relativ = orte - mitte
    ist_moment = np.cross(relativ, kraefte).sum(axis=0)
    massstab_moment = max(
        float(np.linalg.norm(moment)),
        float(np.linalg.norm(kraft)) * float(np.abs(relativ).max()),
        1.0,
    )
    fehler_moment = float(np.linalg.norm(ist_moment - moment)) / massstab_moment
    if fehler_moment > TOLERANZ_MOMENT:
        raise ValueError(
            f"Das Moment der Flächenlast stimmt nicht mit der Vorgabe überein: "
            f"{ist_moment} statt {moment} Nmm (relative Abweichung "
            f"{fehler_moment:.2e}). Die Momentenformel ist exakt, solange die Fläche eben "
            "ist oder entlang der Momentenachse symmetrisch liegt. Hier ist beides nicht "
            "der Fall -- prüfe, ob die Auswahl die Fläche ringsum und über die ganze "
            "Länge trifft."
        )


def _ohne_restmoment(
    punkte: np.ndarray,
    traktion: np.ndarray,
    flaeche: np.ndarray,
    kosinus: np.ndarray,
    mitte: np.ndarray,
) -> np.ndarray:
    """Die Traktion, die das Restmoment einer Bolzenpressung um den Flächenschwerpunkt aufhebt.

    Die Kosinusverteilung wirkt nur auf die belastete Hälfte der Bohrung. Liegt die Fläche nicht
    exakt symmetrisch (jedes unregelmäßige Netz), geht ihre Wirkungslinie um Bruchteile eines
    Millimeters am Schwerpunkt vorbei, und die Probe auf das Moment bricht ab. Gemessen im
    Eichsatz (15.12.2026, Platte mit Bohrung, fTetWild-Netz): 5,7e-3 relativ, die Probe verlangt
    1e-6. Der Nachweis am Netz fiel damit bei **jeder** Bolzenpressung aus. Die Kraft wirkt laut
    Konzept im Schwerpunkt; ein Kräftepaar (`fem.lasten.kraeftepaar_feld`, exakt für jede
    Punktmenge) verschiebt sie dorthin, ohne die Summe zu ändern.

    **Nur auf der belasteten Hälfte:** Das Kräftepaar ist mit Kosinus mal Flächengewicht gewichtet,
    also null, wo der Bolzen nicht drückt. Ein Rest in der Größe der Rundung bleibt unangetastet.

    Args:
        punkte: Integrationspunkte, Form (n, 3).
        traktion: Die Kosinustraktion, Form (n, 3).
        flaeche: Flächengewicht je Punkt.
        kosinus: Das unnormierte Kosinusgewicht je Punkt (`fem.lasten.bolzengewicht`).
        mitte: Der Flächenschwerpunkt.
    """
    from voxwerk.fem.lasten import TOLERANZ, kraeftepaar_feld

    hebel = punkte - mitte
    rest = np.cross(hebel, traktion * flaeche[:, None]).sum(axis=0)
    massstab = float(np.linalg.norm((traktion * flaeche[:, None]).sum(axis=0)))
    massstab *= float(np.abs(hebel).max())
    if float(np.linalg.norm(rest)) <= TOLERANZ * max(massstab, 1e-300):
        return np.zeros_like(traktion)
    # kraeftepaar_feld liefert omega x r um den gewichteten Schwerpunkt; die Kraftdichte ist
    # Gewicht mal Feld, die Traktion also Kosinus mal Feld.
    feld = kraeftepaar_feld(punkte, -rest, gewichte=flaeche * kosinus)
    return kosinus[:, None] * feld


def _volumenlast(form: Any, basis: Basis) -> np.ndarray:
    """Eine Volumenlast blockweise integriert (`basisbloecke`), damit auch eine leichte Basis
    geht. Summe der Blöcke statt eines Durchgangs: gleich bis auf die Rundung."""
    gesamt = np.zeros(basis.N)
    for _teil, block in basisbloecke(basis, ZUSAMMENBAU_BLOCK):
        gesamt += np.asarray(form.assemble(block), dtype=np.float64)
    return gesamt


def schwerkraft_last(
    basis: Basis,
    dichte_t_mm3: float,
    richtung: Vektor3,
    beschleunigung_m_s2: float,
) -> np.ndarray:
    """Das tatsächliche Eigengewicht des Netzes als Last: Volumenintegral rho g v.

    Anders als im Voxelmodell (feste Last aus dem vollen Entwurfsraum) ist das Netz das fertige
    Teil; das Gewicht ist hier exakt. Einheiten: t/mm^3 * mm/s^2 = N/mm^3, integriert über mm^3
    ergibt N.

    Returns:
        Der Kraftvektor über alle Freiheitsgrade, in Newton.
    """
    from skfem import LinearForm

    from voxwerk.fem.lasten import M_ZU_MM

    r = np.asarray(richtung, dtype=np.float64).ravel()
    if r.size != 3 or not np.linalg.norm(r) > 0.0:
        raise ValueError(
            "Für die Schwerkraftrichtung sind drei endliche Komponenten erforderlich, "
            f"davon mindestens eine ungleich null. Eingabe: {r}."
        )
    if not (np.isfinite(beschleunigung_m_s2) and beschleunigung_m_s2 > 0.0):
        raise ValueError(
            f"Die Beschleunigung muss positiv sein, angegeben ist {beschleunigung_m_s2}."
        )
    f = dichte_t_mm3 * beschleunigung_m_s2 * M_ZU_MM * r / np.linalg.norm(r)

    @LinearForm
    def last(v, _w):
        return f[0] * v[0] + f[1] * v[1] + f[2] * v[2]

    return _volumenlast(last, basis)


def fliehkraft_last(
    basis: Basis,
    dichte_t_mm3: float,
    punkt_mm: Vektor3,
    richtung: Vektor3,
    drehzahl_u_min: float,
) -> np.ndarray:
    """Die tatsächliche Fliehkraft des Netzes als Last: Volumenintegral rho omega^2 r.

    Wie bei der Schwerkraft ist das Netz das fertige Teil, die Last also exakt (anders als die feste
    Last aus dem vollen Raum im Voxelmodell). `r` ist der senkrechte Abstandsvektor von der Achse.

    Returns:
        Der Kraftvektor über alle Freiheitsgrade, in Newton.

    Raises:
        ValueError: bei unbrauchbarer Drehzahl, Achse oder Dichte.
    """
    from skfem import LinearForm

    if not (np.isfinite(drehzahl_u_min) and drehzahl_u_min > 0.0):
        raise ValueError(
            f"Die Drehzahl muss positiv und endlich sein (Umdrehungen je Minute), angegeben ist "
            f"{drehzahl_u_min}."
        )
    d = np.asarray(richtung, dtype=np.float64).ravel()
    p = np.asarray(punkt_mm, dtype=np.float64).ravel()
    if d.size != 3 or p.size != 3 or not np.linalg.norm(d) > 0.0:
        raise ValueError(
            "Die Achse der Fliehkraft braucht einen Punkt und eine Richtung ungleich null."
        )
    if not (np.isfinite(dichte_t_mm3) and dichte_t_mm3 >= 0.0):
        raise ValueError(f"Die Dichte darf nicht negativ sein, angegeben ist {dichte_t_mm3}.")
    d = d / np.linalg.norm(d)
    faktor = float(dichte_t_mm3) * (2.0 * np.pi * float(drehzahl_u_min) / 60.0) ** 2

    @LinearForm
    def last(v, w):
        rel = [w.x[i] - p[i] for i in range(3)]
        anteil = rel[0] * d[0] + rel[1] * d[1] + rel[2] * d[2]
        return faktor * sum((rel[i] - anteil * d[i]) * v[i] for i in range(3))

    return _volumenlast(last, basis)


def druck_resultierende_facetten(
    basis: Basis, facetten: np.ndarray, druck_MPa: float
) -> np.ndarray:
    """Die Resultierende eines Flächendrucks auf Randfacetten des Netzes: F = -p * Summe A_i n_i.

    Wie `fem.lasten.druck_resultierende`, nur auf den Facetten des fertigen Netzes (Normale nach
    außen); beide benutzen `druckkraft_aus_flaechenvektor`.

    Raises:
        ValueError: ohne Facetten oder bei Flächen verschiedener Richtung.
    """
    from skfem import FacetBasis

    from voxwerk.fem.lasten import druckkraft_aus_flaechenvektor

    nummern = np.asarray(facetten, dtype=np.int64).ravel()
    if nummern.size == 0:
        raise ValueError(
            "Die Lastfläche trifft keine einzige Randfläche; ein Druck braucht eine Fläche."
        )
    rand = FacetBasis(basis.mesh, basis.elem, facets=nummern)
    dx = np.asarray(rand.dx, dtype=np.float64)
    normalen = np.asarray(rand.normals, dtype=np.float64)  # (3, Facetten, Integrationspunkte)
    flaechenvektor = (normalen * dx[None, :, :]).sum(axis=(1, 2))
    return druckkraft_aus_flaechenvektor(flaechenvektor, float(dx.sum()), druck_MPa)


def flaechenlast_aus_auswahl(
    basis: Basis,
    facetten: np.ndarray,
    *,
    kraft_N: Vektor3 = (0.0, 0.0, 0.0),
    moment_Nmm: Vektor3 = (0.0, 0.0, 0.0),
    verteilung: str = "gleichmaessig",
    achse: Vektor3 | None = None,
    angriffspunkt: Vektor3 | None = None,
) -> np.ndarray:
    """Kraft und Moment einer Auswahl als Last auf den Randflaechen.

    **Das Gegenstueck zu `fem.lasten.knotenkraefte`, fuer Tetraeder.** Dort
    bekommt jeder Knoten denselben Anteil; das ist auf dem Voxelgitter richtig
    und auf quadratischen Tetraedern falsch (siehe `flaechenlast`). Hier wird
    dieselbe Verteilung -- gleichmaessig, kosinusfoermig oder als Kraeftepaar
    -- als Traktionsfeld ueber die Flaeche integriert.

    **Dieselben Formeln wie auf Knoten.** Die Gewichte kommen aus
    `fem.lasten.bolzengewicht` und `fem.lasten.kraeftepaar_feld`; normiert wird
    hier nur anders, naemlich ueber das Flaechenintegral statt ueber die
    Summe. Zwei Herleitungen waeren zwei Gelegenheiten, sie verschieden falsch
    zu machen (Lektion 27).

    Args:
        basis: Die Ansatzfunktionen aus `baue_basis`.
        facetten: Die Randfacetten, meist aus `randfacetten_nahe`.
        kraft_N: Die Gesamtkraft, angreifend im Flaechenschwerpunkt.
        moment_Nmm: Das Moment um den Flaechenschwerpunkt.
        verteilung: "gleichmaessig" oder "bolzenpressung".
        achse: Die Bohrungsachse; nur fuer "bolzenpressung" noetig.
        angriffspunkt: Fernkraft: der Punkt, an dem die Kraft wirkt. Das Moment (Angriffspunkt -
            Flaechenschwerpunkt) x Kraft kommt zum Moment dazu.

    Returns:
        Der Kraftvektor ueber alle Freiheitsgrade, in Newton.

    Raises:
        ValueError: bei leerer Flaeche, fehlender Last, unbekannter Verteilung
            oder wenn die Probe auf Kraft und Moment nicht aufgeht.
    """
    from skfem import FacetBasis, LinearForm

    from voxwerk.fem.lasten import bolzengewicht, kraeftepaar_feld

    nummern = np.asarray(facetten, dtype=np.int64).ravel()
    if nummern.size == 0:
        raise ValueError(
            "Die Lastfläche trifft keine einzige Randfläche. Prüfe die Auswahl -- eine "
            "Last, die nirgends angreift, wird nicht stillschweigend übergangen."
        )
    kraft = np.asarray(kraft_N, dtype=np.float64).ravel()
    moment = np.asarray(moment_Nmm, dtype=np.float64).ravel()
    if kraft.size != 3 or moment.size != 3:
        raise ValueError("Kraft und Moment brauchen je drei Werte.")
    if not np.any(kraft) and not np.any(moment):
        raise ValueError(
            "Weder Kraft noch Moment sind angegeben. Eine Last ohne Betrag ergibt keine Rechnung."
        )

    rand = FacetBasis(basis.mesh, basis.elem, facets=nummern)
    punkte, gewichte, flaeche, mitte = _randmass(rand)
    if angriffspunkt is not None:
        moment = moment + np.cross(
            np.asarray(angriffspunkt, dtype=np.float64).ravel() - mitte, kraft
        )

    traktion = np.zeros_like(punkte)
    if np.any(kraft):
        if verteilung == "gleichmaessig":
            traktion = traktion + kraft / flaeche
        elif verteilung == "bolzenpressung":
            if achse is None:
                raise ValueError(
                    "Für die Bolzenpressung wird die Bohrungsachse gebraucht; es wurde "
                    "keine übergeben."
                )
            gewicht = bolzengewicht(punkte, kraft, achse, mitte=mitte)
            summe = float(np.sum(gewicht * gewichte))
            if summe < 1e-12:
                raise ValueError(
                    "Kein Stück der Fläche liegt auf der belasteten Hälfte der Bohrung. "
                    "Zeigt die Kraft in die erwartete Richtung?"
                )
            kosinus = np.outer(gewicht / summe, kraft)
            traktion = (
                traktion + kosinus + _ohne_restmoment(punkte, kosinus, gewichte, gewicht, mitte)
            )
        else:
            raise ValueError(
                f"Unbekannte Verteilung '{verteilung}'. Möglich sind 'gleichmaessig' und "
                "'bolzenpressung'."
            )

    if np.any(moment):
        traktion = traktion + kraeftepaar_feld(punkte, moment, gewichte=gewichte, mitte=mitte)

    # (Punkte, 3) zurueck auf die Form, die die Form erwartet: (3, Facetten,
    # Integrationspunkte).
    feld = np.ascontiguousarray(traktion.T).reshape(3, *rand.dx.shape)

    @LinearForm
    def last(v, _w):
        return feld[0] * v[0] + feld[1] * v[1] + feld[2] * v[2]

    vektor = np.asarray(last.assemble(rand), dtype=np.float64)

    orte = doflagen(basis)[::3]
    kraefte = np.column_stack([vektor[i::3] for i in range(3)])
    traegt = np.flatnonzero(np.any(kraefte != 0.0, axis=1))
    _pruefe_randresultierende(orte[traegt], kraefte[traegt], mitte, kraft, moment)
    return vektor


def loese_tetraeder_kontakt(
    basis: Basis,
    c_matrix: np.ndarray,
    gesperrte_dofs: np.ndarray,
    kraefte: Sequence[np.ndarray],
    kontakt: Any,
    loeser: str = "automatisch",
    federn: Any | None = None,
    anfaenge: Sequence[np.ndarray | None] | None = None,
    reaktionspunkte: np.ndarray | None = None,
) -> list[tuple[TetErgebnis, int, float]]:
    """Wie `loese_tetraeder_mehrere`, aber der Bolzen hält radial nur auf Druck (Weg B).

    Je Lastfall wird die Kontaktmenge nachgeführt, bis sie stillsteht (`fem/kontakt.gleiche_aus`);
    jede Lösung ist eine volle Rechnung mit den Sperren der Menge. Jede weitere Lösung beginnt
    bei der vorigen (nur der iterative Löser nutzt das; es spart CG-Schritte und ändert die
    Toleranz nicht). Die Steifigkeit wird je Lösung neu gebaut und nicht über die Mengen
    behalten: Sie läge sonst neben dem Aufbau des Mehrgitters, den `_loese_iterativ` gerade
    ohne sie hält. Gemessen am U-Halter 1,2 mm (442.550 Tetraeder, 10 Lösungen, 15.12.2026):
    ohne Start 1701 s und 8,2 GB Spitze, mit Start 1467 s und 8,3 GB, mit Start und einer
    gemeinsamen Matrix 1235 s, aber 10,1 GB. Die Reaktion an den Bolzenpunkten kommt aus
    ihren Zeilen der Matrix (`reaktionspunkte`).

    **Iterativ: grob nachführen, genau abschließen (16.12.2026).** Die Zwischenmengen rechnet
    CG nur bis `fem/kontakt.zwischentoleranz`; steht die Menge still, rechnet es dieselbe Menge
    mit dem schon gebauten AMG (`vorrat`) bis `ITERATIV_TOLERANZ` nach (`gleiche_aus`,
    `loese_grob`). Gemessen am U-Halter 1,2 mm (gespeichertes Netz, 10 Mengen): Lösen
    1108 auf 850 s ohne die Wiederverwendung, Auslastung relativ 3e-13 gleich, dieselben Mengen.
    Die direkten Löser rechnen jede Menge genau; dort wäre eine Nachrechnung verschenkt.

    Args:
        kontakt: Der `fem/kontakt.Bolzenkontakt` auf den Punkten des Netzes.
        anfaenge: Je Lastfall eine Anfangsmenge (etwa aus dem Voxelmodell) oder None für alle
            anliegend. Sie ändert nur die Zahl der Lösungen, nicht das Ergebnis.
        reaktionspunkte: Wenn angegeben, steht `TetErgebnis.reaktion` an diesen Punkten statt an
            denen des Bolzens.

    Returns:
        Je Lastfall das Ergebnis der stillstehenden Menge, die Zahl der Lösungen und der Zug in N,
        der noch am Bolzen hängt (`fem/kontakt.Ausgleich.zug_rest`, sonst 0).
    """
    from voxwerk.fem.kontakt import Kontaktzustand, gleiche_aus
    from voxwerk.fem.schraeg import freie_starrkoerperbewegung

    punkte = doflagen(basis)[::3]
    am_bolzen = np.asarray(kontakt.knoten, dtype=np.int64)
    # Jeder Punkt einmal: Die Rückdrehung der Reaktion zählte einen doppelten zweimal.
    weitere = am_bolzen if reaktionspunkte is None else np.asarray(reaktionspunkte, np.int64)
    gefragt = np.union1d(am_bolzen, weitere)
    bolzen_zeilen = np.searchsorted(gefragt, am_bolzen)
    gestuetzt = np.asarray(gesperrte_dofs, dtype=np.int64)
    if federn is not None:
        import scipy.sparse as sp_feder

        gestuetzt = np.union1d(gestuetzt, np.flatnonzero(sp_feder.csr_matrix(federn).diagonal()))

    def haelt(sperren) -> bool:
        return freie_starrkoerperbewegung(punkte, gestuetzt, sperren) is None

    iterativ = loeser == "iterativ"
    if loeser == "automatisch":
        try:
            import pypardiso  # noqa: F401
        except ImportError:
            iterativ = True

    ergebnisse: list[tuple[TetErgebnis, int, float]] = []
    for nummer, kraft in enumerate(kraefte):
        zuletzt: dict[str, TetErgebnis] = {}
        # Der Aufbau der letzten Menge; geleert, sobald eine andere Menge kommt, und damit
        # vor dem nächsten Aufbau (die Speicherspitze bleibt die einer Lösung).
        vorrat: dict[str, Any] = {}

        def loese(anliegend, start, toleranz=None, kraft=kraft, zuletzt=zuletzt, vorrat=vorrat):
            if "menge" in vorrat and not np.array_equal(vorrat["menge"], anliegend):
                vorrat.clear()
            ergebnis = loese_tetraeder_mehrere(
                basis,
                c_matrix,
                gesperrte_dofs,
                [kraft],
                loeser=loeser,
                federn=federn,
                schraeg=kontakt.sperren(anliegend),
                reaktionspunkte=gefragt,
                starts=[start],
                toleranz=toleranz,
                vorrat=vorrat if iterativ else None,
            )[0]
            if iterativ:
                vorrat["menge"] = np.array(anliegend, dtype=bool)
            zuletzt["ergebnis"] = ergebnis
            an_punkten = ergebnis.verschiebung.reshape(-1, 3)[kontakt.knoten]
            return ergebnis.verschiebung, Kontaktzustand(
                druck=np.einsum("mi,mi->m", ergebnis.reaktion[bolzen_zeilen], kontakt.radial),
                abstand=np.einsum("mi,mi->m", an_punkten, kontakt.radial),
            )

        anfang = None if anfaenge is None else anfaenge[nummer]
        if anfang is not None and not haelt(kontakt.sperren(anfang)):
            anfang = None
        try:
            ausgleich = gleiche_aus(
                kontakt,
                loese,
                anfang,
                haelt,
                loese_grob=loese if iterativ else None,
            )
        finally:
            vorrat.clear()
        fertig = zuletzt["ergebnis"]
        assert fertig.reaktion is not None
        fertig = replace(
            fertig,
            reaktion=fertig.reaktion[np.searchsorted(gefragt, weitere)],
            anliegend=np.array(ausgleich.anliegend, dtype=bool),
        )
        ergebnisse.append((fertig, ausgleich.loesungen, ausgleich.zug_rest))
    return ergebnisse
