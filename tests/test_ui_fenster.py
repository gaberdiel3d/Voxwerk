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

import pytest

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
    from strukturoptimierer.ui.qt.fenster import Hauptfenster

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
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.ui.qt.fenster import SCHIEBER_JE_MM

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

        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.ui.qt.fenster import SCHIEBER_JE_MM

        k = replace(lies_konfiguration(BEISPIEL), voxelgroesse_mm=4.0)  # Grenze 2,0
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()

        assert fenster._voxel.value() / SCHIEBER_JE_MM == pytest.approx(4.0)

    def test_die_druckerwerte_stehen_unveraendert_in_den_feldern(self, fenster):
        from strukturoptimierer.config.lesen import lies_konfiguration

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()

        d = k.drucker
        assert fenster._schichthoehe.value() == pytest.approx(d.schichthoehe_mm)
        assert fenster._winkel.value() == pytest.approx(d.ueberhangwinkel_grad)
        assert fenster._bruecke.value() == pytest.approx(d.bruecken_laenge_mm)
        assert fenster._durchmesser.value() == pytest.approx(d.min_durchmesser_xy_mm)

    def test_die_reduktion_steht_unveraendert_da(self, fenster):
        from strukturoptimierer.config.lesen import lies_konfiguration

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()
        assert fenster._reduktion.value() == pytest.approx(k.ziel.wert)


class TestWasDerDialogZurueckgibt:
    """`aktuelle_konfiguration` ist das, was gespeichert oder gerechnet wird."""

    def test_ohne_aenderung_kommt_dasselbe_heraus(self, fenster):
        """Oeffnen und sofort speichern darf nichts veraendern."""
        from strukturoptimierer.config.lesen import lies_konfiguration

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
        from strukturoptimierer.config.lesen import lies_konfiguration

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
        from strukturoptimierer.config.lesen import lies_konfiguration

        k = lies_konfiguration(BEISPIEL)
        fenster.pfad = BEISPIEL
        fenster.konfiguration = k
        fenster._fuelle_felder()
        return k

    def test_ein_markiertes_lager_kommt_dazu(self, fenster):
        import numpy as np

        from strukturoptimierer.ui.klick import auswahl_aus_klick

        k = self._geladen(fenster)
        system = _system()
        angabe = auswahl_aus_klick(system, (1.0, 2.0, 3.0), (0.0, 0.0, 1.0), art="lager")
        fenster._neue.append(("lager", "neues_lager", angabe, None))

        zurueck = fenster.aktuelle_konfiguration()
        assert len(zurueck.lager) == len(k.lager) + 1
        assert zurueck.lager[-1].name == "neues_lager"
        assert np.allclose(zurueck.lager[-1].auswahl.werte["punkt_mm"], [1.0, 2.0, 3.0])

    def test_was_in_der_datei_stand_bleibt_stehen(self, fenster):
        """Ein Klick ergaenzt die Aufgabe, er wirft nichts weg.

        Still zu loeschen waere die unangenehmste Art, Arbeit zu verlieren.
        """
        from strukturoptimierer.ui.klick import auswahl_aus_klick

        k = self._geladen(fenster)
        fenster._neue.append(
            ("lager", "dazu", auswahl_aus_klick(_system(), (0, 0, 0), (0, 0, 1), "lager"), None)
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

        from strukturoptimierer.ui.klick import auswahl_aus_klick

        self._geladen(fenster)
        angabe = auswahl_aus_klick(_system(), (0.0, 0.0, 10.0), (0.0, 0.0, 1.0), art="kraft")
        fenster._neue.append(("kraft", "druck_von_oben", angabe, 250.0))

        kraft = fenster.aktuelle_konfiguration().kraefte[-1]
        assert kraft.name == "druck_von_oben"
        assert np.allclose(kraft.kraft_N, [0.0, 0.0, -250.0])
        assert np.allclose(kraft.moment_Nmm, [0.0, 0.0, 0.0])

    def test_eine_bettflaeche_kommt_dazu(self, fenster):
        from strukturoptimierer.ui.klick import bettflaeche_aus_klick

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

        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.config.schreiben import schreibe_konfiguration
        from strukturoptimierer.ui.klick import auswahl_aus_klick

        self._geladen(fenster)
        fenster._neue.append(
            (
                "kraft",
                "seitlich",
                auswahl_aus_klick(_system(), (5.0, 0.0, 5.0), (0.0, -1.0, 0.0), "kraft"),
                80.0,
            )
        )
        (tmp_path / "materials").mkdir()
        shutil.copy(
            WURZEL / "materials" / "pla_basic.yaml",
            tmp_path / "materials" / "pla_basic.yaml",
        )
        ziel = schreibe_konfiguration(tmp_path / "lauf.yaml", fenster.aktuelle_konfiguration())
        wieder = lies_konfiguration(ziel)
        assert wieder.kraefte[-1].name == "seitlich"


def _system():
    """Ein Druckkoordinatensystem ohne Drehung -- die Drehung selbst prueft
    `tests/test_ui_klick.py`."""
    import numpy as np

    from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem

    return Druckkoordinatensystem.aus_bettflaeche(np.zeros(3), np.array([0.0, 0.0, 1.0]), "probe")
