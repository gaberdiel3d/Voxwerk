# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Konfigurationsdatei schreiben.

Konzept, gleich zu Anfang: "Die Konfigurationsdatei mit Versionsnummer ist
das Dateiformat, die spaetere GUI schreibt und liest sie nur." Und im
Abschnitt "Oberflaeche": "Die GUI schreibt und liest nur die
Konfigurationsdatei."

Gelesen wurde sie seit M1. **Geschrieben nie** -- die Dateien sind bisher von
Hand entstanden. Fuer M8 ist der Schreiber keine Bequemlichkeit, sondern die
einzige Art, wie die Oberflaeche ueberhaupt etwas festhaelt.

**Die Probe ist das Hin und Zurueck.** Eine Konfiguration schreiben und
wieder lesen muss dieselben Werte ergeben. Das faengt genau den Fehler, den
ein Schreiber macht: ein Feld zu vergessen. Ein Test, der nur prueft, ob die
Datei gueltiges YAML ist, waere auch dann gruen, wenn die halben Lager
fehlten.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from voxwerk.config.lesen import lies_konfiguration, mitgelieferte_profile
from voxwerk.config.schreiben import als_yaml, schreibe_konfiguration

WURZEL = Path(__file__).resolve().parents[1]
BEISPIEL = WURZEL / "examples" / "test1_kragarm.yaml"


@pytest.fixture
def gelesen():
    return lies_konfiguration(BEISPIEL)


def gleich(a, b) -> bool:
    """Vergleicht Auswahlwerte -- darin stecken numpy-Felder.

    Ein schlichtes `==` wirft bei Feldern "truth value is ambiguous"; der
    Vergleich muss sie einzeln nehmen.
    """
    if isinstance(a, dict):
        return isinstance(b, dict) and a.keys() == b.keys() and all(gleich(a[k], b[k]) for k in a)
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        return bool(np.allclose(np.asarray(a, dtype=float), np.asarray(b, dtype=float)))
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(gleich(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, float) or isinstance(b, float):
        return float(a) == pytest.approx(float(b))
    return bool(a == b)


def hin_und_zurueck(konfiguration, tmp_path: Path):
    """Schreibt die Konfiguration und liest sie wieder."""
    ziel = tmp_path / "lauf.yaml"
    schreibe_konfiguration(ziel, konfiguration)
    # Die Geometriedatei muss daneben liegen, sonst findet der Leser sie nicht.
    (tmp_path / "materials").mkdir(exist_ok=True)
    (tmp_path / "materials" / "pla_basic.yaml").write_text(
        (mitgelieferte_profile() / "pla_basic.yaml").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    return lies_konfiguration(ziel)


class TestHinUndZurueck:
    """Jedes Feld muss die Runde ueberstehen."""

    def test_die_einfachen_felder(self, gelesen, tmp_path):
        zurueck = hin_und_zurueck(gelesen, tmp_path)
        assert zurueck.version == gelesen.version
        assert zurueck.bauraum_datei.name == gelesen.bauraum_datei.name
        assert zurueck.voxelgroesse_mm == pytest.approx(gelesen.voxelgroesse_mm)
        assert zurueck.richtung_wahl == gelesen.richtung_wahl

    def test_der_drucker(self, gelesen, tmp_path):
        a, b = gelesen.drucker, hin_und_zurueck(gelesen, tmp_path).drucker
        assert b.schichthoehe_mm == pytest.approx(a.schichthoehe_mm)
        assert b.ueberhangwinkel_grad == pytest.approx(a.ueberhangwinkel_grad)
        assert b.bruecken_laenge_mm == pytest.approx(a.bruecken_laenge_mm)
        assert b.min_durchmesser_xy_mm == pytest.approx(a.min_durchmesser_xy_mm)

    def test_das_material_bleibt_dasselbe_profil(self, gelesen, tmp_path):
        """Der **Dateiname** muss erhalten bleiben, nicht der Anzeigename.

        In der Datei steht `material: pla_basic`, im Profil `name: PLA
        Basic`. Wer den Anzeigenamen zurueckschreibt, erzeugt eine
        Konfiguration, die sich nicht mehr lesen laesst.
        """
        zurueck = hin_und_zurueck(gelesen, tmp_path)
        assert zurueck.material.name == gelesen.material.name
        assert "material: pla_basic" in als_yaml(gelesen)

    def test_das_ziel(self, gelesen, tmp_path):
        a, b = gelesen.ziel, hin_und_zurueck(gelesen, tmp_path).ziel
        assert b.einheit == a.einheit
        assert b.wert == pytest.approx(a.wert)

    def test_die_bettflaechen(self, gelesen, tmp_path):
        zurueck = hin_und_zurueck(gelesen, tmp_path)
        assert len(zurueck.bettflaechen) == len(gelesen.bettflaechen)
        for a, b in zip(gelesen.bettflaechen, zurueck.bettflaechen, strict=True):
            assert b.name == a.name
            assert np.allclose(b.punkt_mm, a.punkt_mm)
            assert np.allclose(b.normale, a.normale)

    def test_die_lager(self, gelesen, tmp_path):
        zurueck = hin_und_zurueck(gelesen, tmp_path)
        assert len(zurueck.lager) == len(gelesen.lager)
        for a, b in zip(gelesen.lager, zurueck.lager, strict=True):
            assert b.name == a.name
            assert b.auswahl.art == a.auswahl.art
            assert gleich(b.auswahl.werte, a.auswahl.werte)

    def test_die_kraefte(self, gelesen, tmp_path):
        zurueck = hin_und_zurueck(gelesen, tmp_path)
        assert len(zurueck.kraefte) == len(gelesen.kraefte)
        for a, b in zip(gelesen.kraefte, zurueck.kraefte, strict=True):
            assert b.name == a.name
            assert b.lastfall == a.lastfall
            assert np.allclose(b.kraft_N, a.kraft_N)
            assert np.allclose(b.moment_Nmm, a.moment_Nmm)
            assert gleich(b.auswahl.werte, a.auswahl.werte)

    def test_die_geschuetzten_bereiche(self, gelesen, tmp_path):
        zurueck = hin_und_zurueck(gelesen, tmp_path)
        assert len(zurueck.geschuetzt) == len(gelesen.geschuetzt)
        for a, b in zip(gelesen.geschuetzt, zurueck.geschuetzt, strict=True):
            assert b.name == a.name
            assert gleich(b.auswahl.werte, a.auswahl.werte)

    def test_zweimal_schreiben_ergibt_denselben_text(self, gelesen, tmp_path):
        """Sonst sieht jede Speicherung im Versionsverlauf nach einer
        Aenderung aus, auch wenn sich nichts geaendert hat."""
        erst = als_yaml(gelesen)
        wieder = als_yaml(hin_und_zurueck(gelesen, tmp_path))
        assert erst == wieder


class TestDerTextIstLesbar:
    """Die Datei ist auch fuer Menschen gedacht -- sie ist das Dateiformat."""

    def test_die_version_steht_oben(self, gelesen):
        assert als_yaml(gelesen).startswith("version:")

    def test_die_abschnitte_stehen_in_der_reihenfolge_des_konzepts(self, gelesen):
        text = als_yaml(gelesen)
        reihenfolge = [
            "version:",
            "bauraum:",
            "druck:",
            "material:",
            "voxelgroesse_mm:",
            "ziel:",
            "lager:",
            "kraefte:",
            "geschuetzt:",
        ]
        orte = [text.index(s) for s in reihenfolge]
        assert orte == sorted(orte), "die Abschnitte stehen durcheinander"

    def test_keine_python_eigenheiten_im_text(self, gelesen):
        """Kein `!!python/object` und keine numpy-Reste -- die Datei muss
        sich mit jedem YAML-Leser oeffnen lassen."""
        text = als_yaml(gelesen)
        assert "!!python" not in text
        assert "numpy" not in text
        assert "ndarray" not in text

    def test_umlaute_bleiben_umlaute(self, gelesen, tmp_path):
        """`allow_unicode`, sonst steht da \\u00e4 statt a-Umlaut."""
        ziel = tmp_path / "lauf.yaml"
        geaendert = _mit_namen(gelesen, "Lager außen (Fläche)")
        schreibe_konfiguration(ziel, geaendert)
        assert "\\u" not in ziel.read_text(encoding="utf-8")


def _mit_namen(konfiguration, name: str):
    """Dieselbe Konfiguration mit umbenanntem erstem Lager."""
    from dataclasses import replace

    lager = (replace(konfiguration.lager[0], name=name), *konfiguration.lager[1:])
    return replace(konfiguration, lager=lager)


class TestSchreiben:
    def test_die_datei_entsteht_und_der_pfad_kommt_zurueck(self, gelesen, tmp_path):
        ziel = schreibe_konfiguration(tmp_path / "tief" / "lauf.yaml", gelesen)
        assert ziel.is_file()
        assert ziel.name == "lauf.yaml"

    def test_eine_bestehende_datei_wird_ersetzt(self, gelesen, tmp_path):
        ziel = tmp_path / "lauf.yaml"
        ziel.write_text("alt", encoding="utf-8")
        schreibe_konfiguration(ziel, gelesen)
        assert "alt" not in ziel.read_text(encoding="utf-8")
