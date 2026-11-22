# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Spannung am Original direkt rechnen, unabhängig von einem Lauf (Nutzer, 16.11.2026).

Das Original (voll gefüllter Bauraum) hängt nicht vom Ergebnis der Optimierung ab. Der Knopf im
Fenster rechnet es deshalb vor oder nach dem Lauf; hier geht es um den Ablauf dahinter
(`projekt.rechne_original_spannung`): rechnen, ablegen, beim zweiten Mal aus dem Zwischenspeicher
nehmen, Fehler in Worten melden. Die Netzrechnung selbst ist durch einen Ersatz ersetzt (die echte
deckt `test_nachweis_am_netz.py`).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from test_projekt import KONFIGURATION  # noqa: E402

from voxwerk import projekt as modul  # noqa: E402
from voxwerk.config.lesen import lies_konfiguration, mitgelieferte_profile  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.validation import netzspeicher  # noqa: E402
from voxwerk.validation.am_netz import Netznachweis  # noqa: E402


@pytest.fixture
def konfig(tmp_path: Path) -> Path:
    ordner = tmp_path / "alt"
    ordner.mkdir()
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (ordner / "materials").mkdir()
    shutil.copy(mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml")
    return ordner / "lauf.yaml"


def _ersatz(*, gelaufen: bool = True, wirf: Exception | None = None):
    knoten = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1]], dtype=np.float64)
    tetraeder = np.array([[0, 1, 2, 3], [1, 2, 3, 4]], dtype=np.int64)
    aufrufe: list[int] = []

    def ersatz(*args, spannungsfeld=None, **kwargs):
        aufrufe.append(1)
        if wirf is not None:
            raise wirf
        if not gelaufen:
            return Netznachweis(grund="fTetWild ist nicht benutzbar (Probe)")
        spannungsfeld.update(knoten=knoten, tetraeder=tetraeder, werte=np.array([1.0, 2.0]))
        return Netznachweis(
            nachgiebigkeit_netz=1.0,
            auslastung_netz=0.1,
            tetraeder=2,
            freiheitsgrade=15,
            elementgroesse_mm=2.0,
            sekunden=0.1,
        )

    return ersatz, aufrufe


def test_rechnet_das_original_und_legt_es_im_zwischenspeicher_ab(konfig, monkeypatch) -> None:
    ersatz, aufrufe = _ersatz()
    monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
    feld = modul.rechne_original_spannung(konfig, melde=lambda _z: None)
    assert len(aufrufe) == 1
    assert feld["tetraeder"].shape == (2, 4) and feld["werte"].tolist() == [1.0, 2.0]
    k = lies_konfiguration(konfig)
    aufbau = baue_aufgabe(k)
    schluessel = modul.original_schluessel(k, aufbau)
    assert schluessel is not None and len(schluessel) == 64
    assert netzspeicher.lade_original(schluessel) is not None


def test_ein_zweites_mal_kommt_es_aus_dem_zwischenspeicher(konfig, monkeypatch) -> None:
    ersatz, aufrufe = _ersatz()
    monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
    modul.rechne_original_spannung(konfig, melde=lambda _z: None)
    gemeldet: list[str] = []
    feld = modul.rechne_original_spannung(konfig, melde=gemeldet.append)
    assert len(aufrufe) == 1  # nicht noch einmal gerechnet
    assert feld["werte"].tolist() == [1.0, 2.0]
    assert any("Zwischenspeicher" in z for z in gemeldet)


def test_scheitert_der_nachweis_kommt_ein_satz_mit_dem_grund(konfig, monkeypatch) -> None:
    ersatz, _ = _ersatz(gelaufen=False)
    monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
    with pytest.raises(ValueError, match="fTetWild ist nicht benutzbar"):
        modul.rechne_original_spannung(konfig, melde=lambda _z: None)


def test_eine_ausnahme_der_rechnung_wird_ein_satz(konfig, monkeypatch) -> None:
    ersatz, _ = _ersatz(wirf=RuntimeError("Probe: zu wenig Speicher"))
    monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
    with pytest.raises(ValueError, match="zu wenig Speicher"):
        modul.rechne_original_spannung(konfig, melde=lambda _z: None)


def test_der_schluessel_aendert_sich_mit_der_last(konfig) -> None:
    k = lies_konfiguration(konfig)
    a = modul.original_schluessel(k, baue_aufgabe(k))
    gleich = lies_konfiguration(konfig)
    assert modul.original_schluessel(gleich, baue_aufgabe(gleich)) == a
    text = konfig.read_text(encoding="utf-8")
    assert "kraft_N: [0, 0, -50]" in text
    anders = konfig.with_name("lauf2.yaml")
    anders.write_text(
        text.replace("kraft_N: [0, 0, -50]", "kraft_N: [0, 0, -80]"), encoding="utf-8"
    )
    k2 = lies_konfiguration(anders)
    assert modul.original_schluessel(k2, baue_aufgabe(k2)) != a
