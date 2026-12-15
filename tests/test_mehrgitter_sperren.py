# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Mehrgitter-Struktur bei anderer Kontaktmenge (`fem/mehrgitter.mit_sperren`).

Ein Teiloperator aus `FEOperator.mit_sperren` (Bolzenkontakt, Weg B) teilt Gitterstufen und Muster
mit seinem Ausgangsoperator; neu entsteht nur, was an den Sperren hängt. Das Ergebnis muss
bitgleich zu einer frisch gebauten Struktur sein. Dazu `mit_elementmatrix`: Der Randanteil hängt
am Werkstoff und wird bei einem Werkstoffwechsel mitgezogen.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_kontakt import C, _aufbau

from voxwerk.fem import mehrgitter
from voxwerk.fem.mehrgitter import MehrgitterStruktur
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import OrthotropeKennwerte, steifigkeit

ANDERS = steifigkeit(OrthotropeKennwerte(2500.0, 1100.0, 0.30, 0.25, 500.0))


def _frisch(teil: FEOperator) -> MehrgitterStruktur:
    """Die Struktur des Teiloperators, ohne Vorlage neu gebaut."""
    teil._mehrgitter = None
    teil._mehrgitter_vorlage = None
    return teil.mehrgitterstruktur()


def _gleich(a: MehrgitterStruktur, b: MehrgitterStruktur) -> None:
    assert np.array_equal(a.elementmatrix, b.elementmatrix)
    assert np.array_equal(a.gesperrt, b.gesperrt)
    assert len(a.prolongationen) == len(b.prolongationen) > 0
    for p, q in zip(
        a.prolongationen + a.restriktionen + a.feder_stufen,
        b.prolongationen + b.restriktionen + b.feder_stufen,
        strict=True,
    ):
        assert (p != q).nnz == 0
        assert np.array_equal(p.indptr, q.indptr) and np.array_equal(p.indices, q.indices)
    assert len(a.feder_stufen) == len(b.feder_stufen)
    assert a.rand is not None and b.rand is not None
    assert np.array_equal(a.rand.elemente, b.rand.elemente)
    assert np.array_equal(a.rand.vorlage, b.rand.vorlage)
    assert np.array_equal(a.schraeg[0], b.schraeg[0])
    assert np.array_equal(a.schraeg[1], b.schraeg[1])


def _teilmenge(kontakt) -> np.ndarray:
    """Eine Kontaktmenge, bei der etwa die Hälfte der Knoten gelöst ist."""
    menge = kontakt.alle_anliegend()
    menge[::2] = False
    return menge


@pytest.fixture(scope="module")
def platte():
    # Groß genug für zwei Grobstufen.
    return _aufbau(n=24, dicke=4, radius=4.0)


class TestMitSperren:
    def test_bitgleich_zur_frisch_gebauten_struktur(self, platte):
        _, op, kontakt, *_ = platte
        op.mehrgitterstruktur()
        teil = op.mit_sperren(kontakt.sperren(_teilmenge(kontakt)))
        abgeleitet = teil.mehrgitterstruktur()
        _gleich(abgeleitet, _frisch(op.mit_sperren(kontakt.sperren(_teilmenge(kontakt)))))

    def test_stufen_und_muster_sind_geteilt(self, platte, monkeypatch):
        _, op, kontakt, *_ = platte
        basis = op.mehrgitterstruktur()

        def kein_neues_muster(*args, **kwargs):
            raise AssertionError("Das Muster einer Grobstufe wurde neu gebaut.")

        monkeypatch.setattr(mehrgitter.Muster, "__init__", kein_neues_muster)
        teil = op.mit_sperren(kontakt.sperren(_teilmenge(kontakt)))
        assert teil.mehrgitterstruktur().stufen is basis.stufen

    def test_der_teil_eines_teils_leitet_von_der_wurzel_ab(self, platte):
        _, op, kontakt, *_ = platte
        erster = op.mit_sperren(kontakt.sperren(_teilmenge(kontakt)))
        zweiter = erster.mit_sperren(kontakt.sperren(kontakt.alle_anliegend()))
        assert zweiter._mehrgitter_vorlage is op
        _gleich(zweiter.mehrgitterstruktur(), op.mehrgitterstruktur())

    def test_mit_federn_bitgleich(self):
        g, op, kontakt, *_ = _aufbau(n=24, dicke=4, radius=4.0)
        links = np.flatnonzero(g.knotenkoordinaten()[:, 0] < 1e-9)
        mit_feder = FEOperator(
            g,
            C,
            op.gesperrte_dofs,
            federn=(3 * links, np.full(links.size, 5.0)),
            aktiv=op.aktiv,
            schraeg=(kontakt.knoten, kontakt.voll),
        )
        teil = mit_feder.mit_sperren(kontakt.sperren(_teilmenge(kontakt)))
        abgeleitet = teil.mehrgitterstruktur()
        assert abgeleitet.feder_stufen
        _gleich(abgeleitet, _frisch(mit_feder.mit_sperren(kontakt.sperren(_teilmenge(kontakt)))))

    def test_loesung_bitgleich(self, platte):
        _, op, kontakt, f, s, *_ = platte
        rng = np.random.default_rng(5)
        s = simp_skalierung(np.clip(rng.random(s.size), 0.2, 1.0))
        menge = _teilmenge(kontakt)
        abgeleitet = op.mit_sperren(kontakt.sperren(menge))
        frisch = op.mit_sperren(kontakt.sperren(menge))
        _frisch(frisch)
        u1 = abgeleitet.loese_mehrere(s, [f], verfahren="mehrgitter")[0]
        u2 = frisch.loese_mehrere(s, [f], verfahren="mehrgitter")[0]
        assert np.array_equal(u1, u2)


class TestMitElementmatrix:
    def test_randanteil_folgt_dem_werkstoff(self, platte):
        _, op, *_ = platte
        op.mehrgitterstruktur()
        neu = op.mit_werkstoff(ANDERS)
        geteilt = neu.mehrgitterstruktur()
        frisch = FEOperator(
            op.gitter, ANDERS, op.gesperrte_dofs, aktiv=op.aktiv, schraeg=op.schraeg
        ).mehrgitterstruktur()
        assert geteilt.stufen is op.mehrgitterstruktur().stufen
        _gleich(geteilt, frisch)

    def test_teil_eines_anderen_werkstoffs(self, platte):
        _, op, kontakt, *_ = platte
        op.mehrgitterstruktur()
        teil = op.mit_sperren(kontakt.sperren(_teilmenge(kontakt))).mit_werkstoff(ANDERS)
        frisch = FEOperator(
            op.gitter, ANDERS, op.gesperrte_dofs, aktiv=op.aktiv, schraeg=op.schraeg
        )
        _gleich(
            teil.mehrgitterstruktur(),
            _frisch(frisch.mit_sperren(kontakt.sperren(_teilmenge(kontakt)))),
        )
