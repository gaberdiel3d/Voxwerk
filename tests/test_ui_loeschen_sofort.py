# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Gelöschte Definitionen verschwinden sofort aus dem 3D-Bild (M8-Test, 24.11.2026).

Gemeldet: „wenn man Definitionen löscht, bleiben sie trotzdem im 3D-Bild sichtbar“. Das Bild
zeigte nach dem Schließen der Liste weiter alles, bis „Übernehmen“ die Aufgabe neu baute.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")

BEISPIEL = Path(__file__).resolve().parents[1] / "examples" / "winkel_test.yaml"

DEFINITIONEN = (
    "kraftpfeil_",
    "kraft1_",
    "lastknoten",
    "lagerumriss",
    "zone",
    "lager",
    "kraftumriss",
)


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster(BEISPIEL)
    yield f
    f.close()


def _liste_beantwortet_mit(monkeypatch, aendern) -> None:
    """Ersetzt den Listen-Dialog durch eine Antwort, die die Konfiguration verändert."""
    from voxwerk.ui.qt import fenster as modul

    class Antwort:
        wunsch = None

        def __init__(self, konfiguration, *_args, **_kwargs):
            self.konfiguration = aendern(konfiguration)

        def exec(self):
            return modul.QtWidgets.QDialog.DialogCode.Accepted

    monkeypatch.setattr(modul, "LastenDialog", Antwort)


def _definitionen_im_bild(fenster) -> list[str]:
    return sorted(n for n in fenster.ansicht.actors if str(n).startswith(DEFINITIONEN))


class TestLoeschenInDerListe:
    def test_das_beispiel_zeigt_zuerst_definitionen(self, fenster):
        """Ausgangslage: Lager, Kraft und Zonen stehen im Bild."""
        assert _definitionen_im_bild(fenster)

    def test_alles_geloescht_nichts_bleibt_im_bild(self, fenster, monkeypatch):
        _liste_beantwortet_mit(
            monkeypatch, lambda k: replace(k, lager=(), kraefte=(), geschuetzt=())
        )
        fenster._lasten_bearbeiten()
        assert _definitionen_im_bild(fenster) == []
        for art in ("lager", "kraft", "geschuetzt", "pfeile"):
            assert fenster.gezeigt.get(art, 0) == 0, art

    def test_nur_die_kraft_geloescht_lager_und_zonen_bleiben(self, fenster, monkeypatch):
        _liste_beantwortet_mit(monkeypatch, lambda k: replace(k, kraefte=()))
        fenster._lasten_bearbeiten()
        im_bild = _definitionen_im_bild(fenster)
        assert not any(n.startswith(("kraftpfeil_", "kraft1_", "kraft_flaeche")) for n in im_bild)
        assert fenster.gezeigt.get("kraft", 0) == 0
        assert fenster.gezeigt.get("lager", 0) > 0, "Das Lager gehört weiter ins Bild."
        assert fenster.gezeigt.get("geschuetzt", 0) > 0, "Die Zonen auch."

    def test_die_einfaerbung_der_geloeschten_flaeche_geht_zurueck(self, fenster, monkeypatch):
        from voxwerk.ui.qt.szene import FARBE_BAUTEIL, FARBFELD, _rgb

        _liste_beantwortet_mit(monkeypatch, lambda k: replace(k, lager=(), kraefte=()))
        fenster._lasten_bearbeiten()
        netz = fenster.ansicht.actors["bauteil"].mapper.dataset
        assert np.all(np.asarray(netz.cell_data[FARBFELD]) == _rgb(FARBE_BAUTEIL))

    def test_die_aufgabe_gilt_danach_als_veraltet_und_uebernehmen_geht_noch(
        self, fenster, monkeypatch
    ):
        _liste_beantwortet_mit(monkeypatch, lambda k: replace(k, geschuetzt=()))
        fenster._lasten_bearbeiten()
        assert fenster._veraltet
        fenster._uebernehmen()  # baut neu, ohne Absturz
        assert not fenster._veraltet

    def test_ein_abbruch_der_liste_aendert_das_bild_nicht(self, fenster, monkeypatch):
        from voxwerk.ui.qt import fenster as modul

        vorher = _definitionen_im_bild(fenster)

        class Abbruch:
            def __init__(self, *_a, **_k):
                pass

            def exec(self):
                return modul.QtWidgets.QDialog.DialogCode.Rejected

        monkeypatch.setattr(modul, "LastenDialog", Abbruch)
        fenster._lasten_bearbeiten()
        assert _definitionen_im_bild(fenster) == vorher


class TestNeueMarkierungNachDemOeffnen:
    def test_ein_neues_lager_ist_sofort_zu_sehen(self, fenster):
        """Nach dem Öffnen eines Projekts gibt es keine Vorschau; die Markierung zeigte sich
        dort erst nach „Übernehmen“."""
        from voxwerk.config.lesen import AuswahlAngabe

        fenster._neue.append(
            (
                "lager",
                "seite",
                AuswahlAngabe(
                    art="ebene",
                    werte={
                        "punkt_mm": np.array([60.0, 0.0, 0.0]),
                        "normale": np.array([1.0, 0.0, 0.0]),
                    },
                ),
                None,
            )
        )
        fenster._zeige_markierungen()
        assert "lager_flaeche" in fenster.ansicht.actors


class TestKraftpfeile:
    def test_ein_geloeschter_pfeil_bleibt_nicht_stehen(self, fenster, monkeypatch):
        """Die Pfeile wurden nie aufgeräumt: Es blieb, was in der Szene schon stand."""
        from voxwerk.ui.qt.szene import zeichne_markierungen

        n = fenster._gedrehtes_netz()
        k = fenster.konfiguration
        zeichne_markierungen(fenster.ansicht, fenster.aufbau.system, k, *n)
        assert any(a.startswith("kraftpfeil_") for a in fenster.ansicht.actors)
        zeichne_markierungen(fenster.ansicht, fenster.aufbau.system, replace(k, kraefte=()), *n)
        assert not any(a.startswith("kraftpfeil_") for a in fenster.ansicht.actors)


class TestFedernUndKanten:
    def test_ein_federlager_wird_gezeigt(self, fenster):
        """Audit B15 (04.12.2026): Federlager wurden beim Markieren gar nicht gezeichnet."""
        from voxwerk.config.lesen import FederAngabe
        from voxwerk.ui.qt.szene import zeichne_markierungen

        k = fenster.konfiguration
        feder = FederAngabe(
            name="feder", auswahl=k.lager[0].auswahl, steifigkeit_N_mm=np.array([0, 0, 100.0])
        )
        k = replace(k, lager=k.lager[1:], federn=(feder,))
        gezeigt = zeichne_markierungen(
            fenster.ansicht, fenster.aufbau.system, k, *fenster._gedrehtes_netz()
        )
        assert gezeigt.get("feder", 0) > 0
        assert "feder_flaeche" in fenster.ansicht.actors

    def test_die_kanten_folgen_der_durchsichtigkeit(self, fenster):
        """Audit B15: Wird das Bauteil durchsichtig, zeigen die Kanten wieder die verdeckten."""
        from voxwerk.ui.darstellung import Darstellung
        from voxwerk.ui.qt.szene import _kantenregister, zeichne_markierungen

        k = fenster.konfiguration
        n = fenster._gedrehtes_netz()
        halb = Darstellung(deckkraft=0.5)
        leer = replace(k, lager=(), kraefte=(), geschuetzt=(), federn=())
        zeichne_markierungen(fenster.ansicht, fenster.aufbau.system, leer, *n, darstellung=halb)
        zeichne_markierungen(fenster.ansicht, fenster.aufbau.system, k, *n, darstellung=halb)
        durchsichtig = fenster.ansicht.actors["bauteil"].prop.opacity < 1.0
        assert durchsichtig
        assert _kantenregister(fenster.ansicht)
        for kanten in _kantenregister(fenster.ansicht).values():
            assert kanten.massiv is not durchsichtig
