# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Erreicht die Aufgabe das fertige Netz noch?

**Der Befund, der diese Pruefung ausgeloest hat.** Beim Bau des
Nachweises am Tetraedernetz scheiterte schon der erste Schritt: Das
Lager traf das Netz nicht. Nachgemessen am Testteil (150 Iterationen,
50 Prozent Reduktion):

| | STL reicht von ... bis | Lager entfernt | Kraft entfernt |
|---|---|---|---|
| ohne geschuetzte Zonen | 2,18 - 21,76 mm | 2,18 mm | 2,24 mm |
| mit geschuetzten Zonen | 0,00 - 24,00 mm | 0,000 mm | 0,000 mm |

Das gedruckte Teil beruehrte weder Lager noch Lasteinleitung, und
**das Voxel-FE merkte davon nichts**: Dort leben die Lastknoten im
Gitter weiter, und graues Material traegt mit SIMP-Steifigkeit. Der
Bericht sagte "haelt" ueber ein Bauteil, das die Last gar nicht
aufnehmen kann.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.config.lesen import AuswahlAngabe  # noqa: E402
from voxwerk.geometry_in.druckkoordinaten import (  # noqa: E402
    Druckkoordinatensystem,
)
from voxwerk.validation.am_netz import (  # noqa: E402
    ANTEIL_VOXELKANTE,
    interne_konstanten,
    pruefe_erreichbarkeit,
    warnungen,
)

SYSTEM = Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "flach")


def ebene(punkt, normale) -> AuswahlAngabe:
    return AuswahlAngabe(
        art="ebene",
        werte={
            "punkt_mm": np.asarray(punkt, dtype=float),
            "normale": np.asarray(normale, dtype=float),
        },
    )


def konfiguration(lager=(), kraefte=()):
    """Nur, was die Pruefung anfasst."""
    return SimpleNamespace(
        lager=tuple(SimpleNamespace(name=n, auswahl=a) for n, a in lager),
        kraefte=tuple(SimpleNamespace(name=n, auswahl=a) for n, a in kraefte),
    )


def kasten(laenge: float = 20.0):
    netz = trimesh.creation.box(extents=(laenge, 10.0, 10.0))
    netz.apply_translation([laenge / 2.0, 5.0, 5.0])
    return netz


class TestWasAmNetzLiegt:
    def test_eine_flaeche_des_netzes_wird_erreicht(self):
        befunde = pruefe_erreichbarkeit(
            konfiguration(lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        assert befunde[0].erreicht is True
        assert befunde[0].abstand_mm == pytest.approx(0.0, abs=1e-9)

    def test_eine_flaeche_daneben_wird_gemeldet(self):
        """Der Fall aus dem Lauf: Die Lastebene liegt dort, wo das
        Bauteil einmal war."""
        befunde = pruefe_erreichbarkeit(
            konfiguration(kraefte=[("rechts", ebene((25, 0, 0), (1, 0, 0)))]),
            SYSTEM,
            kasten(laenge=20.0),
            voxelkante_mm=2.0,
        )
        assert befunde[0].erreicht is False
        assert befunde[0].abstand_mm == pytest.approx(5.0, abs=1e-6)

    def test_die_meldung_nennt_die_abhilfe(self):
        """Ein Nutzer, der liest "liegt 5 mm daneben", weiss noch nicht,
        was er tun soll."""
        befunde = pruefe_erreichbarkeit(
            konfiguration(kraefte=[("rechts", ebene((25, 0, 0), (1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        text = befunde[0].als_text()
        assert "geschützten Bereich" in text
        assert "Offset" in text

    def test_lager_und_kraefte_kommen_beide_vor(self):
        befunde = pruefe_erreichbarkeit(
            konfiguration(
                lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))],
                kraefte=[("rechts", ebene((20, 0, 0), (1, 0, 0)))],
            ),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        assert [b.art for b in befunde] == ["Lager", "Kraft"]
        assert all(b.erreicht for b in befunde)


class TestDieGrenze:
    def test_sie_haengt_an_der_voxelkante(self):
        """Ein feineres Gitter misst genauer und darf strenger sein."""
        grob = pruefe_erreichbarkeit(
            konfiguration(kraefte=[("rechts", ebene((20.5, 0, 0), (1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=4.0,
        )
        fein = pruefe_erreichbarkeit(
            konfiguration(kraefte=[("rechts", ebene((20.5, 0, 0), (1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=0.5,
        )
        assert grob[0].erreicht is True
        assert fein[0].erreicht is False

    def test_die_voreinstellung_ist_die_halbe_voxelkante(self):
        """Gemessen trennt sie die beiden Faelle sicher: 2,18 mm im
        schlechten gegen 0,000 mm im guten, bei 2 mm Voxelkante."""
        assert ANTEIL_VOXELKANTE == pytest.approx(0.5)
        befunde = pruefe_erreichbarkeit(
            konfiguration(lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        assert befunde[0].grenze_mm == pytest.approx(1.0)


class TestDieGrenzeIstUnabhaengigVomBandDesNachweises:
    """Die Warnung misst das gedruckte Teil, nicht den Nachweis.

    **Vom 01.11.2026 an war die Grenze kurz durch das Band des Nachweises
    (`RAND_TOLERANZ_MM` = 0,5 mm) gedeckelt; das war ein Fehler.** Die
    Warnung fragt, ob das gedruckte Bauteil die Auswahl nach Binarisierung
    und Glaettung noch erreicht. Was dort sinnvoll zu melden ist, begrenzt
    die Voxelaufloesung, nicht der Nachweis. Der Deckel beanstandete auch
    Laeufe mit `--kein-nachweis`, in denen kein Band im Spiel ist, und
    scheitert der Nachweis am Band, meldet er das selbst mit Grund.
    """

    def test_0_7_mm_neben_der_auswahl_bei_2_mm_voxelkante_ist_keine_warnung(self):
        """Unter der halben Voxelkante, ueber dem Band: kein Befund ueber das
        gedruckte Teil."""
        befunde = pruefe_erreichbarkeit(
            konfiguration(kraefte=[("rechts", ebene((20.7, 0, 0), (1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        assert befunde[0].abstand_mm == pytest.approx(0.7, abs=1e-9)
        assert befunde[0].erreicht is True
        assert warnungen(befunde) == ()

    def test_1_2_mm_neben_der_auswahl_bei_2_mm_voxelkante_wird_gemeldet(self):
        befunde = pruefe_erreichbarkeit(
            konfiguration(kraefte=[("rechts", ebene((21.2, 0, 0), (1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        assert befunde[0].abstand_mm == pytest.approx(1.2, abs=1e-9)
        assert befunde[0].erreicht is False
        assert len(warnungen(befunde)) == 1

    @pytest.mark.parametrize("voxelkante_mm", [0.6, 1.0, 2.0, 3.0, 4.0])
    def test_die_grenze_ist_der_anteil_der_voxelkante(self, voxelkante_mm):
        """Auch bei grober Voxelkante, wo die halbe Kante ueber dem Band liegt."""
        befunde = pruefe_erreichbarkeit(
            konfiguration(lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=voxelkante_mm,
        )
        assert befunde[0].grenze_mm == pytest.approx(ANTEIL_VOXELKANTE * voxelkante_mm)

    def test_die_grenze_haengt_nicht_am_band(self, monkeypatch):
        """Aendert sich das Band des Nachweises, bleibt die Warnung, wie sie ist."""
        from voxwerk.validation import am_netz

        monkeypatch.setattr(am_netz, "RAND_TOLERANZ_MM", 0.3)
        befunde = pruefe_erreichbarkeit(
            konfiguration(lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        assert befunde[0].grenze_mm == pytest.approx(1.0)

    def test_es_gibt_keine_eigene_deckelfunktion_mehr(self):
        """`warngrenze_mm` war der Deckel; die Grenze steht wieder an einer Stelle."""
        from voxwerk.validation import am_netz

        assert not hasattr(am_netz, "warngrenze_mm")

    @pytest.mark.parametrize("voxelkante_mm", [0.0, -1.0, float("nan"), float("inf")])
    def test_eine_unbrauchbare_voxelkante_wird_abgelehnt(self, voxelkante_mm):
        """Keine stillen Werte: Mit NaN waere jede Auswahl unerreicht, mit 0
        jede Facettierung ein Befund."""
        with pytest.raises(ValueError, match="Voxelkante"):
            pruefe_erreichbarkeit(
                konfiguration(lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))]),
                SYSTEM,
                kasten(),
                voxelkante_mm=voxelkante_mm,
            )


class TestDieKonstantenFuerDenBericht:
    """CONTRIBUTING.md: "Interne Programmkonstanten stehen im Konzept und im Bericht"."""

    def test_alle_nachweiskonstanten_kommen_vor(self):
        zeilen = interne_konstanten(2.0)
        text = " ".join(anmerkung for _wert, anmerkung in zeilen.values())
        for name in (
            "RAND_TOLERANZ_MM",
            "NACHWEIS_MINDESTKANTE_MM",
            "ANTEIL_VOXELKANTE",
            "ORDNUNG",
        ):
            assert name in text, name

    def test_jede_zeile_hat_wert_und_bedeutung(self):
        for name, (wert, anmerkung) in interne_konstanten(2.0).items():
            assert wert.strip(), name
            assert len(anmerkung) > len("RAND_TOLERANZ_MM: "), name

    @staticmethod
    def wert_zu(konstante: str, voxelkante_mm: float = 2.0) -> str:
        """Der Wert der Zeile, deren Bedeutung mit dem Namen der Konstante beginnt."""
        treffer = [
            wert
            for wert, anmerkung in interne_konstanten(voxelkante_mm).values()
            if anmerkung.startswith(f"{konstante}:")
        ]
        assert len(treffer) == 1, konstante
        return treffer[0]

    def test_die_werte_kommen_aus_den_modulkonstanten(self, monkeypatch):
        """Nicht doppelt geschrieben: Ändert sich eine Konstante, ändert sich die Zeile."""
        from voxwerk.validation import am_netz

        monkeypatch.setattr(am_netz, "RAND_TOLERANZ_MM", 0.37)
        monkeypatch.setattr(am_netz, "NACHWEIS_MINDESTKANTE_MM", 2.9)
        monkeypatch.setattr(am_netz, "ANTEIL_VOXELKANTE", 0.11)
        monkeypatch.setattr(am_netz, "ORDNUNG", 3)
        assert self.wert_zu("RAND_TOLERANZ_MM").startswith("0.37 mm")
        assert self.wert_zu("NACHWEIS_MINDESTKANTE_MM").startswith("2.9 mm")
        assert self.wert_zu("ANTEIL_VOXELKANTE").startswith("0.11 x Voxelkante")
        assert self.wert_zu("ORDNUNG") == "3"

    def test_die_warnschwelle_nennt_den_wert_dieses_laufs(self):
        """Ein Faktor allein sagt nicht, ab wann gewarnt wurde."""
        assert "(hier 1 mm)" in self.wert_zu("ANTEIL_VOXELKANTE", 2.0)
        assert "(hier 0.3 mm)" in self.wert_zu("ANTEIL_VOXELKANTE", 0.6)
        assert "(hier 2 mm)" in self.wert_zu("ANTEIL_VOXELKANTE", 4.0)

    def test_die_warnschwelle_ist_nicht_durch_das_band_gedeckelt(self, monkeypatch):
        """Die Zeile nennt nur den Anteil der Voxelkante; das Band des
        Nachweises hat seine eigene Zeile."""
        from voxwerk.validation import am_netz

        wert = self.wert_zu("ANTEIL_VOXELKANTE", 2.0)
        assert wert == "0.5 x Voxelkante (hier 1 mm)"
        monkeypatch.setattr(am_netz, "RAND_TOLERANZ_MM", 0.3)
        assert self.wert_zu("ANTEIL_VOXELKANTE", 2.0) == wert
        bedeutung = interne_konstanten(2.0)["Warnschwelle Lager und Kräfte am Netz"][1]
        assert "gedeckelt" not in bedeutung
        assert "unabhängig vom band des nachweises" in bedeutung.lower()

    def test_die_huelle_des_vernetzers_steht_drin(self, monkeypatch):
        """Seit dem 01.11.2026 vernetzt fTetWild; seine Huelle veraendert die
        Geometrie, auf der nachgewiesen wird, und ist damit eine Rechengroesse."""
        from voxwerk.validation import ftetwild

        assert self.wert_zu("HUELLE_RELATIV") == "0.001 x Diagonale"
        monkeypatch.setattr(ftetwild, "HUELLE_RELATIV", 0.002)
        assert self.wert_zu("HUELLE_RELATIV") == "0.002 x Diagonale"
        bedeutung = [
            a for _w, a in interne_konstanten(2.0).values() if a.startswith("HUELLE_RELATIV:")
        ][0]
        assert "fTetWild" in bedeutung

    def test_die_mindestkante_nennt_die_kante_dieses_laufs(self):
        assert "(hier 2 mm)" in self.wert_zu("NACHWEIS_MINDESTKANTE_MM", 1.0)
        assert "(hier 3 mm)" in self.wert_zu("NACHWEIS_MINDESTKANTE_MM", 3.0)


class TestDieWarnungen:
    def test_nur_was_danebenliegt_wird_gemeldet(self):
        befunde = pruefe_erreichbarkeit(
            konfiguration(
                lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))],
                kraefte=[("weit_weg", ebene((40, 0, 0), (1, 0, 0)))],
            ),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        meldungen = warnungen(befunde)
        assert len(meldungen) == 1
        assert "weit_weg" in meldungen[0]

    def test_ohne_befund_keine_warnung(self):
        assert warnungen(()) == ()


class TestWasNichtGeht:
    def test_ein_netz_ohne_punkte(self):
        leer = SimpleNamespace(vertices=np.zeros((0, 3)))
        with pytest.raises(ValueError, match="keine Punkte"):
            pruefe_erreichbarkeit(konfiguration(), SYSTEM, leer, voxelkante_mm=2.0)

    def test_ohne_lager_und_kraefte_gibt_es_nichts_zu_messen(self):
        assert pruefe_erreichbarkeit(konfiguration(), SYSTEM, kasten(), 2.0) == ()


class TestBohrungNurMitRandpunkten:
    """Component7, 31.12.2026: Eine glatte Bohrung hat oft nur Netzpunkte auf ihren zwei Rändern.

    Mit Rundung lagen sie bei 6,4000001 statt 6,4 mm und galten als „neben der Bohrung“; das Lager
    lag angeblich 9,995 mm entfernt."""

    @staticmethod
    def _befund(netz):
        bohrung = AuswahlAngabe(
            art="zylinder",
            werte={
                "mittelpunkt_mm": np.zeros(3),
                "achse": np.array([0.0, 0.0, 1.0]),
                "radius_mm": 2.25,
                "laenge_mm": 12.8,
            },
        )
        return pruefe_erreichbarkeit(
            konfiguration(lager=[("lager1", bohrung)]), SYSTEM, netz, voxelkante_mm=1.0
        )[0]

    def test_ein_hauch_ueber_dem_ende_zaehlt_als_erreicht(self):
        ring = trimesh.creation.annulus(r_min=2.25, r_max=12.25, height=12.8 + 2e-7)
        befund = self._befund(ring)
        assert befund.erreicht
        assert befund.abstand_mm < 0.01

    def test_eine_weggeschnittene_bohrung_wird_weiter_gemeldet(self):
        befund = self._befund(trimesh.creation.annulus(r_min=8.0, r_max=12.25, height=12.8))
        assert not befund.erreicht
        assert befund.abstand_mm == pytest.approx(5.75, abs=0.05)
