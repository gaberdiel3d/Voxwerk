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
        aufrufe = []

        def loese(a, b):
            aufrufe.append(a.shape)
            return spl.spsolve(a, b)

        monkeypatch.setitem(__import__("sys").modules, "pypardiso", SimpleNamespace(spsolve=loese))
        aktuell = loese_tetraeder(basis, c, gesperrt, kraft, loeser="pardiso")
        assert aufrufe
        assert np.allclose(aktuell.verschiebung, referenz.verschiebung, rtol=1e-9)
        assert aktuell.nachgiebigkeit == pytest.approx(referenz.nachgiebigkeit, rel=1e-9)

    def test_automatisch_nutzt_pardiso_wenn_vorhanden(self, monkeypatch):
        basis, gesperrt, kraft = _fall()
        aufgerufen = []
        monkeypatch.setitem(
            __import__("sys").modules,
            "pypardiso",
            SimpleNamespace(spsolve=lambda a, b: aufgerufen.append(True) or spl.spsolve(a, b)),
        )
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


class TestNachweisSchnittstelle:
    def test_nachweis_bietet_dieselbe_loeserwahl(self):
        import inspect

        from strukturoptimierer.validation.am_netz import nachweis_am_netz

        assert inspect.signature(nachweis_am_netz).parameters["loeser"].default == "automatisch"
        assert "loeser=loeser" in inspect.getsource(nachweis_am_netz)
