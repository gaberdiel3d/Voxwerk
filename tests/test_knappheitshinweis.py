"""Hinweis bei knapper Auflösung des Mindestdurchmessers (14.11.2026).

Messung (x achse test, 35 %): Bei 3 Voxeln je Mindestdurchmesser fallen einzelne Streben
knapp unter das Soll aus (0,45 % der Fläche zu dünn), bei 4 Voxeln praktisch nicht (0,01 %).
Der Mindestdurchmesser bleibt die Einstellung des Nutzers; es gibt nur einen Hinweis.
"""

from __future__ import annotations

from strukturoptimierer.config.lesen import DruckerVorgaben, vorgabenwarnungen
from strukturoptimierer.core.problem import VOXELTEILER, knappheitshinweis, rechenhinweis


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
        from strukturoptimierer.core.problem import wirksamer_mindestdurchmesser

        w = wirksamer_mindestdurchmesser(4.0, 4.0 / 3.0)
        assert w.wert == 4.0 and w.bindet == "druck" and VOXELTEILER == 3.0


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
