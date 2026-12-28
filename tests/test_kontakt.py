# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bolzenlager, Weg B (`fem/kontakt.py`): der Bolzen drückt nur, er zieht nicht.

Geprüft wird an den Bedingungen selbst (Signorini), mit einer Reaktion aus der CSR-Matrix ohne
Lager (unabhängig vom Rechenweg im Modul): kein Zug am Bolzen, kein Eindringen, Kraft nur am
anliegenden Knoten. Dazu die Physik: Der Bolzen trägt auf der Seite, auf die die Last zieht, und
die Nachgiebigkeit ist mindestens die von Weg A.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core import Gitter
from voxwerk.fem.kontakt import (
    Bolzenkontakt,
    Kontaktzustand,
    gleiche_aus,
    knotenkraefte,
    kontaktzustand,
    nachgefuehrt,
    zwischentoleranz,
)
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.fem.schraeg import bolzenprojektoren
from voxwerk.material import OrthotropeKennwerte, steifigkeit

C = steifigkeit(OrthotropeKennwerte(3500.0, 3300.0, 0.36, 0.36, 1250.0))
Z = np.array([0.0, 0.0, 1.0])


def _flaeche(g: Gitter, x: int) -> np.ndarray:
    j, k = np.meshgrid(np.arange(g.nely + 1), np.arange(g.nelz + 1), indexing="ij")
    return g.knotennummer(x, j.ravel(), k.ravel())


def _aufbau(n: int = 14, dicke: int = 2, radius: float = 3.0, richtung: float = 1.0):
    """Lochplatte, Bolzen (radial, axial) in der Bohrung, rechte Seite in y gehalten (gegen die
    Drehung um den Bolzen), Zug in x an der rechten Seite."""
    g = Gitter(n, n, dicke, h_mm=1.0)
    mitte = np.array([n / 2, n / 2, 0.0])
    ix = np.arange(g.nel) % g.nelx
    iy = (np.arange(g.nel) // g.nelx) % g.nely
    aktiv = np.hypot(ix + 0.5 - mitte[0], iy + 0.5 - mitte[1]) > radius
    xyz = g.knotenkoordinaten()
    r = np.hypot(xyz[:, 0] - mitte[0], xyz[:, 1] - mitte[1])
    rechts = _flaeche(g, n)
    gesperrt = 3 * rechts + 1
    zuordnung = FEOperator(g, C, gesperrt, aktiv=aktiv).dofzuordnung
    am_material = np.zeros(g.ndof // 3, dtype=bool)
    am_material[(zuordnung[aktiv] // 3).ravel()] = True
    wand = np.flatnonzero(am_material & (r < radius + 1.0))
    q = bolzenprojektoren(xyz[wand], mitte, Z, ("radial", "axial"), radius)
    quer = xyz[wand] - mitte
    quer[:, 2] = 0.0
    radial = quer / np.linalg.norm(quer, axis=1)[:, None]
    kontakt = Bolzenkontakt(wand, q, radial)
    op = FEOperator(g, C, gesperrt, aktiv=aktiv, schraeg=(wand, q))
    f = np.zeros(g.ndof)
    f[3 * rechts] = richtung * 100.0 / rechts.size
    s = simp_skalierung(np.ones(g.nel))
    return g, op, kontakt, f, s, mitte, xyz


def _loeser(op, kontakt, f, s):
    def loese(anliegend, start):
        teil = op.mit_sperren(kontakt.sperren(anliegend))
        u = teil.loese(s, f, verfahren="direkt")
        return u, kontaktzustand(kontakt, op, s, u, f)

    return loese


@pytest.fixture(scope="module")
def zug():
    g, op, kontakt, f, s, mitte, xyz = _aufbau()
    ergebnis = gleiche_aus(kontakt, _loeser(op, kontakt, f, s), pruefe_lagerung=op.lagerung_haelt)
    return g, op, kontakt, f, s, mitte, xyz, ergebnis


class TestSignorini:
    def test_kein_zug_kein_eindringen_kraft_nur_am_anliegenden(self, zug):
        g, op, kontakt, f, s, mitte, xyz, erg = zug
        u = erg.u
        r = (op.reaktionskraefte(s, u) - f).reshape(-1, 3)[kontakt.knoten]
        druck = np.einsum("mi,mi->m", r, kontakt.radial)
        abstand = np.einsum("mi,mi->m", u.reshape(-1, 3)[kontakt.knoten], kontakt.radial)
        an = erg.anliegend
        gross_r, gross_u = np.abs(druck).max(), np.abs(u).max()
        assert druck[an].min() >= -1e-6 * gross_r
        assert abstand[~an].min() >= -1e-6 * gross_u
        assert np.abs(abstand[an]).max() <= 1e-9 * gross_u
        assert np.abs(druck[~an]).max() <= 1e-6 * gross_r
        assert 0 < an.sum() < an.size

    def test_bolzen_traegt_auf_der_seite_gegen_die_last(self, zug):
        g, op, kontakt, f, s, mitte, xyz, erg = zug
        x = xyz[kontakt.knoten[erg.anliegend], 0]
        assert x.max() <= mitte[0] + 1e-9

    def test_umgekehrte_last_andere_seite(self):
        g, op, kontakt, f, s, mitte, xyz = _aufbau(richtung=-1.0)
        erg = gleiche_aus(kontakt, _loeser(op, kontakt, f, s))
        x = xyz[kontakt.knoten[erg.anliegend], 0]
        assert x.min() >= mitte[0] - 1e-9

    def test_weicher_als_weg_a_und_gleichgewicht(self, zug):
        g, op, kontakt, f, s, mitte, xyz, erg = zug
        u_a = op.loese(s, f, verfahren="direkt")
        assert f @ erg.u >= f @ u_a * (1 + 1e-6)
        r = (op.reaktionskraefte(s, erg.u) - f).reshape(-1, 3)
        assert r[kontakt.knoten, 0].sum() == pytest.approx(-100.0, rel=1e-8)

    def test_mehrgitter_gleich_direkt(self, zug):
        g, op, kontakt, f, s, mitte, xyz, erg = zug
        teil = op.mit_sperren(kontakt.sperren(erg.anliegend))
        u = teil.loese_mehrere(s, [f], verfahren="mehrgitter", toleranz=1e-10)[0]
        assert np.abs(u - erg.u).max() <= 1e-7 * np.abs(erg.u).max()


class TestBausteine:
    def test_sperren_loest_nur_radial(self):
        q = np.stack([np.diag([1.0, 0, 1.0]), np.diag([1.0, 0, 1.0])])
        radial = np.array([[1.0, 0, 0], [0.0, 0, 0]])
        k = Bolzenkontakt(np.array([3, 7]), np.stack([q[0], np.diag([0, 0, 1.0])]), radial)
        knoten, qq = k.sperren(np.array([False, False]))
        assert knoten.tolist() == [3, 7]
        assert np.allclose(qq[0], np.diag([0, 0, 1.0]))

    def test_ohne_weitere_richtung_faellt_der_knoten_heraus(self):
        k = Bolzenkontakt(np.array([3, 7]), np.stack([np.diag([1.0, 0, 0])] * 2), np.eye(3)[[0, 0]])
        knoten, _ = k.sperren(np.array([True, False]))
        assert knoten.tolist() == [3]

    @pytest.mark.parametrize(
        ("radial", "muster"),
        [
            (np.array([[0.5, 0, 0]]), "Einheitsvektor"),
            (np.array([[0.0, 1.0, 0]]), "nicht gesperrt"),
        ],
    )
    def test_falsche_richtung(self, radial, muster):
        with pytest.raises(ValueError, match=muster):
            Bolzenkontakt(np.array([1]), np.diag([1.0, 0, 0])[None], radial)

    def test_nur_teilmenge_der_sperren(self):
        g, op, kontakt, f, s, mitte, xyz = _aufbau()
        fremd = (np.array([0]), np.diag([1.0, 0, 0])[None])
        with pytest.raises(ValueError, match="Teilmenge"):
            op.mit_sperren(fremd)

    def test_nachfuehren_loest_zug_und_legt_bei_eindringen_an(self):
        k = Bolzenkontakt(np.arange(4), np.stack([np.diag([1.0, 0, 0])] * 4), np.eye(3)[[0] * 4])
        an = np.array([True, True, False, False])
        z = Kontaktzustand(
            druck=np.array([5.0, -1.0, 0.0, 0.0]), abstand=np.array([0.0, 0.0, -0.1, 0.2])
        )
        assert nachgefuehrt(k, an, z, 1.0).tolist() == [True, False, True, False]

    def test_loesen_unterbleibt_wenn_das_bauteil_frei_wuerde(self):
        k = Bolzenkontakt(np.arange(2), np.stack([np.diag([1.0, 0, 0])] * 2), np.eye(3)[[0] * 2])
        z = Kontaktzustand(druck=np.array([-1.0, -1.0]), abstand=np.zeros(2))
        neu = nachgefuehrt(k, np.ones(2, dtype=bool), z, 1.0, lambda sperren: False)
        assert neu.all()

    def test_pendeln_ist_ein_fehler(self):
        k = Bolzenkontakt(np.arange(1), np.diag([1.0, 0, 0])[None], np.eye(3)[[0]])

        def loese(anliegend, start):
            # Anliegend zieht er, gelöst dringt er ein: kein Stillstand.
            if anliegend[0]:
                return np.ones(3), Kontaktzustand(np.array([-1.0]), np.array([0.0]))
            return np.ones(3), Kontaktzustand(np.array([0.0]), np.array([-1.0]))

        with pytest.raises(ValueError, match="pendelt"):
            gleiche_aus(k, loese)


class TestAmNetz:
    """Derselbe Kontakt am Tetraedernetz des Nachweises (`loese_tetraeder_kontakt`)."""

    @staticmethod
    def _aufbau():
        pytest.importorskip("skfem")
        from voxwerk.validation.tetraeder_fe import baue_basis, doflagen, quadernetz

        knoten, tets = quadernetz((6.0, 3.0, 2.0), (6, 3, 2))
        basis = baue_basis(knoten, tets, ordnung=2)
        xyz = doflagen(basis)[::3]
        links = np.flatnonzero(xyz[:, 0] < 1e-9)
        rechts = np.flatnonzero(xyz[:, 0] > 6.0 - 1e-9)
        # Bolzenachse in z knapp links vom Block: Die Wand hat radial x- und y-Anteile.
        mitte = np.array([-1.0, 1.5, 1.0])
        q = bolzenprojektoren(xyz[links], mitte, Z, ("radial", "axial"), 1.0)
        quer = xyz[links] - mitte
        quer[:, 2] = 0.0
        kontakt = Bolzenkontakt(links, q, quer / np.linalg.norm(quer, axis=1)[:, None])
        # Rolle (y) unten in der Mitte, Last rechts schräg nach links unten: Ein Teil der Wand
        # drückt auf den Bolzen, der Rest löst sich (gemessen 12 von 35 Punkten tragen).
        rolle = np.flatnonzero((np.abs(xyz[:, 0] - 3.0) < 1e-9) & (xyz[:, 1] < 1e-9))
        f = np.zeros(basis.N)
        f[3 * rechts] = -1.0
        f[3 * rechts + 1] = -1.0
        return basis, kontakt, 3 * rolle + 1, f

    def test_reaktion_ist_k_u_minus_f(self):
        from voxwerk.validation.tetraeder_fe import loese_tetraeder_mehrere, steifigkeitsmatrix

        basis, kontakt, gesperrt, f = self._aufbau()
        e = loese_tetraeder_mehrere(
            basis,
            C,
            gesperrt,
            [f],
            "superlu",
            schraeg=(kontakt.knoten, kontakt.voll),
            reaktionspunkte=kontakt.knoten,
        )[0]
        r = (steifigkeitsmatrix(basis, C) @ e.verschiebung - f).reshape(-1, 3)[kontakt.knoten]
        assert np.allclose(e.reaktion, r, rtol=1e-9, atol=1e-12 * np.abs(r).max())

    def test_kontaktbedingungen_und_weicher_als_weg_a(self):
        from voxwerk.validation.tetraeder_fe import (
            loese_tetraeder,
            loese_tetraeder_kontakt,
            steifigkeitsmatrix,
        )

        basis, kontakt, gesperrt, f = self._aufbau()
        ((ergebnis, zahl, zug),) = loese_tetraeder_kontakt(
            basis, C, gesperrt, [f], kontakt, "superlu"
        )
        u = ergebnis.verschiebung
        r = (steifigkeitsmatrix(basis, C) @ u - f).reshape(-1, 3)[kontakt.knoten]
        druck = np.einsum("mi,mi->m", r, kontakt.radial)
        abstand = np.einsum("mi,mi->m", u.reshape(-1, 3)[kontakt.knoten], kontakt.radial)
        geloest = np.abs(druck) <= 1e-9 * np.abs(druck).max()
        assert zahl >= 2 and zug == 0.0 and geloest.any() and not geloest.all()
        assert druck.min() >= -1e-6 * np.abs(druck).max()
        assert abstand.min() >= -1e-6 * np.abs(u).max()
        weg_a = loese_tetraeder(
            basis, C, gesperrt, f, "superlu", schraeg=(kontakt.knoten, kontakt.voll)
        )
        assert ergebnis.nachgiebigkeit > weg_a.nachgiebigkeit

    def test_iterativ_mit_startvektor_gleich_direkt(self, monkeypatch):
        """Iterativ grob bis zum Stillstand, dann genau mit demselben AMG (16.12.2026)."""
        import voxwerk.fem.loeser as loeser_mod
        import voxwerk.validation.tetraeder_fe as tf
        from voxwerk.validation.tetraeder_fe import loese_tetraeder_kontakt

        basis, kontakt, gesperrt, f = self._aufbau()
        direkt = loese_tetraeder_kontakt(basis, C, gesperrt, [f], kontakt, "superlu")[0]
        aufbauten: list[int] = []
        toleranzen: list[float] = []
        init, solve = loeser_mod.ParallelerAmgLoeser.__init__, loeser_mod.ParallelerAmgLoeser.solve

        def zaehle_init(self, *a, **k):
            aufbauten.append(1)
            init(self, *a, **k)

        def zaehle_solve(self, b, start=None, toleranz=None):
            toleranzen.append(self._toleranz if toleranz is None else toleranz)
            return solve(self, b, start, toleranz)

        monkeypatch.setattr(loeser_mod.ParallelerAmgLoeser, "__init__", zaehle_init)
        monkeypatch.setattr(loeser_mod.ParallelerAmgLoeser, "solve", zaehle_solve)
        ((ergebnis, zahl, zug),) = loese_tetraeder_kontakt(
            basis, C, gesperrt, [f], kontakt, "iterativ"
        )
        # Dieselben Mengen wie direkt, dazu die genaue Schlusslösung ohne neuen Aufbau.
        assert zahl == direkt[1] + 1 and direkt[1] >= 2 and zug == 0.0
        assert len(aufbauten) == direkt[1]
        # Höchstens 35 Punkte kippen: die erste Menge bei 1e-2, danach 1e-3 oder 1e-4.
        assert toleranzen[0] == 1e-2 and toleranzen[-1] == tf.ITERATIV_TOLERANZ
        assert set(toleranzen[1:-1]) <= {1e-3, 1e-4} and len(toleranzen) == direkt[1] + 1
        u, v = ergebnis.verschiebung, direkt[0].verschiebung
        assert np.abs(u - v).max() <= 1e-6 * np.abs(v).max()
        assert ergebnis.residuum <= 10 * tf.ITERATIV_TOLERANZ

    def test_vorrat_nutzt_den_aufbau_wieder(self, monkeypatch):
        import voxwerk.validation.tetraeder_fe as tf
        from voxwerk.validation.tetraeder_fe import loese_tetraeder_mehrere

        basis, kontakt, gesperrt, f = self._aufbau()
        sperren = (kontakt.knoten, kontakt.voll)
        vorrat: dict = {}
        erst = loese_tetraeder_mehrere(
            basis,
            C,
            gesperrt,
            [f],
            "iterativ",
            schraeg=sperren,
            reaktionspunkte=kontakt.knoten,
            toleranz=1e-4,
            vorrat=vorrat,
        )[0]
        gebaut: list[int] = []
        original = tf.steifigkeitsmatrix
        monkeypatch.setattr(
            tf, "steifigkeitsmatrix", lambda *a, **k: gebaut.append(1) or original(*a, **k)
        )
        dann = loese_tetraeder_mehrere(
            basis,
            C,
            gesperrt,
            [f],
            "iterativ",
            schraeg=sperren,
            reaktionspunkte=kontakt.knoten,
            starts=[erst.verschiebung],
            vorrat=vorrat,
        )[0]
        frisch = loese_tetraeder_mehrere(
            basis, C, gesperrt, [f], "iterativ", schraeg=sperren, reaktionspunkte=kontakt.knoten
        )[0]
        assert len(gebaut) == 1  # nur für `frisch`
        assert dann.residuum <= 10 * tf.ITERATIV_TOLERANZ < erst.residuum
        skala = np.abs(frisch.verschiebung).max()
        assert np.abs(dann.verschiebung - frisch.verschiebung).max() <= 1e-6 * skala
        assert np.abs(dann.reaktion - frisch.reaktion).max() <= 1e-6 * np.abs(frisch.reaktion).max()

    def test_vorrat_mit_anderen_sperren_ist_ein_fehler(self):
        from voxwerk.validation.tetraeder_fe import loese_tetraeder_mehrere

        basis, kontakt, gesperrt, f = self._aufbau()
        vorrat: dict = {}
        loese_tetraeder_mehrere(
            basis,
            C,
            gesperrt,
            [f],
            "iterativ",
            schraeg=(kontakt.knoten, kontakt.voll),
            vorrat=vorrat,
        )
        halb = kontakt.sperren(np.arange(kontakt.knoten.size) % 2 == 0)
        with pytest.raises(ValueError, match="Vorrat"):
            loese_tetraeder_mehrere(
                basis, C, gesperrt, [f], "iterativ", schraeg=halb, vorrat=vorrat
            )

    def test_startvektor(self):
        from voxwerk.validation.tetraeder_fe import loese_tetraeder_mehrere

        basis, kontakt, gesperrt, f = self._aufbau()
        sperren = (kontakt.knoten, kontakt.voll)
        ohne = loese_tetraeder_mehrere(basis, C, gesperrt, [f], "iterativ", schraeg=sperren)[0]
        mit_start = loese_tetraeder_mehrere(
            basis, C, gesperrt, [f], "iterativ", schraeg=sperren, starts=[ohne.verschiebung]
        )[0]
        assert mit_start.iterationen < ohne.iterationen
        assert (
            np.abs(mit_start.verschiebung - ohne.verschiebung).max()
            <= 1e-6 * np.abs(ohne.verschiebung).max()
        )
        with pytest.raises(ValueError, match="Startvektor"):
            loese_tetraeder_mehrere(basis, C, gesperrt, [f], "iterativ", starts=[None, None])


def test_bleibt_zug_haengen_steht_er_im_ergebnis():
    """Hält nur ein ziehender Knoten das Bauteil, bleibt er anliegend und sein Zug wird genannt."""
    k = Bolzenkontakt(np.arange(1), np.diag([1.0, 0, 0])[None], np.eye(3)[[0]])

    def loese(anliegend, start):
        return np.ones(3), Kontaktzustand(np.array([-2.0]), np.array([0.0]))

    erg = gleiche_aus(k, loese, pruefe_lagerung=lambda sperren: sperren[0].size > 0)
    assert erg.anliegend.all() and erg.zug_rest == pytest.approx(2.0)


class TestGrobeZwischenloesungen:
    """`gleiche_aus` mit `loese_grob` (16.12.2026): grob nachführen, genau abschließen."""

    @staticmethod
    def _kontakt_und_loeser(ziel: np.ndarray, genau_anders: np.ndarray | None = None):
        """Ein Kontakt, der von jeder Menge aus einen Knoten auf `ziel` zu bewegt.

        `genau_anders`: Die genaue Lösung führt zu dieser Menge statt zu `ziel` (eine grobe
        Lösung hätte den Unterschied übersehen).
        """
        n = ziel.size
        k = Bolzenkontakt(np.arange(n), np.stack([np.diag([1.0, 0, 0])] * n), np.eye(3)[[0] * n])
        aufrufe: list[tuple[str, tuple[bool, ...]]] = []

        def zustand(menge, soll):
            falsch = np.flatnonzero(menge != soll)
            druck = np.ones(n)
            abstand = np.zeros(n)
            if falsch.size:
                i = falsch[0]
                if menge[i]:
                    druck[i] = -1.0
                else:
                    abstand[i] = -1.0
            return Kontaktzustand(druck, abstand)

        def grob(menge, start, toleranz):
            aufrufe.append(("grob", tuple(menge)))
            return np.ones(3 * n), zustand(menge, ziel)

        def genau(menge, start):
            aufrufe.append(("genau", tuple(menge)))
            soll = ziel if genau_anders is None else genau_anders
            return np.full(3 * n, 2.0), zustand(menge, soll)

        return k, grob, genau, aufrufe

    def test_grob_bis_zum_stillstand_dann_einmal_genau(self):
        ziel = np.array([True, False, False, True])
        k, grob, genau, aufrufe = self._kontakt_und_loeser(ziel)
        erg = gleiche_aus(k, genau, loese_grob=grob)
        assert [a for a, _ in aufrufe] == ["grob", "grob", "grob", "genau"]
        assert aufrufe[-1][1] == tuple(ziel)
        assert np.array_equal(erg.anliegend, ziel) and erg.loesungen == 4
        assert np.all(erg.u == 2.0)  # das Ergebnis kommt aus der genauen Lösung

    def test_aendert_die_genaue_loesung_die_menge_geht_es_genau_weiter(self):
        ziel = np.array([True, False, False, True])
        anders = np.array([True, False, False, False])
        k, grob, genau, aufrufe = self._kontakt_und_loeser(ziel, anders)
        erg = gleiche_aus(k, genau, loese_grob=grob)
        assert [a for a, _ in aufrufe] == ["grob", "grob", "grob", "genau", "genau"]
        assert np.array_equal(erg.anliegend, anders) and erg.loesungen == 5

    def test_ohne_grob_wie_bisher(self):
        ziel = np.array([True, False, True])
        k, _, genau, aufrufe = self._kontakt_und_loeser(ziel)
        erg = gleiche_aus(k, genau)
        assert {a for a, _ in aufrufe} == {"genau"} and erg.loesungen == len(aufrufe) == 2

    def test_genau_darf_zu_einer_grob_gesehenen_menge_zurueck(self):
        """Grob gesehene Mengen zählen nicht als Pendeln, wenn die genaue Lösung dorthin führt."""
        ziel = np.array([True, False, False, True])
        anders = np.array([True, False, True, True])  # grob schon einmal durchlaufen
        k, grob, genau, aufrufe = self._kontakt_und_loeser(ziel, anders)
        erg = gleiche_aus(k, genau, loese_grob=grob)
        assert [a for a, _ in aufrufe] == ["grob", "grob", "grob", "genau", "genau"]
        assert np.array_equal(erg.anliegend, anders)

    @pytest.mark.parametrize(
        ("gekippt", "toleranz"),
        [(None, 1e-2), (3000, 1e-2), (101, 1e-2), (100, 1e-3), (21, 1e-3), (20, 1e-4), (1, 1e-4)],
    )
    def test_zwischentoleranz_nach_gekippten_knoten(self, gekippt, toleranz):
        assert zwischentoleranz(gekippt) == toleranz

    def test_die_staffel_folgt_der_menge(self):
        n = 200
        k = Bolzenkontakt(np.arange(n), np.stack([np.diag([1.0, 0, 0])] * n), np.eye(3)[[0] * n])
        folge = iter([150, 50, 10, 0])  # so viele Knoten lösen sich je Lösung
        toleranzen = []

        def zustand(menge, los):
            druck = np.ones(n)
            druck[np.flatnonzero(menge)[:los]] = -1.0
            return np.ones(3 * n), Kontaktzustand(druck, np.zeros(n))

        def grob(menge, start, toleranz):
            toleranzen.append(toleranz)
            return zustand(menge, {150: 110, 50: 50, 10: 10, 0: 0}[next(folge)])

        erg = gleiche_aus(k, lambda m, u: zustand(m, 0), loese_grob=grob)
        assert toleranzen == [1e-2, 1e-2, 1e-3, 1e-4] and erg.loesungen == 5

    def test_grobes_pendeln_ist_kein_fehler_sondern_wird_genau_geloest(self):
        """Das Rauschen einer groben Lösung kann eine Menge zurückkippen (17.12.2026)."""
        ziel = np.array([True, False, True])
        k, _, genau, aufrufe = self._kontakt_und_loeser(ziel)

        def grob(menge, start, toleranz):
            aufrufe.append(("grob", tuple(menge)))
            druck, abstand = np.ones(3), np.zeros(3)
            if menge[0]:
                druck[0] = -1.0
            else:
                abstand[0] = -1.0
            return np.ones(9), Kontaktzustand(druck, abstand)

        erg = gleiche_aus(k, genau, loese_grob=grob)
        assert np.array_equal(erg.anliegend, ziel)
        assert [a for a, _ in aufrufe][:3] == ["grob", "grob", "genau"]


class TestGrobAmVoxelgitter:
    """`FEOperator._loese_mit_kontakt`: Zwischenmengen iterativ grob, die Schlusslösung genau
    (16.12.2026, wie am Netz). Direkt gelöst gibt es nichts Grobes."""

    @staticmethod
    def _operator():
        g, op, kontakt, f, s, *_ = _aufbau(n=24, dicke=4, radius=4.0)
        mit = FEOperator(
            g, C, op.gesperrte_dofs, aktiv=op.aktiv, schraeg=op.schraeg, kontakt=kontakt
        )
        return mit, f, s

    def _mitschnitt(self, monkeypatch):
        import voxwerk.fem.operator as operator_modul

        aufrufe = []
        original = operator_modul.gleiche_aus

        def gleiche_aus(*args, **kwargs):
            aufrufe.append(kwargs.get("loese_grob"))
            return original(*args, **kwargs)

        monkeypatch.setattr(operator_modul, "gleiche_aus", gleiche_aus)
        return aufrufe

    def test_iterativ_mit_groben_zwischenmengen(self, monkeypatch):
        aufrufe = self._mitschnitt(monkeypatch)
        op, f, s = self._operator()
        op.loese_mehrere(s, [f], verfahren="mehrgitter", toleranz=1e-8)
        assert aufrufe and aufrufe[0] is not None

    def test_direkt_ohne(self, monkeypatch):
        aufrufe = self._mitschnitt(monkeypatch)
        op, f, s = self._operator()
        op.loese_mehrere(s, [f], verfahren="direkt")
        assert aufrufe == [None]

    def test_gleiche_menge_und_loesung_wie_ohne_grob(self, monkeypatch):
        import voxwerk.fem.operator as operator_modul

        op, f, s = self._operator()
        mit = op.loese_mehrere(s, [f], verfahren="mehrgitter", toleranz=1e-8)[0]
        menge_mit = op.kontaktmenge(0)
        original = operator_modul.gleiche_aus

        def ohne(*args, **kwargs):
            kwargs.pop("loese_grob", None)
            return original(*args, **kwargs)

        monkeypatch.setattr(operator_modul, "gleiche_aus", ohne)
        op2, *_ = self._operator()
        ohne_grob = op2.loese_mehrere(s, [f], verfahren="mehrgitter", toleranz=1e-8)[0]
        assert np.array_equal(menge_mit, op2.kontaktmenge(0))
        assert np.linalg.norm(mit - ohne_grob) <= 1e-6 * np.linalg.norm(ohne_grob)


def test_knotenkraefte_gleich_der_rechnung_ueber_alle_elemente():
    """Die Elemente um die Bolzenknoten werden je Operator einmal gesucht (28.12.2026); das
    Ergebnis ist bitgleich zu K u ohne Lager über alle Elemente, auch mit leeren."""
    g = Gitter(7, 6, 5, h_mm=1.0)
    aktiv = np.ones(g.nel, dtype=bool)
    aktiv[:40] = False
    fest = g.freiheitsgrade(np.flatnonzero(g.knotenkoordinaten()[:, 0] > 6.999))
    op = FEOperator(g, C, fest, aktiv=aktiv)
    rng = np.random.default_rng(8)
    knoten = np.sort(rng.choice(np.arange(200, g.ndof // 3), 30, replace=False))
    dofs = np.asarray(op.dofzuordnung, dtype=np.int64)
    for _ in range(2):  # der zweite Aufruf nutzt die gemerkten Elemente
        s, u = rng.uniform(0.0, 1.0, g.nel), rng.standard_normal(g.ndof)
        wirksam = np.where(aktiv, s, 0.0)
        beitrag = wirksam[:, None] * (u[dofs] @ op.elementmatrix)
        voll = np.bincount(dofs.ravel(), weights=beitrag.ravel(), minlength=g.ndof)
        ist = knotenkraefte(op, s, u, knoten)
        assert np.allclose(ist, voll.reshape(-1, 3)[knoten], rtol=1e-12, atol=1e-13)
    # Andere Knoten desselben Operators bekommen ihre eigenen Elemente.
    andere = knoten[:5]
    ist = knotenkraefte(op, s, u, andere)
    assert np.allclose(ist, voll.reshape(-1, 3)[andere], rtol=1e-12, atol=1e-13)
