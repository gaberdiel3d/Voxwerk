# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Lauf endet, wenn er auskonvergiert ist, frühestens nach der Fortsetzung (25.11.2026).

Gemessen am Wandwinkel2 (1,2 mm): 110 statt 150 Iterationen ergaben Nachgiebigkeit +0,2 %,
Auslastung 0,157 gegen 0,156, dasselbe Urteil, 2,7 % der Material-Voxel anders, 25,2 statt 33,5
Minuten. Kriterium nach dem Muster von Abaqus (Zieländerung unter 0,1 % **und** mittlere
Dichteänderung unter 0,005), über mehrere Iterationen, Masse eingehalten, gleiche Phase.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from voxwerk.optimize import Konstanten
from voxwerk.optimize.schleife import konvergiert

ZIEL = 0.25


def _zeile(i, c=10.0, rms=0.001, v=ZIEL, phase=None):
    # p und beta nach dem festen Plan; konvergiert() prueft sie statt der Iterationsnummer.
    plan = Konstanten()
    return SimpleNamespace(
        iteration=i,
        nachgiebigkeit=c,
        aenderung_rms=rms,
        volumenanteil=v,
        phase=phase,
        strafexponent=plan.strafexponent(i),
        beta=plan.beta(i),
    )


def _k(**w):
    return Konstanten(konvergenz_abbruch=True, **w)


class TestKonvergiert:
    def test_ruhig_nach_der_fortsetzung_ist_konvergiert(self):
        k = _k()
        ab = k.fortsetzung_fertig_ab
        p = [_zeile(i) for i in range(ab, ab + k.konvergenz_fenster)]
        assert konvergiert(p, k, ZIEL)

    def test_vor_dem_ende_der_fortsetzung_nie(self):
        k = _k()
        ab = k.fortsetzung_fertig_ab
        p = [_zeile(i) for i in range(ab - k.konvergenz_fenster, ab)]
        assert not konvergiert(p, k, ZIEL)

    def test_zu_kurzes_protokoll_nicht(self):
        k = _k()
        ab = k.fortsetzung_fertig_ab
        assert not konvergiert([_zeile(ab + 5)], k, ZIEL)

    def test_grosse_dichteaenderung_nicht(self):
        k = _k()
        ab = k.fortsetzung_fertig_ab
        p = [_zeile(i) for i in range(ab, ab + k.konvergenz_fenster)]
        p[-1] = _zeile(p[-1].iteration, rms=0.02)
        assert not konvergiert(p, k, ZIEL)

    def test_grosse_zielaenderung_nicht(self):
        k = _k()
        ab = k.fortsetzung_fertig_ab
        p = [_zeile(i, c=10.0) for i in range(ab, ab + k.konvergenz_fenster)]
        p[-1] = _zeile(p[-1].iteration, c=10.05)  # +0,5 %
        assert not konvergiert(p, k, ZIEL)

    def test_masse_daneben_nicht(self):
        k = _k()
        ab = k.fortsetzung_fertig_ab
        p = [_zeile(i, v=ZIEL * 1.03) for i in range(ab, ab + k.konvergenz_fenster)]
        assert not konvergiert(p, k, ZIEL)

    def test_wechselnde_phase_nicht(self):
        """Eine ausgesetzte b1n-Iteration hat eine andere Nachgiebigkeit; da wird nicht gestoppt."""
        k = _k()
        ab = k.fortsetzung_fertig_ab
        p = [_zeile(i, phase="b1n") for i in range(ab, ab + k.konvergenz_fenster)]
        p[1] = _zeile(p[1].iteration, phase="v0")
        assert not konvergiert(p, k, ZIEL)

    def test_ausgeschaltet_nie(self):
        k = Konstanten()
        assert not k.konvergenz_abbruch
        ab = k.fortsetzung_fertig_ab
        p = [_zeile(i) for i in range(ab, ab + k.konvergenz_fenster)]
        assert not konvergiert(p, k, ZIEL)


class TestKonstanten:
    @pytest.mark.parametrize(
        "w",
        [
            {"konvergenz_fenster": 1},
            {"konvergenz_aenderung_rms": 0.0},
            {"konvergenz_zielaenderung": -1.0},
        ],
    )
    def test_unsinnige_werte_werden_abgelehnt(self, w):
        with pytest.raises(ValueError, match="Konvergenz"):
            Konstanten(**w)

    def test_voreinstellung(self):
        k = Konstanten()
        assert (k.konvergenz_fenster, k.konvergenz_aenderung_rms, k.konvergenz_zielaenderung) == (
            3,
            0.005,
            0.001,
        )


def test_das_produkt_schaltet_den_abbruch_ein():
    import inspect

    from voxwerk import projekt

    assert "konvergenz_abbruch=True" in inspect.getsource(projekt.rechne_projekt)


def test_die_schleife_bricht_konvergiert_ab():
    """Kleine Aufgabe, schnelle Fortsetzung: der Lauf endet vor der Obergrenze mit 'konvergiert'."""
    from test_mindestgroesse_b1n import aufgabe

    from voxwerk.optimize.lauf import fuehre_lauf_aus

    a = aufgabe()
    k = Konstanten(strafexponent_alle=2, beta_alle=3, max_iterationen=120, konvergenz_abbruch=True)
    lauf = fuehre_lauf_aus(a, konstanten=k)
    e = lauf.ergebnis
    assert e.abbruchgrund == "konvergiert", (e.iterationen, e.protokoll[-1])
    assert e.iterationen < 120
    assert e.protokoll[-1].iteration >= k.fortsetzung_fertig_ab


def test_die_zonenstuetze_haelt_den_abbruch_nicht_auf():
    """MMA haelt die aktive Bedingung knapp ueber der Grenze; das entscheidet `Zulaessigkeit`.

    Fontblock 29.11.2026: Zonenstuetze 0,00104 bis 0,00109 gegen 0,001 -- verlangt, waere der
    Lauf nie konvergiert.
    """
    from voxwerk.manufacturing.ueberhang import ZONENSTUETZE_TOLERANZ

    k = _k()
    ab = k.fortsetzung_fertig_ab
    p = [_zeile(i) for i in range(ab, ab + k.konvergenz_fenster)]
    for z in p:
        z.zonenstuetze = 1.06 * ZONENSTUETZE_TOLERANZ
    assert konvergiert(p, k, ZIEL)
