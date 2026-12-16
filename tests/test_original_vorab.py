# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Netz des Originals entsteht ab dem Start im Hintergrund (Tempo, 16.12.2026).

Das Original (voller Bauraum) hängt nicht vom Ergebnis ab. Gemessen am U-Halter: fTetWild 299 s
für 1,42 Mio. Tetraeder, bisher erst nach dem Nachweis und in der Reihe. Jetzt vernetzt ein
eigener Prozess ab dem Start; der Nachweis des Originals holt das Netz nur noch ab. Die
Netzrechnung selbst ist durch einen Ersatz ersetzt, das Vernetzen ist echt.
"""

from __future__ import annotations

import shutil
from concurrent.futures import Future
from pathlib import Path

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402

from voxwerk import projekt as modul  # noqa: E402
from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402
from voxwerk.validation.am_netz import Netznachweis  # noqa: E402
from voxwerk.validation.ftetwild import ftetwild_benutzbar  # noqa: E402

pytestmark = pytest.mark.skipif(ftetwild_benutzbar() is not None, reason="ohne fTetWild")


@pytest.fixture
def konfig(tmp_path: Path) -> Path:
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(tmp_path / "bauteil.stl")
    (tmp_path / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "materials").mkdir()
    shutil.copy(mitgelieferte_profile() / "pla_basic.yaml", tmp_path / "materials")
    return tmp_path / "lauf.yaml"


def _ersatz(aufrufe: list):
    def ersatz(*args, spannungsfeld=None, **kwargs):
        vorab = kwargs.get("netz_vorab")
        aufrufe.append(vorab)
        if isinstance(vorab, Future):
            vorab.result()  # wie der echte Nachweis: das Netz abholen
        if spannungsfeld is not None:
            spannungsfeld.update(
                knoten=np.eye(4, 3), tetraeder=np.array([[0, 1, 2, 3]]), werte=np.ones(1)
            )
        return Netznachweis(
            nachgiebigkeit_netz=1.0,
            auslastung_netz=0.1,
            tetraeder=1,
            freiheitsgrade=12,
            elementgroesse_mm=2.0,
            sekunden=0.1,
        )

    return ersatz


def test_das_original_bekommt_ein_vorab_netz(konfig, monkeypatch):
    aufrufe: list = []
    monkeypatch.setattr(modul, "nachweis_am_netz", _ersatz(aufrufe))
    modul.rechne_projekt(konfig, konfig.parent / "aus", iterationen=3, melde=lambda _z: None)
    assert len(aufrufe) == 2  # Nachweis, dann Original
    original = aufrufe[1]
    assert isinstance(original, Future) and original is not aufrufe[0]
    knoten, tetraeder, _ = original.result()
    assert len(tetraeder) > 0 and knoten.shape[1] == 3


def test_liegt_das_original_im_speicher_wird_nicht_vorab_vernetzt(konfig, monkeypatch):
    aufrufe: list = []
    monkeypatch.setattr(modul, "nachweis_am_netz", _ersatz(aufrufe))
    modul.rechne_projekt(konfig, konfig.parent / "a", iterationen=3, melde=lambda _z: None)
    gestartet: list = []
    echt = modul._starte_original_netz

    def zaehlen(*a, **k):
        vorab = echt(*a, **k)
        gestartet.append(vorab)
        return vorab

    monkeypatch.setattr(modul, "_starte_original_netz", zaehlen)
    aufrufe.clear()
    modul.rechne_projekt(konfig, konfig.parent / "b", iterationen=3, melde=lambda _z: None)
    assert gestartet == [None]
    assert len(aufrufe) == 1  # das Original kam aus dem Zwischenspeicher


def test_ohne_original_wird_nicht_vorab_vernetzt(konfig, monkeypatch):
    aufrufe: list = []
    monkeypatch.setattr(modul, "nachweis_am_netz", _ersatz(aufrufe))
    gestartet: list = []
    monkeypatch.setattr(modul, "_starte_original_netz", lambda *a, **k: gestartet.append(1))
    modul.rechne_projekt(
        konfig, konfig.parent / "aus", iterationen=3, kein_original=True, melde=lambda _z: None
    )
    assert gestartet == [] and len(aufrufe) == 1


def test_der_hintergrund_wird_auch_bei_einem_fehler_beendet(konfig, monkeypatch):
    """Scheitert der Lauf nach dem Start, endet der Prozess des Vorab-Netzes trotzdem."""
    beendet: list = []
    echt = modul._starte_original_netz

    def merken(konfiguration, aufbau, aufraeumen):
        aufraeumen.callback(beendet.append, True)
        return echt(konfiguration, aufbau, aufraeumen)

    def scheitern(*a, **k):
        raise RuntimeError("Probe: Optimierung gescheitert")

    monkeypatch.setattr(modul, "_starte_original_netz", merken)
    monkeypatch.setattr(modul, "fuehre_lauf_aus", scheitern)
    with pytest.raises(RuntimeError, match="Probe"):
        modul.rechne_projekt(konfig, konfig.parent / "aus", iterationen=3, melde=lambda _z: None)
    assert beendet == [True]
