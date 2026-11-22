# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fertig gerechnet ist nicht geprueft.

**Der Anlass.** `rechne_projekt` gab bis zum 24.10.2026 immer 0 zurueck
-- auch wenn der CAD-Boolean scheiterte, die Festigkeitspruefung nicht
lief, Lager und Kraft das fertige Netz nicht erreichten oder der
Nachweis ausfiel. Die Oberflaeche meldete danach pauschal "Fertig".

Das fail-soft-Verhalten selbst ist richtig und bleibt: Nach einem
langen Lauf sind Dateien und Bericht das Wertvolle, und ein
gescheiterter Nachweis darf sie nicht wegwerfen. Aber **"Rechnung
beendet" und "Bauteil geprueft" sind zwei Zustaende**, und bisher gab
es nur einen Rueckgabewert fuer beide.
"""

from __future__ import annotations

import json

import pytest

from voxwerk.urteil import (
    BEANSTANDET,
    BESTANDEN,
    NICHT_ANGEFORDERT,
    NICHT_AUSFUEHRBAR,
    RUECKGABE_BEANSTANDET,
    RUECKGABE_BESTANDEN,
    RUECKGABE_UNVOLLSTAENDIG,
    Gesamturteil,
    Schritt,
    schreibe_status,
)


def urteil(*schritte: Schritt) -> Gesamturteil:
    return Gesamturteil(schritte=schritte)


def gut(name: str = "netzpruefung") -> Schritt:
    return Schritt(name=name, zustand=BESTANDEN)


class TestDerRueckgabewert:
    def test_alles_bestanden_gibt_null(self):
        assert urteil(gut("a"), gut("b")).rueckgabewert == RUECKGABE_BESTANDEN

    def test_eine_beanstandung_gibt_zwei(self):
        schritt = Schritt(name="bruecken", zustand=BEANSTANDET, grund="drei Stellen zu lang")
        assert urteil(gut(), schritt).rueckgabewert == RUECKGABE_BEANSTANDET

    def test_eine_fehlende_pflichtpruefung_gibt_drei(self):
        schritt = Schritt(name="netznachweis", zustand=NICHT_AUSFUEHRBAR, grund="Gmsh fehlt")
        assert urteil(gut(), schritt).rueckgabewert == RUECKGABE_UNVOLLSTAENDIG

    def test_eine_nicht_angeforderte_pruefung_aendert_nichts(self):
        """`--kein-nachweis` ist eine Entscheidung des Nutzers, kein Mangel."""
        schritt = Schritt(name="netznachweis", zustand=NICHT_ANGEFORDERT)
        assert urteil(gut(), schritt).rueckgabewert == RUECKGABE_BESTANDEN

    def test_fehlt_etwas_und_ist_etwas_beanstandet_zaehlt_das_fehlende(self):
        """Eine Luecke macht das **ganze** Urteil vorlaeufig.

        Bei einer Beanstandung weiss man, was los ist; bei einer
        fehlenden Pruefung weiss man es nicht einmal. Beides steht im
        Text und in der Datei -- der Rueckgabewert kann nur eines
        sagen, und dann das Schwerere.
        """
        beanstandet = Schritt(name="bruecken", zustand=BEANSTANDET, grund="zu lang")
        fehlt = Schritt(name="festigkeit", zustand=NICHT_AUSFUEHRBAR, grund="Löser gescheitert")
        assert urteil(beanstandet, fehlt).rueckgabewert == RUECKGABE_UNVOLLSTAENDIG

    def test_eine_nicht_ausfuehrbare_nebenpruefung_zaehlt_nicht_als_luecke(self):
        schritt = Schritt(name="auskunft", zustand=NICHT_AUSFUEHRBAR, grund="egal", pflicht=False)
        assert urteil(gut(), schritt).rueckgabewert == RUECKGABE_BESTANDEN


class TestDasUrteilInWorten:
    def test_bestanden(self):
        assert urteil(gut()).urteil == "bestanden"

    def test_beanstandet(self):
        s = Schritt(name="x", zustand=BEANSTANDET, grund="y")
        assert urteil(s).urteil == "beanstandet"

    def test_unvollstaendig(self):
        s = Schritt(name="x", zustand=NICHT_AUSFUEHRBAR, grund="y")
        assert urteil(s).urteil == "unvollständig"

    def test_der_text_nennt_jeden_mangel_mit_grund(self):
        text = urteil(
            gut("netzpruefung"),
            Schritt(name="bruecken", zustand=BEANSTANDET, grund="drei Stellen zu lang"),
            Schritt(name="netznachweis", zustand=NICHT_AUSFUEHRBAR, grund="Gmsh fehlt"),
        ).als_text()
        assert "bruecken" in text and "drei Stellen zu lang" in text
        assert "netznachweis" in text and "Gmsh fehlt" in text

    def test_und_bei_lauter_bestandenen_sagt_er_das(self):
        text = urteil(gut("a"), gut("b")).als_text()
        assert "bestanden" in text.lower()


class TestWasEinSchrittVerlangt:
    def test_ein_unbekannter_zustand_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Zustand"):
            Schritt(name="x", zustand="vielleicht")

    def test_ohne_namen_geht_es_nicht(self):
        with pytest.raises(ValueError, match="Name"):
            Schritt(name="  ", zustand=BESTANDEN)

    def test_eine_beanstandung_ohne_grund_wird_abgelehnt(self):
        """Keine stillen Werte: "beanstandet" ohne Grund ist keine Auskunft."""
        with pytest.raises(ValueError, match="Grund"):
            Schritt(name="bruecken", zustand=BEANSTANDET)

    def test_eine_fehlende_pruefung_ohne_grund_ebenso(self):
        with pytest.raises(ValueError, match="Grund"):
            Schritt(name="netznachweis", zustand=NICHT_AUSFUEHRBAR)

    def test_bestanden_braucht_keinen(self):
        assert Schritt(name="x", zustand=BESTANDEN).grund == ""

    def test_zweimal_derselbe_name_wird_abgelehnt(self):
        """Sonst ueberschreibt der zweite den ersten in der Datei."""
        with pytest.raises(ValueError, match="zweimal"):
            urteil(gut("netzpruefung"), gut("netzpruefung")).als_json()


class TestDieDatei:
    def test_sie_entsteht_und_ist_lesbares_json(self, tmp_path):
        pfad = schreibe_status(
            tmp_path / "status.json",
            urteil(gut("netzpruefung"), Schritt("bruecken", BEANSTANDET, "zu lang")),
        )
        inhalt = json.loads(pfad.read_text(encoding="utf-8"))
        assert inhalt["lauf"] == "abgeschlossen"
        assert inhalt["urteil"] == "beanstandet"
        assert inhalt["rueckgabewert"] == RUECKGABE_BEANSTANDET
        assert inhalt["schritte"]["netzpruefung"]["zustand"] == BESTANDEN
        assert inhalt["schritte"]["bruecken"]["grund"] == "zu lang"

    def test_umlaute_bleiben_umlaute(self, tmp_path):
        """`ensure_ascii` wuerde "L\\u00f6ser" schreiben -- lesbar ist das nicht."""
        pfad = schreibe_status(
            tmp_path / "status.json",
            urteil(Schritt("festigkeit", NICHT_AUSFUEHRBAR, "Der Löser scheiterte")),
        )
        assert "Löser" in pfad.read_text(encoding="utf-8")

    def test_der_ordner_entsteht_mit(self, tmp_path):
        pfad = schreibe_status(tmp_path / "neu" / "status.json", urteil(gut()))
        assert pfad.is_file()
