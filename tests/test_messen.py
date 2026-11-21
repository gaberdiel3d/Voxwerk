"""Messen am Netz: Abstand, Fläche, Kante, Bohrung und Zapfen (Nutzer, 21.11.2026).

Gewünscht: Merkmale wählen (Flächen, Kanten, Bohrungen) und bei Löchern und Kreiskanten den
Durchmesser sehen. Gerechnet wird auf bekannten Körpern, deren Maße man im Kopf hat.
"""

from __future__ import annotations

import numpy as np
import pytest
import trimesh

from voxwerk.ui.flaechen import sammle_flaechenwissen
from voxwerk.ui.messen import messe_abstand, messe_merkmal, messe_zwischen


def _netz(koerper: trimesh.Trimesh):
    punkte = np.asarray(koerper.vertices, dtype=np.float64)
    dreiecke = np.asarray(koerper.faces, dtype=np.int64)
    return punkte, dreiecke, sammle_flaechenwissen(punkte, dreiecke)


def _dreieck_bei(punkte, dreiecke, ort) -> int:
    mitten = punkte[dreiecke].mean(axis=1)
    return int(np.argmin(np.linalg.norm(mitten - np.asarray(ort), axis=1)))


class TestAbstand:
    def test_abstand_und_komponenten(self) -> None:
        m = messe_abstand(np.array([0.0, 0.0, 0.0]), np.array([3.0, 4.0, 12.0]))
        assert m.art == "abstand"
        assert m.wert_mm == pytest.approx(13.0)
        assert "13,00 mm" in m.text
        assert m.segmente.shape == (1, 2, 3)

    def test_gleiche_punkte_geben_null(self) -> None:
        m = messe_abstand(np.zeros(3), np.zeros(3))
        assert m.wert_mm == 0.0


class TestKasten:
    @pytest.fixture
    def kasten(self):
        return _netz(trimesh.creation.box(extents=(10.0, 20.0, 30.0)))

    def test_flaeche_gibt_inhalt_und_kanten(self, kasten) -> None:
        punkte, dreiecke, wissen = kasten
        ort = np.array([5.0, 0.0, 0.0])  # Mitte der Fläche x = +5, 20 x 30
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.5)
        assert m.art == "flaeche"
        assert m.wert_mm == pytest.approx(600.0, rel=1e-6)
        assert "600,0 mm²" in m.text
        assert "20,00 x 30,00" in m.text or "30,00 x 20,00" in m.text

    def test_gerade_kante_gibt_laenge(self, kasten) -> None:
        punkte, dreiecke, wissen = kasten
        ort = np.array([5.0, 10.0, 3.0])  # auf der Kante x = 5, y = 10, Länge in z = 30
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.5)
        assert m.art == "kante"
        assert m.wert_mm == pytest.approx(30.0, rel=1e-6)
        assert "30,00 mm" in m.text

    def test_weit_von_jeder_kante_ist_es_die_flaeche(self, kasten) -> None:
        punkte, dreiecke, wissen = kasten
        ort = np.array([5.0, 3.0, 4.0])
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.5)
        assert m.art == "flaeche"


class TestRunde:
    def test_zapfen_gibt_durchmesser(self) -> None:
        punkte, dreiecke, wissen = _netz(
            trimesh.creation.cylinder(radius=4.0, height=10.0, sections=64)
        )
        ort = np.array([4.0, 0.0, 0.0])
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.3)
        assert m.art == "zapfen"
        assert m.wert_mm == pytest.approx(8.0, rel=0.01)
        assert "Ø 8,0" in m.text

    def test_loch_gibt_durchmesser(self) -> None:
        punkte, dreiecke, wissen = _netz(
            trimesh.creation.annulus(r_min=3.0, r_max=7.0, height=10.0, sections=64)
        )
        ort = np.array([3.0, 0.0, 0.0])  # Innenwand
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.3)
        assert m.art == "bohrung"
        assert m.wert_mm == pytest.approx(6.0, rel=0.01)
        assert "Ø 6,0" in m.text

    def test_kreiskante_gibt_durchmesser(self) -> None:
        punkte, dreiecke, wissen = _netz(
            trimesh.creation.annulus(r_min=3.0, r_max=7.0, height=10.0, sections=64)
        )
        # Auf dem inneren Rand der oberen Stirnseite (z = 5), Ø 6.
        winkel = np.radians(10.0)
        ort = np.array([3.0 * np.cos(winkel), 3.0 * np.sin(winkel), 5.0])
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.3)
        assert m.art == "kreiskante"
        assert m.wert_mm == pytest.approx(6.0, rel=0.01)
        assert "Ø 6,0" in m.text

    def test_hervorhebung_gehoert_zum_merkmal(self) -> None:
        punkte, dreiecke, wissen = _netz(
            trimesh.creation.annulus(r_min=3.0, r_max=7.0, height=10.0, sections=64)
        )
        ort = np.array([3.0, 0.0, 0.0])
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.3)
        assert len(m.dreiecke) > 20  # die Innenwand, nicht ein einzelnes Dreieck
        assert m.ort.shape == (3,)


class TestZweiMerkmale:
    """Zwei Bohrungen geben zwei Werte: Abstand der Mitten und Kante zu Kante (21.11.2026)."""

    @staticmethod
    def _platte_mit_zwei_loechern(abstand: float = 20.0, r1: float = 3.0, r2: float = 4.0):
        """Eine Platte mit zwei Bohrungen, aus zwei Ringen (Innenwände) zusammengesetzt.

        Die Löcher sind Innenwände zweier Hohlzylinder; gemessen wird ihre Lage, nicht eine Platte.
        """
        a = trimesh.creation.annulus(r_min=r1, r_max=r1 + 3.0, height=10.0, sections=64)
        b = trimesh.creation.annulus(r_min=r2, r_max=r2 + 3.0, height=10.0, sections=64)
        b.apply_translation([abstand, 0.0, 0.0])
        return trimesh.util.concatenate([a, b])

    def test_zwei_bohrungen_mitte_und_kante(self) -> None:
        punkte, dreiecke, wissen = _netz(self._platte_mit_zwei_loechern(20.0, 3.0, 4.0))
        m1 = messe_merkmal(
            punkte, dreiecke, _dreieck_bei(punkte, dreiecke, [3.0, 0, 0]), [3.0, 0, 0], wissen, 0.3
        )
        ort2 = [20.0 + 4.0, 0.0, 0.0]
        m2 = messe_merkmal(
            punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort2), ort2, wissen, 0.3
        )
        assert m1.art == m2.art == "bohrung"
        z = messe_zwischen(m1, m2)
        assert z.art == "paar"
        assert z.wert_mm == pytest.approx(20.0, rel=0.01)  # Abstand der Mitten
        assert "Abstand der Mitten 20,0" in z.text
        assert "Kante zu Kante 13,0" in z.text  # 20 - 3 - 4

    def test_der_axiale_versatz_zaehlt_nicht_zum_mittenabstand(self) -> None:
        platte = self._platte_mit_zwei_loechern(20.0, 3.0, 3.0)
        # zweiter Ring 2 mm höher: gleiche Achsrichtung, Mitten axial versetzt
        punkte, dreiecke, wissen = _netz(platte)
        m1 = messe_merkmal(
            punkte, dreiecke, _dreieck_bei(punkte, dreiecke, [3.0, 0, 0]), [3.0, 0, 0], wissen, 0.3
        )
        ort2 = [23.0, 0.0, 0.0]
        m2 = messe_merkmal(
            punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort2), ort2, wissen, 0.3
        )
        z = messe_zwischen(m1, m2)
        assert z.wert_mm == pytest.approx(20.0, rel=0.01)

    def test_kreiskanten_geben_ebenfalls_zwei_werte(self) -> None:
        punkte, dreiecke, wissen = _netz(self._platte_mit_zwei_loechern(20.0, 3.0, 3.0))
        w = np.radians(10.0)
        o1 = [3.0 * np.cos(w), 3.0 * np.sin(w), 5.0]
        o2 = [20.0 + 3.0 * np.cos(w), 3.0 * np.sin(w), 5.0]
        m1 = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, o1), o1, wissen, 0.3)
        m2 = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, o2), o2, wissen, 0.3)
        assert m1.art == m2.art == "kreiskante"
        z = messe_zwischen(m1, m2)
        assert "Abstand der Mitten 20,0" in z.text
        assert "Kante zu Kante 14,0" in z.text

    def test_zwei_parallele_flaechen_geben_ihren_abstand(self) -> None:
        punkte, dreiecke, wissen = _netz(trimesh.creation.box(extents=(10.0, 20.0, 30.0)))
        o1, o2 = np.array([5.0, 0.0, 0.0]), np.array([-5.0, 0.0, 0.0])
        m1 = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, o1), o1, wissen, 0.5)
        m2 = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, o2), o2, wissen, 0.5)
        z = messe_zwischen(m1, m2)
        assert z.wert_mm == pytest.approx(10.0, rel=1e-6)
        assert "parallel" in z.text
