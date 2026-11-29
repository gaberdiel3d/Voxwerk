# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Mehrere Lastfälle teilen sich Matrix und Zerlegung (Nutzer, 13.11.2026).

Echte Aufgaben haben mehrere Lastfälle. Die Optimierung teilt schon die Zerlegung je Iteration;
die Festigkeitsprüfung, das Spannungsbild, die Kurzrechnung der Ausrichtung und der Nachweis am Netz
bauten die Matrix und die Zerlegung dagegen je Lastfall neu. Hier: einmal zusammenbauen, einmal
zerlegen, danach alle rechten Seiten lösen. Das Ergebnis ist je Lastfall dasselbe.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest
from test_kette_mit_filter import aufgabe as kragarm

from voxwerk.core import Gitter, Lastfall
from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.material import OrthotropeKennwerte, steifigkeit

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
C = steifigkeit(PLA)


def _fest_links(g: Gitter) -> np.ndarray:
    j, k = np.meshgrid(np.arange(g.nely + 1), np.arange(g.nelz + 1), indexing="ij")
    return g.freiheitsgrade(g.knotennummer(0, j.ravel(), k.ravel()))


def _kraefte(g: Gitter, anzahl: int) -> list[np.ndarray]:
    rng = np.random.default_rng(3)
    liste = []
    for i in range(anzahl):
        f = np.zeros(g.ndof)
        knoten = g.knotennummer(g.nelx, i % (g.nely + 1), 1)
        f[3 * int(knoten) + (i % 3)] = -10.0 * (i + 1) + rng.uniform()
        liste.append(f)
    return liste


class TestLoeseMehrere:
    @pytest.mark.parametrize("verfahren", ["direkt", "mehrgitter"])
    def test_gleich_den_einzelnen_loesungen(self, verfahren):
        g = Gitter(12, 6, 5, h_mm=1.0)
        op = FEOperator(g, C, _fest_links(g))
        s = simp_skalierung(np.random.default_rng(0).uniform(0.3, 1.0, g.nel))
        kraefte = _kraefte(g, 3)
        mehrere = op.loese_mehrere(s, kraefte, verfahren=verfahren)
        for f, u in zip(kraefte, mehrere, strict=True):
            einzeln = op.loese(s, f, verfahren=verfahren)
            assert np.linalg.norm(u - einzeln) < 1e-6 * np.linalg.norm(einzeln)

    def test_zusammengebaut_und_zerlegt_wird_nur_einmal(self, monkeypatch):
        g = Gitter(8, 5, 4, h_mm=1.0)
        op = FEOperator(g, C, _fest_links(g))
        zaehler = {"bauen": 0, "zerlegen": 0}
        bauen, zerlegen = op.zusammenbauen, op.faktorisieren

        def mitzaehlen_bauen(*a, **k):
            zaehler["bauen"] += 1
            return bauen(*a, **k)

        def mitzaehlen_zerlegen(*a, **k):
            zaehler["zerlegen"] += 1
            return zerlegen(*a, **k)

        monkeypatch.setattr(op, "zusammenbauen", mitzaehlen_bauen)
        monkeypatch.setattr(op, "faktorisieren", mitzaehlen_zerlegen)
        op.loese_mehrere(simp_skalierung(np.ones(g.nel)), _kraefte(g, 4), verfahren="direkt")
        assert zaehler == {"bauen": 1, "zerlegen": 1}

    def test_ohne_kraefte_kommt_eine_leere_liste(self):
        g = Gitter(4, 3, 3, h_mm=1.0)
        op = FEOperator(g, C, _fest_links(g))
        assert op.loese_mehrere(simp_skalierung(np.ones(g.nel)), []) == []

    def test_eine_kraft_am_lager_wird_abgewiesen(self):
        g = Gitter(4, 3, 3, h_mm=1.0)
        op = FEOperator(g, C, _fest_links(g))
        f = np.zeros(g.ndof)
        f[int(_fest_links(g)[0])] = 1.0
        with pytest.raises(ValueError, match="gesperrten Freiheitsgraden"):
            op.loese_mehrere(simp_skalierung(np.ones(g.nel)), [f])

    def test_falsche_form_wird_gemeldet(self):
        g = Gitter(4, 3, 3, h_mm=1.0)
        op = FEOperator(g, C, _fest_links(g))
        with pytest.raises(ValueError, match="Form"):
            op.loese_mehrere(simp_skalierung(np.ones(g.nel)), [np.zeros(5)])


def _mit_drei_lastfaellen():
    a = kragarm(nelx=8, nely=5, nelz=3)
    kraefte = _kraefte(a.gitter, 3)
    # Lastfaelle am freien Ende, nicht am Lager
    return replace(a, lastfaelle=tuple(Lastfall(i + 1, f) for i, f in enumerate(kraefte)))


@pytest.fixture
def zaehler(monkeypatch):
    """Zählt Zusammenbau und Zerlegung über alle Operatoren."""
    stand = {"bauen": 0, "zerlegen": 0}
    bauen, zerlegen = FEOperator.zusammenbauen, FEOperator.faktorisieren

    def b(self, *a, **k):
        stand["bauen"] += 1
        return bauen(self, *a, **k)

    def z(self, *a, **k):
        stand["zerlegen"] += 1
        return zerlegen(self, *a, **k)

    monkeypatch.setattr(FEOperator, "zusammenbauen", b)
    monkeypatch.setattr(FEOperator, "faktorisieren", z)
    return stand


class TestDieStellenTeilen:
    def test_spannungsbild_aus_der_mittleren_pruefung(self, zaehler):
        from voxwerk.strength.pruefung import pruefe_festigkeit
        from voxwerk.strength.spannungsbild import spannungsbild

        a = _mit_drei_lastfaellen()
        rho = np.ones(a.gitter.nel)
        rho[a.gitter.nel // 2] = 0.0
        referenz = spannungsbild(a, rho)
        voll = pruefe_festigkeit(a, np.ones_like(rho), mit_spannungsbild=True)
        teil = pruefe_festigkeit(a, rho, mit_spannungsbild=True)
        vorher = zaehler.copy()
        bild = spannungsbild(a, rho, original=voll.von_mises_mpa, optimiert=teil.von_mises_mpa)
        assert zaehler == vorher
        np.testing.assert_allclose(bild.original, referenz.original)
        np.testing.assert_allclose(bild.optimiert, referenz.optimiert)

    def test_die_festigkeitspruefung_zerlegt_je_stufe_einmal(self, zaehler):
        from voxwerk.strength.pruefung import STUFEN, pruefe_festigkeit

        a = _mit_drei_lastfaellen()
        dichte = np.where(a.zonen.leer, 0.0, 1.0)
        pruefe_festigkeit(a, dichte, verfahren="direkt")
        assert zaehler["bauen"] == len(STUFEN)
        assert zaehler["zerlegen"] == len(STUFEN)

    def test_die_festigkeitspruefung_liefert_dasselbe_wie_vorher(self):
        """Gegen die einzeln gerechnete Auslastung je Lastfall."""
        from voxwerk.strength.pruefung import pruefe_festigkeit

        a = _mit_drei_lastfaellen()
        dichte = np.where(a.zonen.leer, 0.0, 1.0)
        gesamt = pruefe_festigkeit(a, dichte, verfahren="direkt").auslastung()
        einzeln = [
            pruefe_festigkeit(
                replace(a, lastfaelle=(Lastfall(1, f.kraft_N),)), dichte, verfahren="direkt"
            ).auslastung()
            for f in a.lastfaelle
        ]
        assert gesamt == pytest.approx(max(einzeln), rel=1e-9)

    def test_das_spannungsbild_zerlegt_je_zustand_einmal(self, zaehler):
        from voxwerk.strength.spannungsbild import spannungsbild

        a = _mit_drei_lastfaellen()
        dichte = np.where(a.zonen.leer, 0.0, 1.0)
        spannungsbild(a, dichte)
        assert zaehler["bauen"] == 2 and zaehler["zerlegen"] == 2  # Original und optimiert

    def test_das_spannungsbild_ist_die_huellkurve_der_einzelnen(self):
        from voxwerk.strength.spannungsbild import spannungsbild

        a = _mit_drei_lastfaellen()
        dichte = np.where(a.zonen.leer, 0.0, 1.0)
        gesamt = spannungsbild(a, dichte).original
        einzeln = np.max(
            [
                spannungsbild(replace(a, lastfaelle=(Lastfall(1, f.kraft_N),)), dichte).original
                for f in a.lastfaelle
            ],
            axis=0,
        )
        assert np.allclose(gesamt, einzeln, rtol=1e-9, atol=1e-12 * float(np.abs(einzeln).max()))

    def test_die_kurzrechnung_zerlegt_je_lage_einmal(self, zaehler):
        from voxwerk.manufacturing.orientation import bewerte_festigkeit

        a = _mit_drei_lastfaellen()
        bewerte_festigkeit(a, verfahren="direkt")
        assert zaehler["bauen"] == 1 and zaehler["zerlegen"] == 1

    def test_die_nachgiebigkeit_voll_zerlegt_einmal(self, zaehler):
        from voxwerk.optimize.nachrechnung import nachgiebigkeit_vollstaendig_gefuellt

        nachgiebigkeit_vollstaendig_gefuellt(_mit_drei_lastfaellen(), verfahren="direkt")
        assert zaehler["bauen"] == 1 and zaehler["zerlegen"] == 1


class TestAmNetz:
    def _basis(self):
        from voxwerk.validation.tetraeder_fe import baue_basis, quadernetz

        knoten, tets = quadernetz((20.0, 8.0, 6.0), (10, 4, 3))
        return baue_basis(knoten, tets, ordnung=2)

    def _gesperrt(self, basis):
        from voxwerk.validation.tetraeder_fe import doflagen

        orte = doflagen(basis)
        return np.flatnonzero(orte[:, 0] < 1e-9)

    def _krafte(self, basis, anzahl):
        from voxwerk.validation.tetraeder_fe import flaechenlast

        return [
            flaechenlast(basis, lambda m: np.isclose(m[0], 20.0), (0.0, 0.1 * (i + 1), -0.2))
            for i in range(anzahl)
        ]

    @pytest.mark.parametrize("loeser", ["superlu", "iterativ"])
    def test_gleich_den_einzelnen_loesungen(self, loeser):
        from voxwerk.validation.tetraeder_fe import (
            loese_tetraeder,
            loese_tetraeder_mehrere,
        )

        basis = self._basis()
        gesperrt = self._gesperrt(basis)
        kraefte = self._krafte(basis, 3)
        mehrere = loese_tetraeder_mehrere(basis, C, gesperrt, kraefte, loeser=loeser)
        assert len(mehrere) == 3
        for f, m in zip(kraefte, mehrere, strict=True):
            einzeln = loese_tetraeder(basis, C, gesperrt, f, loeser=loeser)
            assert np.linalg.norm(m.verschiebung - einzeln.verschiebung) < 1e-6 * np.linalg.norm(
                einzeln.verschiebung
            )
            assert m.nachgiebigkeit == pytest.approx(einzeln.nachgiebigkeit, rel=1e-6)

    def test_die_steifigkeit_wird_nur_einmal_zusammengesetzt(self, monkeypatch):
        import voxwerk.validation.tetraeder_fe as tet

        zaehler = []
        echt = tet.steifigkeitsmatrix

        def zaehle(*a, **k):
            zaehler.append(1)
            return echt(*a, **k)

        monkeypatch.setattr(tet, "steifigkeitsmatrix", zaehle)
        basis = self._basis()
        tet.loese_tetraeder_mehrere(
            basis, C, self._gesperrt(basis), self._krafte(basis, 3), loeser="superlu"
        )
        assert len(zaehler) == 1

    def test_ohne_kraefte_oder_ohne_lager_wird_gemeldet(self):
        from voxwerk.validation.tetraeder_fe import loese_tetraeder_mehrere

        basis = self._basis()
        with pytest.raises(ValueError, match="keine Last|Kraftvektor"):
            loese_tetraeder_mehrere(basis, C, self._gesperrt(basis), [])
        with pytest.raises(ValueError, match="Lager"):
            loese_tetraeder_mehrere(basis, C, np.array([], dtype=np.int64), self._krafte(basis, 1))

    def test_das_ergebnis_hat_je_lastfall_seinen_eintrag(self):
        from voxwerk.validation.tetraeder_fe import loese_tetraeder_mehrere

        basis = self._basis()
        mehrere = loese_tetraeder_mehrere(
            basis, C, self._gesperrt(basis), self._krafte(basis, 2), loeser="superlu"
        )
        assert [m.ndof for m in mehrere] == [basis.N, basis.N]
        assert all(m.loeser == "superlu" for m in mehrere)
