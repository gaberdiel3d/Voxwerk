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

    def test_automatisch_faellt_ohne_paket_auf_superlu_zurueck(self, monkeypatch):
        basis, gesperrt, kraft = _fall()
        c = steifigkeit(ISOTROP_TET)
        referenz = loese_tetraeder(basis, c, gesperrt, kraft, loeser="superlu")
        _import_ohne_pardiso(monkeypatch)
        aktuell = loese_tetraeder(basis, c, gesperrt, kraft)
        assert np.allclose(aktuell.verschiebung, referenz.verschiebung)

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


class TestNachweisSchnittstelle:
    def test_nachweis_bietet_dieselbe_loeserwahl(self):
        import inspect

        from strukturoptimierer.validation.am_netz import nachweis_am_netz

        assert inspect.signature(nachweis_am_netz).parameters["loeser"].default == "automatisch"
        assert "loeser=loeser" in inspect.getsource(nachweis_am_netz)
