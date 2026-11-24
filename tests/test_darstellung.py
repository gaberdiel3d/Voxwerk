"""Die Darstellung der 3D-Ansicht: Deckkraft des Bauteils und Art der verdeckten Kanten."""

import pytest

from voxwerk.ui import darstellung as da


class TestStandard:
    def test_die_vorgabe_zeigt_verdeckte_kanten_fein_und_blass(self):
        d = da.Darstellung()
        assert d.verdeckte_kanten == da.FEIN
        assert d.deckkraft == pytest.approx(0.55)

    def test_es_gibt_vier_arten(self):
        assert set(da.KANTENARTEN) == {da.WIE_SICHTBAR, da.FEIN, da.GESTRICHELT, da.AUS}
        assert set(da.KANTENNAMEN) == set(da.KANTENARTEN)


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

    def test_unbekannte_kantenart_wirft(self):
        with pytest.raises(ValueError, match="verdeckten Kanten"):
            da.Darstellung(verdeckte_kanten="gepunktet")


class TestAblage:
    def test_ohne_eintrag_gilt_die_vorgabe(self):
        assert da.aus_ablage({"deckkraft": None, "verdeckte_kanten": None}) == da.Darstellung()

    def test_gespeicherte_werte_kommen_zurueck(self):
        d = da.aus_ablage({"deckkraft": "0.8", "verdeckte_kanten": da.AUS})
        assert d == da.Darstellung(deckkraft=0.8, verdeckte_kanten=da.AUS)

    def test_ein_beschaedigter_eintrag_gibt_die_vorgabe_statt_eines_absturzes(self):
        d = da.aus_ablage({"deckkraft": "viel", "verdeckte_kanten": "irgendwas"})
        assert d == da.Darstellung()

    def test_zu_ablage_und_zurueck(self):
        d = da.Darstellung(deckkraft=0.7, verdeckte_kanten=da.WIE_SICHTBAR)
        assert da.aus_ablage(da.zu_ablage(d)) == d
