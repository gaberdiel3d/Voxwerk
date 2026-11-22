# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Isotroper Modus, Stufe 3c: die Projektdatei (.sopt) trägt den Modus.

Eine isotrope Konfiguration lässt sich einpacken und wieder öffnen; der Modus bleibt, das Material
(`typ: isotrop`) auch. Eine Maschine gibt es nicht: Der Vergleich mit der Maschinenbibliothek
entfällt, statt „ohne Namen“ zu melden.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

pytest.importorskip("trimesh")

from voxwerk.config import projektdatei as pd  # noqa: E402
from voxwerk.config.lesen import lies_konfiguration  # noqa: E402

AUSWAHL = {
    "zylinder": {"mittelpunkt_mm": [5, 7, 3], "achse": [0, 0, 1], "radius_mm": 2.0, "laenge_mm": 6}
}


@pytest.fixture(autouse=True)
def eigene_ordner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "bibliothek" / "materials"))
    monkeypatch.setenv("STRUKTUROPTIMIERER_ARBEIT", str(tmp_path / "arbeit"))


@pytest.fixture
def quelle(tmp_path: Path) -> Path:
    ordner = tmp_path / "quelle"
    ordner.mkdir()
    daten = {
        "version": 2,
        "modus": "isotrop",
        "bauraum": {"datei": "bauteil.stl", "einheit": "mm"},
        "material": "generisch_stahl_s235",
        "voxelgroesse_mm": 2.0,
        "ziel": {"gewichtsreduktion": {"prozent": 40}},
        "lager": [{"name": "lager", "auswahl": AUSWAHL}],
        "kraefte": [
            {
                "name": "last",
                "lastfall": 1,
                "auswahl": {"zylinder": {**AUSWAHL["zylinder"], "mittelpunkt_mm": [55, 7, 3]}},
                "kraft_N": [0, -100, 0],
            }
        ],
        "geschuetzt": [],
    }
    (ordner / "lauf.yaml").write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
    (ordner / "bauteil.stl").write_bytes(b"solid x\nendsolid x\n")
    return ordner / "lauf.yaml"


def _packe(quelle: Path, ziel: Path) -> Path:
    return pd.packe_projekt(
        ziel, quelle, name="Iso", iterationen=None, nachrechnung=True, nachweis=True
    )


def test_ein_isotropes_projekt_kommt_mit_modus_zurueck(quelle: Path, tmp_path: Path) -> None:
    datei = _packe(quelle, tmp_path / "iso.sopt")
    offen = pd.oeffne_projekt(datei)
    k = lies_konfiguration(offen.konfiguration)
    assert k.modus == "isotrop" and k.version == 2
    assert k.material.ist_isotrop and k.drucker.isotrop
    assert offen.daten.modus == "isotrop"


def test_das_material_steht_als_isotropes_profil_in_der_datei(quelle: Path, tmp_path: Path) -> None:
    datei = _packe(quelle, tmp_path / "iso.sopt")
    daten = pd.lies_projekt(datei)
    assert daten.material["typ"] == "isotrop"
    assert daten.material["streckgrenze_MPa"] == 235.0


def test_der_vergleich_kennt_keine_maschine(quelle: Path, tmp_path: Path) -> None:
    daten = pd.lies_projekt(_packe(quelle, tmp_path / "iso.sopt"))
    arten = [v.art for v in pd.vergleiche_projekt(daten)]
    from voxwerk.config import bibliothek as bib

    assert bib.ART_MASCHINE not in arten
    assert bib.ART_MATERIAL in arten and bib.ART_OPTIMIERUNG in arten


def test_das_isotrope_material_vergleicht_gleich_mit_der_bibliothek(
    quelle: Path, tmp_path: Path
) -> None:
    from voxwerk.config import bibliothek as bib

    daten = pd.lies_projekt(_packe(quelle, tmp_path / "iso.sopt"))
    material = next(v for v in pd.vergleiche_projekt(daten) if v.art == bib.ART_MATERIAL)
    assert material.status == pd.GLEICH
