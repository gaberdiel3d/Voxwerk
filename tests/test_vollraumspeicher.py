# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Zwischenspeicher für den vollen Entwurfsraum am Voxelmodell (Tempo, 29.11.2026).

Gemessen am Fontblock: 34 s Nachgiebigkeit und 49 s Festigkeit des vollen Entwurfsraums nach
jedem Lauf, obwohl beides nicht vom Ergebnis abhängt.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from test_m4_abnahme import PLA_KENNWERTE, kragarm
from test_projekt import projekt  # noqa: F401 -- Fixture

from voxwerk.core.problem import Lastfall, Zielvorgabe
from voxwerk.validation import vollraumspeicher as vs


@pytest.fixture
def aufgabe():
    return kragarm(PLA_KENNWERTE, reduktion=60.0)


class TestDerSchluessel:
    def test_gleiche_aufgabe_gleicher_schluessel(self, aufgabe):
        assert vs.schluessel_vollraum(aufgabe) == vs.schluessel_vollraum(
            kragarm(PLA_KENNWERTE, reduktion=60.0)
        )

    def test_das_ziel_geht_nicht_ein(self, aufgabe):
        """Der volle Entwurfsraum hängt nicht an der Gewichtsreduktion."""
        andere = replace(aufgabe, ziel=Zielvorgabe(gewichtsreduktion_prozent=30.0))
        assert vs.schluessel_vollraum(andere) == vs.schluessel_vollraum(aufgabe)

    def test_eine_andere_last_gibt_einen_anderen_schluessel(self, aufgabe):
        fall = aufgabe.lastfaelle[0]
        neu = Lastfall(nummer=fall.nummer, kraft_N=fall.kraft_N * 2.0, gewicht=fall.gewicht)
        andere = replace(aufgabe, lastfaelle=(neu,))
        assert vs.schluessel_vollraum(andere) != vs.schluessel_vollraum(aufgabe)

    def test_ein_anderer_werkstoff_gibt_einen_anderen_schluessel(self, aufgabe):
        f = aufgabe.material.festigkeit
        material = replace(aufgabe.material, festigkeit=replace(f, Zt_MPa=f.Zt_MPa * 0.9))
        andere = replace(aufgabe, material=material)
        assert vs.schluessel_vollraum(andere) != vs.schluessel_vollraum(aufgabe)

    def test_andere_zonen_geben_einen_anderen_schluessel(self, aufgabe):
        z = aufgabe.zonen
        leer = z.leer.copy()
        aktiv = z.aktiv.copy()
        i = int(np.flatnonzero(aktiv)[0])
        leer[i], aktiv[i] = True, False
        andere = replace(aufgabe, zonen=replace(z, aktiv=aktiv, leer=leer))
        assert vs.schluessel_vollraum(andere) != vs.schluessel_vollraum(aufgabe)

    def test_die_druckseite_des_bolzens_geht_ein(self, aufgabe):
        """Gleiche Projektoren, aber der Bolzen hält radial nur auf Druck: ein anderes Ergebnis."""
        knoten = np.setdiff1d(np.arange(aufgabe.gitter.nknoten), aufgabe.gesperrte_dofs // 3)[:2]
        q = np.tile(np.diag([1.0, 0.0, 0.0]), (2, 1, 1))
        fest = replace(
            aufgabe, schraeg_knoten=knoten, schraeg_projektoren=q, schraeg_radial=np.zeros((2, 3))
        )
        druck = replace(fest, schraeg_radial=np.tile([1.0, 0.0, 0.0], (2, 1)))
        assert vs.schluessel_vollraum(druck) != vs.schluessel_vollraum(fest)


class TestAblegenUndLesen:
    def test_nichts_da_ist_leer(self):
        assert vs.lade_vollraum("0" * 64) == {}

    def test_werte_kommen_zurueck_und_ergaenzen_sich(self):
        s = "a" * 64
        vs.speichere_vollraum(s, nachgiebigkeit=12.5)
        bild = np.linspace(0.0, 3.0, 7)
        vs.speichere_vollraum(s, auslastung=0.25, von_mises=bild)
        aus = vs.lade_vollraum(s)
        assert aus["nachgiebigkeit"] == 12.5
        assert aus["auslastung"] == 0.25
        np.testing.assert_array_equal(aus["von_mises"], bild)

    def test_kontaktmengen_kommen_je_lastfall_zurueck(self):
        """Die Kontaktmengen des vollen Raums sind der Anfang für das Original am Netz."""
        s = "c" * 64
        mengen = {1: np.array([True, False, True]), 3: np.array([False, False, True])}
        vs.speichere_vollraum(s, auslastung=0.5, kontaktmengen=mengen)
        aus = vs.lade_vollraum(s)
        assert sorted(aus["kontaktmengen"]) == [1, 3]
        for nummer, menge in mengen.items():
            assert aus["kontaktmengen"][nummer].dtype == bool
            np.testing.assert_array_equal(aus["kontaktmengen"][nummer], menge)
        assert aus["auslastung"] == 0.5

    def test_ohne_kontakt_keine_kontaktmengen(self):
        s = "d" * 64
        vs.speichere_vollraum(s, auslastung=0.5, kontaktmengen=None)
        assert "kontaktmengen" not in vs.lade_vollraum(s)

    def test_eine_kaputte_datei_heisst_nicht_da(self):
        s = "b" * 64
        vs.speicherordner().mkdir(parents=True, exist_ok=True)
        (vs.speicherordner() / f"{s}.npz").write_bytes(b"kein npz")
        assert vs.lade_vollraum(s) == {}

    def test_ein_eigener_ordner_je_test(self):
        """Mit gesetzter Umgebungsvariable liegt der Ordner darin, nicht daneben."""
        from voxwerk.validation import netzspeicher

        assert vs.speicherordner().parent == netzspeicher.speicherordner()


def test_der_zweite_lauf_holt_den_vollen_entwurfsraum_aus_dem_speicher(
    projekt: Path,  # noqa: F811
    monkeypatch,
):
    from voxwerk import projekt as modul

    zaehler = {"c": 0, "g": 0}
    echt_c, echt_g = modul.nachgiebigkeit_vollstaendig_gefuellt, modul.pruefe_vollen_entwurfsraum

    def c(*a, **k):
        zaehler["c"] += 1
        return echt_c(*a, **k)

    def g(*a, **k):
        zaehler["g"] += 1
        return echt_g(*a, **k)

    monkeypatch.setattr(modul, "nachgiebigkeit_vollstaendig_gefuellt", c)
    monkeypatch.setattr(modul, "pruefe_vollen_entwurfsraum", g)
    modul.rechne_projekt(projekt, projekt.parent / "eins", iterationen=3, melde=lambda _z: None)
    assert zaehler["c"] == 1
    nach_eins = dict(zaehler)  # die Festigkeit des vollen Raums nur, wenn die Prüfung lief
    modul.rechne_projekt(projekt, projekt.parent / "zwei", iterationen=3, melde=lambda _z: None)
    assert zaehler == nach_eins, "Der zweite Lauf hat den vollen Raum neu gerechnet."
