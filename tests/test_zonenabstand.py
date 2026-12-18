# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Abstand zur Ausnahmezone am Netz: auch jenseits der Grenzen eines begrenzten Flächenstücks.

Befund 17.12.2026 (Torsion an der x-Achse): `Zylinder.abstand` ist außerhalb der Länge unendlich,
damit die Knotenwahl keine andere Bohrung auf derselben Achse mitnimmt. Die Ausnahmezone um Lager
und Last fragte denselben Abstand; der Boden einer Sacklochbohrung neben der Kraftfläche lag damit
nie in der Zone, und seine singuläre Ecke bestimmte die Auslastung. Im Voxelmodell wächst die Zone
in alle Richtungen um die getroffenen Elemente, auch über das Ende hinaus.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np

from voxwerk.config.lesen import AuswahlAngabe
from voxwerk.geometry_in.auswahl import Ebene, Kegel, Quader, Zylinder


def _zylinder() -> Zylinder:
    # Bohrung längs z von z = 0 bis z = 10, Radius 3.
    return Zylinder(
        name="b",
        mittelpunkt_mm=np.array([0.0, 0.0, 5.0]),
        achse=np.array([0.0, 0.0, 1.0]),
        radius_mm=3.0,
        laenge_mm=10.0,
    )


class TestZylinder:
    def test_innerhalb_der_laenge_wie_der_abstand(self) -> None:
        z = _zylinder()
        p = np.array([[4.0, 0.0, 5.0], [0.5, 0.0, 2.0], [0.0, 3.0, 9.9]])
        assert np.allclose(z.zonenabstand(p), z.abstand(p))

    def test_jenseits_des_endes_zur_randkante(self) -> None:
        z = _zylinder()
        # 1 mm unter dem Ende, 1 mm innerhalb des Radius: Ecke am Bohrungsboden.
        p = np.array([[2.0, 0.0, -1.0], [0.0, 0.0, -1.0], [3.0, 0.0, 12.0]])
        assert np.allclose(z.zonenabstand(p), [math.sqrt(2.0), math.sqrt(10.0), 2.0])

    def test_die_knotenwahl_bleibt_unveraendert(self) -> None:
        z = _zylinder()
        assert np.isinf(z.abstand(np.array([[2.0, 0.0, -1.0]])))[0]


class TestKegel:
    def test_jenseits_des_endes_zur_randkante(self) -> None:
        # Senkung längs z von z = 0 (Radius 2) bis z = 2 (Radius 4).
        k = Kegel(
            name="s",
            mittelpunkt_mm=np.array([0.0, 0.0, 1.0]),
            achse=np.array([0.0, 0.0, 1.0]),
            radius_anfang_mm=2.0,
            radius_ende_mm=4.0,
            laenge_mm=2.0,
        )
        p = np.array([[2.0, 0.0, -1.0], [3.0, 0.0, 1.0], [6.0, 0.0, 3.0]])
        assert np.allclose(k.zonenabstand(p), [1.0, 0.0, math.sqrt(5.0)])


class TestEbene:
    def test_unbegrenzt_wie_der_abstand(self) -> None:
        e = Ebene(name="e", punkt_mm=np.zeros(3), normale=np.array([0.0, 0.0, 1.0]))
        p = np.array([[100.0, -50.0, 2.0]])
        assert np.allclose(e.zonenabstand(p), [2.0])

    def test_begrenzt_jenseits_des_randes(self) -> None:
        stueck = Quader(
            name="q",
            mittelpunkt_mm=np.zeros(3),
            achsen=np.eye(3),
            halbe_kanten_mm=np.array([5.0, 5.0, 0.5]),
        )
        e = Ebene(
            name="e", punkt_mm=np.zeros(3), normale=np.array([0.0, 0.0, 1.0]), begrenzung=stueck
        )
        p = np.array([[1.0, 1.0, 2.0], [8.0, 0.0, 0.0], [8.0, 9.0, 1.0]])
        assert np.allclose(e.zonenabstand(p), [2.0, 3.0, math.sqrt(9.0 + 16.0 + 1.0)])
        assert np.isinf(e.abstand(p[1:2]))[0]


class TestAusnahmezoneAmNetz:
    def test_der_boden_einer_sacklochbohrung_liegt_in_der_zone(self) -> None:
        from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem
        from voxwerk.validation.am_netz import _ausgenommen_um_auswahl

        system = Druckkoordinatensystem.aus_bettflaeche((0, 0, 0), (0, 0, 1))
        bohrung = AuswahlAngabe(
            art="zylinder",
            werte={
                "mittelpunkt_mm": np.array([0.0, 0.0, 5.0]),
                "achse": np.array([0.0, 0.0, 1.0]),
                "radius_mm": 3.0,
                "laenge_mm": 10.0,
            },
        )
        kraft = SimpleNamespace(name="k", auswahl=bohrung, auswahlen=(bohrung,))
        konfig = SimpleNamespace(lager=(), kraefte=(kraft,), federn=())
        # Ecke am Boden, Mitte des Bodens, weit unter dem Boden.
        cad = [[2.8, 0.0, -0.3], [0.0, 0.0, -0.5], [0.0, 0.0, -9.0]]
        mitten = np.array([system.punkt_hin(np.array(q)) for q in cad])
        aus = _ausgenommen_um_auswahl(konfig, system, mitten, 1.0)
        assert aus.tolist() == [True, False, False]
