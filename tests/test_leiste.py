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
Befehle in ihrer Reihenfolge. Seit dem 23.11.2026 gibt es auch hier Reiter
(Wunsch des Nutzers nach dem Vorbild von Fusion): Die Leiste war mit 23 Knöpfen
zu breit und wurde bei schmalen Fenstern oder breiterer Schrift (Linux)
gekürzt. DATEI links und PROGRAMM rechts stehen immer da, dazwischen wählt
der Reiter, welche Gruppen sichtbar sind.

Geprüft wird das **Modell**, nicht das Aussehen: dass jeder Befehl in
genau einer Gruppe steht, eine Beschriftung und einen Hinweis hat, und
dass die Markierarten vollständig vertreten sind.
"""

from __future__ import annotations

import pytest
from hilfen_ui import befehl_zu

from voxwerk.ui.klick import ARTEN
from voxwerk.ui.qt.leiste import (
    ANORDNUNG_FEST_LINKS,
    ANORDNUNG_FEST_RECHTS,
    GRUPPEN,
    REITER,
    Befehl,
    alle_befehle,
)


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
            if befehl.menue:
                assert not befehl.ruft, "Ein Knopf mit Menü ruft selbst nichts."
            else:
                assert befehl.ruft.isidentifier()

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

    def test_jede_einwirkung_hat_einen_knopf_direkt_oder_allgemein(self):
        """Direkt wirkt auf eine angeklickte Fläche, allgemein auf das ganze Bauteil (Nutzer,
        21.12.2026)."""
        gruppen = {g.name: [b.beschriftung for b in g.befehle] for g in GRUPPEN}
        direkt = ["Kraft", "Druck", "Moment", "Torsion", "Punktmasse"]
        assert gruppen["DIREKTE EINWIRKUNGEN"] == direkt
        allgemein = ["Beschleunigung", "Schwerkraft", "Fliehkraft", "Frequenzbereich"]
        assert gruppen["ALLGEMEINE EINWIRKUNGEN"] == allgemein
        assert "Federlager" in gruppen["MARKIEREN"]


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


class TestDieReiter:
    def test_jede_gruppe_steht_an_genau_einer_stelle(self):
        """Fest links, in einem Reiter oder fest rechts -- keine fehlt, keine doppelt."""
        namen = [g.name for g in GRUPPEN]
        angeordnet = [
            *ANORDNUNG_FEST_LINKS,
            *(n for _reiter, gruppen in REITER for n in gruppen),
            *ANORDNUNG_FEST_RECHTS,
        ]
        assert sorted(angeordnet) == sorted(namen)

    def test_die_reiter_sind_wie_vereinbart(self):
        assert ANORDNUNG_FEST_LINKS == ("DATEI",)
        assert ANORDNUNG_FEST_RECHTS == ("PROGRAMM",)
        assert REITER == (
            (
                "VORBEREITEN",
                (
                    "MARKIEREN",
                    "DIREKTE EINWIRKUNGEN",
                    "ALLGEMEINE EINWIRKUNGEN",
                    "WERKZEUGE",
                ),
            ),
            ("RECHNEN", ("RECHNEN",)),
            ("ERGEBNIS", ("ÖFFNEN IN",)),
        )

    def test_werkzeuge_und_hilfe_sind_zusammengefasst(self):
        """Bei 1280 Bildpunkten passte die Leiste nicht ins Fenster (Nutzer, 27.12.2026)."""
        gruppen = {g.name: [b.beschriftung for b in g.befehle] for g in GRUPPEN}
        assert gruppen["WERKZEUGE"] == ["Symmetrie", "Beste Lage", "Messen"]
        assert gruppen["PROGRAMM"] == ["Hilfe"]
        symmetrie = [b.beschriftung for b in befehl_zu("symmetrie").menue]
        assert symmetrie == ["Mitte", "Senkrecht", "Durch Linie", "Drehsymmetrie"]
        hilfe = [b.kennung for b in befehl_zu("programm.hilfe").menue]
        assert hilfe[:2] == ["programm.anleitung", "programm.discord"]

    def test_das_material_steht_nicht_in_der_leiste(self):
        """Hersteller, Material, Profil, Werte und Profil speichern stehen im Bereich
        "Material" links; dieselben Knöpfe oben waren doppelt (Nutzer, 23.11.2026)."""
        assert not {b.kennung for b in alle_befehle() if b.kennung.startswith("werkstoff.")}
        assert "WERKSTOFF" not in {g.name for g in GRUPPEN}

    def test_die_reiternamen_sind_eindeutig_und_in_versalien(self):
        namen = [n for n, _g in REITER]
        assert len(namen) == len(set(namen))
        assert all(n == n.upper() and n.strip() for n in namen)


class _Fenster:
    """Ein Fenster, an dem jede Methode existiert und nichts tut."""

    def __getattr__(self, name: str):
        return lambda *a, **k: None


class TestDieLeisteAlsWidget:
    @pytest.fixture
    def leiste(self):
        pytest.importorskip("PySide6.QtWidgets")
        from PySide6 import QtWidgets

        from voxwerk.ui.qt.leiste import baue_leiste

        _app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        widget, knoepfe = baue_leiste(_Fenster())
        return widget, knoepfe

    def test_jeder_befehl_hat_einen_knopf(self, leiste):
        _widget, knoepfe = leiste
        assert set(knoepfe) == {b.kennung for b in alle_befehle()}

    def test_menueknopf_klappt_auf_und_zeigt_die_aktive_wahl(self, leiste):
        from PySide6 import QtWidgets

        _widget, knoepfe = leiste
        knopf = knoepfe["symmetrie"]
        assert knopf.popupMode() is QtWidgets.QToolButton.ToolButtonPopupMode.InstantPopup
        assert knopf.menu().actions() == [
            knoepfe[f"symmetrie.{k}"] for k in ("mitte", "senkrecht", "linie", "dreh")
        ]
        assert not knopf.isChecked()
        knoepfe["symmetrie.linie"].setChecked(True)
        assert knopf.isChecked()
        knoepfe["symmetrie.linie"].setChecked(False)
        assert not knopf.isChecked()
        assert not knoepfe["programm.hilfe"].isCheckable()

    def test_es_gibt_drei_reiter(self, leiste):
        widget, _knoepfe = leiste
        assert widget.reiterleiste.count() == len(REITER)
        assert [widget.reiterleiste.tabText(i) for i in range(widget.reiterleiste.count())] == [
            n for n, _g in REITER
        ]

    def test_nur_der_gewaehlte_reiter_zeigt_seine_knoepfe(self, leiste):
        widget, knoepfe = leiste
        widget.reiterleiste.setCurrentIndex(0)
        assert knoepfe["markieren.lager"].isVisibleTo(widget)
        assert not knoepfe["rechnen.vorschau"].isVisibleTo(widget)
        widget.reiterleiste.setCurrentIndex(1)
        assert not knoepfe["markieren.lager"].isVisibleTo(widget)
        assert knoepfe["rechnen.vorschau"].isVisibleTo(widget)
        widget.reiterleiste.setCurrentIndex(2)
        assert not knoepfe["rechnen.vorschau"].isVisibleTo(widget)

    def test_datei_und_programm_bleiben_in_jedem_reiter_sichtbar(self, leiste):
        widget, knoepfe = leiste
        for nummer in range(widget.reiterleiste.count()):
            widget.reiterleiste.setCurrentIndex(nummer)
            for kennung in ("datei.neu", "datei.oeffnen", "datei.speichern", "programm.hilfe"):
                assert knoepfe[kennung].isVisibleTo(widget), (nummer, kennung)

    def test_die_leiste_startet_im_ersten_reiter(self, leiste):
        widget, _knoepfe = leiste
        assert widget.reiterleiste.currentIndex() == 0

    def test_die_leiste_wird_nicht_hoeher_als_noetig(self, leiste):
        """Im Fenster teilt sich die Leiste den Platz mit der 3D-Ansicht: Sie darf
        nicht mitwachsen (23.11.2026: mit dem Reiter-Stapel wurde sie halb so hoch
        wie das Fenster)."""
        from PySide6 import QtCore, QtWidgets

        widget, _knoepfe = leiste
        rahmen = QtWidgets.QWidget()
        anordnung = QtWidgets.QVBoxLayout(rahmen)
        anordnung.setContentsMargins(0, 0, 0, 0)
        anordnung.addWidget(widget)
        # Wie im Fenster: eine Ansicht mit der Voreinstellung und ohne Dehnungsfaktor.
        anordnung.addWidget(QtWidgets.QSplitter(QtCore.Qt.Orientation.Vertical))
        rahmen.resize(1400, 900)
        rahmen.show()
        QtWidgets.QApplication.processEvents()
        assert widget.height() <= widget.sizeHint().height() + 2, (
            widget.height(),
            widget.sizeHint().height(),
        )
