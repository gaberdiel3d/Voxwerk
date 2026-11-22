# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine Kraft auf einer Fläche, deren Rand am Lager liegt (Nutzer, 16.11.2026).

Der Fall ist alltäglich: Eine Last wirkt auf eine Fläche mit Bohrungen, und die Bohrungen sind das
Lager (Schrauben). Die Randknoten der Bohrung gehören dann zur Kraftfläche **und** zum Lager. Bis
zum 16.11.2026 brach der Aufbau dort ab („greift an gesperrten Freiheitsgraden an“). Jetzt tragen
diese Knoten nichts: Ihre Last läuft ohnehin ins Lager. Die übrigen Knoten übernehmen sie,
sodass die Gesamtkraft so bleibt, wie der Nutzer sie angegeben hat. Eine Warnung nennt den
Anteil. Liegt die ganze Kraftfläche am Lager, gibt es nichts zu verteilen: Das bleibt ein Fehler.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

trimesh = pytest.importorskip("trimesh")

from test_aufbau import (  # noqa: E402
    LOCH_LINKS,
    LOCH_RADIUS,
    LOCH_RECHTS,
    MATERIAL,
    PLATTE,
    baue_platte,
    konfigurationstext,
)

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402


def _zylinder(mitte: tuple[float, float]) -> dict:
    return {
        "zylinder": {
            "mittelpunkt_mm": [*mitte, PLATTE[2] / 2],
            "achse": [0, 0, 1],
            "radius_mm": LOCH_RADIUS,
            "laenge_mm": PLATTE[2],
        }
    }


OBERSEITE = {"ebene": {"punkt_mm": [0, 0, PLATTE[2]], "normale": [0, 0, 1]}}


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    ordner = tmp_path_factory.mktemp("kraft_am_lager")
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    baue_platte().export(str(ordner / "platte.stl"))
    return ordner


def _baue(ordner: Path, name: str, **ersetzungen):
    datei = ordner / f"{name}.yaml"
    datei.write_text(konfigurationstext(**ersetzungen), encoding="utf-8")
    return baue_aufgabe(lies_konfiguration(datei))


def _bohrung_als_lager_last_auf_der_oberseite(ordner: Path, name: str, **extra):
    lager = [{"name": "loch_links", "auswahl": _zylinder(LOCH_LINKS)}]
    kraefte = [{"name": "last_oben", "lastfall": 1, "auswahl": OBERSEITE, "kraft_N": [0, 0, -80]}]
    return _baue(ordner, name, lager=lager, kraefte=kraefte, **extra)


class TestKraftAmLagerrand:
    def test_der_aufbau_bricht_nicht_ab(self, ordner: Path) -> None:
        aufbau = _bohrung_als_lager_last_auf_der_oberseite(ordner, "rand")
        assert aufbau.aufgabe.lastfaelle

    def test_an_gesperrten_freiheitsgraden_steht_keine_kraft(self, ordner: Path) -> None:
        aufgabe = _bohrung_als_lager_last_auf_der_oberseite(ordner, "rand").aufgabe
        kraft = aufgabe.lastfaelle[0].kraft_N
        assert np.all(kraft[aufgabe.gesperrte_dofs] == 0.0)

    def test_die_gesamtkraft_bleibt_wie_angegeben(self, ordner: Path) -> None:
        aufgabe = _bohrung_als_lager_last_auf_der_oberseite(ordner, "rand").aufgabe
        summe = aufgabe.lastfaelle[0].kraft_N.reshape(-1, 3).sum(axis=0)
        assert summe == pytest.approx([0.0, 0.0, -80.0], abs=1e-9)

    def test_eine_warnung_nennt_kraft_und_anteil(self, ordner: Path) -> None:
        aufbau = _bohrung_als_lager_last_auf_der_oberseite(ordner, "rand")
        texte = [w for w in aufbau.warnungen if "last_oben" in w and "Lager" in w]
        assert len(texte) == 1, aufbau.warnungen
        assert "Knoten" in texte[0] and "%" in texte[0]

    def test_ohne_ueberschneidung_gibt_es_keine_warnung(self, ordner: Path) -> None:
        aufbau = _baue(ordner, "getrennt")  # Standard: Last im anderen Loch
        assert not [w for w in aufbau.warnungen if "am Lager" in w], aufbau.warnungen


class TestGanzAmLager:
    def test_liegt_die_ganze_flaeche_am_lager_ist_das_ein_fehler(self, ordner: Path) -> None:
        lager = [{"name": "loch", "auswahl": _zylinder(LOCH_RECHTS)}]
        kraefte = [
            {
                "name": "last_im_lager",
                "lastfall": 1,
                "auswahl": _zylinder(LOCH_RECHTS),
                "kraft_N": [0, -80, 0],
            }
        ]
        with pytest.raises(ValueError, match="last_im_lager.*ganz am Lager"):
            _baue(ordner, "ganz", lager=lager, kraefte=kraefte)


class TestTeilweiseGesperrt:
    def test_sperrt_das_lager_nur_x_bleibt_die_z_kraft_am_rand(self, ordner: Path) -> None:
        """Gesperrt wird je Freiheitsgrad: Eine Kraft in z an einem nur in x gesperrten Knoten
        läuft nicht ins Lager."""
        lager = [
            {"name": "loch_links", "auswahl": _zylinder(LOCH_LINKS)},
            {"name": "loch_rechts_x", "auswahl": _zylinder(LOCH_RECHTS), "richtungen": ["x"]},
        ]
        kraefte = [
            {"name": "last_oben", "lastfall": 1, "auswahl": OBERSEITE, "kraft_N": [0, 0, -80]}
        ]
        aufbau = _baue(ordner, "nur_x", lager=lager, kraefte=kraefte)
        aufgabe = aufbau.aufgabe
        # Am rechten Loch ist nur x gesperrt: Dort ist die z-Kraft noch da.
        kraft = aufgabe.lastfaelle[0].kraft_N
        gesperrt = set(aufgabe.gesperrte_dofs.tolist())
        nur_x = np.array([d for d in gesperrt if d % 3 == 0 and d + 2 not in gesperrt])
        assert nur_x.size > 0
        assert np.any(kraft[nur_x + 2] != 0.0)
        # Die Warnung betrifft nur das voll gesperrte linke Loch, das rechte trägt nichts bei
        ohne_rechts = _bohrung_als_lager_last_auf_der_oberseite(ordner, "nur_links")
        a = [w for w in aufbau.warnungen if "am Lager" in w]
        b = [w for w in ohne_rechts.warnungen if "am Lager" in w]
        assert a == b and len(a) == 1, (a, b)
        summe = kraft.reshape(-1, 3).sum(axis=0)
        assert summe == pytest.approx([0.0, 0.0, -80.0], abs=1e-9)


def test_die_konfiguration_der_tests_ist_gueltig_yaml(ordner: Path) -> None:
    """Absicherung der Hilfe: Sie schreibt wirklich lesbares YAML."""
    text = konfigurationstext(lager=[{"name": "x", "auswahl": _zylinder(LOCH_LINKS)}])
    assert yaml.safe_load(text)["lager"][0]["name"] == "x"
