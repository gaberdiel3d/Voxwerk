# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Auswahlfeld für die Flächen von Lagern und Lasten, wie in CAD-Programmen (Nutzer, 31.12.2026).

Das Fenster zeigt die gewählten Flächen als Liste. Ein Klick im Bild fügt eine Fläche hinzu, ein
zweiter auf dieselbe nimmt sie weg, ebenso das ✕ in der Liste. Strg ist nicht mehr nötig.

Hier läuft der echte `MarkierDialog`. Ändert sich die Auswahl, baut er seinen Inhalt um; die
Schritte nacheinander stehen deshalb in einer Liste.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
from PySide6 import QtCore  # noqa: E402

OBEN = (np.array([30.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
OBEN2 = (np.array([12.0, 4.0, 10.0]), np.array([0.0, 0.0, 1.0]))
UNTEN = (np.array([30.0, 10.0, 0.0]), np.array([0.0, 0.0, -1.0]))
RECHTS = (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0]))
LINKS = (np.array([0.0, 10.0, 5.0]), np.array([-1.0, 0.0, 0.0]))


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, monkeypatch, tmp_path: Path):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
    netz.apply_translation([30.0, 10.0, 5.0])
    pfad = tmp_path / "bauteil.stl"
    netz.export(pfad)
    monkeypatch.setattr(
        qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(pfad), ""))
    )
    monkeypatch.setattr(
        qt.QInputDialog,
        "getItem",
        staticmethod(
            lambda _e, _t, _x, items, *a, **k: ("mm" if "mm" in items else items[0], True)
        ),
    )
    f._neu_aus_modell()
    yield f
    f.close()


def _picke(fenster, monkeypatch, treffer, *, strg: bool = False) -> None:
    monkeypatch.setattr(type(fenster), "_picke", lambda _s, *a: treffer)
    monkeypatch.setattr(type(fenster), "_strg_gedrueckt", lambda _s: strg)
    fenster._angeklickt()


def _ablauf(fenster, start, *schritte) -> None:
    """`start` öffnet das Fenster; nach jedem Aufgehen folgt der nächste Schritt mit dem Dialog."""
    offen, fehler = list(schritte), []

    def weiter() -> None:
        bild = fenster._markierbild
        if bild is None:
            fehler.append(AssertionError("kein Fenster offen"))
            return
        try:
            schritt = offen.pop(0)
            if offen:
                QtCore.QTimer.singleShot(0, weiter)
            schritt(bild.dialog)
        except BaseException as grund:  # sonst hinge die Schleife des Dialogs
            offen.clear()
            fehler.append(grund)
            bild.dialog.reject()

    QtCore.QTimer.singleShot(0, weiter)
    start()
    if fehler:
        raise fehler[0]
    assert not offen


def _ok(dialog) -> None:
    dialog._annehmen()


@pytest.fixture
def klick(fenster, monkeypatch):
    """`klick(OBEN)` ergibt einen Schritt, der im Bild dorthin klickt."""
    return lambda treffer: lambda *_dialog: _picke(fenster, monkeypatch, treffer)


class TestAnlegen:
    def test_der_knopf_oeffnet_ein_fenster_das_auf_flaechen_wartet(self, fenster):
        fenster._markiermodus_kraft()
        warten = fenster._auswahlfenster
        assert warten.isVisible() and warten.windowTitle() == "Kraft"
        assert warten.flaechen.wartet() and warten.flaechen.texte() == []
        warten.reject()
        assert fenster._markierung == "aus" and fenster._auswahlfenster is None

    def test_weitere_klicks_ohne_strg_fuegen_flaechen_hinzu(self, fenster, klick):
        fenster._markiermodus_kraft()
        gesehen = []
        _ablauf(
            fenster,
            klick(OBEN),
            lambda d: (gesehen.append(d.flaechen.texte()), klick(RECHTS)()),
            lambda d: (gesehen.append(d.flaechen.texte()), _ok(d)),
        )
        (kraft,) = fenster.aktuelle_konfiguration().kraefte
        assert [len(t) for t in gesehen] == [1, 2] and len(kraft.auswahlen) == 2
        assert "20" in gesehen[1][1] and "10" in gesehen[1][1]  # die Maße der Fläche

    def test_das_fenster_bleibt_beim_dazuwaehlen_stehen(self, fenster, klick):
        """Es ging zu und mitten auf dem Bildschirm neu auf (Nutzer, 01.01.2027)."""
        fenster._markiermodus_lager()
        ereignisse, dialoge = [], []

        class Spion(QtCore.QObject):
            def eventFilter(self, _objekt, ereignis):  # noqa: N802
                art = ereignis.type()
                if art in (art.Show, art.Hide, art.Move):
                    ereignisse.append(art)
                return False

        spion = Spion()

        def dazu(d) -> None:
            dialoge.append(d)
            d.installEventFilter(spion)
            klick(RECHTS)()

        def pruefe(d) -> None:
            d.removeEventFilter(spion)
            assert d is dialoge[0] and d.isVisible() and ereignisse == []
            assert len(d.flaechen.texte()) == 2
            _ok(d)

        _ablauf(fenster, klick(OBEN), dazu, pruefe)

    def test_das_fenster_steht_gleich_neben_dem_bild(self, fenster, klick):
        """Nicht erst in der Mitte zeigen und dann verschieben."""
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        orte = []
        echt = MarkierDialog.showEvent

        def showEvent(self, ereignis):  # noqa: N802
            orte.append(self.pos())
            echt(self, ereignis)

        MarkierDialog.showEvent = showEvent
        try:
            fenster._markiermodus_lager()
            _ablauf(fenster, klick(OBEN), lambda d: (orte.append(d.pos()), _ok(d)))
        finally:
            del MarkierDialog.showEvent
        assert orte[0] == orte[1]

    def test_noch_einmal_anklicken_nimmt_die_flaeche_weg(self, fenster, klick):
        fenster._markiermodus_lager()
        _ablauf(fenster, klick(OBEN), klick(RECHTS), klick(OBEN2), _ok)
        (lager,) = fenster.aktuelle_konfiguration().lager
        assert len(lager.auswahlen) == 1
        assert np.allclose(lager.auswahl.werte["normale"], [1, 0, 0])

    def test_das_kreuz_in_der_liste_nimmt_die_flaeche_weg(self, fenster, klick):
        fenster._markiermodus_lager()
        _ablauf(
            fenster,
            klick(OBEN),
            klick(RECHTS),
            lambda d: d.flaechen.kreuze[0].click(),
            _ok,
        )
        (lager,) = fenster.aktuelle_konfiguration().lager
        assert np.allclose(lager.auswahl.werte["normale"], [1, 0, 0])

    def test_die_letzte_flaeche_bleibt(self, fenster, klick):
        fenster._markiermodus_lager()

        def letzte(dialog) -> None:
            assert not dialog.flaechen.kreuze[0].isEnabled()
            klick(OBEN)()
            assert "Mindestens eine" in dialog.flaechen.hinweis()
            _ok(dialog)

        _ablauf(fenster, klick(OBEN), letzte)
        assert len(fenster.aktuelle_konfiguration().lager) == 1

    def test_die_eingaben_bleiben_beim_hinzufuegen(self, fenster, klick):
        fenster._markiermodus_kraft()

        def fuelle(d) -> None:
            d._name.setText("griff")
            d._betrag.setze_intern(42.0)
            d._komponenten[0].setze_intern(30.0)
            d._offset.setze_intern(2.0)
            d._gegen.setChecked(True)
            klick(RECHTS)()

        def pruefe(d) -> None:
            assert d.windowTitle() == "Kraft"  # nicht „Kraft bearbeiten“
            assert d.name() == "griff" and d.offset_mm() == 2.0 and d.gegenanteil() == 1.0
            assert np.allclose(d.betrag_N() * d.richtung(), [30.0, 0.0, -42.0], atol=1e-2)
            _ok(d)

        _ablauf(fenster, klick(OBEN), fuelle, pruefe)
        k = fenster.aktuelle_konfiguration()
        assert k.kraefte[0].name == "griff" and len(k.geschuetzt) == 2

    def test_die_richtung_folgt_der_flaeche_solange_sie_unberuehrt_ist(self, fenster, klick):
        """Erst daneben geklickt, dann die richtige Fläche: Die Kraft drückt in die richtige."""
        fenster._markiermodus_kraft()
        _ablauf(fenster, klick(OBEN), klick(RECHTS), lambda d: d.flaechen.kreuze[0].click(), _ok)
        (kraft,) = fenster.aktuelle_konfiguration().kraefte
        assert np.allclose(kraft.kraft_N, [-100.0, 0.0, 0.0])

    def test_was_nicht_geht_steht_im_fenster(self, fenster, klick):
        """Druck von beiden Seiten hebt sich auf; das Fenster bleibt mit der alten Auswahl offen."""
        fenster._markiermodus_druck()

        def beide(d) -> None:
            klick(UNTEN)()
            assert "hebt sich" in d.flaechen.hinweis() and len(d.flaechen.texte()) == 1
            d._druck.setze_intern(1.0)
            _ok(d)

        _ablauf(fenster, klick(OBEN), beide)
        (kraft,) = fenster.aktuelle_konfiguration().kraefte
        assert len(kraft.auswahlen) == 1

    def test_ein_klick_auf_einen_drehring_waehlt_keine_flaeche(self, fenster, klick):
        fenster._markiermodus_kraft()

        def am_ring(d) -> None:
            fenster._markierbild.ringe.gefasst = True
            klick(RECHTS)()
            assert len(d.flaechen.texte()) == 1
            _ok(d)

        _ablauf(fenster, klick(OBEN), am_ring)
        assert len(fenster.aktuelle_konfiguration().kraefte[0].auswahlen) == 1

    def test_abgeschaltetes_feld_nimmt_nichts_an(self, fenster, klick):
        fenster._markiermodus_kraft()

        def aus(d) -> None:
            d.flaechen.feld.click()
            assert not d.flaechen.wartet()
            klick(RECHTS)()
            _ok(d)

        _ablauf(fenster, klick(OBEN), aus)
        assert len(fenster.aktuelle_konfiguration().kraefte[0].auswahlen) == 1

    def test_abbrechen_beendet_die_auswahl(self, fenster, klick):
        fenster._markiermodus_kraft()
        _ablauf(fenster, klick(OBEN), klick(RECHTS), lambda d: d.reject())
        assert fenster._neue == [] and fenster._markierung == "aus"
        assert fenster._auswahlfenster is None
        assert not [n for n in fenster.ansicht.actors if str(n).startswith("gewaehlt_")]

    def test_die_punktmasse_wandert_mit_der_mitte(self, fenster, klick):
        fenster._markiermodus_punktmasse()

        def abstand(d) -> None:
            assert np.allclose(d.punktmasse()[1], [30.0, 10.0, 10.0])
            d._masse.setze_intern(1e-4)
            klick(RECHTS)()

        def pruefe(d) -> None:
            punkt = d.punktmasse()[1]
            assert punkt[0] > 30.0 and punkt[2] < 10.0
            _ok(d)

        _ablauf(fenster, klick(OBEN), abstand, pruefe)

    def test_die_flaechen_sind_im_bild_nummeriert(self, fenster, klick):
        fenster._markiermodus_lager()

        def pruefe(d) -> None:
            assert [n for n in fenster.ansicht.actors if str(n).startswith("gewaehlt_")]
            _ok(d)

        _ablauf(fenster, klick(OBEN), klick(RECHTS), pruefe)
        assert not [n for n in fenster.ansicht.actors if str(n).startswith("gewaehlt_")]


def test_ein_neues_lager_verdoppelt_die_kraftpfeile_nicht(fenster):
    """Nach „Übernehmen“ heißen die Pfeile anders; der alte blieb stehen (31.12.2026)."""
    import pyvista as pv

    fenster.ansicht.add_mesh(pv.Arrow(), name="kraft1_0")
    fenster._zeige_markierungen()
    assert "kraft1_0" not in fenster.ansicht.actors


class TestStrg:
    def test_gesammeltes_steht_im_fenster_und_geht_wieder_weg(self, fenster, monkeypatch):
        fenster._markiermodus_lager()
        for ort in (OBEN, RECHTS, LINKS, OBEN2):  # die vierte ist die erste noch einmal
            _picke(fenster, monkeypatch, ort, strg=True)
        assert len(fenster._sammlung) == 2
        liste = fenster._auswahlfenster.flaechen
        assert len(liste.texte()) == 2
        liste.kreuze[0].click()
        assert len(fenster._sammlung) == 1 and len(liste.texte()) == 1


class TestBearbeiten:
    @pytest.fixture
    def mit_kraft(self, fenster, klick):
        fenster._markiermodus_kraft()

        def fuelle(d) -> None:
            d._name.setText("last")
            d._offset.setze_intern(2.0)
            _ok(d)

        _ablauf(fenster, klick(OBEN), fuelle)
        fenster._markiermodus_kraft()  # Modus aus
        fenster._vorgemerktes_uebernehmen()
        return fenster

    def test_das_feld_wartet_erst_nach_einem_druck_darauf(self, mit_kraft, klick):
        """Sonst änderte ein versehentlicher Klick ins Bild ein fertiges Lager."""

        def pruefe(d) -> None:
            assert len(d.flaechen.texte()) == 1 and not d.flaechen.wartet()
            klick(RECHTS)()
            d.reject()

        _ablauf(mit_kraft, lambda: mit_kraft._bearbeite_aus_liste("kraft", "last"), pruefe)

    def test_flaeche_hinzufuegen_baut_die_bereiche_neu(self, mit_kraft, klick):
        f = mit_kraft

        def dazu(d) -> None:
            d.flaechen.feld.click()
            klick(RECHTS)()

        def pruefe(d) -> None:
            assert d.windowTitle() == "Kraft bearbeiten" and d.offset_mm() == 2.0
            assert d.flaechen.wartet()
            _ok(d)

        _ablauf(f, lambda: f._bearbeite_aus_liste("kraft", "last"), dazu, pruefe)
        k = f.konfiguration
        assert len(k.kraefte[0].auswahlen) == 2
        assert [z.name for z in k.geschuetzt] == [
            "last - Schutzbereich 1",
            "last - Schutzbereich 2",
        ]
        assert np.allclose(k.kraefte[0].kraft_N, [0.0, 0.0, -100.0])

    def test_abbrechen_laesst_alles_wie_es_war(self, mit_kraft, klick):
        f = mit_kraft
        vorher = f.konfiguration

        def dazu(d) -> None:
            d.flaechen.feld.click()
            klick(RECHTS)()

        _ablauf(f, lambda: f._bearbeite_aus_liste("kraft", "last"), dazu, lambda d: d.reject())
        assert f.konfiguration is vorher


def test_torsion_nimmt_die_neue_bohrung_statt_der_alten(fenster, monkeypatch):
    """Eine Torsion hat genau eine Bohrung: Ein weiterer Klick ersetzt sie."""
    from voxwerk.ui.flaechen import Zylinderfund
    from voxwerk.ui.qt.fenster import Hauptfenster

    def bohrung(_s, ort):
        return Zylinderfund(np.array([0.0, 0.0, 1.0]), np.asarray(ort), 3.0, 10.0, True, 0.0, 8)

    monkeypatch.setattr(Hauptfenster, "_flaechenfund", bohrung)
    fenster._markiermodus_torsion()

    def fertig(d) -> None:
        assert len(d.flaechen.texte()) == 1
        d._torsion.setze_intern(100.0)
        _ok(d)

    _ablauf(
        fenster,
        lambda: _picke(fenster, monkeypatch, OBEN),
        lambda _d: _picke(fenster, monkeypatch, RECHTS),
        fertig,
    )
    (kraft,) = fenster.aktuelle_konfiguration().kraefte
    assert np.allclose(kraft.auswahl.werte["mittelpunkt_mm"], RECHTS[0])
