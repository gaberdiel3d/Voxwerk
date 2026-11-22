# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Materialprofile schreiben.

Konzept, "Sicherheitsfaktor": "wird im Materialprofil eingestellt
(Voreinstellung 2,0; **Profildatei oder Material-Dialog der GUI**), gehoert
**nicht zu den Eingaben der Studie**."

Der Satz entscheidet zweierlei: Der Faktor gehoert ins Profil und nicht in
die Konfigurationsdatei -- und die Oberflaeche muss das Profil **schreiben**
koennen, sonst ist der "Material-Dialog der GUI" nur ein Anzeigefenster.

**Die Durchsicht nach M8 hat das gefunden.** Im Dialog stand der Faktor auf
"nur lesen", und meine erste Vermutung war, die Konfigurationsdatei brauche
ein neues Feld. Der Satz oben sagt das Gegenteil; die Konfiguration bleibt
unveraendert.

Geprueft wird wie beim Schreiber der Konfiguration: **Hin und zurueck**.
"""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from voxwerk.config.lesen import mitgelieferte_profile
from voxwerk.config.material import lies_profil, schreibe_profil

WURZEL = Path(__file__).resolve().parents[1]
VORLAGE = mitgelieferte_profile() / "pla_basic.yaml"


@pytest.fixture
def profil():
    return lies_profil(VORLAGE)


class TestHinUndZurueck:
    def test_alle_kennwerte_ueberstehen_die_runde(self, profil, tmp_path):
        ziel = schreibe_profil(tmp_path / "probe.yaml", profil)
        zurueck = lies_profil(ziel)
        assert zurueck.name == profil.name
        assert zurueck.dichte_t_mm3 == pytest.approx(profil.dichte_t_mm3)
        assert zurueck.sicherheitsfaktor == pytest.approx(profil.sicherheitsfaktor)
        assert zurueck.datenqualitaet == profil.datenqualitaet
        assert zurueck.probenprofil == profil.probenprofil

    def test_die_steifigkeit_ueberlebt(self, profil, tmp_path):
        zurueck = lies_profil(schreibe_profil(tmp_path / "probe.yaml", profil))
        for feld in ("E1_MPa", "E3_MPa", "nu12", "nu13", "G13_MPa"):
            assert getattr(zurueck.steifigkeit, feld) == pytest.approx(
                getattr(profil.steifigkeit, feld)
            ), feld

    def test_die_festigkeit_ueberlebt(self, profil, tmp_path):
        zurueck = lies_profil(schreibe_profil(tmp_path / "probe.yaml", profil))
        for feld in ("Xt_MPa", "Xc_MPa", "Zt_MPa", "Zc_MPa", "S_MPa"):
            assert getattr(zurueck.festigkeit, feld) == pytest.approx(
                getattr(profil.festigkeit, feld)
            ), feld

    def test_die_streuung_ueberlebt(self, profil, tmp_path):
        """Aus ihr folgen niedriger und hoher Materialwert -- sie still zu
        verlieren hiesse, die Auslastung als einzelne Zahl auszuweisen."""
        zurueck = lies_profil(schreibe_profil(tmp_path / "probe.yaml", profil))
        for feld in ("Zt", "S", "G13"):
            assert getattr(zurueck.streuung, feld) == pytest.approx(
                getattr(profil.streuung, feld)
            ), feld


class TestDerGeaenderteFaktor:
    def test_ein_neuer_sicherheitsfaktor_steht_danach_drin(self, profil, tmp_path):
        geaendert = replace(profil, sicherheitsfaktor=3.5)
        zurueck = lies_profil(schreibe_profil(tmp_path / "probe.yaml", geaendert))
        assert zurueck.sicherheitsfaktor == pytest.approx(3.5)

    def test_ein_faktor_unter_eins_wird_abgelehnt(self, profil, tmp_path):
        """Konzept, Pruefungen: "Sicherheitsfaktor im Profil mindestens 1".

        Geprueft wird beim Lesen -- geschrieben werden darf er trotzdem
        nicht, sonst erzeugt die Oberflaeche eine Datei, die sie selbst
        nicht mehr oeffnet.
        """
        with pytest.raises(ValueError, match="Sicherheitsfaktor"):
            schreibe_profil(tmp_path / "probe.yaml", replace(profil, sicherheitsfaktor=0.5))


class TestDerTextIstLesbar:
    def test_keine_python_eigenheiten(self, profil, tmp_path):
        text = schreibe_profil(tmp_path / "probe.yaml", profil).read_text(encoding="utf-8")
        assert "!!python" not in text
        assert "numpy" not in text

    def test_die_abschnitte_stehen_in_der_reihenfolge_der_vorlage(self, profil, tmp_path):
        text = schreibe_profil(tmp_path / "probe.yaml", profil).read_text(encoding="utf-8")
        orte = [text.index(s) for s in ("name:", "steifigkeit:", "festigkeit:", "streuung:")]
        assert orte == sorted(orte)

    def test_zweimal_schreiben_ergibt_denselben_text(self, profil, tmp_path):
        erst = schreibe_profil(tmp_path / "a.yaml", profil).read_text(encoding="utf-8")
        wieder = schreibe_profil(tmp_path / "b.yaml", lies_profil(tmp_path / "a.yaml")).read_text(
            encoding="utf-8"
        )
        assert erst == wieder


class TestDasMitgelieferteProfil:
    def test_es_laesst_sich_schreiben_und_wieder_lesen(self, tmp_path):
        """Die Probe am echten Profil, nicht nur an einem erfundenen."""
        shutil.copy(VORLAGE, tmp_path / "pla_basic.yaml")
        vorher = lies_profil(tmp_path / "pla_basic.yaml")
        nachher = lies_profil(schreibe_profil(tmp_path / "neu.yaml", vorher))
        assert nachher.name == vorher.name
        assert nachher.sicherheitsfaktor == pytest.approx(vorher.sicherheitsfaktor)
