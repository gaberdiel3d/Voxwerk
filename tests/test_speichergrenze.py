"""RAM-Begrenzer: Schätzung der Speicherspitze vor dem Lauf und Abbruch mit Meldung.

Die Koeffizienten sind aus zwei Läufen gemessen (1 mm: 318.087 Elemente, Spitze
5,11 GB; 0,8 mm: 621.000 Elemente, Spitze 9,63 GB; Nachweis 10,2 GB bei 193.790
Tetraedern). Die Tests prüfen die Rechnung und die Entscheidungen, nicht die Zahlen
des Rechners.
"""

from __future__ import annotations

import pytest

from strukturoptimierer.optimize.speichergrenze import (
    GB_JE_MILLION_ELEMENTE,
    SICHERHEIT,
    pruefe_speicher,
    schaetze_speicher,
    verfuegbarer_speicher_gb,
)


class TestSchaetzung:
    def test_gemessene_punkte_werden_nicht_unterschaetzt(self) -> None:
        assert schaetze_speicher(318_087).optimierung_gb >= 5.11
        assert schaetze_speicher(621_000).optimierung_gb >= 9.63

    def test_wachst_linear_mit_den_elementen(self) -> None:
        a = schaetze_speicher(100_000).optimierung_gb
        b = schaetze_speicher(200_000).optimierung_gb
        assert b == pytest.approx(2.0 * a)
        assert a == pytest.approx(0.1 * GB_JE_MILLION_ELEMENTE)

    def test_produktspitze_ist_nie_kleiner_als_beide_teile(self) -> None:
        for n in (50_000, 318_087, 621_000, 2_000_000):
            s = schaetze_speicher(n)
            assert s.produktspitze_gb >= max(s.optimierung_gb, s.nachweis_gb)

    def test_gemessene_produktspitze_bei_08_mm(self) -> None:
        # Produktlauf 0,8 mm: 22 GB im System bei 7,7 GB Grundlast = 14,3 GB
        assert schaetze_speicher(621_000).produktspitze_gb >= 14.3

    @pytest.mark.parametrize("n", [0, -5])
    def test_ungueltige_elementzahl(self, n: int) -> None:
        with pytest.raises(ValueError, match="Elementzahl"):
            schaetze_speicher(n)


class TestEntscheidung:
    def test_genug_platz(self) -> None:
        u = pruefe_speicher(318_087, verfuegbar_gb=24.0)
        assert u.zustand == "ok" and not u.abbruch

    def test_optimierung_passt_nicht_ist_abbruch(self) -> None:
        s = schaetze_speicher(621_000)
        u = pruefe_speicher(621_000, verfuegbar_gb=s.optimierung_gb * SICHERHEIT * 0.9)
        assert u.zustand == "abbruch" and u.abbruch
        assert "Voxelkante" in u.text and "GB" in u.text

    def test_nur_der_nachweis_passt_nicht_ist_warnung(self) -> None:
        s = schaetze_speicher(621_000)
        mitte = (s.optimierung_gb * SICHERHEIT + s.produktspitze_gb * SICHERHEIT) / 2
        u = pruefe_speicher(621_000, verfuegbar_gb=mitte)
        assert u.zustand == "warnung" and not u.abbruch
        assert "Nachweis" in u.text

    def test_unbekannter_speicher_wird_gemeldet_nicht_geraten(self) -> None:
        u = pruefe_speicher(318_087, verfuegbar_gb=None)
        assert u.zustand == "unbekannt" and not u.abbruch
        assert "nicht ermittelt" in u.text

    def test_negativer_speicher(self) -> None:
        with pytest.raises(ValueError, match="verfügbare"):
            pruefe_speicher(1000, verfuegbar_gb=-1.0)


def test_verfuegbarer_speicher_ist_positiv_oder_unbekannt() -> None:
    wert = verfuegbarer_speicher_gb()
    assert wert is None or wert > 0.0
