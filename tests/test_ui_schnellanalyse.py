# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fensterknopf „Schnellanalyse" (Entscheidung des Nutzers vom 19.11.2026).

Der Dialog fragt den Sicherheitsfaktor (Voreinstellung 2, nicht unter 1), rechnet im Hintergrund
(`AnalyseWerk`) und zeigt Satz und Diagramm. Ändert man den Faktor **nach** der Rechnung, entstehen
Satz und Diagramm sofort neu: Die Kurve R(V) steht fest, nur die Grenze wandert.
"""

# ruff: noqa: F811 -- Fixtures aus test_ui_bibliothek.py, hier als Parameter benutzt
from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from test_ui_bibliothek import (  # noqa: E402, F401
    _offen,
    anwendung,
    eigene_ordner,
    fenster,
    konfig,
)

from voxwerk.analyse.ablauf import Analyseergebnis  # noqa: E402
from voxwerk.analyse.schnell import (  # noqa: E402
    Stuetzpunkt,
    bestimme_haltegrenze,
    haltegrenzen_je_sicherheit,
    sicherheitsraster,
)


def ergebnis(voll: float = 0.1, sicherheit: float = 2.0) -> Analyseergebnis:
    punkte = [Stuetzpunkt(r, (1.0 - r / 100.0) ** -0.7) for r in (40.0, 70.0, 85.0)]
    raster = sicherheitsraster(voll)
    return Analyseergebnis(
        haltegrenze=bestimme_haltegrenze(punkte, voll, sicherheit=sicherheit),
        auslastung_voll=voll,
        stuetzpunkte=tuple(punkte),
        voxelkante_mm=2.0,
        elemente=1000,
        sicherheit=sicherheit,
        sekunden=5.0,
        auslastung_voll_gitter_mm=2.0,
        sicherheiten=raster,
        grenzen=haltegrenzen_je_sicherheit(punkte, voll, raster),
    )


class AttrappeWerk:
    """Ein Werk, das sofort ein Ergebnis meldet (oder scheitert), ohne zu rechnen."""

    gestartet: list[float] = []
    ergebnis_: Analyseergebnis | None = None
    fehler: str | None = None

    def __init__(self, datei, sicherheit, parent=None):
        from PySide6 import QtCore

        class Signale(QtCore.QObject):
            meldung = QtCore.Signal(str)
            fertig = QtCore.Signal(object)
            gescheitert = QtCore.Signal(str)

        self._s = Signale()
        self.meldung, self.fertig, self.gescheitert = (
            self._s.meldung,
            self._s.fertig,
            self._s.gescheitert,
        )
        self.sicherheit = sicherheit
        AttrappeWerk.gestartet.append(sicherheit)

    def start(self):
        self.meldung.emit("Schnellanalyse: Attrappe")
        if AttrappeWerk.fehler:
            self.gescheitert.emit(AttrappeWerk.fehler)
        else:
            self.fertig.emit(AttrappeWerk.ergebnis_)

    def isRunning(self):
        return False

    def wait(self, *_a):
        return True


@pytest.fixture
def dialog(anwendung, tmp_path, monkeypatch):
    from voxwerk.ui.qt import analysedialog

    AttrappeWerk.gestartet = []
    AttrappeWerk.ergebnis_ = ergebnis()
    AttrappeWerk.fehler = None
    monkeypatch.setattr(analysedialog, "AnalyseWerk", AttrappeWerk)
    d = analysedialog.AnalyseDialog(tmp_path / "x.yaml")
    yield d
    d.close()


class TestFaktorFeld:
    def test_voreinstellung_zwei_und_nicht_unter_eins(self, dialog):
        assert dialog._faktor.value() == 2.0
        assert dialog._faktor.minimum() == 1.0
        dialog._faktor.setValue(0.5)
        assert dialog._faktor.value() == 1.0

    def test_die_beschriftung_erklaert_den_faktor(self, dialog):
        text = dialog._faktor.toolTip()
        assert "Last" in text and "Sicherheitsfaktor" in text


class TestRechnen:
    def test_ein_ergebnis_zeigt_satz_und_diagramm(self, dialog):
        dialog._rechnen()
        assert "Schätzung" in dialog._satz.text()
        assert not dialog._bild.pixmap().isNull()
        assert AttrappeWerk.gestartet == [2.0]

    def test_die_rechnung_nimmt_den_gewaehlten_faktor(self, dialog):
        dialog._faktor.setValue(3.0)
        dialog._rechnen()
        assert AttrappeWerk.gestartet == [3.0]

    def test_ein_fehler_wird_gezeigt_und_der_knopf_ist_wieder_frei(self, dialog):
        AttrappeWerk.fehler = "ValueError: etwas fehlt"
        dialog._rechnen()
        assert "etwas fehlt" in dialog._satz.text()
        assert dialog._knopf_rechnen.isEnabled()

    def test_wahrend_der_rechnung_ist_das_schliessen_gesperrt(self, dialog):
        dialog._setze_laeuft(True)
        assert not dialog._knopf_schliessen.isEnabled()
        assert not dialog._knopf_rechnen.isEnabled()
        dialog._setze_laeuft(False)
        assert dialog._knopf_schliessen.isEnabled() and dialog._knopf_rechnen.isEnabled()


class TestFaktorNachDerRechnung:
    def test_ein_neuer_faktor_rechnet_nicht_neu(self, dialog):
        AttrappeWerk.ergebnis_ = ergebnis(voll=0.2)  # die Grenze liegt im untersuchten Bereich
        dialog._rechnen()
        satz_vorher = dialog._satz.text()
        dialog._faktor.setValue(1.5)
        assert AttrappeWerk.gestartet == [2.0], "kein zweiter Lauf"
        assert dialog._satz.text() != satz_vorher
        assert "Schätzung" in dialog._satz.text()

    def test_ein_neuer_faktor_zeichnet_das_diagramm_neu(self, dialog):
        AttrappeWerk.ergebnis_ = ergebnis(voll=0.2)
        dialog._rechnen()
        vorher = dialog._bild.pixmap().cacheKey()
        dialog._faktor.setValue(4.0)
        assert dialog._bild.pixmap().cacheKey() != vorher

    def test_war_nichts_gerechnet_weil_der_volle_raum_nicht_hielt_kommt_ein_hinweis(self, dialog):
        """Bei Faktor 2 hielt schon der volle Raum nicht (keine Punkte): Ein kleinerer Faktor
        braucht eine neue Rechnung, und der Dialog sagt es."""
        voll = 0.6
        e = Analyseergebnis(
            **{
                **ergebnis(voll, 2.0).__dict__,
                "stuetzpunkte": (),
                "sicherheiten": (),
                "grenzen": (),
                "haltegrenze": bestimme_haltegrenze(
                    [Stuetzpunkt(40.0, 1.5), Stuetzpunkt(70.0, 2.5)], voll, sicherheit=2.0
                ),
            }
        )
        AttrappeWerk.ergebnis_ = e
        dialog._rechnen()
        dialog._faktor.setValue(1.2)
        assert "Rechnen" in dialog._satz.text()
        assert AttrappeWerk.gestartet == [2.0]


class TestImFenster:
    def test_es_gibt_einen_knopf(self, fenster):
        assert fenster._knopf_analyse.text() == "Schnellanalyse"

    def test_ohne_vollstaendige_aufgabe_kommt_ein_hinweis_statt_des_dialogs(
        self, fenster, monkeypatch
    ):
        from PySide6 import QtWidgets

        from voxwerk.ui.qt import fenster as modul

        gefragt: list[str] = []
        monkeypatch.setattr(
            QtWidgets.QMessageBox, "information", staticmethod(lambda *a: gefragt.append(a[2]))
        )
        geoeffnet: list[object] = []
        monkeypatch.setattr(modul, "AnalyseDialog", lambda *a, **k: geoeffnet.append(a))
        fenster._zeige_analyse()  # kein Entwurf geladen: es passiert nichts
        assert geoeffnet == [] and gefragt == []

    def test_mit_aufgabe_oeffnet_sich_der_dialog(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ):
        from voxwerk.ui.qt import fenster as modul

        _offen(fenster, konfig, tmp_path, monkeypatch)
        geoeffnet: list[Path] = []

        class Attrappe:
            def __init__(self, datei, parent=None, werkstoff_faktor=None, laenge=None):
                geoeffnet.append(Path(datei))
                self.ergebnis_geaendert = type(
                    "S", (), {"connect": staticmethod(lambda *a: None)}
                )()

            def exec(self):
                return 0

        monkeypatch.setattr(modul, "AnalyseDialog", Attrappe)
        fenster._zeige_analyse()
        assert len(geoeffnet) == 1 and geoeffnet[0].name == ".oberflaeche.yaml"


class TestWarnungVorDemGenerieren:
    """Hat der Nutzer eine Schnellanalyse zur aktuellen Aufgabe gemacht und liegt sein Ziel
    darüber, fragt das Fenster vor dem Generieren nach."""

    def _bereit(self, fenster, konfig, tmp_path, monkeypatch, ziel_prozent):
        from PySide6 import QtWidgets

        from voxwerk.analyse.ablauf import analyse_schluessel
        from voxwerk.ui.qt import fenster as modul

        _offen(fenster, konfig, tmp_path, monkeypatch)
        fenster._reduktion.setValue(ziel_prozent)
        gestartet: list[dict] = []

        class Attrappe:
            def __init__(self, datei, ziel, **kw):
                gestartet.append(kw)
                namen = "meldung fortschritt fertig gescheitert voll_reicht_nicht abgelehnt"
                for n in namen.split():
                    setattr(self, n, type("S", (), {"connect": staticmethod(lambda *a: None)})())

            def start(self):
                pass

            def isRunning(self):
                return False

        monkeypatch.setattr(modul, "Laufwerk", Attrappe)
        fragen: list[str] = []

        def frage(*a):
            fragen.append(a[2])
            return QtWidgets.QMessageBox.StandardButton.No

        monkeypatch.setattr(QtWidgets.QMessageBox, "question", staticmethod(frage))
        schluessel = analyse_schluessel(fenster.aktuelle_konfiguration())
        return gestartet, fragen, schluessel

    def test_ein_ziel_ueber_der_schaetzung_fragt_nach(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ):
        gestartet, fragen, schluessel = self._bereit(fenster, konfig, tmp_path, monkeypatch, 90)
        fenster._merke_analyse(schluessel, ergebnis(voll=0.2))  # Grenze bei etwa 76 %
        fenster._generieren()
        assert len(fragen) == 1 and "Schnellanalyse" in fragen[0] and "90" in fragen[0]
        assert gestartet == [], "bei Nein startet kein Lauf"

    def test_ein_ziel_unter_der_schaetzung_fragt_nicht(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ):
        gestartet, fragen, schluessel = self._bereit(fenster, konfig, tmp_path, monkeypatch, 50)
        fenster._merke_analyse(schluessel, ergebnis(voll=0.2))
        fenster._generieren()
        assert not [f for f in fragen if "Schnellanalyse" in f]
        assert len(gestartet) == 1

    def test_eine_veraltete_analyse_zaehlt_nicht(
        self, fenster, konfig: Path, tmp_path: Path, monkeypatch
    ):
        gestartet, fragen, _ = self._bereit(fenster, konfig, tmp_path, monkeypatch, 90)
        fenster._merke_analyse("anderer-schluessel", ergebnis(voll=0.2))
        fenster._generieren()
        assert not [f for f in fragen if "Schnellanalyse" in f]
        assert len(gestartet) == 1

    def test_ohne_analyse_keine_frage(self, fenster, konfig: Path, tmp_path: Path, monkeypatch):
        gestartet, fragen, _ = self._bereit(fenster, konfig, tmp_path, monkeypatch, 90)
        fenster._generieren()
        assert not [f for f in fragen if "Schnellanalyse" in f]
        assert len(gestartet) == 1

    def test_der_dialog_meldet_jede_neue_anzeige(self, dialog):
        gesehen: list[float] = []
        dialog.ergebnis_geaendert.connect(lambda e: gesehen.append(e.sicherheit))
        AttrappeWerk.ergebnis_ = ergebnis(voll=0.2)
        dialog._rechnen()
        dialog._faktor.setValue(3.0)
        assert gesehen == [2.0, 3.0]

    def test_esc_schliesst_nicht_waehrend_der_rechnung(self, dialog):
        """Audit B3 (04.12.2026): Esc ruft `reject()` und umging `closeEvent`."""
        dialog.show()
        dialog._setze_laeuft(True)
        dialog.reject()
        assert dialog.isVisible()
        dialog._setze_laeuft(False)
        dialog.reject()
        assert not dialog.isVisible()


class TestFaktorOhneNeueRechnung:
    def test_tippen_rechnet_erst_am_ende(self, dialog):
        """Audit B31 (04.12.2026): Jeder Tastendruck zeichnete das Bild und schrieb die Datei."""
        assert not dialog._faktor.keyboardTracking()

    def test_ohne_kurzlaeufe_gilt_die_alte_analyse_nicht_mehr(self, dialog, tmp_path):
        """Audit B31: Senkte man den Faktor nach einem Fehlschlag am vollen Raum, blieben die
        alte Analyse (Datei und Warnung vor dem Generieren) beim alten Faktor stehen."""
        from dataclasses import replace

        from voxwerk.analyse.speicher import analyse_pfad

        AttrappeWerk.ergebnis_ = replace(ergebnis(voll=0.9), stuetzpunkte=())
        gesehen: list = []
        dialog.ergebnis_geaendert.connect(gesehen.append)
        dialog._rechnen()
        assert analyse_pfad(dialog._datei).exists()
        dialog._faktor.setValue(1.0)  # 1,0 * 0,9 < 1: keine Kurzläufe für diesen Faktor
        assert gesehen[-1] is None
        assert not analyse_pfad(dialog._datei).exists()


class TestHinweisZumWerkstofffaktor:
    def test_der_dialog_nennt_den_faktor_des_werkstoffs(self, anwendung, tmp_path):
        from voxwerk.ui.qt.analysedialog import AnalyseDialog

        d = AnalyseDialog(tmp_path / "x.yaml", werkstoff_faktor=2.0)
        texte = [w.text() for w in d.findChildren(__import__("PySide6.QtWidgets").QtWidgets.QLabel)]
        assert any("Sicherheitsfaktor 2" in t and "nicht noch einmal" in t for t in texte)
        d.close()

    def test_ohne_angabe_kein_hinweis(self, dialog):
        from PySide6 import QtWidgets

        texte = [w.text() for w in dialog.findChildren(QtWidgets.QLabel)]
        assert not any("Werkstoff hat den Sicherheitsfaktor" in t for t in texte)
