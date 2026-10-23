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
