# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Gespeicherte Druckerprofile und die Listen fuer die Auswahlmenues.

Konzept, "Oberflaeche": "Material und Druckerprofil sind Auswahlmenues
(Dropdown) mit gespeicherten Profilen, deren Werte sich ueberschreiben lassen
(beim Material auch der Sicherheitsfaktor)."

Materialprofile gibt es seit M4 (`materials/`, `config/material.py`).
**Druckerprofile gab es nicht** -- die Druckerwerte standen bisher nur
einzeln in der Konfigurationsdatei. Fuer ein Auswahlmenue braucht es beides:
einen Ort, an dem Profile liegen, und eine Liste dessen, was dort liegt.

Gepruefft wird hier die **Datei**, nicht das Menue: Was in `printers/` liegt,
muss sich lesen, pruefen und auflisten lassen, und ein Fehler darin muss
deutsch und mit Ortsangabe gemeldet werden -- so wie bei den
Materialprofilen.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from voxwerk.config.lesen import mitgelieferte_profile
from voxwerk.config.profile import (
    Druckerprofil,
    finde_druckerprofil,
    lies_druckerprofil,
    liste_profilnamen,
)
from voxwerk.core import DruckerVorgaben

WURZEL = Path(__file__).resolve().parents[1]

GUELTIG = """\
name: Pruefdrucker
schichthoehe_mm: 0.25
ueberhangwinkel_grad: 50
bruecken_laenge_mm: 8
min_durchmesser_xy_mm: 2.4
"""


@pytest.fixture
def ordner(tmp_path: Path) -> Path:
    (tmp_path / "pruefdrucker.yaml").write_text(GUELTIG, encoding="utf-8")
    (tmp_path / "zweiter.yaml").write_text(
        GUELTIG.replace("Pruefdrucker", "Zweiter"), encoding="utf-8"
    )
    return tmp_path


class TestLesen:
    def test_ein_gueltiges_profil_wird_gelesen(self, ordner: Path):
        p = lies_druckerprofil(ordner / "pruefdrucker.yaml")
        assert isinstance(p, Druckerprofil)
        assert p.name == "Pruefdrucker"
        assert isinstance(p.vorgaben, DruckerVorgaben)
        assert p.vorgaben.schichthoehe_mm == pytest.approx(0.25)
        assert p.vorgaben.ueberhangwinkel_grad == pytest.approx(50.0)
        assert p.vorgaben.bruecken_laenge_mm == pytest.approx(8.0)
        assert p.vorgaben.min_durchmesser_xy_mm == pytest.approx(2.4)

    def test_ein_fehlendes_feld_wird_gemeldet(self, tmp_path: Path):
        pfad = tmp_path / "kaputt.yaml"
        pfad.write_text(GUELTIG.replace("schichthoehe_mm: 0.25\n", ""), encoding="utf-8")
        with pytest.raises(ValueError, match="schichthoehe_mm"):
            lies_druckerprofil(pfad)

    def test_ein_unbekanntes_feld_wird_gemeldet(self, tmp_path: Path):
        """Ein Tippfehler darf nicht still durchgehen -- sonst gilt still der
        Wert, der im Profil gar nicht gemeint war."""
        pfad = tmp_path / "tippfehler.yaml"
        pfad.write_text(GUELTIG + "schichthohe_mm: 0.3\n", encoding="utf-8")
        with pytest.raises(ValueError, match="schichthohe_mm"):
            lies_druckerprofil(pfad)

    def test_ein_unsinniger_wert_wird_von_den_vorgaben_abgefangen(self, tmp_path: Path):
        """Die Pruefung liegt in `DruckerVorgaben` und wird nicht wiederholt."""
        pfad = tmp_path / "winkel.yaml"
        pfad.write_text(
            GUELTIG.replace("ueberhangwinkel_grad: 50", "ueberhangwinkel_grad: 120"),
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="Überhangwinkel"):
            lies_druckerprofil(pfad)

    def test_ein_leerer_name_wird_abgelehnt(self, tmp_path: Path):
        pfad = tmp_path / "namenlos.yaml"
        pfad.write_text(GUELTIG.replace("name: Pruefdrucker", 'name: ""'), encoding="utf-8")
        with pytest.raises(ValueError, match="name"):
            lies_druckerprofil(pfad)


class TestFinden:
    def test_nach_namen_der_datei(self, ordner: Path):
        assert finde_druckerprofil("zweiter", ordner).name == "Zweiter"

    def test_ein_unbekanntes_profil_nennt_die_vorhandenen(self, ordner: Path):
        with pytest.raises(ValueError, match="pruefdrucker"):
            finde_druckerprofil("gibtsnicht", ordner)

    def test_ein_fehlender_ordner_wird_gemeldet(self, tmp_path: Path):
        with pytest.raises(ValueError, match="gibtsnicht"):
            finde_druckerprofil("egal", tmp_path / "gibtsnicht")


class TestListe:
    """Was das Auswahlmenue anzeigt."""

    def test_die_namen_stehen_sortiert_da(self, ordner: Path):
        assert liste_profilnamen(ordner) == ("pruefdrucker", "zweiter")

    def test_ein_leerer_ordner_ergibt_eine_leere_liste(self, tmp_path: Path):
        """Leer ist kein Fehler -- ein Nutzer darf seine Profile loeschen."""
        assert liste_profilnamen(tmp_path) == ()

    def test_ein_fehlender_ordner_wird_gemeldet(self, tmp_path: Path):
        """Ein fehlender Ordner ist etwas anderes als ein leerer."""
        with pytest.raises(ValueError, match="gibt es nicht"):
            liste_profilnamen(tmp_path / "weg")

    def test_dieselbe_liste_taugt_fuer_materialprofile(self):
        """Beide Menues zeigen dasselbe: die Dateinamen eines Ordners."""
        assert "pla_basic" in liste_profilnamen(mitgelieferte_profile())


class TestMitgeliefertesProfil:
    """Ein Profil muss dabei sein, sonst ist das Menue beim ersten Start leer."""

    def test_der_ordner_printers_hat_mindestens_ein_profil(self):
        assert liste_profilnamen(WURZEL / "printers")

    def test_jedes_mitgelieferte_profil_laesst_sich_lesen(self):
        for name in liste_profilnamen(WURZEL / "printers"):
            profil = finde_druckerprofil(name, WURZEL / "printers")
            assert profil.name
            assert profil.vorgaben.schichthoehe_mm > 0.0

    def test_die_brueckenlaenge_steht_auf_dem_wert_des_konzepts(self):
        """Konzept: "Brueckenlaenge mit Startwert 10 mm wie in OrcaSlicer"."""
        profil = finde_druckerprofil("fdm_0p4_duese", WURZEL / "printers")
        assert profil.vorgaben.bruecken_laenge_mm == pytest.approx(10.0)
