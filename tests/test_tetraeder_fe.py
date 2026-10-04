"""Tests des Nachweisrechners auf Tetraedern.

Konzept, M3: "Kragbalken in CalculiX gegen das eigene FE."

Seit der Entscheidung zu OP-7 ist **scikit-fem auf Tetraedern** der
Normalweg des Nachweises und CalculiX die zusaetzliche, unabhaengige
Gegenprobe. Dieser Rechner muss also selbst genauer sein als das
Hexaedermodell der Optimierung -- sonst zeigt er dessen Fehler nicht.

Geprueft wird gegen Groessen, die unabhaengig feststehen:

- einachsiger Zug gegen die Elastizitaetsmoduln E1 und E3 des Werkstoffs,
- die Querkontraktion gegen nu,
- der Kragbalken gegen die Timoshenko-Loesung,
- Starrkoerperbewegungen gegen den Nullraum der Steifigkeitsmatrix.

Die Abweichungen beim Kragbalken sind in `docs/befunde.md` schon gemessen:
P2 liegt bei 351 Freiheitsgraden -4,07 % unter Timoshenko, P1 dagegen
-49,49 %.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("skfem")

from strukturoptimierer.material import (  # noqa: E402
    OrthotropeKennwerte,
    steifigkeit,
)
from strukturoptimierer.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    dof_richtungen,
    doflagen,
    flaechenlast,
    freiheitsgrade_in,
    loese_tetraeder,
    quadernetz,
    steifigkeitsmatrix,
)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
ISOTROP = OrthotropeKennwerte(
    E1_MPa=3000.0, E3_MPa=3000.0, nu12=0.33, nu13=0.33, G13_MPa=3000.0 / (2 * 1.33)
)


def zugversuch(kennwerte: OrthotropeKennwerte, richtung: int, teilung: int = 2):
    """Einachsiger Zug an einem Wuerfel; gibt den gemessenen Modul zurueck.

    Gelagert wird so wenig wie moeglich: die Stirnflaeche nur in Zugrichtung,
    dazu zwei Punkte gegen Starrkoerperbewegung quer dazu. Eine voll
    eingespannte Stirnflaeche wuerde die Querkontraktion behindern und einen
    zu hohen Modul vortaeuschen.

    Die Last ist eine echte **Flaechenlast**. Gleich grosse Knotenkraefte
    waeren bei quadratischen Tetraedern falsch -- Eck- und Seitenmittenknoten
    tragen verschiedene Anteile. Der erste Anlauf mass damit 2887 statt
    3000 MPa, also 4 % daneben.
    """
    kante, zugspannung = 10.0, 10.0
    knoten, tets = quadernetz((kante, kante, kante), teilung)
    basis = baue_basis(knoten, tets, ordnung=2)
    punkte = doflagen(basis)

    quer = [i for i in range(3) if i != richtung]
    unten = punkte[:, richtung] < 1e-9
    oben = punkte[:, richtung] > kante - 1e-9

    gesperrt = [freiheitsgrade_in(basis, unten, (richtung,))]
    # Ein Punkt gegen Verschieben quer zur Zugrichtung ...
    ecke = np.all(np.abs(punkte) < 1e-9, axis=1)
    gesperrt.append(freiheitsgrade_in(basis, ecke, tuple(quer)))
    # ... ein zweiter gegen Drehen um die Zugachse.
    zweiter = (
        (punkte[:, richtung] < 1e-9)
        & (np.abs(punkte[:, quer[0]]) < 1e-9)
        & (punkte[:, quer[1]] > kante - 1e-9)
    )
    gesperrt.append(freiheitsgrade_in(basis, zweiter, (quer[0],)))
    gesperrt = np.unique(np.concatenate(gesperrt))

    spannung = [0.0, 0.0, 0.0]
    spannung[richtung] = zugspannung
    kraft = flaechenlast(basis, lambda x, r=richtung: x[r] > kante - 1e-9, spannung)

    ergebnis = loese_tetraeder(basis, steifigkeit(kennwerte), gesperrt, kraft)
    verlaengerung = float(ergebnis.verschiebung[freiheitsgrade_in(basis, oben, (richtung,))].mean())
    # Die Querverschiebung wird an der gegenueberliegenden Seitenflaeche
    # abgelesen, nicht gemittelt: Ihr Nullpunkt liegt an der gelagerten Kante
    # bei quer = 0, also waechst sie linear bis quer = kante. Ein Mittelwert
    # ueber die Flaeche ergaebe genau die Haelfte -- der erste Anlauf mass so
    # eine Querkontraktion von 0,18 statt 0,36.
    seite = punkte[:, quer[0]] > kante - 1e-9
    querdehnung = float(ergebnis.verschiebung[freiheitsgrade_in(basis, seite, (quer[0],))].mean())
    return zugspannung / (verlaengerung / kante), ergebnis, querdehnung


class TestZugversuch:
    """Einachsiger Zug gegen die Kennwerte des Werkstoffs."""

    def test_isotroper_wuerfel_gibt_seinen_modul_zurueck(self):
        modul, _ergebnis, _quer = zugversuch(ISOTROP, richtung=0)
        assert modul == pytest.approx(3000.0, rel=1e-6)

    def test_zug_in_eins_richtung_gibt_e1(self):
        """Die Richtungen 1 und 2 liegen in der Schichtebene."""
        modul, _ergebnis, _quer = zugversuch(PLA, richtung=0)
        assert modul == pytest.approx(PLA.E1_MPa, rel=1e-6)

    def test_zug_in_druckrichtung_gibt_e3(self):
        """Richtung 3 ist die Druckrichtung, senkrecht zu den Schichten."""
        modul, _ergebnis, _quer = zugversuch(PLA, richtung=2)
        assert modul == pytest.approx(PLA.E3_MPa, rel=1e-6)

    def test_querkontraktion_stimmt(self):
        """Zug in 1, Querdehnung in 2: das Verhaeltnis ist nu12."""
        kante, zugspannung = 10.0, 10.0
        modul, _ergebnis, quer = zugversuch(PLA, richtung=0)
        laengsdehnung = zugspannung / modul
        gemessen = -(quer / kante) / laengsdehnung
        assert gemessen == pytest.approx(PLA.nu12, rel=1e-6)

    def test_feineres_netz_aendert_nichts(self):
        """Bei gleichfoermiger Spannung rechnet jedes brauchbare Element exakt."""
        grob, _e1, _q1 = zugversuch(PLA, richtung=0, teilung=2)
        fein, _e2, _q2 = zugversuch(PLA, richtung=0, teilung=3)
        assert grob == pytest.approx(fein, rel=1e-6)


class TestKragbalken:
    """Konzept, M3: Kragbalken gegen die Balkentheorie.

    Die Timoshenko-Loesung steht in `docs/befunde.md`: 2,522057 mm fuer einen
    Balken 60 x 10 x 10 mm aus E = 3500 MPa unter F = 100 N.
    """

    LAENGE, QUERSCHNITT = 60.0, 10.0
    E, KRAFT, NU = 3500.0, 100.0, 0.30

    def timoshenko_mm(self) -> float:
        """Durchbiegung mit Schubanteil, hergeleitet statt abgeschrieben."""
        laenge, hoehe = self.LAENGE, self.QUERSCHNITT
        flaechentraegheit = hoehe**4 / 12.0
        biegung = self.KRAFT * laenge**3 / (3.0 * self.E * flaechentraegheit)
        # Schubanteil fuer den Rechteckquerschnitt: 3 F L / (2 G A) mit dem
        # Schubkorrekturfaktor 5/6, also 1,2 statt 1,5 im Zaehler.
        schub_modul = self.E / (2.0 * (1.0 + self.NU))
        schub = 1.2 * self.KRAFT * laenge / (schub_modul * hoehe**2)
        return biegung + schub

    def rechne(self, teilung: int, ordnung: int):
        werkstoff = OrthotropeKennwerte(
            E1_MPa=self.E,
            E3_MPa=self.E,
            nu12=self.NU,
            nu13=self.NU,
            G13_MPa=self.E / (2 * (1 + self.NU)),
        )
        knoten, tets = quadernetz(
            (self.LAENGE, self.QUERSCHNITT, self.QUERSCHNITT),
            (teilung * 6, teilung, teilung),
        )
        basis = baue_basis(knoten, tets, ordnung=ordnung)
        punkte = doflagen(basis)
        eingespannt = freiheitsgrade_in(basis, punkte[:, 0] < 1e-9, (0, 1, 2))
        lastflaeche = punkte[:, 0] > self.LAENGE - 1e-9
        lastdofs = freiheitsgrade_in(basis, lastflaeche, (1,))
        kraft = np.zeros(basis.N)
        kraft[lastdofs] = -self.KRAFT / lastdofs.size
        ergebnis = loese_tetraeder(basis, steifigkeit(werkstoff), eingespannt, kraft)
        durchbiegung = -float(ergebnis.verschiebung[lastdofs].mean())
        return durchbiegung, ergebnis

    def test_die_timoshenko_loesung_stimmt_mit_dem_befund(self):
        """Der Bezugswert selbst, gegen die Zahl in docs/befunde.md."""
        assert self.timoshenko_mm() == pytest.approx(2.522057, abs=1e-6)

    def test_quadratische_tetraeder_treffen_den_balken(self):
        soll = self.timoshenko_mm()
        durchbiegung, ergebnis = self.rechne(teilung=2, ordnung=2)
        abweichung = durchbiegung / soll - 1.0
        # Gemessen in docs/befunde.md: bei wenigen tausend Freiheitsgraden
        # liegt P2 wenige Prozent unter der Balkentheorie, weil die
        # eingespannte Stirnflaeche die Verwoelbung behindert.
        assert -0.08 < abweichung < 0.0, f"{abweichung:+.2%} bei {ergebnis.ndof} dof"

    def test_p2_ist_deutlich_genauer_als_p1(self):
        """Konzept-Warnung: lineare Tetraeder versteifen (Locking).

        Gemessen in docs/befunde.md: P1 liegt bei gleicher Netzteilung
        vielfach weiter daneben als P2. Das ist der Grund, warum der Nachweis
        mit P2 rechnet.
        """
        soll = self.timoshenko_mm()
        p1, _ = self.rechne(teilung=2, ordnung=1)
        p2, _ = self.rechne(teilung=2, ordnung=2)
        assert abs(p1 / soll - 1.0) > 3.0 * abs(p2 / soll - 1.0)
        assert p1 < p2 < soll  # beide zu steif, P1 deutlich mehr

    def test_feineres_netz_kommt_naeher(self):
        soll = self.timoshenko_mm()
        grob, _ = self.rechne(teilung=1, ordnung=2)
        fein, _ = self.rechne(teilung=2, ordnung=2)
        assert abs(fein / soll - 1.0) < abs(grob / soll - 1.0)


class TestSteifigkeitsmatrix:
    """Eigenschaften, die jede richtige Steifigkeitsmatrix hat."""

    def matrix(self):
        knoten, tets = quadernetz((2.0, 1.0, 1.0), 1)
        basis = baue_basis(knoten, tets, ordnung=2)
        return basis, steifigkeitsmatrix(basis, steifigkeit(PLA))

    def test_symmetrisch(self):
        _basis, k = self.matrix()
        assert abs(k - k.T).max() < 1e-9 * abs(k).max()

    def test_starrkoerperbewegungen_liegen_im_nullraum(self):
        """Drei Verschiebungen und drei Drehungen erzeugen keine Energie."""
        basis, k = self.matrix()
        punkte, richtungen = doflagen(basis), dof_richtungen(basis)
        bezug = abs(k).max()
        moden = []
        for achse in range(3):
            v = np.zeros(basis.N)
            v[richtungen == achse] = 1.0
            moden.append(v)
        for a, b in ((0, 1), (1, 2), (0, 2)):
            v = np.zeros(basis.N)
            v[richtungen == a] = -punkte[richtungen == a, b]
            v[richtungen == b] = punkte[richtungen == b, a]
            moden.append(v)
        for i, v in enumerate(moden):
            energie = float(v @ (k @ v))
            assert abs(energie) < 1e-8 * bezug * float(v @ v), f"Mode {i}"

    def test_positiv_definit_nach_dem_lagern(self):
        basis, k = self.matrix()
        punkte = doflagen(basis)
        gesperrt = freiheitsgrade_in(basis, punkte[:, 0] < 1e-9, (0, 1, 2))
        frei = np.setdiff1d(np.arange(basis.N), gesperrt)
        teil = k[frei][:, frei].toarray()
        assert np.linalg.eigvalsh(teil).min() > 0.0


class TestFehlerbehandlung:
    def test_falsche_knotenform_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Form"):
            baue_basis(np.zeros((4, 2)), np.array([[0, 1, 2, 3]]))

    def test_falsche_elementform_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Form"):
            baue_basis(np.eye(4, 3), np.array([[0, 1, 2]]))

    def test_unbekannte_ordnung_wird_abgelehnt(self):
        knoten, tets = quadernetz((1.0, 1.0, 1.0), 1)
        with pytest.raises(ValueError, match="Ordnung"):
            baue_basis(knoten, tets, ordnung=3)

    def test_ohne_lagerung_wird_gemeldet(self):
        """Ein ungelagertes Modell hat keine eindeutige Loesung."""
        knoten, tets = quadernetz((1.0, 1.0, 1.0), 1)
        basis = baue_basis(knoten, tets)
        with pytest.raises(ValueError, match="Lager"):
            loese_tetraeder(basis, steifigkeit(PLA), np.array([], dtype=int), np.zeros(basis.N))

    def test_lastvektor_falscher_laenge_wird_abgelehnt(self):
        knoten, tets = quadernetz((1.0, 1.0, 1.0), 1)
        basis = baue_basis(knoten, tets)
        with pytest.raises(ValueError, match="Form"):
            loese_tetraeder(basis, steifigkeit(PLA), np.array([0, 1, 2]), np.zeros(5))


class TestQuadernetz:
    def test_das_netz_fuellt_den_quader(self):
        knoten, tets = quadernetz((3.0, 2.0, 1.0), 2)
        assert knoten.min(axis=0) == pytest.approx([0.0, 0.0, 0.0])
        assert knoten.max(axis=0) == pytest.approx([3.0, 2.0, 1.0])
        from strukturoptimierer.validation.gmsh import tetraedervolumen

        assert tetraedervolumen(knoten, tets).sum() == pytest.approx(6.0, rel=1e-12)

    def test_teilung_je_richtung(self):
        knoten, _tets = quadernetz((4.0, 2.0, 1.0), (4, 2, 1))
        assert len(np.unique(knoten[:, 0])) == 5
        assert len(np.unique(knoten[:, 2])) == 2
