# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Messen am Netz: Abstand, Fläche, Kante, Bohrung und Zapfen (Nutzer, 21.11.2026).

Gewünscht: Merkmale wählen (Flächen, Kanten, Bohrungen) und bei Löchern und Kreiskanten den
Durchmesser sehen. Gerechnet wird auf bekannten Körpern, deren Maße man im Kopf hat.
"""

from __future__ import annotations

import numpy as np
import pytest
import trimesh

from voxwerk.ui.flaechen import sammle_flaechenwissen
from voxwerk.ui.messen import Messung, messe_merkmal, messe_zwischen


def _netz(koerper: trimesh.Trimesh):
    punkte = np.asarray(koerper.vertices, dtype=np.float64)
    dreiecke = np.asarray(koerper.faces, dtype=np.int64)
    return punkte, dreiecke, sammle_flaechenwissen(punkte, dreiecke)


def _dreieck_bei(punkte, dreiecke, ort) -> int:
    mitten = punkte[dreiecke].mean(axis=1)
    return int(np.argmin(np.linalg.norm(mitten - np.asarray(ort), axis=1)))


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
        assert m.angaben == (("Flächeninhalt", "600,0 mm²"),)

    def test_gerade_kante_gibt_laenge(self, kasten) -> None:
        punkte, dreiecke, wissen = kasten
        ort = np.array([5.0, 10.0, 3.0])  # auf der Kante x = 5, y = 10, Länge in z = 30
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.5)
        assert m.art == "kante"
        assert m.wert_mm == pytest.approx(30.0, rel=1e-6)
        assert m.angaben == (("Länge", "30,00 mm"),)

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
        assert dict(m.angaben)["Durchmesser"].startswith("8,0")

    def test_loch_gibt_durchmesser(self) -> None:
        punkte, dreiecke, wissen = _netz(
            trimesh.creation.annulus(r_min=3.0, r_max=7.0, height=10.0, sections=64)
        )
        ort = np.array([3.0, 0.0, 0.0])  # Innenwand
        m = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, ort), ort, wissen, 0.3)
        assert m.art == "bohrung"
        assert m.wert_mm == pytest.approx(6.0, rel=0.01)
        assert dict(m.angaben)["Durchmesser"].startswith("6,0")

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
        assert dict(m.angaben)["Durchmesser"].startswith("6,0")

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
        assert dict(z.angaben)["Abstand der Mitten"].startswith("20,0")
        assert dict(z.angaben)["Kleinster Abstand"].startswith("13,0")  # 20 - 3 - 4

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
        assert dict(z.angaben)["Abstand der Mitten"].startswith("20,0")
        assert dict(z.angaben)["Kleinster Abstand"].startswith("14,0")

    def test_zwei_parallele_flaechen_geben_ihren_abstand(self) -> None:
        punkte, dreiecke, wissen = _netz(trimesh.creation.box(extents=(10.0, 20.0, 30.0)))
        o1, o2 = np.array([5.0, 0.0, 0.0]), np.array([-5.0, 0.0, 0.0])
        m1 = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, o1), o1, wissen, 0.5)
        m2 = messe_merkmal(punkte, dreiecke, _dreieck_bei(punkte, dreiecke, o2), o2, wissen, 0.5)
        z = messe_zwischen(m1, m2)
        assert z.wert_mm == pytest.approx(10.0, rel=1e-6)
        assert z.angaben == (("Abstand der Flächen", "10,00 mm"),)


def test_laengen_in_zoll_und_mit_punkt():
    """Audit B27 (04.12.2026): Immer mm und immer Komma."""
    import numpy as np

    from voxwerk.ui import einheiten as eh
    from voxwerk.ui import zahlen

    vorher = zahlen.einstellung()
    try:
        zahlen.setze_einstellung(zahlen.PUNKT)
        a, b = (Messung("ecke", (), 0.0, np.array([x, 0.0, 0.0])) for x in (0.0, 25.4))
        m = messe_zwischen(a, b, eh.einheit("laenge", "in"))
        ((_name, wert),) = m.angaben
        assert wert.startswith("1.0") and wert.endswith(" in")
        assert m.wert_mm == 25.4
    finally:
        zahlen.setze_einstellung(vorher)


def test_ein_leeres_netz_hat_keine_kanten():
    """Audit B27: `baue_kanten` lief bei null Dreiecken in einen Indexfehler."""
    import numpy as np

    from voxwerk.ui.messen import baue_kanten

    k = baue_kanten(np.zeros((0, 3), dtype=np.int64), np.zeros(0, dtype=np.int64))
    assert len(k.segmente) == 0 and len(k.paare) == 0


class TestKuerzesterAbstand:
    """Gemessen wird zum nächsten Punkt, nicht zur angeklickten Stelle (Nutzer, 01.01.2027)."""

    @staticmethod
    def _miss(netz, ort):
        from voxwerk.ui.bezug import scharfe_kanten
        from voxwerk.ui.messen import baue_kanten

        punkte, dreiecke, wissen = netz
        kanten = baue_kanten(dreiecke, wissen.marken)
        zelle = _dreieck_bei(punkte, dreiecke, ort)
        scharfe = scharfe_kanten(punkte, dreiecke, kanten)
        return messe_merkmal(punkte, dreiecke, zelle, ort, wissen, 0.5, kanten, scharfe=scharfe)

    def test_ecke_gegen_ecke_kante_und_flaeche(self) -> None:
        netz = _netz(trimesh.creation.box(extents=(10.0, 20.0, 30.0)))
        ecke = self._miss(netz, [5.0, 10.0, 14.8])
        assert ecke.art == "ecke" and np.allclose(ecke.ort, [5, 10, 15]) and ecke.angaben == ()
        gegen = {
            "ecke": ([-5.0, -10.0, 15.0], np.hypot(10, 20)),
            "kante": ([-5.0, -10.0, 3.0], np.hypot(10, 20)),  # der Lotpunkt ist ihr Ende
            "flaeche": ([-5.0, 2.0, 3.0], 10.0),
        }
        for art, (ort, soll) in gegen.items():
            b = self._miss(netz, ort)
            assert b.art == art
            for z in (messe_zwischen(ecke, b), messe_zwischen(b, ecke)):
                assert z.art == "paar" and z.wert_mm == pytest.approx(soll)
                assert np.linalg.norm(np.diff(z.segmente[0], axis=0)) == pytest.approx(soll)

    def test_ecke_gegen_bohrung_gibt_achse_und_wand(self) -> None:
        ring = trimesh.creation.annulus(r_min=3.0, r_max=7.0, height=10.0, sections=64)
        kasten = trimesh.creation.box(extents=(4.0, 4.0, 10.0))
        kasten.apply_translation([22.0, 2.0, 0.0])  # die Ecke (20, 0, 5)
        netz = _netz(trimesh.util.concatenate([ring, kasten]))
        ecke, loch = self._miss(netz, [20.0, 0.0, 5.0]), self._miss(netz, [3.0, 0.0, 0.0])
        assert (ecke.art, loch.art) == ("ecke", "bohrung")
        werte = dict(messe_zwischen(ecke, loch).angaben)
        assert werte["Abstand zur Achse"].startswith("20,0")
        assert werte["Kleinster Abstand"].startswith("17,0")

    def test_kurze_kanten_bleiben_waehlbar(self) -> None:
        netz = _netz(trimesh.creation.box(extents=(10.0, 20.0, 1.0)))
        assert self._miss(netz, [5.0, 10.0, 0.0]).art == "kante"

    def test_auf_einer_kante_zaehlt_nicht_die_klickstelle(self) -> None:
        netz = _netz(trimesh.creation.box(extents=(10.0, 20.0, 30.0)))
        ecke = self._miss(netz, [5.0, 10.0, 15.0])
        for z in (-8.0, 0.0, 9.0):
            kante = self._miss(netz, [-5.0, 10.0, z])
            assert kante.art == "kante"
            assert messe_zwischen(ecke, kante).angaben == (("Kleinster Abstand", "10,00 mm"),)
        quer, hoch = self._miss(netz, [0.0, 10.0, 15.0]), self._miss(netz, [5.0, -10.0, 2.0])
        z = messe_zwischen(quer, hoch)
        assert z.wert_mm == pytest.approx(20.0) and np.allclose(
            z.von_nach, [[5, 10, 15], [5, -10, 15]]
        )

    def test_kante_gegen_flaeche_und_was_sich_beruehrt(self) -> None:
        netz = _netz(trimesh.creation.box(extents=(10.0, 20.0, 30.0)))
        kante = self._miss(netz, [5.0, 10.0, 0.0])
        assert messe_zwischen(kante, self._miss(netz, [-5, 1, 7])).wert_mm == pytest.approx(10.0)
        daneben = messe_zwischen(kante, self._miss(netz, [5, 1, 7]))
        assert daneben.wert_mm == 0.0 and daneben.von_nach is None

    def test_bohrung_zur_seitenflaeche_trotz_grobem_netz(self) -> None:
        """Das Netz hat 14 Ecken; zur Fläche hin liegt eine Facette, keine Ecke."""
        ring = trimesh.creation.annulus(r_min=3.0, r_max=7.0, height=10.0, sections=14)
        ring.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 14, [0, 0, 1]))
        kasten = trimesh.creation.box(extents=(4.0, 30.0, 10.0))
        kasten.apply_translation([22.0, 0.0, 0.0])
        netz = _netz(trimesh.util.concatenate([ring, kasten]))
        loch = self._miss(netz, [3.0 * np.cos(np.pi / 14), 0.0, 0.0])
        flaeche = self._miss(netz, [20.0, 5.0, 1.6])
        assert (loch.art, flaeche.art) == ("bohrung", "flaeche")
        for z in (messe_zwischen(loch, flaeche), messe_zwischen(flaeche, loch)):
            assert z.angaben == (
                ("Abstand zur Achse", "20,00 mm"),
                ("Kleinster Abstand", "17,00 mm"),
            )

    def test_bohrung_im_zapfen_schneidet_ihn_nicht(self) -> None:
        netz = _netz(trimesh.creation.annulus(r_min=3.0, r_max=7.0, height=10.0, sections=64))
        innen, aussen = self._miss(netz, [3.0, 0, 0]), self._miss(netz, [7.0, 0, 0])
        werte = dict(messe_zwischen(innen, aussen).angaben)
        assert werte == {"Abstand der Mitten": "0,00 mm", "Kleinster Abstand": "4,00 mm"}

    def test_geneigte_achsen(self) -> None:
        a = trimesh.creation.cylinder(radius=2.0, height=10.0, sections=64)
        b = trimesh.creation.cylinder(radius=3.0, height=40.0, sections=64)
        b.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
        b.apply_translation([12.0, 0.0, 0.0])
        netz = _netz(trimesh.util.concatenate([a, b]))
        z = messe_zwischen(self._miss(netz, [2.0, 0, 0]), self._miss(netz, [9.0, 2.0, 0]))
        assert dict(z.angaben) == {
            "Winkel der Achsen": "90,0°",
            "Abstand der Achsen": "12,00 mm",
            "Kleinster Abstand": "7,00 mm",
        }
