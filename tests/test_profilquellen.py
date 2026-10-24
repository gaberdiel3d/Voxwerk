"""Woher die Werkstoffprofile kommen.

**Der Anlass.** Beim ersten Start der Oberflaeche ohne Konfiguration
war das Auswahlmenue fuer den Werkstoff **leer** -- gemeldet vom
Nutzer am 24.10.2026. Zwei Ursachen lagen uebereinander:

1. Die Profile wurden nur gelesen, wenn eine Konfiguration geladen war.
2. Gesucht wurde `materials/` **relativ zur Konfigurationsdatei**. Ohne
   Datei gibt es keinen Bezugspunkt.

Beim Nachsehen kam ein dritter Befund dazu, den niemand haette
bemerken koennen, solange alle im Projektordner arbeiten: Die 14
Profile lagen in `materials/` neben dem Quelltext und waren **nicht**
als Paketdaten deklariert. Eine installierte Fassung des Programms
haette gar keine Profile gehabt.

Jetzt liegen sie **im Paket**, und es gibt drei Quellen mit klarer
Rangfolge.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from strukturoptimierer.config.lesen import (
    eigene_profile,
    mitgelieferte_profile,
    profilquellen,
)
from strukturoptimierer.config.profile import liste_profilnamen


class TestDieMitgeliefertenProfile:
    def test_der_ordner_liegt_im_paket(self):
        """Nicht neben dem Quelltext: Sonst fehlt er nach `pip install`."""
        ordner = mitgelieferte_profile()
        assert ordner.is_dir()
        assert ordner.parent.name == "strukturoptimierer"

    def test_es_sind_welche_da(self):
        namen = liste_profilnamen(mitgelieferte_profile())
        assert "pla_basic" in namen
        assert len(namen) >= 10

    def test_sie_lassen_sich_alle_lesen(self):
        """Ein kaputtes mitgeliefertes Profil waere ein Fehler von uns."""
        from strukturoptimierer.config.material import lies_profil

        ordner = mitgelieferte_profile()
        for name in liste_profilnamen(ordner):
            lies_profil(ordner / f"{name}.yaml")


class TestDieRangfolge:
    def test_ohne_konfiguration_bleiben_zwei_quellen(self, tmp_path, monkeypatch):
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "eigene"))
        quellen = profilquellen(None)
        assert quellen[-1] == mitgelieferte_profile()
        assert mitgelieferte_profile() in quellen

    def test_der_projektordner_steht_vorn(self, tmp_path, monkeypatch):
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "eigene"))
        (tmp_path / "materials").mkdir()
        (tmp_path / "lauf.yaml").write_text("x", encoding="utf-8")
        quellen = profilquellen(tmp_path / "lauf.yaml")
        assert quellen[0] == tmp_path / "materials"

    def test_das_mitgelieferte_steht_hinten(self, tmp_path, monkeypatch):
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "eigene"))
        (tmp_path / "materials").mkdir()
        (tmp_path / "lauf.yaml").write_text("x", encoding="utf-8")
        assert profilquellen(tmp_path / "lauf.yaml")[-1] == mitgelieferte_profile()

    def test_ein_fehlender_ordner_wird_uebergangen(self, tmp_path, monkeypatch):
        """Kein `materials/` neben der Konfiguration ist kein Fehler --
        dann gelten eben die mitgelieferten."""
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "gibtsnicht"))
        (tmp_path / "lauf.yaml").write_text("x", encoding="utf-8")
        quellen = profilquellen(tmp_path / "lauf.yaml")
        assert all(q.is_dir() for q in quellen)
        assert mitgelieferte_profile() in quellen

    def test_jede_quelle_steht_nur_einmal_drin(self, tmp_path, monkeypatch):
        """Zeigte der eigene Ordner auf den mitgelieferten, erschiene
        jedes Profil doppelt im Menue."""
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(mitgelieferte_profile()))
        quellen = profilquellen(None)
        assert len(quellen) == len(set(quellen))


class TestDerEigeneOrdner:
    def test_er_laesst_sich_ueber_die_umgebung_setzen(self, tmp_path, monkeypatch):
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "meine"))
        assert eigene_profile() == tmp_path / "meine"

    def test_sonst_liegt_er_im_benutzerverzeichnis(self, monkeypatch):
        monkeypatch.delenv("STRUKTUROPTIMIERER_PROFILE", raising=False)
        ordner = eigene_profile()
        assert ordner.name == "materials"
        assert "strukturoptimierer" in str(ordner).lower()


class TestEinProfilAusDenQuellen:
    def test_das_mitgelieferte_wird_gefunden(self, tmp_path, monkeypatch):
        from strukturoptimierer.config.material import finde_profil_in_quellen

        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "eigene"))
        profil, woher = finde_profil_in_quellen("pla_basic", profilquellen(None))
        assert profil.name
        assert woher == mitgelieferte_profile()

    def test_ein_eigenes_schlaegt_das_mitgelieferte(self, tmp_path, monkeypatch):
        """Gleicher Name: Der naehere Ordner gewinnt."""
        from strukturoptimierer.config.material import finde_profil_in_quellen

        eigen = tmp_path / "eigene"
        eigen.mkdir()
        vorlage = (mitgelieferte_profile() / "pla_basic.yaml").read_text(encoding="utf-8")
        (eigen / "pla_basic.yaml").write_text(
            vorlage.replace("sicherheitsfaktor: 2.0", "sicherheitsfaktor: 3.0"), encoding="utf-8"
        )
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(eigen))
        profil, woher = finde_profil_in_quellen("pla_basic", profilquellen(None))
        assert woher == eigen
        assert profil.sicherheitsfaktor == pytest.approx(3.0)

    def test_ein_unbekannter_name_nennt_alle_quellen(self, tmp_path, monkeypatch):
        from strukturoptimierer.config.material import finde_profil_in_quellen

        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(tmp_path / "eigene"))
        with pytest.raises(ValueError) as fehler:
            finde_profil_in_quellen("gibtsnicht", profilquellen(None))
        text = str(fehler.value)
        assert "gibtsnicht" in text
        assert "pla_basic" in text, "Die Meldung soll nennen, was da ist."


class TestAlleNamenAusAllenQuellen:
    def test_sie_kommen_zusammen_und_ohne_doppelte(self, tmp_path, monkeypatch):
        from strukturoptimierer.config.material import profilnamen_aus_quellen

        eigen = tmp_path / "eigene"
        eigen.mkdir()
        (eigen / "mein_eigenes.yaml").write_text("x", encoding="utf-8")
        (eigen / "pla_basic.yaml").write_text("x", encoding="utf-8")
        monkeypatch.setenv("STRUKTUROPTIMIERER_PROFILE", str(eigen))

        namen = profilnamen_aus_quellen(profilquellen(None))
        assert "mein_eigenes" in namen
        assert namen.count("pla_basic") == 1
        assert namen == sorted(namen)


class TestDasPaketLiefertSieAus:
    def test_pyproject_nennt_sie_als_paketdaten(self):
        """Ohne diesen Eintrag landen die Profile nicht im Rad."""
        import tomllib

        wurzel = Path(__file__).resolve().parents[1]
        with (wurzel / "pyproject.toml").open("rb") as datei:
            angaben = tomllib.load(datei)
        daten = angaben["tool"]["setuptools"]["package-data"]["strukturoptimierer"]
        assert any("materials" in eintrag for eintrag in daten)
