# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Volumenlasten (Fliehkraft, Schwerkraft) sind keine Lasteinleitung (13.11.2026).

Fund beim Beispiel `x achse test` mit Fliehkraft: Die Lasteinleitungszone wurde aus allen Knoten
mit Kraft ungleich null gebildet. Eine Volumenlast trifft jeden Knoten, also galt das ganze Bauteil
als Lasteinleitungszone, und der Lauf brach ab ("kein Element bewertbar"). Auch der Lastschutz vor
dem Ueberhangfilter und die Pruefung "Lastknoten ohne Material" hingen daran.
"""

from __future__ import annotations

import numpy as np
import pytest
from test_lastarten_gesamt import EXTRAS, GRUND, _aufgabe, _daten, ordner  # noqa: F401

from voxwerk.core import Lastfall


class TestLastfallMerktDieAngriffsknoten:
    def test_ohne_angabe_gelten_alle_knoten_mit_kraft(self):
        f = np.zeros(12)
        f[[0, 7]] = 1.0
        assert Lastfall(1, f).angriffsknoten.tolist() == [0, 2]

    def test_mit_einleitung_gelten_nur_deren_knoten(self):
        f = np.ones(12)
        e = np.zeros(12)
        e[4] = 1.0
        assert Lastfall(1, f, einleitung_N=e).angriffsknoten.tolist() == [1]

    def test_eine_leere_einleitung_ist_erlaubt(self):
        assert Lastfall(1, np.ones(6), einleitung_N=np.zeros(6)).angriffsknoten.size == 0

    def test_falsche_form_der_einleitung_wird_gemeldet(self):
        with pytest.raises(ValueError, match="Einleitung"):
            Lastfall(1, np.ones(6), einleitung_N=np.zeros(3))


@pytest.mark.parametrize("art", ["fliehkraft", "schwerkraft"])
class TestVolumenlastImAufbau:
    def test_nur_die_flaechenlast_ist_angriff(self, ordner, art):  # noqa: F811
        ohne = _aufgabe(ordner, _daten(kraefte=[GRUND])).aufgabe.lastfaelle[0]
        mit = _aufgabe(ordner, _daten(kraefte=[GRUND], extras=EXTRAS[art])).aufgabe.lastfaelle[0]
        # die Gesamtlast hat sich geaendert, die Angriffsknoten nicht
        assert np.count_nonzero(mit.kraft_N) > np.count_nonzero(ohne.kraft_N)
        assert mit.angriffsknoten.tolist() == ohne.angriffsknoten.tolist()

    def test_das_bauteil_bleibt_zu_grossen_teilen_bewertbar(self, ordner, art):  # noqa: F811
        from voxwerk.strength.auswertung import lasteinleitungszone_der_aufgabe

        aufgabe = _aufgabe(ordner, _daten(kraefte=[GRUND], extras=EXTRAS[art])).aufgabe
        zone = lasteinleitungszone_der_aufgabe(aufgabe)
        assert np.count_nonzero(zone & aufgabe.zonen.aktiv) < 0.9 * aufgabe.zonen.n_aktiv

    def test_der_lastschutz_vor_dem_ueberhangfilter_bleibt_klein(self, ordner, art):  # noqa: F811
        from voxwerk.optimize.lauf import lastschutz_der_aufgabe

        aufgabe = _aufgabe(ordner, _daten(kraefte=[GRUND], extras=EXTRAS[art])).aufgabe
        assert lastschutz_der_aufgabe(aufgabe).size < 0.5 * aufgabe.zonen.n_aktiv
