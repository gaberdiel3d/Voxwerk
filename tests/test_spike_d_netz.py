# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bindet Spike D in die Testsuite ein.

Geprueft werden die Punkte, die das Konzept unter "Typische Fehler" zur
Nachbearbeitung nennt, und das Abnahmekriterium von Spike D selbst
("Netz wasserdicht, Bohrungsdurchmesser stimmt").

Die Pipeline laeuft einmal je Testlauf und wird ueber eine Fixture geteilt;
Marching Cubes und Boolean kosten sonst unnoetig Zeit.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")
pytest.importorskip("trimesh.smoothing")
pytest.importorskip("trimesh.boolean")

spike_d = pytest.importorskip("spike_d_netz")


@pytest.fixture(scope="module")
def cad() -> trimesh.Trimesh:
    return spike_d.baue_cad_koerper()


@pytest.fixture(scope="module")
def feld() -> np.ndarray:
    return spike_d.baue_dichtefeld(spike_d.VOXELKANTE)


@pytest.fixture(scope="module")
def roh(feld: np.ndarray) -> trimesh.Trimesh:
    return spike_d.feld_zu_netz(feld, spike_d.VOXELKANTE, spike_d.SCHWELLE)


@pytest.fixture(scope="module")
def geglaettet(roh: trimesh.Trimesh) -> trimesh.Trimesh:
    netz = roh.copy()
    trimesh.smoothing.filter_taubin(netz, lamb=0.5, nu=0.53, iterations=10)
    return netz


@pytest.fixture(scope="module")
def endnetz(geglaettet: trimesh.Trimesh, cad: trimesh.Trimesh) -> trimesh.Trimesh:
    return trimesh.boolean.intersection([geglaettet, cad], engine="manifold")


# --------------------------------------------------------------------------- #
# Dichtefeld
# --------------------------------------------------------------------------- #


def test_dichtefeld_trifft_das_cad_volumen(feld: np.ndarray, cad: trimesh.Trimesh) -> None:
    """Konzept: "Das Voxelvolumen weicht vom CAD-Volumen ab; die Abweichung steht im Bericht"."""
    voxelvolumen = float(feld.sum()) * spike_d.VOXELKANTE**3
    assert voxelvolumen == pytest.approx(cad.volume, rel=2e-3)


def test_dichtefeld_hat_einen_graubereich(feld: np.ndarray) -> None:
    """Ohne Zwischenwerte haette Marching Cubes nichts zu interpolieren."""
    zwischen = np.count_nonzero((feld > 1e-9) & (feld < 1.0 - 1e-9))
    assert zwischen > 0


# --------------------------------------------------------------------------- #
# Isoflaeche
# --------------------------------------------------------------------------- #


def test_isoflaeche_ist_wasserdicht(roh: trimesh.Trimesh) -> None:
    assert roh.is_watertight


def test_isoflaeche_zeigt_nach_aussen(roh: trimesh.Trimesh) -> None:
    """Konzept, "Typische Fehler": "Negatives Netzvolumen: Flaechen zeigen nach innen"."""
    assert roh.volume > 0.0
    assert roh.is_winding_consistent


def test_ohne_polster_ist_das_netz_offen(feld: np.ndarray) -> None:
    """Konzept, "Typische Fehler": "Netz ohne Polster am Rand:
    die Flaeche ist nicht geschlossen".
    """
    from skimage.measure import marching_cubes  # noqa: PLC0415

    ecken, dreiecke, _n, _w = marching_cubes(
        feld,
        level=spike_d.SCHWELLE,
        spacing=(spike_d.VOXELKANTE,) * 3,
        gradient_direction="descent",
    )
    ohne = trimesh.Trimesh(ecken, dreiecke, process=True)
    assert not ohne.is_watertight


# --------------------------------------------------------------------------- #
# Glaettung
# --------------------------------------------------------------------------- #


def test_taubin_schrumpft_weniger_als_laplace(roh: trimesh.Trimesh) -> None:
    """Konzept: "Taubin-Glaettung (weniger Schrumpfung als Laplace-Glaettung) [L]".

    Wichtig: `volume_constraint=False`. trimesh rechnet das Volumen bei der
    Laplace-Glaettung sonst hinterher wieder hoch, und der Vergleich waere
    wertlos.
    """
    taubin = roh.copy()
    trimesh.smoothing.filter_taubin(taubin, lamb=0.5, nu=0.53, iterations=10)
    laplace = roh.copy()
    trimesh.smoothing.filter_laplacian(laplace, lamb=0.5, iterations=10, volume_constraint=False)

    schrumpf_t = abs(taubin.volume / roh.volume - 1.0)
    schrumpf_l = abs(laplace.volume / roh.volume - 1.0)
    assert schrumpf_t < schrumpf_l
    # Die Groessenordnung festhalten, damit ein spaeterer Bibliothekswechsel auffaellt.
    assert schrumpf_t < 0.01
    assert schrumpf_l > 0.02


def test_netz_bleibt_nach_glaettung_wasserdicht(geglaettet: trimesh.Trimesh) -> None:
    assert geglaettet.is_watertight
    assert geglaettet.volume > 0.0


# --------------------------------------------------------------------------- #
# Abnahmekriterium von Spike D
# --------------------------------------------------------------------------- #


def test_voxelisierung_verfaelscht_die_bohrung(roh: trimesh.Trimesh) -> None:
    """Die Praemisse des Konzepts: Ohne Boolean stimmt der Durchmesser nicht.

    Wenn dieser Test eines Tages fehlschlaegt, ist die Voxelisierung besser
    geworden -- dann gehoert die Praemisse ueberprueft, nicht der Test gestrichen.
    """
    d = spike_d.lochdurchmesser(roh, spike_d.QUADER[2] / 2)
    assert d is not None
    assert abs(d - spike_d.BOHRUNG_DURCHMESSER) > spike_d.DURCHMESSER_TOLERANZ_MM


def test_endnetz_ist_wasserdicht(endnetz: trimesh.Trimesh) -> None:
    """Abnahme Spike D, erster Teil."""
    assert endnetz.is_watertight
    assert endnetz.is_winding_consistent
    assert endnetz.body_count == 1


def test_bohrungsdurchmesser_stimmt(endnetz: trimesh.Trimesh) -> None:
    """Abnahme Spike D, zweiter Teil."""
    d = spike_d.lochdurchmesser(endnetz, spike_d.QUADER[2] / 2)
    assert d is not None
    assert d == pytest.approx(spike_d.BOHRUNG_DURCHMESSER, abs=spike_d.DURCHMESSER_TOLERANZ_MM)


def test_endnetz_ragt_nicht_ueber_das_cad_hinaus(
    endnetz: trimesh.Trimesh, cad: trimesh.Trimesh
) -> None:
    """Der Schnitt mit dem CAD-Koerper darf nichts hinzufuegen."""
    assert endnetz.volume <= cad.volume * 1.0001
