# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Aus Datenblattwerten Materialprofile machen.

Der Nutzer hat vierzehn technische Datenblaetter in einer Tabelle
zusammengetragen. `scripts/filamente_importieren.py` macht daraus
Profile; was die Datenblaetter nicht nennen, kommt aus der
Materialklasse und steht als solches im Profil.

**Was diese Tests festhalten:**

* Gemessene Werte kommen unveraendert an. Ein Importwerkzeug, das
  unterwegs rundet oder umrechnet, waere schlimmer als Abtippen.
* Eine unvollstaendige Zeile wird **uebersprungen und genannt**, nicht
  mit einem Ersatzwert gefuellt (Polymaker PolyLite PLA nennt keinen
  Z-Modul).
* Jedes Profil sagt, was gemessen und was angesetzt ist.
* Die erzeugten Dateien sind wieder lesbar -- sonst entsteht ein
  Ordner voller Dateien, die das eigene Programm ablehnt.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]

_pfad = WURZEL / "scripts" / "filamente_importieren.py"
_spec = importlib.util.spec_from_file_location("filamente_importieren", _pfad)
assert _spec is not None and _spec.loader is not None
importieren = importlib.util.module_from_spec(_spec)
sys.modules["filamente_importieren"] = importieren
_spec.loader.exec_module(importieren)

from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402
from voxwerk.config.material import lies_profil  # noqa: E402
from voxwerk.config.profile import liste_profilnamen  # noqa: E402

KOPF = (
    "Filament Kategorie / Material Sorte,Hersteller & Filament Name,Dichte [g/cm³],"
    "Young's modulus X-Y [MPa],Young's modulus Z [MPa],Tensile strength X-Y [MPa],"
    "Tensile strength Z [MPa]\n"
)
ZEILE = "PLA High Speed / Basic,Bambu PLA Basic,1.240,2580.00,2060.00,35.00,31.00\n"
OHNE_MODUL = "PLA Standard,Polymaker PolyLite PLA,1.205,2636.00,,46.60,43.50\n"


@pytest.fixture
def tabelle(tmp_path: Path) -> Path:
    pfad = tmp_path / "filamente.csv"
    pfad.write_text(KOPF + ZEILE + OHNE_MODUL, encoding="utf-8")
    return pfad


class TestDasLesen:
    def test_jede_zeile_mit_namen_kommt_an(self, tabelle: Path):
        assert len(importieren.lies_tabelle(tabelle)) == 2

    def test_die_werte_stehen_richtig_da(self, tabelle: Path):
        zeile = importieren.lies_tabelle(tabelle)[0]
        assert zeile.name == "Bambu PLA Basic"
        assert zeile.E1_MPa == pytest.approx(2580.0)
        assert zeile.Zt_MPa == pytest.approx(31.0)

    def test_ein_leeres_feld_wird_zu_none_und_nicht_zu_null(self, tabelle: Path):
        """Null wäre eine Zahl und ginge als Messwert durch."""
        assert importieren.lies_tabelle(tabelle)[1].E3_MPa is None

    def test_eine_fehlende_spalte_wird_gemeldet(self, tmp_path: Path):
        """Lieber hier abbrechen als dreizehn Profile mit Lücken."""
        pfad = tmp_path / "halb.csv"
        pfad.write_text("Hersteller & Filament Name\nBambu PLA Basic\n", encoding="utf-8")
        with pytest.raises(ValueError, match="fehlen die Spalten"):
            importieren.lies_tabelle(pfad)

    def test_der_dateiname_folgt_dem_produktnamen(self, tabelle: Path):
        assert importieren.lies_tabelle(tabelle)[0].dateiname == "bambu_pla_basic"

    def test_auch_ein_pluszeichen_wird_lesbar(self):
        zeile = importieren.Zeile(
            kategorie="PLA Tough / Pro",
            name="Bambu PLA Tough+",
            dichte_g_cm3=1.21,
            E1_MPa=1860.0,
            E3_MPa=1920.0,
            Xt_MPa=34.9,
            Zt_MPa=20.9,
        )
        assert zeile.dateiname == "bambu_pla_tough_plus"


class TestDasProfil:
    def test_die_gemessenen_werte_kommen_unveraendert_an(self, tabelle: Path):
        profil = importieren.baue_profil(importieren.lies_tabelle(tabelle)[0], "dem Datenblatt")
        assert profil.steifigkeit.E1_MPa == pytest.approx(2580.0)
        assert profil.steifigkeit.E3_MPa == pytest.approx(2060.0)
        assert profil.festigkeit.Xt_MPa == pytest.approx(35.0)
        assert profil.festigkeit.Zt_MPa == pytest.approx(31.0)
        assert profil.dichte_t_mm3 == pytest.approx(1.24e-9)

    def test_die_angesetzten_werte_sind_konservativ(self, tabelle: Path):
        profil = importieren.baue_profil(importieren.lies_tabelle(tabelle)[0], "dem Datenblatt")
        assert profil.festigkeit.Xc_MPa == pytest.approx(profil.festigkeit.Xt_MPa)
        assert profil.festigkeit.Zc_MPa == pytest.approx(profil.festigkeit.Zt_MPa)
        assert profil.festigkeit.S_MPa < profil.festigkeit.Zt_MPa

    def test_die_datenqualitaet_ist_die_niedrigste(self, tabelle: Path):
        """1 heißt "Datenblatt oder Beispiel" -- mehr ist es nicht."""
        profil = importieren.baue_profil(importieren.lies_tabelle(tabelle)[0], "dem Datenblatt")
        assert profil.datenqualitaet == 1

    def test_das_probenprofil_nennt_die_herkunft(self, tabelle: Path):
        profil = importieren.baue_profil(importieren.lies_tabelle(tabelle)[0], "dem Datenblatt")
        assert "nach Klasse PLA angesetzt" in profil.probenprofil
        assert "dem Datenblatt" in profil.probenprofil

    def test_eine_zeile_ohne_modul_wird_abgelehnt(self, tabelle: Path):
        """Polymaker PolyLite PLA nennt keinen Z-Modul. Ihn zu raten
        hieße, eine Steifigkeit zu erfinden."""
        with pytest.raises(ValueError, match="E3"):
            importieren.baue_profil(importieren.lies_tabelle(tabelle)[1], "dem Datenblatt")

    def test_eine_unbekannte_kategorie_wird_abgelehnt(self):
        zeile = importieren.Zeile(
            kategorie="Nylon",
            name="Irgendein Nylon",
            dichte_g_cm3=1.1,
            E1_MPa=2000.0,
            E3_MPa=1800.0,
            Xt_MPa=40.0,
            Zt_MPa=25.0,
        )
        with pytest.raises(ValueError, match="keiner Materialklasse"):
            importieren.baue_profil(zeile, "dem Datenblatt")

    def test_jede_kategorie_der_tabelle_ist_zugeordnet(self):
        """Sonst fiele beim nächsten Import stillschweigend eine Zeile
        heraus."""
        echte = importieren.lies_tabelle(WURZEL / "daten" / "filamente_datenblaetter.csv")
        offen = {z.kategorie for z in echte} - set(importieren.KATEGORIEN)
        assert not offen, f"Nicht zugeordnet: {offen}"


class TestDieGeschriebenenProfile:
    def test_der_lauf_schreibt_lesbare_dateien(self, tabelle: Path, tmp_path: Path, capsys):
        ziel = tmp_path / "materials"
        ziel.mkdir()
        importieren.main([str(tabelle), "--ordner", str(ziel), "--schreiben"])

        geschrieben = sorted(p.name for p in ziel.glob("*.yaml"))
        assert geschrieben == ["bambu_pla_basic.yaml"]
        profil = lies_profil(ziel / "bambu_pla_basic.yaml")
        assert profil.name == "Bambu PLA Basic"

    def test_ohne_schalter_wird_nichts_geschrieben(self, tabelle: Path, tmp_path: Path, capsys):
        ziel = tmp_path / "materials"
        ziel.mkdir()
        importieren.main([str(tabelle), "--ordner", str(ziel)])
        assert list(ziel.glob("*.yaml")) == []

    def test_die_uebersprungene_zeile_wird_genannt(self, tabelle: Path, tmp_path: Path, capsys):
        """Still zu überspringen wäre das Schlimmste: Der Nutzer zählt
        vierzehn Zeilen und findet dreizehn Dateien."""
        ziel = tmp_path / "materials"
        ziel.mkdir()
        importieren.main([str(tabelle), "--ordner", str(ziel), "--schreiben"])
        ausgabe = capsys.readouterr().out
        assert "UEBERSPRUNGEN" in ausgabe
        assert "PolyLite" in ausgabe


class TestDieMitgeliefertenProfile:
    """Die Dateien, die im Ordner `materials/` liegen."""

    def test_jedes_laesst_sich_lesen(self):
        ordner = mitgelieferte_profile()
        namen = liste_profilnamen(ordner)
        assert len(namen) >= 13
        for name in namen:
            lies_profil(ordner / f"{name}.yaml")

    def test_jedes_sagt_seine_datenqualitaet_und_herkunft(self):
        """Ein Profil ohne Herkunft ist in einem halben Jahr nicht mehr
        einzuordnen."""
        ordner = mitgelieferte_profile()
        for name in liste_profilnamen(ordner):
            profil = lies_profil(ordner / f"{name}.yaml")
            assert profil.datenqualitaet in (1, 2, 3)
            if name != "pla_basic":
                assert profil.probenprofil.strip(), name


class TestDieKategorien:
    """Der Nutzer: "Alle Materialien sollten unter Hersteller, Material
    und Materialname kategorisiert werden koennen."
    """

    def test_der_hersteller_kommt_aus_dem_produktnamen(self, tabelle: Path):
        profil = importieren.baue_profil(importieren.lies_tabelle(tabelle)[0], "dem Datenblatt")
        assert profil.hersteller == "Bambu"

    def test_auch_bei_mehrteiligen_namen(self):
        zeile = importieren.Zeile(
            kategorie="PET-CF",
            name="Polymaker Fiberon PET-CF17",
            dichte_g_cm3=1.34,
            E1_MPa=5481.0,
            E3_MPa=3568.8,
            Xt_MPa=65.9,
            Zt_MPa=27.9,
        )
        assert zeile.hersteller == "Polymaker"

    def test_ein_fasertyp_bekommt_keine_klasse_aber_die_schaetzung(self):
        """CF und GF sind keine Klasse (Nutzer, 11.11.2026): Die fehlenden Werte kommen aus den
        Datenblattwerten, nicht aus einem Satz je Klasse."""
        zeile = importieren.Zeile(
            kategorie="PET-CF",
            name="Polymaker Fiberon PET-CF17",
            dichte_g_cm3=1.34,
            E1_MPa=5481.0,
            E3_MPa=3568.8,
            Xt_MPa=65.9,
            Zt_MPa=27.9,
        )
        profil = importieren.baue_profil(zeile, "dem Datenblatt")
        assert profil.klasse == ""
        assert profil.steifigkeit.nu12 == pytest.approx(0.35)
        assert profil.festigkeit.S_MPa == pytest.approx(0.5 * 27.9)
        assert "Annahme" in profil.probenprofil

    def test_die_klasse_steht_im_profil(self, tabelle: Path):
        profil = importieren.baue_profil(importieren.lies_tabelle(tabelle)[0], "dem Datenblatt")
        assert profil.klasse == "PLA"

    def test_sie_ueberstehen_den_weg_durch_die_datei(self, tabelle: Path, tmp_path: Path):
        ziel = tmp_path / "materials"
        ziel.mkdir()
        importieren.main([str(tabelle), "--ordner", str(ziel), "--schreiben"])
        profil = lies_profil(ziel / "bambu_pla_basic.yaml")
        assert (profil.hersteller, profil.klasse) == ("Bambu", "PLA")

    def test_die_mitgelieferten_profile_sind_zugeordnet(self):
        """Bis auf das handgepflegte `pla_basic`, das aelter ist."""
        ordner = mitgelieferte_profile()
        ohne = [
            name
            for name in liste_profilnamen(ordner)
            if name != "pla_basic" and not lies_profil(ordner / f"{name}.yaml").hersteller
        ]
        assert not ohne, f"Ohne Hersteller: {ohne}"
