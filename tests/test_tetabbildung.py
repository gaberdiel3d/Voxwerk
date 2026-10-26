"""Voxeldichten auf Tetraeder abbilden -- und die Ableitung zurück.

Versuchszweig `versuch/tetraeder`. Variante B: Die Entwurfsvariablen und
der Überhangfilter bleiben auf dem Voxelgitter (Schichten!), die FE-Rechnung
läuft auf einem körperangepassten Tetraedernetz. Dazwischen steht diese
Abbildung.

**Stützpunkte statt Mittelpunkt.** Ein Tetraeder deckt je nach Größe zwei
bis sechs Voxel ab (am Bauteil aus `examples` gemessen: 318.087 Voxel gegen
161.994 Tetraeder bei 2 mm und 53.802 bei 3 mm). Mit dem Mittelpunkt allein
ginge ein dünner Steg verloren, der nur eines dieser Voxel füllt. Deshalb
vier Stützpunkte je Tetraeder, und die Steifigkeit wird über die
**Steifigkeiten** gemittelt, nicht über die Dichten (Voigt statt
Mittelung vor der Potenz) -- ein halb gefülltes Element behält so einen
Teil seiner Steifigkeit.

**Das Netz ist die wahre Geometrie.** Ein Stützpunkt kann im Körper liegen
und trotzdem in einem Voxel, dessen Mittelpunkt außerhalb liegt und das
deshalb als leer gilt. Dort Dichte 0 abzulesen schnitte dem Bauteil eine
Haut weg.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.core.problem import Gitter
from strukturoptimierer.design.tetabbildung import (
    ANZAHL_STUETZPUNKTE,
    Tetabbildung,
    stuetzpunkte,
)


def _netz(n=4, laenge=4.0):
    """Ein Würfelnetz aus Tetraedern, ohne gmsh."""
    from skfem import MeshTet

    achse = np.linspace(0.0, laenge, n + 1)
    netz = MeshTet.init_tensor(achse, achse, achse)
    return netz.p.T.copy(), netz.t.T.copy()


def _gitter(n=4, h=1.0):
    return Gitter(n, n, n, h_mm=h)


def _keine_leeren(g):
    return np.zeros(g.nel, dtype=bool)


class TestDieStuetzpunkte:
    def test_vier_je_tetraeder(self):
        knoten, tet = _netz()
        assert stuetzpunkte(knoten, tet).shape == (len(tet), ANZAHL_STUETZPUNKTE, 3)

    def test_sie_liegen_im_tetraeder(self):
        knoten, tet = _netz()
        punkte = stuetzpunkte(knoten, tet)
        unten = knoten[tet].min(axis=1)[:, None, :]
        oben = knoten[tet].max(axis=1)[:, None, :]
        assert np.all(punkte >= unten - 1e-12)
        assert np.all(punkte <= oben + 1e-12)

    def test_ihr_mittel_ist_der_schwerpunkt(self):
        """Die Vier-Punkte-Regel ist symmetrisch."""
        knoten, tet = _netz()
        assert np.allclose(
            stuetzpunkte(knoten, tet).mean(axis=1), knoten[tet].mean(axis=1), atol=1e-12
        )

    def test_falsche_form_wird_abgelehnt(self):
        knoten, _ = _netz()
        with pytest.raises(ValueError, match="Tetraeder"):
            stuetzpunkte(knoten, np.zeros((3, 5), dtype=int))


class TestVorwaerts:
    def test_konstante_dichte_bleibt_konstant(self):
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        assert np.allclose(a.vorwaerts(np.full(g.nel, 0.37)), 0.37)

    def test_form_ist_tetraeder_mal_stuetzpunkte(self):
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        assert a.vorwaerts(np.full(g.nel, 0.5)).shape == (len(tet), ANZAHL_STUETZPUNKTE)

    def test_material_liegt_dort_wo_die_dichte_es_sagt(self):
        """Linke Hälfte voll, rechte leer -> linke Tetraeder voll."""
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        kx = (np.arange(g.nel) % g.nelx) + 0.5
        dichte = np.where(kx < 2.0, 1.0, 0.0)
        werte = a.vorwaerts(dichte).mean(axis=1)
        mitte_x = knoten[tet].mean(axis=1)[:, 0]
        assert np.allclose(werte[mitte_x < 1.9], 1.0)
        assert np.allclose(werte[mitte_x > 2.1], 0.0)

    def test_eine_falsche_feldlaenge_wird_abgelehnt(self):
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        with pytest.raises(ValueError, match="Elemente"):
            a.vorwaerts(np.ones(7))


class TestDasNetzIstDieWahreGeometrie:
    def test_ein_leeres_voxel_schneidet_keine_haut_ab(self):
        """Der Stützpunkt im Körper liest vom nächsten gefüllten Voxel."""
        g = _gitter()
        knoten, tet = _netz()
        leer = np.zeros(g.nel, dtype=bool)
        leer[: g.nelx * g.nely] = True  # unterste Schicht gilt als leer
        a = Tetabbildung(g, leer, knoten, tet)
        dichte = np.where(leer, 0.0, 1.0)
        werte = a.vorwaerts(dichte)
        assert np.allclose(werte, 1.0), "Der Körper reicht bis z = 0; dort ist Material."

    def test_ohne_irgendein_gefuelltes_voxel_ist_es_ein_fehler(self):
        g = _gitter()
        knoten, tet = _netz()
        with pytest.raises(ValueError, match="leer"):
            Tetabbildung(g, np.ones(g.nel, dtype=bool), knoten, tet)

    def test_punkte_ausserhalb_des_gitters_lesen_den_rand(self):
        """Das Netz darf eine halbe Zelle über das Gitter hinausreichen."""
        g = Gitter(2, 2, 2, h_mm=1.0)
        knoten, tet = _netz(n=4, laenge=2.4)
        a = Tetabbildung(g, np.zeros(g.nel, dtype=bool), knoten, tet)
        assert np.allclose(a.vorwaerts(np.full(g.nel, 0.8)), 0.8)


class TestDieRueckrichtungIstDieAdjungierte:
    """<A x, y> = <x, A^T y> -- die Bedingung, unter der jeder Gradient stimmt."""

    def test_skalarproduktidentitaet(self):
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        rng = np.random.default_rng(0)
        x = rng.uniform(0.0, 1.0, g.nel)
        y = rng.uniform(-1.0, 1.0, (len(tet), ANZAHL_STUETZPUNKTE))
        assert np.sum(a.vorwaerts(x) * y) == pytest.approx(np.sum(x * a.rueckwaerts(y)))

    def test_mit_leeren_voxeln(self):
        g = _gitter()
        knoten, tet = _netz()
        leer = np.zeros(g.nel, dtype=bool)
        leer[::5] = True
        a = Tetabbildung(g, leer, knoten, tet)
        rng = np.random.default_rng(1)
        x = rng.uniform(0.0, 1.0, g.nel)
        y = rng.uniform(-1.0, 1.0, (len(tet), ANZAHL_STUETZPUNKTE))
        assert np.sum(a.vorwaerts(x) * y) == pytest.approx(np.sum(x * a.rueckwaerts(y)))

    def test_die_rueckrichtung_hat_die_voxelform(self):
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        assert a.rueckwaerts(np.ones((len(tet), ANZAHL_STUETZPUNKTE))).shape == (g.nel,)

    def test_eine_falsche_form_wird_abgelehnt(self):
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        with pytest.raises(ValueError, match="Stützpunkte"):
            a.rueckwaerts(np.ones(5))


class TestDerGradientDerKette:
    """Dichte -> SIMP an den Stützpunkten -> Mittel -> Zielgröße."""

    def test_differenzenquotient(self):
        g = _gitter(n=3)
        knoten, tet = _netz(n=3, laenge=3.0)
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        rng = np.random.default_rng(2)
        gewicht = rng.uniform(0.5, 1.5, len(tet))
        p = 3.0

        def ziel(x):
            s = a.vorwaerts(x) ** p
            return float(gewicht @ a.mittel(s))

        x = rng.uniform(0.2, 0.9, g.nel)
        s = a.vorwaerts(x)
        analytisch = a.rueckwaerts(p * s ** (p - 1.0) * a.mittel_rueckwaerts(gewicht))
        for i in rng.choice(g.nel, 6, replace=False):
            vor, zurueck = x.copy(), x.copy()
            vor[i] += 1e-6
            zurueck[i] -= 1e-6
            numerisch = (ziel(vor) - ziel(zurueck)) / 2e-6
            assert numerisch == pytest.approx(analytisch[i], rel=1e-5, abs=1e-9)

    def test_mittel_und_rueckrichtung_sind_adjungiert(self):
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        rng = np.random.default_rng(3)
        s = rng.uniform(0.0, 1.0, (len(tet), ANZAHL_STUETZPUNKTE))
        w = rng.uniform(-1.0, 1.0, len(tet))
        assert w @ a.mittel(s) == pytest.approx(np.sum(s * a.mittel_rueckwaerts(w)))


class TestVoigtStattMittelungVorDerPotenz:
    def test_ein_halb_gefuelltes_element_behaelt_steifigkeit(self):
        """Mit p = 3: Mittel von rho^p liegt über (Mittel von rho)^p."""
        s = np.array([[1.0, 1.0, 0.0, 0.0]])
        g = _gitter()
        knoten, tet = _netz()
        a = Tetabbildung(g, _keine_leeren(g), knoten, tet)
        voigt = a.mittel(s**3)[0]
        vorher = (s.mean(axis=1)[0]) ** 3
        assert voigt == pytest.approx(0.5)
        assert vorher == pytest.approx(0.125)
        assert voigt > vorher
