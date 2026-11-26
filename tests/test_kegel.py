# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Senkungen: der Kegel als Fläche (Lager, Kraft) und als geschützte Schale.

Entscheidung des Nutzers (26.11.2026): Die Schale um eine Senkung ist ein **Loft** zwischen zwei
Kreisen, je um den Offset größer als die Kreise der Senkung. Der Kegel außen hat damit denselben
Winkel wie die Senkung, und am Übergang zur Bohrung passt die Schale genau auf den Ring der
Bohrung, ohne Stufe: "Wenn ich eine Bohrung von 4 mm habe mit einer Senkung und einem Offset von
1 mm, sollte der Offset von Bohrung in die Senkung genau passen ohne Stufe." Senkrecht zur
Kegelfläche ist die Wand t * cos(alpha) dick.

Benennung: "anfang" ist das Ende bei `mittelpunkt - achse * laenge / 2`, "ende" das bei
`mittelpunkt + achse * laenge / 2`.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from voxwerk.config.lesen import _lies_auswahl
from voxwerk.core import Gitter
from voxwerk.geometry_in.auswahl import (
    Flaechenauswahl,
    Hohlkegel,
    Hohlzylinder,
    Kegel,
    Volumenauswahl,
)

# Das Beispiel des Nutzers: Bohrung 4 mm, 90-Grad-Senkung auf 8 mm (2 mm tief), Offset 1 mm.
# Achse z, die Bohrung reicht von z = -10 bis z = -2, die Senkung von z = -2 bis z = 0.
_ACHSE = np.array([0.0, 0.0, 1.0])


def _senkung() -> Kegel:
    return Kegel(
        name="senkung",
        mittelpunkt_mm=np.array([0.0, 0.0, -1.0]),
        achse=_ACHSE,
        radius_anfang_mm=2.0,
        radius_ende_mm=4.0,
        laenge_mm=2.0,
    )


def _schale(offset: float = 1.0) -> Hohlkegel:
    return Hohlkegel(
        name="senkung_zone",
        mittelpunkt_mm=np.array([0.0, 0.0, -1.0]),
        achse=_ACHSE,
        innen_radius_anfang_mm=2.0,
        innen_radius_ende_mm=4.0,
        aussen_radius_anfang_mm=2.0 + offset,
        aussen_radius_ende_mm=4.0 + offset,
        laenge_mm=2.0,
    )


def _ring(offset: float = 1.0) -> Hohlzylinder:
    return Hohlzylinder(
        name="bohrung_zone",
        mittelpunkt_mm=np.array([0.0, 0.0, -6.0]),
        achse=_ACHSE,
        innen_radius_mm=2.0,
        aussen_radius_mm=2.0 + offset,
        laenge_mm=8.0,
    )


def _punkt(r: float, z: float, winkel: float = 0.3) -> np.ndarray:
    return np.array([[r * math.cos(winkel), r * math.sin(winkel), z]])


class TestKegelflaeche:
    def test_ist_eine_flaechenauswahl(self):
        assert isinstance(_senkung(), Flaechenauswahl)

    def test_punkte_auf_der_flaeche_haben_abstand_null(self):
        k = _senkung()
        for z, r in [(-2.0, 2.0), (-1.0, 3.0), (0.0, 4.0)]:
            assert k.abstand(_punkt(r, z))[0] == pytest.approx(0.0, abs=1e-12)

    def test_der_abstand_steht_senkrecht_auf_der_flaeche(self):
        """Radial um d versetzt heißt senkrecht d * cos(45 Grad)."""
        k = _senkung()
        d = 0.5
        assert k.abstand(_punkt(3.0 + d, -1.0))[0] == pytest.approx(d * math.cos(math.pi / 4))
        assert k.abstand(_punkt(3.0 - d, -1.0))[0] == pytest.approx(d * math.cos(math.pi / 4))

    def test_ausserhalb_der_laenge_ist_der_abstand_unendlich(self):
        k = _senkung()
        assert np.isinf(k.abstand(_punkt(4.5, 0.5))[0])
        assert np.isinf(k.abstand(_punkt(1.5, -2.5))[0])

    def test_die_achsrichtung_zaehlt(self):
        """Umgekehrte Achse, vertauschte Radien: dieselbe Fläche."""
        a = _senkung()
        b = Kegel(
            name="b",
            mittelpunkt_mm=a.mittelpunkt_mm,
            achse=-_ACHSE,
            radius_anfang_mm=4.0,
            radius_ende_mm=2.0,
            laenge_mm=2.0,
        )
        punkte = np.vstack([_punkt(3.2, -1.0), _punkt(2.1, -1.9), _punkt(3.9, -0.1)])
        assert np.allclose(a.abstand(punkte), b.abstand(punkte))

    @pytest.mark.parametrize(
        "feld, wert", [("radius_anfang_mm", 0.0), ("radius_ende_mm", -1.0), ("laenge_mm", 0.0)]
    )
    def test_unbrauchbare_masse_werden_abgelehnt(self, feld, wert):
        werte = dict(radius_anfang_mm=2.0, radius_ende_mm=4.0, laenge_mm=2.0)
        werte[feld] = wert
        with pytest.raises(ValueError, match=feld):
            Kegel(name="k", mittelpunkt_mm=np.zeros(3), achse=_ACHSE, **werte)


class TestKegelschale:
    def test_ist_eine_volumenauswahl(self):
        assert isinstance(_schale(), Volumenauswahl)

    def test_die_schale_liegt_zwischen_senkung_und_loft(self):
        s = _schale()
        # Mitte der Länge: innen r = 3, außen r = 4
        assert s.enthaelt(_punkt(3.5, -1.0))[0]
        assert not s.enthaelt(_punkt(2.9, -1.0))[0]  # in der Senkung (Luft)
        assert not s.enthaelt(_punkt(4.1, -1.0))[0]  # außerhalb des Lofts
        assert not s.enthaelt(_punkt(4.5, 0.1))[0]  # über der Oberfläche
        assert not s.enthaelt(_punkt(2.5, -2.1))[0]  # unter dem Übergang

    def test_aussen_hat_der_loft_denselben_winkel_wie_die_senkung(self):
        s = _schale()
        innen = (s.innen_radius_ende_mm - s.innen_radius_anfang_mm) / s.laenge_mm
        aussen = (s.aussen_radius_ende_mm - s.aussen_radius_anfang_mm) / s.laenge_mm
        assert aussen == pytest.approx(innen)

    def test_am_uebergang_passt_die_schale_genau_auf_den_ring(self):
        """Das Beispiel des Nutzers: gleicher Querschnitt 2 bis 3 mm, oben wie unten."""
        s, ring = _schale(), _ring()
        radien = np.linspace(1.5, 3.5, 81)
        ebene = np.vstack([_punkt(r, -2.0) for r in radien])  # beide schließen den Rand ein
        assert np.array_equal(s.enthaelt(ebene), ring.enthaelt(ebene))
        assert np.array_equal(s.enthaelt(ebene), (radien >= 2.0) & (radien <= 3.0))

    def test_im_voxelfeld_entsteht_am_uebergang_keine_luecke(self):
        """0,1 mm Voxel: Jede Elementschicht ist zwischen Innenradius + 0,1 und Innenradius + 0,9 mm
        voll belegt, auch die Schichten unmittelbar am Übergang (Innenradius 2 mm im Ring, in der
        Senkung 2 + (z + 2) mm)."""
        h = 0.1
        g = Gitter(100, 100, 100, h, ursprung_mm=(-5.0, -5.0, -8.0))
        zone = _schale().enthaelt(g.elementmittelpunkte()) | _ring().enthaelt(
            g.elementmittelpunkte()
        )
        mitten = g.elementmittelpunkte()
        r = np.linalg.norm(mitten[:, :2], axis=1)
        z = mitten[:, 2]
        innen = np.where(z < -2.0, 2.0, 2.0 + (z + 2.0))
        band = (r > innen + 0.1) & (r < innen + 0.9) & (z > -3.0) & (z < -0.1)
        assert np.all(zone[band])

    def test_eine_schale_ohne_wand_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Außenradius"):
            Hohlkegel(
                name="k",
                mittelpunkt_mm=np.zeros(3),
                achse=_ACHSE,
                innen_radius_anfang_mm=2.0,
                innen_radius_ende_mm=4.0,
                aussen_radius_anfang_mm=3.0,
                aussen_radius_ende_mm=4.0,
                laenge_mm=2.0,
            )


class TestAusDerDatei:
    def test_kegel_wird_gelesen_und_gedreht(self):
        angabe = _lies_auswahl(
            {
                "kegel": {
                    "mittelpunkt_mm": [0, 0, -1],
                    "achse": [0, 0, 1],
                    "radius_anfang_mm": 2.0,
                    "radius_ende_mm": 4.0,
                    "laenge_mm": 2.0,
                }
            },
            "Test",
        )
        drehung = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
        k = angabe.erzeuge("k", drehung, np.zeros(3))
        assert isinstance(k, Kegel)
        assert np.allclose(k.achse, drehung @ [0, 0, 1])
        assert k.radius_ende_mm == 4.0

    def test_hohlkegel_wird_gelesen(self):
        angabe = _lies_auswahl(
            {
                "hohlkegel": {
                    "mittelpunkt_mm": [0, 0, -1],
                    "achse": [0, 0, 1],
                    "innen_radius_anfang_mm": 2.0,
                    "innen_radius_ende_mm": 4.0,
                    "aussen_radius_anfang_mm": 3.0,
                    "aussen_radius_ende_mm": 5.0,
                    "laenge_mm": 2.0,
                }
            },
            "Test",
        )
        assert isinstance(angabe.erzeuge("s", np.eye(3), np.zeros(3)), Hohlkegel)

    def test_ein_fehlendes_feld_wird_genannt(self):
        with pytest.raises(ValueError, match="unvollständig"):
            _lies_auswahl(
                {"kegel": {"mittelpunkt_mm": [0, 0, 0], "achse": [0, 0, 1], "laenge_mm": 2.0}},
                "Test",
            )
