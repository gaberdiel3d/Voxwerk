# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Warnung vor dem Generieren: Liegt das Ziel jenseits der Schätzung der Schnellanalyse?

Drei Teile: die Warnlogik (`ziel_warnung`), der Schlüssel, der veraltete Analysen erkennt
(`analyse_schluessel`), und das Verhalten des Fensters (siehe `test_ui_schnellanalyse.py`).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from voxwerk.analyse.schnell import (
    Stuetzpunkt,
    bestimme_haltegrenze,
    ziel_warnung,
)


def kurve(a: float) -> list[Stuetzpunkt]:
    return [Stuetzpunkt(r, (1.0 - r / 100.0) ** -a) for r in (40.0, 70.0, 85.0)]


def grenze_fuer(a: float, reduktion: float) -> float:
    return 1.0 / ((1.0 - reduktion / 100.0) ** -a)


def haltegrenze(ziel: float = 70.0):
    return bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, ziel), sicherheit=1.0)


class TestZielWarnung:
    def test_ein_ziel_unter_der_schaetzung_gibt_keine_warnung(self):
        assert ziel_warnung(haltegrenze(70.0), 55.0, 2.0) is None
        assert ziel_warnung(haltegrenze(70.0), 70.0, 2.0) is None

    def test_ein_ziel_in_der_spanne_gibt_eine_milde_warnung(self):
        text = ziel_warnung(haltegrenze(70.0), 72.0, 2.0)
        assert text is not None
        assert "Spanne" in text and "nicht sicher" in text and "72" in text

    def test_ein_ziel_ueber_der_spanne_gibt_eine_deutliche_warnung(self):
        text = ziel_warnung(haltegrenze(70.0), 80.0, 2.0)
        assert text is not None
        assert "darüber" in text and "80" in text and "Sicherheitsfaktor 2" in text

    def test_mindestens_warnt_nicht(self):
        h = bestimme_haltegrenze(kurve(0.7), grenze_fuer(0.7, 95.0), sicherheit=1.0)
        assert h.urteil == "mindestens"
        assert ziel_warnung(h, 60.0, 2.0) is None
        assert ziel_warnung(h, 90.0, 2.0) is None, "darüber ist nichts untersucht, nichts behauptet"

    def test_zerfall_warnt_nur_oberhalb(self):
        punkte = [Stuetzpunkt(40.0, 1.5), Stuetzpunkt(70.0, 2.5), Stuetzpunkt(85.0, None)]
        h = bestimme_haltegrenze(punkte, 1.0 / 9.0, sicherheit=1.0)
        assert h.urteil == "zerfall"
        assert ziel_warnung(h, 60.0, 1.0) is None
        text = ziel_warnung(h, 80.0, 1.0)
        assert text is not None and "zerfällt" in text

    def test_voll_zu_hoch_warnt_immer(self):
        h = bestimme_haltegrenze(kurve(0.7), 1.2, sicherheit=1.0)
        text = ziel_warnung(h, 10.0, 2.0)
        assert text is not None and "auch ohne Reduktion" in text

    def test_flach_warnt_immer(self):
        punkte = [Stuetzpunkt(r, 6.6) for r in (40.0, 70.0, 85.0)]
        h = bestimme_haltegrenze(punkte, 0.49, sicherheit=1.0)
        text = ziel_warnung(h, 30.0, 2.0)
        assert text is not None and "schlanke Stelle" in text

    @pytest.mark.parametrize("ziel", [0.0, -5.0, 100.0, float("nan")])
    def test_ungueltiges_ziel(self, ziel):
        with pytest.raises(ValueError, match="Ziel"):
            ziel_warnung(haltegrenze(), ziel, 2.0)


trimesh = pytest.importorskip("trimesh")

KONFIGURATION = """version: 1
bauraum:
  datei: bauteil.stl
  einheit: mm
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45
  bruecken_laenge_mm: 6
  min_durchmesser_xy_mm: 6.0
  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
  richtung_wahl: flach
material: pla_basic
voxelgroesse_mm: 2.0
ziel:
  gewichtsreduktion: {prozent: 50}
lager:
  - name: links
    auswahl:
      ebene: {punkt_mm: [0, 0, 0], normale: [-1, 0, 0]}
kraefte:
  - name: rechts
    lastfall: 1
    auswahl:
      ebene: {punkt_mm: [24, 0, 0], normale: [1, 0, 0]}
    kraft_N: [0, 0, -50]
experte: {}
"""


@pytest.fixture
def datei(tmp_path: Path) -> Path:
    from voxwerk.config.lesen import mitgelieferte_profile

    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(tmp_path / "bauteil.stl")
    pfad = tmp_path / "lauf.yaml"
    pfad.write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "materials").mkdir()
    shutil.copy(
        mitgelieferte_profile() / "pla_basic.yaml", tmp_path / "materials" / "pla_basic.yaml"
    )
    return pfad


class TestSchluessel:
    """Der Schlüssel erkennt, ob eine Analyse noch zur Aufgabe passt."""

    def test_gleiche_aufgabe_gleicher_schluessel(self, datei: Path):
        from voxwerk.analyse.ablauf import analyse_schluessel
        from voxwerk.config.lesen import lies_konfiguration

        assert analyse_schluessel(lies_konfiguration(datei)) == analyse_schluessel(
            lies_konfiguration(datei)
        )

    def test_das_ziel_gehoert_nicht_dazu(self, datei: Path):
        from dataclasses import replace

        from voxwerk.analyse.ablauf import analyse_schluessel
        from voxwerk.config.lesen import ZielAngabe, lies_konfiguration

        k = lies_konfiguration(datei)
        anders = replace(k, ziel=ZielAngabe("prozent", 33.0))
        assert analyse_schluessel(k) == analyse_schluessel(anders)

    def test_voxelkante_und_last_gehoeren_dazu(self, datei: Path):
        from dataclasses import replace

        from voxwerk.analyse.ablauf import analyse_schluessel
        from voxwerk.config.lesen import lies_konfiguration

        k = lies_konfiguration(datei)
        assert analyse_schluessel(k) != analyse_schluessel(replace(k, voxelgroesse_mm=1.0))
        kraft = replace(k.kraefte[0], kraft_N=(0.0, 0.0, -80.0))
        assert analyse_schluessel(k) != analyse_schluessel(replace(k, kraefte=(kraft,)))
