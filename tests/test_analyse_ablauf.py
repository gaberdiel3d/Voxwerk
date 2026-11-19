"""Schnellanalyse: der Ablauf mit echten Kurzläufen an einem kleinen Quader.

Wie in `test_projekt.py` ein Quader statt des echten Teils: Geprüft wird der **Weg**, nicht die
Geometrie. Die Rechnung der Kurve steht in `test_analyse_schnell.py`.
"""

from __future__ import annotations

import shutil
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

    def test_der_sicherheitsfaktor_ist_pflicht(self, datei: Path):
        with pytest.raises(TypeError):
            analysiere(lies_konfiguration(datei), ziel_elemente=200)  # type: ignore[call-arg]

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

    def test_ohne_sicherheitsfaktor_bricht_die_kommandozeile_ab(self, datei: Path):
        from voxwerk.cli import haupt

        with pytest.raises(SystemExit):
            haupt(["analysiere", str(datei)])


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
