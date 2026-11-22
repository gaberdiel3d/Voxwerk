# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bindet Spike C in die Testsuite ein.

Das Abnahmekriterium des Konzepts (Abweichung hoechstens 1 Prozent) soll nicht
einmalig gemessen, sondern bei jeder Aenderung nachgeprueft werden. Fehlt
CalculiX, werden die Tests uebersprungen statt rot -- der Rest der Engine haengt
nicht daran.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from _hilfen import ccx_benutzbar

spike_c = pytest.importorskip("spike_c_calculix")

_ccx_grund = ccx_benutzbar()
ohne_ccx = pytest.mark.skipif(
    _ccx_grund is not None,
    reason=f"{_ccx_grund}" if _ccx_grund else "",
)


@pytest.fixture(scope="module")
def arbeitsordner() -> Path:
    """Ordner mit Leerzeichen und Umlauten im Namen.

    Konzept, "Typische Fehler": "Pfade mit Leerzeichen oder Umlauten beim Aufruf
    von CalculiX und Gmsh: Der Aufruf scheitert oder liest eine falsche Datei."
    """
    with tempfile.TemporaryDirectory(prefix="spike_c_test_") as basis:
        ordner = Path(basis) / "Ordner mit Leerzeichen und Umlauten aeoeue"
        ordner.mkdir()
        yield ordner


@ohne_ccx
@pytest.mark.parametrize("grad", [0.0, 45.0, 90.0])
def test_orthotroper_modul_stimmt_mit_calculix(arbeitsordner: Path, grad: float) -> None:
    messung = spike_c.messe(arbeitsordner, "ortho", spike_c.PLA, grad)
    assert messung.bestanden, (
        f"alpha = {grad} Grad: Formel {messung.e_formel_mpa:.2f} MPa, "
        f"CalculiX {messung.e_calculix_mpa:.2f} MPa, "
        f"Abweichung {messung.abweichung * 100:.3f} Prozent"
    )


@ohne_ccx
@pytest.mark.parametrize("grad", [0.0, 45.0, 90.0])
def test_isotrope_gegenprobe(arbeitsordner: Path, grad: float) -> None:
    """Konzept, Spike C: "ein Wuerfel mit E1 = E2 = E3 reproduziert das isotrope Ergebnis"."""
    messung = spike_c.messe(arbeitsordner, "isotrop", spike_c.ISOTROP, grad)
    assert messung.e_calculix_mpa == pytest.approx(spike_c.E_ISO, rel=1e-6)
    assert messung.querzahl == pytest.approx(spike_c.NU_ISO, rel=1e-6)


@ohne_ccx
def test_orientierung_ist_rechtshaendig() -> None:
    """Die Pruefung in `orientierung` muss bei jedem Winkel durchgehen."""
    for grad in range(0, 181, 15):
        spike_c.orientierung(grad * 3.141592653589793 / 180.0)
