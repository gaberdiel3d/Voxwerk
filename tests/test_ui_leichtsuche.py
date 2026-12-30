# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""„So leicht wie möglich“ im Fenster (Nutzer, 30.12.2026)."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_weiterrechnen import TestImFenster as _Fenster
from test_weiterrechnen import _empfehlung, anwendung, fenster  # noqa: F401  (Fixtures)

from voxwerk.config import projektdatei as pd
from voxwerk.leichtsuche import Suchergebnis
from voxwerk.optimize.leichtsuche import Rundenbefund
from voxwerk.optimize.nachrechnung import voll_text
from voxwerk.ui.qt.laufwerk import Suchwerk

_antwort = _Fenster._antwort


@pytest.fixture
def offen(fenster, tmp_path, monkeypatch):  # noqa: F811
    return _Fenster.offen.__wrapped__(_Fenster(), fenster, tmp_path, monkeypatch)


@pytest.fixture
def f(offen, monkeypatch):  # noqa: F811
    """Ein offenes Projekt; die Rechnung der vollen Verformung ist ersetzt."""
    from PySide6 import QtWidgets

    from voxwerk.ui.qt import fenster as modul

    fenster_, _lauf = offen
    fenster_.gestartet = []
    fenster_.meldungen = []

    class Voll:
        def __init__(self, _datei):
            class Signal:
                def connect(self, ziel):
                    self.ziel = ziel

            self.fertig, self.gescheitert = Signal(), Signal()

        def start(self):
            fenster_.gestartet.append("voll")
            self.fertig.ziel(0.15)

        def isRunning(self):  # noqa: N802 -- Name von Qt
            return False

    monkeypatch.setattr(modul, "VollWerk", Voll)
    monkeypatch.setattr(
        QtWidgets.QMessageBox,
        "information",
        lambda _p, _t, text, *_a: fenster_.meldungen.append(text),
    )
    monkeypatch.setattr(
        fenster_, "_starte_laufwerk", lambda **_k: fenster_.gestartet.append(fenster_._letzter_lauf)
    )
    fenster_._nachweis_an.setChecked(True)
    return fenster_


def _leicht(f) -> None:
    f._zielart.setCurrentIndex(f._zielart.findData("leicht"))


def test_voreinstellung_bleibt_die_feste_reduktion(f):
    assert not f._leicht() and f._reduktion.zeile.isEnabled()
    assert f._volltext.isHidden() and "voll" not in f.gestartet


def test_die_wahl_sperrt_die_reduktion_und_zeigt_die_hilfe(f):
    _leicht(f)
    assert not f._reduktion.zeile.isEnabled() and not f._zielmasse.isEnabled()
    assert f.gestartet == ["voll"]
    f._verformung_mm.setze_intern(0.5)
    assert "0,15" in f._volltext.text() and "darüber" in f._volltext.text()
    f._verformung_mm.setze_intern(0.1)
    f._zeige_volltext()
    assert "nicht erreichbar" in f._volltext.text()
    f._zielart.setCurrentIndex(0)
    assert f._reduktion.zeile.isEnabled() and f._volltext.isHidden()


def test_der_sicherheitsfaktor_steht_bei_der_grenze(f):
    """Nutzer, 30.12.2026: Er entscheidet mit und steht sonst nur links unter „Material“."""
    assert f._volltext.isHidden()
    _leicht(f)
    assert "Sicherheitsfaktor 2 " in f._volltext.text() and "0,15" in f._volltext.text()


def test_genannt_wird_der_faktor_mit_dem_gerechnet_wird(f):
    """Ein geänderter Wert gilt erst im gespeicherten Profil; bis dahin rechnet der Lauf mit dem
    alten."""
    _leicht(f)
    f._sicherheit.setValue(3.0)
    assert f.aktuelle_konfiguration().material.sicherheitsfaktor == 2.0
    text = f._volltext.text()
    assert "Gerechnet wird mit Sicherheitsfaktor 2." in text and "Wert 3 " in text
    f._sicherheit.setValue(2.0)
    assert "Profil speichern" not in f._volltext.text()


def test_nach_dem_speichern_gilt_der_neue_faktor(f, tmp_path, monkeypatch):
    from PySide6 import QtWidgets

    from voxwerk.ui.qt import fenster as modul

    monkeypatch.setattr(modul, "eigene_profile", lambda: tmp_path)
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", lambda *_a, **_k: ("steif", True))
    _leicht(f)
    f._sicherheit.setValue(3.0)
    f._profil_speichern()
    assert f.aktuelle_konfiguration().material.sicherheitsfaktor == 3.0
    assert "Eingehalten wird Sicherheitsfaktor 3 " in f._volltext.text()


def test_die_hilfe_steht_auch_bei_fester_reduktion(f):
    """Nutzer, 30.12.2026: sobald „Verformung begrenzen“ angehakt ist."""
    f._verformung_an.setChecked(True)
    assert f.gestartet == ["voll"] and "0,15" in f._volltext.text()
    # Die Festigkeit wird hier nur geprüft, nicht eingehalten: kein Satz zum Sicherheitsfaktor.
    assert "Sicherheitsfaktor" not in f._volltext.text()
    assert f._reduktion.zeile.isEnabled() and f._verformung_mm.isEnabled()
    f._verformung_mm.setze_intern(0.1)
    assert "nicht erreichbar" in f._volltext.text()
    f._verformung_an.setChecked(False)
    assert f._volltext.isHidden()


def test_ohne_nachweis_gibt_es_keine_hilfe_bei_fester_reduktion(f):
    f._nachweis_an.setChecked(False)
    f._verformung_an.setChecked(True)
    assert f.gestartet == [] and f._volltext.isHidden()
    f._nachweis_an.setChecked(True)
    assert f.gestartet == ["voll"] and "0,15" in f._volltext.text()


def test_die_hilfe_wird_nur_einmal_gerechnet(f):
    _leicht(f)
    f._zielart.setCurrentIndex(0)
    _leicht(f)
    assert f.gestartet == ["voll"]


def test_ohne_grenze_startet_nichts(f):
    _leicht(f)
    f._verformung_an.setChecked(False)
    f._generieren()
    assert f.gestartet == ["voll"] and "Verformungsgrenze" in f.meldungen[-1]


def test_mit_grenze_startet_die_suche(f):
    _leicht(f)
    f._verformung_an.setChecked(True)
    f._generieren()
    assert f.gestartet[-1]["suche"] is True


def test_die_wahl_steht_im_projekt(f, tmp_path):
    _leicht(f)
    assert f._speichere_projekt(f._projektdatei)
    assert pd.lies_projekt(f._projektdatei).optimierung.so_leicht_wie_moeglich
    f._zielart.setCurrentIndex(0)
    f._setze_extras_aus_projekt()  # der Stand beim Öffnen: ohne die Suche
    assert not f._leicht()


def _ergebnis(f, reduktionen: dict[int, float]) -> tuple[Suchwerk, Suchergebnis]:
    werk = Suchwerk(f.pfad, lambda _n: Path("."))
    befunde = []
    for reduktion, verformung in reduktionen.items():
        ordner = pd.naechster_lauf(f._projektdatei)
        ordner.mkdir(parents=True)
        (ordner / "status.json").write_text("{}", encoding="utf-8")
        werk.ordner.append(ordner)
        befunde.append(Rundenbefund(reduktion, {"verformung": verformung}, ordner=ordner))
    return werk, Suchergebnis(tuple(befunde), "Kein Ergebnis hält alle Grenzen ein.", 2)


def test_das_beste_wird_gezeigt_und_die_runden_benannt(f, monkeypatch):
    werk, ergebnis = _ergebnis(f, {70: 1.2, 55: 0.8, 62: 1.1})
    gezeigt: list[Path] = []
    monkeypatch.setattr(f, "_zeige_ergebnis", gezeigt.append)
    monkeypatch.setattr(f, "_zeige_bericht", lambda _p: None)
    f._laufwerk = werk
    f._suche_fertig(ergebnis)
    assert gezeigt == [ergebnis.befunde[1].ordner]
    assert f._reduktion.value() == 55
    namen = {x.ordner: x.name for x in pd.lies_laeufe(f._projektdatei)}
    assert "Ergebnis" in namen[ergebnis.befunde[1].ordner]
    assert "hält nicht" in namen[ergebnis.befunde[0].ordner]


def test_haelt_nichts_steht_das_da(f, monkeypatch):
    werk, ergebnis = _ergebnis(f, {70: 1.4, 50: 1.2})
    monkeypatch.setattr(f, "_zeige_ergebnis", lambda _p: None)
    monkeypatch.setattr(f, "_zeige_bericht", lambda _p: None)
    vorher = f._reduktion.value()
    f._laufwerk = werk
    f._suche_fertig(ergebnis)
    assert "Kein Ergebnis hält" in f.meldungen[-1] and f._reduktion.value() == vorher


def test_haelt_schon_das_volle_teil_nicht_zeigt_das_fenster_wo(f, monkeypatch):
    gezeigt: list[str] = []
    monkeypatch.setattr(f, "_aktualisiere_original_ansicht", lambda: None)
    monkeypatch.setattr(f, "_original_vorhanden", lambda: True)
    monkeypatch.setattr(f, "_zeige_original_ansicht", lambda: gezeigt.append("original"))
    f._laufwerk = Suchwerk(f.pfad, lambda _n: Path("."))
    f._suche_fertig(Suchergebnis((), voll_text(1.018), 2, voll_reicht_nicht=True))
    assert gezeigt == ["original"]
    assert "hält auch ohne Gewichtsreduktion nicht" in f.meldungen[-1]
    assert "„Spannung Original“" in f.meldungen[-1]


def test_mehr_reduktion_in_der_rueckfrage_rechnet_von_vorn(offen, monkeypatch):  # noqa: F811
    """Ab einem fertigen Ergebnis Material wegzunehmen, riss bei Halter1 ein Lager ab."""
    f, lauf = offen
    bestellt = int(_empfehlung().reduktion_bestellt)
    _antwort(None, monkeypatch, weiter=True, wert=bestellt + 5)
    gestartet: list = []
    monkeypatch.setattr(f, "_starte_laufwerk", lambda **_k: gestartet.append(f._letzter_lauf))
    f._frage_nach_empfehlung(lauf)
    assert gestartet[0]["warmstart_aus"] is None
