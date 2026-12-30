# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein neues Modell hat keine Bauteillage, bis der Nutzer eine festlegt (M8-Test, 24.11.2026).

Gemeldet: „wenn man ein Bauteil öffnet, ist schon eine Ausrichtung ausgewählt, aber man hat keine
festgelegt“. Das Programm legte beim Öffnen selbst die Lage „flach“ an und wählte sie. Das
Konzept sagt: „Das Programm wählt nie eine Richtung, die der Nutzer nicht genannt hat.“
"""

from __future__ import annotations

import numpy as np
import pytest
import trimesh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt")


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


@pytest.fixture
def warnungen(monkeypatch):
    """Sammelt alle Warnfenster, statt sie zu zeigen (ein offenes Fenster hielte den Test an)."""
    gesehen: list[str] = []
    for name in ("warning", "critical", "information"):
        monkeypatch.setattr(
            qt.QMessageBox, name, staticmethod(lambda *a, _n=name, **k: gesehen.append(_n) or 0)
        )
    return gesehen


def _modell_oeffnen(fenster, tmp_path, monkeypatch, modus_text: str | None = None) -> None:
    netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
    netz.apply_translation([30.0, 10.0, 5.0])
    pfad = tmp_path / "bauteil.stl"
    netz.export(pfad)
    monkeypatch.setattr(
        qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(pfad), ""))
    )

    def auswahl(_e, titel, _x, items, *a, **k):
        if "mm" in items:
            return "mm", True
        if modus_text is not None and modus_text in items:
            return modus_text, True
        return items[0], True

    monkeypatch.setattr(qt.QInputDialog, "getItem", staticmethod(auswahl))
    fenster._neu_aus_modell()


class TestKeineVorgabelage:
    def test_der_entwurf_legt_keine_lage_an(self, fenster, tmp_path, monkeypatch, warnungen):
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        assert fenster.konfiguration.bettflaechen == ()

    def test_im_menue_steht_noch_nicht_gewaehlt(self, fenster, tmp_path, monkeypatch, warnungen):
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        assert fenster._gewaehlte_lage() is None
        assert fenster._lage.count() == 1
        assert "noch nicht" in fenster._lage.itemText(0)

    def test_das_oeffnen_zeigt_das_bauteil_ohne_warnfenster(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        assert warnungen == [], "Beim Öffnen darf kein Fenster aufgehen."
        assert fenster.vorschau is not None
        assert fenster.aufbau is None
        assert "bauteil" in fenster.ansicht.actors

    def test_die_statuszeile_sagt_was_zuerst_zu_tun_ist(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        assert "Bauteillage" in fenster.statusBar().currentMessage()

    def test_uebernehmen_ohne_lage_meldet_es_und_baut_nichts(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        warnungen.clear()
        fenster._uebernehmen()
        assert warnungen == ["warning"]
        assert fenster.aufbau is None

    def test_im_isotropen_modus_bleibt_alles_wie_es_war(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        """Isotrop hat keine Drucklage; dort gibt es nichts zu wählen."""
        iso = "Isotrop (kein Druckverfahren)"
        _modell_oeffnen(fenster, tmp_path, monkeypatch, modus_text=iso)
        assert fenster.konfiguration.modus == "isotrop"
        assert warnungen == []


class TestLageAnlegenUndWaehlen:
    def _lage(self, fenster, name, normale):
        from voxwerk.ui.klick import bettflaeche_aus_klick

        flaeche = bettflaeche_aus_klick(
            fenster._system, np.array([30.0, 10.0, 0.0]), np.array(normale, float), name=name
        )
        fenster._neue.append(("bettflaeche", flaeche, None, None))
        fenster._lage_menue_auffrischen()

    def test_die_einzige_selbst_angelegte_lage_gilt(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        """Wer eine Lage anlegt, hat sie festgelegt: Sie steht danach im Menü ausgewählt."""
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        self._lage(fenster, "Bauteillage 1", (0.0, 0.0, -1.0))
        assert fenster._gewaehlte_lage() == "Bauteillage 1"

    def test_bei_zwei_lagen_ohne_wahl_bleibt_es_ungewaehlt(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        """Bei zwei Lagen entscheidet der Nutzer; das Programm nimmt nicht die erste."""
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        # Beide angelegt, ohne dass die erste je gewählt wurde: der Nutzer hat nicht entschieden.
        from voxwerk.ui.klick import bettflaeche_aus_klick

        for name, n in (("Bauteillage 1", (0.0, 0.0, -1.0)), ("Bauteillage 2", (-1.0, 0.0, 0.0))):
            flaeche = bettflaeche_aus_klick(
                fenster._system, np.array([0.0, 10.0, 5.0]), np.array(n, float), name=name
            )
            fenster._neue.append(("bettflaeche", flaeche, None, None))
        fenster._lage.blockSignals(True)
        fenster._lage.setCurrentIndex(0)
        fenster._lage.blockSignals(False)
        fenster._lage_menue_auffrischen()
        assert fenster._gewaehlte_lage() is None
        namen = [fenster._lage.itemData(i) for i in range(fenster._lage.count())]
        assert namen == [None, "Bauteillage 1", "Bauteillage 2"]

    def test_eine_getroffene_wahl_bleibt_beim_nachlegen(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        self._lage(fenster, "Bauteillage 1", (0.0, 0.0, -1.0))
        self._lage(fenster, "Bauteillage 2", (-1.0, 0.0, 0.0))
        assert fenster._gewaehlte_lage() == "Bauteillage 1"

    def test_wird_die_gewaehlte_lage_entfernt_ist_keine_gewaehlt(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        """Drei Lagen, die gewählte verschwindet, zwei bleiben: Das Programm nimmt keine davon."""
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        self._lage(fenster, "Bauteillage 1", (0.0, 0.0, -1.0))
        self._lage(fenster, "Bauteillage 2", (-1.0, 0.0, 0.0))
        self._lage(fenster, "Bauteillage 3", (0.0, 1.0, 0.0))
        assert fenster._gewaehlte_lage() == "Bauteillage 1"
        fenster._neue.pop(0)  # die gewählte Lage verschwindet
        fenster._lage_menue_auffrischen()
        assert fenster._gewaehlte_lage() is None


class TestSpeichernMitNeuerLage:
    """Gemeldet im M8-Test (24.11.2026): „Doppelte Namen in 'druckrichtungen': Bauteillage 1“.

    Ein neues Modell hat keine Vorgabelage mehr; wer eine Bettfläche anklickt und das Projekt
    speichert, bekam die Lage danach zweimal (aus der Datei und aus den noch vorgemerkten).
    """

    @staticmethod
    def _vollstaendig(fenster):
        from voxwerk.config.lesen import AuswahlAngabe
        from voxwerk.ui.klick import bettflaeche_aus_klick

        flaeche = bettflaeche_aus_klick(
            fenster._system,
            np.array([30.0, 10.0, 0.0]),
            np.array([0.0, 0.0, -1.0]),
            "Bauteillage 1",
        )
        fenster._neue.append(("bettflaeche", flaeche, None, None))

        def ebene(p, n):
            return AuswahlAngabe(
                art="ebene",
                werte={"punkt_mm": np.array(p, float), "normale": np.array(n, float)},
            )

        fenster._neue.append(("lager", "unten", ebene([0, 0, 0], [0, 0, -1]), None))
        fenster._neue.append(
            (
                "kraft",
                "oben",
                ebene([0, 0, 10], [0, 0, 1]),
                (50.0, np.array([0.0, 0.0, -1.0])),
                1,
                None,
                {},
            )
        )
        fenster._lage_menue_auffrischen()

    def test_nach_dem_speichern_steht_die_lage_nur_einmal_da(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        self._vollstaendig(fenster)
        ziel = tmp_path / "Teil.sopt"
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ziel), ""))
        )
        assert fenster._speichern_unter() is True
        namen = [b.name for b in fenster.aktuelle_konfiguration().bettflaechen]
        assert namen == ["Bauteillage 1"], namen
        assert fenster._neue == []

    def test_und_eine_zweite_lage_danach_bekommt_einen_neuen_namen(
        self, fenster, tmp_path, monkeypatch, warnungen
    ):
        _modell_oeffnen(fenster, tmp_path, monkeypatch)
        self._vollstaendig(fenster)
        ziel = tmp_path / "Teil.sopt"
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ziel), ""))
        )
        fenster._speichern_unter()
        assert fenster._vorgegebener_lagename() == "Bauteillage 2"
