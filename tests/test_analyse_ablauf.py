# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schnellanalyse: der Ablauf mit echten Kurzläufen an einem kleinen Quader.

Wie in `test_projekt.py` ein Quader statt des echten Teils: Geprüft wird der **Weg**, nicht die
Geometrie. Die Rechnung der Kurve steht in `test_analyse_schnell.py`.
"""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.analyse.ablauf import (  # noqa: E402
    Kurzlaufplan,
    analysiere,
    waehle_voxelkante,
)
from voxwerk.config.lesen import lies_konfiguration, mitgelieferte_profile  # noqa: E402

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
geschuetzt:
  - name: lastplatte
    auswahl:
      quader: {unten_mm: [21, 0, 0], oben_mm: [24, 12, 6]}
  - name: steg_zum_lager
    auswahl:
      quader: {unten_mm: [0, 4, 2], oben_mm: [24, 8, 4]}
experte: {}
"""

# Ein winziger Plan, damit der Test Sekunden braucht (der echte steht in `Kurzlaufplan()`).
KLEIN = Kurzlaufplan(iterationen=16, strafexponent_alle=2, beta_alle=4)


@pytest.fixture
def datei(tmp_path: Path) -> Path:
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


class TestVoxelkante:
    def test_aus_volumen_und_elementzahl(self):
        # 8.000 mm^3 durch 1.000 Elemente: Kante 2 mm
        assert waehle_voxelkante(8000.0, 0.5, 1000) == pytest.approx(2.0)

    def test_nie_feiner_als_die_kante_des_nutzers(self):
        assert waehle_voxelkante(8000.0, 2.0, 100_000) == pytest.approx(2.0)

    def test_ungueltige_eingaben(self):
        with pytest.raises(ValueError, match="Volumen"):
            waehle_voxelkante(0.0, 1.0, 1000)
        with pytest.raises(ValueError, match="Elementzahl"):
            waehle_voxelkante(8000.0, 1.0, 0)
        with pytest.raises(ValueError, match="Voxelkante"):
            waehle_voxelkante(8000.0, -1.0, 1000)


class TestAnalysiere:
    def test_ohne_schutzzone_bleibt_die_last_am_material(self, datei: Path):
        """Bis 24.11.2026 riss hier bei 60 % die Last vom Material ab (ValueError "Lastknoten ...
        Materialelement"). Seit dem 25.11.2026 sind die Elemente an jedem Lastknoten fest
        (`schuetze_lasteinleitung`); die Analyse laeuft durch."""
        konfiguration = replace(lies_konfiguration(datei), geschuetzt=())
        try:
            analysiere(
                konfiguration,
                sicherheit=1.0,
                ziel_elemente=200,
                reduktionen=(30.0, 60.0),
                plan=KLEIN,
            )
        except ValueError as fehler:  # andere Gruende (zu wenige Stuetzpunkte) sind hier erlaubt
            assert "Materialelement" not in str(fehler)

    def test_liefert_stuetzpunkte_auslastung_und_urteil(self, datei: Path):
        meldungen: list[str] = []
        erg = analysiere(
            lies_konfiguration(datei),
            sicherheit=1.0,
            ziel_elemente=200,
            reduktionen=(30.0, 60.0, 80.0),
            plan=KLEIN,
            melde=meldungen.append,
        )
        assert erg.auslastung_voll > 0.0
        assert len([p for p in erg.stuetzpunkte if p.r is not None]) >= 2
        assert erg.haltegrenze.urteil in {
            "grenze",
            "mindestens",
            "zerfall",
            "flach",
            "voll_zu_hoch",
        }
        assert erg.voxelkante_mm >= 2.0 and erg.elemente > 0 and erg.sekunden > 0.0
        assert any("Auslastung des vollen" in m for m in meldungen)
        assert all(0.0 < p.reduktion_prozent < 100.0 for p in erg.stuetzpunkte)

    def test_die_festigkeit_sieht_das_feld_zur_schwelle(self, datei: Path, monkeypatch):
        """Durchsicht 28.11.2026: Die Schwelle der Fertigstellung gehört zum geglätteten Feld;
        geprüft wurde am rohen (am Fontblock 5,2 % der Elemente verschieden)."""
        import numpy as np

        from voxwerk.postprocess import fertigstellen as modul_netz
        from voxwerk.strength import pruefung as modul_fest

        gesehen: list = []
        echt_netz, echt_fest = modul_netz.fertiges_netz, modul_fest.pruefe_festigkeit

        def netz(*a, **k):
            gesehen.append(("netz", echt_netz(*a, **k)))
            return gesehen[-1][1]

        def fest(aufgabe, dichte, *a, **k):
            gesehen.append(("fest", np.array(dichte, copy=True)))
            return echt_fest(aufgabe, dichte, *a, **k)

        monkeypatch.setattr(modul_netz, "fertiges_netz", netz)
        monkeypatch.setattr(modul_fest, "pruefe_festigkeit", fest)
        try:
            analysiere(
                lies_konfiguration(datei),
                sicherheit=1.0,
                ziel_elemente=200,
                reduktionen=(30.0, 60.0),
                plan=KLEIN,
            )
        except ValueError:
            pass  # zu wenige Stützpunkte; geprüft wird nur, was die Festigkeit sah
        paare = [
            (gesehen[i][1], gesehen[i + 1][1])
            for i in range(len(gesehen) - 1)
            if gesehen[i][0] == "netz" and gesehen[i + 1][0] == "fest"
        ]
        assert paare
        for fertig, dichte in paare:
            assert np.array_equal(dichte, fertig.feld)

    def test_der_sicherheitsfaktor_hat_die_voreinstellung_zwei(self, datei: Path):
        from voxwerk.analyse.ablauf import SICHERHEIT_STANDARD

        assert SICHERHEIT_STANDARD == 2.0
        erg = analysiere(
            lies_konfiguration(datei), ziel_elemente=200, reduktionen=(30.0, 60.0), plan=KLEIN
        )
        assert erg.sicherheit == 2.0

    def test_ein_sicherheitsfaktor_unter_eins_ist_ein_fehler(self, datei: Path):
        with pytest.raises(ValueError, match="Sicherheitsfaktor"):
            analysiere(lies_konfiguration(datei), sicherheit=0.9, ziel_elemente=200)

    def test_die_linie_je_sicherheitsfaktor_gehoert_zum_ergebnis(self, datei: Path):
        erg = analysiere(
            lies_konfiguration(datei),
            sicherheit=1.0,
            ziel_elemente=200,
            reduktionen=(30.0, 60.0, 80.0),
            plan=KLEIN,
        )
        assert len(erg.sicherheiten) == len(erg.grenzen) >= 2
        assert erg.sicherheiten[0] == 1.0
        werte = [g.reduktion_prozent or 0.0 for g in erg.grenzen]
        assert all(b <= a + 1e-9 for a, b in zip(werte, werte[1:], strict=False))

    def test_ein_sehr_hoher_sicherheitsfaktor_kippt_den_vollen_raum(self, datei: Path):
        erg = analysiere(
            lies_konfiguration(datei),
            sicherheit=1.0e6,
            ziel_elemente=200,
            reduktionen=(30.0, 60.0),
            plan=KLEIN,
        )
        assert erg.haltegrenze.urteil == "voll_zu_hoch"
        assert erg.stuetzpunkte == (), "ohne Aussicht auf eine Kurve wird nicht gerechnet"

    def test_ungueltige_reduktionen(self, datei: Path):
        with pytest.raises(ValueError, match="Reduktion"):
            analysiere(lies_konfiguration(datei), sicherheit=1.0, reduktionen=(0.0, 50.0))
        with pytest.raises(ValueError, match="mindestens zwei"):
            analysiere(lies_konfiguration(datei), sicherheit=1.0, reduktionen=(50.0,))


class TestKommandozeile:
    def test_analysiere_gibt_den_befund_aus(self, datei: Path, capsys):
        from voxwerk.cli import haupt

        rc = haupt(
            [
                "analysiere",
                str(datei),
                "--sicherheit",
                "1.0",
                "--elemente",
                "200",
                "--iterationen",
                "16",
            ]
        )
        ausgabe = capsys.readouterr().out
        assert rc == 0
        assert "Schnellanalyse" in ausgabe and "Auslastung des vollen" in ausgabe
        assert "Schätzung" in ausgabe or "hält auch ohne Reduktion nicht" in ausgabe

    def test_ohne_angabe_gilt_der_sicherheitsfaktor_zwei(self, datei: Path, capsys):
        from voxwerk.cli import haupt

        assert haupt(["analysiere", str(datei), "--elemente", "200", "--iterationen", "16"]) == 0
        assert "Sicherheitsfaktor 2" in capsys.readouterr().out

    def test_ein_faktor_unter_eins_gibt_eine_klare_meldung(self, datei: Path, capsys):
        from voxwerk.cli import haupt

        rc = haupt(["analysiere", str(datei), "--sicherheit", "0.5"])
        assert rc != 0
        assert "Sicherheitsfaktor" in capsys.readouterr().err

    def test_das_diagramm_wird_geschrieben(self, datei: Path, tmp_path: Path):
        from voxwerk.cli import haupt

        bild = tmp_path / "linie.png"
        rc = haupt(
            [
                "analysiere",
                str(datei),
                "--elemente",
                "200",
                "--iterationen",
                "16",
                "--diagramm",
                str(bild),
            ]
        )
        assert rc == 0 and bild.is_file() and bild.stat().st_size > 2000


class TestVolleAuslastungAmGitterDesNutzers:
    """F kommt vom Gitter des Nutzers, nicht vom groben: Spannungsspitzen wachsen mit feinem Gitter
    (Winkel: 0,060 bei 2,0 mm, 0,105 bei 0,7 mm), R dagegen ist über die Kante stabil."""

    def _fein(self, datei: Path):
        from dataclasses import replace

        return replace(lies_konfiguration(datei), voxelgroesse_mm=1.0)

    def test_f_wird_am_feinen_gitter_bestimmt(self, datei: Path):
        meldungen: list[str] = []
        erg = analysiere(
            self._fein(datei),
            sicherheit=1.0,
            ziel_elemente=200,
            reduktionen=(30.0, 60.0),
            plan=KLEIN,
            melde=meldungen.append,
        )
        assert erg.voxelkante_mm > 1.5, "die Kurzläufe laufen auf dem groben Gitter"
        assert erg.auslastung_voll_gitter_mm == pytest.approx(1.0), "F am Gitter des Nutzers"
        assert any("Gitter des Nutzers" in m for m in meldungen)

    def test_f_am_feinen_gitter_ist_nicht_das_vom_groben(self, datei: Path):
        fein = analysiere(
            self._fein(datei),
            sicherheit=1.0,
            ziel_elemente=200,
            reduktionen=(30.0, 60.0),
            plan=KLEIN,
        )
        grob = analysiere(
            lies_konfiguration(datei),
            sicherheit=1.0,
            ziel_elemente=200,
            reduktionen=(30.0, 60.0),
            plan=KLEIN,
        )
        assert fein.auslastung_voll != pytest.approx(grob.auslastung_voll, rel=1e-3)

    def test_ohne_speicher_fuer_das_feine_gitter_gilt_das_grobe_mit_warnung(
        self, datei: Path, monkeypatch
    ):
        import voxwerk.analyse.ablauf as modul

        monkeypatch.setattr(modul, "feines_gitter_passt", lambda *_a, **_k: False)
        meldungen: list[str] = []
        erg = analysiere(
            self._fein(datei),
            sicherheit=1.0,
            ziel_elemente=200,
            reduktionen=(30.0, 60.0),
            plan=KLEIN,
            melde=meldungen.append,
        )
        assert erg.auslastung_voll_gitter_mm == pytest.approx(erg.voxelkante_mm)
        assert any("unterschätzt" in m for m in meldungen)


class TestAbbruchReichtBisFaktorEins:
    """Die Linie im Diagramm reicht bis zum Faktor 1; der vorzeitige Abbruch der Kurzläufe darf
    darum nicht am gewählten Faktor hängen, sondern am Faktor 1."""

    def test_der_abbruch_haengt_nicht_vom_gewaehlten_faktor_ab(self, datei: Path):
        gleich = {"ziel_elemente": 200, "reduktionen": (30.0, 60.0, 80.0), "plan": KLEIN}
        klein = analysiere(lies_konfiguration(datei), sicherheit=1.0, **gleich)
        hoch = 0.9 / klein.auslastung_voll  # größter Faktor, bei dem der volle Raum noch hält
        gross = analysiere(lies_konfiguration(datei), sicherheit=hoch, **gleich)
        assert [p.reduktion_prozent for p in klein.stuetzpunkte] == [
            p.reduktion_prozent for p in gross.stuetzpunkte
        ]
        assert klein.sicherheiten == gross.sicherheiten


class TestSicherheitsfaktorDesWerkstoffs:
    """Die Auslastung im Programm enthält schon den Sicherheitsfaktor des Werkstoffprofils
    (`versagensindex * profil.sicherheitsfaktor`). Die Schnellanalyse rechnet mit der **rohen**
    Spannung, damit der Faktor des Nutzers nicht noch einmal obendrauf kommt: Bei Faktor =
    Profilwert gilt dasselbe Kriterium wie im Lauf (Auslastung <= 1)."""

    def test_der_werkstofffaktor_steht_im_ergebnis(self, datei: Path):
        k = lies_konfiguration(datei)
        erg = analysiere(k, sicherheit=2.0, ziel_elemente=200, reduktionen=(30.0, 60.0), plan=KLEIN)
        assert erg.sicherheit_werkstoff == k.material.sicherheitsfaktor

    def test_f_ist_ohne_den_werkstofffaktor(self, datei: Path):
        from voxwerk.geometry_in.aufbau import baue_aufgabe
        from voxwerk.optimize.nachrechnung import auslastung_vollstaendig_gefuellt

        k = lies_konfiguration(datei)
        erg = analysiere(k, sicherheit=2.0, ziel_elemente=200, reduktionen=(30.0, 60.0), plan=KLEIN)
        mit = auslastung_vollstaendig_gefuellt(baue_aufgabe(k).aufgabe)
        assert erg.auslastung_voll == pytest.approx(mit / k.material.sicherheitsfaktor, rel=1e-6)

    def test_ein_anderer_werkstofffaktor_aendert_die_grenze_nicht_doppelt(self, datei: Path):
        """Mit dem doppelten Werkstofffaktor ist die Auslastung im Programm doppelt so hoch; die
        rohe Spannung und damit die Haltegrenze zum gleichen Nutzerfaktor bleiben gleich."""
        from dataclasses import replace

        k = lies_konfiguration(datei)
        doppelt = replace(
            k, material=replace(k.material, sicherheitsfaktor=2.0 * k.material.sicherheitsfaktor)
        )
        gleich = {"ziel_elemente": 200, "reduktionen": (30.0, 60.0), "plan": KLEIN}
        a = analysiere(k, sicherheit=2.0, **gleich)
        b = analysiere(doppelt, sicherheit=2.0, **gleich)
        assert b.auslastung_voll == pytest.approx(a.auslastung_voll, rel=1e-6)
