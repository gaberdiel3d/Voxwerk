# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schnellanalyse: Kurve R(V) und Haltegrenze (Entwurf `docs/schnellanalyse_entwurf.md`).

R = Auslastung des Ergebnisses / Auslastung des vollen Entwurfsraums, gemessen bei einigen
Reduktionen. Aus der Kurve folgt die Reduktion, bei der die Auslastung die Grenze erreicht. Geprüft
wird die reine Rechnung mit synthetischen Kurven; der Ablauf mit echten Läufen steht in
`test_analyse_ablauf.py`.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.analyse.schnell import (
    SPANNE_OBEN_PP,
    SPANNE_UNTEN_PP,
    Stuetzpunkt,
    bestimme_haltegrenze,
)


def kurve(a: float, reduktionen=(40.0, 70.0, 85.0)) -> list[Stuetzpunkt]:
    """R = V^-a an den Reduktionen."""
    return [Stuetzpunkt(r, (1.0 - r / 100.0) ** -a) for r in reduktionen]


def grenze_fuer(a: float, reduktion: float, sicherheit: float = 1.0) -> float:
    """Die Auslastung des vollen Raums, bei der die Haltegrenze genau bei `reduktion` liegt."""
    return 1.0 / (sicherheit * (1.0 - reduktion / 100.0) ** -a)


class TestGrenzeAusKurve:
    @pytest.mark.parametrize("ziel", [50.0, 60.0, 77.0, 82.0])
    def test_trifft_die_reduktion_bei_einer_potenzkurve(self, ziel):
        h = bestimme_haltegrenze(
            kurve(0.7), grenzfall_voll := grenze_fuer(0.7, ziel), sicherheit=1.0
        )
        assert h.urteil == "grenze"
        assert h.reduktion_prozent == pytest.approx(ziel, abs=0.6)
        assert grenzfall_voll > 0

    def test_zwei_stuetzpunkte_genuegen(self):
        h = bestimme_haltegrenze(kurve(0.8, (40.0, 85.0)), grenze_fuer(0.8, 70.0), sicherheit=1.0)
        assert h.urteil == "grenze"
        assert h.reduktion_prozent == pytest.approx(70.0, abs=1.0)

    def test_unterhalb_des_ersten_punktes_gilt_der_anker_ohne_reduktion(self):
        """Bei 0 % Reduktion ist R genau 1 (der volle Raum selbst)."""
        h = bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, 25.0), sicherheit=1.0)
        assert h.urteil == "grenze"
        assert h.reduktion_prozent == pytest.approx(25.0, abs=1.0)

    def test_der_sicherheitsfaktor_verschiebt_die_grenze_nach_unten(self):
        voll = grenze_fuer(0.7, 75.0)
        ohne = bestimme_haltegrenze(kurve(0.7), voll, sicherheit=1.0)
        mit = bestimme_haltegrenze(kurve(0.7), voll, sicherheit=1.5)
        assert mit.reduktion_prozent < ohne.reduktion_prozent - 5.0

    def test_unordentliche_reihenfolge_der_punkte_ist_egal(self):
        punkte = kurve(0.7)
        a = bestimme_haltegrenze(punkte, grenze_fuer(0.7, 70.0), sicherheit=1.0)
        b = bestimme_haltegrenze(punkte[::-1], grenze_fuer(0.7, 70.0), sicherheit=1.0)
        assert a == b

    def test_eine_nicht_monotone_anpassung_gibt_die_erste_ueberschreitung(self):
        """Drei Punkte, deren quadratische Anpassung zwischen ihnen wieder sinkt."""
        punkte = [Stuetzpunkt(40.0, 1.3), Stuetzpunkt(70.0, 3.0), Stuetzpunkt(85.0, 2.9)]
        h = bestimme_haltegrenze(punkte, 1.0 / 2.0, sicherheit=1.0)  # Grenze bei R = 2,0
        assert h.urteil == "grenze"
        assert 40.0 < h.reduktion_prozent < 70.0


class TestSpanne:
    def test_die_spanne_ist_die_vorlaeufige_aus_dem_spike(self):
        assert (SPANNE_UNTEN_PP, SPANNE_OBEN_PP) == (12.0, 2.0)
        h = bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, 70.0), sicherheit=1.0)
        unten, oben = h.spanne_prozent
        assert unten == pytest.approx(h.reduktion_prozent - 12.0)
        assert oben == pytest.approx(h.reduktion_prozent + 2.0)

    def test_die_spanne_bleibt_im_gueltigen_bereich(self):
        h = bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, 8.0), sicherheit=1.0)
        assert h.spanne_prozent[0] == 0.0
        h2 = bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, 84.5), sicherheit=1.0)
        assert h2.spanne_prozent[1] <= 99.0


class TestSonderfaelle:
    def test_der_volle_raum_haelt_schon_nicht(self):
        h = bestimme_haltegrenze(kurve(0.7), 1.2, sicherheit=1.0)
        assert h.urteil == "voll_zu_hoch"
        assert h.reduktion_prozent is None and h.spanne_prozent is None
        assert "auch ohne Reduktion" in h.text

    def test_der_sicherheitsfaktor_kann_den_vollen_raum_kippen(self):
        h = bestimme_haltegrenze(kurve(0.7), 0.8, sicherheit=1.5)
        assert h.urteil == "voll_zu_hoch"

    def test_die_grenze_wird_im_untersuchten_bereich_nicht_erreicht(self):
        h = bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, 95.0), sicherheit=1.0)
        assert h.urteil == "mindestens"
        assert h.reduktion_prozent == pytest.approx(85.0)
        assert h.spanne_prozent is None
        assert "mindestens" in h.text

    def test_eine_flache_kurve_ist_eine_schlanke_stelle(self):
        """Kopfhalter: R liegt bei allen Reduktionen bei 6,65."""
        punkte = [Stuetzpunkt(r, 6.65) for r in (40.0, 70.0, 85.0)]
        h = bestimme_haltegrenze(punkte, 0.493, sicherheit=1.0)
        assert h.urteil == "flach"
        assert h.reduktion_prozent is None
        assert "schlanke Stelle" in h.text and "weniger Reduktion hilft nicht" in h.text

    def test_eine_flache_kurve_unter_der_grenze_haelt_ueberall(self):
        punkte = [Stuetzpunkt(r, 1.5) for r in (40.0, 70.0, 85.0)]
        h = bestimme_haltegrenze(punkte, 0.3, sicherheit=1.0)
        assert h.urteil == "mindestens"

    def test_ein_zerfallener_entwurf_setzt_die_obere_grenze(self):
        punkte = [Stuetzpunkt(40.0, 1.5), Stuetzpunkt(70.0, 2.5), Stuetzpunkt(85.0, None)]
        h = bestimme_haltegrenze(punkte, 1.0 / 9.0, sicherheit=1.0)  # R = 9 wuerde nie erreicht
        assert h.urteil == "zerfall"
        assert h.reduktion_prozent == pytest.approx(70.0)
        assert "zerf" in h.text

    def test_ein_zerfallener_entwurf_aendert_eine_gefundene_grenze_nicht(self):
        punkte = [Stuetzpunkt(40.0, 1.5), Stuetzpunkt(70.0, 2.5), Stuetzpunkt(85.0, None)]
        h = bestimme_haltegrenze(punkte, 1.0 / 2.0, sicherheit=1.0)  # R = 2 bei etwa 60 %
        assert h.urteil == "grenze"
        assert 40.0 < h.reduktion_prozent < 70.0

    def test_der_text_nennt_zahlen_und_dass_es_eine_schaetzung_ist(self):
        h = bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, 70.0), sicherheit=1.0)
        assert "Schätzung" in h.text
        assert f"{h.reduktion_prozent:.0f}" in h.text


class TestEingaben:
    def test_zu_wenige_gueltige_punkte(self):
        with pytest.raises(ValueError, match="mindestens zwei"):
            bestimme_haltegrenze([Stuetzpunkt(40.0, 1.5)], 0.3, sicherheit=1.0)
        with pytest.raises(ValueError, match="mindestens zwei"):
            bestimme_haltegrenze(
                [Stuetzpunkt(40.0, 1.5), Stuetzpunkt(85.0, None)], 0.3, sicherheit=1.0
            )

    def test_sicherheitsfaktor_ist_pflicht_und_mindestens_eins(self):
        with pytest.raises(TypeError):
            bestimme_haltegrenze(kurve(0.7), 0.3)  # type: ignore[call-arg]
        with pytest.raises(ValueError, match="Sicherheitsfaktor"):
            bestimme_haltegrenze(kurve(0.7), 0.3, sicherheit=0.9)

    @pytest.mark.parametrize("voll", [0.0, -1.0, float("nan"), float("inf")])
    def test_auslastung_des_vollen_raums_muss_positiv_und_endlich_sein(self, voll):
        with pytest.raises(ValueError, match="Auslastung des vollen"):
            bestimme_haltegrenze(kurve(0.7), voll, sicherheit=1.0)

    def test_doppelte_oder_unsinnige_reduktionen(self):
        with pytest.raises(ValueError, match="doppelt"):
            bestimme_haltegrenze(
                [Stuetzpunkt(40.0, 1.5), Stuetzpunkt(40.0, 1.6), Stuetzpunkt(70.0, 2.5)],
                0.3,
                sicherheit=1.0,
            )
        with pytest.raises(ValueError, match="Reduktion"):
            bestimme_haltegrenze(
                [Stuetzpunkt(0.0, 1.0), Stuetzpunkt(70.0, 2.5)], 0.3, sicherheit=1.0
            )
        with pytest.raises(ValueError, match="Reduktion"):
            bestimme_haltegrenze(
                [Stuetzpunkt(40.0, 1.5), Stuetzpunkt(100.0, 2.5)], 0.3, sicherheit=1.0
            )

    def test_r_muss_positiv_und_endlich_sein(self):
        with pytest.raises(ValueError, match="R "):
            bestimme_haltegrenze(
                [Stuetzpunkt(40.0, -1.5), Stuetzpunkt(70.0, 2.5)], 0.3, sicherheit=1.0
            )
        with pytest.raises(ValueError, match="R "):
            bestimme_haltegrenze(
                [Stuetzpunkt(40.0, float("nan")), Stuetzpunkt(70.0, 2.5)], 0.3, sicherheit=1.0
            )


class TestReinheit:
    def test_bitgleiche_wiederholung_und_keine_veraenderung_der_eingabe(self):
        punkte = kurve(0.7)
        kopie = list(punkte)
        a = bestimme_haltegrenze(punkte, grenze_fuer(0.7, 70.0), sicherheit=1.0)
        b = bestimme_haltegrenze(punkte, grenze_fuer(0.7, 70.0), sicherheit=1.0)
        assert a == b and punkte == kopie

    def test_globaler_zufall_bleibt_unberuehrt(self):
        zustand = np.random.get_state()[1].copy()  # noqa: NPY002
        bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, 70.0), sicherheit=1.0)
        assert np.array_equal(np.random.get_state()[1], zustand)  # noqa: NPY002


class TestLinieJeSicherheitsfaktor:
    """Zu jedem Sicherheitsfaktor die größte Reduktion: die Linie des Diagramms."""

    def test_raster_beginnt_bei_eins_und_endet_bei_der_grenze_des_vollen_raums(self):
        from voxwerk.analyse.schnell import sicherheitsraster

        raster = sicherheitsraster(0.25, anzahl=20)
        assert raster[0] == 1.0 and raster[-1] == pytest.approx(4.0)
        assert len(raster) == 20 and all(b > a for a, b in zip(raster, raster[1:], strict=False))

    def test_raster_ist_nach_oben_begrenzt(self):
        from voxwerk.analyse.schnell import SICHERHEIT_ANZEIGE_MAX, sicherheitsraster

        assert sicherheitsraster(0.01, anzahl=10)[-1] == pytest.approx(SICHERHEIT_ANZEIGE_MAX)

    def test_ist_der_volle_raum_zu_hoch_gibt_es_nur_den_ersten_punkt(self):
        from voxwerk.analyse.schnell import sicherheitsraster

        assert sicherheitsraster(1.3, anzahl=10) == (1.0,)

    def test_die_reduktion_sinkt_mit_dem_sicherheitsfaktor(self):
        from voxwerk.analyse.schnell import haltegrenzen_je_sicherheit, sicherheitsraster

        voll = 0.1
        grenzen = haltegrenzen_je_sicherheit(kurve(0.7), voll, sicherheitsraster(voll, anzahl=15))
        werte = [g.reduktion_prozent or 0.0 for g in grenzen]
        assert all(b <= a + 1e-9 for a, b in zip(werte, werte[1:], strict=False))
        assert werte[0] > werte[-1]

    def test_die_linie_folgt_der_potenzkurve(self):
        """R = V^-a, also Reduktion(s) = 100 (1 - (F s)^(1/a)) im untersuchten Bereich."""
        from voxwerk.analyse.schnell import haltegrenzen_je_sicherheit

        a, voll = 0.7, 0.2
        for s in (1.5, 2.0, 2.5):
            erwartet = 100.0 * (1.0 - (voll * s) ** (1.0 / a))
            h = haltegrenzen_je_sicherheit(kurve(a), voll, (s,))[0]
            if h.urteil == "grenze":
                assert h.reduktion_prozent == pytest.approx(erwartet, abs=0.8)

    def test_am_ende_des_rasters_hat_der_volle_raum_keine_reserve_mehr(self):
        from voxwerk.analyse.schnell import haltegrenzen_je_sicherheit, sicherheitsraster

        voll = 0.4
        grenzen = haltegrenzen_je_sicherheit(kurve(0.7), voll, sicherheitsraster(voll, anzahl=8))
        assert grenzen[-1].urteil == "voll_zu_hoch"
