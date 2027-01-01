# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Ansicht „Bruchgefahr“: Werte aus dem Nachweis, Datei, Übertragung, Bild und Text."""

from __future__ import annotations

import re
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from test_lagerkraefte import (  # noqa: F401 -- `ordner` ist eine Fixture
    FEST,
    RECHTS,
    _kraft,
    _nachweis,
    ordner,
)

from voxwerk.strength.bruchgefahr import (
    BRUCHTEXTE,
    Bruchgefahr,
    auslastung_auf_punkte,
    ergaenze,
    lies_bruchgefahr,
    schreibe_bruchgefahr,
)
from voxwerk.strength.versagen import MODEN, VON_MISES
from voxwerk.ui import sprache
from voxwerk.validation.tetraeder_fe import quadernetz

BIEGUNG = _kraft(name="quer", kraft_N=[0, 0, -20], auswahl=RECHTS)
ZUG = _kraft(name="zug", kraft_N=[5, 0, 0], auswahl=RECHTS, lastfall=2)


def _beispiel(**felder) -> Bruchgefahr:
    """Ein Balken, dessen Auslastung mit x steigt; das Ende bei x > 30 zählt nicht."""
    knoten, tets = quadernetz((40, 10, 10), (8, 2, 2))
    x = knoten[:, 0]
    werte = dict(
        knoten=knoten,
        tetraeder=tets,
        auslastung=np.where(x > 30, 9.0, x / 100),
        bewertet=x <= 30,
        ort_mm=(30.0, 5.0, 10.0),
        hoechste=0.3,
        mode="zug_quer",
        lastfall="",
        sicherheitsfaktor=2.0,
    )
    return Bruchgefahr(**(werte | felder))


# --- Nachweis --------------------------------------------------------------------------------


def test_die_schwaechste_stelle_ist_die_zahl_des_nachweises(ordner):  # noqa: F811
    feld: dict = {}
    e = _nachweis(ordner, FEST, [BIEGUNG, ZUG], zusatz={"bruchfeld": feld})
    b = feld["bruchgefahr"]
    assert b.hoechste == e.auslastung_netz
    assert b.sicherheit == pytest.approx(b.sicherheitsfaktor / e.auslastung_netz)
    stelle = np.linalg.norm(b.knoten - b.ort_mm, axis=1).argmin()
    assert b.bewertet[stelle] and b.auslastung[stelle] == pytest.approx(b.hoechste)
    assert b.lastfall == e.auslastung_je_lastfall[0][0]  # Biegung führt, Zug ist klein
    assert b.mode in MODEN and b.sicherheitsfaktor >= 1.0
    assert not b.bewertet.all()  # um das Lager wird nicht bewertet


def test_bei_einem_lastfall_bleibt_sein_name_weg_und_der_nachweis_gleich(ordner):  # noqa: F811
    feld: dict = {}
    mit = _nachweis(ordner, FEST, [BIEGUNG], zusatz={"bruchfeld": feld})
    ohne = _nachweis(ordner, FEST, [BIEGUNG])
    assert feld["bruchgefahr"].lastfall == ""
    assert mit.auslastung_netz == ohne.auslastung_netz


def test_huellkurve_und_mode_gehoeren_zum_fuehrenden_lastfall():
    moden_a, moden_b = np.zeros((3, 5)), np.zeros((3, 5))
    moden_a[:, 3], moden_b[:, 0] = [0.1, 0.4, 5.0], [0.3, 0.2, 6.0]
    zaehlt = np.array([True, True, False])
    feld: dict = {}
    for moden, name in ((moden_a, "a"), (moden_b, "b")):
        ergaenze(feld, 2.0 * moden.max(axis=1), zaehlt, moden, name)
    np.testing.assert_allclose(feld["auslastung"], [0.6, 0.8, 12.0])
    assert (feld["stelle"], feld["mode"], feld["lastfall"]) == (1, "zug_eben", "a")
    assert feld["hoechste"] == pytest.approx(0.8)
    isotrop: dict = {}
    ergaenze(isotrop, np.ones(3), zaehlt, np.ones((3, 1)), "a")
    assert isotrop["mode"] == VON_MISES


def test_jede_mode_hat_einen_text():
    assert set(BRUCHTEXTE) == {*MODEN, VON_MISES}


# --- Datei und Übertragung -------------------------------------------------------------------


def test_die_datei_gibt_dasselbe_zurueck(tmp_path):
    datei, b = tmp_path / "bruchgefahr.npz", _beispiel(lastfall="2")
    schreibe_bruchgefahr(datei, b)
    zurueck = lies_bruchgefahr(datei)
    np.testing.assert_allclose(zurueck.auslastung, b.auslastung, rtol=1e-6)
    np.testing.assert_array_equal(zurueck.bewertet, b.bewertet)
    for name in ("ort_mm", "hoechste", "mode", "lastfall", "sicherheitsfaktor"):
        assert getattr(zurueck, name) == getattr(b, name)
    with pytest.raises(ValueError, match="je Knoten"):
        schreibe_bruchgefahr(datei, replace(b, bewertet=b.bewertet[1:]))
    with pytest.raises(ValueError, match="gibt es nicht"):
        lies_bruchgefahr(tmp_path / "fehlt.npz")
    datei.write_bytes(b"kaputt")
    with pytest.raises(ValueError, match="nicht lesbar"):
        lies_bruchgefahr(datei)


def test_nicht_bewertete_ecken_faerben_nicht_ab():
    """Zwischen x = 30 und 35 liegt die Grenze: bis zur Hälfte der Randwert, dann NaN."""
    punkte = np.array([[10.0, 5, 10], [20, 0, 5], [31, 5, 10], [39, 5, 10]])
    werte = auslastung_auf_punkte(punkte, _beispiel())
    np.testing.assert_allclose(werte[:3], [0.1, 0.2, 0.3], atol=1e-9)
    assert np.isnan(werte[3])


# --- Fenster ---------------------------------------------------------------------------------

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")
pytest.importorskip("pyvistaqt", reason="pyvistaqt ist nicht installiert")
trimesh = pytest.importorskip("trimesh")


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung, tmp_path):
    from PySide6.QtCore import QSettings

    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    f._einstellungen = QSettings(str(tmp_path / "test.ini"), QSettings.Format.IniFormat)
    f._zeige_bericht = lambda datei: None
    f._kamera_einpassen = lambda: None
    yield f
    f.close()


def _lauf(ordner, gefahr):  # noqa: F811
    ordner.mkdir(parents=True, exist_ok=True)
    haut = trimesh.creation.box(extents=(40, 10, 10))
    haut.apply_translation([20, 5, 5])
    haut.export(str(ordner / "ergebnis.stl"))
    if gefahr is not None:
        schreibe_bruchgefahr(ordner / "bruchgefahr.npz", gefahr)
    return ordner


def _zeige(fenster, tmp_path, gefahr):
    fenster._zeige_ergebnis(_lauf(tmp_path / "lauf", gefahr))
    fenster.aufbau = SimpleNamespace(system=None, geometrie=None)
    fenster._ansichtswahl.setCurrentIndex(fenster._ansichtswahl.findData("Bruchgefahr"))
    return fenster


def test_alte_laeufe_haben_die_ansicht_nicht(fenster, tmp_path):
    fenster._zeige_ergebnis(_lauf(tmp_path / "neu", _beispiel()))
    assert fenster._ansichtswahl.findData("Bruchgefahr") >= 0
    fenster._zeige_ergebnis(_lauf(tmp_path / "alt", None))
    assert fenster._ansichtswahl.findData("Bruchgefahr") < 0
    fenster._zeige_ergebnis(_lauf(tmp_path / "neu", _beispiel()))
    fenster._ergebnis_vergessen()
    assert fenster._ansichtswahl.findData("Bruchgefahr") < 0 and fenster._bruchgefahr is None


def test_farben_sind_fest_und_grau_heisst_nicht_bewertet(fenster, tmp_path):
    import matplotlib

    _zeige(fenster, tmp_path, _beispiel())
    netz = fenster.ansicht.renderer.actors["bruchgefahr"].mapper.dataset
    x, farbe = netz.points[:, 0], np.asarray(netz.point_data["farbe"]).astype(int)
    for ort, wert in ((0.0, 0.0), (30.0, 0.3)):
        soll = 255 * np.array(matplotlib.colormaps["turbo"](wert)[:3])
        nah = np.abs(x - x[np.abs(x - ort).argmin()]) < 1e-6
        assert np.abs(farbe[nah] - soll).max() < 8
    ende = farbe[x > 39.9]
    assert (ende == ende[0]).all() and np.ptp(ende[0]) < 25  # grau
    assert fenster._farbskala.maximum == 100.0 and "Grau" in fenster._farbskala.titel


def test_ueber_der_grenze_bleibt_es_rot(fenster, tmp_path):
    gefahr = _beispiel()
    _zeige(
        fenster,
        tmp_path,
        replace(
            gefahr,
            auslastung=np.full(len(gefahr.knoten), 3.0),
            bewertet=np.ones(len(gefahr.knoten), dtype=bool),
            hoechste=3.0,
        ),
    )
    netz = fenster.ansicht.renderer.actors["bruchgefahr"].mapper.dataset
    r, g, b = np.asarray(netz.point_data["farbe"])[0].astype(int)
    assert r > 100 and g < 30 and b < 30
    assert "Grau" not in fenster._farbskala.titel


@pytest.mark.parametrize(
    ("hoechste", "satz", "last"),
    [
        (0.19, "Sicherheitsfaktor erreicht", "10,5"),
        (1.0, "Sicherheitsfaktor erreicht", "2,00"),
        (1.0005, "Sicherheitsfaktor unter Zielwert", "1,99"),  # abgerundet, nicht 2,00
        (1.07, "Sicherheitsfaktor unter Zielwert", "1,86"),
        (2.0, "Sicherheitsfaktor unter Zielwert", "1,00"),
        (2.5, "Bauteil versagt", "0,80"),
        (0.001, "Sicherheitsfaktor erreicht", "über 100"),
    ],
)
def test_die_karte_sagt_ob_es_haelt(fenster, hoechste, satz, last):
    """Last und Sicherheitsfaktor (2) getrennt: erst das Urteil, dann der Sicherheitsfaktor."""
    karte = fenster._bruchkarte
    karte.zeige(_beispiel(hoechste=hoechste, lastfall="2"))
    assert satz in karte.urteil.text()
    assert karte.last.text() == f"Rechnerischer Sicherheitsfaktor: {last} (Ziel: ≥ 2,0)"
    assert karte.art.text() == "Kritische Beanspruchung: Zug quer zu den Schichten (Z) (Lastfall 2)"


def test_der_wortlaut_des_nutzers(fenster):
    """Nutzer, 01.01.2027, deutsch und englisch; ein Zielwert mit zwei Stellen bleibt genau."""
    gefahr = _beispiel(hoechste=2.0 / 1.875, mode="druck_quer")
    karte = fenster._bruchkarte
    sprache.setze_sprache("en")
    try:
        karte.zeige(gefahr)
        assert [z.text() for z in (karte.urteil, karte.last, karte.art)] == [
            "Below target safety factor",
            "Calculated safety factor: 1.87 (target: ≥ 2.0)",
            "Critical load mode: Compression across layers (Z)",
        ]
    finally:
        sprache.setze_sprache("de")
    karte.zeige(replace(gefahr, sicherheitsfaktor=1.25))
    assert "(Ziel: ≥ 1,25)" in karte.last.text()


@pytest.mark.parametrize("breite", [220, 1000])
def test_die_karte_schneidet_keinen_text_ab(anwendung, breite):
    from voxwerk.ui.qt.bruchkarte import Bruchkarte

    halter = qt.QWidget()
    spalte = qt.QVBoxLayout(halter)
    karte = Bruchkarte()
    spalte.addWidget(karte)
    spalte.addStretch(1)
    halter.resize(breite, 400)
    halter.show()
    karte.zeige(_beispiel(hoechste=1.07))
    for _ in range(3):
        anwendung.processEvents()
    for zeile in (karte.urteil, karte.last, karte.art):
        assert zeile.height() >= zeile.heightForWidth(zeile.width())
    halter.close()


def test_die_karte_ist_nur_in_dieser_ansicht_da(fenster, tmp_path):
    assert fenster._bruchkarte.isHidden()
    _zeige(fenster, tmp_path, _beispiel())
    assert not fenster._bruchkarte.isHidden()
    fenster._ansichtswahl.setCurrentIndex(fenster._ansichtswahl.findData("Ergebnis"))
    assert fenster._bruchkarte.isHidden()
    fenster._ansichtswahl.setCurrentIndex(fenster._ansichtswahl.findData("Bruchgefahr"))
    fenster._ergebnis_vergessen()
    assert fenster._bruchkarte.isHidden()


@pytest.mark.parametrize("mode", list(BRUCHTEXTE))
def test_auf_englisch_bleibt_nichts_deutsch(fenster, mode):
    karte = fenster._bruchkarte
    texte = []
    sprache.setze_sprache("en")
    try:
        for hoechste in (0.001, 0.5, 1.5, 3.0):
            karte.zeige(_beispiel(mode=mode, hoechste=hoechste, lastfall="1 (Gegenrichtung)"))
            texte += [karte.urteil.text(), karte.last.text(), karte.art.text(), karte.toolTip()]
        assert sprache.uebersetze("Bricht hier zuerst") == "Breaks here first"
    finally:
        sprache.setze_sprache("de")
    text = " ".join(texte)
    assert "Calculated safety factor" in text and "Critical load mode" in text
    assert not re.search(
        r"[äöüß]|Schicht|Lastfall|Sicherheit|Bauteil|Ziel|Zug|Druck|nach von", text
    )


def test_der_sprachwechsel_nimmt_die_skala_mit_und_laesst_die_kamera(fenster, tmp_path):
    _zeige(fenster, tmp_path, _beispiel())
    fenster.ansicht.camera_position = [(100, 90, 80), (20, 5, 5), (0, 0, 1)]
    sprache.setze_sprache("en")
    try:
        fenster._uebersetzer.anwenden()
        fenster.aufbau = None  # der Ersatz hat kein Gitter für die Zusammenfassung
        fenster._beschrifte_neu()
        assert "Utilisation" in fenster._farbskala.titel
        assert "Target safety factor met" in fenster._bruchkarte.urteil.text()
        assert np.allclose(fenster.ansicht.camera_position[0], (100, 90, 80))
    finally:
        sprache.setze_sprache("de")
        fenster._uebersetzer.anwenden()


@pytest.mark.parametrize("ort", [(20.0, 0.0, 5.0), (20.0, 10.0, 5.0), (20.0, 5.0, 0.0)])
def test_die_kamera_steht_auf_der_seite_der_stelle(fenster, tmp_path, ort):
    _zeige(fenster, tmp_path, _beispiel(ort_mm=ort))
    fenster._blicke_auf_bruchstelle()
    zur_kamera = np.asarray(fenster.ansicht.camera_position[0]) - ort
    nach_aussen = np.asarray(ort) - (20.0, 5.0, 5.0)
    assert zur_kamera @ nach_aussen > 0.0


def test_ein_verdeckter_blick_wird_gemieden():
    """Eine Platte über der halben Fläche: Die Kamera weicht auf die freie Seite aus."""
    import pyvista as pv

    from voxwerk.ui.qt.szene import blick_auf

    unten = pv.Box((0, 40, 0, 40, 0, 2)).triangulate()
    dach = pv.Box((10, 400, -400, 400, 8, 10)).triangulate()
    blick = blick_auf(unten.merge(dach, merge_points=False), np.array([8.0, 20.0, 2.0]))
    assert blick[0] < 0 and blick[2] > 0
