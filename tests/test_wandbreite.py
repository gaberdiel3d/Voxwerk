# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Mindestdicke aus Wandzahl und Wandbreite (docs/archiv/vorschlag_wandbreite.md).

Eingabe `druck.wandzahl` und `druck.wandbreite_mm` statt `min_durchmesser_xy_mm`:
d_druck = 2 * Wandzahl * Wandbreite. In der Optimierung gilt der groessere von
d_druck und der Rechenuntergrenze d_rechnen = 3 * Voxelkante.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
import yaml
from test_config import KONFIGURATION, MATERIAL, schreibe
from test_ui_pruefansicht import aufgabe as pruefaufgabe

from voxwerk.config import lies_konfiguration, schreibe_konfiguration_hash
from voxwerk.config.schreiben import als_daten, schreibe_konfiguration
from voxwerk.core import DruckerVorgaben, Gitter
from voxwerk.core.problem import (
    EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER,
    VOXELTEILER,
    herkunft_mindestdicke,
    knappheitshinweis,
    mindestdicke_aus_wand,
    rechenhinweis,
    wirksamer_mindestdurchmesser,
)
from voxwerk.design.stufen import r_xy_der_aufgabe, radius_aus_mindestdurchmesser
from voxwerk.ui.pruefansicht import pruefansicht

# --------------------------------------------------------------------------- #
# Umrechnung und wirksamer Wert
# --------------------------------------------------------------------------- #


def test_umrechnung_zwei_waende_045() -> None:
    assert mindestdicke_aus_wand(2, 0.45) == pytest.approx(1.8)
    assert mindestdicke_aus_wand(3, 0.45) == pytest.approx(2.7)


class TestWirksamer:
    def test_druck_bindet(self) -> None:
        w = wirksamer_mindestdurchmesser(3.0, 0.5)  # d_rechnen = 1,5
        assert w.bindet == "druck"
        assert w.wert == pytest.approx(3.0)
        assert w.d_druck == pytest.approx(3.0)
        assert w.d_rechnen == pytest.approx(1.5)

    def test_rechnen_bindet(self) -> None:
        w = wirksamer_mindestdurchmesser(1.8, 1.0)  # d_rechnen = 3
        assert w.bindet == "rechnen"
        assert w.wert == pytest.approx(3.0)

    def test_gleichstand_gilt_als_druck(self) -> None:
        w = wirksamer_mindestdurchmesser(1.8, 0.6)  # 3 * 0,6 = 1,7999999999999998
        assert w.bindet == "druck"
        assert w.wert == pytest.approx(1.8)

    def test_teiler_ist_drei(self) -> None:
        assert VOXELTEILER == 3.0

    @pytest.mark.parametrize("d, h", [(0.0, 1.0), (-1.0, 1.0), (1.0, 0.0), (float("nan"), 1.0)])
    def test_ungueltige_eingabe(self, d: float, h: float) -> None:
        with pytest.raises(ValueError, match="positiv"):
            wirksamer_mindestdurchmesser(d, h)


def test_filterradius_folgt_dem_groesseren_wert() -> None:
    a = pruefaufgabe()  # h = 1,0
    for d, erwartet in ((1.8, 3.0), (6.0, 6.0)):
        drucker = dataclasses.replace(a.drucker, min_durchmesser_xy_mm=d)
        r = r_xy_der_aufgabe(drucker, a.gitter.h_mm)
        assert r == pytest.approx(radius_aus_mindestdurchmesser(erwartet))


# --------------------------------------------------------------------------- #
# DruckerVorgaben
# --------------------------------------------------------------------------- #


class TestDruckerVorgaben:
    def test_ohne_wandfelder_wie_bisher(self) -> None:
        d = DruckerVorgaben(0.2, 45.0, 0.0, 3.0)
        assert d.wandzahl is None and d.wandbreite_mm is None

    def test_mit_wandfeldern(self) -> None:
        d = DruckerVorgaben(0.2, 45.0, 0.0, 1.8, wandzahl=2, wandbreite_mm=0.45)
        assert d.wandzahl == 2

    def test_widerspruch_zum_abgeleiteten_wert(self) -> None:
        with pytest.raises(ValueError, match="widersprüchlich"):
            DruckerVorgaben(0.2, 45.0, 0.0, 3.0, wandzahl=2, wandbreite_mm=0.45)

    def test_nur_ein_wandfeld(self) -> None:
        with pytest.raises(ValueError, match="zusammen"):
            DruckerVorgaben(0.2, 45.0, 0.0, 1.8, wandzahl=2)


# --------------------------------------------------------------------------- #
# Lesen
# --------------------------------------------------------------------------- #


@pytest.fixture
def ordner(tmp_path: Path) -> Path:
    (tmp_path / "materials").mkdir()
    (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    (tmp_path / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "bauteil.stl").write_text("", encoding="utf-8")
    return tmp_path


def _wand(daten: dict, zahl=2, breite=0.45) -> None:
    del daten["druck"]["min_durchmesser_xy_mm"]
    daten["druck"]["wandzahl"] = zahl
    daten["druck"]["wandbreite_mm"] = breite


class TestLesen:
    def test_bestehende_konfiguration_unveraendert(self, ordner: Path) -> None:
        k = lies_konfiguration(ordner / "lauf.yaml")
        assert k.drucker.min_durchmesser_xy_mm == 3.0
        assert k.drucker.wandzahl is None
        assert k.drucker.wandbreite_mm is None

    def test_wandzahl_und_breite_ergeben_die_mindestdicke(self, ordner: Path) -> None:
        k = lies_konfiguration(schreibe(ordner, _wand))
        assert k.drucker.min_durchmesser_xy_mm == pytest.approx(1.8)
        assert k.drucker.wandzahl == 2
        assert k.drucker.wandbreite_mm == pytest.approx(0.45)

    def test_ganzzahlige_gleitkommazahl_ist_erlaubt(self, ordner: Path) -> None:
        k = lies_konfiguration(schreibe(ordner, lambda d: _wand(d, zahl=3.0)))
        assert k.drucker.wandzahl == 3

    @pytest.mark.parametrize("zahl", [1, 0, -2])
    def test_wandzahl_unter_zwei_wird_abgelehnt(self, ordner: Path, zahl: int) -> None:
        with pytest.raises(ValueError, match="wandzahl") as fehler:
            lies_konfiguration(schreibe(ordner, lambda d: _wand(d, zahl=zahl)))
        if zahl == 1:
            assert "ein Strich trägt kaum" in str(fehler.value)

    @pytest.mark.parametrize("zahl", [2.5, "zwei", True])
    def test_wandzahl_nicht_ganzzahlig(self, ordner: Path, zahl) -> None:
        with pytest.raises(ValueError, match="wandzahl"):
            lies_konfiguration(schreibe(ordner, lambda d: _wand(d, zahl=zahl)))

    @pytest.mark.parametrize("breite", [0, -0.4])
    def test_wandbreite_nicht_positiv(self, ordner: Path, breite: float) -> None:
        with pytest.raises(ValueError, match="wandbreite_mm"):
            lies_konfiguration(schreibe(ordner, lambda d: _wand(d, breite=breite)))

    @pytest.mark.parametrize("feld", ["wandzahl", "wandbreite_mm"])
    def test_nur_eines_der_beiden_wandfelder(self, ordner: Path, feld: str) -> None:
        def aendere(d: dict) -> None:
            _wand(d)
            del d["druck"][feld]

        with pytest.raises(ValueError, match="wandzahl.*wandbreite_mm|wandbreite_mm.*wandzahl"):
            lies_konfiguration(schreibe(ordner, aendere))

    def test_beides_zugleich(self, ordner: Path) -> None:
        def aendere(d: dict) -> None:
            d["druck"]["wandzahl"] = 2
            d["druck"]["wandbreite_mm"] = 0.45

        with pytest.raises(ValueError, match="min_durchmesser_xy_mm") as fehler:
            lies_konfiguration(schreibe(ordner, aendere))
        assert "entweder" in str(fehler.value)

    def test_nur_ein_wandfeld_neben_min_durchmesser(self, ordner: Path) -> None:
        with pytest.raises(ValueError, match="gehören zusammen"):
            lies_konfiguration(
                schreibe(ordner, lambda d: d["druck"].__setitem__("wandzahl", 2)),
            )

    def test_keine_quelle(self, ordner: Path) -> None:
        with pytest.raises(ValueError, match="entweder"):
            lies_konfiguration(
                schreibe(ordner, lambda d: d["druck"].pop("min_durchmesser_xy_mm")),
            )

    def test_hinweis_bei_rechenuntergrenze_mit_zahlen(self, ordner: Path) -> None:
        k = lies_konfiguration(schreibe(ordner, _wand))  # d_druck 1,8, h = 1,0
        text = next(w for w in k.warnungen if "Druckbarkeit" in w)
        assert text == (
            "Die Druckbarkeit verlangt 1.8 mm, das Gitter löst erst 3 mm auf; es gilt 3 mm. "
            "Mit Voxelkante 0.45 mm gälte 1.8 mm."
        )

    def test_der_vorschlag_im_hinweis_loest_keinen_knappheitshinweis_aus(self) -> None:
        """Die genannte Voxelkante ist die Empfehlung d/4: Wer ihr folgt, bekommt weder den
        Rechen- noch den Knappheitshinweis (bei d/3 kaeme sonst gleich der naechste)."""
        d = 1.8
        h = d / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER
        assert f"Mit Voxelkante {h:.3g} mm" in (rechenhinweis(d, 1.0) or "")
        assert rechenhinweis(d, h) is None
        assert knappheitshinweis(d, h) is None

    def test_kein_hinweis_wenn_druck_bindet(self, ordner: Path) -> None:
        k = lies_konfiguration(schreibe(ordner, lambda d: _wand(d, zahl=4, breite=0.45)))
        assert not any("Druckbarkeit" in w for w in k.warnungen)  # 3,6 mm >= 3 mm

    def test_hash_der_kennung_sieht_die_neue_eingabe(self, ordner: Path) -> None:
        """Der Konfigurations-Hash deckt den Dateitext ab, also auch die Wandfelder."""
        a = schreibe_konfiguration_hash(schreibe(ordner, _wand))
        b = schreibe_konfiguration_hash(schreibe(ordner, lambda d: _wand(d, zahl=3)))
        assert a != b


# --------------------------------------------------------------------------- #
# Schreiben
# --------------------------------------------------------------------------- #


class TestSchreiben:
    def test_roundtrip_mit_wandfeldern(self, ordner: Path) -> None:
        k = lies_konfiguration(schreibe(ordner, _wand))
        daten = als_daten(k)
        assert "min_durchmesser_xy_mm" not in daten["druck"]
        assert daten["druck"]["wandzahl"] == 2
        assert daten["druck"]["wandbreite_mm"] == pytest.approx(0.45)
        ziel = schreibe_konfiguration(ordner / "zurueck.yaml", k)
        zurueck = lies_konfiguration(ziel)
        assert zurueck.drucker == k.drucker

    def test_min_durchmesser_bleibt_bei_diesem_feld(self, ordner: Path) -> None:
        k = lies_konfiguration(ordner / "lauf.yaml")
        daten = als_daten(k)
        assert daten["druck"]["min_durchmesser_xy_mm"] == 3
        assert "wandzahl" not in daten["druck"]
        assert "wandbreite_mm" not in daten["druck"]
        assert yaml.safe_dump(daten)  # bleibt gueltiges YAML


# --------------------------------------------------------------------------- #
# Bericht
# --------------------------------------------------------------------------- #


def _aufgabe_mit_wand(h: float = 1.0, zahl: int = 2, breite: float = 0.45):
    a = pruefaufgabe()
    drucker = DruckerVorgaben(
        0.2, 45.0, 0.0, mindestdicke_aus_wand(zahl, breite), wandzahl=zahl, wandbreite_mm=breite
    )
    return dataclasses.replace(
        a, gitter=Gitter(a.gitter.nelx, a.gitter.nely, a.gitter.nelz, h_mm=h), drucker=drucker
    )


class TestBericht:
    def _zeilen(self, bericht) -> dict[str, tuple[str, str]]:
        return {z.name: (z.wert, z.anmerkung) for a in bericht.abschnitte for z in a.zeilen}

    def test_nennt_beide_untergrenzen_und_was_bindet(self) -> None:
        zeilen = self._zeilen(pruefansicht(_aufgabe_mit_wand()))
        wert, text = zeilen["Mindestdicke Druck d_druck"]
        assert wert == "1.8 mm"
        assert "2 Wände je Seite" in text and "0.45" in text
        wert, text = zeilen["Rechenuntergrenze d_rechnen"]
        assert wert == "3 mm"
        wert, text = zeilen["wirksamer Mindestdurchmesser"]
        assert wert == "3 mm"
        assert "Rechenuntergrenze bindet" in text

    def test_voxelzeilen_nennen_empfehlung_und_rechenuntergrenze(self) -> None:
        """Empfohlen ist d/4 (Hinweisgrenze), gerechnet wird mit 3 * Voxelkante."""
        zeilen = self._zeilen(pruefansicht(_aufgabe_mit_wand(h=0.5)))  # d_druck = 1,8 mm
        wert, text = zeilen["größte sinnvolle Voxelgröße"]
        assert wert == f"{1.8 / EMPFOHLENE_VOXEL_JE_MINDESTDURCHMESSER:.3g} mm"  # 0.45 mm
        assert text.startswith("d_min / 4 (empfohlen);")
        wert, text = zeilen["Rechenuntergrenze d_rechnen"]
        assert wert == "1.5 mm"
        assert text.startswith(f"{VOXELTEILER:g} * Voxelkante 0.5 mm")

    def test_druck_bindet_im_bericht(self) -> None:
        zeilen = self._zeilen(pruefansicht(_aufgabe_mit_wand(h=0.5, zahl=3)))  # 2,7 > 1,5
        assert "Druckbarkeit bindet" in zeilen["wirksamer Mindestdurchmesser"][1]

    def test_filterradius_im_bericht_folgt_dem_wirksamen_wert(self) -> None:
        zeilen = self._zeilen(pruefansicht(_aufgabe_mit_wand()))
        assert zeilen["Filterradius R_xy"][0] == f"{radius_aus_mindestdurchmesser(3.0):.3g} mm"

    def test_direkte_eingabe_wird_als_solche_benannt(self) -> None:
        zeilen = self._zeilen(pruefansicht(pruefaufgabe()))
        assert "direkt eingegeben" in zeilen["Mindestdicke Druck d_druck"][1]

    def test_hinweis_steht_in_den_warnungen(self) -> None:
        bericht = pruefansicht(_aufgabe_mit_wand())
        assert any("Die Druckbarkeit verlangt 1.8 mm" in w for w in bericht.warnungen)


class TestHerkunftMindestdicke:
    """Herkunftstext von d_druck: nur Wandzahl und Wandbreite entscheiden (Aufraeumliste J3)."""

    def test_wand_gibt_wandtext(self) -> None:
        assert herkunft_mindestdicke(3, 0.45) == "3 Wände je Seite x 0.45 mm Wandbreite"

    def test_ohne_wand_gibt_direkt(self) -> None:
        assert herkunft_mindestdicke(None, None) == "direkt eingegeben (min_durchmesser_xy_mm)"
