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
    kontaktzustand,
    nachgefuehrt,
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

    def test_iterativ_mit_startvektor_gleich_direkt(self):
        from voxwerk.validation.tetraeder_fe import loese_tetraeder_kontakt

        basis, kontakt, gesperrt, f = self._aufbau()
        direkt = loese_tetraeder_kontakt(basis, C, gesperrt, [f], kontakt, "superlu")[0]
        ((ergebnis, zahl, zug),) = loese_tetraeder_kontakt(
            basis, C, gesperrt, [f], kontakt, "iterativ"
        )
        assert zahl == direkt[1] >= 2 and zug == 0.0
        u, v = ergebnis.verschiebung, direkt[0].verschiebung
        assert np.abs(u - v).max() <= 1e-6 * np.abs(v).max()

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
