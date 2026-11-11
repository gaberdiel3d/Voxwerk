"""Zusammenhangsprüfung vor dem Lösen: Material, das nicht am Lager hängt, trägt nichts.

Anlass (Profilmessung 11.11.2026, `docs/arbeitsstand.md`): Ein abgebrochener Lauf ließ ein Bauteil
aus zwei losen Teilen zurück. Das Gleichungssystem war singulär, der AMG-Löser scheiterte nach 2000
Iterationen, und der Rückfall auf ein direktes Verfahren kostete 547 s. Lose Teile ohne Last tragen
nichts; sie werden vor dem Lösen aus der Rechnung genommen. Last an einem losen Teil lässt sich
nicht lösen und wird gemeldet.

Zusammenhang gilt wie in der FE-Rechnung: Elemente, die einen Knoten teilen (auch nur eine Kante
oder Ecke), sind gekoppelt.
"""

from __future__ import annotations

import numpy as np
import pytest

from strukturoptimierer.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from strukturoptimierer.material import OrthotropeKennwerte, Werkstoffprofil
from strukturoptimierer.material.profil import Festigkeiten
from strukturoptimierer.strength.zusammenhang import (
    kraefte_auf_losem_material,
    tragende_elemente,
)

NX, NY, NZ = 14, 7, 5


def _gitter() -> Gitter:
    return Gitter(NX, NY, NZ, h_mm=1.0)


def _feld(gitter: Gitter, auswahl) -> np.ndarray:
    """Eine Elementmaske aus einer Funktion (ix, iy, iz) -> bool."""
    iz, iy, ix = np.meshgrid(np.arange(NZ), np.arange(NY), np.arange(NX), indexing="ij")
    return np.asarray(auswahl(ix, iy, iz), dtype=bool).ravel()


def _lager(gitter: Gitter) -> np.ndarray:
    knoten = gitter.knotenkoordinaten()
    return gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9))


class TestDieTragendenElemente:
    def test_ein_zusammenhaengender_block_am_lager_traegt_ganz(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        assert np.array_equal(tragende_elemente(g, block, _lager(g)), block)

    def test_ein_lose_blase_traegt_nicht(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        blase = _feld(
            g, lambda x, y, z: (8 <= x) & (x <= 9) & (y >= 2) & (y <= 3) & (z >= 1) & (z <= 2)
        )
        tragend = tragende_elemente(g, block | blase, _lager(g))
        assert np.array_equal(tragend, block)
        assert not np.any(tragend & blase)

    def test_eine_verbindung_nur_ueber_eine_ecke_zaehlt(self):
        """Elemente, die sich nur an einer Ecke berühren, teilen einen Knoten und sind gekoppelt."""
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 5) & (y <= 3) & (z <= 2))
        ecke = _feld(g, lambda x, y, z: (x == 6) & (y == 4) & (z == 3))
        tragend = tragende_elemente(g, block | ecke, _lager(g))
        assert np.all(tragend[ecke])

    def test_nur_eine_ecke_ohne_gemeinsamen_knoten_zaehlt_nicht(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 5) & (y <= 3) & (z <= 2))
        entfernt = _feld(g, lambda x, y, z: (x == 7) & (y == 5) & (z == 4))
        tragend = tragende_elemente(g, block | entfernt, _lager(g))
        assert not np.any(tragend & entfernt)

    def test_ohne_material_am_lager_traegt_nichts(self):
        g = _gitter()
        rechts = _feld(g, lambda x, y, z: x >= 8)
        assert not np.any(tragende_elemente(g, rechts, _lager(g)))

    def test_leeres_material_gibt_eine_leere_maske(self):
        g = _gitter()
        assert not np.any(tragende_elemente(g, np.zeros(g.nel, dtype=bool), _lager(g)))

    def test_die_form_stimmt(self):
        g = _gitter()
        with pytest.raises(ValueError, match="Elemente"):
            tragende_elemente(g, np.ones(g.nel - 1, dtype=bool), _lager(g))


class TestKraefteAufLosemMaterial:
    def _kraft_an(self, g: Gitter, ort_x: float) -> np.ndarray:
        knoten = g.knotenkoordinaten()
        an = np.flatnonzero(
            np.isclose(knoten[:, 0], ort_x) & (knoten[:, 1] < 1.5) & (knoten[:, 2] < 1.5)
        )
        kraft = np.zeros(g.ndof)
        kraft[an * 3 + 2] = -1.0
        return kraft

    def test_last_am_tragenden_material_ist_in_ordnung(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        tragend = tragende_elemente(g, block, _lager(g))
        assert not kraefte_auf_losem_material(g, tragend, block, self._kraft_an(g, 6.0))

    def test_last_an_einer_losen_blase_wird_erkannt(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        blase = _feld(g, lambda x, y, z: (8 <= x) & (x <= 9) & (y <= 1) & (z <= 1))
        tragend = tragende_elemente(g, block | blase, _lager(g))
        assert kraefte_auf_losem_material(g, tragend, block | blase, self._kraft_an(g, 8.0))

    def test_last_im_leeren_gehoert_nicht_hierher(self):
        """Knoten ohne Material haben kein loses Material; die Last wirkt wie bisher im Leeren."""
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        tragend = tragende_elemente(g, block, _lager(g))
        assert not kraefte_auf_losem_material(g, tragend, block, self._kraft_an(g, 10.0))

    def test_ein_kraftvektor_falscher_laenge_wird_gemeldet(self):
        g = _gitter()
        with pytest.raises(ValueError, match="Freiheitsgrade"):
            kraefte_auf_losem_material(
                g, np.ones(g.nel, dtype=bool), np.ones(g.nel, dtype=bool), np.zeros(5)
            )


def _aufgabe(dichte_traegt: np.ndarray, last_x: float) -> Aufgabe:
    g = _gitter()
    knoten = g.knotenkoordinaten()
    kraft = np.zeros(g.ndof)
    an = np.flatnonzero(
        np.isclose(knoten[:, 0], last_x) & (knoten[:, 1] < 1.5) & (knoten[:, 2] < 1.5)
    )
    kraft[an * 3 + 2] = -10.0 / an.size
    leer = ~dichte_traegt
    return Aufgabe(
        gitter=g,
        material=Werkstoffprofil(
            name="PLA",
            steifigkeit=OrthotropeKennwerte(
                E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
            ),
            festigkeit=Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0),
            dichte_t_mm3=1.24e-9,
        ),
        zonen=Zonen(aktiv=~leer, fest=np.zeros(g.nel, dtype=bool), leer=leer),
        gesperrte_dofs=_lager(g),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=3.0,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


class TestInDerFestigkeitspruefung:
    def test_last_an_einem_losen_teil_wird_gemeldet(self):
        from strukturoptimierer.strength.pruefung import pruefe_festigkeit

        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        blase = _feld(g, lambda x, y, z: (8 <= x) & (x <= 9) & (y <= 1) & (z <= 1))
        aufgabe = _aufgabe(block | blase, last_x=8.0)
        with pytest.raises(RuntimeError, match="lose"):
            pruefe_festigkeit(aufgabe, (block | blase).astype(float))

    def test_eine_unbelastete_blase_aendert_das_ergebnis_nicht(self):
        from strukturoptimierer.strength.pruefung import pruefe_festigkeit

        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        blase = _feld(g, lambda x, y, z: (8 <= x) & (x <= 9) & (y >= 3) & (y <= 4) & (z >= 2))
        ohne = pruefe_festigkeit(_aufgabe(block, last_x=5.0), np.ones(g.nel) * block)
        mit = pruefe_festigkeit(
            _aufgabe(block | blase, last_x=5.0), np.ones(g.nel) * (block | blase)
        )
        assert mit.auslastung() == pytest.approx(ohne.auslastung(), rel=1e-9)
