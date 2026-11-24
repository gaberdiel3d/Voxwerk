"""Vorne und hinten liegende Kanten eines Körpers (Nutzer, 24.11.2026).

Der Nutzer wollte sichtbare Kanten normal und verdeckte feiner oder gestrichelt sehen. Welche
Kante hinten liegt, folgt aus der Blickrichtung: Eine Kante ist verdeckt, wenn **alle** anliegenden
Flächen vom Betrachter wegzeigen.
"""

import numpy as np
import pytest

from voxwerk.ui.kantenbild import Kantenbild, striche_je_kante

WUERFEL_ECKEN = np.array(
    [[x, y, z] for z in (0.0, 1.0) for y in (0.0, 1.0) for x in (0.0, 1.0)], dtype=np.float64
)
# Zwölf Dreiecke, von außen gesehen gegen den Uhrzeigersinn (Normalen zeigen nach außen).
WUERFEL_DREIECKE = np.array(
    [
        [0, 2, 1], [1, 2, 3],  # z = 0 (unten)
        [4, 5, 6], [5, 7, 6],  # z = 1 (oben)
        [0, 1, 4], [1, 5, 4],  # y = 0
        [2, 6, 3], [3, 6, 7],  # y = 1
        [0, 4, 2], [2, 4, 6],  # x = 0
        [1, 3, 5], [3, 7, 5],  # x = 1
    ],
    dtype=np.int64,
)  # fmt: skip


def _wuerfel(umgedreht: bool = False) -> Kantenbild:
    d = WUERFEL_DREIECKE[:, ::-1] if umgedreht else WUERFEL_DREIECKE
    return Kantenbild(WUERFEL_ECKEN, d, knickwinkel_grad=25.0)


class TestKantenAufbau:
    def test_ein_wuerfel_hat_zwoelf_kanten(self):
        assert _wuerfel().anzahl == 12

    def test_flache_nachbarn_ergeben_keine_kante(self):
        # Die Diagonalen innerhalb einer Würfelfläche liegen in einer Ebene.
        k = _wuerfel()
        laengen = np.linalg.norm(k.ende_b - k.ende_a, axis=1)
        assert np.allclose(laengen, 1.0)

    def test_ein_offenes_netz_hat_seine_randkanten(self):
        punkte = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0]], dtype=np.float64)
        k = Kantenbild(punkte, np.array([[0, 1, 2]]), knickwinkel_grad=25.0)
        assert k.anzahl == 3

    def test_leeres_netz_wirft_nicht(self):
        k = Kantenbild(np.zeros((0, 3)), np.zeros((0, 3), dtype=np.int64), knickwinkel_grad=25.0)
        assert k.anzahl == 0
        assert k.sichtbar(np.array([1.0, 2.0, 3.0])).size == 0


class TestVorneUndHinten:
    def test_von_schraeg_oben_sind_drei_kanten_verdeckt(self):
        """Die drei Kanten an der abgewandten Ecke (0,0,0) sind hinten, neun sind vorne."""
        k = _wuerfel()
        sicht = k.sichtbar(np.array([4.0, 3.0, 2.5]))
        assert int(sicht.sum()) == 9
        # Hinten liegen genau die drei Kanten an der abgewandten Ecke (0, 0, 0).
        for i in np.flatnonzero(~sicht):
            ecken = np.vstack([k.ende_a[i], k.ende_b[i]])
            assert np.any(np.all(ecken == 0.0, axis=1))

    def test_genau_von_vorn_sind_nur_die_vier_kanten_der_vorderseite_vorne(self):
        """Die Tiefenkanten sehen den Betrachter nur von der Seite: Ihre Flächen zeigen weg."""
        k = _wuerfel()
        sicht = k.sichtbar(np.array([0.5, -5.0, 0.5]))
        assert int(sicht.sum()) == 4
        for i in np.flatnonzero(sicht):
            assert k.ende_a[i][1] == 0.0 and k.ende_b[i][1] == 0.0

    def test_umgedrehte_windung_gibt_dasselbe_ergebnis(self):
        """Das Vorzeichen des Volumens dreht die Normalen zurück."""
        a = _wuerfel().sichtbar(np.array([4.0, 3.0, 2.5]))
        b = _wuerfel(umgedreht=True).sichtbar(np.array([4.0, 3.0, 2.5]))
        assert np.array_equal(a, b)

    def test_parallele_ansicht_nutzt_die_richtung(self):
        k = _wuerfel()
        punkt = k.sichtbar(np.array([1.0e6, 0.75e6, 0.625e6]))  # sehr weit weg
        richtung = k.sichtbar_parallel(np.array([4.0, 3.0, 2.5]))
        assert np.array_equal(punkt, richtung)


class TestStriche:
    def test_eine_kante_wird_in_striche_geteilt(self):
        a = np.array([[0.0, 0.0, 0.0]])
        b = np.array([[10.0, 0.0, 0.0]])
        s = striche_je_kante(a, b, strich_mm=1.0, luecke_mm=1.0)
        assert s.kante.tolist() == [0] * len(s.kante)
        assert len(s.kante) == 5
        laengen = np.linalg.norm(s.ende - s.anfang, axis=1)
        assert np.allclose(laengen, 1.0)

    def test_der_letzte_strich_endet_an_der_kante(self):
        a = np.array([[0.0, 0.0, 0.0]])
        b = np.array([[3.5, 0.0, 0.0]])
        s = striche_je_kante(a, b, strich_mm=1.0, luecke_mm=1.0)
        assert np.all(s.ende[:, 0] <= 3.5 + 1e-12)
        assert np.all(s.anfang[:, 0] >= 0.0)

    def test_eine_kurze_kante_bekommt_einen_strich(self):
        a = np.array([[0.0, 0.0, 0.0]])
        b = np.array([[0.2, 0.0, 0.0]])
        s = striche_je_kante(a, b, strich_mm=1.0, luecke_mm=1.0)
        assert len(s.kante) == 1
        assert np.allclose(s.ende[0], b[0])

    def test_ungueltige_laengen_werfen(self):
        a = np.zeros((1, 3))
        b = np.ones((1, 3))
        with pytest.raises(ValueError, match="Strichlänge"):
            striche_je_kante(a, b, strich_mm=0.0, luecke_mm=1.0)
        with pytest.raises(ValueError, match="Lücke"):
            striche_je_kante(a, b, strich_mm=1.0, luecke_mm=-1.0)
