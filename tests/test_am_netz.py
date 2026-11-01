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

from strukturoptimierer.config.lesen import AuswahlAngabe  # noqa: E402
from strukturoptimierer.geometry_in.druckkoordinaten import (  # noqa: E402
    Druckkoordinatensystem,
)
from strukturoptimierer.validation.am_netz import (  # noqa: E402
    ANTEIL_VOXELKANTE,
    RAND_TOLERANZ_MM,
    interne_konstanten,
    pruefe_erreichbarkeit,
    warngrenze_mm,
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
        schlechten gegen 0,000 mm im guten, bei 2 mm Voxelkante.

        **Bis zum 01.11.2026 stand hier 2 mm Voxelkante und die Grenze
        1,0 mm.** Seit die Grenze auch vom festen Band des Nachweises
        (`RAND_TOLERANZ_MM`) gedeckelt wird, gilt die halbe Voxelkante nur
        noch, solange sie darunter liegt -- deshalb hier 0,8 mm.
        """
        assert ANTEIL_VOXELKANTE == pytest.approx(0.5)
        befunde = pruefe_erreichbarkeit(
            konfiguration(lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=0.8,
        )
        assert befunde[0].grenze_mm == pytest.approx(0.4)


class TestDieGrenzeFolgtDemBandDesNachweises:
    """Die Warnung muss kommen, bevor der Nachweis die Auswahl verliert.

    **Der Befund (31.10.2026).** Der Nachweis am Tetraedernetz sucht Lager
    und Last seit der Facettenregel in einem festen Band von
    `RAND_TOLERANZ_MM` = 0,5 mm. Die Warnschwelle lag aber bei der halben
    Voxelkante, bei h = 2 mm also bei 1 mm. Lag die Haut 0,5 bis 1 mm neben
    der Auswahl, schwieg die Warnung, und der Nachweis wurde mit "trifft
    keine Randfläche" nicht gerechnet -- ohne dass vorher etwas auf den
    Grund hinwies.
    """

    def test_0_7_mm_neben_der_auswahl_bei_2_mm_voxelkante_wird_gemeldet(self):
        """Der Fall aus dem Befund: unter der halben Voxelkante, über dem Band."""
        befunde = pruefe_erreichbarkeit(
            konfiguration(kraefte=[("rechts", ebene((20.7, 0, 0), (1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        assert befunde[0].abstand_mm == pytest.approx(0.7, abs=1e-9)
        assert befunde[0].erreicht is False
        assert len(warnungen(befunde)) == 1

    @pytest.mark.parametrize("voxelkante_mm", [1.0, 2.0, 3.0, 4.0])
    def test_bei_grober_voxelkante_ist_die_grenze_das_band(self, voxelkante_mm):
        befunde = pruefe_erreichbarkeit(
            konfiguration(lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=voxelkante_mm,
        )
        assert befunde[0].grenze_mm == pytest.approx(RAND_TOLERANZ_MM)

    @pytest.mark.parametrize("voxelkante_mm", [0.3, 0.5, 1.0, 2.0, 6.0])
    def test_die_grenze_liegt_nie_ueber_dem_band(self, voxelkante_mm):
        assert warngrenze_mm(voxelkante_mm) <= RAND_TOLERANZ_MM + 1e-12

    def test_bei_feiner_voxelkante_bleibt_es_die_halbe_voxelkante(self):
        """Ein feines Gitter misst genauer und darf strenger sein als das Band."""
        assert warngrenze_mm(0.6) == pytest.approx(ANTEIL_VOXELKANTE * 0.6)

    def test_die_grenze_liest_die_konstante_des_bands(self, monkeypatch):
        """Eine Quelle: Ändert sich das Band, folgt die Warnung von selbst."""
        from strukturoptimierer.validation import am_netz

        monkeypatch.setattr(am_netz, "RAND_TOLERANZ_MM", 0.3)
        befunde = pruefe_erreichbarkeit(
            konfiguration(lager=[("links", ebene((0, 0, 0), (-1, 0, 0)))]),
            SYSTEM,
            kasten(),
            voxelkante_mm=2.0,
        )
        assert befunde[0].grenze_mm == pytest.approx(0.3)

    @pytest.mark.parametrize("voxelkante_mm", [0.0, -1.0, float("nan"), float("inf")])
    def test_eine_unbrauchbare_voxelkante_wird_abgelehnt(self, voxelkante_mm):
        with pytest.raises(ValueError, match="Voxelkante"):
            warngrenze_mm(voxelkante_mm)


class TestDieKonstantenFuerDenBericht:
    """CLAUDE.md: "Interne Programmkonstanten stehen im Konzept und im Bericht"."""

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
        from strukturoptimierer.validation import am_netz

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
        assert "(hier 0.5 mm)" in self.wert_zu("ANTEIL_VOXELKANTE", 2.0)
        assert "(hier 0.3 mm)" in self.wert_zu("ANTEIL_VOXELKANTE", 0.6)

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
