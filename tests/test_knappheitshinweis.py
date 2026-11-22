# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Hinweis bei knapper Auflösung des Mindestdurchmessers (14.11.2026).

Messung (x achse test, 35 %): Bei 3 Voxeln je Mindestdurchmesser fallen einzelne Streben
knapp unter das Soll aus (0,45 % der Fläche zu dünn), bei 4 Voxeln praktisch nicht (0,01 %).
Der Mindestdurchmesser bleibt die Einstellung des Nutzers; es gibt nur einen Hinweis.
"""

from __future__ import annotations

from voxwerk.config.lesen import DruckerVorgaben, vorgabenwarnungen
from voxwerk.core.problem import VOXELTEILER, knappheitshinweis, rechenhinweis


class TestKnappheitshinweis:
    def test_bei_drei_voxeln_wird_gewarnt(self):
        text = knappheitshinweis(4.0, 4.0 / 3.0)
        assert text is not None
        assert "Voxel" in text and "bleibt" in text

    def test_bei_vier_voxeln_nicht(self):
        assert knappheitshinweis(4.0, 1.0) is None

    def test_bei_mehr_als_vier_voxeln_nicht(self):
        assert knappheitshinweis(4.0, 0.5) is None

    def test_wenn_die_rechenuntergrenze_bindet_kommt_nur_der_alte_hinweis(self):
        h = 2.0  # 3 * 2 = 6 mm > 4 mm: es gilt 6 mm, der alte Satz erklärt das
        assert rechenhinweis(4.0, h) is not None
        assert knappheitshinweis(4.0, h) is None

    def test_der_text_nennt_die_empfohlene_voxelkante(self):
        assert "1 mm" in knappheitshinweis(4.0, 4.0 / 3.0)

    def test_der_wert_des_nutzers_wird_nicht_veraendert(self):
        from voxwerk.core.problem import wirksamer_mindestdurchmesser

        w = wirksamer_mindestdurchmesser(4.0, 4.0 / 3.0)
        assert w.wert == 4.0 and w.bindet == "druck" and VOXELTEILER == 3.0


def _angezeigte_voxelzahl(text: str) -> str:
    """Die Zahl im Satz "umfasst nur <zahl> Voxel"."""
    _, _, rest = text.partition("umfasst nur ")
    assert rest, text
    return rest.split(" ", 1)[0]


class TestAnzeigeUndGrenzfaelle:
    def test_knapp_unter_vier_voxeln_zeigt_nicht_vier(self):
        text = knappheitshinweis(3.99, 1.0)
        assert text is not None
        zahl = _angezeigte_voxelzahl(text)
        assert zahl == "3.99"
        assert float(zahl) < 4.0

    def test_dreikommaneunneunsieben_voxel_zeigt_nicht_vier(self):
        text = knappheitshinweis(3.997, 1.0)
        assert text is not None
        assert "nur 4 Voxel" not in text
        assert float(_angezeigte_voxelzahl(text)) < 4.0

    def test_abrunden_verliert_keine_hundertstel_durch_gleitkomma(self):
        # 2.8 / 0.8 = 3.4999999999999996 in float64; angezeigt werden soll 3.5, nicht 3.49
        assert 2.8 / 0.8 < 3.5
        assert _angezeigte_voxelzahl(knappheitshinweis(2.8, 0.8)) == "3.5"

    def test_drei_voxel_werden_als_drei_angezeigt(self):
        assert _angezeigte_voxelzahl(knappheitshinweis(4.0, 4.0 / 3.0)) == "3"

    def test_rundungsrauschen_bei_vier_voxeln_gibt_keinen_hinweis(self):
        assert knappheitshinweis(1.2, 0.3) is None
        # 1.2 / 0.3 ist in float64 genau 4; das Rauschen selbst wird hier erzeugt:
        # knapp unter 4 Voxeln, aber innerhalb der Gleichstandstoleranz 1e-9
        h = 1.0 * (1.0 + 5e-10)
        assert 4.0 / h < 4.0
        assert knappheitshinweis(4.0, h) is None

    def test_gleichstand_mit_der_rechenuntergrenze_gibt_nie_beide_hinweise(self):
        from voxwerk.core.problem import wirksamer_mindestdurchmesser

        d = 3.0
        for faktor in (1.0 + 5e-10, 1.0 - 5e-10):
            h = (d / VOXELTEILER) * faktor
            w = wirksamer_mindestdurchmesser(d, h)
            # 5e-10 liegt innerhalb der Gleichstandstoleranz 1e-9: es bindet die Druckbarkeit
            assert w.bindet == "druck"
            rechnen = rechenhinweis(d, h)
            knapp = knappheitshinweis(d, h)
            assert rechnen is None
            assert knapp is not None  # rund 3 Voxel je Mindestdurchmesser
            assert _angezeigte_voxelzahl(knapp) in ("2.99", "3")


class TestInDerAufgabe:
    def test_der_hinweis_steht_genau_einmal_auch_wenn_schon_uebergeben(self):
        from test_core_problem import DRUCKER, baue_aufgabe

        # DRUCKER: Mindestdurchmesser 3 mm, baue_aufgabe: Voxelkante 1 mm -> 3 Voxel
        text = knappheitshinweis(DRUCKER.min_durchmesser_xy_mm, 1.0)
        assert text is not None
        aufgabe = baue_aufgabe(warnungen=(text,))
        assert aufgabe.warnungen.count(text) == 1

    def test_ohne_uebergabe_steht_er_ebenfalls_genau_einmal(self):
        from test_core_problem import DRUCKER, baue_aufgabe

        text = knappheitshinweis(DRUCKER.min_durchmesser_xy_mm, 1.0)
        assert baue_aufgabe().warnungen.count(text) == 1


class TestInDenVorgabenwarnungen:
    def _drucker(self, d):
        return DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=d,
        )

    def test_der_hinweis_steht_in_der_liste(self):
        hinweise = vorgabenwarnungen(self._drucker(4.0), 4.0 / 3.0, ())
        assert any("Voxel" in h and "knapp" in h for h in hinweise)

    def test_bei_feiner_voxelkante_steht_er_nicht_da(self):
        hinweise = vorgabenwarnungen(self._drucker(4.0), 1.0, ())
        assert not any("knapp" in h for h in hinweise)
