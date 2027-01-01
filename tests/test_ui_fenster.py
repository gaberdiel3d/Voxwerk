# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Fenster, soweit es sich ohne Klicken pruefen laesst.

**Warum es diese Datei ueberhaupt gibt.** Festgelegt war: Alles Rechnende
liegt qt-frei in `ui/`, die Qt-Schicht wird nicht automatisch geprueft. Beim
ersten Probelauf ist dann genau das passiert, wovor die uebrigen Regeln des
Projekts schuetzen sollen: Die Konfiguration sagte `voxelgroesse_mm: 2.0`,
das Fenster machte daraus **stillschweigend 1,0 mm** -- der Schieber war
fest auf 1,0 mm begrenzt und schnitt den Wert zurecht. Statt 46.800
Elementen wurden 318.087 voxelisiert, ohne ein Wort.

Das ist kein Bedienfehler, sondern ein stiller Standardwert, und die
Projektregeln verbieten ihn ausdruecklich. Ein Mangel, der einmal durch die
Maschen ging, bekommt einen Test -- auch wenn das Fenster sonst von Hand
geprueft wird.

Geprueft wird deshalb **nur** diese eine Art Eigenschaft: dass das Fenster
die Datei wiedergibt, die es geladen hat. Kein Klicken, keine Signale, kein
pytest-qt. Fehlt PySide6, wird uebersprungen -- die Engine soll ohne Qt
laufen, und das gilt auch fuer ihre Tests.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from hilfen_ebenenfund import ebenenfund_bei

from voxwerk.config.lesen import mitgelieferte_profile

trimesh = pytest.importorskip("trimesh", reason="trimesh ist nicht installiert")
qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")

WURZEL = Path(__file__).resolve().parents[1]
BEISPIEL = WURZEL / "examples" / "test1_kragarm.yaml"


@pytest.fixture(scope="module")
def anwendung():
    """Eine QApplication fuer alle Tests -- zwei gaebe es nicht."""
    app = qt.QApplication.instance() or qt.QApplication([])
    yield app


@pytest.fixture
def fenster(anwendung):
    """Ein Fenster **ohne** geladene Konfiguration.

    Der Aufbau einer echten Aufgabe kostet Sekunden und braucht die
    Geometriedatei; hier wird nur gelesen und in die Felder geschrieben.
    """
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


class TestDasFensterGibtDieDateiWieder:
    """Was geladen wird, muss unveraendert in den Feldern stehen."""

    def test_die_voxelgroesse_wird_nicht_zurechtgeschnitten(self, fenster):
        """Der Fehler aus dem ersten Probelauf, als Test.

        `test1_kragarm.yaml` hat `voxelgroesse_mm: 2.0` bei `d_min = 6,0`.
        Die Grenze liegt also bei 2,0 mm, und der Schieber muss sie
        darstellen koennen.
        """
        from voxwerk.config.lesen import lies_konfiguration
        from voxwerk.ui.qt.fenster import SCHIEBER_JE_MM

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()

        gezeigt = fenster._voxel.value() / SCHIEBER_JE_MM
        assert gezeigt == pytest.approx(k.voxelgroesse_mm), (
            f"Die Datei sagt {k.voxelgroesse_mm} mm, das Fenster zeigt {gezeigt} mm."
        )

    def test_auch_eine_voxelgroesse_ueber_der_grenze_bleibt_stehen(self, fenster):
        """Die Regel `h <= d_min/3` ist eine **Warnung**, kein Abbruch.

        Ein Schieber, der einen gueltigen Wert nicht darstellen kann,
        veraendert die Aufgabe beim blossen Oeffnen.
        """
        from dataclasses import replace

        from voxwerk.config.lesen import lies_konfiguration
        from voxwerk.ui.qt.fenster import SCHIEBER_JE_MM

        k = replace(lies_konfiguration(BEISPIEL), voxelgroesse_mm=4.0)  # Grenze 2,0
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()

        assert fenster._voxel.value() / SCHIEBER_JE_MM == pytest.approx(4.0)

    def test_die_druckerwerte_stehen_unveraendert_in_den_feldern(self, fenster):
        from voxwerk.config.lesen import lies_konfiguration

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()

        d = k.drucker
        assert fenster._schichthoehe.value() == pytest.approx(d.schichthoehe_mm)
        # von der Waagerechten angezeigt (Nutzer, 05.12.2026), intern von der Senkrechten
        assert fenster._winkel.value() == pytest.approx(90.0 - d.ueberhangwinkel_grad)
        assert fenster._bruecke.value() == pytest.approx(d.bruecken_laenge_mm)
        assert fenster._durchmesser.value() == pytest.approx(d.min_durchmesser_xy_mm)

    def test_der_winkel_wird_von_der_waagerechten_eingegeben(self, fenster):
        """Bambu Studio, OrcaSlicer, PrusaSlicer: 30 Grad im Feld sind intern 60 Grad."""
        from voxwerk.config.lesen import lies_konfiguration

        fenster.pfad = BEISPIEL
        fenster.konfiguration = lies_konfiguration(BEISPIEL)
        fenster._fuelle_felder()
        fenster._winkel.setValue(30.0)
        assert fenster._drucker_vorgaben().ueberhangwinkel_grad == pytest.approx(60.0)
        assert "von der Waagerechten" in fenster._winkel.toolTip()

    def test_die_reduktion_steht_unveraendert_da(self, fenster):
        from voxwerk.config.lesen import lies_konfiguration

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()
        assert fenster._reduktion.value() == pytest.approx(k.ziel.wert)


class TestWasDerDialogZurueckgibt:
    """`aktuelle_konfiguration` ist das, was gespeichert oder gerechnet wird."""

    def test_ohne_aenderung_kommt_dasselbe_heraus(self, fenster):
        """Oeffnen und sofort speichern darf nichts veraendern."""
        from voxwerk.config.lesen import lies_konfiguration

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()

        zurueck = fenster.aktuelle_konfiguration()
        assert zurueck.voxelgroesse_mm == pytest.approx(k.voxelgroesse_mm)
        assert zurueck.drucker == k.drucker
        assert zurueck.ziel.einheit == k.ziel.einheit
        assert zurueck.ziel.wert == pytest.approx(k.ziel.wert)
        assert zurueck.material_name == k.material_name

    def test_eine_aenderung_am_schieber_kommt_an(self, fenster):
        from voxwerk.config.lesen import lies_konfiguration

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()

        fenster._reduktion.setValue(42)
        assert fenster.aktuelle_konfiguration().ziel.wert == pytest.approx(42.0)


class TestMarkierungenKommenInDieKonfiguration:
    """Vom Klick bis in die Datei -- ohne zu klicken.

    Geklickt wird im Spike (`spikes/m8_markieren.py`); dort ist geprueft,
    dass Bildschirmpunkt, Zelle und Normale zusammenpassen. Hier geht es um
    das Stueck danach: Was das Fenster aus einer Markierung macht.
    """

    def _geladen(self, fenster):
        from voxwerk.config.lesen import lies_konfiguration

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()
        return k

    def test_ein_markiertes_lager_kommt_dazu(self, fenster):
        import numpy as np

        from voxwerk.ui.klick import auswahl_aus_klick

        k = self._geladen(fenster)
        system = _system()
        angabe = auswahl_aus_klick(
            system,
            (1.0, 2.0, 3.0),
            (0.0, 0.0, 1.0),
            art="lager",
            fund=ebenenfund_bei((1.0, 2.0, 3.0), (0.0, 0.0, 1.0)),
        )
        fenster._neue.append(("lager", "neues_lager", angabe, None))

        zurueck = fenster.aktuelle_konfiguration()
        assert len(zurueck.lager) == len(k.lager) + 1
        assert zurueck.lager[-1].name == "neues_lager"
        assert np.allclose(zurueck.lager[-1].auswahl.werte["punkt_mm"], [1.0, 2.0, 3.0])

    def test_was_in_der_datei_stand_bleibt_stehen(self, fenster):
        """Ein Klick ergaenzt die Aufgabe, er wirft nichts weg.

        Still zu loeschen waere die unangenehmste Art, Arbeit zu verlieren.
        """
        from voxwerk.ui.klick import auswahl_aus_klick

        k = self._geladen(fenster)
        fenster._neue.append(
            (
                "lager",
                "dazu",
                auswahl_aus_klick(
                    _system(),
                    (0, 0, 0),
                    (0, 0, 1),
                    "lager",
                    fund=ebenenfund_bei((0.0, 0.0, 0.0), (0.0, 0.0, 1.0)),
                ),
                None,
            )
        )
        zurueck = fenster.aktuelle_konfiguration()
        alte = [lg.name for lg in k.lager]
        neue = [lg.name for lg in zurueck.lager]
        assert alte == neue[: len(alte)]

    def test_eine_kraft_bekommt_ihren_betrag_und_zeigt_hinein(self, fenster):
        """Die Richtung folgt aus der Flaeche, der Betrag nicht.

        Angeklickt wird die Aussenseite; ein positiver Betrag soll in das
        Bauteil hineindruecken, die Kraft also **entgegen** der
        Flaechennormalen zeigen.
        """
        import numpy as np

        from voxwerk.ui.klick import auswahl_aus_klick

        self._geladen(fenster)
        angabe = auswahl_aus_klick(
            _system(),
            (0.0, 0.0, 10.0),
            (0.0, 0.0, 1.0),
            art="kraft",
            fund=ebenenfund_bei((0.0, 0.0, 10.0), (0.0, 0.0, 1.0)),
        )
        fenster._neue.append(
            ("kraft", "druck_von_oben", angabe, (250.0, np.array([0.0, 0.0, -1.0])), 1, None, {})
        )

        kraft = fenster.aktuelle_konfiguration().kraefte[-1]
        assert kraft.name == "druck_von_oben"
        assert np.allclose(kraft.kraft_N, [0.0, 0.0, -250.0])
        assert np.allclose(kraft.moment_Nmm, [0.0, 0.0, 0.0])

    def test_eine_bettflaeche_kommt_dazu(self, fenster):
        from voxwerk.ui.klick import bettflaeche_aus_klick

        k = self._geladen(fenster)
        flaeche = bettflaeche_aus_klick(_system(), (0.0, 0.0, 0.0), (0.0, 0.0, -1.0), "neu")
        fenster._neue.append(("bettflaeche", flaeche, None, None))

        zurueck = fenster.aktuelle_konfiguration()
        assert len(zurueck.bettflaechen) == len(k.bettflaechen) + 1
        assert zurueck.bettflaechen[-1].name == "neu"

    def test_das_ergebnis_laesst_sich_schreiben_und_wieder_lesen(self, fenster, tmp_path):
        """Die Probe, die zaehlt: Eine angeklickte Aufgabe muss eine
        gueltige Konfigurationsdatei ergeben."""
        import shutil

        from voxwerk.config.lesen import lies_konfiguration
        from voxwerk.config.schreiben import schreibe_konfiguration
        from voxwerk.ui.klick import auswahl_aus_klick

        self._geladen(fenster)
        fenster._neue.append(
            (
                "kraft",
                "seitlich",
                auswahl_aus_klick(
                    _system(),
                    (5.0, 0.0, 5.0),
                    (0.0, -1.0, 0.0),
                    "kraft",
                    fund=ebenenfund_bei((5.0, 0.0, 5.0), (0.0, -1.0, 0.0)),
                ),
                (80.0, np.array([0.0, 1.0, 0.0])),
                1,
                None,
                {},
            )
        )
        (tmp_path / "materials").mkdir()
        shutil.copy(
            mitgelieferte_profile() / "pla_basic.yaml",
            tmp_path / "materials" / "pla_basic.yaml",
        )
        ziel = schreibe_konfiguration(tmp_path / "lauf.yaml", fenster.aktuelle_konfiguration())
        wieder = lies_konfiguration(ziel)
        assert wieder.kraefte[-1].name == "seitlich"


def _system():
    """Ein Druckkoordinatensystem ohne Drehung -- die Drehung selbst prueft
    `tests/test_ui_klick.py`."""
    import numpy as np

    from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

    return Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "probe")


INHALT = b"solid ergebnis endsolid ergebnis"
"""Ein Platzhalter. Geprueft wird das Kopieren, nicht das STL-Format."""


class TestDerStlExport:
    """Konzept, "Ergebnis": "3D-Ansicht, Kennzahlen vorher und nachher,
    Warnungen, **STL-Export**".

    Die Datei schreibt der Lauf ohnehin in seinen Ergebnisordner. Nur
    findet sie dort niemand, der nicht weiß, wo der liegt -- und ein
    Ergebnis, das man nicht herausbekommt, ist kein Ergebnis.
    """

    def test_ohne_ergebnis_ist_der_eintrag_abgeschaltet(self, fenster):
        """Ein Eintrag, der nichts tun kann, darf nicht einladen."""
        assert fenster._exportieren.isEnabled() is False

    def test_mit_ergebnis_ist_er_an(self, fenster, tmp_path):
        netz = tmp_path / "ergebnis.stl"
        netz.write_bytes(INHALT)
        fenster._ergebnisnetz = netz
        fenster._export_anbieten()
        assert fenster._exportieren.isEnabled() is True

    def test_er_schreibt_die_datei_dorthin_wo_der_nutzer_sie_will(
        self, fenster, tmp_path, monkeypatch
    ):
        netz = tmp_path / "ergebnis.stl"
        netz.write_bytes(INHALT)
        ziel = tmp_path / "unterordner" / "mein_teil.stl"
        ziel.parent.mkdir()

        fenster._ergebnisnetz = netz
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(ziel), ""))
        )
        fenster._ergebnis_exportieren()

        assert ziel.read_bytes() == INHALT

    def test_abbrechen_schreibt_nichts(self, fenster, tmp_path, monkeypatch):
        """Ein leerer Dateiname heißt "abgebrochen" -- nicht "schreib
        irgendwohin"."""
        netz = tmp_path / "ergebnis.stl"
        netz.write_bytes(INHALT)
        fenster._ergebnisnetz = netz
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", ""))
        )
        fenster._ergebnis_exportieren()
        assert list(tmp_path.iterdir()) == [netz]

    def test_ein_fehler_wird_auf_deutsch_gemeldet_und_nicht_verschluckt(
        self, fenster, tmp_path, monkeypatch
    ):
        """Projektregel: deutsche Fehlermeldungen -- und keine Meldung,
        die behauptet, es sei gut gegangen."""
        import shutil

        netz = tmp_path / "ergebnis.stl"
        netz.write_bytes(INHALT)
        fenster._ergebnisnetz = netz

        def scheitert(*_args, **_kwargs):
            raise OSError("Kein Platz auf dem Gerät")

        gemeldet: list[str] = []
        monkeypatch.setattr(shutil, "copyfile", scheitert)
        monkeypatch.setattr(
            qt.QFileDialog,
            "getSaveFileName",
            staticmethod(lambda *a, **k: (str(tmp_path / "ziel.stl"), "")),
        )
        monkeypatch.setattr(
            qt.QMessageBox,
            "critical",
            staticmethod(lambda _eltern, _titel, text, *a, **k: gemeldet.append(text)),
        )
        fenster._ergebnis_exportieren()

        assert gemeldet, "Der Fehler wurde verschluckt."
        assert "Kein Platz auf dem Gerät" in gemeldet[0]
        assert not (tmp_path / "ziel.stl").exists()

    def test_ein_neuer_aufbau_schaltet_ihn_wieder_ab(self, fenster, tmp_path):
        """Ein altes Ergebnis passt nicht zu einem neuen Gitter. Es
        weiter zum Export anzubieten hieße, ein Bauteil auszugeben, das
        zu den Zahlen daneben nicht gehört."""
        netz = tmp_path / "ergebnis.stl"
        netz.write_bytes(INHALT)
        fenster._ergebnisnetz = netz
        fenster._export_anbieten()
        assert fenster._exportieren.isEnabled() is True

        fenster._ergebnisnetz = None
        fenster._export_anbieten()
        assert fenster._exportieren.isEnabled() is False


class TestDerOptimierteKoerper:
    """Die Ansicht „Optimierter Körper" entfällt (Nutzer, 09.11.2026: dieselbe wie „Ergebnis").

    Die Datei `ergebnis_optimiert.stl` bleibt für den STEP-Export gemerkt.
    """

    def _fertig(self, fenster, ziel, monkeypatch):
        gezeigt: list[str] = []
        monkeypatch.setattr(fenster, "_ansicht_gewaehlt", lambda name: gezeigt.append(name))
        monkeypatch.setattr(fenster, "_zeige_bericht", lambda datei: None)
        fenster._lauf_fertig(0, str(ziel))
        return gezeigt

    def _eintraege(self, fenster) -> list[str]:
        return [fenster._ansichtswahl.itemText(i) for i in range(fenster._ansichtswahl.count())]

    def test_es_gibt_keine_zusatzansicht_mehr(self, fenster, tmp_path, monkeypatch):
        (tmp_path / "ergebnis.stl").write_bytes(INHALT)
        (tmp_path / "ergebnis_optimiert.stl").write_bytes(INHALT)
        gezeigt = self._fertig(fenster, tmp_path, monkeypatch)
        assert "Optimierter Körper" not in self._eintraege(fenster)
        assert "Ergebnis" in self._eintraege(fenster)
        assert set(gezeigt) == {"Ergebnis"}

    def test_die_datei_bleibt_fuer_den_export_gemerkt(self, fenster, tmp_path, monkeypatch):
        (tmp_path / "ergebnis.stl").write_bytes(INHALT)
        (tmp_path / "ergebnis_optimiert.stl").write_bytes(INHALT)
        self._fertig(fenster, tmp_path, monkeypatch)
        assert fenster._ergebnisnetz_optimiert == tmp_path / "ergebnis_optimiert.stl"

    def test_ohne_die_datei_ist_nichts_gemerkt(self, fenster, tmp_path, monkeypatch):
        (tmp_path / "ergebnis.stl").write_bytes(INHALT)
        self._fertig(fenster, tmp_path, monkeypatch)
        assert fenster._ergebnisnetz_optimiert is None


class TestDerStepExport:
    """STEP-Export auf Wunsch: nur mit dem Netz vor dem CAD und den Exportangaben."""

    def test_ohne_ergebnis_ist_der_eintrag_abgeschaltet(self, fenster):
        assert fenster._step_exportieren.isEnabled() is False

    def test_mit_netz_und_angaben_ist_er_an(self, fenster, tmp_path):
        (tmp_path / "ergebnis.stl").write_bytes(INHALT)
        (tmp_path / "ergebnis_optimiert.stl").write_bytes(INHALT)
        (tmp_path / "export_info.json").write_text("{}", encoding="utf-8")
        fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
        fenster._ergebnisnetz_optimiert = tmp_path / "ergebnis_optimiert.stl"
        fenster._export_anbieten()
        assert fenster._step_exportieren.isEnabled() is True

    def test_ohne_die_exportangaben_bleibt_er_aus(self, fenster, tmp_path):
        """Ältere Ergebnisse haben die Angaben nicht."""
        (tmp_path / "ergebnis.stl").write_bytes(INHALT)
        (tmp_path / "ergebnis_optimiert.stl").write_bytes(INHALT)
        fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
        fenster._ergebnisnetz_optimiert = tmp_path / "ergebnis_optimiert.stl"
        fenster._export_anbieten()
        assert fenster._step_exportieren.isEnabled() is False

    def test_ein_abbruch_im_dialog_startet_nichts(self, fenster, tmp_path, monkeypatch):
        (tmp_path / "ergebnis.stl").write_bytes(INHALT)
        (tmp_path / "ergebnis_optimiert.stl").write_bytes(INHALT)
        (tmp_path / "export_info.json").write_text("{}", encoding="utf-8")
        fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
        fenster._ergebnisnetz_optimiert = tmp_path / "ergebnis_optimiert.stl"
        fenster._export_anbieten()
        monkeypatch.setattr(
            qt.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: ("", ""))
        )
        fenster._ergebnis_als_step_exportieren()
        assert fenster._stepwerk is None

    def test_ein_abbruch_bei_der_aufloesung_startet_nichts(self, fenster, tmp_path, monkeypatch):
        (tmp_path / "ergebnis.stl").write_bytes(INHALT)
        (tmp_path / "ergebnis_optimiert.stl").write_bytes(INHALT)
        (tmp_path / "export_info.json").write_text("{}", encoding="utf-8")
        fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
        fenster._ergebnisnetz_optimiert = tmp_path / "ergebnis_optimiert.stl"
        fenster._export_anbieten()
        monkeypatch.setattr(
            qt.QFileDialog,
            "getSaveFileName",
            staticmethod(lambda *a, **k: (str(tmp_path / "x.step"), "")),
        )
        monkeypatch.setattr(
            qt.QInputDialog, "getDouble", staticmethod(lambda *a, **k: (0.05, False))
        )
        fenster._ergebnis_als_step_exportieren()
        assert fenster._stepwerk is None
        assert fenster._step_exportieren.isEnabled() is True

    def test_ein_fehler_im_faden_wird_gemeldet_und_der_eintrag_wieder_frei(
        self, fenster, tmp_path, monkeypatch
    ):
        (tmp_path / "ergebnis.stl").write_bytes(INHALT)
        (tmp_path / "ergebnis_optimiert.stl").write_bytes(INHALT)
        (tmp_path / "export_info.json").write_text("{}", encoding="utf-8")
        fenster._ergebnisnetz = tmp_path / "ergebnis.stl"
        fenster._ergebnisnetz_optimiert = tmp_path / "ergebnis_optimiert.stl"
        fenster._export_anbieten()
        gemeldet: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox, "critical", staticmethod(lambda *a, **k: gemeldet.append(a[2]))
        )
        fenster._step_gescheitert("FileNotFoundError: weg")
        assert gemeldet == ["FileNotFoundError: weg"]
        assert fenster._step_exportieren.isEnabled() is True


PROJEKT = """version: 1
bauraum:
  datei: bauteil.stl
  einheit: mm
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45
  bruecken_laenge_mm: 6
  min_durchmesser_xy_mm: 6.0
  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
  richtung_wahl: flach
material: pla_basic
voxelgroesse_mm: 2.0
ziel:
  gewichtsreduktion: {prozent: 50}
lager:
  - name: links
    auswahl:
      ebene: {punkt_mm: [0, 0, 0], normale: [-1, 0, 0]}
kraefte:
  - name: rechts
    lastfall: 1
    auswahl:
      ebene: {punkt_mm: [24, 0, 0], normale: [1, 0, 0]}
    kraft_N: [0, 0, -50]
experte: {}
"""


@pytest.fixture
def geladen(fenster, tmp_path):
    """Ein Fenster mit geladener Konfiguration, **ohne** Voxelisierung.

    Der Materialordner liegt eine Ebene **ueber** der Konfiguration --
    genau so, wie `examples/test1_kragarm.yaml` im Projekt liegt, und
    genau das fand die Oberflaeche vorher nicht. Zwei Profile darin,
    sonst sagt "das Menue zeigt pla_basic" nichts.
    """
    import shutil

    from voxwerk.config.lesen import lies_konfiguration

    (tmp_path / "materials").mkdir()
    quelle = mitgelieferte_profile() / "pla_basic.yaml"
    shutil.copy(quelle, tmp_path / "materials" / "pla_basic.yaml")
    # Zwei echte Profile dazu: Sie tragen Hersteller und Klasse, und
    # ohne die haetten die Filter nichts zu filtern.
    for echtes in ("bambu_pla_basic", "polymaker_petg"):
        shutil.copy(mitgelieferte_profile() / f"{echtes}.yaml", tmp_path / "materials")

    zweites = tmp_path / "materials" / "pla_gemessen.yaml"
    zweites.write_text(
        quelle.read_text(encoding="utf-8")
        .replace("name: pla_basic", "name: pla_gemessen")
        .replace("sicherheitsfaktor: 2.0", "sicherheitsfaktor: 1.5"),
        encoding="utf-8",
    )

    ordner = tmp_path / "projekt"
    ordner.mkdir()
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    datei = ordner / "lauf.yaml"
    datei.write_text(PROJEKT, encoding="utf-8")

    fenster.pfad = datei
    fenster.konfiguration = lies_konfiguration(datei)
    fenster._fuelle_felder()
    return fenster


class TestDasMaterialMenue:
    """Konzept: "Material und Druckerprofil sind Auswahlmenues (Dropdown)
    mit gespeicherten Profilen, deren Werte sich ueberschreiben lassen".

    Das Menue war gebaut und **nicht verdrahtet**: Wer darin ein anderes
    Profil auswaehlte, bekam weiter das aus der Datei. Und gesucht wurde
    `materials/` nur neben der Konfiguration, waehrend der Leser nach
    oben weitersucht -- im Beispielprojekt stand deshalb nur ein Name
    darin.
    """

    def test_es_zeigt_die_profile_aus_dem_ordner_darueber(self, geladen):
        namen = [
            geladen._materialprofil.itemText(i) for i in range(geladen._materialprofil.count())
        ]
        assert "pla_basic" in namen
        assert "pla_gemessen" in namen

    def test_es_steht_auf_dem_profil_der_datei(self, geladen):
        assert geladen._materialprofil.currentText() == "pla_basic"

    def test_ein_anderes_profil_wird_wirklich_geladen(self, geladen):
        geladen._materialprofil.setCurrentText("pla_gemessen")
        assert geladen.konfiguration.material_name == "pla_gemessen"
        assert geladen.konfiguration.material.sicherheitsfaktor == pytest.approx(1.5)
        assert geladen._sicherheit.value() == pytest.approx(1.5)

    def test_danach_ist_die_anzeige_veraltet(self, geladen):
        """Ein anderes Material ist eine andere Rechnung. Das Gitter
        steht noch, die Zahlen daneben gehoeren nicht mehr dazu."""
        geladen._materialprofil.setCurrentText("pla_gemessen")
        assert geladen._veraltet is True

    def test_ein_anderes_profil_wirft_den_entwurf_weg(self, geladen):
        """Der Entwurf gehoerte zum alten Profil. Ihn mitzunehmen hiesse,
        Werte zu mischen, die nie zusammen gemessen wurden."""
        from dataclasses import replace

        geladen._setze_material_entwurf(
            replace(geladen.konfiguration.material, sicherheitsfaktor=3.0)
        )
        assert geladen._material_entwurf is not None

        geladen._materialprofil.setCurrentText("pla_gemessen")
        assert geladen._material_entwurf is None


class TestDieMaterialmaske:
    def test_ohne_konfiguration_ist_der_knopf_abgeschaltet(self, fenster):
        assert fenster._aktion_material.isEnabled() is False

    def test_mit_konfiguration_ist_er_an(self, geladen):
        assert geladen._aktion_material.isEnabled() is True

    def test_die_maske_zeigt_die_werte_des_profils(self, geladen):
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        dialog = MaterialDialog(geladen.konfiguration.material)
        try:
            werte = dialog.werte()
            assert werte["E1_MPa"] == pytest.approx(
                geladen.konfiguration.material.steifigkeit.E1_MPa
            )
            # Die Dichte in der Einheit des Datenblatts, nicht in t/mm^3.
            assert 0.5 < werte["dichte_g_cm3"] < 5.0
        finally:
            dialog.close()

    def test_ein_wert_aus_der_datei_wird_nicht_zurechtgeschnitten(self, geladen):
        """Der Fehler des Voxelschiebers, in der Materialmaske verhindert.

        Ein Feld mit fester Spanne haette einen E-Modul von 500.000 MPa
        stillschweigend auf die Obergrenze gezogen -- und der Nutzer
        haette mit einer Zahl gerechnet, die er nie eingegeben hat.
        """
        from dataclasses import replace

        from voxwerk.ui.qt.materialdialog import MaterialDialog

        hart = replace(
            geladen.konfiguration.material,
            steifigkeit=replace(geladen.konfiguration.material.steifigkeit, E1_MPa=2.0e6),
        )
        dialog = MaterialDialog(hart)
        try:
            assert dialog.werte()["E1_MPa"] == pytest.approx(2.0e6)
        finally:
            dialog.close()

    def test_ein_geaenderter_wert_wird_zum_entwurf_und_draengt_zum_speichern(self, geladen):
        """Gerechnet wird weiter mit der Datei -- bis 'Profil speichern'
        die Werte dorthin schreibt. Ein Profil gehoert nicht in die
        Studie (Konzept), also darf das Fenster es nicht heimlich
        mitfuehren."""
        from dataclasses import replace

        geladen._setze_material_entwurf(
            replace(geladen.konfiguration.material, sicherheitsfaktor=2.5)
        )
        assert geladen._material_entwurf is not None
        assert geladen._aktion_profil.isEnabled() is True
        assert geladen._sicherheit.value() == pytest.approx(2.5)
        # Die Rechnung selbst ist unberuehrt.
        assert geladen.konfiguration.material.sicherheitsfaktor == pytest.approx(2.0)

    def test_derselbe_wert_ist_kein_entwurf(self, geladen):
        """Nach einer Maske, in der niemand etwas geaendert hat, darf
        nichts zum Speichern draengen."""
        geladen._setze_material_entwurf(geladen.konfiguration.material)
        assert geladen._material_entwurf is None
        assert geladen._aktion_profil.isEnabled() is False

    def test_der_rundweg_durch_die_maske_ist_kein_entwurf(self, geladen):
        """Dasselbe ueber die Maske selbst: Werte auslesen, Profil daraus
        bauen, hineingeben. Hier fiel die verlorene Stelle in der
        Dichteumrechnung auf (1,24e-9 -> 1,2399999999999999e-09)."""
        from voxwerk.ui.materialwerte import profil_aus_werten
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        dialog = MaterialDialog(geladen.konfiguration.material)
        try:
            zurueck = profil_aus_werten(geladen.konfiguration.material, dialog.werte())
        finally:
            dialog.close()
        geladen._setze_material_entwurf(zurueck)
        assert geladen._material_entwurf is None

    def test_das_profil_speichern_schreibt_den_entwurf(self, geladen, monkeypatch, tmp_path):
        """Und zwar in die Profildatei -- dorthin, wo das Konzept die
        Werte haben will."""
        from dataclasses import replace

        from voxwerk.config.material import lies_profil

        geladen._setze_material_entwurf(
            replace(geladen.konfiguration.material, sicherheitsfaktor=2.5)
        )
        monkeypatch.setattr(
            qt.QInputDialog, "getText", staticmethod(lambda *a, **k: ("pla_eigen", True))
        )
        geladen._profil_speichern()

        # **In den eigenen Ordner, nicht neben die Konfiguration.** Wer
        # ein Filament vermessen hat, will es in jedem Projekt
        # wiederfinden; die mitgelieferten liegen im Paket und waeren
        # beim naechsten Update weg.
        from voxwerk.config.lesen import eigene_profile

        geschrieben = eigene_profile() / "pla_eigen.yaml"
        assert geschrieben.is_file()
        assert lies_profil(geschrieben).sicherheitsfaktor == pytest.approx(2.5)
        assert geladen.konfiguration.material_name == "pla_eigen"
        assert geladen._material_entwurf is None
        assert geladen._aktion_profil.isEnabled() is False


ZWEI_LAGEN = PROJEKT.replace(
    """  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
  richtung_wahl: flach""",
    """  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
    - name: hochkant
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 1, 0]}
  richtung_wahl: hochkant""",
)
"""Zwei Kandidaten, gewaehlt ist der zweite -- so faellt auf, wenn das
Fenster einfach den ersten nimmt."""

OHNE_WAHL = ZWEI_LAGEN.replace("richtung_wahl: hochkant", "richtung_wahl: kurzsimulation")


def _projekt_mit(tmp_path: Path, yaml_text: str) -> Path:
    """Ein kleines Projekt mit Geometrie, Konfiguration und Werkstoff."""
    import shutil

    (tmp_path / "materials").mkdir(exist_ok=True)
    shutil.copy(
        mitgelieferte_profile() / "pla_basic.yaml", tmp_path / "materials" / "pla_basic.yaml"
    )
    ordner = tmp_path / "projekt"
    ordner.mkdir(exist_ok=True)
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    datei = ordner / "lauf.yaml"
    datei.write_text(yaml_text, encoding="utf-8")
    return datei


@pytest.fixture
def zwei_lagen(fenster, tmp_path):
    from voxwerk.config.lesen import lies_konfiguration

    datei = _projekt_mit(tmp_path, ZWEI_LAGEN)
    fenster.pfad = datei
    fenster.konfiguration = lies_konfiguration(datei)
    fenster._fuelle_felder()
    return fenster


@pytest.fixture
def ohne_wahl(fenster, tmp_path):
    from voxwerk.config.lesen import lies_konfiguration

    datei = _projekt_mit(tmp_path, OHNE_WAHL)
    fenster.pfad = datei
    fenster.konfiguration = lies_konfiguration(datei)
    fenster._fuelle_felder()
    return fenster


class TestDieBauteillage:
    """Konzept, M7: "Der Nutzer bestaetigt oder legt die Ausrichtung
    selbst fest."

    Das Fenster konnte Bettflaechen anklicken, aber nicht sagen, auf
    welcher gedruckt wird: Gebaut wurde immer mit `richtung_wahl` aus
    der Datei. Wer eine zweite Lage markiert hatte, musste die YAML von
    Hand aendern.
    """

    def test_das_menue_zeigt_alle_genannten_lagen(self, zwei_lagen):
        namen = [zwei_lagen._lage.itemText(i) for i in range(zwei_lagen._lage.count())]
        assert "flach" in namen
        assert "hochkant" in namen

    def test_es_steht_auf_der_wahl_aus_der_datei(self, zwei_lagen):
        assert zwei_lagen._lage.currentText() == "hochkant"

    def test_eine_andere_lage_kommt_in_die_konfiguration(self, zwei_lagen):
        zwei_lagen._lage.setCurrentText("flach")
        assert zwei_lagen.aktuelle_konfiguration().richtung_wahl == "flach"

    def test_danach_ist_die_anzeige_veraltet(self, zwei_lagen):
        """Eine andere Lage heisst anders voxelisieren -- das Gitter
        daneben gehoert nicht mehr dazu."""
        zwei_lagen._lage.setCurrentText("flach")
        assert zwei_lagen._veraltet is True


class TestOhneWahlWirdNichtsGeraten:
    """`richtung_wahl: kurzsimulation` heisst: Die Kurzrechnung soll
    vorschlagen, und **der Nutzer** entscheidet. Das Konzept ist da
    deutlich: "Das Programm waehlt nie eine Richtung, die der Nutzer
    nicht genannt hat", und der Vorschlag ist ein Vorschlag.

    Eine stillschweigend gesetzte Lage waere genau der Vorgabewert, den
    die Projektregeln verbieten -- und ein Bauteil in der falschen
    Druckrichtung sieht man dem Ergebnis nicht an.
    """

    def test_das_menue_steht_auf_nichts_gewaehlt(self, ohne_wahl):
        assert ohne_wahl._lage.currentData() is None

    def test_die_konfiguration_behaelt_die_kurzsimulation(self, ohne_wahl):
        from voxwerk.config.lesen import KURZSIMULATION

        assert ohne_wahl.aktuelle_konfiguration().richtung_wahl == KURZSIMULATION

    def test_uebernehmen_baut_nicht_und_sagt_warum(self, ohne_wahl, monkeypatch):
        gemeldet: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: gemeldet.append(text)),
        )

        def darf_nicht(*_args, **_kwargs):
            raise AssertionError("Es wurde gebaut, obwohl keine Lage gewählt ist.")

        import voxwerk.geometry_in.aufbau as aufbau

        monkeypatch.setattr(aufbau, "baue_aufgabe", darf_nicht)
        ohne_wahl._uebernehmen()

        assert gemeldet, "Es kam keine Meldung."
        assert "Bauteillage" in gemeldet[0]
        assert ohne_wahl.aufbau is None

    def test_nach_der_wahl_geht_es_weiter(self, ohne_wahl):
        ohne_wahl._lage.setCurrentText("flach")
        assert ohne_wahl.aktuelle_konfiguration().richtung_wahl == "flach"


class TestGeschuetzteBereicheAusDerAnsicht:
    """Konzept: "Kraefte, Lager, **geschuetzte Bereiche** und Bettflaechen
    werden durch Anklicken markiert."

    Die Rechnung dahinter steht in `ui/flaechen.py` und ist dort
    geprueft; am echten Teil gemessen hat sie `spikes/m8_zylinderfit.py`
    (Radius auf 0,000 mm genau). Hier geht es um den Weg danach: dass
    aus dem Fund ein Eintrag in der Konfiguration wird.
    """

    def test_die_art_hat_einen_knopf(self, fenster):
        """Seit dem 25.10.2026 ein Knopf je Art statt eines Menüs -- der
        Nutzer hatte das Menü nicht gefunden."""
        assert "markieren.geschuetzt" in fenster._knoepfe
        assert fenster._knoepfe["markieren.geschuetzt"].isCheckable()

    def test_eine_vorgemerkte_wandung_kommt_in_die_konfiguration(self, geladen):
        """Vorgemerkt heisst: beim naechsten 'Uebernehmen' dabei. Was in
        der Datei steht, bleibt stehen -- ein Klick ergaenzt."""
        from voxwerk.config.lesen import AuswahlAngabe

        vorher = len(geladen.konfiguration.geschuetzt)
        angabe = AuswahlAngabe(
            art="hohlzylinder",
            werte={
                "mittelpunkt_mm": np.array([10.0, 12.5, 15.0]),
                "achse": np.array([0.0, 1.0, 0.0]),
                "innen_radius_mm": 2.5,
                "aussen_radius_mm": 5.5,
                "laenge_mm": 25.0,
            },
        )
        geladen._neue.append(("geschuetzt", "wandung_test", angabe, None))

        zonen = geladen.aktuelle_konfiguration().geschuetzt
        assert len(zonen) == vorher + 1
        assert zonen[-1].name == "wandung_test"
        assert zonen[-1].auswahl.art == "hohlzylinder"

    def test_das_dreieck_unter_dem_klick_liegt_auf_der_getroffenen_flaeche(self, fenster):
        """Gesucht wird im **gezeigten Bauteilnetz**, nicht im Datensatz
        des Pickers: Der trifft auch einen Lagerpunkt oder einen Wuerfel
        der geschuetzten Zonen, und seine Zellennummer gilt dann dort.
        """
        from types import SimpleNamespace

        from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

        netz = trimesh.creation.cylinder(radius=5.0, height=20.0, sections=48)
        system = Druckkoordinatensystem.aus_bettflaeche(
            np.zeros(3), np.array([0.0, 0.0, 1.0]), "probe"
        )
        fenster.aufbau = SimpleNamespace(system=system, geometrie=SimpleNamespace(netz=netz))

        # Ein Punkt auf dem Mantel, auf halber Hoehe.
        ort = np.array([5.0, 0.0, 0.0])
        punkte, dreiecke, zelle = fenster._flaeche_unter_klick(ort)

        # **Nicht die Mitte des Dreiecks zaehlt, sondern das Dreieck.**
        # Die Manteldreiecke sind 20 mm lang; ihre Mitte liegt 3,3 mm vom
        # getroffenen Punkt entfernt, und trotzdem ist es das richtige.
        ecken = punkte[dreiecke[zelle]]
        radien = np.linalg.norm(ecken[:, :2], axis=1)
        assert np.allclose(radien, 5.0, atol=1e-6), (
            f"Das Dreieck gehört nicht zum Mantel, Radien {radien}."
        )
        assert float(np.min(np.linalg.norm(ecken - ort, axis=1))) < 11.0


@pytest.fixture
def mit_bohrung(geladen):
    """Ein Fenster, unter dessen Klick eine Bohrungswand liegt.

    Der Aufbau ist nachgestellt: Ihn wirklich zu bauen hiesse
    voxelisieren. Geprueft wird der Weg vom Fund zur Markierung, nicht
    die Voxelisierung.
    """
    from types import SimpleNamespace

    from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

    netz = trimesh.creation.cylinder(radius=2.0, height=25.0, sections=48)
    netz.invert()  # Normalen nach innen: eine Bohrungswand
    system = Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "probe")
    geladen.aufbau = SimpleNamespace(system=system, geometrie=SimpleNamespace(netz=netz))
    return geladen


@pytest.fixture
def mit_flaeche(geladen):
    """Dasselbe mit einer ebenen Flaeche unter dem Klick."""
    from types import SimpleNamespace

    from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

    netz = trimesh.creation.box(extents=(20.0, 8.0, 4.0))
    system = Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "probe")
    geladen.aufbau = SimpleNamespace(system=system, geometrie=SimpleNamespace(netz=netz))
    return geladen


def _dialog_antwortet(
    monkeypatch,
    name: str,
    offset: float,
    betrag: float = 100.0,
    seite: str = "beidseitig",
    annehmen: bool = True,
):
    """Den Markierdialog durch feste Antworten ersetzen."""
    from voxwerk.ui.qt import fenster as fenster_modul

    class Antwort:
        def __init__(self, art="", *_args, **_kwargs):
            self._art = art

        def unterart(self):
            return self._art

        def lastfall(self):
            return 1

        def gegenanteil(self):
            return None

        def zusatzfelder(self):
            return {}

        def richtungen(self):
            return ("x", "y", "z")

        def exec(self):
            return qt.QDialog.DialogCode.Accepted if annehmen else qt.QDialog.DialogCode.Rejected

        def name(self):
            return name

        def drehung_grad(self, stelle=0):
            return None

        def verlaengerung(self):
            return (0.0, 0.0)

        def offset_mm(self):
            return offset

        def betrag_N(self):
            return betrag

        def richtung(self):
            # Nach unten -- wie der Vorschlag bei einer Oberseite.
            return np.array([0.0, 0.0, -1.0])

        def seite(self):
            return seite

    monkeypatch.setattr(fenster_modul, "MarkierDialog", Antwort)


class TestDerOffsetBeimMarkieren:
    """Der Wunsch des Nutzers: Beim Festlegen von Lagern und Kraeften
    gleich einen Offset angeben; das Material darin bleibt stehen.

    "sagen wir man hat eine 4mm bohrung und markiert den zylinder und
    nimmt einen 1mm offset dann waere der zylinder fuer das nicht
    bearbeitungsraum ein durchmesser mit 6mm."
    """

    def test_ein_lager_an_der_bohrung_wird_zum_zylinder(self, mit_bohrung, monkeypatch):
        """Konzept: "Bohrungen erkennt das Programm dann aus den
        Zylinderflaechen". Eine Ebene durch den Trefferpunkt wuerde quer
        durch das Loch schneiden."""
        _dialog_antwortet(monkeypatch, "lager_loch", offset=0.0)
        mit_bohrung._markiere_mit_zone(
            "lager", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
        )

        arten = [eintrag[0] for eintrag in mit_bohrung._neue]
        assert arten == ["lager"]
        angabe = mit_bohrung._neue[0][2]
        assert angabe.art == "zylinder"
        assert angabe.werte["radius_mm"] == pytest.approx(2.0, rel=1e-3)

    def test_mit_offset_entsteht_zusaetzlich_die_wandung(self, mit_bohrung, monkeypatch):
        """4 mm Bohrung (r = 2) plus 1 mm Offset: aussen 3 mm Radius,
        also 6 mm Durchmesser -- genau das Beispiel des Nutzers."""
        _dialog_antwortet(monkeypatch, "lager_loch", offset=1.0)
        mit_bohrung._markiere_mit_zone(
            "lager", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
        )

        arten = [eintrag[0] for eintrag in mit_bohrung._neue]
        assert arten == ["lager", "geschuetzt"]
        zone = mit_bohrung._neue[1][2]
        assert zone.art == "hohlzylinder"
        assert zone.werte["innen_radius_mm"] == pytest.approx(2.0, rel=1e-3)
        assert zone.werte["aussen_radius_mm"] == pytest.approx(3.0, rel=1e-3)

    def test_die_zone_traegt_den_namen_der_markierung(self, mit_bohrung, monkeypatch):
        """Damit in der Datei zu sehen ist, wozu sie gehoert."""
        _dialog_antwortet(monkeypatch, "schraube", offset=1.0)
        mit_bohrung._markiere_mit_zone(
            "lager", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
        )
        assert mit_bohrung._neue[1][1] == "schraube - Schutzbereich"

    def test_ohne_offset_entsteht_keine_zone(self, mit_bohrung, monkeypatch):
        """Null heisst null -- und nicht "nimm einen Vorgabewert"."""
        _dialog_antwortet(monkeypatch, "lager_loch", offset=0.0)
        mit_bohrung._markiere_mit_zone(
            "lager", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
        )
        assert [eintrag[0] for eintrag in mit_bohrung._neue] == ["lager"]

    def test_eine_kraft_behaelt_ihren_betrag(self, mit_bohrung, monkeypatch):
        _dialog_antwortet(monkeypatch, "last", offset=0.0, betrag=250.0)
        mit_bohrung._markiere_mit_zone(
            "kraft", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
        )
        # Betrag **und** Richtung: Eine Bohrung hat keine Normale, aus
        # der sich die Richtung ablesen liesse (24.10.2026).
        betrag, richtung = mit_bohrung._neue[0][3]
        assert betrag == pytest.approx(250.0)
        assert np.linalg.norm(richtung) == pytest.approx(1.0)

    def test_abbrechen_merkt_nichts_vor(self, mit_bohrung, monkeypatch):
        _dialog_antwortet(monkeypatch, "egal", offset=1.0, annehmen=False)
        mit_bohrung._markiere_mit_zone(
            "lager", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
        )
        assert mit_bohrung._neue == []

    def test_an_einer_ebenen_flaeche_entsteht_eine_kiste(self, mit_flaeche, monkeypatch):
        """Die Flaeche, um den Offset herausgezogen -- "wie eine
        symmetrische Extrusion im CAD"."""
        _dialog_antwortet(monkeypatch, "auflage", offset=1.0, seite="beidseitig")
        mit_flaeche._markiere_mit_zone(
            "lager", np.array([0.0, 0.0, 2.0]), np.array([0.0, 0.0, 1.0])
        )

        arten = [eintrag[0] for eintrag in mit_flaeche._neue]
        assert arten == ["lager", "geschuetzt"]
        assert mit_flaeche._neue[0][2].art == "ebene"
        zone = mit_flaeche._neue[1][2]
        assert zone.art == "quader"
        # Deckflaeche 20 x 8 mm, 1 mm nach jeder Seite.
        assert sorted(np.round(zone.werte["kanten_mm"], 6)) == pytest.approx([2.0, 8.0, 20.0])

    def test_einseitig_ist_halb_so_dick(self, mit_flaeche, monkeypatch):
        _dialog_antwortet(monkeypatch, "auflage", offset=1.0, seite="ins Bauteil")
        mit_flaeche._markiere_mit_zone(
            "lager", np.array([0.0, 0.0, 2.0]), np.array([0.0, 0.0, 1.0])
        )
        zone = mit_flaeche._neue[1][2]
        assert sorted(np.round(zone.werte["kanten_mm"], 6)) == pytest.approx([1.0, 8.0, 20.0])

    def test_ein_geschuetzter_bereich_braucht_einen_offset(self, mit_bohrung, monkeypatch):
        """Dort **ist** die Zone die Markierung."""
        _dialog_antwortet(monkeypatch, "wandung", offset=0.0)
        with pytest.raises(ValueError, match="Offset"):
            mit_bohrung._markiere_mit_zone(
                "geschuetzt", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
            )

    def test_alles_zusammen_kommt_in_die_konfiguration(self, mit_bohrung, monkeypatch):
        """Die Probe aufs Ganze: Lager **und** Zone stehen danach in der
        Konfiguration, die das Fenster schreibt."""
        _dialog_antwortet(monkeypatch, "schraube", offset=1.0)
        mit_bohrung._markiere_mit_zone(
            "lager", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
        )

        k = mit_bohrung.aktuelle_konfiguration()
        assert [lager.name for lager in k.lager][-1] == "schraube"
        assert [zone.name for zone in k.geschuetzt][-1] == "schraube - Schutzbereich"


class TestDieListeDerLagerUndKraefte:
    """Konzept, Oberflaeche: Die GUI "schreibt und liest nur die
    Konfigurationsdatei" -- dann muss sie auch zuruecknehmen koennen,
    was sie angelegt hat.

    Wunsch des Nutzers: "man hat eine liste mit allen angelegten
    kraeften und lagern und kann dort die richtung und kraefte aendern
    sowie loeschen".
    """

    def test_ohne_konfiguration_ist_der_knopf_abgeschaltet(self, fenster):
        assert fenster._knopf_lasten.isEnabled() is False

    def test_mit_konfiguration_ist_er_an(self, geladen):
        assert geladen._knopf_lasten.isEnabled() is True

    def test_die_tabelle_zeigt_jede_last_als_zeile(self, geladen):
        from voxwerk.ui.qt.lastendialog import LastenDialog

        k = geladen.konfiguration
        dialog = LastenDialog(k)
        try:
            assert dialog.tabelle.rowCount() == len(k.lager) + len(k.kraefte)
        finally:
            dialog.close()

    def test_ein_geaenderter_betrag_kommt_an(self, geladen):
        from voxwerk.ui.qt.lastendialog import LastenDialog

        dialog = LastenDialog(geladen.konfiguration)
        try:
            kraftzeile = len(geladen.konfiguration.lager)
            dialog.tabelle.cellWidget(kraftzeile, 5).setValue(-250.0)
            zeilen = dialog.gelesene_zeilen()
        finally:
            dialog.close()
        kraft = next(z for z in zeilen if z.ist_kraft)
        assert kraft.kraft_N[2] == pytest.approx(-250.0)

    def test_ein_geaenderter_lastfall_kommt_an(self, geladen):
        from voxwerk.ui.qt.lastendialog import LastenDialog

        dialog = LastenDialog(geladen.konfiguration)
        try:
            kraftzeile = len(geladen.konfiguration.lager)
            dialog.tabelle.cellWidget(kraftzeile, 2).setValue(1)
            zeilen = dialog.gelesene_zeilen()
        finally:
            dialog.close()
        assert next(z for z in zeilen if z.ist_kraft).lastfall == 1

    def test_loeschen_nimmt_die_zeile_heraus(self, geladen):
        from voxwerk.ui.qt.lastendialog import LastenDialog

        dialog = LastenDialog(geladen.konfiguration)
        try:
            vorher = dialog.tabelle.rowCount()
            dialog.tabelle.selectRow(0)
            dialog.loesche_ausgewaehlte()
            assert dialog.tabelle.rowCount() == vorher - 1
            assert len(dialog.gelesene_zeilen()) == vorher - 1
        finally:
            dialog.close()

    def test_ein_lager_hat_keine_kraftfelder(self, geladen):
        """Leere Felder, die nichts tun, waeren eine Einladung zum
        Missverstaendnis."""
        from voxwerk.ui.qt.lastendialog import LastenDialog

        dialog = LastenDialog(geladen.konfiguration)
        try:
            assert dialog.tabelle.cellWidget(0, 3) is None
            assert dialog.tabelle.item(0, 3).text() == "—"
        finally:
            dialog.close()

    def test_das_fenster_uebernimmt_die_aenderung(self, geladen, monkeypatch):
        """Und merkt sich, dass die Aufgabe damit veraltet ist."""
        from dataclasses import replace

        from voxwerk.ui.qt import fenster as fenster_modul

        neue = replace(geladen.konfiguration, lager=())

        class Antwort:
            wunsch = None

            def __init__(self, *_args, **_kwargs):
                self.konfiguration = neue

            def exec(self):
                return qt.QDialog.DialogCode.Accepted

        monkeypatch.setattr(fenster_modul, "LastenDialog", Antwort)
        geladen._lasten_bearbeiten()

        assert geladen.konfiguration.lager == ()
        assert geladen._veraltet is True

    def test_abbrechen_aendert_nichts(self, geladen, monkeypatch):
        from dataclasses import replace

        from voxwerk.ui.qt import fenster as fenster_modul

        vorher = geladen.konfiguration

        class Antwort:
            wunsch = None

            def __init__(self, *_args, **_kwargs):
                self.konfiguration = replace(vorher, lager=())

            def exec(self):
                return qt.QDialog.DialogCode.Rejected

        monkeypatch.setattr(fenster_modul, "LastenDialog", Antwort)
        geladen._lasten_bearbeiten()

        assert geladen.konfiguration is vorher

    def test_vorgemerktes_steht_mit_in_der_liste(self, mit_bohrung, monkeypatch):
        """Sonst zeigte die Liste nicht, was gerade angeklickt wurde --
        und ein Loeschen darin erreichte die Markierung nicht."""
        from voxwerk.ui.qt import fenster as fenster_modul

        _dialog_antwortet(monkeypatch, "frisch", offset=0.0)
        mit_bohrung._markiere_mit_zone(
            "lager", np.array([2.0, 0.0, 0.0]), np.array([-1.0, 0.0, 0.0])
        )
        assert mit_bohrung._neue

        gesehen = {}

        class Antwort:
            wunsch = None

            def __init__(self, konfiguration, *_args, **_kwargs):
                gesehen["namen"] = [lager.name for lager in konfiguration.lager]
                self.konfiguration = konfiguration

            def exec(self):
                return qt.QDialog.DialogCode.Rejected

        monkeypatch.setattr(fenster_modul, "LastenDialog", Antwort)
        mit_bohrung._lasten_bearbeiten()

        assert "frisch" in gesehen["namen"]
        assert mit_bohrung._neue == []


class TestDerDatenblattModusImDialog:
    """Datenblatt-Modus (Nutzer, 11.11.2026): ein Wahlschalter zwischen normal und Experte.

    Normal: Nur die Datenblattwerte (Dichte, E1, E3, Xt, Zt, dazu die weiteren Werte des Bildes)
    werden eingegeben; nu12, nu13, G13, Xc, Zc und S sind angenommen und folgen daraus (sichtbar,
    aber nicht bedienbar). Experte: Sie sind Eingaben, etwa aus eigenen Messungen.
    """

    KERN = (
        "name: Datenblatt\n"
        "steifigkeit: {E1_MPa: 3000.0, E3_MPa: 2000.0}\n"
        "festigkeit: {Xt_MPa: 50.0, Zt_MPa: 30.0}\n"
        "dichte_t_mm3: 1.2e-9\n"
    )

    def _dialog(self, profil):
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        return MaterialDialog(profil)

    @pytest.fixture
    def datenblattprofil(self, tmp_path):
        from voxwerk.config.material import lies_profil

        pfad = tmp_path / "datenblatt.yaml"
        pfad.write_text(self.KERN, encoding="utf-8")
        return lies_profil(pfad)

    def test_die_klassen_stehen_zur_wahl(self, geladen):
        dialog = self._dialog(geladen.konfiguration.material)
        try:
            namen = [dialog._klasse.itemText(i) for i in range(dialog._klasse.count())]
            assert "PLA" in namen
            assert "Nylon" in namen
            assert "PET-CF" not in namen  # Fasertypen haben keine Klasse
        finally:
            dialog.close()

    def test_den_knopf_fehlende_ansetzen_gibt_es_nicht_mehr(self, geladen):
        dialog = self._dialog(geladen.konfiguration.material)
        try:
            assert not hasattr(dialog, "_knopf_ansetzen")
        finally:
            dialog.close()

    def test_ein_datenblattprofil_startet_im_normalen_modus(self, datenblattprofil):
        dialog = self._dialog(datenblattprofil)
        try:
            assert dialog._experte.isChecked() is False
            for schluessel in ("nu12", "nu13", "G13_MPa", "Xc_MPa", "Zc_MPa", "S_MPa"):
                assert dialog._felder[schluessel].isEnabled() is False
            for schluessel in ("E1_MPa", "E3_MPa", "Xt_MPa", "Zt_MPa", "dichte_g_cm3"):
                assert dialog._felder[schluessel].isEnabled() is True
        finally:
            dialog.close()

    def test_ein_vollprofil_startet_im_experten_modus(self, geladen):
        dialog = self._dialog(geladen.konfiguration.material)
        try:
            assert dialog._experte.isChecked() is True
            assert dialog._felder["S_MPa"].isEnabled() is True
        finally:
            dialog.close()

    def test_im_normalen_modus_zeigen_die_felder_die_schaetzung(self, datenblattprofil):
        dialog = self._dialog(datenblattprofil)
        try:
            werte = dialog.werte()
            assert werte["nu12"] == pytest.approx(0.35)
            assert werte["Xc_MPa"] == pytest.approx(50.0)
            assert werte["Zc_MPa"] == pytest.approx(30.0)
            assert werte["S_MPa"] == pytest.approx(15.0, abs=0.01)
        finally:
            dialog.close()

    def test_ein_geaendertes_e1_zieht_die_anzeige_nach(self, datenblattprofil):
        from voxwerk.material.schaetzung import g13_huber

        dialog = self._dialog(datenblattprofil)
        try:
            dialog._felder["E1_MPa"].setValue(4000.0)
            assert dialog.werte()["G13_MPa"] == pytest.approx(
                g13_huber(4000.0, 2000.0, 0.35), abs=0.1
            )
        finally:
            dialog.close()

    def test_im_experten_modus_wird_die_anzeige_nicht_ueberschrieben(self, datenblattprofil):
        dialog = self._dialog(datenblattprofil)
        try:
            dialog._experte.setChecked(True)
            dialog._felder["S_MPa"].setValue(20.0)
            dialog._felder["E1_MPa"].setValue(4000.0)
            assert dialog.werte()["S_MPa"] == pytest.approx(20.0)
        finally:
            dialog.close()

    def test_der_wechsel_in_den_experten_modus_macht_die_felder_bedienbar(self, datenblattprofil):
        dialog = self._dialog(datenblattprofil)
        try:
            dialog._experte.setChecked(True)
            assert dialog._felder["S_MPa"].isEnabled() is True
        finally:
            dialog.close()

    def test_ein_expertenwert_wird_gegeben_und_der_rest_bleibt_angenommen(self, datenblattprofil):
        dialog = self._dialog(datenblattprofil)
        try:
            dialog._experte.setChecked(True)
            dialog._felder["S_MPa"].setValue(20.0)
            dialog._annehmen()
            profil = dialog.profil
        finally:
            dialog.close()
        assert profil.festigkeit.S_MPa == pytest.approx(20.0)
        assert "S_MPa" not in profil.angenommen
        assert "Xc_MPa" in profil.angenommen

    def test_zurueckschalten_mit_geaendertem_wert_fragt_nach_und_nein_bleibt(
        self, datenblattprofil, monkeypatch
    ):
        gefragt: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "question",
            staticmethod(
                lambda _e, _t, text, *a, **k: (
                    gefragt.append(text) or qt.QMessageBox.StandardButton.No
                )
            ),
        )
        dialog = self._dialog(datenblattprofil)
        try:
            dialog._experte.setChecked(True)
            dialog._felder["S_MPa"].setValue(20.0)
            dialog._experte.setChecked(False)
            assert dialog._experte.isChecked() is True
            assert dialog.werte()["S_MPa"] == pytest.approx(20.0)
        finally:
            dialog.close()
        assert gefragt

    def test_zurueckschalten_mit_ja_setzt_die_schaetzung_wieder_ein(
        self, datenblattprofil, monkeypatch
    ):
        monkeypatch.setattr(
            qt.QMessageBox,
            "question",
            staticmethod(lambda *a, **k: qt.QMessageBox.StandardButton.Yes),
        )
        dialog = self._dialog(datenblattprofil)
        try:
            dialog._experte.setChecked(True)
            dialog._felder["S_MPa"].setValue(20.0)
            dialog._experte.setChecked(False)
            assert dialog._experte.isChecked() is False
            assert dialog.werte()["S_MPa"] == pytest.approx(15.0, abs=0.01)
            assert dialog._felder["S_MPa"].isEnabled() is False
        finally:
            dialog.close()

    def test_zurueckschalten_ohne_aenderung_fragt_nicht(self, datenblattprofil, monkeypatch):
        def keine_frage(*a, **k):
            raise AssertionError("Es gibt nichts zu verlieren, also auch nichts zu fragen.")

        monkeypatch.setattr(qt.QMessageBox, "question", staticmethod(keine_frage))
        dialog = self._dialog(datenblattprofil)
        try:
            dialog._experte.setChecked(True)
            dialog._experte.setChecked(False)
            assert dialog._experte.isChecked() is False
        finally:
            dialog.close()

    def test_der_normale_modus_gibt_ein_datenblattprofil_zurueck(self, datenblattprofil):
        from voxwerk.material.klassen import NICHT_IM_DATENBLATT

        dialog = self._dialog(datenblattprofil)
        try:
            dialog._annehmen()
            profil = dialog.profil
        finally:
            dialog.close()
        assert set(profil.angenommen) == set(NICHT_IM_DATENBLATT)
        assert "Annahme" in profil.probenprofil

    def test_ein_vorhandener_probenprofil_text_bleibt(self, datenblattprofil):
        dialog = self._dialog(datenblattprofil)
        try:
            dialog._probenprofil.setText("selbst gedruckt, 0,2 mm")
            dialog._annehmen()
            assert dialog.profil.probenprofil == "selbst gedruckt, 0,2 mm"
        finally:
            dialog.close()

    def test_die_weiteren_datenblattwerte_kommen_ins_profil(self, datenblattprofil):
        dialog = self._dialog(datenblattprofil)
        try:
            dialog._datenblatt["biegemodul_xy_MPa"].setValue(1900.0)
            dialog._datenblatt["bruchdehnung_z_prozent"].setValue(4.5)
            assert dialog.datenblattwerte()["biegemodul_xy_MPa"] == pytest.approx(1900.0)
            dialog._annehmen()
            profil = dialog.profil
        finally:
            dialog.close()
        assert profil.datenblatt.biegemodul_xy_MPa == pytest.approx(1900.0)
        assert profil.datenblatt.bruchdehnung_z_prozent == pytest.approx(4.5)
        assert profil.datenblatt.charpy_gekerbt_xy_kJ_m2 is None

    def test_leere_felder_sind_nicht_angegeben(self, datenblattprofil):
        dialog = self._dialog(datenblattprofil)
        try:
            assert all(wert is None for wert in dialog.datenblattwerte().values())
            assert dialog._datenblatt["biegemodul_xy_MPa"].specialValueText() == "–"
        finally:
            dialog.close()

    def test_die_datenblattwerte_eines_profils_stehen_in_der_maske(self, tmp_path):
        from voxwerk.config.material import lies_profil

        pfad = tmp_path / "mit.yaml"
        pfad.write_text(
            self.KERN + "datenblatt:\n  charpy_ungekerbt_z_kJ_m2: 12.0\n", encoding="utf-8"
        )
        dialog = self._dialog(lies_profil(pfad))
        try:
            assert dialog.datenblattwerte()["charpy_ungekerbt_z_kJ_m2"] == pytest.approx(12.0)
        finally:
            dialog.close()

    def test_jedes_datenblattfeld_traegt_hinweis_und_einheit(self, datenblattprofil):
        from voxwerk.ui.materialwerte import DATENBLATT_FELDER

        dialog = self._dialog(datenblattprofil)
        try:
            for feld in DATENBLATT_FELDER:
                kasten = dialog._datenblatt[feld.schluessel]
                assert kasten.toolTip().strip(), feld.schluessel
                assert kasten.suffix() == feld.einheit
        finally:
            dialog.close()

    def test_der_rundweg_eines_vollprofils_bleibt_unveraendert(self, geladen):
        """Ein altes Profil mit gegebenen Werten startet als Experte und bleibt, wie es ist."""
        dialog = self._dialog(geladen.konfiguration.material)
        try:
            dialog._annehmen()
            profil = dialog.profil
        finally:
            dialog.close()
        assert profil.angenommen == ()
        assert profil.festigkeit == geladen.konfiguration.material.festigkeit
        assert profil.steifigkeit == geladen.konfiguration.material.steifigkeit


class TestDerKnopfFuerEinenWert:
    """Datenblaetter mit nur einem Zugmodul und einer Zugfestigkeit."""

    def _dialog(self, profil):
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        return MaterialDialog(profil)

    def test_er_macht_aus_e1_und_xt_die_z_werte(self, geladen):
        from voxwerk.material.klassen import KLASSEN

        dialog = self._dialog(geladen.konfiguration.material)
        try:
            dialog._klasse.setCurrentText("PETG")
            dialog._felder["E1_MPa"].setValue(2780.0)
            dialog._felder["Xt_MPa"].setValue(51.0)
            dialog._z_ableiten()

            werte = dialog.werte()
            assert werte["E3_MPa"] == pytest.approx(KLASSEN["PETG"].modul_z_zu_xy * 2780.0, abs=0.1)
            assert werte["Zt_MPa"] == pytest.approx(
                KLASSEN["PETG"].festigkeit_z_zu_xy * 51.0, abs=0.01
            )
        finally:
            dialog.close()

    def test_die_xy_werte_bleiben_stehen(self, geladen):
        dialog = self._dialog(geladen.konfiguration.material)
        try:
            dialog._klasse.setCurrentText("PLA")
            dialog._felder["E1_MPa"].setValue(2580.0)
            dialog._felder["Xt_MPa"].setValue(35.0)
            dialog._z_ableiten()
            assert dialog.werte()["E1_MPa"] == pytest.approx(2580.0)
            assert dialog.werte()["Xt_MPa"] == pytest.approx(35.0)
        finally:
            dialog.close()

    def test_ohne_klasse_passiert_nichts(self, geladen, monkeypatch):
        from dataclasses import replace

        gemeldet: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "information",
            staticmethod(lambda _e, _t, text, *a, **k: gemeldet.append(text)),
        )
        dialog = self._dialog(replace(geladen.konfiguration.material, klasse=""))
        try:
            vorher = dialog.werte()["E3_MPa"]
            dialog._z_ableiten()
            assert dialog.werte()["E3_MPa"] == pytest.approx(vorher)
        finally:
            dialog.close()
        assert gemeldet

    def test_der_hinweis_nennt_die_verhaeltnisse(self, geladen):
        """Damit zu sehen ist, womit gerechnet wurde."""
        dialog = self._dialog(geladen.konfiguration.material)
        try:
            dialog._klasse.setCurrentText("ABS")
            dialog._z_ableiten()
            assert "ABS" in dialog._hinweis.text()
            assert "E3" in dialog._hinweis.text()
        finally:
            dialog.close()

    def test_jedes_feld_traegt_seinen_hinweis_als_tooltip(self, geladen):
        from voxwerk.ui.materialwerte import FELDER

        dialog = self._dialog(geladen.konfiguration.material)
        try:
            for feld in FELDER:
                assert dialog._felder[feld.schluessel].toolTip().strip(), feld.schluessel
        finally:
            dialog.close()

    def test_und_seine_einheit_als_nachsatz(self, geladen):
        from voxwerk.ui.materialwerte import FELDER

        dialog = self._dialog(geladen.konfiguration.material)
        try:
            for feld in FELDER:
                assert dialog._felder[feld.schluessel].suffix() == feld.einheit
        finally:
            dialog.close()


class TestDieProfilkategorien:
    """Hersteller und Material schraenken die Profilliste ein."""

    def test_die_filter_kennen_die_hersteller(self, geladen):
        namen = [geladen._hersteller.itemText(i) for i in range(geladen._hersteller.count())]
        assert namen[0] == "(alle)"
        assert "Bambu" in namen or "Polymaker" in namen, namen

    def test_sie_kennen_die_materialklassen(self, geladen):
        namen = [
            geladen._materialklasse.itemText(i) for i in range(geladen._materialklasse.count())
        ]
        assert "PLA" in namen, namen

    def test_ein_filter_kuerzt_die_liste(self, geladen):
        vorher = geladen._materialprofil.count()
        geladen._hersteller.setCurrentText("Bambu")
        nachher = [
            geladen._materialprofil.itemText(i) for i in range(geladen._materialprofil.count())
        ]
        assert len(nachher) < vorher
        assert all(
            n.startswith("bambu") or n == geladen.konfiguration.material_name for n in nachher
        ), nachher

    def test_aktives_profil_steht_separat_wenn_es_nicht_zum_filter_passt(self, geladen):
        gewaehlt = geladen.konfiguration.material_name
        geladen._hersteller.setCurrentText("Polymaker")
        namen = [
            geladen._materialprofil.itemText(i) for i in range(geladen._materialprofil.count())
        ]
        assert all(geladen._profile[n].hersteller == "Polymaker" for n in namen)
        assert geladen._materialprofil.currentIndex() == -1
        assert geladen.konfiguration.material_name == gewaehlt
        assert geladen._materialauswahl.text().strip() == geladen.konfiguration.material.name

    def test_materialmenue_ist_nach_herstellern_gegliedert(self, geladen):
        geladen._materialmenue_fuellen()
        bambu = next(a.menu() for a in geladen._materialmenue.actions() if a.text() == "Bambu")
        assert bambu.actions()
        assert all(geladen._profile[a.data()].hersteller == "Bambu" for a in bambu.actions())
        name = bambu.actions()[0].data()
        bambu.actions()[0].trigger()
        assert geladen.konfiguration.material_name == name
        assert geladen._materialprofil.currentText() == name

    def test_filtern_waehlt_nicht_versehentlich_ein_anderes_profil(self, geladen):
        """Der Filter ordnet die Liste -- er darf nicht nebenbei das
        Material der Aufgabe austauschen."""
        vorher = geladen.konfiguration.material_name
        geladen._hersteller.setCurrentText("Bambu")
        geladen._materialklasse.setCurrentText("PLA")
        assert geladen.konfiguration.material_name == vorher

    def test_die_maske_traegt_hersteller_und_klasse_zurueck(self, geladen):
        """Ein im Fenster angelegtes Material soll genauso kategorisiert
        sein wie ein importiertes -- sonst waechst neben den sortierten
        Profilen eine unsortierte Sammlung."""
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        dialog = MaterialDialog(geladen.konfiguration.material)
        try:
            dialog._hersteller.setText("Eigenbau")
            dialog._klasse.setCurrentText("PETG")
            dialog._annehmen()
            assert dialog.profil.hersteller == "Eigenbau"
            assert dialog.profil.klasse == "PETG"
        finally:
            dialog.close()

    def test_eine_vorhandene_klasse_steht_schon_im_menue(self, geladen):
        """Sonst ginge sie beim naechsten Speichern verloren."""
        from voxwerk.config.material import lies_profil
        from voxwerk.ui.qt.materialdialog import MaterialDialog

        profil = lies_profil(mitgelieferte_profile() / "bambu_petg_basic.yaml")
        dialog = MaterialDialog(profil)
        try:
            assert dialog._klasse.currentData() == "PETG"
            assert dialog._hersteller.text() == "Bambu"
        finally:
            dialog.close()


class TestNeuAusDreiDModell:
    """Der Einstieg, den es bis zum 24.10.2026 nicht gab.

    Das Dateimenue kannte nur "Oeffnen" mit dem Filter `*.yaml`; wer
    anfangen wollte, musste die Konfiguration von Hand schreiben. Und
    weil ohne Konfiguration kein Projektordner feststeht, blieb auch
    das Werkstoffmenue leer -- beides hat der Nutzer beim ersten
    Durchklicken gemeldet.
    """

    def _modell(self, tmp_path: Path) -> Path:
        netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
        netz.apply_translation([30.0, 10.0, 5.0])
        pfad = tmp_path / "bauteil.stl"
        netz.export(pfad)
        return pfad

    def _waehle(self, monkeypatch, modell: Path, einheit: str = "mm") -> None:
        monkeypatch.setattr(
            qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(modell), ""))
        )
        monkeypatch.setattr(
            qt.QInputDialog,
            "getItem",
            staticmethod(
                lambda _e, _t, _x, items, *a, **k: (einheit if einheit in items else items[0], True)
            ),
        )

    def test_der_menuepunkt_ist_da(self, fenster):
        namen = [a.text() for m in fenster.menuBar().actions() for a in m.menu().actions()]
        assert any("3D-Modell" in n for n in namen)

    def test_nach_dem_anlegen_steht_eine_konfiguration(self, fenster, tmp_path, monkeypatch):
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        assert fenster.konfiguration is not None
        assert fenster.konfiguration.bauraum_datei.name == "bauteil.stl"
        assert fenster.pfad == tmp_path / "bauteil.yaml"

    def test_und_das_werkstoffmenue_ist_gefuellt(self, fenster, tmp_path, monkeypatch):
        """Der zweite gemeldete Befund -- er war eine Folge des ersten."""
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        assert fenster._materialprofil.count() > 0

    def test_der_startwert_der_voxelkante_passt_in_den_freien_speicher(
        self, fenster, tmp_path, monkeypatch
    ):
        """Mit knappem Speicher startet die Voxelkante gröber und das Fenster sagt es."""
        import trimesh as _trimesh

        netz = _trimesh.creation.box(extents=(202.0, 27.0, 22.0))
        netz.apply_translation([101.0, 13.5, 11.0])
        modell = tmp_path / "gross.stl"
        netz.export(modell)
        self._waehle(monkeypatch, modell)
        monkeypatch.setattr("voxwerk.optimize.speichergrenze.verfuegbarer_speicher_gb", lambda: 4.0)
        fenster._neu_aus_modell()
        assert fenster.konfiguration.voxelgroesse_mm > 0.45
        assert "Speicher" in fenster._warnfeld.text()

    def test_ohne_bekannten_speicher_gilt_die_empfehlung(self, fenster, tmp_path, monkeypatch):
        self._waehle(monkeypatch, self._modell(tmp_path))
        monkeypatch.setattr(
            "voxwerk.optimize.speichergrenze.verfuegbarer_speicher_gb", lambda: None
        )
        fenster._neu_aus_modell()
        assert fenster.konfiguration.voxelgroesse_mm == pytest.approx(0.45)

    def test_abbrechen_im_dateidialog_aendert_nichts(self, fenster, monkeypatch):
        monkeypatch.setattr(
            qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", ""))
        )
        fenster._neu_aus_modell()
        assert fenster.konfiguration is None

    def test_abbrechen_bei_der_einheit_ebenso(self, fenster, tmp_path, monkeypatch):
        monkeypatch.setattr(
            qt.QFileDialog,
            "getOpenFileName",
            staticmethod(lambda *a, **k: (str(self._modell(tmp_path)), "")),
        )
        monkeypatch.setattr(qt.QInputDialog, "getItem", staticmethod(lambda *a, **k: ("mm", False)))
        fenster._neu_aus_modell()
        assert fenster.konfiguration is None

    def test_das_bauteil_ist_zu_sehen(self, fenster, tmp_path, monkeypatch):
        """Der Befund des Nutzers: "wenn ich eine step lade sehe ich es
        nicht im Vorschaubild".

        Die Ansicht haengt an `baue_aufgabe`, und das scheitert ohne
        Lager -- nur werden Lager hier erst angeklickt. Geprueft mit
        einem STL statt einem STEP: Das Vernetzen eines STEP kostet
        Sekunden, der Weg ist derselbe.
        """
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()

        assert fenster.aufbau is None, "Ohne Lager gibt es keine Aufgabe."
        assert fenster.vorschau is not None, "Das Bauteil muss trotzdem geladen sein."
        assert fenster.gezeigt.get("bauteil", 0) > 0, "Und gezeichnet."

    def test_anklicken_geht_schon_in_der_vorschau(self, fenster, tmp_path, monkeypatch):
        """Sonst kaeme man nie zu einem Lager: Es entsteht ja durch den Klick."""
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()

        punkte, dreiecke, nummer = fenster._flaeche_unter_klick(np.array([30.0, 10.0, 10.0]))
        assert len(punkte) > 0 and len(dreiecke) > 0
        assert 0 <= nummer < len(dreiecke)

    def test_markieren_geht_schon_in_der_vorschau(self, fenster, tmp_path, monkeypatch):
        """Der zweite Befund des Nutzers: "wie soll man Flaechen oder
        Bohrungen markieren".

        Markiert wird ueber das Menue "Markieren" plus Klick ins
        Modell. Nur stieg `_angeklickt` bei fehlendem Aufbau wortlos
        aus -- und ohne Aufbau ist man genau dann, wenn man das erste
        Lager setzen will.
        """
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()

        assert fenster.aufbau is None
        assert fenster._system is not None, "Markieren braucht das Koordinatensystem."
        assert fenster._knopf_lasten.isEnabled(), "Die Liste gehoert auch zur Vorschau."

    def test_ohne_bauteil_sagt_der_klick_das(self, fenster, monkeypatch):
        """Und verpufft nicht wortlos."""
        fenster._setze_markierung("lager")
        gesehen: list[str] = []
        monkeypatch.setattr(
            type(fenster.statusBar()),
            "showMessage",
            lambda _s, text, *a: gesehen.append(text),
        )
        fenster._angeklickt()
        assert gesehen and "Bauteil" in gesehen[0]

    def test_ein_abgebrochenes_markieren_stuerzt_nicht_ab(self, fenster, tmp_path, monkeypatch):
        """Gesehen beim ersten Markierversuch am 24.10.2026.

        Nach dem Klick stand `self._neue[-1]` ohne Pruefung in der
        Protokollzeile. Wer den Markierdialog abbricht, hat aber nichts
        markiert -- bei leerer Liste flog ein IndexError aus dem
        Klickempfaenger heraus, und pyvista fing ihn als Warnung ab.
        """
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._setze_markierung("lager")

        # Ein Treffer in der Mitte der Oberseite, und ein Dialog, den
        # der Nutzer abbricht.
        monkeypatch.setattr(
            type(fenster),
            "_picke",
            lambda _s: (np.array([30.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0])),
        )
        monkeypatch.setattr(type(fenster), "_markiere_mit_zone", lambda *a, **k: None)

        assert fenster._neue == []
        fenster._angeklickt()  # darf nicht werfen
        assert fenster._neue == []

    def test_eine_markierung_ist_sofort_zu_sehen(self, fenster, tmp_path, monkeypatch):
        """Der Kern des gemeldeten "umstaendlich".

        `self._neue` sammelte die Markierungen, gezeichnet wurden sie
        aber nur aus der fertigen Aufgabe -- und die gibt es erst, wenn
        Lager **und** Kraft stehen. Man setzte das erste Lager blind.
        """
        from voxwerk.config.lesen import AuswahlAngabe

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        assert fenster.gezeigt.get("lager", 0) == 0

        # Ein Lager an der Unterseite, wie es ein Klick dort erzeugt.
        fenster._neue.append(
            (
                "lager",
                "unten",
                AuswahlAngabe(
                    art="ebene",
                    werte={
                        "punkt_mm": np.zeros(3),
                        "normale": np.array([0.0, 0.0, -1.0]),
                    },
                ),
                None,
            )
        )
        fenster._zeige_markierungen()
        assert fenster.gezeigt.get("lager", 0) > 0, "Das Lager muss im Bild sein."

    def test_eine_kraft_bekommt_einen_pfeil(self, fenster, tmp_path, monkeypatch):
        from voxwerk.config.lesen import AuswahlAngabe

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.append(
            (
                "kraft",
                "oben",
                AuswahlAngabe(
                    art="ebene",
                    werte={
                        "punkt_mm": np.array([0.0, 0.0, 10.0]),
                        "normale": np.array([0.0, 0.0, 1.0]),
                    },
                ),
                (50.0, np.array([0.0, 0.0, -1.0])),
                1,
                None,
                {},
            )
        )
        fenster._zeige_markierungen()
        assert fenster.gezeigt.get("kraft", 0) > 0
        assert fenster.gezeigt.get("pfeile", 0) == 1

    def test_gedreht_wird_mit_dem_mausrad(self, fenster):
        """Markieren und Drehen lagen beide auf der linken Taste."""
        stil = fenster.ansicht.iren.interactor.GetInteractorStyle()
        assert stil is not None, "Es muss ein eigener Stil gesetzt sein."

    def test_der_picker_sieht_nur_das_bauteil(self, fenster, tmp_path, monkeypatch):
        """Sonst trifft er die Konturkanten.

        Gesehen beim Markierversuch am 24.10.2026, dreimal im Protokoll:
        "Normals cannot be computed for PolyData containing only vertex
        cells and/or line cells". Die Kanten sind Linien und liegen vor
        dem Körper; der Picker nahm sie und scheiterte an den Normalen.
        """
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()

        # Beide liegen in der Szene -- der Picker *könnte* die Kanten
        # treffen, und genau das war der Fehler.
        assert "bauteil" in fenster.ansicht.actors
        assert "bauteilkanten" in fenster.ansicht.actors

        # Und er wirft nicht mehr, egal wohin er trifft.
        assert fenster._picke() is None or len(fenster._picke()) == 2

    def test_das_bauteil_traegt_ein_farbfeld(self, fenster, tmp_path, monkeypatch):
        """Eingefaerbt wird die Geometrie selbst, nicht ein Akteur
        darueber -- so macht es Extrudo, und so kann der Picker nichts
        Falsches treffen."""
        from voxwerk.ui.qt.szene import FARBFELD

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        netz = fenster.ansicht.actors["bauteil"].mapper.dataset
        assert FARBFELD in netz.cell_data
        assert len(netz.cell_data[FARBFELD]) == netz.n_cells

    def test_eine_flaeche_laesst_sich_einfaerben_und_zuruecksetzen(
        self, fenster, tmp_path, monkeypatch
    ):
        from voxwerk.ui.qt.szene import (
            FARBE_UNTER_ZEIGER,
            FARBFELD,
            faerbe_flaechen,
            setze_farben_zurueck,
        )

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        netz = fenster.ansicht.actors["bauteil"].mapper.dataset
        vorher = netz.cell_data[FARBFELD].copy()

        anzahl = faerbe_flaechen(fenster.ansicht, [0, 1, 2], FARBE_UNTER_ZEIGER)
        assert anzahl == 3
        assert not np.array_equal(netz.cell_data[FARBFELD][:3], vorher[:3])
        assert np.array_equal(netz.cell_data[FARBFELD][3:], vorher[3:])

        setze_farben_zurueck(fenster.ansicht)
        assert np.array_equal(netz.cell_data[FARBFELD], vorher)

    def test_der_hover_rechnet_nur_im_markiermodus(self, fenster, tmp_path, monkeypatch):
        """Beim Drehen und Schieben soll nichts gerechnet werden."""
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()

        fenster._setze_markierung("aus")
        fenster._hoverzeit.stop()
        fenster._maus_bewegt()
        assert not fenster._hoverzeit.isActive()

        fenster._setze_markierung("lager")
        fenster._maus_bewegt()
        assert fenster._hoverzeit.isActive()

    def test_eine_markierte_flaeche_ist_keine_punktwolke(self, fenster, tmp_path, monkeypatch):
        """Gemeldet vom Nutzer: "sie bekommen wie eine 3D-Wolke".

        Gezeichnet wurden die getroffenen Netzknoten als Kugeln.
        Jetzt werden die **Dreiecke** im Farbattribut des Bauteils
        eingefaerbt -- kein eigener Akteur, keine Wolke.
        """
        from voxwerk.config.lesen import AuswahlAngabe
        from voxwerk.ui.qt.szene import FARBFELD

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        netz = fenster.ansicht.actors["bauteil"].mapper.dataset
        vorher = netz.cell_data[FARBFELD].copy()

        fenster._neue.append(
            (
                "lager",
                "unten",
                AuswahlAngabe(
                    art="ebene",
                    werte={
                        "punkt_mm": np.zeros(3),
                        "normale": np.array([0.0, 0.0, -1.0]),
                    },
                ),
                None,
            )
        )
        fenster._zeige_markierungen()

        assert fenster.gezeigt.get("lager", 0) > 0, "Dreiecke muessen eingefaerbt sein."
        assert not np.array_equal(netz.cell_data[FARBFELD], vorher)
        # Und **kein** zusaetzlicher Akteur fuer die Markierung.
        assert "markiert_lager" not in fenster.ansicht.actors

    def test_ein_offset_wird_ein_durchsichtiger_koerper(self, fenster, tmp_path, monkeypatch):
        """Damit zu sehen ist, wie weit der Offset reicht."""
        from voxwerk.config.lesen import AuswahlAngabe

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.append(
            (
                "geschuetzt",
                "block",
                AuswahlAngabe(
                    art="quader",
                    werte={
                        "unten_mm": np.array([0.0, 0.0, 0.0]),
                        "oben_mm": np.array([10.0, 10.0, 4.0]),
                    },
                ),
                None,
            )
        )
        fenster._zeige_markierungen()

        assert fenster.gezeigt.get("geschuetzt", 0) == 1
        assert "zone_0" in fenster.ansicht.actors, "Die Zone gehoert als Koerper ins Bild."
        akteur = fenster.ansicht.actors["zone_0"]
        assert akteur.prop.opacity < 1.0, "Sie muss durchsichtig sein."

    def _block(self):
        from voxwerk.config.lesen import AuswahlAngabe

        return (
            "geschuetzt",
            "block",
            AuswahlAngabe(
                art="quader",
                werte={
                    "unten_mm": np.array([0.0, 0.0, 0.0]),
                    "oben_mm": np.array([10.0, 10.0, 4.0]),
                },
            ),
            None,
        )

    def test_mit_markierung_folgt_das_bauteil_der_eingestellten_deckkraft(
        self, fenster, tmp_path, monkeypatch
    ):
        """Ohne Markierung massiv. Mit Markierung gilt die eingestellte Deckkraft; deren Vorgabe
        ist seit 02.12.2026 massiv wie in einem CAD-Programm (Nutzer; vorher 0,55)."""
        from voxwerk.ui import darstellung as da
        from voxwerk.ui.qt.szene import MASSIV, setze_darstellung

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._zeige_markierungen()
        assert fenster.ansicht.actors["bauteil"].prop.opacity == MASSIV

        fenster._neue.append(self._block())
        fenster._zeige_markierungen()
        assert fenster.ansicht.actors["bauteil"].prop.opacity == da.Darstellung().deckkraft == 1.0
        setze_darstellung(fenster.ansicht, da.Darstellung(deckkraft=0.55), True)
        assert fenster.ansicht.actors["bauteil"].prop.opacity == 0.55

    def test_die_linien_sind_geglaettet(self, fenster, tmp_path, monkeypatch):
        """Gemeldet 24.11.2026: "sieht alles sehr pixelig aus, in CAD-Programmen viel sauberer".

        Es gab keine Kantenglättung. FXAA glättet die Linien, ohne die Farben zu ändern (SSAA
        verfärbte das Bild, MSAA wirkte nach dem Start nicht).
        """
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        assert fenster.ansicht.renderer.GetUseFXAA()
        fenster._neue.append(self._block())
        fenster._zeige_markierungen()
        fenster._zeige_vorschau()
        assert fenster.ansicht.renderer.GetUseFXAA(), "Auch nach dem Neuzeichnen."

    def _alles(self, fenster, tmp_path, monkeypatch):
        """Durchsichtig eingestellt: Nur dann teilen sich die Kanten in vorne und hinten (massiv
        zeichnet alle in der Hauptebene, der Tiefenpuffer verdeckt; Nutzer, 02.12.2026)."""
        from voxwerk.ui import darstellung as da
        from voxwerk.ui.qt.szene import setze_darstellung, verdeckte_kanten_akteur

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        setze_darstellung(fenster.ansicht, da.Darstellung(deckkraft=0.55), True)
        fenster.ansicht.camera_position = [(100.0, -80.0, 70.0), (30.0, 10.0, 5.0), (0.0, 0.0, 1.0)]

        vorn = fenster.ansicht.actors["bauteilkanten"]
        return vorn, verdeckte_kanten_akteur(fenster.ansicht, "bauteilkanten")

    def test_sichtbare_und_verdeckte_kanten_sind_getrennt(self, fenster, tmp_path, monkeypatch):
        """Ein Quader von schräg oben: neun Kanten vorne, drei hinten (an der abgewandten Ecke)."""
        vorn, hinten = self._alles(fenster, tmp_path, monkeypatch)
        assert vorn.mapper.dataset.n_lines == 9
        assert hinten.GetVisibility()
        assert hinten.mapper.dataset.n_lines == 3, "Ganze Kanten, keine Striche."

    def test_gestrichelt_gibt_mehrere_striche_je_kante(self, fenster, tmp_path, monkeypatch):
        from voxwerk.ui import darstellung as da
        from voxwerk.ui.qt.szene import setze_darstellung

        vorn, hinten = self._alles(fenster, tmp_path, monkeypatch)
        setze_darstellung(fenster.ansicht, da.Darstellung(deckkraft=0.55, gestrichelt=True), True)
        assert hinten.mapper.dataset.n_lines > 3

    def test_die_kanten_folgen_der_kamera(self, fenster, tmp_path, monkeypatch):
        vorn, _ = self._alles(fenster, tmp_path, monkeypatch)
        ziel = [(30.0, 10.0, 5.0), (0.0, 0.0, 1.0)]
        vorher = np.array(vorn.mapper.dataset.lines)
        fenster.ansicht.camera_position = [(-40.0, 90.0, -70.0), *ziel]
        nachher = np.array(vorn.mapper.dataset.lines)
        assert not np.array_equal(vorher, nachher), "Andere Seite, andere Kanten."
        assert vorn.mapper.dataset.n_lines == 9

    def test_verdeckte_kanten_liegen_in_einer_eigenen_ebene_ueber_allem(
        self, fenster, tmp_path, monkeypatch
    ):
        """Gemeldet 24.11.2026: "manche verdeckte Kanten sieht man, manche nicht".

        Jede durchsichtige Schicht davor (Bauteil, Raster, Zonen, Lager, Kraft) schwächte die
        Kanten dahinter weiter ab; wo mehrere lagen, verschwanden sie. Jetzt zeichnet eine zweite
        Ebene die verdeckten Kanten zuletzt, ohne Tiefenvergleich mit den Schichten darunter.
        """
        _, hinten = self._alles(fenster, tmp_path, monkeypatch)
        fenster._neue.append(self._block())
        fenster._zeige_markierungen()
        fenster._zeige_vorschau()  # neu zeichnen darf keine Ebene anhäufen
        haupt = fenster.ansicht.renderer
        ueber = fenster.ansicht._voxwerk_ueber
        assert fenster.ansicht.render_window.GetRenderers().IsItemPresent(ueber)
        assert ueber.GetLayer() > haupt.GetLayer()
        assert not ueber.GetInteractive(), "Die Ebene darf die Maus nicht abfangen."
        assert ueber.GetActiveCamera() is haupt.GetActiveCamera()
        from voxwerk.ui.qt.szene import verdeckte_kanten_akteur

        akteure = fenster.ansicht.actors
        hinten = verdeckte_kanten_akteur(fenster.ansicht, "bauteilkanten")
        assert "bauteilkanten_verdeckt" not in akteure
        assert ueber.GetActors().IsItemPresent(hinten)
        assert not haupt.GetActors().IsItemPresent(hinten)
        # Die sichtbaren Kanten und das Bauteil bleiben in der Hauptebene (Anklicken, Einpassen).
        assert haupt.GetActors().IsItemPresent(akteure["bauteilkanten"])
        assert haupt.GetActors().IsItemPresent(akteure["bauteil"])

    def test_nach_dem_leeren_bleibt_keine_verdeckte_kante_stehen(
        self, fenster, tmp_path, monkeypatch
    ):
        self._alles(fenster, tmp_path, monkeypatch)
        for _ in range(3):
            fenster._zeige_vorschau()
        ueber = fenster.ansicht._voxwerk_ueber
        assert ueber.GetActors().GetNumberOfItems() == 1  # nur die verdeckten Kanten des Bauteils

    def test_cad_flaechen_ergeben_zusaetzliche_kanten_am_step_teil(self, tmp_path):
        """Am Wippe-Teil fehlten 10 von 45 CAD-Kanten (tangentiale Übergänge ohne Knick)."""
        from pathlib import Path

        from voxwerk.ui.kantenbild import Kantenbild
        from voxwerk.ui.qt.fenster import Hauptfenster
        from voxwerk.ui.qt.szene import KNICKWINKEL_GRAD

        projekt = Path(__file__).resolve().parents[1] / "examples" / "wippe.sopt"
        if not projekt.is_file():
            pytest.skip("examples/wippe.sopt fehlt")
        f = Hauptfenster(projekt)
        try:
            g = f.aufbau.geometrie
            gedreht = f.aufbau.system.netz_hin(g.netz)
            ohne = Kantenbild(
                np.asarray(gedreht.vertices), np.asarray(gedreht.faces), KNICKWINKEL_GRAD
            )
            gezeichnet = f.ansicht._voxwerk_kanten["bauteilkanten"].anzahl
            assert gezeichnet > ohne.anzahl, "Die CAD-Flächen müssen Kanten dazugeben."
        finally:
            f.close()

    def test_intensitaet_null_blendet_verdeckte_kanten_aus(self, fenster, tmp_path, monkeypatch):
        from voxwerk.ui import darstellung as da
        from voxwerk.ui.qt.szene import setze_darstellung

        _, hinten = self._alles(fenster, tmp_path, monkeypatch)
        setze_darstellung(
            fenster.ansicht, da.Darstellung(deckkraft=0.55, kanten_intensitaet=0.0), True
        )
        assert not hinten.GetVisibility()
        setze_darstellung(
            fenster.ansicht, da.Darstellung(deckkraft=0.55, kanten_intensitaet=0.3), True
        )
        assert hinten.GetVisibility()

    def test_intensitaet_eins_ist_wie_die_sichtbaren_kanten(self, fenster, tmp_path, monkeypatch):
        from voxwerk.ui import darstellung as da
        from voxwerk.ui.qt.szene import setze_darstellung

        vorn, hinten = self._alles(fenster, tmp_path, monkeypatch)
        setze_darstellung(
            fenster.ansicht, da.Darstellung(deckkraft=0.55, kanten_intensitaet=1.0), True
        )
        assert hinten.prop.opacity == 1.0
        assert hinten.prop.line_width == vorn.prop.line_width

    def test_dazwischen_ist_es_blasser_und_duenner(self, fenster, tmp_path, monkeypatch):
        from voxwerk.ui import darstellung as da
        from voxwerk.ui.qt.szene import setze_darstellung

        vorn, hinten = self._alles(fenster, tmp_path, monkeypatch)
        setze_darstellung(
            fenster.ansicht, da.Darstellung(deckkraft=0.55, kanten_intensitaet=0.4), True
        )
        assert hinten.prop.opacity == pytest.approx(0.4)
        assert hinten.prop.line_width < vorn.prop.line_width
        assert vorn.prop.opacity == 1.0

    def test_die_deckkraft_laesst_sich_einstellen(self, fenster, tmp_path, monkeypatch):
        from voxwerk.ui import darstellung as da
        from voxwerk.ui.qt.szene import MASSIV, setze_darstellung

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.append(self._block())
        fenster._zeige_markierungen()
        setze_darstellung(fenster.ansicht, da.Darstellung(deckkraft=0.8), True)
        assert fenster.ansicht.actors["bauteil"].prop.opacity == 0.8
        setze_darstellung(fenster.ansicht, da.Darstellung(deckkraft=0.8), False)
        assert fenster.ansicht.actors["bauteil"].prop.opacity == MASSIV

    def test_massiv_liegen_alle_kanten_vorne(self, fenster, tmp_path, monkeypatch):
        """Nutzer, 02.12.2026: Umrisskanten landeten bei den blassen verdeckten, weil eine der
        beiden Flächen abgewandt ist. Massiv zeichnet alle Kanten in der Hauptebene; was verdeckt
        ist, verdeckt der Tiefenpuffer. Die Flächen sind dafür etwas nach hinten versetzt."""
        from voxwerk.ui.qt.szene import verdeckte_kanten_akteur

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster.ansicht.camera_position = [(100.0, -80.0, 70.0), (30.0, 10.0, 5.0), (0.0, 0.0, 1.0)]
        assert fenster.ansicht.actors["bauteilkanten"].mapper.dataset.n_lines == 12
        assert not verdeckte_kanten_akteur(fenster.ansicht, "bauteilkanten").GetVisibility()
        mapper = fenster.ansicht.actors["bauteil"].mapper
        assert mapper.GetResolveCoincidentTopology() != 0, "Flächen hinter die Kanten"

    def test_kein_raster_beim_originalteil(self, fenster, tmp_path, monkeypatch):
        """Nutzer, 02.12.2026: Das Raster gehört nur ins Ergebnis; beim Original zeigt die
        Bauteillage die Bettebene."""
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        assert "boden" not in fenster.ansicht.actors

    def test_markierungskanten_scheinen_nicht_durch(self, fenster, tmp_path, monkeypatch):
        """Nutzer, 02.12.2026: Die Kanten einer Zone schienen durch das massive Bauteil."""
        from voxwerk.ui.qt.szene import verdeckte_kanten_akteur

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.append(self._block())
        fenster._zeige_markierungen()
        hinten = verdeckte_kanten_akteur(fenster.ansicht, "zone_kanten_0")
        assert hinten is not None and not hinten.GetVisibility()

    def test_die_zone_hat_sichtbare_kanten(self, fenster, tmp_path, monkeypatch):
        """Die Kanten des Offsets sollen im Bild stehen, nicht nur die Fläche."""
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.append(self._block())
        fenster._zeige_markierungen()
        assert "zone_kanten_0" in fenster.ansicht.actors

    def _lager_und_kraft(self):
        from voxwerk.config.lesen import AuswahlAngabe

        def ebene(p, n):
            return AuswahlAngabe(
                art="ebene",
                werte={"punkt_mm": np.array(p, dtype=float), "normale": np.array(n, dtype=float)},
            )

        return [
            ("lager", "unten", ebene([0, 0, 0], [0, 0, -1]), None),
            (
                "kraft",
                "oben",
                ebene([0, 0, 10], [0, 0, 1]),
                (50.0, np.array([0.0, 0.0, -1.0])),
                1,
                None,
                {},
            ),
        ]

    def test_lager_und_kraft_haben_eine_deckende_flaeche_mit_rand(
        self, fenster, tmp_path, monkeypatch
    ):
        """Gemeldet 24.11.2026: Lager und Kraft sind im durchsichtigen Bauteil nicht zu sehen.

        Die eingefärbten Dreiecke gingen im Bauteil unter; jetzt liegt je Art eine deckendere
        Fläche samt Rand darüber. Sie ist nicht anklickbar (der Picker darf sie nicht treffen).
        """
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.extend(self._lager_und_kraft())
        fenster._zeige_markierungen()
        akteure = fenster.ansicht.actors
        for name in ("lager_flaeche", "kraft_flaeche", "lager_rand", "kraft_rand"):
            assert name in akteure, name
            assert not akteure[name].GetPickable(), f"{name} darf nicht anklickbar sein"
        assert akteure["lager_flaeche"].prop.opacity >= 0.8

    def test_entfernte_markierungen_lassen_keine_flaeche_stehen(
        self, fenster, tmp_path, monkeypatch
    ):
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.extend(self._lager_und_kraft())
        fenster._zeige_markierungen()
        fenster._neue.clear()
        fenster._zeige_markierungen()
        for name in ("lager_flaeche", "kraft_flaeche", "lager_rand", "kraft_rand"):
            assert name not in fenster.ansicht.actors, name

    def test_die_zone_hat_die_farbe_ihrer_definition(self, fenster, tmp_path, monkeypatch):
        """Gemeldet 24.11.2026: Der Offset eines Lagers blau, einer Kraft rot, sonst grün."""
        import pyvista as pv

        from voxwerk.ui.qt.szene import FARBE_GESCHUETZT, FARBE_KRAFT, FARBE_LAGER

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        lager, kraft = self._lager_und_kraft()
        block = self._block()
        fenster._neue.extend(
            [
                lager,
                kraft,
                ("geschuetzt", "unten_zone", block[2], None),
                ("geschuetzt", "oben_zone", block[2], None),
                ("geschuetzt", "rippe", block[2], None),
            ]
        )
        fenster._zeige_markierungen()
        akteure = fenster.ansicht.actors
        erwartet = {0: FARBE_LAGER, 1: FARBE_KRAFT, 2: FARBE_GESCHUETZT}
        for nummer, farbe in erwartet.items():
            for name in (f"zone_{nummer}", f"zone_kanten_{nummer}"):
                ist = tuple(akteure[name].prop.color)[:3]
                assert ist == pytest.approx(pv.Color(farbe).float_rgb, abs=1e-3), name

    def test_eine_entfernte_zone_verschwindet_aus_dem_bild(self, fenster, tmp_path, monkeypatch):
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.append(self._block())
        fenster._zeige_markierungen()
        assert "zone_0" in fenster.ansicht.actors
        fenster._neue.clear()
        fenster._zeige_markierungen()
        assert "zone_0" not in fenster.ansicht.actors
        assert "zone_kanten_0" not in fenster.ansicht.actors

    def test_die_linke_taste_bewegt_die_kamera_nicht(self, fenster):
        """Gemeldet: "das Teil haengt nach dem Auswaehlen meiner Flaeche
        immer noch an der Maus und wird verschoben".

        pyvistas Belegungen kennen kein "nichts tun" -- die linke Taste
        schob. Jetzt haengt ein eigener Stil an der Ansicht.
        """
        from voxwerk.ui.qt.kamera import Markierstil

        stil = fenster.ansicht.iren.interactor.GetInteractorStyle()
        assert isinstance(stil, Markierstil)

    def test_die_normale_kommt_aus_unserem_netz(self, fenster, tmp_path, monkeypatch):
        """Vorher wurde dafuer das ganze Netz durch `compute_normals`
        geschickt -- 22,6 ms, bei jeder Mausbewegung."""
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()

        normale = fenster._normale_von(0)
        assert len(normale) == 3
        assert np.isclose(np.linalg.norm(normale), 1.0)

    def test_eine_unsinnige_zellennummer_wirft_nicht(self, fenster, tmp_path, monkeypatch):
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        assert fenster._normale_von(-1) == (0.0, 0.0, 1.0)
        assert fenster._normale_von(10**9) == (0.0, 0.0, 1.0)

    def test_der_hover_loescht_die_markierungen_nicht(self, fenster, tmp_path, monkeypatch):
        """Der Hover setzte alle Farben zurueck -- und damit auch die
        Markierungen, bis etwas anderes sie neu malte."""
        from voxwerk.config.lesen import AuswahlAngabe
        from voxwerk.ui.qt.szene import FARBFELD

        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()
        fenster._neue.append(
            (
                "lager",
                "unten",
                AuswahlAngabe(
                    art="ebene",
                    werte={
                        "punkt_mm": np.zeros(3),
                        "normale": np.array([0.0, 0.0, -1.0]),
                    },
                ),
                None,
            )
        )
        fenster._zeige_markierungen()
        netz = fenster.ansicht.actors["bauteil"].mapper.dataset
        mit_markierung = netz.cell_data[FARBFELD].copy()

        # Ein Hover und zurueck: Die Markierung muss wieder dastehen.
        fenster._stelle_grundfarben_her()
        assert np.array_equal(netz.cell_data[FARBFELD], mit_markierung)

    def test_generieren_sagt_was_fehlt_statt_zu_rechnen(self, fenster, tmp_path, monkeypatch):
        """Ohne Lager lehnt der Leser die Datei ab. Der Nutzer soll das
        vorher erfahren, und zwar als Satz."""
        self._waehle(monkeypatch, self._modell(tmp_path))
        fenster._neu_aus_modell()

        gesehen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "information",
            staticmethod(lambda _eltern, _titel, text, *a, **k: gesehen.append(text)),
        )
        fenster._generieren()

        assert gesehen, "Es muss eine Auskunft kommen."
        assert "Lager" in gesehen[0] and "Kraft" in gesehen[0]
        assert fenster._laufwerk is None, "Gerechnet werden darf hier nichts."


class TestSchliessen:
    """Das Renderfenster wird beim Schließen selbst beendet (Linux-Befund, 24.11.2026).

    Sonst finalisierte VTK es erst beim Beenden des Programms und rief dabei eine Qt-Funktion
    auf, deren Objekt Qt schon gelöscht hatte: je Fenster ein Traceback "QOpenGLContext already
    deleted" im Terminal (Windows und Linux, ohne Folge für das Ergebnis).
    """

    def test_nach_dem_schliessen_ist_die_ansicht_beendet(self, fenster):
        assert not fenster.ansicht._closed
        fenster.close()
        assert fenster.ansicht._closed

    def test_wer_das_schliessen_ablehnt_behaelt_die_ansicht(self, fenster, monkeypatch):
        monkeypatch.setattr(type(fenster), "_darf_verlassen", lambda self: False)
        fenster.close()
        assert not fenster.ansicht._closed


class TestEineAnsichtFuerDenEntwurf:
    """Es gibt keine eigene Ansicht „Original“ mehr (Nutzer, 24.11.2026).

    Sie zeigte das Bauteil allein, massiv. Das kann der Entwurfsraum mit der Transparenz 0 % auch;
    zwei Fenster für dasselbe Bauteil waren eines zu viel. „Spannung Original“, die Spannung des
    Originalteils, ist etwas anderes und bleibt.
    """

    def test_der_entwurfsraum_ist_der_einzige_eintrag_vor_dem_ergebnis(self, fenster):
        eintraege = [
            fenster._ansichtswahl.itemData(i) for i in range(fenster._ansichtswahl.count())
        ]
        assert eintraege == ["Entwurfsraum"]

    def test_der_alte_name_stuerzt_nicht_und_zeigt_den_entwurfsraum(self, fenster, monkeypatch):
        from pathlib import Path

        from voxwerk.ui.qt import fenster as modul

        fenster._ansicht_gewaehlt("Original")  # ohne Aufbau: nichts, kein Absturz
        fenster.oeffne(Path(__file__).resolve().parents[1] / "examples" / "winkel_test.yaml")
        gezeichnet: list[str] = []
        monkeypatch.setattr(
            modul, "zeichne", lambda *a, **k: gezeichnet.append("entwurf") or {"bauteil": 1}
        )
        fenster._ansicht_gewaehlt("Original")
        assert gezeichnet, "Ein unbekannter Name fällt auf den Entwurfsraum zurück."
