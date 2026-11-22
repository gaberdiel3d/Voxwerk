# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Geometrische Grundregeln des Spikes zur nachträglichen Mindestdicke."""

from __future__ import annotations

import numpy as np
import pytest
from morphologie_nachbearbeitung import morphologisch_nachbearbeiten

from voxwerk.core.problem import Gitter, Zonen


def _fall() -> tuple[np.ndarray, Gitter, Zonen]:
    gitter = Gitter(nelx=9, nely=7, nelz=2, h_mm=1.0)
    material = np.zeros((gitter.nelz, gitter.nely, gitter.nelx), dtype=bool)
    material[:, 1, 1:8] = True
    material[:, 3:6, 1:8] = True
    aktiv = np.ones(gitter.nel, dtype=bool)
    zonen = Zonen(aktiv=aktiv, fest=np.zeros(gitter.nel, dtype=bool), leer=~aktiv)
    return material, gitter, zonen


def test_oeffnen_entfernt_einvoxelwand_und_laesst_dreivoxelwand_stehen() -> None:
    material, gitter, zonen = _fall()

    neu = morphologisch_nachbearbeiten(material, zonen, gitter, "entfernen", 3.0).reshape(
        material.shape
    )

    assert not neu[:, 1].any()
    assert neu[:, 4, 4].all()
    assert neu.sum() < material.sum()


def test_verdicken_verbreitert_nur_die_duenne_wand() -> None:
    material, gitter, zonen = _fall()
    alt = material.copy()

    neu = morphologisch_nachbearbeiten(material, zonen, gitter, "verdicken", 3.0).reshape(
        material.shape
    )

    assert np.array_equal(material, alt)
    assert neu[:, 0, 4].all()
    assert neu[:, 2, 4].all()
    assert np.array_equal(neu[:, 3:6, 2:7], material[:, 3:6, 2:7])
    assert neu.sum() > material.sum()


@pytest.mark.parametrize("verfahren", ["entfernen", "verdicken"])
def test_feste_und_leere_zonen_bleiben_unveraendert(verfahren: str) -> None:
    material, gitter, zonen = _fall()
    form = material.shape
    aktiv = np.asarray(zonen.aktiv).reshape(form).copy()
    aktiv[:, 1, 1] = False
    aktiv[:, 1, 7] = False
    fest = ~aktiv & material
    leer = ~aktiv & ~material
    zonen = Zonen(aktiv=aktiv.ravel(), fest=fest.ravel(), leer=leer.ravel())
    # Ein leeres Loch mitten in der dicken Wand darf nicht aufgefüllt werden.
    aktiv[0, 4, 4] = False
    fest[0, 4, 4] = False
    leer[0, 4, 4] = True
    material[0, 4, 4] = False
    zonen = Zonen(
        aktiv=aktiv.ravel(),
        fest=(~aktiv & material).ravel(),
        leer=(~aktiv & ~material).ravel(),
    )

    neu = morphologisch_nachbearbeiten(material, zonen, gitter, verfahren, 3.0).reshape(form)

    assert np.all(neu[zonen.fest.reshape(form)] == 1.0)
    assert np.all(neu[zonen.leer.reshape(form)] == 0.0)


def test_unbekanntes_verfahren_wird_abgelehnt() -> None:
    material, gitter, zonen = _fall()
    with pytest.raises(ValueError, match="Unbekanntes Verfahren"):
        morphologisch_nachbearbeiten(material, zonen, gitter, "glätten", 3.0)


def test_bettgebundene_glaettung_haelt_die_unterseite_plan() -> None:
    from morphologie_nachbearbeitung import zu_netz_mit_festem_bett

    gitter = Gitter(nelx=4, nely=4, nelz=3, h_mm=1.0)
    material = np.zeros((gitter.nelz, gitter.nely, gitter.nelx), dtype=bool)
    material[:2, 1:3, 1:3] = True

    netz = zu_netz_mit_festem_bett(material, gitter, 0.5)

    assert netz.is_watertight
    assert float(netz.vertices[:, 2].min()) == pytest.approx(0.0, abs=1e-12)
    bett = np.isclose(netz.vertices[:, 2], 0.0, atol=1e-12, rtol=0.0)
    assert bett.any()
    assert np.all(np.asarray(netz.vertices)[bett, 2] == 0.0)


def test_bettglaettung_akzeptiert_zwischendichten_ohne_zu_binarisieren() -> None:
    from morphologie_nachbearbeitung import zu_netz_mit_festem_bett

    gitter = Gitter(nelx=3, nely=3, nelz=3, h_mm=1.0)
    dichte = np.zeros(gitter.nel)
    dichte[gitter.elementnummer(1, 1, 1)] = 0.4

    with pytest.raises(ValueError, match="bleibt kein Material"):
        zu_netz_mit_festem_bett(dichte, gitter, 0.5)


def test_schwellensuche_trifft_das_zielvolumen() -> None:
    from morphologie_nachbearbeitung import suche_schwelle

    def bewerten(schwelle: float) -> dict[str, float]:
        return {"schwelle": schwelle, "volumen": 2.0 - schwelle}

    best, verlauf = suche_schwelle(bewerten, 0.4, 0.9, 1.5)

    assert best["volumen"] == pytest.approx(1.5, abs=1e-4)
    assert best["schwelle"] == pytest.approx(0.5, abs=1e-4)
    assert len(verlauf) >= 3
    assert verlauf[0]["schwelle"] == 0.4
    assert verlauf[1]["schwelle"] == 0.9


def test_schwellensuche_lehnt_unerreichbares_ziel_ab() -> None:
    from morphologie_nachbearbeitung import suche_schwelle

    with pytest.raises(ValueError, match="nicht erreichbar"):
        suche_schwelle(
            lambda s: {"schwelle": s, "volumen": 2.0 - s},
            0.4,
            0.9,
            1.7,
        )


def test_synthetischer_kragarm_ist_eine_lesbare_aufgabe(tmp_path) -> None:
    pytest.importorskip("OCP")
    from kragarm_morphologie import schreibe_kragarm

    from voxwerk.config.lesen import lies_konfiguration

    pfad = schreibe_kragarm(tmp_path)
    konfiguration = lies_konfiguration(pfad)

    assert pfad.is_file()
    assert konfiguration.voxelgroesse_mm == pytest.approx(1.0)
    assert konfiguration.drucker.min_durchmesser_xy_mm == pytest.approx(3.0)
    assert len(konfiguration.geschuetzt) == 2
    assert len(konfiguration.lager) == 1
    assert len(konfiguration.kraefte) == 1


def _konfiguration_mit_referenzen(lager_x: float, kraft_x: float):
    from types import SimpleNamespace

    from voxwerk.config.lesen import AuswahlAngabe
    from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

    def ebene(x: float) -> AuswahlAngabe:
        return AuswahlAngabe(
            art="ebene",
            werte={"punkt_mm": np.array([x, 0.0, 0.0]), "normale": np.array([1.0, 0.0, 0.0])},
        )

    konfiguration = SimpleNamespace(
        lager=(SimpleNamespace(name="lager", auswahl=ebene(lager_x)),),
        kraefte=(SimpleNamespace(name="kraft", auswahl=ebene(kraft_x)),),
        geschuetzt=(),
    )
    system = Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "test")
    return konfiguration, system


def test_koerperauswahl_nimmt_den_kleinen_funktionstragenden_koerper() -> None:
    import trimesh
    from morphologie_nachbearbeitung import behalte_koerper_mit_referenzen

    gross = trimesh.creation.box(extents=(2.0, 2.0, 2.0))
    klein = trimesh.creation.box(extents=(0.5, 0.5, 0.5))
    klein.apply_translation((5.0, 0.0, 0.0))
    konfiguration, system = _konfiguration_mit_referenzen(5.0, 5.0)

    neu, befund = behalte_koerper_mit_referenzen(
        trimesh.util.concatenate(gross, klein), konfiguration, system, 1.0
    )

    assert neu.volume == pytest.approx(klein.volume)
    assert befund["entfernte_koerper"] == 1
    assert befund["entferntes_volumen_mm3"] == pytest.approx(gross.volume)


def test_koerperauswahl_lehnt_getrenntes_lager_und_last_ab() -> None:
    import trimesh
    from morphologie_nachbearbeitung import behalte_koerper_mit_referenzen

    links = trimesh.creation.box()
    rechts = trimesh.creation.box()
    rechts.apply_translation((5.0, 0.0, 0.0))
    konfiguration, system = _konfiguration_mit_referenzen(0.0, 5.0)

    with pytest.raises(ValueError, match="keinen einzelnen Körper"):
        behalte_koerper_mit_referenzen(
            trimesh.util.concatenate(links, rechts), konfiguration, system, 1.0
        )
