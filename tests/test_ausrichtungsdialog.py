# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Dialog "Beste Bauteillage berechnen": Hintergrundlauf, Tabelle, Rückfrage (23.11.2026).

Der Nutzer: Nach der Berechnung wird **gefragt**, welche Lage gilt; die empfohlene ist markiert.
Bei nur einer Lage gibt es weder Berechnung noch Empfehlung. Die Kurzrechnung selbst
(`manufacturing/orientation.py`) wird hier ersetzt: Geprüft wird der Dialog, nicht die Mechanik.
"""

from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace

import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

BEISPIEL = Path(__file__).resolve().parents[1] / "examples" / "winkel_test.yaml"


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


def _befund(name: str, index: float, stuetz: float = 0.1, bett: float = 500.0):
    return SimpleNamespace(
        name=name,
        zwischenschicht=index,
        anteil_ueber_schwelle=0.1,
        stuetzbedarf=stuetz,
        bettflaeche_mm2=bett,
        bewertete_elemente=1000,
    )


def _vorschlag(warnungen=()):
    b = [
        _befund("Bauteillage 2", 0.5),
        _befund("Bauteillage 1", 1.0),
        _befund("Bauteillage 3", 2.0),
    ]
    return SimpleNamespace(
        befunde=tuple(b),
        empfohlen=b[0],
        abstand=1.0,
        support_aktiv=True,
        warnungen=tuple(warnungen),
    )


def _konfiguration(namen=("Bauteillage 1", "Bauteillage 2", "Bauteillage 3")):
    return SimpleNamespace(
        bettflaechen=tuple(SimpleNamespace(name=n) for n in namen),
        lager=(1,),
        kraefte=(1,),
        modus="fdm",
    )


def _warte(dialog, sekunden: float = 10.0) -> None:
    """Wartet, bis der Faden fertig ist, und lässt die Signale ankommen."""
    ende = time.monotonic() + sekunden
    while dialog._werk is not None and dialog._werk.isRunning() and time.monotonic() < ende:
        qt.QApplication.processEvents()
        time.sleep(0.01)
    assert dialog._werk is not None
    dialog._werk.wait(2000)
    for _ in range(5):
        qt.QApplication.processEvents()


@pytest.fixture
def dialog_mit(anwendung, monkeypatch):
    """Baut einen Dialog, dessen Kurzrechnung durch `ersatz` ersetzt ist."""
    from voxwerk.ui.qt import ausrichtungsdialog as modul

    erzeugt = []

    def bauen(ersatz, konfiguration=None):
        monkeypatch.setattr(modul, "kurzrechnung", ersatz)
        d = modul.AusrichtungsDialog(konfiguration or _konfiguration())
        erzeugt.append(d)
        return d

    yield bauen
    for d in erzeugt:
        d.close()


class TestRechnenUndFragen:
    def test_die_tabelle_zeigt_jede_lage_mit_der_empfohlenen_zuerst(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        assert d._tabelle.rowCount() == 3
        namen = [d._tabelle.item(i, 1).text() for i in range(3)]
        assert namen == ["Bauteillage 2", "Bauteillage 1", "Bauteillage 3"]
        assert "empfohlen" in d._tabelle.item(0, 5).text().lower()
        assert d._tabelle.item(1, 5).text() == ""

    def test_die_empfohlene_ist_vorgewaehlt_aber_noch_nichts_entschieden(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        assert d._tabelle.currentRow() == 0
        assert d.gewaehlt() is None  # erst "Übernehmen" entscheidet

    def test_uebernehmen_gibt_die_gewaehlte_lage_zurueck(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        d._tabelle.selectRow(1)  # der Nutzer nimmt nicht die empfohlene
        d._uebernehmen()
        assert d.gewaehlt() == "Bauteillage 1"

    def test_ohne_aenderung_bleibt_nichts_gewaehlt(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        d._keine_aenderung()
        assert d.gewaehlt() is None

    def test_der_knopf_uebernehmen_geht_erst_nach_der_rechnung(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        assert not d._knopf_uebernehmen.isEnabled()
        d.starte()
        _warte(d)
        assert d._knopf_uebernehmen.isEnabled()

    def test_die_zeilen_tragen_die_farbe_der_lage(self, dialog_mit) -> None:
        from voxwerk.ui.ausrichtung import farbe_der_lage

        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        # Farbe nach der Stelle in der Liste der Lagen der Konfiguration, nicht der Rangfolge.
        namen = [b.name for b in _konfiguration().bettflaechen]
        for i in range(3):
            name = d._tabelle.item(i, 1).text()
            bild = d._tabelle.item(i, 1).icon().pixmap(16, 16).toImage()
            assert bild.pixelColor(8, 8).name() == farbe_der_lage(namen.index(name))

    def test_der_text_ist_nur_die_empfehlung(self, dialog_mit) -> None:
        """Nutzer, 27.11.2026: nur die Lagen mit ihren Werten und „Ich empfehle …“."""
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        text = d._ergebnistext.text()
        assert text.startswith("Ich empfehle Bauteillage 2")
        assert "Abstand" not in text and "vollen" not in text

    def test_der_hinweis_zur_grenze_der_kurzrechnung_steht_im_tooltip(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        tipp = d._ergebnistext.toolTip()
        assert "vollen" in tipp and "optimierte" in tipp

    def test_warnungen_der_lagen_stehen_nicht_im_dialog(self, dialog_mit) -> None:
        """Sie kamen je Lage doppelt und sagten nichts über die Wahl (Nutzer, 27.11.2026)."""
        warnung = "Bauteillage 1: Vom geschützten Bereich 'z' liegen 4 Elemente außerhalb."
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag([warnung]))
        d.starte()
        _warte(d)
        assert "außerhalb" not in d._ergebnistext.text()

    def test_eine_nicht_moegliche_lage_wird_genannt(self, dialog_mit) -> None:
        """Sie fehlt in der Tabelle; ohne den Satz wüsste man nicht, warum."""
        warnung = (
            "Bauteillage 4: Diese Lage ist mit den Eingaben nicht möglich und wird nicht "
            "bewertet. Grund"
        )
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag([warnung]))
        d.starte()
        _warte(d)
        text = d._ergebnistext.text()
        assert "Bauteillage 4" in text and "nicht möglich" in text


class TestZwischenschichthaftung:
    """Die Haftung zwischen den Schichten unter der Last ist das wichtigste Kriterium
    (Nutzer, 23.11.2026); der Dialog stellt sie an die erste Stelle."""

    def test_die_erste_zahlenspalte_ist_die_zwischenschichthaftung(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        kopf = [d._tabelle.horizontalHeaderItem(i).text() for i in range(d._tabelle.columnCount())]
        assert "zwischen den Schichten" in kopf[2]
        assert "kleiner ist besser" in kopf[2]
        assert "Stützbedürftige Oberfläche" in kopf[3] and "Bettfläche" in kopf[4]

    def test_der_text_erklaert_sie_als_wichtigsten_punkt(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        erklaerung = d._erklaerung.text()
        assert "quer zur Schicht" in erklaerung and "zwischen den Schichten" in erklaerung
        assert "wichtigste" in erklaerung

    def test_die_zahl_der_zwischenschichthaftung_steht_in_der_tabelle(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        # mit dem eingestellten Dezimalzeichen (Audit, 31f29af)
        from voxwerk.ui.zahlen import zahl

        assert d._tabelle.item(0, 2).text() == zahl(0.5, 3)
        assert d._tabelle.item(2, 2).text() == zahl(2.0, 3)

    def test_die_empfehlung_nennt_die_zwischenschichthaftung_als_grund(self, dialog_mit) -> None:
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d.starte()
        _warte(d)
        assert "Beanspruchung zwischen den Schichten" in d._ergebnistext.text()


class TestFortschrittUndAbbruch:
    def test_die_laufende_lage_wird_genannt(self, dialog_mit) -> None:
        """Statt eines Protokolls eine Zeile: welche Lage gerade gerechnet wird."""
        d = dialog_mit(lambda k, rueckmeldung=None: _vorschlag())
        d._protokolliere("Bauteillage 2 ...")
        assert "Bauteillage 2" in d._ergebnistext.text()
        assert not hasattr(d, "_protokoll")

    def test_abbrechen_wirkt_zwischen_zwei_lagen(self, dialog_mit) -> None:
        def ersatz(k, rueckmeldung=None):
            for n in ("Bauteillage 1", "Bauteillage 2", "Bauteillage 3"):
                rueckmeldung(n)  # wirft, sobald abgebrochen wurde
                time.sleep(0.15)
            return _vorschlag()

        d = dialog_mit(ersatz)
        d.starte()
        qt.QApplication.processEvents()
        time.sleep(0.05)
        d._abbrechen()
        _warte(d)
        assert d._tabelle.rowCount() == 0
        assert d.gewaehlt() is None
        assert "abgebrochen" in d._ergebnistext.text().lower()
        assert not d._knopf_uebernehmen.isEnabled()
        # Audit B4a: „Keine Änderung“ blieb nach dem Abbruch ausgegraut.
        assert d._knopf_abbrechen.isEnabled()

    def test_schliessen_mitten_in_der_rechnung_trennt_den_faden(self, dialog_mit) -> None:
        """Audit B4b: Späte Signale trafen den geschlossenen Dialog."""
        from voxwerk.ui.qt import ausrichtungsdialog as modul

        def ersatz(k, rueckmeldung=None):
            time.sleep(0.3)
            return _vorschlag()

        d = dialog_mit(ersatz)
        d.starte()
        werk = d._werk
        d.reject()
        _warte(d)
        assert d._tabelle.rowCount() == 0
        assert werk not in modul._LAUFENDE

    def test_waehrend_der_rechnung_laeuft_ein_balken_und_der_knopf_heisst_abbrechen(
        self, dialog_mit
    ) -> None:
        def ersatz(k, rueckmeldung=None):
            time.sleep(0.3)
            return _vorschlag()

        d = dialog_mit(ersatz)
        d.starte()
        assert d._balken.isVisibleTo(d)
        assert d._knopf_abbrechen.isEnabled()
        _warte(d)
        assert not d._balken.isVisibleTo(d)


class TestFehler:
    def test_ein_fehler_der_kurzrechnung_wird_in_worten_genannt(self, dialog_mit) -> None:
        def ersatz(k, rueckmeldung=None):
            raise ValueError("Die Kurzrechnung braucht mindestens zwei Druckrichtungen.")

        d = dialog_mit(ersatz)
        d.starte()
        _warte(d)
        assert "mindestens zwei" in d._ergebnistext.text()
        assert d._tabelle.rowCount() == 0 and d.gewaehlt() is None

    def test_ein_unerwarteter_fehler_nennt_art_und_text(self, dialog_mit) -> None:
        def ersatz(k, rueckmeldung=None):
            raise RuntimeError("kaputt")

        d = dialog_mit(ersatz)
        d.starte()
        _warte(d)
        assert "RuntimeError" in d._ergebnistext.text() and "kaputt" in d._ergebnistext.text()


class TestImFenster:
    @pytest.fixture
    def fenster(self, anwendung):
        from voxwerk.ui.qt.fenster import Hauptfenster

        f = Hauptfenster(BEISPIEL)
        yield f
        f.close()

    def test_bei_einer_lage_gibt_es_nur_den_hinweis(self, fenster, monkeypatch) -> None:
        from voxwerk.ui.qt import fenster as fmodul

        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox, "information", lambda *a, **k: meldungen.append(str(a[2]))
        )
        monkeypatch.setattr(
            fmodul,
            "AusrichtungsDialog",
            lambda *a, **k: pytest.fail("Bei einer Lage darf nichts gerechnet werden."),
        )
        fenster._lage_empfehlen()
        assert len(meldungen) == 1 and "nur eine" in meldungen[0]

    def test_die_gewaehlte_lage_kommt_ins_menue(self, fenster, monkeypatch) -> None:
        from voxwerk.ui.klick import bettflaeche_aus_klick
        from voxwerk.ui.qt import fenster as fmodul

        for i, normale in enumerate(((0.0, 0.0, -1.0), (-1.0, 0.0, 0.0)), start=2):
            f = bettflaeche_aus_klick(
                fenster.aufbau.system, (0.0, 0.0, 0.0), normale, name=f"Bauteillage {i}"
            )
            fenster._neue.append(("bettflaeche", f, None, None))
        fenster._lage_menue_auffrischen()
        assert fenster._gewaehlte_lage() == "gelbe_flaeche"

        class Ersatz:
            def __init__(self, konfiguration, parent=None, laenge=None):
                self.konfiguration = konfiguration

            def exec(self):
                return qt.QDialog.DialogCode.Accepted

            def gewaehlt(self):
                return "Bauteillage 3"

            def starte(self):
                pass

        monkeypatch.setattr(fmodul, "AusrichtungsDialog", Ersatz)
        fenster._lage_empfehlen()
        assert fenster._gewaehlte_lage() == "Bauteillage 3"

    def test_ohne_entscheidung_bleibt_die_lage_wie_sie_war(self, fenster, monkeypatch) -> None:
        from voxwerk.ui.klick import bettflaeche_aus_klick
        from voxwerk.ui.qt import fenster as fmodul

        f = bettflaeche_aus_klick(
            fenster.aufbau.system, (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), name="Bauteillage 1"
        )
        fenster._neue.append(("bettflaeche", f, None, None))
        fenster._lage_menue_auffrischen()

        class Ersatz:
            def __init__(self, konfiguration, parent=None, laenge=None):
                pass

            def exec(self):
                return qt.QDialog.DialogCode.Rejected

            def gewaehlt(self):
                return None

            def starte(self):
                pass

        monkeypatch.setattr(fmodul, "AusrichtungsDialog", Ersatz)
        vorher = fenster._gewaehlte_lage()
        fenster._lage_empfehlen()
        assert fenster._gewaehlte_lage() == vorher

    def test_die_leiste_hat_den_knopf_in_vorbereiten(self, fenster) -> None:
        assert "lage.empfehlen" in fenster._knoepfe
