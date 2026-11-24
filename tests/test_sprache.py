# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Deutsch oder Englisch.

Der Nutzer hat eine Umschaltung gewünscht. Übersetzt wird **an der
Anzeigegrenze** -- im HTML-Erzeuger des Berichts und beim Beschriften der
Bedienteile -- und nicht an den 784 Stellen, an denen Text entsteht. Das
hält die Engine frei von Sprachfragen: Eine Fehlermeldung aus der Rechnung
bleibt, was sie ist.

**Was diese Tests festhalten**, und warum gerade das:

* Der deutsche Text ist der Schlüssel. Fehlt ein Eintrag, bleibt Deutsch
  stehen -- das ist die ehrlichere Voreinstellung als ein leerer Platz.
* Umschalten geht **in beide Richtungen**. Beim ersten Versuch nicht: Der
  Übersetzer las nach dem Wechsel den englischen Text als Urtext ein, und
  zurück auf Deutsch fand der Katalog nichts mehr. Die Knöpfe blieben
  englisch.
* Der Katalog enthält keinen Eintrag, der auf sich selbst zeigt -- das
  wäre ein vergessener Satz, der wie eine Übersetzung aussieht.
"""

from __future__ import annotations

import pytest
from hilfen_ui import UNUEBERSETZT

from voxwerk.optimize.planer import zahl_als_text
from voxwerk.report.bericht import Abschnitt, Bericht, Zeile, als_html
from voxwerk.ui import zahlen
from voxwerk.ui.sprache import (
    KATALOG,
    NAMEN,
    SPRACHEN,
    setze_sprache,
    sprache,
    uebersetze,
)


@pytest.fixture(autouse=True)
def wieder_deutsch():
    """Jeder Test beginnt und endet auf Deutsch."""
    setze_sprache("de")
    yield
    setze_sprache("de")


class TestDieUmschaltung:
    def test_deutsch_ist_die_voreinstellung(self):
        assert sprache() == "de"

    def test_auf_englisch_und_zurueck(self):
        setze_sprache("en")
        assert sprache() == "en"
        setze_sprache("de")
        assert sprache() == "de"

    def test_eine_unbekannte_sprache_wird_abgelehnt(self):
        """Lieber eine Meldung als still Deutsch, wenn jemand 'fr' einstellt."""
        with pytest.raises(ValueError, match="fr"):
            setze_sprache("fr")

    def test_jede_sprache_hat_einen_namen_fuers_menue(self):
        assert set(NAMEN) == set(SPRACHEN)


class TestDerKatalog:
    def test_auf_deutsch_kommt_der_text_unveraendert_zurueck(self):
        assert uebersetze("Voxelgröße") == "Voxelgröße"

    def test_auf_englisch_wird_uebersetzt(self):
        setze_sprache("en")
        assert uebersetze("Voxelgröße") == "Voxel size"

    def test_der_modus_und_der_schalter_fuers_original_sind_uebersetzt(self):
        setze_sprache("en")
        assert uebersetze("Anisotrop (FDM-3D-Druck)") == "Anisotropic (FDM 3D printing)"
        assert uebersetze("Spannung am Original rechnen") != "Spannung am Original rechnen"

    def test_ohne_eintrag_bleibt_der_deutsche_text_stehen(self):
        """Ein leerer Platz wäre schlimmer: Der Leser sähe gar nichts."""
        setze_sprache("en")
        satz = "Ein Satz, der mit Sicherheit nicht im Katalog steht."
        assert uebersetze(satz) == satz

    def test_kein_eintrag_zeigt_auf_sich_selbst(self):
        """Ein Eintrag "Material" -> "Material" ist richtig; einer, der nur
        aus Versehen gleich blieb, wäre ein vergessener Satz. Geprüft wird
        deshalb nur, dass kein **deutscher** Satz unübersetzt dasteht --
        erkennbar an Umlauten oder typisch deutschen Wörtern.
        """
        verdaechtig = [
            d
            for d, e in KATALOG.items()
            if d == e and (any(c in d for c in "äöüß") or " der " in d or " die " in d)
        ]
        assert not verdaechtig, verdaechtig

    def test_die_unuebersetzten_zeichen_bleiben_gleich(self):
        setze_sprache("en")
        for zeichen in UNUEBERSETZT:
            assert uebersetze(zeichen) == zeichen


class TestZahlenUndWerte:
    """Die Wertspalte und der Tausendertrenner.

    Zuerst war die Wertspalte des Berichts von der Übersetzung
    ausgenommen: "125,66 g" heißt in jeder Sprache dasselbe. In ihr
    stehen aber auch ganze Sätze, und die blieben als einzige deutsch
    im englischen Bericht stehen. Seitdem geht auch sie durch den
    Katalog -- Zahlen stehen dort nicht und bleiben unberührt.

    Der Tausendertrenner ist kein Schönheitsfehler: "12.000" liest ein
    englischer Leser als zwölf.
    """

    def test_deutsch_trennt_mit_punkt(self):
        assert zahl_als_text(12000) == "12.000"

    def test_englisch_trennt_mit_komma(self):
        setze_sprache("en")
        assert zahl_als_text(12000) == "12,000"

    def test_ein_satz_in_der_wertspalte_wird_uebersetzt(self):
        setze_sprache("en")
        seite = als_html(
            Bericht("Titel", [Abschnitt("Werkstoff", [Zeile("Probenprofil", "nicht angegeben")])])
        )
        assert "not stated" in seite
        assert "nicht angegeben" not in seite

    def test_eine_zahl_in_der_wertspalte_bleibt_wie_sie_ist(self):
        setze_sprache("en")
        seite = als_html(Bericht("Titel", [Abschnitt("Massen", [Zeile("Masse", "125,66 g")])]))
        assert "125,66 g" in seite


qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")


@pytest.fixture(autouse=True)
def gemerkte_sprache_bleibt():
    """Die Ablage von Qt gehoert dem Nutzer, nicht den Tests.

    Das Fenster merkt sich die Sprache in `QSettings` und stellt sie beim
    Start wieder her -- genau so ist es gewollt. In den Tests hiess das
    aber: Ein Test, der auf Englisch umschaltet, liess ein **spaeter
    gebautes** Fenster englisch starten, und der naechste Test scheiterte
    an einer englischen Statuszeile, die er nicht verursacht hatte.
    Schlimmer noch: Wer die Suite laufen liess, fand sein Programm danach
    auf Englisch.
    """
    from voxwerk.ui.qt.ablage import oeffne_ablage

    ablage = oeffne_ablage()
    vorher = ablage.value("sprache", "de")
    trenner = ablage.value("dezimaltrennzeichen", zahlen.WIE_SPRACHE)
    einheiten = {
        k: ablage.value(k) if ablage.contains(k) else None
        for k in ("einheit_laenge", "einheit_kraft", "einheit_spannung", "einheit_masse")
    }
    yield
    ablage.setValue("sprache", vorher)
    ablage.setValue("dezimaltrennzeichen", trenner)
    for k, v in einheiten.items():
        if v is None:
            ablage.remove(k)
        else:
            ablage.setValue(k, v)
    zahlen.setze_einstellung(zahlen.WIE_SPRACHE)


@pytest.fixture(scope="module")
def anwendung():
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    setze_sprache("de")
    f = Hauptfenster()
    yield f
    f.close()
    setze_sprache("de")


class TestDasFensterSchaltetUm:
    def _knoepfe(self, fenster) -> list[str]:
        return [b.text() for b in fenster.findChildren(qt.QPushButton) if b.text().strip()]

    def test_die_knoepfe_werden_englisch(self, fenster):
        deutsch = self._knoepfe(fenster)
        assert "Generieren" in deutsch

        fenster._sprache_umstellen("en")
        englisch = self._knoepfe(fenster)
        assert "Generate" in englisch
        assert "Generieren" not in englisch

    def test_und_wieder_deutsch(self, fenster):
        """Der Fehler aus dem ersten Versuch: Es ging nur hin, nicht zurück."""
        fenster._sprache_umstellen("en")
        fenster._sprache_umstellen("de")
        assert "Generieren" in self._knoepfe(fenster)

    def test_zweimal_hin_und_her_bleibt_stabil(self):
        """Ein Übersetzer, der seinen Urtext verliert, fällt erst beim
        zweiten Durchgang auf."""
        from voxwerk.ui.qt.fenster import Hauptfenster

        f = Hauptfenster()
        try:
            for _ in range(2):
                f._sprache_umstellen("en")
                f._sprache_umstellen("de")
            texte = [b.text() for b in f.findChildren(qt.QPushButton) if b.text().strip()]
            assert "Generieren" in texte
        finally:
            f.close()

    def test_die_menueeintraege_werden_mit_uebersetzt(self, fenster):
        from PySide6 import QtGui

        fenster._sprache_umstellen("en")
        eintraege = [a.text() for a in fenster.findChildren(QtGui.QAction)]
        assert any("Open" in e for e in eintraege), eintraege
        assert any("Save" in e for e in eintraege), eintraege

    def test_die_voxelzeile_wechselt_mit(self, fenster):
        """Sie besteht aus Zahlen und einem festen Wort und steht damit in
        keinem Katalog. Ohne Zutun bliebe sie als einzige deutsch."""
        fenster._sprache_umstellen("en")
        fenster._zeige_voxel()
        assert "at most" in fenster._voxeltext.text()

        fenster._sprache_umstellen("de")
        fenster._zeige_voxel()
        assert "höchstens" in fenster._voxeltext.text()

    def test_die_zusammenfassung_wird_beim_umschalten_neu_gebaut(self, fenster):
        """Dasselbe für die Zeile unter dem Fenster. Geprüft wird die
        Verdrahtung: Wer sie nicht neu baut, lässt sie deutsch stehen."""
        gerufen = []
        fenster._zeige_zusammenfassung = lambda: gerufen.append(True)
        try:
            fenster._sprache_umstellen("en")
        finally:
            del fenster._zeige_zusammenfassung
        assert gerufen

    def test_die_zusammenfassung_sagt_dasselbe_auf_englisch(self):
        """Der Aufbau ist nachgestellt: Ihn wirklich zu bauen hieße
        voxelisieren, und geprüft wird der Satz, nicht die Rechnung."""
        from types import SimpleNamespace

        from voxwerk.core import Gitter
        from voxwerk.ui.qt.fenster import Hauptfenster

        f = Hauptfenster()
        # Das Fenster holt die gemerkte Sprache aus der Ablage -- hier
        # soll der Test bestimmen, in welcher Sprache er anfaengt.
        setze_sprache("de")
        try:
            f.aufbau = SimpleNamespace(
                aufgabe=SimpleNamespace(gitter=Gitter(2, 2, 2, h_mm=1.0)),
                volumenabweichung=-0.0531,
            )
            f.gezeigt = {"geschuetzt": 3, "lager": 4, "lastfaelle": 1}

            f._zeige_zusammenfassung()
            deutsch = f.statusBar().currentMessage()
            assert "Elemente" in deutsch and "gelagerte Knoten" in deutsch

            setze_sprache("en")
            f._zeige_zusammenfassung()
            englisch = f.statusBar().currentMessage()
            assert "supported nodes" in englisch and "Load case" in englisch
            assert "gelagerte Knoten" not in englisch
        finally:
            f.close()

    def test_der_umschalter_sagt_was_deutsch_bleibt(self, fenster):
        """Die Meldungen der Rechnung wechseln nicht mit.

        Das Konzept verlangt deutsche Fehlermeldungen. Wer das nicht
        weiß, hält eine deutsche Meldung in einer englischen Oberfläche
        für einen Fehler des Programms -- deshalb sagt die Statuszeile
        es beim Umschalten.
        """
        from voxwerk.ui.qt.fenster import HINWEIS_SPRACHE

        fenster._sprache_umstellen("en")
        assert fenster.statusBar().currentMessage() == uebersetze(HINWEIS_SPRACHE)
        assert fenster.statusBar().currentMessage() != HINWEIS_SPRACHE

    def test_auf_deutsch_steht_der_hinweis_nicht_da(self, fenster):
        """Auf Deutsch gibt es nichts zu sagen -- dann stimmt alles."""
        from voxwerk.ui.qt.fenster import HINWEIS_SPRACHE

        fenster._sprache_umstellen("en")
        fenster.statusBar().clearMessage()
        fenster._sprache_umstellen("de")
        assert HINWEIS_SPRACHE not in fenster.statusBar().currentMessage()

    def test_die_sprache_wird_gemerkt(self, fenster):
        """Sie ist eine Einstellung des Nutzers, nicht des Projekts -- sie
        gehört deshalb nicht in die Konfigurationsdatei."""
        fenster._sprache_umstellen("en")
        assert fenster._einstellungen.value("sprache") == "en"
        fenster._sprache_umstellen("de")


class TestDieAllgemeinenEinstellungen:
    """Der Nutzer wollte die Sprache und das Dezimaltrennzeichen "in
    einer allgemeinen Einstellung, wo auch die Sprache und andere
    zukuenftige Einstellungen sein werden, die allgemein sind".

    Allgemein heisst: gilt fuer jedes Projekt und beschreibt kein
    Bauteil. Deshalb die Ablage von Qt und nicht die
    Konfigurationsdatei.
    """

    def test_es_gibt_einen_eintrag_dafuer(self, fenster):
        from PySide6 import QtGui

        eintraege = [a.text() for a in fenster.findChildren(QtGui.QAction)]
        assert any("Einstellungen" in e for e in eintraege), eintraege

    def test_das_alte_sprachmenue_ist_weg(self, fenster):
        """Ein Menue je Schalter waere eine Leiste voller Menues."""
        menues = [m.title() for m in fenster.menuBar().findChildren(qt.QMenu)]
        assert not any(m.replace("&", "") == "Sprache" for m in menues), menues

    def test_der_dialog_zeigt_den_jetzigen_stand(self, anwendung):
        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        setze_sprache("en")
        zahlen.setze_einstellung(zahlen.KOMMA)
        dialog = EinstellungenDialog()
        try:
            assert dialog.gewaehlte_sprache() == "en"
            assert dialog.gewaehltes_trennzeichen() == zahlen.KOMMA
        finally:
            dialog.close()
            setze_sprache("de")

    def test_das_fenster_uebernimmt_beides(self, fenster, monkeypatch):
        from voxwerk.ui.qt import fenster as fenster_modul

        class Antwort:
            def __init__(self, *_args, **_kwargs):
                pass

            def exec(self):
                return qt.QDialog.DialogCode.Accepted

            def gewaehlte_sprache(self):
                return "en"

            def gewaehltes_trennzeichen(self):
                return zahlen.PUNKT

            def gewaehlte_einheiten(self):
                from voxwerk.ui.einheiten import METRISCH

                return METRISCH

            def gewaehlte_kuerzel(self):
                from voxwerk.ui.tastenkuerzel import standardbelegung

                return standardbelegung()

            def gewaehlte_maus(self):
                from voxwerk.ui.tastenkuerzel import mausbelegung_standard

                return mausbelegung_standard()

            def gewaehlte_darstellung(self):
                from voxwerk.ui.darstellung import Darstellung

                return Darstellung()

        monkeypatch.setattr(fenster_modul, "EinstellungenDialog", Antwort)
        fenster._einstellungen_aendern()

        assert sprache() == "en"
        assert zahlen.einstellung() == zahlen.PUNKT
        assert fenster._einstellungen.value("dezimaltrennzeichen") == zahlen.PUNKT

    def test_abbrechen_aendert_nichts(self, fenster, monkeypatch):
        from voxwerk.ui.qt import fenster as fenster_modul

        class Antwort:
            def __init__(self, *_args, **_kwargs):
                pass

            def exec(self):
                return qt.QDialog.DialogCode.Rejected

            def gewaehlte_sprache(self):
                return "en"

            def gewaehltes_trennzeichen(self):
                return zahlen.PUNKT

            def gewaehlte_einheiten(self):
                from voxwerk.ui.einheiten import METRISCH

                return METRISCH

        monkeypatch.setattr(fenster_modul, "EinstellungenDialog", Antwort)
        fenster._einstellungen_aendern()

        assert sprache() == "de"
        assert zahlen.einstellung() == zahlen.WIE_SPRACHE

    def test_qt_schreibt_seine_zahlen_danach_genauso(self, fenster):
        """Die Drehfelder sind Qt-Teile und richten sich nach seiner
        Landessprache. Ohne das Nachziehen stuende im Feld "0,50" und
        daneben "0.50" -- genau die Verwechslung, vor der die
        Einstellung schuetzen soll."""
        zahlen.setze_einstellung(zahlen.PUNKT)
        fenster._trennzeichen_anwenden()
        assert fenster._schichthoehe.locale().decimalPoint() == "."

        zahlen.setze_einstellung(zahlen.KOMMA)
        fenster._trennzeichen_anwenden()
        assert fenster._schichthoehe.locale().decimalPoint() == ","
