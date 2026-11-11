"""Die neuen Lastarten (Druck, Fernkraft, Torsion) im Nachweis am Tetraedernetz.

Auslöser (11.11.2026): Der Nachweis baute seine Lasten selbst aus `kraft_N` und `moment_Nmm` und
kannte `druck_MPa`, `angriffspunkt_mm` und `torsion_Nmm` nicht; ein Druck hätte "Kraft null"
ergeben. Die Tests prüfen, dass Voxelmodell und Netz **dieselbe** Aufgabe lösen: gleiche
Resultierende und gleiches Moment um den Flächenschwerpunkt.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

from strukturoptimierer.config.lesen import lies_konfiguration
from strukturoptimierer.geometry_in.aufbau import baue_aufgabe
from strukturoptimierer.validation.am_netz import randbedingungen_am_netz
from strukturoptimierer.validation.tetraeder_fe import (
    baue_basis,
    doflagen,
    druck_resultierende_facetten,
    flaechenlast_aus_auswahl,
    quadernetz,
    randfacetten_nahe,
)

LAENGE, BREITE, HOEHE = 60.0, 20.0, 10.0
VOXEL = 1.0
RADIUS = 3.0

MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""

STIRN = {"ebene": {"punkt_mm": [LAENGE, BREITE / 2, HOEHE / 2], "normale": [1, 0, 0]}}


def _text(kraft: dict, auswahl: dict | None = None) -> str:
    daten = {
        "version": 1,
        "bauraum": {"datei": "balken.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 3.0 * VOXEL,
            "druckrichtungen": [
                {"name": "flach", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}}
            ],
            "richtung_wahl": "flach",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": VOXEL,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": [
            {
                "name": "links",
                "auswahl": {
                    "ebene": {"punkt_mm": [0, BREITE / 2, HOEHE / 2], "normale": [-1, 0, 0]}
                },
            }
        ],
        "kraefte": [{"name": "last", "lastfall": 1, "auswahl": auswahl or STIRN, **kraft}],
    }
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("lastnetz")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    loch = trimesh.creation.cylinder(radius=RADIUS, height=HOEHE * 3, sections=64)
    loch.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    trimesh.boolean.difference([balken, loch], engine="manifold").export(str(o / "balken.stl"))
    return o


@pytest.fixture(scope="module")
def basis():
    knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (12, 4, 2))
    return baue_basis(knoten, tets, ordnung=2)


def _beide(ordner: Path, basis, kraft: dict, auswahl: dict | None = None):
    """Last im Voxelmodell und am Netz für dieselbe Konfiguration."""
    (ordner / "lauf.yaml").write_text(_text(kraft, auswahl), encoding="utf-8")
    konfiguration = lies_konfiguration(ordner / "lauf.yaml")
    aufbau = baue_aufgabe(konfiguration)
    _, lasten = randbedingungen_am_netz(konfiguration, aufbau.system, basis, 1.0)
    return aufbau, lasten[1]


def _resultierende_netz(basis, vektor: np.ndarray) -> np.ndarray:
    return np.array([vektor[i::3].sum() for i in range(3)])


def _moment_netz(basis, vektor: np.ndarray, um: np.ndarray) -> np.ndarray:
    orte = doflagen(basis)[::3]
    kraefte = np.column_stack([vektor[i::3] for i in range(3)])
    return np.cross(orte - um, kraefte).sum(axis=0)


class TestDruckAmNetz:
    def test_die_resultierende_ist_druck_mal_flaeche(self, basis):
        facetten = randfacetten_nahe(basis, lambda p: np.abs(p[:, 0] - LAENGE), 1e-9)
        kraft = druck_resultierende_facetten(basis, facetten, 2.0)
        assert np.allclose(kraft, [-2.0 * BREITE * HOEHE, 0.0, 0.0], atol=1e-6)

    def test_negativer_druck_zieht(self, basis):
        facetten = randfacetten_nahe(basis, lambda p: np.abs(p[:, 0] - LAENGE), 1e-9)
        kraft = druck_resultierende_facetten(basis, facetten, -2.0)
        assert np.allclose(kraft, [2.0 * BREITE * HOEHE, 0.0, 0.0], atol=1e-6)

    def test_gegenlaeufige_flaechen_werden_gemeldet(self, basis):
        alle = randfacetten_nahe(basis, lambda p: np.zeros(len(p)), 1.0)
        with pytest.raises(ValueError, match="verschiedener Richtung"):
            druck_resultierende_facetten(basis, alle, 1.0)

    def test_voxelmodell_und_netz_haben_dieselbe_last(self, ordner, basis):
        aufbau, netz = _beide(ordner, basis, {"druck_MPa": 2.0})
        voxel = aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3).sum(axis=0)
        assert np.allclose(voxel, [-400.0, 0.0, 0.0], atol=1e-6)
        assert np.allclose(_resultierende_netz(basis, netz), voxel, atol=1e-6)


class TestFernkraftAmNetz:
    def test_der_hebelarm_wird_zum_moment_um_den_flaechenschwerpunkt(self, basis):
        facetten = randfacetten_nahe(basis, lambda p: np.abs(p[:, 0] - LAENGE), 1e-9)
        punkt = np.array([LAENGE + 20.0, BREITE / 2, HOEHE / 2])
        f = flaechenlast_aus_auswahl(
            basis, facetten, kraft_N=(0.0, 0.0, -100.0), angriffspunkt=punkt
        )
        schwerpunkt = np.array([LAENGE, BREITE / 2, HOEHE / 2])
        assert np.allclose(_resultierende_netz(basis, f), [0, 0, -100.0], atol=1e-8)
        assert np.allclose(
            _moment_netz(basis, f, schwerpunkt),
            np.cross(punkt - schwerpunkt, [0, 0, -100.0]),
            atol=1e-6,
        )

    def test_voxelmodell_und_netz_stimmen_im_moment_ueberein(self, ordner, basis):
        punkt = [LAENGE + 20.0, BREITE / 2, HOEHE / 2]
        aufbau, netz = _beide(ordner, basis, {"kraft_N": [0, 0, -100], "angriffspunkt_mm": punkt})
        f = aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3)
        belegt = np.flatnonzero(np.abs(f).sum(axis=1) > 0)
        orte = aufbau.aufgabe.gitter.knotenkoordinaten()[belegt]
        voxel_moment = np.cross(orte - np.array([LAENGE, BREITE / 2, HOEHE / 2]), f[belegt]).sum(
            axis=0
        )
        netz_moment = _moment_netz(basis, netz, np.array([LAENGE, BREITE / 2, HOEHE / 2]))
        assert np.allclose(
            voxel_moment[1], netz_moment[1], rtol=0.02
        )  # Voxelrand liegt etwas anders


class TestWirkendesMoment:
    """Voxelmodell und Netz bilden das Moment einer Last mit derselben Funktion."""

    def test_torsion_dreht_um_die_achse(self):
        from strukturoptimierer.fem.lasten import wirkendes_moment

        m = wirkendes_moment([0.0, 0.0, 100.0], 500.0, [0.0, 0.0, 1.0])
        assert np.allclose(m, [0.0, 0.0, 600.0])

    def test_die_achse_wird_normiert_und_gibt_die_richtung(self):
        from strukturoptimierer.fem.lasten import wirkendes_moment

        m = wirkendes_moment([0.0, 0.0, 0.0], 100.0, [0.0, 0.0, -3.0])
        assert np.allclose(m, [0.0, 0.0, -100.0])

    def test_ohne_torsion_bleibt_das_moment(self):
        from strukturoptimierer.fem.lasten import wirkendes_moment

        assert np.allclose(wirkendes_moment([1.0, 2.0, 3.0]), [1.0, 2.0, 3.0])

    def test_torsion_ohne_achse_wird_gemeldet(self):
        from strukturoptimierer.fem.lasten import wirkendes_moment

        with pytest.raises(ValueError, match="Achse"):
            wirkendes_moment([0.0, 0.0, 0.0], 100.0, None)
