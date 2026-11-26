# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Umrisse von Schutzzonen für die Ansicht: nur Linien, keine gefüllten Würfel.

Nutzer (09.11.2026): "den Offset nur durch Outlines darstellen und Verbindungslinien von
Zylinderkopf zu Zylinderboden". Reiner NumPy-Teil, Qt kommt erst in `szene.py`.
"""

from __future__ import annotations

import numpy as np

from voxwerk.geometry_in.auswahl import Hohlkegel, Hohlzylinder, Kegel, Quader
from voxwerk.ui.zonenumriss import LAENGSLINIEN, umriss_linien


def _hohlzylinder(achse=(0.0, 0.0, 1.0)) -> Hohlzylinder:
    return Hohlzylinder(
        name="z",
        mittelpunkt_mm=np.array([10.0, 20.0, 30.0]),
        achse=np.array(achse),
        innen_radius_mm=2.0,
        aussen_radius_mm=4.0,
        laenge_mm=10.0,
    )


class TestHohlzylinder:
    def test_punkte_liegen_auf_den_beiden_radien_und_den_beiden_enden(self) -> None:
        z = _hohlzylinder()
        punkte, _ = umriss_linien(z)
        rel = punkte - z.mittelpunkt_mm
        radial = np.linalg.norm(rel[:, :2], axis=1)
        assert set(np.round(radial, 6)) == {2.0, 4.0}
        assert set(np.round(np.abs(rel[:, 2]), 6)) == {5.0}

    def test_jede_linie_hat_zwei_endpunkte_im_bereich(self) -> None:
        punkte, linien = umriss_linien(_hohlzylinder())
        assert linien.ndim == 2 and linien.shape[1] == 2
        assert linien.min() >= 0 and linien.max() < len(punkte)

    def test_es_gibt_kreise_und_laengslinien(self) -> None:
        """Vier Kreise (innen/außen, Kopf/Boden) und Linien vom Kopf zum Boden."""
        z = _hohlzylinder()
        punkte, linien = umriss_linien(z)
        laenge = np.linalg.norm(punkte[linien[:, 0]] - punkte[linien[:, 1]], axis=1)
        laengs = np.isclose(laenge, 10.0)
        assert int(laengs.sum()) == 2 * LAENGSLINIEN  # je Radius
        assert int((~laengs).sum()) >= 4 * 8  # Kreisstücke

    def test_eine_schiefe_achse_dreht_alles_mit(self) -> None:
        achse = np.array([1.0, 1.0, 0.0]) / np.sqrt(2.0)
        z = _hohlzylinder(achse=tuple(achse))
        punkte, _ = umriss_linien(z)
        laengs = (punkte - z.mittelpunkt_mm) @ achse
        assert set(np.round(np.abs(laengs), 6)) == {5.0}


class TestQuader:
    def test_zwoelf_kanten_acht_ecken(self) -> None:
        q = Quader(
            name="q",
            mittelpunkt_mm=np.array([0.0, 0.0, 0.0]),
            achsen=np.eye(3),
            halbe_kanten_mm=np.array([1.0, 2.0, 3.0]),
        )
        punkte, linien = umriss_linien(q)
        assert len(punkte) == 8 and len(linien) == 12
        assert set(np.round(np.abs(punkte[:, 2]), 6)) == {3.0}


def test_eine_unbekannte_auswahl_hat_keinen_umriss() -> None:
    assert umriss_linien(object()) is None


class TestAlleZonen:
    def test_ohne_zonen_gibt_es_keine_umrisse(self) -> None:
        from voxwerk.ui.zonenumriss import zonen_als_umriss

        assert zonen_als_umriss([]) is None

    def test_alle_zeichenbar_gibt_eine_liste(self) -> None:
        from voxwerk.ui.zonenumriss import zonen_als_umriss

        liste = zonen_als_umriss([_hohlzylinder(), _hohlzylinder()])
        assert liste is not None and len(liste) == 2

    def test_eine_unbekannte_zone_laesst_alles_auf_die_voxel_zurueckfallen(self) -> None:
        from voxwerk.ui.zonenumriss import zonen_als_umriss

        assert zonen_als_umriss([_hohlzylinder(), object()]) is None


class TestZylinderflaeche:
    """Lager und Kräfte auf einer Bohrung: Umriss der Mantelfläche, keine Knotenwolke."""

    @staticmethod
    def _zylinder():
        from voxwerk.geometry_in.auswahl import Zylinder

        return Zylinder(
            name="l",
            mittelpunkt_mm=np.array([1.0, 2.0, 3.0]),
            achse=np.array([0.0, 1.0, 0.0]),
            radius_mm=2.5,
            laenge_mm=25.0,
        )

    def test_zwei_kreise_und_laengslinien(self) -> None:
        z = self._zylinder()
        punkte, linien = umriss_linien(z)
        rel = punkte - z.mittelpunkt_mm
        assert set(np.round(np.abs(rel[:, 1]), 6)) == {12.5}  # Achse ist y
        assert set(np.round(np.hypot(rel[:, 0], rel[:, 2]), 6)) == {2.5}
        laenge = np.linalg.norm(punkte[linien[:, 0]] - punkte[linien[:, 1]], axis=1)
        assert int(np.isclose(laenge, 25.0).sum()) == LAENGSLINIEN

    def test_eine_ebene_hat_keinen_umriss(self) -> None:
        from voxwerk.geometry_in.auswahl import Ebene

        e = Ebene(name="e", punkt_mm=np.zeros(3), normale=np.array([0.0, 0.0, 1.0]))
        assert umriss_linien(e) is None


class TestDreieckeInZonen:
    """Welche Dreiecke des Ergebnisnetzes gehören zu den eingefügten Zonenkörpern?"""

    @staticmethod
    def _wuerfel():
        import trimesh

        return trimesh.creation.box(extents=(10.0, 10.0, 10.0))

    @staticmethod
    def _rechte_haelfte():
        return Quader(
            name="q",
            mittelpunkt_mm=np.array([5.0, 0.0, 0.0]),
            achsen=np.eye(3),
            halbe_kanten_mm=np.array([5.0, 6.0, 6.0]),  # x von 0 bis 10
        )

    def test_die_flaechen_in_der_zone_sind_wahr_die_anderen_falsch(self) -> None:
        from voxwerk.ui.zonenumriss import dreiecke_in_zonen

        k = self._wuerfel()
        maske = dreiecke_in_zonen(
            np.asarray(k.vertices), np.asarray(k.faces), [self._rechte_haelfte()]
        )
        mitte = k.triangles_center
        plus_x = mitte[:, 0] > 4.9
        minus_x = mitte[:, 0] < -4.9
        assert maske[plus_x].all()
        assert not maske[minus_x].any()

    def test_ohne_zonen_ist_alles_falsch(self) -> None:
        from voxwerk.ui.zonenumriss import dreiecke_in_zonen

        k = self._wuerfel()
        assert not dreiecke_in_zonen(np.asarray(k.vertices), np.asarray(k.faces), []).any()

    def test_ein_hohlzylinder_erfasst_die_aussenwand(self) -> None:
        import trimesh

        from voxwerk.ui.zonenumriss import dreiecke_in_zonen

        rohr = trimesh.creation.annulus(r_min=2.0, r_max=4.0, height=10.0, sections=64)
        zone = _hohlzylinder()
        zone = Hohlzylinder(
            name="z",
            mittelpunkt_mm=np.zeros(3),
            achse=np.array([0.0, 0.0, 1.0]),
            innen_radius_mm=2.0,
            aussen_radius_mm=4.0,
            laenge_mm=10.0,
        )
        maske = dreiecke_in_zonen(np.asarray(rohr.vertices), np.asarray(rohr.faces), [zone])
        assert maske.all()


def _radial_und_laengs(punkte, mitte, achse):
    rel = punkte - mitte
    laengs = rel @ achse
    return np.linalg.norm(rel - np.outer(laengs, achse), axis=1), laengs


class TestSenkung:
    """Die Schale um eine Senkung: vier Kreise mit eigenem Radius je Ende und Längslinien."""

    def test_die_schale_zeigt_innen_und_aussen_je_ende_den_eigenen_radius(self) -> None:
        achse = np.array([1.0, 1.0, 0.0]) / np.sqrt(2.0)
        mitte = np.array([3.0, 4.0, 5.0])
        s = Hohlkegel(
            name="s",
            mittelpunkt_mm=mitte,
            achse=achse,
            innen_radius_anfang_mm=2.0,
            innen_radius_ende_mm=4.0,
            aussen_radius_anfang_mm=3.0,
            aussen_radius_ende_mm=5.0,
            laenge_mm=2.0,
        )
        punkte, linien = umriss_linien(s)
        r, t = _radial_und_laengs(punkte, mitte, achse)
        paare = {(round(float(a), 6), round(float(b), 6)) for a, b in zip(t, r, strict=True)}
        assert paare == {(-1.0, 2.0), (1.0, 4.0), (-1.0, 3.0), (1.0, 5.0)}
        laengs = [i for i, j in linien if abs(t[i] - t[j]) > 1.0]
        assert len(laengs) == 2 * LAENGSLINIEN

    def test_die_kegelflaeche_hat_zwei_kreise(self) -> None:
        k = Kegel(
            name="k",
            mittelpunkt_mm=np.zeros(3),
            achse=np.array([0.0, 0.0, 1.0]),
            radius_anfang_mm=2.0,
            radius_ende_mm=4.0,
            laenge_mm=2.0,
        )
        punkte, _ = umriss_linien(k)
        r, t = _radial_und_laengs(punkte, np.zeros(3), np.array([0.0, 0.0, 1.0]))
        assert {(round(float(a), 6), round(float(b), 6)) for a, b in zip(t, r, strict=True)} == {
            (-1.0, 2.0),
            (1.0, 4.0),
        }


def test_der_mantel_der_schale_ist_ein_kegelstumpf() -> None:
    """Die Ansicht zeichnet den Außenmantel der Schale; pyvista selbst kennt nur volle Kegel."""
    import pytest

    pytest.importorskip("pyvista")
    from voxwerk.ui.qt.szene import kegelstumpf_mantel

    achse = np.array([0.0, 0.0, 1.0])
    mantel = kegelstumpf_mantel(np.zeros(3), achse, 3.0, 5.0, 2.0)
    r, t = _radial_und_laengs(np.asarray(mantel.points), np.zeros(3), achse)
    assert {(round(float(a), 6), round(float(b), 6)) for a, b in zip(t, r, strict=True)} == {
        (-1.0, 3.0),
        (1.0, 5.0),
    }
    assert mantel.n_cells > 0
