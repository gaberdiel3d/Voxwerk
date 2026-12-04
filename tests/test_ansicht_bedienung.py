# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bedienung der 3D-Ansicht: Maus und Tastenkürzel (15.11.2026, Maus geändert 16.11.2026).

Wunsch des Nutzers: rechte Maustaste = Bauteil verschieben, Mausrad gedrückt = drehen, Doppelklick
aufs Mausrad = Bauteil ganz ins Bild (Home), Rad scrollen = zoomen, die linke Taste nur zum
Markieren und Bedienen; 1/2/3 = Ansichten, F = Kraft, L = Lager, Z = geschützter Bereich, alles
in den Einstellungen änderbar. (Bis zum 16.11.2026: Mausrad verschiebt, rechte Taste dreht.)
"""

from __future__ import annotations

import os

import pytest
from PySide6.QtGui import QKeySequence

from voxwerk.ui import tastenkuerzel as tk

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


class TestBelegung:
    def test_die_vorgaben_sind_die_vom_nutzer_genannten(self) -> None:
        b = tk.standardbelegung()
        assert b["ansicht_vorn"] == "1"
        assert b["ansicht_oben"] == "2"
        assert b["ansicht_rechts"] == "3"
        assert b["kraft"] == "F"
        assert b["lager"] == "L"
        assert b["geschuetzt"] == "Z"

    def test_die_vorgaben_kollidieren_nicht(self) -> None:
        tk.pruefe(tk.standardbelegung())  # wirft nicht

    def test_jede_aktion_hat_eine_beschriftung_und_eine_methode(self) -> None:
        for a in tk.AKTIONEN:
            assert a.beschriftung and a.methode.startswith("_")

    def test_dieselbe_taste_zweimal_ist_ein_fehler_mit_beiden_namen(self) -> None:
        b = tk.standardbelegung()
        b["lager"] = "F"
        with pytest.raises(ValueError, match="F") as fehler:
            tk.pruefe(b)
        text = str(fehler.value)
        assert "Kraft" in text and "Lager" in text

    def test_leer_heisst_kein_kuerzel_und_darf_mehrfach_vorkommen(self) -> None:
        b = tk.standardbelegung()
        b["lager"] = ""
        b["kraft"] = ""
        tk.pruefe(b)

    def test_gross_und_kleinschreibung_ist_dieselbe_taste(self) -> None:
        b = tk.standardbelegung()
        b["lager"] = "f"
        with pytest.raises(ValueError):
            tk.pruefe(b)

    def test_zwei_tasten_zugleich_sind_moeglich_und_kollidieren_mit_derselben_kombination(
        self,
    ) -> None:
        b = tk.standardbelegung()
        b["lager"] = "Strg+L"
        b["kraft"] = "Strg+F"
        tk.pruefe(b)  # verschiedene Kombinationen: in Ordnung
        b["kraft"] = "strg + l"
        with pytest.raises(ValueError):
            tk.pruefe(b)

    def test_mit_und_ohne_strg_sind_verschiedene_tasten(self) -> None:
        b = tk.standardbelegung()
        b["lager"] = "F"
        b["kraft"] = "Strg+F"
        tk.pruefe(b)

    def test_eine_unbekannte_aktion_wird_abgelehnt(self) -> None:
        with pytest.raises(ValueError, match="unbekannt"):
            tk.pruefe({"gibt_es_nicht": "X"})

    def test_aus_der_ablage_fehlendes_nimmt_die_vorgabe_leeres_bleibt_leer(self) -> None:
        b = tk.aus_ablage({"lager": "", "kraft": "G"})
        assert b["lager"] == ""
        assert b["kraft"] == "G"
        assert b["geschuetzt"] == "Z"


class TestMausbelegung:
    def test_die_vorgaben_sind_die_vom_nutzer_genannten(self) -> None:
        b = tk.mausbelegung_standard()
        assert b["mitte_druck"] == "drehen"
        assert b["mitte_doppel"] == "einpassen"
        assert b["rechts_druck"] == "schieben"
        assert b["rechts_doppel"] == "keine"

    def test_die_vorgaben_sind_gueltig(self) -> None:
        tk.pruefe_maus(tk.mausbelegung_standard())

    def test_ziehen_darf_schieben_oder_drehen_aber_keine_ansicht(self) -> None:
        with pytest.raises(ValueError, match="nicht möglich"):
            tk.pruefe_maus({"mitte_druck": "ansicht_oben"})

    def test_ein_doppelklick_darf_nicht_schieben(self) -> None:
        with pytest.raises(ValueError, match="nicht möglich"):
            tk.pruefe_maus({"mitte_doppel": "schieben"})

    def test_ein_unbekannter_platz_wird_abgelehnt(self) -> None:
        with pytest.raises(ValueError, match="unbekannt"):
            tk.pruefe_maus({"links_druck": "drehen"})

    def test_die_linke_taste_ist_nicht_belegbar(self) -> None:
        assert not any(p.kennung.startswith("links") for p in tk.MAUSPLAETZE)

    def test_aus_der_ablage_ungueltiges_nimmt_die_vorgabe(self) -> None:
        b = tk.maus_aus_ablage({"mitte_doppel": "schieben", "rechts_druck": "schieben"})
        assert b["mitte_doppel"] == "einpassen"
        assert b["rechts_druck"] == "schieben"


qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")


@pytest.fixture(scope="module")
def anwendung():
    return qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def stil_und_iren():
    from vtkmodules.vtkRenderingCore import (
        vtkRenderer,
        vtkRenderWindow,
        vtkRenderWindowInteractor,
    )

    from voxwerk.ui.qt.kamera import Markierstil

    fenster = vtkRenderWindow()
    fenster.SetOffScreenRendering(1)
    fenster.AddRenderer(vtkRenderer())
    iren = vtkRenderWindowInteractor()
    iren.SetRenderWindow(fenster)
    zeit = {"t": 100.0}
    stil = Markierstil(uhr=lambda: zeit["t"])
    iren.SetInteractorStyle(stil)
    yield stil, iren, zeit
    # Der VTK-Interaktor und der Stil halten einander: Ohne dieses Lösen bliebe ein Kreis, den
    # erst die Speicherbereinigung auflöst (und `test_speicher_zyklen` fände ihn).
    stil.SetInteractor(None)
    iren.SetInteractorStyle(None)
    iren.SetRenderWindow(None)


ZUSTAND_DREHEN, ZUSTAND_SCHIEBEN, KEIN_ZUSTAND = 1, 2, 0


class TestMaus:
    def test_mausrad_gedrueckt_dreht(self, stil_und_iren) -> None:
        stil, iren, _ = stil_und_iren
        iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
        iren.InvokeEvent("MiddleButtonPressEvent")
        assert stil.GetState() == ZUSTAND_DREHEN
        iren.InvokeEvent("MiddleButtonReleaseEvent")
        assert stil.GetState() == KEIN_ZUSTAND

    def test_die_rechte_taste_schiebt(self, stil_und_iren) -> None:
        stil, iren, _ = stil_und_iren
        iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
        iren.InvokeEvent("RightButtonPressEvent")
        assert stil.GetState() == ZUSTAND_SCHIEBEN
        iren.InvokeEvent("RightButtonReleaseEvent")
        assert stil.GetState() == KEIN_ZUSTAND

    def test_der_renderer_unter_der_maus_wird_bewegt(self, stil_und_iren) -> None:
        """Audit B14 (04.12.2026): Ohne `FindPokedRenderer` fehlte der aktuelle Renderer."""
        stil, iren, _ = stil_und_iren
        stil.SetCurrentRenderer(None)
        iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
        iren.InvokeEvent("RightButtonPressEvent")
        assert stil.GetCurrentRenderer() is not None
        iren.InvokeEvent("RightButtonReleaseEvent")

    @pytest.mark.parametrize(
        "folge",
        [
            ("Middle+", "Right+", "Middle-", "Right-"),
            ("Middle+", "Right+", "Right-", "Middle-"),
            ("Right+", "Middle+", "Middle-", "Right-"),
            ("Right+", "Middle+", "Right-", "Middle-"),
        ],
    )
    def test_zwei_tasten_zugleich_enden_ohne_zustand(self, stil_und_iren, folge) -> None:
        """Audit B14: Überlappende Tasten durften keinen Zustand hängen lassen."""
        stil, iren, zeit = stil_und_iren
        iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
        for schritt in folge:
            art = "Press" if schritt.endswith("+") else "Release"
            iren.InvokeEvent(f"{schritt[:-1]}Button{art}Event")
        assert stil.GetState() == KEIN_ZUSTAND
        zeit["t"] += 10.0  # kein Doppelklick
        iren.InvokeEvent("MiddleButtonPressEvent")  # und danach geht es normal weiter
        assert stil.GetState() == ZUSTAND_DREHEN
        iren.InvokeEvent("MiddleButtonReleaseEvent")
        assert stil.GetState() == KEIN_ZUSTAND

    @pytest.mark.parametrize("strg, umschalt", [(1, 0), (0, 1), (1, 1)])
    def test_mit_gedrueckter_strg_oder_umschalttaste_bleibt_die_belegung(
        self, stil_und_iren, strg, umschalt
    ) -> None:
        """Wer mit Strg mehrere Flächen sammelt, muss dabei drehen und verschieben können."""
        stil, iren, _ = stil_und_iren
        iren.SetEventInformation(10, 10, strg, umschalt, "\0", 0, None)
        iren.InvokeEvent("MiddleButtonPressEvent")
        assert stil.GetState() == ZUSTAND_DREHEN
        iren.InvokeEvent("MiddleButtonReleaseEvent")
        iren.InvokeEvent("RightButtonPressEvent")
        assert stil.GetState() == ZUSTAND_SCHIEBEN
        iren.InvokeEvent("RightButtonReleaseEvent")
        iren.InvokeEvent("LeftButtonPressEvent")
        assert stil.GetState() == KEIN_ZUSTAND  # die linke Taste bewegt auch mit Strg nichts

    def test_die_linke_taste_bewegt_nichts(self, stil_und_iren) -> None:
        stil, iren, _ = stil_und_iren
        iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
        iren.InvokeEvent("LeftButtonPressEvent")
        assert stil.GetState() == KEIN_ZUSTAND

    def test_doppelklick_aufs_mausrad_ruft_home(self, stil_und_iren) -> None:
        stil, iren, zeit = stil_und_iren
        aufrufe: list[int] = []
        stil.bei_doppelklick = aufrufe.append
        for _ in range(2):  # zwei Klicks kurz nacheinander an derselben Stelle
            iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
            iren.InvokeEvent("MiddleButtonPressEvent")
            iren.InvokeEvent("MiddleButtonReleaseEvent")
            zeit["t"] += 0.15
        assert aufrufe == ["einpassen"]

    def test_ein_einzelner_klick_ruft_kein_home(self, stil_und_iren) -> None:
        stil, iren, _ = stil_und_iren
        aufrufe: list[int] = []
        stil.bei_doppelklick = aufrufe.append
        iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
        iren.InvokeEvent("MiddleButtonPressEvent")
        iren.InvokeEvent("MiddleButtonReleaseEvent")
        assert aufrufe == []

    def test_zwei_klicks_mit_langer_pause_sind_kein_doppelklick(self, stil_und_iren) -> None:
        stil, iren, zeit = stil_und_iren
        aufrufe: list[int] = []
        stil.bei_doppelklick = aufrufe.append
        for _ in range(2):
            iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
            iren.InvokeEvent("MiddleButtonPressEvent")
            iren.InvokeEvent("MiddleButtonReleaseEvent")
            zeit["t"] += 2.0
        assert aufrufe == []

    def test_zwei_klicks_an_verschiedenen_stellen_sind_kein_doppelklick(
        self, stil_und_iren
    ) -> None:
        stil, iren, zeit = stil_und_iren
        aufrufe: list[int] = []
        stil.bei_doppelklick = aufrufe.append
        for x in (10, 200):
            iren.SetEventInformation(x, 10, 0, 0, "\0", 0, None)
            iren.InvokeEvent("MiddleButtonPressEvent")
            iren.InvokeEvent("MiddleButtonReleaseEvent")
            zeit["t"] += 0.1
        assert aufrufe == []

    def test_die_vom_qt_gemeldete_wiederholung_zaehlt_als_doppelklick(self, stil_und_iren) -> None:
        stil, iren, _ = stil_und_iren
        aufrufe: list[int] = []
        stil.bei_doppelklick = aufrufe.append
        iren.SetEventInformation(10, 10, 0, 0, "\0", 1, None)  # Qt: MouseButtonDblClick
        iren.InvokeEvent("MiddleButtonPressEvent")
        iren.InvokeEvent("MiddleButtonReleaseEvent")
        assert aufrufe == ["einpassen"]

    def test_umbelegt_schiebt_das_mausrad_und_die_rechte_taste_dreht(self, stil_und_iren) -> None:
        stil, iren, _ = stil_und_iren
        stil.belegung = {
            **tk.mausbelegung_standard(),
            "mitte_druck": "schieben",
            "rechts_druck": "drehen",
        }
        iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
        iren.InvokeEvent("MiddleButtonPressEvent")
        assert stil.GetState() == ZUSTAND_SCHIEBEN
        iren.InvokeEvent("MiddleButtonReleaseEvent")
        iren.InvokeEvent("RightButtonPressEvent")
        assert stil.GetState() == ZUSTAND_DREHEN
        iren.InvokeEvent("RightButtonReleaseEvent")

    def test_ein_platz_mit_nichts_bewegt_nichts(self, stil_und_iren) -> None:
        stil, iren, _ = stil_und_iren
        stil.belegung = {**tk.mausbelegung_standard(), "rechts_druck": "keine"}
        iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
        iren.InvokeEvent("RightButtonPressEvent")
        assert stil.GetState() == KEIN_ZUSTAND

    def test_der_doppelklick_der_rechten_taste_kann_eine_ansicht_waehlen(
        self, stil_und_iren
    ) -> None:
        stil, iren, zeit = stil_und_iren
        aufrufe: list[str] = []
        stil.bei_doppelklick = aufrufe.append
        stil.belegung = {**tk.mausbelegung_standard(), "rechts_doppel": "ansicht_oben"}
        for _ in range(2):
            iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
            iren.InvokeEvent("RightButtonPressEvent")
            iren.InvokeEvent("RightButtonReleaseEvent")
            zeit["t"] += 0.1
        assert aufrufe == ["ansicht_oben"]

    def test_ein_doppelklick_mit_nichts_belegt_tut_nichts_und_dreht_weiter(
        self, stil_und_iren
    ) -> None:
        """Rechts-Doppelklick ist vorgabemäßig leer: Zwei schnelle Klicks verschieben wie sonst."""
        stil, iren, zeit = stil_und_iren
        aufrufe: list[str] = []
        stil.bei_doppelklick = aufrufe.append
        for _ in range(2):
            iren.SetEventInformation(10, 10, 0, 0, "\0", 0, None)
            iren.InvokeEvent("RightButtonPressEvent")
            assert stil.GetState() == ZUSTAND_SCHIEBEN
            iren.InvokeEvent("RightButtonReleaseEvent")
            zeit["t"] += 0.1
        assert aufrufe == []

    def test_der_doppelklick_schiebt_nicht(self, stil_und_iren) -> None:
        stil, iren, _ = stil_und_iren
        stil.bei_doppelklick = lambda aktion: None
        iren.SetEventInformation(10, 10, 0, 0, "\0", 1, None)
        iren.InvokeEvent("MiddleButtonPressEvent")
        assert stil.GetState() == KEIN_ZUSTAND


class TestImFenster:
    @pytest.fixture
    def fenster(self, anwendung, tmp_path):
        pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
        from PySide6.QtCore import QSettings

        from voxwerk.ui.qt.fenster import Hauptfenster

        f = Hauptfenster()
        f._einstellungen = QSettings(str(tmp_path / "t.ini"), QSettings.Format.IniFormat)
        f._kuerzel_anwenden()
        yield f
        f._wache.bewache(None)
        f.close()

    def test_jede_aktion_hat_ein_kuerzel_mit_der_vorgabetaste(self, fenster) -> None:
        for a in tk.AKTIONEN:
            if a.standard:
                assert (
                    fenster._kuerzel[a.kennung]
                    .key()
                    .toString(QKeySequence.SequenceFormat.PortableText)
                    == a.standard
                )

    def test_f_legt_den_kraftmodus_an_und_ein_zweites_mal_aus(self, fenster) -> None:
        fenster._kuerzel["kraft"].activated.emit()
        assert fenster._markierung == "kraft"
        fenster._kuerzel["kraft"].activated.emit()
        assert fenster._markierung == "aus"

    def test_l_ist_lager_und_z_ist_geschuetzter_bereich(self, fenster) -> None:
        fenster._kuerzel["lager"].activated.emit()
        assert fenster._markierung == "lager"
        fenster._kuerzel["geschuetzt"].activated.emit()
        assert fenster._markierung == "geschuetzt"

    def test_die_ansichten_1_2_3_richten_die_kamera_aus(self, fenster, monkeypatch) -> None:
        gerufen: list[str] = []
        for name in ("view_xz", "view_xy", "view_yz"):
            monkeypatch.setattr(fenster.ansicht, name, lambda n=name: gerufen.append(n))
        monkeypatch.setattr(fenster.ansicht, "reset_camera", lambda: gerufen.append("einpassen"))
        for kennung in ("ansicht_vorn", "ansicht_oben", "ansicht_rechts"):
            fenster._kuerzel[kennung].activated.emit()
        assert [g for g in gerufen if g != "einpassen"] == ["view_xz", "view_xy", "view_yz"]
        assert gerufen.count("einpassen") == 3  # das ganze Bauteil bleibt im Bild

    def test_home_passt_ein_ohne_die_blickrichtung_zu_aendern(self, fenster, monkeypatch) -> None:
        gerufen: list[str] = []
        monkeypatch.setattr(fenster.ansicht, "reset_camera", lambda: gerufen.append("einpassen"))
        monkeypatch.setattr(fenster.ansicht, "view_isometric", lambda: gerufen.append("iso"))
        fenster._kamera_home()
        assert gerufen == ["einpassen"]

    def test_der_doppelklick_aufs_mausrad_ist_mit_home_verbunden(
        self, fenster, monkeypatch
    ) -> None:
        gerufen: list[str] = []
        monkeypatch.setattr(fenster.ansicht, "reset_camera", lambda: gerufen.append("einpassen"))
        fenster._kamerastil.bei_doppelklick("einpassen")
        assert gerufen == ["einpassen"]

    def test_die_mausbelegung_des_fensters_gelangt_in_den_stil(self, fenster) -> None:
        b = tk.mausbelegung_standard()
        b["rechts_druck"] = "schieben"
        b["mitte_druck"] = "drehen"
        fenster._maus_setzen(b)
        assert fenster._kamerastil.belegung["rechts_druck"] == "schieben"
        assert fenster._einstellungen.value("maus/mitte_druck") == "drehen"

    def test_eine_unsinnige_mausbelegung_wird_nicht_uebernommen(self, fenster) -> None:
        b = tk.mausbelegung_standard()
        b["mitte_doppel"] = "schieben"
        with pytest.raises(ValueError):
            fenster._maus_setzen(b)
        assert fenster._kamerastil.belegung["mitte_doppel"] == "einpassen"

    def test_geaenderte_kuerzel_gelten_sofort_und_werden_gemerkt(self, fenster) -> None:
        belegung = tk.standardbelegung()
        belegung["kraft"] = "G"
        fenster._kuerzel_setzen(belegung)
        assert (
            fenster._kuerzel["kraft"].key().toString(QKeySequence.SequenceFormat.PortableText)
            == "G"
        )
        assert fenster._einstellungen.value("tastenkuerzel/kraft") == "G"
        neu = tk.aus_ablage(fenster._kuerzel_aus_einstellungen())
        assert neu["kraft"] == "G"

    def test_ein_leeres_kuerzel_schaltet_die_taste_ab(self, fenster) -> None:
        belegung = tk.standardbelegung()
        belegung["lager"] = ""
        fenster._kuerzel_setzen(belegung)
        assert fenster._kuerzel["lager"].key().isEmpty()
        assert tk.aus_ablage(fenster._kuerzel_aus_einstellungen())["lager"] == ""

    def test_eine_doppelt_belegte_taste_wird_nicht_uebernommen(self, fenster) -> None:
        belegung = tk.standardbelegung()
        belegung["lager"] = "F"
        with pytest.raises(ValueError):
            fenster._kuerzel_setzen(belegung)
        assert (
            fenster._kuerzel["lager"].key().toString(QKeySequence.SequenceFormat.PortableText)
            == "L"
        )


class TestEinstellungsdialog:
    def test_der_dialog_zeigt_die_belegung_und_gibt_sie_zurueck(self, anwendung) -> None:
        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        d = EinstellungenDialog(
            None, kuerzel=tk.standardbelegung(), maus=tk.mausbelegung_standard()
        )
        assert d.gewaehlte_kuerzel() == tk.standardbelegung()

    def test_eine_geaenderte_taste_kommt_zurueck(self, anwendung) -> None:
        from PySide6.QtGui import QKeySequence

        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        d = EinstellungenDialog(
            None, kuerzel=tk.standardbelegung(), maus=tk.mausbelegung_standard()
        )
        d._kuerzelfelder["kraft"].setKeySequence(QKeySequence("G"))
        assert d.gewaehlte_kuerzel()["kraft"] == "G"

    def test_die_mausfelder_zeigen_die_belegung_und_geben_sie_zurueck(self, anwendung) -> None:
        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        d = EinstellungenDialog(
            None, kuerzel=tk.standardbelegung(), maus=tk.mausbelegung_standard()
        )
        assert d.gewaehlte_maus() == tk.mausbelegung_standard()
        feld = d._mausfelder["rechts_druck"]
        feld.setCurrentIndex(feld.findData("schieben"))
        assert d.gewaehlte_maus()["rechts_druck"] == "schieben"

    def test_ein_mausfeld_bietet_nur_sinnvolle_aktionen(self, anwendung) -> None:
        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        d = EinstellungenDialog(
            None, kuerzel=tk.standardbelegung(), maus=tk.mausbelegung_standard()
        )
        ziehen = {d._mausfelder["mitte_druck"].itemData(i) for i in range(4)}
        assert "ansicht_oben" not in ziehen
        doppel = {
            d._mausfelder["mitte_doppel"].itemData(i)
            for i in range(d._mausfelder["mitte_doppel"].count())
        }
        assert "schieben" not in doppel and "einpassen" in doppel

    def test_zuruecksetzen_stellt_die_vorgaben_wieder_her(self, anwendung) -> None:
        from PySide6.QtGui import QKeySequence

        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        d = EinstellungenDialog(
            None, kuerzel=tk.standardbelegung(), maus=tk.mausbelegung_standard()
        )
        d._kuerzelfelder["kraft"].setKeySequence(QKeySequence("G"))
        d._kuerzel_zuruecksetzen()
        assert d.gewaehlte_kuerzel() == tk.standardbelegung()
        assert d.gewaehlte_maus() == tk.mausbelegung_standard()

    def test_eine_doppelte_taste_sperrt_ok_und_sagt_warum(self, anwendung) -> None:
        from PySide6.QtGui import QKeySequence
        from PySide6.QtWidgets import QDialogButtonBox

        from voxwerk.ui.qt.einstellungendialog import EinstellungenDialog

        d = EinstellungenDialog(
            None, kuerzel=tk.standardbelegung(), maus=tk.mausbelegung_standard()
        )
        d._kuerzelfelder["lager"].setKeySequence(QKeySequence("F"))
        ok = d.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok)
        assert not ok.isEnabled()
        assert "Kraft" in d._kuerzelhinweis.text()
