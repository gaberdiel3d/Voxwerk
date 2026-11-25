# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Isotroper Modus, Stufe 3a: Entwurf und Moduswechsel ohne Oberfläche.

Die Oberfläche (Stufe 3b) baut darauf auf: `entwurf_aus_modell(..., modus="isotrop")` legt eine
isotrope Konfiguration an, `wechsle_modus` führt eine bestehende in den anderen Modus über, ohne
Lager, Kräfte, geschützte Zonen und Ziel zu verlieren. Das Menü der Profile zeigt je Modus nur die
Profile, die dort gelten.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.config.lesen import MODELLLAGE, profilquellen  # noqa: E402
from voxwerk.config.material import profilnamen_aus_quellen  # noqa: E402
from voxwerk.ui.entwurf import (  # noqa: E402
    VORGABE_DRUCKER,
    entwurf_aus_modell,
    voxelgroesse_isotrop,
    wechsle_modus,
)


@pytest.fixture(scope="module")
def modell(tmp_path_factory) -> Path:
    ordner = tmp_path_factory.mktemp("iso_modell")
    kasten = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
    kasten.apply_translation([30.0, 10.0, 5.0])
    pfad = ordner / "balken.stl"
    kasten.export(str(pfad))
    return pfad


@pytest.fixture(scope="module")
def quellen() -> tuple[Path, ...]:
    return profilquellen(None)


class TestProfilliste:
    def test_isotrop_zeigt_nur_isotrope_profile(self, quellen) -> None:
        namen = profilnamen_aus_quellen(quellen, isotrop=True)
        assert "generisch_stahl_s235" in namen and "generisch_aluminium_6061_t6" in namen
        assert "pla_basic" not in namen

    def test_fdm_zeigt_keine_isotropen_profile(self, quellen) -> None:
        namen = profilnamen_aus_quellen(quellen, isotrop=False)
        assert "pla_basic" in namen
        assert not any(n.startswith("generisch_stahl") for n in namen)

    def test_ohne_angabe_alle(self, quellen) -> None:
        alle = profilnamen_aus_quellen(quellen)
        assert set(alle) == set(profilnamen_aus_quellen(quellen, isotrop=True)) | set(
            profilnamen_aus_quellen(quellen, isotrop=False)
        )


class TestVoxelgroesse:
    def test_duennste_richtung_bekommt_acht_voxel(self) -> None:
        assert voxelgroesse_isotrop(np.array([60.0, 20.0, 10.0])) == pytest.approx(10.0 / 8.0)

    def test_der_speicher_macht_sie_groeber(self) -> None:
        frei = voxelgroesse_isotrop(np.array([200.0, 200.0, 5.0]))
        knapp = voxelgroesse_isotrop(np.array([200.0, 200.0, 5.0]), verfuegbar_gb=0.5)
        assert knapp > frei

    def test_unbrauchbare_ausdehnung_wird_gemeldet(self) -> None:
        with pytest.raises(ValueError, match="Ausdehnung"):
            voxelgroesse_isotrop(np.array([10.0, 0.0, 5.0]))


class TestEntwurf:
    def test_isotroper_entwurf(self, modell, quellen) -> None:
        k = entwurf_aus_modell(modell, quellen=quellen, einheit="mm", modus="isotrop")
        assert k.modus == "isotrop" and k.version == 2
        assert k.drucker.isotrop
        assert k.bettflaechen == () and k.richtung_wahl == MODELLLAGE
        assert k.material.ist_isotrop
        assert k.voxelgroesse_mm == pytest.approx(10.0 / 8.0)

    def test_der_erste_isotrope_werkstoff_wird_genommen(self, modell, quellen) -> None:
        k = entwurf_aus_modell(modell, quellen=quellen, einheit="mm", modus="isotrop")
        assert k.material_name == profilnamen_aus_quellen(quellen, isotrop=True)[0]

    def test_ein_fdm_werkstoff_im_isotropen_entwurf_wird_gemeldet(self, modell, quellen) -> None:
        with pytest.raises(ValueError, match="isotrop"):
            entwurf_aus_modell(
                modell, quellen=quellen, einheit="mm", modus="isotrop", werkstoff="pla_basic"
            )

    def test_ein_isotroper_werkstoff_im_fdm_entwurf_wird_gemeldet(self, modell, quellen) -> None:
        with pytest.raises(ValueError, match="isotrop"):
            entwurf_aus_modell(
                modell, quellen=quellen, einheit="mm", werkstoff="generisch_stahl_s235"
            )

    def test_unbekannter_modus_wird_gemeldet(self, modell, quellen) -> None:
        with pytest.raises(ValueError, match="Modus"):
            entwurf_aus_modell(modell, quellen=quellen, einheit="mm", modus="fraesen")

    def test_der_fdm_entwurf_bleibt_wie_er_war(self, modell, quellen) -> None:
        k = entwurf_aus_modell(modell, quellen=quellen, einheit="mm")
        assert k.modus == "fdm" and k.version == 1
        assert k.drucker == VORGABE_DRUCKER or k.drucker.min_durchmesser_xy_mm == 1.8
        # Seit 24.11.2026 ohne vorgegebene Bauteillage: der Nutzer wählt sie selbst.
        assert k.bettflaechen == ()


class TestModuswechsel:
    def test_fdm_nach_isotrop_und_zurueck(self, modell, quellen) -> None:
        fdm = entwurf_aus_modell(modell, quellen=quellen, einheit="mm")
        iso = wechsle_modus(fdm, "isotrop", quellen=quellen)
        assert iso.modus == "isotrop" and iso.version == 2 and iso.drucker.isotrop
        assert iso.material.ist_isotrop
        assert iso.bettflaechen == ()
        zurueck = wechsle_modus(iso, "fdm", quellen=quellen)
        assert zurueck.modus == "fdm"
        assert not zurueck.drucker.isotrop and zurueck.drucker.support_aktiv
        assert zurueck.bettflaechen == ()  # keine Vorgabelage (24.11.2026)
        assert not zurueck.material.ist_isotrop

    def test_lager_kraefte_zonen_und_ziel_bleiben(self, modell, quellen) -> None:
        fdm = entwurf_aus_modell(modell, quellen=quellen, einheit="mm")
        marke = ("lager-platzhalter",)
        mit = replace(fdm, lager=marke, kraefte=marke, geschuetzt=marke)
        iso = wechsle_modus(mit, "isotrop", quellen=quellen)
        assert iso.lager == marke and iso.kraefte == marke and iso.geschuetzt == marke
        assert iso.ziel == fdm.ziel and iso.bauraum_datei == fdm.bauraum_datei

    def test_derselbe_modus_aendert_nichts(self, modell, quellen) -> None:
        fdm = entwurf_aus_modell(modell, quellen=quellen, einheit="mm")
        assert wechsle_modus(fdm, "fdm", quellen=quellen) is fdm

    def test_ohne_isotropes_profil_wird_es_gemeldet(self, modell, quellen, tmp_path) -> None:
        fdm = entwurf_aus_modell(modell, quellen=quellen, einheit="mm")
        leer = tmp_path / "profile"
        leer.mkdir()
        (leer / "pla_basic.yaml").write_text(
            (quellen[-1] / "pla_basic.yaml").read_text(encoding="utf-8"), encoding="utf-8"
        )
        with pytest.raises(ValueError, match="isotrop"):
            wechsle_modus(fdm, "isotrop", quellen=(leer,))

    def test_der_fdm_wechsel_behaelt_die_voxelkante_oder_meldet_den_grund(
        self, modell, quellen
    ) -> None:
        fdm = entwurf_aus_modell(modell, quellen=quellen, einheit="mm")
        iso = wechsle_modus(fdm, "isotrop", quellen=quellen)
        assert iso.voxelgroesse_mm == fdm.voxelgroesse_mm
