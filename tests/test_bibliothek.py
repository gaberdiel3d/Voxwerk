# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bibliotheken für Maschine und Optimierung (Projektdatei wie 3MF, Auftrag P1).

Docs: `docs/archiv/vorschlag_projekt.md`. Material hat seine Bibliothek seit M4
(`config/material.py`, `eigene_profile`); neu sind **Maschine** und **Optimierung**: je eine Datei
je Eintrag in einem Ordner im Benutzerverzeichnis, gültig für alle Projekte. Geprüft wird: Ordner
und Umgebungsvariable, Schreiben und Lesen (Rundreise mit Haken und Wandfeldern), Auflisten,
Löschen, Namensprüfung (kein Ausbrechen aus dem Ordner), klare deutsche Fehler und der Vergleich
Projektwerte gegen Bibliothekseintrag.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from voxwerk.config.bibliothek import (
    ART_MASCHINE,
    ART_OPTIMIERUNG,
    Optimierungsvorgaben,
    bibliotheksordner,
    lies_maschine,
    lies_optimierung,
    liste_eintraege,
    loesche_eintrag,
    optimierung_als_daten,
    schreibe_maschine,
    schreibe_optimierung,
    vergleiche_maschine,
    vergleiche_optimierung,
)
from voxwerk.core import DruckerVorgaben


@pytest.fixture(autouse=True)
def eigener_ordner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    wurzel = tmp_path / "bibliothek"
    monkeypatch.setenv("VOXWERK_BIBLIOTHEK", str(wurzel))
    return wurzel


def _maschine(**kw) -> DruckerVorgaben:
    return DruckerVorgaben(0.2, 45.0, 10.0, 3.0, **kw)


class TestOrdner:
    def test_umgebungsvariable_setzt_die_wurzel(self, eigener_ordner: Path) -> None:
        assert bibliotheksordner(ART_MASCHINE) == eigener_ordner / "maschinen"
        assert bibliotheksordner(ART_OPTIMIERUNG) == eigener_ordner / "optimierung"

    def test_unbekannte_art(self) -> None:
        with pytest.raises(ValueError, match="Art"):
            bibliotheksordner("gewuerz")

    def test_fehlender_ordner_ist_eine_leere_liste(self) -> None:
        assert liste_eintraege(ART_MASCHINE) == ()


class TestMaschine:
    def test_rundreise(self) -> None:
        m = _maschine()
        schreibe_maschine("Prusa MK4", m)
        assert lies_maschine("Prusa MK4") == m

    def test_mit_haken_und_wandfeldern(self) -> None:
        m = DruckerVorgaben(
            0.15,
            40.0,
            8.0,
            1.8,
            wandzahl=2,
            wandbreite_mm=0.45,
            bruecke_aktiv=False,
            support_aktiv=True,
        )
        schreibe_maschine("Bambu", m)
        r = lies_maschine("Bambu")
        assert r.wandzahl == 2 and r.wandbreite_mm == pytest.approx(0.45)
        assert r.bruecke_aktiv is False and r.support_aktiv is True
        assert r.min_durchmesser_xy_mm == pytest.approx(1.8)

    def test_liste_ist_sortiert(self) -> None:
        for n in ("zwei", "eins", "drei"):
            schreibe_maschine(n, _maschine())
        assert liste_eintraege(ART_MASCHINE) == ("drei", "eins", "zwei")

    def test_loeschen(self) -> None:
        schreibe_maschine("weg", _maschine())
        loesche_eintrag(ART_MASCHINE, "weg")
        assert liste_eintraege(ART_MASCHINE) == ()

    def test_loeschen_was_es_nicht_gibt(self) -> None:
        with pytest.raises(ValueError, match="gibt es nicht"):
            loesche_eintrag(ART_MASCHINE, "nichts")

    def test_lesen_was_es_nicht_gibt_nennt_vorhandenes(self) -> None:
        schreibe_maschine("da", _maschine())
        with pytest.raises(ValueError, match="'fehlt' gibt es nicht.*da"):
            lies_maschine("fehlt")

    def test_ueberschreiben_ist_erlaubt(self) -> None:
        schreibe_maschine("x", _maschine())
        schreibe_maschine("x", DruckerVorgaben(0.3, 50.0, 12.0, 4.0))
        assert lies_maschine("x").schichthoehe_mm == pytest.approx(0.3)

    @pytest.mark.parametrize("name", ["", "  ", "../boese", "a/b", "a\\b", ".versteckt", "x" * 200])
    def test_ungueltige_namen(self, name: str) -> None:
        with pytest.raises(ValueError, match="Name"):
            schreibe_maschine(name, _maschine())

    def test_namen_mit_leerzeichen_und_umlauten(self) -> None:
        schreibe_maschine("Prusa MK4 Düse 0,4", _maschine())
        assert "Prusa MK4 Düse 0,4" in liste_eintraege(ART_MASCHINE)

    def test_kaputte_datei_nennt_die_datei(self, eigener_ordner: Path) -> None:
        ordner = eigener_ordner / "maschinen"
        ordner.mkdir(parents=True)
        (ordner / "kaputt.yaml").write_text("schichthoehe_mm: viel\n", encoding="utf-8")
        with pytest.raises(ValueError, match="kaputt"):
            lies_maschine("kaputt")

    def test_unbekanntes_feld(self, eigener_ordner: Path) -> None:
        ordner = eigener_ordner / "maschinen"
        ordner.mkdir(parents=True)
        (ordner / "x.yaml").write_text(
            "schichthoehe_mm: 0.2\nueberhangwinkel_grad: 45\nbruecken_laenge_mm: 5\n"
            "min_durchmesser_xy_mm: 3\nfluegel: 3\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="fluegel"):
            lies_maschine("x")


class TestOptimierung:
    def test_rundreise(self) -> None:
        o = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, False)
        schreibe_optimierung("Standard", o)
        assert lies_optimierung("Standard") == o

    def test_ohne_iterationsgrenze(self) -> None:
        o = Optimierungsvorgaben(0.8, "g", 120.0, None, False, True)
        schreibe_optimierung("Fein", o)
        assert lies_optimierung("Fein").iterationen is None

    @pytest.mark.parametrize(
        "kw, text",
        [
            ({"voxelgroesse_mm": 0.0}, "Voxelgröße"),
            ({"voxelgroesse_mm": -1.0}, "Voxelgröße"),
            ({"einheit": "pfund"}, "Einheit"),
            ({"wert": 0.0}, "Zielwert"),
            ({"iterationen": 0}, "Iterationsgrenze"),
        ],
    )
    def test_pruefungen(self, kw: dict, text: str) -> None:
        basis = {
            "voxelgroesse_mm": 1.0,
            "einheit": "prozent",
            "wert": 50.0,
            "iterationen": 100,
            "nachrechnung": True,
            "nachweis": True,
        }
        basis.update(kw)
        with pytest.raises(ValueError, match=text):
            Optimierungsvorgaben(
                basis["voxelgroesse_mm"],
                basis["einheit"],
                basis["wert"],
                basis["iterationen"],
                basis["nachrechnung"],
                basis["nachweis"],
            )

    def test_wahrheitswerte_muessen_wahrheitswerte_sein(self, eigener_ordner: Path) -> None:
        ordner = eigener_ordner / "optimierung"
        ordner.mkdir(parents=True)
        (ordner / "x.yaml").write_text(
            "voxelgroesse_mm: 1\nziel: {prozent: 50}\nnachrechnung: ja\nnachweis: true\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="nachrechnung"):
            lies_optimierung("x")


class TestVergleich:
    def test_gleich(self) -> None:
        m = _maschine()
        assert vergleiche_maschine(m, m) == []

    def test_abweichung_nennt_feld_und_beide_werte(self) -> None:
        a = _maschine()
        b = DruckerVorgaben(0.3, 45.0, 10.0, 3.0)
        abw = vergleiche_maschine(a, b)
        assert len(abw) == 1
        assert abw[0].feld == "Schichthöhe"
        assert "0,2" in abw[0].projekt and "0,3" in abw[0].bibliothek

    def test_haken(self) -> None:
        abw = vergleiche_maschine(_maschine(), _maschine(support_aktiv=False))
        assert [a.feld for a in abw] == ["Stützmodus"]

    def test_optimierung(self) -> None:
        a = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, True)
        b = Optimierungsvorgaben(0.8, "prozent", 60.0, 150, True, True)
        assert [x.feld for x in vergleiche_optimierung(a, b)] == ["Voxelgröße"]


class TestGlaettungInDerBibliothek:
    """Die Zahl der Taubin-Schritte gehört zu den Einstellungen der Optimierung (Roadmap 1.3)."""

    def test_rundreise_mit_glaettung(self) -> None:
        o = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, False, 25)
        schreibe_optimierung("Weich", o)
        gelesen = lies_optimierung("Weich")
        assert gelesen == o and gelesen.glaettungsschritte == 25

    def test_null_ist_eine_angabe_keine_voreinstellung(self) -> None:
        o = Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True, 0)
        schreibe_optimierung("Roh", o)
        assert lies_optimierung("Roh").glaettungsschritte == 0

    def test_ohne_angabe_ist_es_die_voreinstellung(self) -> None:
        o = Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True)
        assert o.glaettungsschritte is None
        daten = optimierung_als_daten(o)
        assert "glaettungsschritte" not in daten
        schreibe_optimierung("Alt", o)
        assert lies_optimierung("Alt").glaettungsschritte is None

    def test_eine_alte_datei_ohne_das_feld_wird_gelesen(self, eigener_ordner: Path) -> None:
        ordner = eigener_ordner / "optimierung"
        ordner.mkdir(parents=True)
        (ordner / "alt.yaml").write_text(
            "voxelgroesse_mm: 1\nziel: {prozent: 50}\nnachrechnung: true\nnachweis: true\n",
            encoding="utf-8",
        )
        assert lies_optimierung("alt").glaettungsschritte is None

    @pytest.mark.parametrize("wert", [-1, 51, 2.5, True, "10"])
    def test_ungueltige_werte_werden_abgelehnt(self, wert) -> None:
        with pytest.raises(ValueError, match="glaettungsschritte"):
            Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True, wert)

    def test_ein_ungueltiger_wert_in_der_datei_nennt_die_datei(self, eigener_ordner: Path) -> None:
        ordner = eigener_ordner / "optimierung"
        ordner.mkdir(parents=True)
        (ordner / "x.yaml").write_text(
            "voxelgroesse_mm: 1\nziel: {prozent: 50}\nnachrechnung: true\nnachweis: true\n"
            "glaettungsschritte: 99\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="glaettungsschritte.*x.yaml"):
            lies_optimierung("x")

    def test_der_vergleich_nennt_eine_abweichung(self) -> None:
        a = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, True, 25)
        b = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, True, 10)
        felder = [x.feld for x in vergleiche_optimierung(a, b)]
        assert felder == ["Glättung"]

    def test_fehlend_und_zehn_sind_dasselbe(self) -> None:
        """Eine alte Bibliothekszeile (ohne Angabe) gilt als 10 Schritte, wie im Lauf."""
        a = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, True, None)
        b = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, True, 10)
        assert vergleiche_optimierung(a, b) == []


class TestSpannungAmOriginalInDerBibliothek:
    """Ob die zweite Netzrechnung am Original läuft, gehört zu den Einstellungen der Optimierung."""

    def test_die_voreinstellung_ist_nicht_rechnen(self) -> None:
        """Die zweite Netzrechnung kostete am Wandwinkel 13 von 21 Minuten nach der Optimierung
        und dient nur der Ansicht „Spannung Original“ (Nutzer, 24.11.2026: der Teil nach der
        Optimierung dauert zu lange). Wer sie will, schaltet sie ein oder rechnet sie mit dem
        Knopf."""
        o = Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True)
        assert o.original_spannung is False

    def test_rundreise_mit_abgeschalteter_rechnung(self) -> None:
        o = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, True, 10, False)
        daten = optimierung_als_daten(o)
        assert daten["original_spannung"] is False
        schreibe_optimierung("Schnell", o)
        gelesen = lies_optimierung("Schnell")
        assert gelesen == o and gelesen.original_spannung is False

    def test_eine_alte_datei_ohne_das_feld_gilt_wie_die_neue_voreinstellung(
        self, eigener_ordner: Path
    ) -> None:
        ordner = eigener_ordner / "optimierung"
        ordner.mkdir(parents=True)
        (ordner / "alt.yaml").write_text(
            "voxelgroesse_mm: 1\nziel: {prozent: 50}\nnachrechnung: true\nnachweis: true\n",
            encoding="utf-8",
        )
        assert lies_optimierung("alt").original_spannung is False

    @pytest.mark.parametrize("wert", [0, 1, "ja", None])
    def test_ein_wert_der_kein_wahrheitswert_ist_wird_abgelehnt(self, wert) -> None:
        with pytest.raises(ValueError, match="original_spannung"):
            Optimierungsvorgaben(1.0, "prozent", 60.0, None, True, True, None, wert)

    def test_ein_falscher_wert_in_der_datei_nennt_die_datei(self, eigener_ordner: Path) -> None:
        ordner = eigener_ordner / "optimierung"
        ordner.mkdir(parents=True)
        (ordner / "x.yaml").write_text(
            "voxelgroesse_mm: 1\nziel: {prozent: 50}\nnachrechnung: true\nnachweis: true\n"
            "original_spannung: 3\n",
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="original_spannung.*x.yaml"):
            lies_optimierung("x")

    def test_der_vergleich_nennt_eine_abweichung(self) -> None:
        a = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, True, 10, True)
        b = Optimierungsvorgaben(1.0, "prozent", 60.0, 150, True, True, 10, False)
        assert [x.feld for x in vergleiche_optimierung(a, b)] == ["Spannung am Original"]
