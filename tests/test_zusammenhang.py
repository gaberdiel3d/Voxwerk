# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

from dataclasses import replace

import numpy as np
import pytest
from scipy import sparse

from voxwerk.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from voxwerk.material import OrthotropeKennwerte, Werkstoffprofil
from voxwerk.material.profil import Festigkeiten
from voxwerk.strength.pruefung import pruefe_festigkeit
from voxwerk.strength.spannungsbild import spannungsbild
from voxwerk.strength.zusammenhang import (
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
        """Elemente, die sich nur an einer Ecke berühren, teilen einen Knoten und sind gekoppelt --
        für ein Teil ab `KRUEMEL_VOXEL` Elementen (hier 2 x 2 x 1)."""
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 5) & (y <= 3) & (z <= 2))
        ecke = _feld(g, lambda x, y, z: (x >= 6) & (x <= 7) & (y >= 4) & (y <= 5) & (z == 3))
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


class TestGelenkkruemelEntfallen:
    """Krümel unter `KRUEMEL_VOXEL` Elementen, die nur über Kante oder Ecke am Bauteil hängen.

    Gemessen am Fontblock (26.11.2026, 0,65 mm): 76 solcher Inseln im binarisierten Feld, 64 davon
    ein einziges Element. Jede ist ein Gelenk, gehalten nur von `e_min`; der AMG-Löser blieb bei
    2e-7 stehen, Festigkeitsprüfung und Spannungsbild fielen aus. Ohne die 83 Elemente lief die
    Prüfung durch (Auslastung 0,183, Nachweis am Netz 0,195). Das Netz entfernt dieselben Krümel
    als Splitter (`postprocess.netz.KRUEMEL_VOXEL`); geprüft wird damit das Teil, das gedruckt wird.
    """

    def test_ein_einzelnes_element_an_einer_ecke_entfaellt(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 5) & (y <= 3) & (z <= 2))
        ecke = _feld(g, lambda x, y, z: (x == 6) & (y == 4) & (z == 3))
        tragend = tragende_elemente(g, block | ecke, _lager(g))
        assert np.array_equal(tragend, block)

    def test_ein_kruemel_an_einer_kante_entfaellt(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 5) & (y <= 3) & (z <= 2))
        kante = _feld(g, lambda x, y, z: (x == 6) & (y == 4) & (z <= 1))
        tragend = tragende_elemente(g, block | kante, _lager(g))
        assert np.array_equal(tragend, block)

    def test_ein_kruemel_ueber_eine_flaeche_bleibt(self):
        """Über eine Fläche gehört das Element zum Bauteil; es ist kein Krümel."""
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 5) & (y <= 3) & (z <= 2))
        nase = _feld(g, lambda x, y, z: (x == 6) & (y == 3) & (z == 2))
        tragend = tragende_elemente(g, block | nase, _lager(g))
        assert np.array_equal(tragend, block | nase)

    def test_ein_geschuetzter_kruemel_bleibt(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 5) & (y <= 3) & (z <= 2))
        ecke = _feld(g, lambda x, y, z: (x == 6) & (y == 4) & (z == 3))
        tragend = tragende_elemente(g, block | ecke, _lager(g), geschuetzt=ecke)
        assert np.all(tragend[ecke])

    def test_ein_belasteter_kruemel_bleibt(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 5) & (y <= 3) & (z <= 2))
        ecke = _feld(g, lambda x, y, z: (x == 6) & (y == 4) & (z == 3))
        knoten = g.knotenkoordinaten()
        oben = np.flatnonzero(np.isclose(knoten[:, 0], 7.0) & np.isclose(knoten[:, 2], 4.0))
        tragend = tragende_elemente(g, block | ecke, _lager(g), belastete_knoten=oben)
        assert np.all(tragend[ecke])

    def test_ein_teil_hinter_einem_kruemel_haengt_danach_lose(self):
        """Hängt ein Teil nur über einen Krümel am Bauteil, ist es ohne ihn lose."""
        g = _gitter()
        block = _feld(g, lambda x, y, z: (x <= 3) & (y <= 2) & (z <= 1))
        kruemel = _feld(g, lambda x, y, z: (x == 4) & (y == 3) & (z == 2))
        dahinter = _feld(g, lambda x, y, z: (x >= 5) & (x <= 7) & (y >= 4) & (y <= 5) & (z >= 3))
        tragend = tragende_elemente(g, block | kruemel | dahinter, _lager(g))
        assert np.array_equal(tragend, block)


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

    def test_materialfreier_knoten_gehoert_zu_keinem_losen_teil(self):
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
    @pytest.mark.parametrize(
        ("pruefe", "fehler"), [(pruefe_festigkeit, RuntimeError), (spannungsbild, ValueError)]
    )
    def test_kraeftepaar_ohne_material_im_zweiten_lastfall(self, pruefe, fehler):
        g = _gitter()
        aufgabe = _aufgabe(np.ones(g.nel, dtype=bool), last_x=5.0)
        # Zwei entgegengesetzte Kräfte ergeben ein Moment. Ihre Summe ist null.
        last = aufgabe.lastfaelle[0].kraft_N.copy()
        last[3 * g.knotennummer(12, 1, 1) + 2] = 1.0
        last[3 * g.knotennummer(13, 1, 1) + 2] = -1.0
        aufgabe = replace(aufgabe, lastfaelle=(*aufgabe.lastfaelle, Lastfall(2, last)))
        # Genau an der Schwelle verbleibt dort nur die numerische Reststeifigkeit.
        dichte = np.where(_feld(g, lambda x, y, z: x <= 5), 1.0, 0.6)
        with pytest.raises(fehler, match="Lastfall 2.*2 von 6 Lastknoten.*Material"):
            pruefe(aufgabe, dichte, schwelle=0.6)

    def test_volumenlast_eines_entfernten_elements_entfaellt(self):
        g = _gitter()
        aufgabe = _aufgabe(np.ones(g.nel, dtype=bool), last_x=5.0)
        dichte = _feld(g, lambda x, y, z: x <= 5).astype(float)
        erwartet = pruefe_festigkeit(aufgabe, dichte).nachgiebigkeit
        last = aufgabe.lastfaelle[0].kraft_N
        # Volumenlast nur im letzten Element. Seine acht Knoten tragen sie nur im Volldesign.
        dofs = 3 * g.elementknoten()[-1] + 2
        v = sparse.csr_matrix((np.ones(8), (dofs, np.full(8, g.nel - 1))), shape=(g.ndof, g.nel))
        gemischt = Lastfall(1, last + v @ np.ones(g.nel), einleitung_N=last, volumenlast=v)
        befund = pruefe_festigkeit(replace(aufgabe, lastfaelle=(gemischt,)), dichte)
        assert befund.nachgiebigkeit == pytest.approx(erwartet)

    def test_statische_last_ohne_volumenlastmatrix_wirkt_in_voller_hoehe(self):
        g = _gitter()
        aufgabe = _aufgabe(np.ones(g.nel, dtype=bool), last_x=5.0)
        einleitung = aufgabe.lastfaelle[0].kraft_N
        last = einleitung.copy()
        last[3 * g.knotennummer(12, 1, 1)] = 1.0
        statisch = Lastfall(1, last, einleitung_N=einleitung)
        dichte = _feld(g, lambda x, y, z: x <= 5).astype(float)
        with pytest.raises(RuntimeError, match="1 von 5 Lastknoten"):
            pruefe_festigkeit(replace(aufgabe, lastfaelle=(statisch,)), dichte)

    def test_last_an_einem_losen_teil_wird_gemeldet(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        blase = _feld(g, lambda x, y, z: (8 <= x) & (x <= 9) & (y <= 1) & (z <= 1))
        aufgabe = _aufgabe(block | blase, last_x=8.0)
        with pytest.raises(RuntimeError, match="lose"):
            pruefe_festigkeit(aufgabe, (block | blase).astype(float))

    def test_eine_unbelastete_blase_aendert_das_ergebnis_nicht(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        blase = _feld(g, lambda x, y, z: (8 <= x) & (x <= 9) & (y >= 3) & (y <= 4) & (z >= 2))
        ohne = pruefe_festigkeit(_aufgabe(block, last_x=5.0), np.ones(g.nel) * block)
        mit = pruefe_festigkeit(
            _aufgabe(block | blase, last_x=5.0), np.ones(g.nel) * (block | blase)
        )
        assert mit.auslastung() == pytest.approx(ohne.auslastung(), rel=1e-9)


class TestDasLagerHaeltAlleStarrkoerperbewegungen:
    """Ein Teil, das nur an einer Feder in einer Richtung hängt, ist kein tragendes Teil.

    Anlass (15.11.2026): `x_achse_lastarten` hat links ein festes Lager und rechts eine Feder nur in
    z (`steifigkeit_N_mm: [0, 0, 5000]`). Nach 10 Iterationen hing die Wand um die rechte Bohrung
    (630 Elemente) vom Rest getrennt allein an dieser Feder. Das ist ein Mechanismus: drei Moden
    mit Eigenwert 1e-6 gegen 1e-2 beim nächsten, der Mehrgitterlöser fiel auf AMG zurück, und der
    rechnete 337 s bis zum Scheitern. Berührung eines Lagerknotens genügt nicht; das Lager muss alle
    sechs Starrkörperbewegungen des Teils sperren.
    """

    def _block_c(self, g: Gitter) -> np.ndarray:
        return _feld(
            g, lambda x, y, z: (9 <= x) & (x <= 10) & (y >= 2) & (y <= 3) & (z >= 1) & (z <= 2)
        )

    def _knoten(self, g: Gitter, maske: np.ndarray) -> np.ndarray:
        return np.unique(g.elementknoten()[maske].ravel())

    def test_ein_teil_nur_an_einer_z_feder_traegt_nicht(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        c = self._block_c(g)
        federn = 3 * self._knoten(g, c) + 2  # nur z
        stuetz = np.union1d(_lager(g), federn)
        tragend = tragende_elemente(g, block | c, stuetz)
        assert np.array_equal(tragend, block)

    def test_ein_teil_an_federn_in_allen_richtungen_traegt(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        c = self._block_c(g)
        kn = self._knoten(g, c)
        federn = (3 * kn[:, None] + np.arange(3)).ravel()
        tragend = tragende_elemente(g, block | c, np.union1d(_lager(g), federn))
        assert np.array_equal(tragend, block | c)

    def test_ein_teil_an_einem_einzigen_gesperrten_knoten_ist_ein_gelenk(self):
        g = _gitter()
        c = self._block_c(g)
        kn = self._knoten(g, c)[0]
        stuetz = 3 * kn + np.arange(3)
        assert not np.any(tragende_elemente(g, c, stuetz))

    def test_ein_teil_an_einer_gesperrten_linie_ist_ein_scharnier(self):
        """Alle drei Richtungen an Knoten auf einer Geraden: Drehung um die Gerade bleibt frei."""
        g = _gitter()
        c = self._block_c(g)
        koord = g.knotenkoordinaten()
        kn = self._knoten(g, c)
        linie = kn[(np.isclose(koord[kn, 1], 2.0)) & (np.isclose(koord[kn, 2], 1.0))]
        assert linie.size >= 2
        stuetz = (3 * linie[:, None] + np.arange(3)).ravel()
        assert not np.any(tragende_elemente(g, c, stuetz))

    def test_drei_nicht_auf_einer_geraden_liegende_knoten_reichen(self):
        g = _gitter()
        c = self._block_c(g)
        koord = g.knotenkoordinaten()
        kn = self._knoten(g, c)
        a = kn[
            np.isclose(koord[kn, 0], 9.0)
            & np.isclose(koord[kn, 1], 2.0)
            & np.isclose(koord[kn, 2], 1.0)
        ][0]
        b = kn[
            np.isclose(koord[kn, 0], 11.0)
            & np.isclose(koord[kn, 1], 2.0)
            & np.isclose(koord[kn, 2], 1.0)
        ][0]
        d = kn[
            np.isclose(koord[kn, 0], 9.0)
            & np.isclose(koord[kn, 1], 4.0)
            & np.isclose(koord[kn, 2], 1.0)
        ][0]
        stuetz = (3 * np.array([a, b, d])[:, None] + np.arange(3)).ravel()
        assert np.array_equal(tragende_elemente(g, c, stuetz), c)

    def test_der_volle_lagerrand_traegt_wie_vorher(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        assert np.array_equal(tragende_elemente(g, block, _lager(g)), block)

    def test_ein_labiles_teil_mit_angreifender_last_bleibt_wie_bisher_in_der_rechnung(self):
        """Ein Zugstab nur in z gelagert und nur in z belastet ist singulär, aber lösbar."""
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        c = self._block_c(g)
        federn = 3 * self._knoten(g, c) + 2
        stuetz = np.union1d(_lager(g), federn)
        belastet = self._knoten(g, c)[:1]
        tragend = tragende_elemente(g, block | c, stuetz, belastete_knoten=belastet)
        assert np.array_equal(tragend, block | c)

    def test_ein_labiles_teil_ohne_last_entfaellt_auch_mit_anderen_lasten(self):
        g = _gitter()
        block = _feld(g, lambda x, y, z: x <= 5)
        c = self._block_c(g)
        federn = 3 * self._knoten(g, c) + 2
        stuetz = np.union1d(_lager(g), federn)
        belastet = self._knoten(g, block)[:1]  # Last nur am festen Block
        tragend = tragende_elemente(g, block | c, stuetz, belastete_knoten=belastet)
        assert np.array_equal(tragend, block)
