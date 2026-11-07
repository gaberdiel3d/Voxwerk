"""Optionale Löserwahl im unabhängigen Tetraeder-Nachweis."""

from __future__ import annotations

import builtins
from types import SimpleNamespace

import numpy as np
import pytest
import scipy.sparse.linalg as spl

from strukturoptimierer.material import steifigkeit
from strukturoptimierer.validation.tetraeder_fe import baue_basis, loese_tetraeder, quadernetz
from tests.hilfen import ISOTROP_TET


def _fall():
    knoten, tets = quadernetz((2.0, 2.0, 2.0), 2)
    basis = baue_basis(knoten, tets, 2)
    from strukturoptimierer.validation.tetraeder_fe import doflagen

    orte = doflagen(basis)
    gesperrt = np.flatnonzero(orte[:, 0] < 1e-9)
    kraft = np.zeros(basis.N)
    angriff = np.flatnonzero((orte[:, 0] > 2.0 - 1e-9) & (np.arange(basis.N) % 3 == 2))
    kraft[angriff] = -10.0 / len(angriff)
    return basis, gesperrt, kraft


def _falsches_pardiso(aufrufe: list):
    """Ersatz fuer pypardiso: loest mit SciPy und merkt sich, was ankam."""
    import scipy.sparse as sp

    class Loeser:
        def __init__(self, mtype=11):
            self.mtype = mtype

        def solve(self, a, b):
            aufrufe.append(
                {
                    "mtype": self.mtype,
                    "oberes_dreieck": sp.tril(a, k=-1).nnz == 0,
                    "format": a.format,
                }
            )
            voll = a + sp.triu(a, k=1).T
            return spl.spsolve(voll.tocsc(), b)

        def free_memory(self, everything=False):
            aufrufe.append({"freigegeben": everything})

    return SimpleNamespace(PyPardisoSolver=Loeser)


def _import_ohne_pardiso(monkeypatch):
    original = builtins.__import__

    def ersetzt(name, *args, **kwargs):
        if name == "pypardiso":
            raise ImportError("PARDISO fehlt im Test")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", ersetzt)


class TestLoeserwahl:
    def test_pardiso_und_superlu_liefern_dasselbe_ergebnis(self, monkeypatch):
        basis, gesperrt, kraft = _fall()
        c = steifigkeit(ISOTROP_TET)
        referenz = loese_tetraeder(basis, c, gesperrt, kraft, loeser="superlu")
        aufrufe: list = []
        monkeypatch.setitem(__import__("sys").modules, "pypardiso", _falsches_pardiso(aufrufe))
        aktuell = loese_tetraeder(basis, c, gesperrt, kraft, loeser="pardiso")
        assert aufrufe
        assert np.allclose(aktuell.verschiebung, referenz.verschiebung, rtol=1e-9)
        assert aktuell.nachgiebigkeit == pytest.approx(referenz.nachgiebigkeit, rel=1e-9)

    def test_automatisch_nutzt_pardiso_wenn_vorhanden(self, monkeypatch):
        basis, gesperrt, kraft = _fall()
        aufgerufen: list = []
        monkeypatch.setitem(__import__("sys").modules, "pypardiso", _falsches_pardiso(aufgerufen))
        loese_tetraeder(basis, steifigkeit(ISOTROP_TET), gesperrt, kraft)
        assert aufgerufen

    def test_automatisch_nimmt_ohne_paket_den_iterativen_loeser(self, monkeypatch):
        """Bis zum 07.11.2026 fiel `automatisch` ohne PARDISO auf SuperLU zurueck."""
        basis, gesperrt, kraft = _fall()
        c = steifigkeit(ISOTROP_TET)
        referenz = loese_tetraeder(basis, c, gesperrt, kraft, loeser="superlu")
        _import_ohne_pardiso(monkeypatch)
        aktuell = loese_tetraeder(basis, c, gesperrt, kraft)
        assert aktuell.loeser == "iterativ"
        assert aktuell.iterationen is not None and aktuell.iterationen > 0
        assert np.allclose(aktuell.verschiebung, referenz.verschiebung)

    def test_das_ergebnis_nennt_den_gewaehlten_loeser(self, monkeypatch):
        basis, gesperrt, kraft = _fall()
        c = steifigkeit(ISOTROP_TET)
        direkt = loese_tetraeder(basis, c, gesperrt, kraft, loeser="superlu")
        assert (direkt.loeser, direkt.iterationen, direkt.residuum) == ("superlu", None, None)
        monkeypatch.setitem(__import__("sys").modules, "pypardiso", _falsches_pardiso([]))
        mit_pardiso = loese_tetraeder(basis, c, gesperrt, kraft)
        assert (mit_pardiso.loeser, mit_pardiso.iterationen) == ("pardiso", None)

    def test_erzwungenes_pardiso_meldet_fehlendes_paket(self, monkeypatch):
        basis, gesperrt, kraft = _fall()
        _import_ohne_pardiso(monkeypatch)
        with pytest.raises(RuntimeError, match="nicht installiert"):
            loese_tetraeder(basis, steifigkeit(ISOTROP_TET), gesperrt, kraft, loeser="pardiso")

    def test_unbekannter_loeser_wird_abgelehnt(self):
        basis, gesperrt, kraft = _fall()
        with pytest.raises(ValueError, match="Unbekannter Löser"):
            loese_tetraeder(basis, steifigkeit(ISOTROP_TET), gesperrt, kraft, loeser="raten")


class TestPardisoAlsSymmetrischPositivDefinit:
    """Nachweis schneller (03.11.2026): mtype 2 (Cholesky) statt 11 (LU).

    `pypardiso.spsolve` rechnet immer mit mtype 11, also einer LU-Zerlegung
    einer unsymmetrischen Matrix, und haelt die Faktoren nach dem Aufruf fest.
    Gemessen am Bauteil aus `examples` (3-mm-Netz, 418.740 freie
    Freiheitsgrade): Faktorisierung 12,0 auf 6,2 s, Faktor 4,4 auf 2,3 GB,
    Ergebnis relativ 1e-12 gleich (so weit streut mtype 11 schon von Lauf zu
    Lauf: 4e-13 bis 5e-13).
    """

    def test_pardiso_bekommt_das_obere_dreieck_als_spd(self, monkeypatch):
        basis, gesperrt, kraft = _fall()
        aufrufe: list = []
        monkeypatch.setitem(__import__("sys").modules, "pypardiso", _falsches_pardiso(aufrufe))
        loese_tetraeder(basis, steifigkeit(ISOTROP_TET), gesperrt, kraft, loeser="pardiso")
        geloest = [a for a in aufrufe if "mtype" in a]
        assert len(geloest) == 1
        assert geloest[0] == {"mtype": 2, "oberes_dreieck": True, "format": "csr"}

    def test_der_speicher_wird_danach_freigegeben(self, monkeypatch):
        basis, gesperrt, kraft = _fall()
        aufrufe: list = []
        monkeypatch.setitem(__import__("sys").modules, "pypardiso", _falsches_pardiso(aufrufe))
        loese_tetraeder(basis, steifigkeit(ISOTROP_TET), gesperrt, kraft, loeser="pardiso")
        assert aufrufe[-1] == {"freigegeben": True}

    def test_echtes_pardiso_trifft_superlu(self):
        pytest.importorskip("pypardiso")
        basis, gesperrt, kraft = _fall()
        c = steifigkeit(ISOTROP_TET)
        referenz = loese_tetraeder(basis, c, gesperrt, kraft, loeser="superlu")
        aktuell = loese_tetraeder(basis, c, gesperrt, kraft, loeser="pardiso")
        bezug = np.max(np.abs(referenz.verschiebung))
        assert np.max(np.abs(aktuell.verschiebung - referenz.verschiebung)) <= 1e-10 * bezug
        assert aktuell.nachgiebigkeit == pytest.approx(referenz.nachgiebigkeit, rel=1e-10)


def _kragarm():
    """Ein schlanker Kragarm, damit das CG wirklich etwas zu tun hat."""
    knoten, tets = quadernetz((20.0, 4.0, 4.0), (10, 2, 2))
    basis = baue_basis(knoten, tets, 2, quadraturgrad=2)
    from strukturoptimierer.validation.tetraeder_fe import doflagen

    orte = doflagen(basis)
    gesperrt = np.flatnonzero(orte[:, 0] < 1e-9)
    kraft = np.zeros(basis.N)
    angriff = np.flatnonzero((orte[:, 0] > 20.0 - 1e-9) & (np.arange(basis.N) % 3 == 2))
    kraft[angriff] = -10.0 / len(angriff)
    return basis, gesperrt, kraft


class TestIterativerLoeser:
    """CG mit AMG fuer den Nachweis (07.11.2026), statt SuperLU ohne PARDISO."""

    def test_die_starrkoerpermoden_liegen_im_nullraum(self):
        """Ohne Lager: K B = 0 bis auf die Rundung -- also stimmt die Dof-Zuordnung."""
        from strukturoptimierer.validation.tetraeder_fe import (
            steifigkeitsmatrix,
            tet_starrkoerpermoden,
        )

        basis, _, _ = _kragarm()
        k = steifigkeitsmatrix(basis, steifigkeit(ISOTROP_TET))
        moden = tet_starrkoerpermoden(basis)
        assert moden.shape == (basis.N, 6)
        bezug = abs(k).max() * np.abs(moden).max(axis=0)
        assert np.all(np.abs(k @ moden).max(axis=0) <= 1e-10 * bezug)
        # Gegenprobe: in Blockordnung (erst alle x, dann y, dann z) sind sie es nicht.
        falsch = moden.reshape(-1, 3, 6).transpose(1, 0, 2).reshape(basis.N, 6)
        assert np.all(np.abs(k @ falsch).max(axis=0) > 1e-3 * bezug)

    def test_iterativ_trifft_superlu(self):
        basis, gesperrt, kraft = _kragarm()
        c = steifigkeit(ISOTROP_TET)
        referenz = loese_tetraeder(basis, c, gesperrt, kraft, loeser="superlu")
        aktuell = loese_tetraeder(basis, c, gesperrt, kraft, loeser="iterativ")
        bezug = np.max(np.abs(referenz.verschiebung))
        assert np.max(np.abs(aktuell.verschiebung - referenz.verschiebung)) <= 1e-8 * bezug
        assert aktuell.nachgiebigkeit == pytest.approx(referenz.nachgiebigkeit, rel=1e-9)
        assert np.all(aktuell.verschiebung[gesperrt] == 0.0)

    def test_iterationen_und_residuum_stehen_im_ergebnis(self):
        from strukturoptimierer.fem.loeser import RESIDUUM_FAKTOR
        from strukturoptimierer.validation.tetraeder_fe import ITERATIV_TOLERANZ

        basis, gesperrt, kraft = _kragarm()
        ergebnis = loese_tetraeder(basis, steifigkeit(ISOTROP_TET), gesperrt, kraft, "iterativ")
        assert ergebnis.loeser == "iterativ"
        assert 0 < ergebnis.iterationen
        assert 0.0 <= ergebnis.residuum <= RESIDUUM_FAKTOR * ITERATIV_TOLERANZ

    def test_keine_konvergenz_ist_ein_fehler_ohne_rueckfall(self, monkeypatch):
        """Kein stilles Ausweichen auf SuperLU -- genau dort sprengte es den Speicher."""
        import skfem

        import strukturoptimierer.validation.tetraeder_fe as tf

        basis, gesperrt, kraft = _kragarm()
        monkeypatch.setattr(tf, "ITERATIV_MAXIT", 1)

        def kein_superlu(*_args, **_kwargs):
            raise AssertionError("SuperLU darf hier nicht gerufen werden")

        monkeypatch.setattr(skfem, "solve", kein_superlu)
        with pytest.raises(RuntimeError, match="nicht konvergiert.*nicht auf SuperLU"):
            loese_tetraeder(basis, steifigkeit(ISOTROP_TET), gesperrt, kraft, loeser="iterativ")

    def test_meldung_nennt_die_zusammenhangskomponenten(self, monkeypatch):
        """Ein Nachweis, der nicht konvergiert, soll sich untersuchen lassen."""
        import strukturoptimierer.validation.tetraeder_fe as tf

        basis, gesperrt, kraft = _kragarm()
        monkeypatch.setattr(tf, "ITERATIV_MAXIT", 1)
        with pytest.raises(RuntimeError, match=r"Zusammenhangskomponenten.*ohne Lager"):
            loese_tetraeder(basis, steifigkeit(ISOTROP_TET), gesperrt, kraft, loeser="iterativ")


class TestInselnOhneLager:
    def test_zwei_bloecke_einer_ohne_lager(self):
        import scipy.sparse as sp

        from strukturoptimierer.validation.tetraeder_fe import komponenten_ohne_lager

        block = sp.csr_matrix(np.array([[2.0, -1.0], [-1.0, 2.0]]))
        k = sp.block_diag([block, block, sp.csr_matrix([[1.0]])]).tocsr()
        # Lager im ersten Block; zweiter Block (2 Dofs) und ein Einzelner (1 Dof) schweben.
        anzahl, ohne, kleinste, groesste = komponenten_ohne_lager(k, np.array([0]))
        assert anzahl == 3
        assert ohne == 2
        assert (kleinste, groesste) == (1, 2)

    def test_alles_verbunden_und_gelagert(self):
        import scipy.sparse as sp

        from strukturoptimierer.validation.tetraeder_fe import komponenten_ohne_lager

        k = sp.csr_matrix(np.array([[2.0, -1.0], [-1.0, 2.0]]))
        assert komponenten_ohne_lager(k, np.array([1])) == (1, 0, 0, 0)


class TestNachweisSchnittstelle:
    def test_nachweis_bietet_dieselbe_loeserwahl(self):
        import inspect

        from strukturoptimierer.validation.am_netz import nachweis_am_netz

        assert inspect.signature(nachweis_am_netz).parameters["loeser"].default == "automatisch"
        assert "loeser=loeser" in inspect.getsource(nachweis_am_netz)
