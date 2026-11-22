# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schwerkraft (Eigengewicht) als normale Eingabe: Abschnitt `schwerkraft` der Konfiguration.

Voxelmodell (Optimierung): das Gewicht hängt von der Entwurfsdichte ab (`f = einleitung + V rho`,
seit 13.11.2026; vorher eine feste Last des vollen Raums). `kraft_N` ist die Last bei Dichte eins.
Netz (Nachweis): das
tatsächliche Gewicht des fertigen Netzes, ein Volumenintegral rho g v. Lasten an gesperrten
Freiheitsgraden fallen weg (das Lager trägt sie).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

from voxwerk.config.lesen import lies_konfiguration
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.validation.am_netz import randbedingungen_am_netz
from voxwerk.validation.tetraeder_fe import baue_basis, quadernetz

LAENGE, BREITE, HOEHE = 60.0, 20.0, 10.0
VOXEL = 1.5
RHO = 1.24e-9  # t/mm^3
G_MM_S2 = 9806.65  # 9,80665 m/s^2

MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""


def _text(schwerkraft: dict | None) -> str:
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
        "kraefte": [
            {
                "name": "last",
                "lastfall": 1,
                "auswahl": {
                    "ebene": {
                        "punkt_mm": [LAENGE, BREITE / 2, HOEHE / 2],
                        "normale": [1, 0, 0],
                    }
                },
                "kraft_N": [0, 0, -10],
            }
        ],
    }
    if schwerkraft is not None:
        daten["schwerkraft"] = schwerkraft
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("schwer")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _lies(ordner: Path, schwerkraft: dict | None):
    (ordner / "lauf.yaml").write_text(_text(schwerkraft), encoding="utf-8")
    return lies_konfiguration(ordner / "lauf.yaml")


class TestDieEingabe:
    def test_ohne_den_abschnitt_gibt_es_keine_schwerkraft(self, ordner):
        assert _lies(ordner, None).schwerkraft is None

    def test_sie_wird_gelesen(self, ordner):
        k = _lies(ordner, {"lastfall": 1, "richtung": [0, 0, -1]})
        assert k.schwerkraft.lastfall == 1
        assert np.allclose(k.schwerkraft.richtung, [0, 0, -1])
        assert k.schwerkraft.beschleunigung_m_s2 == pytest.approx(9.80665)

    def test_die_beschleunigung_kann_gegeben_werden(self, ordner):
        k = _lies(ordner, {"lastfall": 1, "richtung": [0, 0, -1], "beschleunigung_m_s2": 3.71})
        assert k.schwerkraft.beschleunigung_m_s2 == 3.71

    def test_die_richtung_wird_normiert(self, ordner):
        k = _lies(ordner, {"lastfall": 1, "richtung": [0, 0, -5]})
        assert np.allclose(k.schwerkraft.richtung, [0, 0, -1])

    @pytest.mark.parametrize(
        "abschnitt, muster",
        [
            ({"richtung": [0, 0, -1]}, "lastfall"),
            ({"lastfall": 1}, "richtung"),
            ({"lastfall": 1, "richtung": [0, 0, 0]}, "richtung"),
            ({"lastfall": 0, "richtung": [0, 0, -1]}, "lastfall"),
            ({"lastfall": 1, "richtung": [0, 0, -1], "beschleunigung_m_s2": 0}, "beschleunigung"),
            ({"lastfall": 1, "richtung": [0, 0, -1], "beschleunigung_m_s2": -3}, "beschleunigung"),
            ({"lastfall": 1, "richtung": [0, 0, -1], "zauber": 1}, "zauber"),
        ],
    )
    def test_fehlerhafte_angaben_werden_gemeldet(self, ordner, abschnitt, muster):
        with pytest.raises(ValueError, match=muster):
            _lies(ordner, abschnitt)

    def test_ein_lastfall_ohne_kraft_wird_gemeldet(self, ordner):
        with pytest.raises(ValueError, match="Lastfall 2"):
            _lies(ordner, {"lastfall": 2, "richtung": [0, 0, -1]})

    def test_sie_wird_geschrieben_und_wieder_gelesen(self, ordner, tmp_path):
        from voxwerk.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, {"lastfall": 1, "richtung": [0, 0, -1]})
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        daten = yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))
        assert daten["schwerkraft"]["lastfall"] == 1
        assert daten["schwerkraft"]["richtung"] == [0.0, 0.0, -1.0]


class TestImVoxelmodell:
    def _aufbau(self, ordner, schwerkraft):
        (ordner / "lauf.yaml").write_text(_text(schwerkraft), encoding="utf-8")
        return baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml"))

    def _kraft(self, aufbau) -> np.ndarray:
        return aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3).sum(axis=0)

    def test_das_gewicht_kommt_zur_last_dazu(self, ordner):
        ohne = self._kraft(self._aufbau(ordner, None))
        mit = self._kraft(self._aufbau(ordner, {"lastfall": 1, "richtung": [0, 0, -1]}))
        zusatz = mit - ohne
        voll = RHO * LAENGE * BREITE * HOEHE * G_MM_S2  # Gewicht des vollen Balkens in N
        assert np.allclose(zusatz[:2], 0.0, atol=1e-12)
        # Die Knoten am Lager tragen nichts bei (sie sind gesperrt): einige Prozent weniger.
        assert -voll <= zusatz[2] < -0.9 * voll

    def test_die_richtung_dreht_das_gewicht(self, ordner):
        ohne = self._kraft(self._aufbau(ordner, None))
        seitlich = self._kraft(self._aufbau(ordner, {"lastfall": 1, "richtung": [0, 1, 0]}))
        zusatz = seitlich - ohne
        assert zusatz[1] > 0.0 and abs(zusatz[2]) < 1e-12

    def test_die_beschleunigung_skaliert_linear(self, ordner):
        ohne = self._kraft(self._aufbau(ordner, None))
        a = self._kraft(self._aufbau(ordner, {"lastfall": 1, "richtung": [0, 0, -1]})) - ohne
        b = (
            self._kraft(
                self._aufbau(
                    ordner,
                    {"lastfall": 1, "richtung": [0, 0, -1], "beschleunigung_m_s2": 2 * 9.80665},
                )
            )
            - ohne
        )
        assert np.allclose(b, 2.0 * a, rtol=1e-12)

    def test_das_gewicht_haengt_von_der_dichte_ab(self, ordner):
        """Seit 13.11.2026 dichteabhängig (V rho); keine Näherungswarnung mehr."""
        aufbau = self._aufbau(ordner, {"lastfall": 1, "richtung": [0, 0, -1]})
        lf = aufbau.aufgabe.lastfaelle[0]
        assert lf.volumenlast is not None
        assert not any("Näherung" in t for t in aufbau.aufgabe.warnungen)
        halb = lf.kraft_bei(np.full(aufbau.aufgabe.gitter.nel, 0.5))
        assert np.allclose(halb - lf.einleitung_N, 0.5 * (lf.kraft_N - lf.einleitung_N))

    def test_ohne_schwerkraft_gibt_es_keine_warnung_dazu(self, ordner):
        aufbau = self._aufbau(ordner, None)
        assert "Schwerkraft" not in " ".join(aufbau.aufgabe.warnungen)

    def test_im_gedrehten_druckkoordinatensystem_dreht_die_richtung_mit(self, ordner):
        """Die Richtung steht in CAD-Koordinaten; der Balken liegt hier hochkant im Druck."""

        def kraft_mit(schwerkraft):
            daten = yaml.safe_load(_text(schwerkraft))
            daten["druck"]["druckrichtungen"][0]["ebene"]["normale"] = [0, 1, 0]
            (ordner / "lauf.yaml").write_text(yaml.safe_dump(daten), encoding="utf-8")
            aufbau = baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml"))
            return aufbau, aufbau.aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3).sum(axis=0)

        _, ohne = kraft_mit(None)
        aufbau, mit = kraft_mit({"lastfall": 1, "richtung": [0, 0, -1]})
        zusatz = mit - ohne
        soll = aufbau.system.richtung_hin([0, 0, -1])
        voll = RHO * LAENGE * BREITE * HOEHE * G_MM_S2
        assert np.dot(zusatz, soll) / np.linalg.norm(zusatz) == pytest.approx(1.0, abs=1e-9)
        assert 0.85 * voll < np.linalg.norm(zusatz) <= voll


class TestAmNetz:
    def test_das_netz_traegt_sein_tatsaechliches_gewicht(self, ordner):
        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (12, 4, 2))
        basis = baue_basis(knoten, tets, ordnung=2)
        (ordner / "lauf.yaml").write_text(
            _text({"lastfall": 1, "richtung": [0, 0, -1]}), encoding="utf-8"
        )
        konfiguration = lies_konfiguration(ordner / "lauf.yaml")
        aufbau = baue_aufgabe(konfiguration)
        _, lasten = randbedingungen_am_netz(konfiguration, aufbau.system, basis, 1.0)
        summe = np.array([lasten[1][i::3].sum() for i in range(3)])
        erwartet_z = -10.0 - RHO * LAENGE * BREITE * HOEHE * G_MM_S2
        assert summe[2] == pytest.approx(erwartet_z, rel=1e-9)
        assert summe[0] == pytest.approx(0.0, abs=1e-9)
