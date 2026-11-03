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

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:  # pragma: no cover -- nur fuer die Typpruefung
    # **Nicht zur Laufzeit.** scikit-fem wird erst in den Funktionen
    # geladen, damit die Engine ohne es lauffaehig bleibt; eine Einfuhr
    # hier oben haette das zunichtegemacht.
    from skfem import Basis, FacetBasis

from strukturoptimierer.fem.lasten import Vektor3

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
) -> Basis:
    """Baut die Ansatzfunktionen fuer ein Tetraedernetz.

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
    return Basis(netz, ElementVector(element), intorder=quadraturgrad)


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


def steifigkeitsmatrix(basis: Basis, c_matrix: np.ndarray) -> Any:
    """Baut die Steifigkeitsmatrix fuer die angegebene Konstitutivmatrix.

    Die Energie ist das Integral von eps(u)^T C eps(v) ueber das Bauteil, mit
    eps in der Voigt-Reihenfolge des Projekts. Zusammengebaut wird mit
    `ZUSAMMENBAU_FAEDEN` Faeden; das aendert kein Bit.
    """
    form = steifigkeitsform(c_matrix)
    form.nthreads = ZUSAMMENBAU_FAEDEN
    return form.assemble(basis)


def steifigkeitsform(c_matrix: np.ndarray) -> Any:
    """Die Bilinearform der Steifigkeit, noch nicht auf ein Netz angewandt.

    Als eigene Funktion, weil der Tetraeder-Operator der Optimierung
    (`fem/tetoperator.py`) die **Elementmatrizen** braucht und nicht die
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
) -> TetErgebnis:
    """Loest das Gleichgewicht und gibt Verschiebung und Nachgiebigkeit zurueck.

    Args:
        basis: Die Ansatzfunktionen aus `baue_basis`.
        c_matrix: Die Konstitutivmatrix, 6x6 in Voigt-Reihenfolge.
        gesperrte_dofs: Die festgehaltenen Freiheitsgrade.
        kraft: Knotenkraefte ueber alle Freiheitsgrade.
        loeser: `automatisch` nutzt PARDISO, wenn vorhanden, sonst SuperLU.
            `pardiso` erzwingt PARDISO, `superlu` erzwingt den bisherigen Weg.

    Raises:
        ValueError: wenn gar nichts gelagert ist oder der Kraftvektor nicht
            passt. Ein ungelagertes Modell hat keine eindeutige Loesung; das
            stillschweigend zu uebergehen waere schlimmer als ein Abbruch.
        RuntimeError: wenn PARDISO erzwungen wird, aber nicht installiert ist.
    """
    from skfem import condense, solve

    if loeser not in ("automatisch", "pardiso", "superlu"):
        raise ValueError(f"Unbekannter Löser '{loeser}'.")
    gesperrt = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64))
    if gesperrt.size == 0:
        raise ValueError(
            "Es ist kein Lager gesetzt. Ohne Lagerung ist das Gleichgewicht nicht "
            "eindeutig lösbar -- das Bauteil könnte sich frei bewegen."
        )
    f = np.asarray(kraft, dtype=np.float64)
    if f.shape != (basis.N,):
        raise ValueError(
            f"Der Kraftvektor muss die Form ({basis.N},) haben, angegeben ist {f.shape}."
        )

    k = steifigkeitsmatrix(basis, c_matrix)
    pardiso = None
    if loeser != "superlu":
        try:
            import pypardiso as pardiso
        except ImportError as fehler:
            if loeser == "pardiso":
                raise RuntimeError(
                    "PARDISO wurde ausgewählt, ist aber nicht installiert. "
                    "Installiere `pypardiso` mit seiner MKL oder wähle `superlu`."
                ) from fehler
    if pardiso is None:
        u = solve(*condense(k, f, D=gesperrt))
    else:
        import scipy.sparse as sp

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
        frei = np.setdiff1d(np.arange(basis.N), gesperrt)
        oben = sp.triu(k[frei][:, frei], format="csr")
        del k
        zerlegung = pardiso.PyPardisoSolver(mtype=2)
        u = np.zeros(basis.N)
        try:
            u[frei] = np.ravel(zerlegung.solve(oben, f[frei]))
        finally:
            zerlegung.free_memory(everything=True)
    return TetErgebnis(
        verschiebung=u,
        nachgiebigkeit=float(f @ u),
        ndof=int(basis.N),
        anzahl_tetraeder=int(basis.mesh.t.shape[1]),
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


# --------------------------------------------------------------------------- #
# Lasteinleitung aus einer Auswahl des Projekts
# --------------------------------------------------------------------------- #


def randfacetten_nahe(
    basis: Basis,
    abstand: Callable[[np.ndarray], np.ndarray],
    toleranz_mm: float,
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

    Returns:
        Die Nummern der getroffenen Randfacetten.
    """
    if not float(toleranz_mm) >= 0.0:
        raise ValueError(f"Die Toleranz darf nicht negativ sein, angegeben ist {toleranz_mm}.")

    def trifft(mittelpunkte: np.ndarray) -> np.ndarray:
        return np.asarray(abstand(np.ascontiguousarray(mittelpunkte.T))) <= float(toleranz_mm)

    return basis.mesh.facets_satisfying(trifft, boundaries_only=True)


def _randmass(rand: FacetBasis) -> tuple[np.ndarray, np.ndarray, float, np.ndarray]:
    """Integrationspunkte, Gewichte, Flaeche und Flaechenschwerpunkt."""
    gewichte = np.asarray(rand.dx, dtype=np.float64)
    orte = np.asarray(rand.global_coordinates(), dtype=np.float64)
    punkte = orte.reshape(3, -1).T
    flach = gewichte.ravel()
    flaeche = float(flach.sum())
    if flaeche <= 0.0:
        raise ValueError("Die Lastfläche hat keinen Inhalt; darauf lässt sich nichts verteilen.")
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
    from strukturoptimierer.fem.lasten import TOLERANZ, TOLERANZ_MOMENT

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


def flaechenlast_aus_auswahl(
    basis: Basis,
    facetten: np.ndarray,
    *,
    kraft_N: Vektor3 = (0.0, 0.0, 0.0),
    moment_Nmm: Vektor3 = (0.0, 0.0, 0.0),
    verteilung: str = "gleichmaessig",
    achse: Vektor3 | None = None,
) -> np.ndarray:
    """Kraft und Moment einer Auswahl als Last auf den Randflaechen.

    **Das Gegenstueck zu `fem.lasten.knotenkraefte`, fuer Tetraeder.** Dort
    bekommt jeder Knoten denselben Anteil; das ist auf dem Voxelgitter richtig
    und auf quadratischen Tetraedern falsch (siehe `flaechenlast`). Hier wird
    dieselbe Verteilung -- gleichmaessig, kosinusfoermig oder als Kraeftepaar
    -- als Traktionsfeld ueber die Flaeche integriert.

    **Dieselben Formeln wie auf Knoten.** Die Gewichte kommen aus
    `fem.lasten.bolzengewicht` und `fem.lasten.momentenfeld`; normiert wird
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

    Returns:
        Der Kraftvektor ueber alle Freiheitsgrade, in Newton.

    Raises:
        ValueError: bei leerer Flaeche, fehlender Last, unbekannter Verteilung
            oder wenn die Probe auf Kraft und Moment nicht aufgeht.
    """
    from skfem import FacetBasis, LinearForm

    from strukturoptimierer.fem.lasten import bolzengewicht, momentenfeld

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
            traktion = traktion + np.outer(gewicht / summe, kraft)
        else:
            raise ValueError(
                f"Unbekannte Verteilung '{verteilung}'. Möglich sind 'gleichmaessig' und "
                "'bolzenpressung'."
            )

    if np.any(moment):
        kreuz, hebel = momentenfeld(punkte, moment, mitte=mitte)
        nenner = float(np.sum(hebel * gewichte))
        if nenner < 1e-15:
            raise ValueError(
                "Die ganze Lastfläche liegt auf der Momentenachse. Ein Moment lässt sich "
                "darauf nicht als Kräftepaar verteilen -- die Auswahl braucht Ausdehnung "
                "quer zur Achse."
            )
        traktion = traktion + (float(np.linalg.norm(moment)) / nenner) * kreuz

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
