# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Darstellung der 3D-Ansicht: Deckkraft des Bauteils, Intensität der verdeckten Kanten."""

import pytest

from voxwerk.ui import darstellung as da


class TestStandard:
    def test_die_vorgabe_ist_massiv_mit_blassen_verdeckten_kanten(self):
        """Nutzer, 02.12.2026: massiv wie in einem CAD-Programm (vorher 0,55 durchsichtig).
        Die verdeckten Kanten bleiben für eine eingestellte Durchsicht blass und durchgezogen."""
        d = da.Darstellung()
        assert d.kanten_intensitaet == pytest.approx(0.4)
        assert d.gestrichelt is False
        assert d.deckkraft == pytest.approx(1.0)


class TestPruefung:
    def test_deckkraft_ausserhalb_wirft(self):
        for falsch in (-0.01, 1.5, -1.0, float("nan"), float("inf")):
            with pytest.raises(ValueError, match="Deckkraft"):
                da.Darstellung(deckkraft=falsch)

    def test_voellig_durchsichtig_ist_erlaubt(self):
        """Der Slider geht von 0 bis 100 % Transparenz; bei 100 % bleiben nur die Kanten."""
        assert da.DECKKRAFT_MIN == 0.0
        assert da.Darstellung(deckkraft=0.0).deckkraft == 0.0

    def test_grenzen_gelten(self):
        assert da.Darstellung(deckkraft=da.DECKKRAFT_MIN).deckkraft == da.DECKKRAFT_MIN
        assert da.Darstellung(deckkraft=1.0).deckkraft == 1.0

    def test_intensitaet_ausserhalb_wirft(self):
        for falsch in (-0.01, 1.01, float("nan"), float("inf")):
            with pytest.raises(ValueError, match="Intensität"):
                da.Darstellung(kanten_intensitaet=falsch)

    def test_intensitaet_null_und_eins_gelten(self):
        assert da.Darstellung(kanten_intensitaet=0.0).kanten_intensitaet == 0.0
        assert da.Darstellung(kanten_intensitaet=1.0).kanten_intensitaet == 1.0


class TestAblage:
    def test_ohne_eintrag_gilt_die_vorgabe(self):
        leer = {"deckkraft": None, "kanten_intensitaet": None, "gestrichelt": None}
        assert da.aus_ablage(leer) == da.Darstellung()

    def test_gespeicherte_werte_kommen_zurueck(self):
        d = da.aus_ablage({"deckkraft": "0.8", "kanten_intensitaet": "0.25", "gestrichelt": "true"})
        assert d == da.Darstellung(deckkraft=0.8, kanten_intensitaet=0.25, gestrichelt=True)

    def test_ein_wahrheitswert_darf_als_text_oder_bool_kommen(self):
        for wert in ("true", "True", "1", True):
            assert da.aus_ablage({"gestrichelt": wert}).gestrichelt is True
        for wert in ("false", "False", "0", False, None, "unsinn"):
            assert da.aus_ablage({"gestrichelt": wert}).gestrichelt is False

    def test_ein_beschaedigter_eintrag_gibt_die_vorgabe_statt_eines_absturzes(self):
        d = da.aus_ablage({"deckkraft": "viel", "kanten_intensitaet": "stark", "gestrichelt": 7})
        assert d == da.Darstellung()

    def test_ein_wert_ausserhalb_gibt_die_vorgabe_dieses_felds(self):
        d = da.aus_ablage({"deckkraft": "0.8", "kanten_intensitaet": "5"})
        assert d.deckkraft == 0.8
        assert d.kanten_intensitaet == da.Darstellung().kanten_intensitaet

    def test_alte_eintraege_der_kantenart_werden_ignoriert(self):
        """Bis 24.11.2026 stand dort `verdeckte_kanten`; die Intensität ersetzt sie."""
        assert da.aus_ablage({"verdeckte_kanten": "aus"}) == da.Darstellung()

    def test_zu_ablage_und_zurueck(self):
        d = da.Darstellung(deckkraft=0.7, kanten_intensitaet=0.9, gestrichelt=True)
        assert da.aus_ablage(da.zu_ablage(d)) == d

    def test_die_schluessel_der_ablage(self):
        assert set(da.zu_ablage(da.Darstellung())) == {
            "deckkraft",
            "kanten_intensitaet",
            "gestrichelt",
        }
