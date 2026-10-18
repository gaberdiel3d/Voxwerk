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

from dataclasses import dataclass

import numpy as np

# Voigt-Reihenfolge des Projekts. Die Eintraege 3 bis 5 sind Schubanteile und
# gehen mit dem Faktor zwei ein (technische Schubverzerrung).
_VOIGT = ((0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1))
_SCHUB_AB = 3


@dataclass(frozen=True)
class TetErgebnis:
    """Was eine Nachweisrechnung liefert."""

    verschiebung: np.ndarray
    nachgiebigkeit: float
    ndof: int
    anzahl_tetraeder: int


def quadernetz(abmessungen_mm, teilung) -> tuple[np.ndarray, np.ndarray]:
    """Ein Tetraedernetz fuer einen achsparallelen Quader ab dem Ursprung.

    Gebraucht fuer Pruefrechnungen mit bekanntem Ergebnis -- fuer echte
    Bauteile kommt das Netz von Gmsh.

    Args:
        abmessungen_mm: Kantenlaengen (x, y, z).
        teilung: Elemente je Richtung, als eine Zahl oder als Dreiergruppe.
    """
    from skfem import MeshTet

    masse = np.asarray(abmessungen_mm, dtype=np.float64)
    if masse.shape != (3,) or np.any(masse <= 0.0):
        raise ValueError(f"Die Abmessungen muessen drei positive Zahlen sein: {abmessungen_mm}")
    zahlen = (teilung, teilung, teilung) if np.isscalar(teilung) else tuple(teilung)
    if len(zahlen) != 3 or any(int(n) < 1 for n in zahlen):
        raise ValueError(f"Die Teilung muss je Richtung mindestens 1 sein: {teilung}")
    achsen = [np.linspace(0.0, masse[i], int(zahlen[i]) + 1) for i in range(3)]
    netz = MeshTet.init_tensor(*achsen)
    return np.ascontiguousarray(netz.p.T), np.ascontiguousarray(netz.t.T)


def baue_basis(knoten: np.ndarray, tetraeder: np.ndarray, ordnung: int = 2):
    """Baut die Ansatzfunktionen fuer ein Tetraedernetz.

    Args:
        knoten: Knotenkoordinaten in mm, Form (n, 3).
        tetraeder: Elementverweise, Form (m, 4), nullbasiert.
        ordnung: 1 oder 2. Fuer den Nachweis ist 2 der Normalfall; 1 ist nur
            zum Vergleich da und laut Messung unbrauchbar genau.
    """
    from skfem import Basis, ElementTetP1, ElementTetP2, ElementVector, MeshTet

    punkte = np.asarray(knoten, dtype=np.float64)
    elemente = np.asarray(tetraeder, dtype=np.int64)
    if punkte.ndim != 2 or punkte.shape[1] != 3:
        raise ValueError(f"Die Knoten muessen die Form (n, 3) haben, angegeben ist {punkte.shape}.")
    if elemente.ndim != 2 or elemente.shape[1] != 4:
        raise ValueError(
            f"Die Tetraeder muessen die Form (m, 4) haben, angegeben ist {elemente.shape}."
        )
    if ordnung not in (1, 2):
        raise ValueError(f"Die Ordnung muss 1 oder 2 sein, angegeben ist {ordnung}.")

    netz = MeshTet(punkte.T, elemente.T)
    element = ElementTetP1() if ordnung == 1 else ElementTetP2()
    return Basis(netz, ElementVector(element))


def doflagen(basis) -> np.ndarray:
    """Der Ort jedes Freiheitsgrads, Form (N, 3)."""
    return np.ascontiguousarray(basis.doflocs.T)


def dof_richtungen(basis) -> np.ndarray:
    """Die Richtung jedes Freiheitsgrads: 0 = x, 1 = y, 2 = z.

    `ElementVector` legt die Freiheitsgrade je Punkt hintereinander, also
    x, y, z, x, y, z und so fort.
    """
    return np.arange(basis.N) % 3


def freiheitsgrade_in(basis, maske: np.ndarray, richtungen=(0, 1, 2)) -> np.ndarray:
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


def flaechenlast(basis, trifft, spannung_mpa) -> np.ndarray:
    """Knotenkraefte aus einer gleichmaessigen Flaechenlast.

    **Warum nicht einfach gleich grosse Knotenkraefte.** Bei quadratischen
    Tetraedern ist die Last nicht gleichmaessig auf die Knoten einer Flaeche
    zu verteilen: Eck- und Seitenmittenknoten tragen verschiedene Anteile,
    und bei P2 sind die Anteile der Eckknoten sogar negativ. Gleich grosse
    Kraefte ergeben deshalb keinen gleichfoermigen Spannungszustand -- im
    Zugversuch kam damit ein Modul von 2887 statt 3000 MPa heraus, also 4 %
    daneben. Richtig ist das Integral der Last ueber die Flaeche, und genau
    das rechnet diese Funktion.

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
    facetten = basis.mesh.facets_satisfying(trifft)
    if facetten.size == 0:
        raise ValueError(
            "Die Lastflaeche trifft keine einzige Randflaeche. Pruefe die Auswahl -- eine "
            "Last, die nirgends angreift, wird nicht stillschweigend uebergangen."
        )
    rand = FacetBasis(basis.mesh, basis.elem, facets=facetten)

    @LinearForm
    def last(v, _w):
        return t[0] * v[0] + t[1] * v[1] + t[2] * v[2]

    return last.assemble(rand)


def steifigkeitsmatrix(basis, c_matrix: np.ndarray):
    """Baut die Steifigkeitsmatrix fuer die angegebene Konstitutivmatrix.

    Die Energie ist das Integral von eps(u)^T C eps(v) ueber das Bauteil, mit
    eps in der Voigt-Reihenfolge des Projekts.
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

    return form.assemble(basis)


def loese_tetraeder(
    basis, c_matrix: np.ndarray, gesperrte_dofs: np.ndarray, kraft: np.ndarray
) -> TetErgebnis:
    """Loest das Gleichgewicht und gibt Verschiebung und Nachgiebigkeit zurueck.

    Args:
        basis: Die Ansatzfunktionen aus `baue_basis`.
        c_matrix: Die Konstitutivmatrix, 6x6 in Voigt-Reihenfolge.
        gesperrte_dofs: Die festgehaltenen Freiheitsgrade.
        kraft: Knotenkraefte ueber alle Freiheitsgrade.

    Raises:
        ValueError: wenn gar nichts gelagert ist oder der Kraftvektor nicht
            passt. Ein ungelagertes Modell hat keine eindeutige Loesung; das
            stillschweigend zu uebergehen waere schlimmer als ein Abbruch.
    """
    from skfem import condense, solve

    gesperrt = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64))
    if gesperrt.size == 0:
        raise ValueError(
            "Es ist kein Lager gesetzt. Ohne Lagerung ist das Gleichgewicht nicht "
            "eindeutig loesbar -- das Bauteil koennte sich frei bewegen."
        )
    f = np.asarray(kraft, dtype=np.float64)
    if f.shape != (basis.N,):
        raise ValueError(
            f"Der Kraftvektor muss die Form ({basis.N},) haben, angegeben ist {f.shape}."
        )

    k = steifigkeitsmatrix(basis, c_matrix)
    u = solve(*condense(k, f, D=gesperrt))
    return TetErgebnis(
        verschiebung=u,
        nachgiebigkeit=float(f @ u),
        ndof=int(basis.N),
        anzahl_tetraeder=int(basis.mesh.t.shape[1]),
    )


def tetspannungen(basis, verschiebung: np.ndarray, c_matrix: np.ndarray) -> np.ndarray:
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
    from skfem.helpers import sym_grad

    c = np.asarray(c_matrix, dtype=np.float64)
    if c.shape != (6, 6):
        raise ValueError(f"Die Konstitutivmatrix muss 6x6 sein, angegeben ist {c.shape}.")
    u = np.asarray(verschiebung, dtype=np.float64)
    if u.shape != (basis.N,):
        raise ValueError(
            f"Die Verschiebung braucht einen Wert je Freiheitsgrad ({basis.N}), angegeben "
            f"sind {u.shape}."
        )

    # `interpolate` liefert die Loesung an den Integrationspunkten; `sym_grad`
    # daraus den symmetrischen Gradienten, also den Dehnungstensor.
    eps = sym_grad(basis.interpolate(u))
    # Dieselbe Umrechnung wie in `steifigkeitsmatrix`: Faktor 2 auf die
    # Schubanteile, damit die Ingenieursscherung herauskommt.
    dehnung = np.stack(
        [(2.0 if k >= _SCHUB_AB else 1.0) * eps[i, j] for k, (i, j) in enumerate(_VOIGT)]
    )
    # (6, Elemente, Integrationspunkte) -> ueber die Punkte mitteln -> (6, n)
    je_element = dehnung.mean(axis=2)
    return (c @ je_element).T
