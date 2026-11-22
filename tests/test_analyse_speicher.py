# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Schnellanalyse neben die Konfiguration schreiben und wieder lesen.

Der Lauf (`rechne`) liest sie für den Bericht: Schätzung, Diagramm und der Vergleich mit dem
Ergebnis des Laufs. Gehört sie nicht zur aktuellen Aufgabe (Schlüssel), wird sie nicht benutzt.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from voxwerk.analyse.ablauf import Analyseergebnis
from voxwerk.analyse.schnell import (
    Stuetzpunkt,
    bestimme_haltegrenze,
    haltegrenzen_je_sicherheit,
    sicherheitsraster,
    vorhergesagtes_r,
)
from voxwerk.analyse.speicher import analyse_pfad, lies_analyse, schreibe_analyse


def ergebnis(voll: float = 0.2, sicherheit: float = 2.0) -> Analyseergebnis:
    punkte = [Stuetzpunkt(r, (1.0 - r / 100.0) ** -0.7) for r in (40.0, 70.0, 85.0)]
    raster = sicherheitsraster(voll)
    return Analyseergebnis(
        haltegrenze=bestimme_haltegrenze(punkte, voll, sicherheit=sicherheit),
        auslastung_voll=voll,
        stuetzpunkte=tuple(punkte),
        voxelkante_mm=2.0,
        elemente=1000,
        sicherheit=sicherheit,
        sekunden=5.0,
        auslastung_voll_gitter_mm=1.5,
        sicherheiten=raster,
        grenzen=haltegrenzen_je_sicherheit(punkte, voll, raster),
        sicherheit_werkstoff=2.0,
        schluessel="abc123",
        erstellt="19.11.2026 10:15",
    )


class TestPfad:
    def test_neben_der_konfiguration(self):
        assert analyse_pfad(Path("/x/lauf.yaml")) == Path("/x/lauf.schnellanalyse.json")

    def test_auch_fuer_die_versteckte_datei_des_fensters(self):
        assert analyse_pfad(Path("/x/.oberflaeche.yaml")) == Path(
            "/x/.oberflaeche.schnellanalyse.json"
        )


class TestSchreibenUndLesen:
    def test_rundlauf_ist_gleich(self, tmp_path: Path):
        pfad = tmp_path / "a.schnellanalyse.json"
        e = ergebnis()
        schreibe_analyse(pfad, e)
        assert lies_analyse(pfad) == e

    def test_sonderfaelle_ueberleben_den_rundlauf(self, tmp_path: Path):
        pfad = tmp_path / "b.json"
        punkte = [Stuetzpunkt(40.0, 1.5), Stuetzpunkt(70.0, 2.5), Stuetzpunkt(85.0, None)]
        raster = sicherheitsraster(0.2)
        e = Analyseergebnis(
            haltegrenze=bestimme_haltegrenze(punkte, 0.2, sicherheit=2.0),
            auslastung_voll=0.2,
            stuetzpunkte=tuple(punkte),
            voxelkante_mm=2.0,
            elemente=1000,
            sicherheit=2.0,
            sekunden=5.0,
            auslastung_voll_gitter_mm=2.0,
            sicherheiten=raster,
            grenzen=haltegrenzen_je_sicherheit(punkte, 0.2, raster),
        )
        schreibe_analyse(pfad, e)
        gelesen = lies_analyse(pfad)
        assert gelesen == e and gelesen.stuetzpunkte[-1].r is None

    def test_die_datei_ist_lesbares_json_mit_version(self, tmp_path: Path):
        pfad = tmp_path / "c.json"
        schreibe_analyse(pfad, ergebnis())
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        assert daten["version"] == 2 and daten["schluessel"] == "abc123"

    def test_eine_alte_analyse_ohne_pruefung_der_lastknoten_wird_abgelehnt(self, tmp_path: Path):
        pfad = tmp_path / "alte_analyse.json"
        schreibe_analyse(pfad, ergebnis())
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        daten["version"] = 1
        pfad.write_text(json.dumps(daten), encoding="utf-8")
        with pytest.raises(ValueError, match="Lastanbindung.*erneut"):
            lies_analyse(pfad)

    def test_eine_fehlende_datei_gibt_eine_klare_meldung(self, tmp_path: Path):
        with pytest.raises(FileNotFoundError, match="Schnellanalyse"):
            lies_analyse(tmp_path / "gibt_es_nicht.json")

    def test_kaputtes_json_gibt_eine_klare_meldung(self, tmp_path: Path):
        pfad = tmp_path / "d.json"
        pfad.write_text("{kein json", encoding="utf-8")
        with pytest.raises(ValueError, match="Schnellanalyse"):
            lies_analyse(pfad)

    def test_eine_fremde_version_wird_abgelehnt(self, tmp_path: Path):
        pfad = tmp_path / "e.json"
        schreibe_analyse(pfad, ergebnis())
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        daten["version"] = 99
        pfad.write_text(json.dumps(daten), encoding="utf-8")
        with pytest.raises(ValueError, match="Version"):
            lies_analyse(pfad)

    def test_ein_fehlendes_feld_wird_benannt(self, tmp_path: Path):
        pfad = tmp_path / "f.json"
        schreibe_analyse(pfad, ergebnis())
        daten = json.loads(pfad.read_text(encoding="utf-8"))
        del daten["auslastung_voll"]
        pfad.write_text(json.dumps(daten), encoding="utf-8")
        with pytest.raises(ValueError, match="auslastung_voll"):
            lies_analyse(pfad)


class TestVorhergesagtesR:
    def punkte(self):
        return [Stuetzpunkt(r, (1.0 - r / 100.0) ** -0.7) for r in (40.0, 70.0, 85.0)]

    @pytest.mark.parametrize("reduktion", [50.0, 60.0, 75.0, 80.0])
    def test_folgt_der_potenzkurve_im_untersuchten_bereich(self, reduktion):
        erwartet = (1.0 - reduktion / 100.0) ** -0.7
        assert vorhergesagtes_r(self.punkte(), reduktion) == pytest.approx(erwartet, rel=0.01)

    def test_unter_dem_ersten_punkt_gilt_der_anker(self):
        """Bei 0 % Reduktion ist R genau 1; dazwischen eine Gerade in ln V gegen ln R."""
        r = vorhergesagtes_r(self.punkte(), 20.0)
        assert r is not None and 1.0 < r < (0.6**-0.7)

    def test_ueber_dem_letzten_punkt_gibt_es_keine_vorhersage(self):
        assert vorhergesagtes_r(self.punkte(), 90.0) is None

    def test_ungueltige_reduktion(self):
        with pytest.raises(ValueError, match="Reduktion"):
            vorhergesagtes_r(self.punkte(), 100.0)
