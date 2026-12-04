# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Flächenstück und Flächenschale: Lager, Kraft und Schutz auf gewölbten Flächen (27.11.2026).

Der Anlass (Nutzer): Auch auf runden oder leicht gewölbten Flächen sollen sich Lager, Kräfte und
geschützte Bereiche anlegen lassen, vor allem bei STEP-Bauteilen. Bis dahin wurde eine solche
Fläche abgelehnt oder, wenn sie nur leicht gewölbt war, durch eine flache Ebene ersetzt. Die
Ebene fängt nur Knoten bis eine Voxelkante neben sich; ist die Wölbung tiefer, fehlt ein Teil
der Fläche.

Das Flächenstück ist die angeklickte Fläche selbst, als Dreiecksnetz (bei STEP genau die
Dreiecke der CAD-Fläche). Die Flächenschale ist der Bereich unter dieser Fläche bis zur Tiefe
`dicke_mm`, **nur auf der Materialseite** (gegen die nach außen zeigende Normale).
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("trimesh")

from voxwerk.config.lesen import _lies_auswahl  # noqa: E402
from voxwerk.core import Gitter  # noqa: E402
from voxwerk.geometry_in.auswahl import (  # noqa: E402
    Ebene,
    Flaechenauswahl,
    Flaechenschale,
    Flaechenstueck,
    Volumenauswahl,
)

RADIUS = 40.0
"""Kugelradius der Kuppel."""
HALBE_SEITE = 10.0
"""Die Kuppel liegt über dem Quadrat [-10, 10]^2."""
SCHEITEL = 5.0
"""Höhe des Scheitels über z = 0."""


def _hoehe(x, y):
    """Die Kuppel: Kugel mit Radius 40, Scheitel bei z = 5. Am Rand des Quadrats 2,5 mm tiefer."""
    return np.sqrt(RADIUS**2 - x**2 - y**2) - (RADIUS - SCHEITEL)


def _kuppel(teilung: int = 24) -> tuple[np.ndarray, np.ndarray]:
    """Dreiecksnetz der Kuppel, Normalen nach außen (+z), gegen den Uhrzeigersinn von oben."""
    s = np.linspace(-HALBE_SEITE, HALBE_SEITE, teilung + 1)
    x, y = np.meshgrid(s, s, indexing="xy")
    punkte = np.column_stack([x.ravel(), y.ravel(), _hoehe(x, y).ravel()])
    n = teilung + 1
    dreiecke = []
    for j in range(teilung):
        for i in range(teilung):
            a, b, c, d = j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i
            dreiecke += [(a, b, c), (a, c, d)]
    return punkte, np.asarray(dreiecke, dtype=np.int64)


def _stueck() -> Flaechenstueck:
    punkte, dreiecke = _kuppel()
    return Flaechenstueck(name="kuppel", eckpunkte_mm=punkte, dreiecke=dreiecke)


def _schale(dicke: float = 1.0) -> Flaechenschale:
    punkte, dreiecke = _kuppel()
    return Flaechenschale(name="schale", eckpunkte_mm=punkte, dreiecke=dreiecke, dicke_mm=dicke)


def _unter_der_kuppel(x, y, tiefe):
    """Ein Punkt `tiefe` mm unter der Kuppel, entlang der Kugelnormalen (nach innen)."""
    p = np.array([x, y, _hoehe(x, y)])
    mitte = np.array([0.0, 0.0, -(RADIUS - SCHEITEL)])
    n = (p - mitte) / np.linalg.norm(p - mitte)
    return p - tiefe * n


class TestFlaechenstueck:
    def test_ist_eine_flaechenauswahl(self):
        assert isinstance(_stueck(), Flaechenauswahl)

    def test_auf_der_flaeche_ist_der_abstand_null(self):
        punkte, dreiecke = _kuppel()
        mitten = punkte[dreiecke].mean(axis=1)
        assert np.max(_stueck().abstand(mitten)) < 1e-9

    def test_der_abstand_steht_senkrecht_auf_der_flaeche(self):
        """0,7 mm unter der Kuppel ist 0,7 mm weit weg (bis auf den Sehnenfehler der Facetten)."""
        for x, y in ((0.0, 0.0), (6.0, -3.0), (-8.0, 7.5)):
            p = _unter_der_kuppel(x, y, 0.7)
            assert _stueck().abstand(p[None, :])[0] == pytest.approx(0.7, abs=0.02)

    def test_weit_weg_ist_der_abstand_unendlich(self):
        assert np.isinf(_stueck().abstand(np.array([[500.0, 0.0, 0.0]])))[0]

    def test_die_normale_zeigt_nach_aussen(self):
        n = _stueck().normale_bei(np.array([[0.0, 0.0, SCHEITEL], [9.0, 9.0, 0.0]]))
        assert n.shape == (2, 3)
        assert np.allclose(np.linalg.norm(n, axis=1), 1.0)
        assert n[0] @ [0.0, 0.0, 1.0] > 0.99
        assert n[1] @ [1.0, 1.0, 0.0] > 0.0  # am Rand nach außen geneigt

    def test_faengt_die_ganze_gewoelbte_flaeche_auch_wo_die_ebene_daneben_liegt(self):
        """Der eigentliche Zweck: Scheitel **und** Rand gehören dazu.

        Die Kuppel fällt vom Scheitel zum Rand um 2,5 mm ab. Eine Ebene durch die Mitte der
        Fläche, mit der Voxelkante 0,5 mm als Fangabstand, verliert Scheitel oder Rand.
        """
        gitter = Gitter(44, 44, 14, 0.5, ursprung_mm=(-11.0, -11.0, -1.5))
        mitten = gitter.elementmittelpunkte()
        materiell = mitten[:, 2] <= _hoehe(
            np.clip(mitten[:, 0], -HALBE_SEITE, HALBE_SEITE),
            np.clip(mitten[:, 1], -HALBE_SEITE, HALBE_SEITE),
        )
        stueck = _stueck()
        knoten = gitter.knotenkoordinaten()[stueck.knoten(gitter, materiell)]
        scheitel = np.linalg.norm(knoten[:, :2], axis=1) < 1.0
        rand = np.max(np.abs(knoten[:, :2]), axis=1) > 9.0
        assert scheitel.any() and rand.any()

        mitte = np.array([0.0, 0.0, float(_hoehe(0.0, 0.0) + _hoehe(10.0, 10.0)) / 2.0])
        ebene = Ebene(name="ebene", punkt_mm=mitte, normale=np.array([0.0, 0.0, 1.0]))
        eben = gitter.knotenkoordinaten()[ebene.knoten(gitter, materiell)]
        eben_scheitel = np.linalg.norm(eben[:, :2], axis=1) < 1.0
        eben_ecke = np.min(np.abs(eben[:, :2]), axis=1) > 9.0
        assert not (eben_scheitel.any() and eben_ecke.any())

    @pytest.mark.parametrize(
        "eckpunkte, dreiecke, text",
        [
            (np.zeros((2, 3)), np.array([[0, 1, 1]]), "Eckpunkte"),
            (np.eye(3), np.array([[0, 1, 3]]), "Eckpunkt"),
            (np.eye(3), np.zeros((0, 3), dtype=int), "Dreieck"),
            (
                np.array([[0, 0, 0], [1, 0, 0], [np.nan, 1, 0]]),
                np.array([[0, 1, 2]]),
                "nicht endlich",
            ),
            (np.array([[0, 0, 0], [1, 0, 0], [2, 0, 0]]), np.array([[0, 1, 2]]), "Fläche"),
        ],
    )
    def test_unbrauchbare_netze_werden_abgelehnt(self, eckpunkte, dreiecke, text):
        with pytest.raises(ValueError, match=text):
            Flaechenstueck(name="x", eckpunkte_mm=eckpunkte, dreiecke=dreiecke)


class TestFlaechenschale:
    def test_ist_eine_volumenauswahl(self):
        assert isinstance(_schale(), Volumenauswahl)

    def test_unter_der_flaeche_bis_zur_dicke(self):
        s = _schale(1.0)
        innen = np.array([_unter_der_kuppel(x, y, 0.5) for x, y in ((0, 0), (7, -6), (-9, 9))])
        zu_tief = np.array([_unter_der_kuppel(x, y, 1.3) for x, y in ((0, 0), (7, -6))])
        assert s.enthaelt(innen).all()
        assert not s.enthaelt(zu_tief).any()

    def test_ueber_der_flaeche_liegt_nichts(self):
        """Nur auf der Materialseite: über der Fläche ist das Bauteil zu Ende."""
        ueber = np.array([_unter_der_kuppel(x, y, -0.5) for x, y in ((0, 0), (7, -6), (-9, 9))])
        assert not _schale(1.0).enthaelt(ueber).any()

    def test_neben_der_flaeche_liegt_nichts(self):
        """Seitlich neben dem Stück (über dessen Rand hinaus) gehört nichts dazu."""
        neben = np.array([[12.0, 0.0, float(_hoehe(10.0, 0.0)) - 0.3]])
        assert not _schale(1.0).enthaelt(neben).any()

    def test_im_voxelfeld_eine_geschlossene_schicht(self):
        gitter = Gitter(44, 44, 16, 0.5, ursprung_mm=(-11.0, -11.0, -2.5))
        maske = _schale(1.5).elemente(gitter)
        mitten = gitter.elementmittelpunkte()[maske]
        # jede Säule unter der Kuppel (im Innern des Quadrats) hat mindestens ein Element
        saeulen = {(round(x, 3), round(y, 3)) for x, y in mitten[:, :2]}
        s = np.arange(-9.75, 9.76, 0.5)
        assert all((round(x, 3), round(y, 3)) in saeulen for x in s for y in s)

    @pytest.mark.parametrize("dicke", [0.0, -1.0, float("nan")])
    def test_eine_schale_ohne_dicke_wird_abgelehnt(self, dicke):
        with pytest.raises(ValueError, match="dicke_mm"):
            _schale(dicke)


class TestAusDerDatei:
    def test_flaechenstueck_wird_gelesen_und_gedreht(self):
        punkte, dreiecke = _kuppel(4)
        angabe = _lies_auswahl(
            {"flaechenstueck": {"eckpunkte_mm": punkte.tolist(), "dreiecke": dreiecke.tolist()}},
            "Test",
        )
        drehung = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
        verschiebung = np.array([1.0, 2.0, 3.0])
        s = angabe.erzeuge("s", drehung, verschiebung)
        assert isinstance(s, Flaechenstueck)
        assert np.allclose(s.eckpunkte_mm, punkte @ drehung.T + verschiebung)
        assert np.array_equal(s.dreiecke, dreiecke)
        # Die Normale dreht mit: oben (+z im CAD) wird -y.
        n = s.normale_bei(np.array([[1.0, 2.0 - SCHEITEL, 3.0]]))[0]
        assert n @ [0.0, -1.0, 0.0] > 0.99

    def test_flaechenschale_wird_gelesen(self):
        punkte, dreiecke = _kuppel(4)
        angabe = _lies_auswahl(
            {
                "flaechenschale": {
                    "eckpunkte_mm": punkte.tolist(),
                    "dreiecke": dreiecke.tolist(),
                    "dicke_mm": 2.0,
                }
            },
            "Test",
        )
        s = angabe.erzeuge("s", np.eye(3), np.zeros(3))
        assert isinstance(s, Flaechenschale)
        assert s.dicke_mm == 2.0

    def test_ein_kaputtes_netz_wird_beim_lesen_gemeldet(self):
        with pytest.raises(ValueError, match="Eckpunkt"):
            _lies_auswahl(
                {
                    "flaechenstueck": {
                        "eckpunkte_mm": [[0, 0, 0], [1, 0, 0]],
                        "dreiecke": [[0, 1, 2]],
                    }
                },
                "Test",
            )

    def test_dreiecke_muessen_ganze_zahlen_sein(self):
        with pytest.raises(ValueError, match="ganze"):
            _lies_auswahl(
                {
                    "flaechenstueck": {
                        "eckpunkte_mm": [[0, 0, 0], [1, 0, 0], [0, 1, 0]],
                        "dreiecke": [[0, 1, 2.5]],
                    }
                },
                "Test",
            )


class TestVorauswahl:
    """Die Vorauswahl (Reichweite, k-d-Baum) ändert nichts am Ergebnis, nur an der Rechenzeit."""

    def test_der_abstand_bis_zur_grenze_stimmt_mit_dem_vollen_ueberein(self):
        rng = np.random.default_rng(0)
        punkte = rng.uniform([-12, -12, -4], [12, 12, 8], size=(4000, 3))
        stueck = _stueck()
        voll = stueck.abstand(punkte)
        for grenze in (0.3, 1.0, 2.5):
            begrenzt = stueck.abstand_bis(punkte, grenze)
            nah = voll <= grenze
            assert np.allclose(begrenzt[nah], voll[nah])
            assert np.all(begrenzt[~nah] > grenze)

    def test_die_knoten_sind_dieselben_wie_mit_dem_vollen_abstand(self):
        gitter = Gitter(44, 44, 14, 0.5, ursprung_mm=(-11.0, -11.0, -1.5))
        materiell = np.ones(gitter.nel, dtype=bool)
        stueck = _stueck()
        erwartet = np.flatnonzero(
            (stueck.abstand(gitter.knotenkoordinaten()) <= gitter.h_mm)
            & gitter.materielle_knoten(materiell)
        )
        assert np.array_equal(stueck.knoten(gitter, materiell), erwartet)
