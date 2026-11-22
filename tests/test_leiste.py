# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Befehlsleiste: jede Funktion ein Knopf.

**Woher die Form kommt.** Der Nutzer wollte eine Leiste wie in den
CAD-Programmen (Bild aus Fusion) und gab SolidCraft als Vorlage.
Dessen Leiste ist **datengetrieben** beschrieben
(`crates/ui-egui/src/workspace.rs`):

    Section { tab: "MODEL", panel: "CREATE", promoted: 3,
              ids: &["solid.extrude", "solid.revolve", "solid.hole"] }

Reiter, Gruppe, wie viele Befehle einen eigenen Knopf bekommen, und die
Befehle in ihrer Reihenfolge. Genau das steht hier -- ohne Reiter, denn
wir haben rund fünfzehn Befehle und nicht mehrere hundert.

Geprüft wird das **Modell**, nicht das Aussehen: dass jeder Befehl in
genau einer Gruppe steht, eine Beschriftung und einen Hinweis hat, und
dass die Markierarten vollständig vertreten sind.
"""

from __future__ import annotations

import pytest
from hilfen_ui import befehl_zu

from voxwerk.ui.klick import ARTEN
from voxwerk.ui.qt.leiste import GRUPPEN, Befehl, alle_befehle


class TestDasModell:
    def test_es_gibt_gruppen_mit_befehlen(self):
        assert len(GRUPPEN) >= 4
        assert all(g.befehle for g in GRUPPEN)

    def test_jede_gruppe_hat_eine_ueberschrift(self):
        for gruppe in GRUPPEN:
            assert gruppe.name.strip()
            assert gruppe.name == gruppe.name.upper(), "Überschriften stehen in Versalien."

    def test_jeder_befehl_hat_beschriftung_und_hinweis(self):
        for befehl in alle_befehle():
            assert befehl.beschriftung.strip()
            assert len(befehl.hinweis) > 20, f"'{befehl.kennung}' erklärt sich nicht"

    def test_die_kennungen_sind_eindeutig(self):
        kennungen = [b.kennung for b in alle_befehle()]
        assert len(kennungen) == len(set(kennungen))

    def test_jeder_befehl_nennt_die_methode_des_fensters(self):
        """Die Leiste ruft nichts selbst -- sie zeigt nur auf das Fenster."""
        for befehl in alle_befehle():
            assert befehl.ruft.startswith("_") or befehl.ruft.isidentifier()

    def test_ein_befehl_laesst_sich_nachschlagen(self):
        befehl = befehl_zu("markieren.lager")
        assert isinstance(befehl, Befehl)
        assert befehl.beschriftung

    def test_ein_unbekannter_name_wird_gemeldet(self):
        with pytest.raises(KeyError, match="gibtsnicht"):
            befehl_zu("gibtsnicht")


class TestDieMarkierarten:
    def test_jede_art_hat_einen_knopf(self):
        """Das war der Wunsch: jede Funktion ein Knopf statt eines
        Auswahlmenüs."""
        kennungen = {b.kennung for b in alle_befehle()}
        for art in ARTEN:
            assert f"markieren.{art}" in kennungen, f"'{art}' fehlt in der Leiste"

    def test_sie_sind_umschaltknoepfe(self):
        """Genau eine Art ist aktiv, oder keine."""
        for art in ARTEN:
            assert befehl_zu(f"markieren.{art}").schaltet

    def test_und_stehen_in_einer_gruppe(self):
        gruppen = {g.name for g in GRUPPEN for b in g.befehle if b.kennung.startswith("markieren.")}
        assert len(gruppen) == 1


class TestDieSymbole:
    def test_jeder_befehl_hat_ein_symbol(self):
        from voxwerk.ui.qt.leiste import SYMBOLE

        for befehl in alle_befehle():
            assert befehl.symbol in SYMBOLE, f"'{befehl.kennung}' hat kein Symbol"

    def test_sie_lassen_sich_zeichnen(self):
        """Gezeichnet wird mit QPainter -- keine neue Abhängigkeit."""
        pytest.importorskip("PySide6.QtWidgets")
        from PySide6 import QtWidgets

        from voxwerk.ui.qt.leiste import SYMBOLE, male_symbol

        _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        for name in SYMBOLE:
            bild = male_symbol(name, 32)
            assert not bild.isNull()
            assert bild.width() == 32

    def test_ein_unbekanntes_symbol_wird_gemeldet(self):
        pytest.importorskip("PySide6.QtWidgets")
        from PySide6 import QtWidgets

        from voxwerk.ui.qt.leiste import male_symbol

        _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        with pytest.raises(KeyError, match="gibtsnicht"):
            male_symbol("gibtsnicht", 32)


class TestDieFarbenPassenZurSzene:
    def test_lager_kraft_und_geschuetzt_tragen_ihre_farbe(self):
        """Der Knopf soll dieselbe Farbe zeigen wie die Markierung im
        Bild -- sonst muss man sie sich merken."""
        from voxwerk.ui.qt.szene import (
            FARBE_GESCHUETZT,
            FARBE_KRAFT,
            FARBE_LAGER,
        )

        assert befehl_zu("markieren.lager").farbe == FARBE_LAGER
        assert befehl_zu("markieren.kraft").farbe == FARBE_KRAFT
        assert befehl_zu("markieren.geschuetzt").farbe == FARBE_GESCHUETZT
