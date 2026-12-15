# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

from hilfen import zugversuch  # noqa: E402

from voxwerk.material import (  # noqa: E402
    OrthotropeKennwerte,
    steifigkeit,
)
from voxwerk.validation.tetraeder_fe import (  # noqa: E402
    baue_basis,
    dof_richtungen,
    doflagen,
    freiheitsgrade_in,
    loese_tetraeder,
    quadernetz,
    steifigkeitsmatrix,
)

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
ISOTROP = OrthotropeKennwerte(
    E1_MPa=3000.0, E3_MPa=3000.0, nu12=0.33, nu13=0.33, G13_MPa=3000.0 / (2 * 1.33)
)


class TestZugversuch:
    """Einachsiger Zug gegen die Kennwerte des Werkstoffs."""

    def test_isotroper_wuerfel_gibt_seinen_modul_zurueck(self):
        modul = zugversuch(ISOTROP, richtung=0).modul
        assert modul == pytest.approx(3000.0, rel=1e-6)

    def test_zug_in_eins_richtung_gibt_e1(self):
        """Die Richtungen 1 und 2 liegen in der Schichtebene."""
        modul = zugversuch(PLA, richtung=0).modul
        assert modul == pytest.approx(PLA.E1_MPa, rel=1e-6)

    def test_zug_in_druckrichtung_gibt_e3(self):
        """Richtung 3 ist die Druckrichtung, senkrecht zu den Schichten."""
        modul = zugversuch(PLA, richtung=2).modul
        assert modul == pytest.approx(PLA.E3_MPa, rel=1e-6)

    def test_querkontraktion_stimmt(self):
        """Zug in 1, Querdehnung in 2: das Verhaeltnis ist nu12."""
        kante, zugspannung = 10.0, 10.0
        modul, quer = (lambda z: (z.modul, z.querdehnung))(zugversuch(PLA, richtung=0))
        laengsdehnung = zugspannung / modul
        gemessen = -(quer / kante) / laengsdehnung
        assert gemessen == pytest.approx(PLA.nu12, rel=1e-6)

    def test_feineres_netz_aendert_nichts(self):
        """Bei gleichfoermiger Spannung rechnet jedes brauchbare Element exakt."""
        grob = zugversuch(PLA, richtung=0, teilung=2).modul
        fein = zugversuch(PLA, richtung=0, teilung=3).modul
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


def _verzerrtes_netz() -> tuple[np.ndarray, np.ndarray]:
    """Ein Quadernetz mit verschobenen Innenknoten: ungleiche, schiefe Tetraeder."""
    knoten, tets = quadernetz((3.0, 2.0, 2.0), (3, 2, 2))
    innen = np.all((knoten > 1e-9) & (knoten < np.array([3.0, 2.0, 2.0]) - 1e-9), axis=1)
    zufall = np.random.default_rng(7)
    knoten = knoten.copy()
    knoten[innen] += zufall.uniform(-0.2, 0.2, size=(int(innen.sum()), 3))
    return knoten, tets


class TestSchnellerZusammenbau:
    """Nachweis schneller (03.11.2026): Faeden und exakte Quadratur.

    Gemessen am Bauteil aus `examples` (3-mm-Netz, 87.534 Tetraeder): Der
    Zusammenbau der Steifigkeit war 63 % des Nachweises. Faeden aendern kein
    Bit; die exakte Quadratur aendert die Matrix nur in der Rundung.
    """

    def test_die_faeden_aendern_kein_bit(self):
        from voxwerk.validation.tetraeder_fe import (
            ZUSAMMENBAU_FAEDEN,
            steifigkeitsform,
            steifigkeitsmatrix_skfem,
        )

        assert ZUSAMMENBAU_FAEDEN >= 2
        knoten, tets = _verzerrtes_netz()
        basis = baue_basis(knoten, tets, ordnung=2)
        c = steifigkeit(PLA)
        form = steifigkeitsform(c)
        form.nthreads = 0
        einzeln = form.assemble(basis)
        mit_faeden = steifigkeitsmatrix_skfem(basis, c)  # der Weg über scikit-fem mit Fäden
        assert np.array_equal(einzeln.indptr, mit_faeden.indptr)
        assert np.array_equal(einzeln.indices, mit_faeden.indices)
        assert np.array_equal(einzeln.data, mit_faeden.data)

    def test_der_zusammenbau_benutzt_die_faeden(self):
        import inspect

        from voxwerk.validation import tetraeder_fe

        quelle = inspect.getsource(tetraeder_fe.steifigkeitsmatrix_skfem)
        assert "form.nthreads = ZUSAMMENBAU_FAEDEN" in quelle

    @pytest.mark.parametrize(("ordnung", "grad"), [(1, 1), (2, 2)])
    def test_der_exakte_grad(self, ordnung, grad):
        from voxwerk.validation.tetraeder_fe import exakter_quadraturgrad

        assert exakter_quadraturgrad(ordnung) == grad

    @pytest.mark.parametrize("ordnung", [0, 3])
    def test_ein_unbekannter_grad_wird_gemeldet(self, ordnung):
        from voxwerk.validation.tetraeder_fe import exakter_quadraturgrad

        with pytest.raises(ValueError, match="Ordnung"):
            exakter_quadraturgrad(ordnung)

    @pytest.mark.parametrize("grad", [0, -1, 2.5])
    def test_ein_unbrauchbarer_quadraturgrad_wird_gemeldet(self, grad):
        knoten, tets = quadernetz((1.0, 1.0, 1.0), 1)
        with pytest.raises(ValueError, match="Quadraturgrad"):
            baue_basis(knoten, tets, ordnung=2, quadraturgrad=grad)

    @pytest.mark.parametrize("ordnung", [1, 2])
    def test_die_exakte_quadratur_gibt_dieselbe_matrix(self, ordnung):
        """Gerade Tetraeder, konstantes C: der Integrand hat Grad 2 (Ordnung - 1)."""
        from voxwerk.validation.tetraeder_fe import exakter_quadraturgrad

        knoten, tets = _verzerrtes_netz()
        c = steifigkeit(PLA)
        standard = baue_basis(knoten, tets, ordnung=ordnung)
        exakt = baue_basis(
            knoten, tets, ordnung=ordnung, quadraturgrad=exakter_quadraturgrad(ordnung)
        )
        assert exakt.X.shape[-1] < standard.X.shape[-1]
        k_standard = steifigkeitsmatrix(standard, c)
        k_exakt = steifigkeitsmatrix(exakt, c)
        assert abs(k_exakt - k_standard).max() <= 1e-13 * abs(k_standard).max()

    def test_die_spannungen_bleiben_gleich(self):
        """Der Mittelwert ueber symmetrische Punktregeln ist der Wert im Schwerpunkt."""
        from voxwerk.validation.tetraeder_fe import (
            exakter_quadraturgrad,
            tetspannungen,
        )

        knoten, tets = _verzerrtes_netz()
        c = steifigkeit(PLA)
        standard = baue_basis(knoten, tets, ordnung=2)
        exakt = baue_basis(knoten, tets, ordnung=2, quadraturgrad=exakter_quadraturgrad(2))
        u = np.random.default_rng(3).normal(size=standard.N)
        s_standard = tetspannungen(standard, u, c)
        s_exakt = tetspannungen(exakt, u, c)
        assert np.max(np.abs(s_exakt - s_standard)) <= 1e-12 * np.max(np.abs(s_standard))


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
        # Seit dem 01.11.2026 hier statt in `validation.gmsh`: eine Volumenformel
        # gehoert nicht an den Gmsh-Adapter, und der Nachweis darf ihn nicht
        # mehr einbinden.
        from voxwerk.validation.tetraeder_fe import tetraedervolumen

        assert tetraedervolumen(knoten, tets).sum() == pytest.approx(6.0, rel=1e-12)

    def test_teilung_je_richtung(self):
        knoten, _tets = quadernetz((4.0, 2.0, 1.0), (4, 2, 1))
        assert len(np.unique(knoten[:, 0])) == 5
        assert len(np.unique(knoten[:, 2])) == 2


class TestTetraedervolumen:
    """Die Volumenformel, an einem Tetraeder mit bekanntem Inhalt.

    Bis zum 01.11.2026 in tests/test_gmsh_adapter.py; der Gmsh-Adapter ist
    seitdem aus dem Paket entfernt, die Formel lebt in `tetraeder_fe`.
    """

    def test_einheitstetraeder(self):
        from voxwerk.validation.tetraeder_fe import tetraedervolumen

        knoten = np.array([[0.0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]])
        assert tetraedervolumen(knoten, np.array([[0, 1, 2, 3]]))[0] == pytest.approx(1.0 / 6.0)

    def test_volumen_ist_unabhaengig_von_der_knotenreihenfolge(self):
        """Der Betrag zählt; eine umgedrehte Nummerierung ergibt dasselbe."""
        from voxwerk.validation.tetraeder_fe import tetraedervolumen

        knoten = np.array([[0.0, 0, 0], [2, 0, 0], [0, 3, 0], [0, 0, 4]])
        vorwaerts = tetraedervolumen(knoten, np.array([[0, 1, 2, 3]]))[0]
        rueckwaerts = tetraedervolumen(knoten, np.array([[0, 2, 1, 3]]))[0]
        assert vorwaerts == pytest.approx(rueckwaerts)
        assert vorwaerts == pytest.approx(2 * 3 * 4 / 6.0)


class TestSpeicherarmerZusammenbau:
    """Muster statt Summen, Basis in Blöcken, leichte Basis (12.12.2026)."""

    def test_wie_scikit_fem_auch_bei_kleinen_bloecken(self, monkeypatch):
        from voxwerk.validation import tetraeder_fe
        from voxwerk.validation.tetraeder_fe import steifigkeitsmatrix, steifigkeitsmatrix_skfem

        knoten, tets = _verzerrtes_netz()
        basis = baue_basis(knoten, tets, ordnung=2)
        c = steifigkeit(PLA)
        bezug = steifigkeitsmatrix_skfem(basis, c)
        ganz = steifigkeitsmatrix(basis, c)
        monkeypatch.setattr(tetraeder_fe, "ZUSAMMENBAU_BLOCK", 5)
        monkeypatch.setattr(tetraeder_fe, "MUSTER_BLOCK", 7)
        klein = steifigkeitsmatrix(basis, c)
        for k in (ganz, klein):
            assert abs(k - bezug).max() < 1e-12 * abs(bezug).max()
        assert np.array_equal(ganz.indptr, klein.indptr)
        assert np.array_equal(ganz.indices, klein.indices)
        assert ganz.has_sorted_indices

    def test_leichte_basis_gibt_dieselbe_matrix_und_last(self):
        from voxwerk.validation.tetraeder_fe import (
            exakter_quadraturgrad,
            fliehkraft_last,
            schwerkraft_last,
            steifigkeitsmatrix,
        )

        knoten, tets = _verzerrtes_netz()
        grad = exakter_quadraturgrad(2)
        voll = baue_basis(knoten, tets, ordnung=2, quadraturgrad=grad)
        leicht = baue_basis(knoten, tets, ordnung=2, quadraturgrad=grad, leicht=True)
        assert leicht.nelems == 1 and leicht.N == voll.N
        assert np.array_equal(leicht.doflocs, voll.doflocs)
        c = steifigkeit(PLA)
        a, b = steifigkeitsmatrix(voll, c), steifigkeitsmatrix(leicht, c)
        assert np.array_equal(a.indices, b.indices) and np.array_equal(a.data, b.data)
        g_voll = schwerkraft_last(voll, 1.24e-9, (0.0, 0.0, -1.0), 9.81)
        g_leicht = schwerkraft_last(leicht, 1.24e-9, (0.0, 0.0, -1.0), 9.81)
        assert np.allclose(g_leicht, g_voll, rtol=1e-12, atol=1e-25)
        # Gesamtgewicht = rho g V
        volumen = 3.0 * 2.0 * 2.0
        assert np.isclose(-g_voll.sum(), 1.24e-9 * 9810.0 * volumen, rtol=1e-12)
        f_voll = fliehkraft_last(voll, 1.24e-9, (0, 0, 0), (0, 0, 1), 3000.0)
        f_leicht = fliehkraft_last(leicht, 1.24e-9, (0, 0, 0), (0, 0, 1), 3000.0)
        assert np.allclose(f_leicht, f_voll, rtol=1e-12, atol=1e-25)

    def test_viele_punkte_ohne_ueberlauf(self):
        """Ab rund 46.000 Punkten lief p * npunkte in int32 über (U-Halter, 12.12.2026)."""
        from voxwerk.validation.tetraeder_fe import steifigkeitsmatrix, tet_starrkoerpermoden

        knoten, tets = quadernetz((20.0, 20.0, 20.0), (20, 20, 20))
        basis = baue_basis(knoten, tets, ordnung=2, leicht=True)
        assert basis.N // 3 > 46_341
        k = steifigkeitsmatrix(basis, steifigkeit(PLA))
        moden = tet_starrkoerpermoden(basis)
        assert np.abs(k @ moden).max() < 1e-9 * abs(k).max() * np.abs(moden).max()
        assert abs(k - k.T).max() < 1e-12 * abs(k).max()

    def test_numba_und_numpy_gleich(self, monkeypatch):
        """Der Numba-Kern rechnet die Elementmatrizen in anderer Reihenfolge: gleich bis Rundung."""
        from voxwerk.validation import tetraeder_fe
        from voxwerk.validation.tetraeder_fe import steifigkeitsmatrix

        if not tetraeder_fe._NUMBA_DA:
            pytest.skip("Numba fehlt")
        knoten, tets = _verzerrtes_netz()
        c = steifigkeit(PLA)
        for ordnung in (1, 2):
            mit = steifigkeitsmatrix(baue_basis(knoten, tets, ordnung=ordnung), c)
            monkeypatch.setattr(tetraeder_fe, "_NUMBA_DA", False)
            ohne = steifigkeitsmatrix(baue_basis(knoten, tets, ordnung=ordnung), c)
            monkeypatch.setattr(tetraeder_fe, "_NUMBA_DA", True)
            # Der Kern trifft mathematische Nullen öfter exakt; sie fallen aus dem Muster.
            assert mit.nnz <= ohne.nnz
            assert abs(mit - ohne).max() < 1e-13 * abs(ohne).max()

    def test_muster_mit_und_ohne_numba_gleich(self, monkeypatch):
        from voxwerk.validation import tetraeder_fe
        from voxwerk.validation.tetraeder_fe import _steifigkeitsmuster

        if not tetraeder_fe._NUMBA_DA:
            pytest.skip("Numba fehlt")
        knoten, tets = _verzerrtes_netz()
        for ordnung in (1, 2):
            basis = baue_basis(knoten, tets, ordnung=ordnung)
            mit = _steifigkeitsmuster(basis, basis.N // 3)
            monkeypatch.setattr(tetraeder_fe, "_NUMBA_DA", False)
            ohne = _steifigkeitsmuster(basis, basis.N // 3)
            monkeypatch.setattr(tetraeder_fe, "_NUMBA_DA", True)
            for name in ("schluessel", "grad", "nachbaranfang", "zeilenanfang", "spalten"):
                assert np.array_equal(getattr(mit, name), getattr(ohne, name)), name

    def test_addieren_mit_und_ohne_numba_bitgleich(self):
        from voxwerk.validation import tetraeder_fe
        from voxwerk.validation.tetraeder_fe import _steifigkeitsmuster

        if not tetraeder_fe._NUMBA_DA:
            pytest.skip("Numba fehlt")
        knoten, tets = _verzerrtes_netz()
        basis = baue_basis(knoten, tets, ordnung=2)
        muster = _steifigkeitsmuster(basis, basis.N // 3)
        dofs = np.asarray(basis.dofs.element_dofs).T
        matrizen = np.random.default_rng(3).standard_normal((dofs.shape[0], 30, 30))
        mit = np.zeros(muster.anzahl)
        muster.addiere(mit, dofs, 10, matrizen)
        ohne = np.zeros(muster.anzahl)
        np.add.at(ohne, muster.stellen(dofs, 10), matrizen)
        assert np.array_equal(mit, ohne)
