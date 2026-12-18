# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zur Empfehlung, wenn die Festigkeit nicht hält.

**Nutzerentscheidung 18.12.2026.** Bis dahin rechnete das Programm bei überschrittener Festigkeit
bis zu dreimal mit geringerer Gewichtsreduktion selbst nach (Konzept, "Ablauf" Schritt 5). Am
Wandwinkel (0,8 mm) kostete das 137 min neben 88 min Optimierung, ohne Fortschrittsanzeige, und am
Kopfhalter bewertete es jeden Durchlauf am rohen Feld mit der Schwelle 0,5 -- 10,244 gegen 5,099
am gelieferten Bauteil --, sodass nie ein Durchlauf "hält" melden konnte. Seitdem schätzt das
Programm **eine** Reduktion mit der Formel des Konzepts und legt sie dem Nutzer vor; neu gerechnet
wird nur auf seinen Wunsch (Fenster: Rückfrage nach dem Lauf; Kommandozeile: Hinweis).

Konzept, "Vorgaben": `V_neu = V * (1 + 0,5 * (r - 1))`, `r` = Index geteilt durch die Grenze.
"""

from __future__ import annotations

import json
from dataclasses import replace

import pytest
from test_kette_mit_filter import aufgabe as kragarm

from voxwerk.core.problem import REDUKTION_MIN_PROZENT, Zielvorgabe
from voxwerk.optimize.nachrechnung import (
    ANNAEHERUNG,
    GRUND_AM_RAND,
    GRUND_EINGESCHACHTELT,
    GRUND_FORMEL,
    GRUND_VOLL_REICHT_NICHT,
    Empfehlung,
    empfehle_reduktion,
    lies_empfehlung,
    naechster_volumenanteil,
)


def aufgabe(reduktion: float = 60.0):
    """Der Kragarm der übrigen Tests, mit frei wählbarem Ziel; gerechnet wird hier nichts."""
    return replace(kragarm(nelx=6, nely=5, nelz=3), ziel=Zielvorgabe(reduktion))


class TestDasNaechsteVolumen:
    """`V_neu = V * (1 + 0,5 * (r - 1))`."""

    def test_die_formel_steht_so_im_konzept(self):
        assert naechster_volumenanteil(0.40, 1.5) == pytest.approx(0.40 * 1.25)
        assert ANNAEHERUNG == 0.5

    def test_sie_geht_nur_den_halben_weg(self):
        """Der Daempfungsfaktor ist der Unterschied zu `V * r`.

        Ohne ihn waere die Nachrechnung ein Newton-Schritt auf eine Groesse,
        die nicht linear vom Volumen abhaengt -- und schoesse ueber. Mit 0,5
        naehert sie sich von unten an und liefert eher einen Durchlauf mehr
        als eine zu grosse Reduktion.
        """
        voll = 0.40 * 1.5
        gedaempft = naechster_volumenanteil(0.40, 1.5)
        assert gedaempft < voll
        assert gedaempft > 0.40

    @pytest.mark.parametrize("r", [1.05, 1.2, 2.0, 5.0])
    def test_mehr_ueberschreitung_heisst_mehr_volumen(self, r: float):
        assert naechster_volumenanteil(0.40, r) > 0.40

    def test_bei_r_gleich_eins_gaebe_es_nichts_zu_tun(self):
        """Kein stiller Rueckgabewert: Wer die Formel bei `r <= 1` aufruft,
        hat die Abbruchbedingung vergessen, und das soll auffallen."""
        with pytest.raises(ValueError, match="nur bei einer Überschreitung"):
            naechster_volumenanteil(0.40, 1.0)

    @pytest.mark.parametrize("anteil", [0.0, -0.1, 1.5, float("nan")])
    def test_ein_unbrauchbarer_anteil_wird_gemeldet(self, anteil: float):
        with pytest.raises(ValueError, match="Volumenanteil"):
            naechster_volumenanteil(anteil, 1.5)

    def test_das_ergebnis_darf_ueber_eins_liegen(self):
        """Die Formel rechnet, sie urteilt nicht.

        Ein Wert ueber 1 heisst "der ganze Entwurfsraum reicht nicht" -- das
        ist eine Aussage, die der Aufrufer dem Nutzer weitergeben muss, und
        keine, die hier stillschweigend auf 1 gekappt werden darf.
        """
        assert naechster_volumenanteil(0.9, 3.0) > 1.0


class TestDieVorabpruefung:
    """Der vollstaendig gefuellte Entwurfsraum als Untergrenze."""

    def test_sie_laesst_leere_zonen_leer(self):
        """Eine leere Zone ist eine Vorgabe des Nutzers. Sie zu fuellen hiesse,
        eine Aufgabe nachzuweisen, die niemand gestellt hat -- und das
        Ergebnis waere zu guenstig."""
        import numpy as np

        from voxwerk.core.problem import Zonen
        from voxwerk.optimize.nachrechnung import volles_dichtefeld

        a = kragarm(nelx=6, nely=5, nelz=3)
        leer = np.zeros(a.gitter.nel, dtype=bool)
        leer[:4] = True
        mit_leer = replace(
            a,
            zonen=Zonen(
                aktiv=~leer,
                fest=np.zeros(a.gitter.nel, dtype=bool),
                leer=leer,
            ),
        )
        feld = volles_dichtefeld(mit_leer)
        assert feld[:4].tolist() == [0.0, 0.0, 0.0, 0.0]
        assert feld[4:].min() == 1.0

    def test_sie_stimmt_mit_dem_nachweis_am_vollen_feld(self):
        from voxwerk.optimize.nachrechnung import (
            auslastung_vollstaendig_gefuellt,
            volles_dichtefeld,
        )
        from voxwerk.strength import pruefe_festigkeit

        a = kragarm(nelx=8, nely=5, nelz=3, last_N=80.0)
        erwartet = pruefe_festigkeit(a, volles_dichtefeld(a)).auslastung()
        assert auslastung_vollstaendig_gefuellt(a) == pytest.approx(erwartet)


class TestDieEmpfehlung:
    def test_haelt_das_bauteil_gibt_es_keine(self):
        assert empfehle_reduktion(aufgabe(60.0), auslastung=0.95, auslastung_voll=0.2) is None
        assert empfehle_reduktion(aufgabe(60.0), auslastung=1.0, auslastung_voll=0.2) is None

    def test_ein_schritt_der_formel_abgerundet(self):
        """Am Kopfhalter: 85 % bestellt, Auslastung 5,099 -> V 0,15 * (1 + 0,5 * 4,099) = 0,457."""
        e = empfehle_reduktion(aufgabe(85.0), auslastung=5.099, auslastung_voll=0.493)
        assert e.reduktion_empfohlen == 54  # 54,26 % abgerundet: eher etwas mehr Material
        assert not e.eingeschachtelt
        assert e.grund == GRUND_FORMEL
        assert e.reduktion_bestellt == pytest.approx(85.0)
        assert e.auslastung == pytest.approx(5.099)

    def test_schiesst_die_formel_ueber_den_raum_wird_die_mitte_empfohlen(self):
        """20 % bestellt, Auslastung 3: Formel 0,8 * 2 = 1,6 > 1. Der volle Raum hält (0,4), also
        liegt die Antwort zwischen 0,8 und 1; empfohlen ist die Mitte 0,9, also 10 %."""
        e = empfehle_reduktion(aufgabe(20.0), auslastung=3.0, auslastung_voll=0.4)
        assert e.reduktion_empfohlen == 10
        assert e.eingeschachtelt
        assert e.grund == GRUND_EINGESCHACHTELT

    def test_haelt_der_volle_raum_nicht_hilft_kein_material(self):
        e = empfehle_reduktion(aufgabe(60.0), auslastung=3.0, auslastung_voll=1.2)
        assert e.reduktion_empfohlen is None
        assert e.grund == GRUND_VOLL_REICHT_NICHT

    def test_nie_mehr_reduktion_als_bestellt(self):
        """Knapp über der Grenze ergibt die Formel fast dasselbe Volumen; die Empfehlung muss
        trotzdem unter der bestellten Reduktion liegen, sonst rechnete "Weiter" dasselbe."""
        e = empfehle_reduktion(aufgabe(60.0), auslastung=1.001, auslastung_voll=0.2)
        assert e.reduktion_empfohlen is not None and e.reduktion_empfohlen < 60.0

    def test_an_der_untergrenze_wird_auf_sie_gesetzt(self):
        e = empfehle_reduktion(aufgabe(8.0), auslastung=1.5, auslastung_voll=0.2)
        assert e.reduktion_empfohlen == int(REDUKTION_MIN_PROZENT)

    def test_steht_die_reduktion_schon_an_der_untergrenze_gibt_es_keine(self):
        e = empfehle_reduktion(aufgabe(REDUKTION_MIN_PROZENT), auslastung=1.5, auslastung_voll=0.2)
        assert e.reduktion_empfohlen is None
        assert e.grund == GRUND_AM_RAND

    def test_ohne_pruefung_des_vollen_raums_rechnet_die_formel_trotzdem(self):
        e = empfehle_reduktion(aufgabe(85.0), auslastung=5.099, auslastung_voll=None)
        assert e.reduktion_empfohlen == 54

    @pytest.mark.parametrize("schlecht", [float("nan"), float("inf"), -1.0])
    def test_eine_unbrauchbare_auslastung_wird_gemeldet(self, schlecht: float):
        with pytest.raises(ValueError, match="Auslastung"):
            empfehle_reduktion(aufgabe(60.0), auslastung=schlecht, auslastung_voll=0.2)

    def test_das_ziel_der_aufgabe_bleibt(self):
        a = aufgabe(85.0)
        empfehle_reduktion(a, auslastung=5.099, auslastung_voll=0.493)
        assert a.ziel.gewichtsreduktion_prozent == pytest.approx(85.0)

    def test_der_text_nennt_auslastung_empfehlung_und_dass_es_eine_schaetzung_ist(self):
        e = empfehle_reduktion(aufgabe(85.0), auslastung=5.099, auslastung_voll=0.493)
        text = e.text()
        assert "5,099" in text and "54 %" in text and "85 %" in text
        assert "Schätzung" in text


class TestImStatus:
    def test_als_json_und_zurueck(self):
        e = empfehle_reduktion(aufgabe(85.0), auslastung=5.099, auslastung_voll=0.493)
        assert Empfehlung.aus_json(json.loads(json.dumps(e.als_json()))) == e

    def test_aus_der_statusdatei_gelesen(self, tmp_path):
        from voxwerk.urteil import Gesamturteil, schreibe_status

        e = empfehle_reduktion(aufgabe(85.0), auslastung=5.099, auslastung_voll=0.493)
        schreibe_status(tmp_path / "status.json", Gesamturteil(), empfehlung=e.als_json())
        assert lies_empfehlung(tmp_path) == e

    def test_ohne_empfehlung_steht_keine_drin(self, tmp_path):
        from voxwerk.urteil import Gesamturteil, schreibe_status

        schreibe_status(tmp_path / "status.json", Gesamturteil())
        assert "empfehlung" not in json.loads((tmp_path / "status.json").read_text("utf-8"))
        assert lies_empfehlung(tmp_path) is None

    def test_ohne_statusdatei_gibt_es_keine(self, tmp_path):
        assert lies_empfehlung(tmp_path) is None
