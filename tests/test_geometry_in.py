# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zur Drehung ins Druckkoordinatensystem und zur Voxelisierung.

Pflichttests nach Konzept, M1: "Voxelvolumen von Quader und Zylinder gegen die
exakten Werte und Konvergenz mit der Voxelgroesse; ... die Drehung bringt die
Normale der Bettflaeche auf +z."

Dazu zwei Fallen aus "Typische Fehler":
- "Normale der Bettflaeche zeigt nach aussen statt ins Bauteil: Das Bauteil
  steht auf dem Kopf. Kontrolle: Test der Drehung."
- "Randvoxel falsch gezaehlt: Voxelvolumen und CAD-Volumen weichen stark ab.
  Kontrolle: Test mit Quader und Zylinder."

Die Pruefkoerper sind bewusst klein. Die Punkt-in-Koerper-Abfrage von trimesh
schafft nur rund 6.000 Punkte je Sekunde; mit grossen Koerpern braeuchte diese
Datei Minuten statt Sekunden.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.core import Gitter  # noqa: E402
from voxwerk.geometry_in import voxel as voxel_modul  # noqa: E402
from voxwerk.geometry_in.druckkoordinaten import (  # noqa: E402
    Druckkoordinatensystem,
    drehmatrix_auf_z,
    pruefe_bettflaeche,
)
from voxwerk.geometry_in.voxel import (  # noqa: E402
    baue_gitter,
    randelemente,
    volumenanteil,
    voxelisiere,
)


def quader(laenge=8.0, breite=6.0, hoehe=4.0):
    """Achsparalleler Quader, der mit einer Ecke im Ursprung auf dem Bett steht."""
    netz = trimesh.creation.box(extents=(laenge, breite, hoehe))
    netz.apply_translation([laenge / 2, breite / 2, hoehe / 2])
    return netz


def zylinder(radius=3.0, hoehe=4.0, seiten=256, versatz=(0.0, 0.0)):
    """Ein Zylinder, der auf dem Bett steht.

    `versatz` schiebt ihn gegen das Gitter. Das ist fuer Konvergenztests
    wichtig: Sitzt der Zylinder genau auf Gitterlinien, heben sich die
    Randfehler symmetrisch auf und die Abweichung bleibt beim Verfeinern
    stehen, statt kleiner zu werden.
    """
    netz = trimesh.creation.cylinder(radius=radius, height=hoehe, sections=seiten)
    netz.apply_translation([radius + versatz[0], radius + versatz[1], hoehe / 2])
    return netz


def pruefzylinder():
    """Nicht am Gitter ausgerichtet, fuer Genauigkeit und Konvergenz."""
    return zylinder(radius=3.3, hoehe=4.7, versatz=(0.17, 0.23)), np.pi * 3.3**2 * 4.7


def grober_pruefzylinder():
    """Noch kleiner, fuer Tests, die nur die Regel pruefen und nicht die Genauigkeit."""
    return zylinder(radius=2.3, hoehe=3.1, versatz=(0.17, 0.23)), np.pi * 2.3**2 * 3.1


# --------------------------------------------------------------------------- #
# Drehung
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "normale",
    [[0, 0, 1], [0, 0, -1], [0, 1, 0], [1, 0, 0], [1, 1, 1], [-2, 3, -1], [0, 0, 5]],
)
def test_drehung_bringt_die_normale_auf_plus_z(normale: list[float]) -> None:
    """Konzept, Pflichttest: "die Drehung bringt die Normale der Bettflaeche auf +z"."""
    r = drehmatrix_auf_z(normale)
    n = np.asarray(normale, dtype=float)
    n = n / np.linalg.norm(n)
    assert np.allclose(r @ n, [0.0, 0.0, 1.0], atol=1e-12)


@pytest.mark.parametrize("normale", [[0, 0, 1], [0, 0, -1], [1, 1, 1], [-2, 3, -1]])
def test_drehmatrix_ist_eine_echte_drehung(normale: list[float]) -> None:
    """Keine Spiegelung -- die wuerde das Bauteil verkehrt herum legen."""
    r = drehmatrix_auf_z(normale)
    assert np.allclose(r @ r.T, np.eye(3), atol=1e-12)
    assert float(np.linalg.det(r)) == pytest.approx(1.0, abs=1e-12)


def test_drehung_ist_reproduzierbar() -> None:
    """Konzept: deterministische Laeufe."""
    assert np.array_equal(drehmatrix_auf_z([1, 2, 3]), drehmatrix_auf_z([2, 4, 6]))


def test_nullvektor_als_normale_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="Nullvektor"):
        drehmatrix_auf_z([0, 0, 0])


def test_bettebene_liegt_bei_z_null() -> None:
    system = Druckkoordinatensystem.aus_bettflaeche([3.0, 4.0, 5.0], [0, 1, 0])
    assert system.punkt_hin([3.0, 4.0, 5.0])[2] == pytest.approx(0.0, abs=1e-12)


def test_hin_und_zurueck_ergibt_den_ausgangspunkt() -> None:
    system = Druckkoordinatensystem.aus_bettflaeche([1.0, -2.0, 0.5], [1, 2, 3])
    punkte = np.array([[0.0, 0.0, 0.0], [10.0, -3.0, 7.0], [1.0, 1.0, 1.0]])
    assert np.allclose(system.punkt_zurueck(system.punkt_hin(punkte)), punkte, atol=1e-10)
    richtungen = np.array([[1.0, 0.0, 0.0], [0.0, -1.0, 2.0]])
    assert np.allclose(
        system.richtung_zurueck(system.richtung_hin(richtungen)), richtungen, atol=1e-12
    )


def test_richtung_wird_nicht_verschoben() -> None:
    """Eine Richtung darf nur gedreht werden, nie verschoben -- sonst waeren Kraefte falsch."""
    system = Druckkoordinatensystem.aus_bettflaeche([100.0, 200.0, 300.0], [0, 0, 1])
    assert np.allclose(system.richtung_hin([1.0, 0.0, 0.0]), [1.0, 0.0, 0.0])


def test_druckrichtung_im_cad_system() -> None:
    system = Druckkoordinatensystem.aus_bettflaeche([0, 0, 0], [0, 1, 0])
    assert np.allclose(system.richtung_zurueck([0.0, 0.0, 1.0]), [0.0, 1.0, 0.0], atol=1e-12)


def test_netz_wird_mitgedreht() -> None:
    netz = quader()
    system = Druckkoordinatensystem.aus_bettflaeche([0, 0, 0], [0, 1, 0])
    gedreht = system.netz_hin(netz)
    assert gedreht.volume == pytest.approx(netz.volume, rel=1e-12)
    # Die ehemalige y-Ausdehnung (6 mm) liegt jetzt in z.
    hoehe = gedreht.bounds[1][2] - gedreht.bounds[0][2]
    assert hoehe == pytest.approx(6.0, rel=1e-10)
    assert netz.bounds[0][1] == pytest.approx(0.0)  # Eingabe unveraendert


# --------------------------------------------------------------------------- #
# Pruefung der Bettflaeche
# --------------------------------------------------------------------------- #


def test_gueltige_bettflaeche_wird_angenommen() -> None:
    netz = quader()
    system = pruefe_bettflaeche(netz, [0, 0, 0], [0, 0, 1], voxelgroesse_mm=1.0, name="flach")
    hoehen = system.punkt_hin(np.asarray(netz.vertices))[:, 2]
    assert hoehen.min() == pytest.approx(0.0, abs=1e-12)
    assert hoehen.max() == pytest.approx(4.0, rel=1e-12)


def test_normale_nach_aussen_wird_abgewiesen() -> None:
    """Konzept, "Typische Fehler": Das Bauteil stuende auf dem Kopf."""
    netz = quader()
    with pytest.raises(ValueError, match="auf dem Kopf"):
        pruefe_bettflaeche(netz, [0, 0, 0], [0, 0, -1], voxelgroesse_mm=1.0, name="falschrum")


def test_bettflaeche_ohne_beruehrung_wird_abgewiesen() -> None:
    """Konzept: Die Bettflaeche muss den Entwurfsraum beruehren."""
    netz = quader()
    with pytest.raises(ValueError, match="schwebt"):
        pruefe_bettflaeche(netz, [0, 0, -5.0], [0, 0, 1], voxelgroesse_mm=1.0, name="zu tief")


def test_toleranz_ist_eine_halbe_voxelkante() -> None:
    """Konzept: "Toleranz eine halbe Voxelkante"."""
    netz = quader()
    pruefe_bettflaeche(netz, [0, 0, -0.4], [0, 0, 1], voxelgroesse_mm=1.0)
    with pytest.raises(ValueError):
        pruefe_bettflaeche(netz, [0, 0, -0.6], [0, 0, 1], voxelgroesse_mm=1.0)


# --------------------------------------------------------------------------- #
# Gitter
# --------------------------------------------------------------------------- #


def test_gitterebenen_liegen_bei_vielfachen_von_h() -> None:
    """Konzept: "Gitterebenen bei Vielfachen von h ab der Bettebene"."""
    netz = quader(laenge=10.3, breite=7.7, hoehe=4.1)
    h = 0.5
    gitter = baue_gitter(netz, h, rand_voxel=0)
    for achse in range(3):
        vielfaches = gitter.ursprung_mm[achse] / h
        assert vielfaches == pytest.approx(round(vielfaches), abs=1e-9)


def test_gitter_umschliesst_das_netz() -> None:
    netz = quader(laenge=10.3, breite=7.7, hoehe=4.1)
    gitter = baue_gitter(netz, 0.5, rand_voxel=1)
    knoten = gitter.knotenkoordinaten()
    assert np.all(knoten.min(axis=0) <= netz.bounds[0] + 1e-9)
    assert np.all(knoten.max(axis=0) >= netz.bounds[1] - 1e-9)


def test_randlagen_vergroessern_das_gitter() -> None:
    netz = quader(laenge=10.0, breite=10.0, hoehe=10.0)
    ohne = baue_gitter(netz, 1.0, rand_voxel=0)
    mit = baue_gitter(netz, 1.0, rand_voxel=2)
    assert ohne.abmessungen == (10, 10, 10)
    assert mit.abmessungen == (14, 14, 14)


def test_zu_feines_gitter_wird_abgewiesen() -> None:
    """Lieber eine klare Meldung als ein Rechner, der sich aufhaengt."""
    netz = quader(laenge=200.0, breite=200.0, hoehe=200.0)
    with pytest.raises(ValueError, match="sprengt den Arbeitsspeicher"):
        baue_gitter(netz, 0.05)


# --------------------------------------------------------------------------- #
# Voxelisierung: Quader und Zylinder gegen die exakten Werte
# --------------------------------------------------------------------------- #


def test_quader_wird_exakt_getroffen() -> None:
    """Ein achsparalleler Quader auf dem Gitter muss exakt herauskommen."""
    netz = quader(8.0, 6.0, 4.0)
    ergebnis = voxelisiere(netz, baue_gitter(netz, 1.0, rand_voxel=1))
    assert ergebnis.voxelvolumen_mm3 == pytest.approx(8.0 * 6.0 * 4.0)
    assert ergebnis.volumenabweichung == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize(("h", "schranke"), [(1.0, 0.10), (0.5, 0.04)])
def test_zylindervolumen_bleibt_in_der_schranke(h: float, schranke: float) -> None:
    """Konzept, Pflichttest: Voxelvolumen des Zylinders gegen den exakten Wert.

    Gemessen am Pruefzylinder: +7,6 Prozent bei 1,0 mm und -2,1 Prozent bei
    0,5 mm Voxelkante. Die Schranken haben etwas Luft; die eigentliche Aussage
    traegt der Konvergenztest darunter.
    """
    netz, exakt = pruefzylinder()
    ergebnis = voxelisiere(netz, baue_gitter(netz, h, rand_voxel=1))
    assert abs(ergebnis.voxelvolumen_mm3 / exakt - 1.0) < schranke


def test_zylinderabweichung_wird_mit_feinerem_gitter_kleiner() -> None:
    """Konzept, Pflichttest: "Konvergenz mit der Voxelgroesse"."""
    netz, exakt = pruefzylinder()
    abweichungen = [
        abs(voxelisiere(netz, baue_gitter(netz, h, rand_voxel=1)).voxelvolumen_mm3 / exakt - 1.0)
        for h in (1.0, 0.5)
    ]
    assert abweichungen[0] > abweichungen[1]


def test_am_gitter_ausgerichtete_geometrie_konvergiert_nicht_zwangslaeufig() -> None:
    """Haelt einen Befund fest, der beim Schreiben der Tests aufgefallen ist.

    Ein Zylinder, dessen Achse genau auf einem Gitterpunkt sitzt, liefert bei
    0,5 mm und bei 0,25 mm Voxelkante **dieselbe** Abweichung: Die Randfehler
    heben sich symmetrisch auf, und Verfeinern bringt nichts mehr.

    Das ist kein Fehler, aber eine Warnung fuer den Bericht: Aus einem
    einzelnen Verfeinerungsschritt laesst sich nicht auf Konvergenz schliessen,
    wenn die Geometrie am Gitter ausgerichtet ist.
    """
    netz = zylinder(radius=3.0, hoehe=4.0)  # Achse auf (3, 3), also auf Gitterlinien
    exakt = np.pi * 3.0**2 * 4.0

    def abweichung(h: float) -> float:
        ergebnis = voxelisiere(netz, baue_gitter(netz, h, rand_voxel=1), genau=False)
        return ergebnis.voxelvolumen_mm3 / exakt - 1.0

    assert abweichung(0.5) == pytest.approx(abweichung(0.25), abs=1e-12)


# --------------------------------------------------------------------------- #
# Die Regel "mindestens halbes Volumen" und ihre Umsetzung
# --------------------------------------------------------------------------- #


def test_genaue_regel_stimmt_mit_vollstaendiger_abtastung() -> None:
    """Die Beschraenkung auf Randelemente darf das Ergebnis nicht veraendern.

    Das ist die Behauptung der Umsetzung: Nur am Rand koennen Mittelpunkttest
    und Volumenregel auseinandergehen, also genuegt es, dort genau zu rechnen.
    """
    netz, _exakt = grober_pruefzylinder()
    gitter = baue_gitter(netz, 1.0, rand_voxel=1)
    ueber_rand = voxelisiere(netz, gitter, genau=True).im_koerper
    vollstaendig = volumenanteil(netz, gitter) >= 0.5
    assert np.array_equal(ueber_rand, vollstaendig)


def test_mittelpunkttest_weicht_bei_grober_voxelkante_ab() -> None:
    """Haelt fest, warum die genaue Regel noetig ist.

    Bei gut aufgeloester Geometrie stimmen Mittelpunkttest und Volumenregel
    ueberein -- bei grober nicht. Der Mittelpunkttest ist dann zu grosszuegig:
    Er nimmt Elemente mit, deren Mittelpunkt zwar innen liegt, die aber weniger
    als halb gefuellt sind.

    Dieser Test war urspruenglich als Gleichwertigkeitsnachweis gedacht und hat
    die eigene Annahme widerlegt; siehe OP-6 in docs/befunde.md.
    """
    # Genommen wird der Pruefzylinder (r = 3,3 mm) bei 1 mm Voxelkante. Dort
    # wurden 12 von 567 Elementen unterschiedlich klassifiziert, alle mit
    # Fuellgrad zwischen 0,37 und 0,44. Ob es ueberhaupt Unterschiede gibt,
    # haengt an der Geometrie -- beim kleineren Zylinder (r = 2,3 mm) gibt es
    # bei derselben Voxelkante keine.
    netz, exakt = pruefzylinder()
    gitter = baue_gitter(netz, 1.0, rand_voxel=1)
    schnell = voxelisiere(netz, gitter, genau=False)
    genau = voxelisiere(netz, gitter, genau=True)

    assert not np.array_equal(schnell.im_koerper, genau.im_koerper)
    # Der Mittelpunkttest nimmt zu viel mit, nie zu wenig.
    assert np.all(genau.im_koerper <= schnell.im_koerper)
    # Und er liegt damit weiter vom wahren Volumen entfernt.
    assert abs(genau.voxelvolumen_mm3 - exakt) < abs(schnell.voxelvolumen_mm3 - exakt)


def test_randelemente_umfassen_alle_strittigen_stellen() -> None:
    """Belegt die Voraussetzung: Unterschiede treten nur am Rand auf."""
    netz, _exakt = pruefzylinder()
    gitter = baue_gitter(netz, 1.0, rand_voxel=1)
    mitte = voxelisiere(netz, gitter, genau=False).im_koerper
    nach_regel = volumenanteil(netz, gitter) >= 0.5
    strittig = mitte != nach_regel
    assert np.any(strittig)
    assert np.all(randelemente(mitte, gitter)[strittig])


def test_randelemente_umfassen_nicht_alles() -> None:
    """Sonst waere die Beschraenkung wirkungslos."""
    netz = quader(8.0, 6.0, 4.0)
    gitter = baue_gitter(netz, 1.0, rand_voxel=1)
    mitte = voxelisiere(netz, gitter, genau=False).im_koerper
    anteil_rand = np.count_nonzero(randelemente(mitte, gitter)) / gitter.nel
    assert anteil_rand < 1.0


def test_volumenanteil_liegt_zwischen_null_und_eins() -> None:
    netz, _exakt = grober_pruefzylinder()
    anteil = volumenanteil(netz, baue_gitter(netz, 1.0, rand_voxel=1), stuetzstellen=2)
    assert anteil.min() >= 0.0
    assert anteil.max() <= 1.0
    assert np.any((anteil > 0.0) & (anteil < 1.0))  # es gibt einen Graubereich


def test_volumenanteil_nur_fuer_eine_auswahl() -> None:
    """Ausserhalb der Auswahl bleibt der Anteil null, innerhalb stimmt er."""
    netz, _exakt = grober_pruefzylinder()
    gitter = baue_gitter(netz, 1.0, rand_voxel=1)
    vollstaendig = volumenanteil(netz, gitter, stuetzstellen=2)
    maske = np.zeros(gitter.nel, dtype=bool)
    maske[::3] = True
    teilweise = volumenanteil(netz, gitter, stuetzstellen=2, nur=maske)
    assert np.allclose(teilweise[maske], vollstaendig[maske])
    assert np.all(teilweise[~maske] == 0.0)


# --------------------------------------------------------------------------- #
# Fehlerhafte Eingaben
# --------------------------------------------------------------------------- #


def test_offenes_netz_wird_abgewiesen() -> None:
    """Bei einem nicht wasserdichten Netz ist "innen" nicht definiert."""
    netz = quader()
    offen = trimesh.Trimesh(vertices=netz.vertices, faces=netz.faces[:-2], process=False)
    with pytest.raises(ValueError, match="wasserdicht"):
        voxelisiere(offen, baue_gitter(netz, 1.0))


def test_leeres_ergebnis_wird_abgewiesen() -> None:
    """Ein Gitter, das das Bauteil verfehlt, ist ein Fehler und kein leeres Ergebnis."""
    netz = quader()
    daneben = Gitter(2, 2, 2, h_mm=1.0, ursprung_mm=(1000.0, 1000.0, 1000.0))
    with pytest.raises(ValueError, match="Kein einziges Voxel"):
        voxelisiere(netz, daneben)


# --------------------------------------------------------------------------- #
# Die Punkt-in-Koerper-Abfrage in Blocken
# --------------------------------------------------------------------------- #


def test_blockweise_abfrage_liefert_dasselbe_wie_eine_einzige():
    """Die Blockgroesse begrenzt den Speicher, nicht das Ergebnis.

    trimesh bildet fuer `contains` intern alle Strahl-Dreieck-Paare auf
    einmal. Beim Testteil des Nutzers in der Lage "hochkant" wollte es dafuer
    11,2 GiB in einem Stueck -- 250.722.310 Paare, weil jeder Strahl 6.776
    von 8.486 Dreiecken kreuzte. Dieselbe Datei in der Lage "flach" lief
    durch; es haengt also daran, wie das Gitter zur Vernetzung liegt, und
    damit an einer Angabe in der Konfiguration.
    """
    netz, _ = pruefzylinder()
    rng = np.random.default_rng(5)
    unten, oben = netz.bounds
    punkte = rng.uniform(unten - 1.0, oben + 1.0, size=(400, 3))

    assert np.array_equal(voxel_modul._im_netz(netz, punkte), netz.contains(punkte))


def test_auch_ein_punkt_je_block_liefert_dasselbe(monkeypatch):
    """Der aeusserste Fall, und er muss durchlaufen.

    Bei einem sehr feinen Netz kann die Schaetzung auf einen Punkt je Block
    fuehren. Das ist langsam, aber es darf nicht falsch sein -- sonst waere
    die Richtigkeit von der Netzfeinheit abhaengig.
    """
    netz = quader()
    rng = np.random.default_rng(7)
    unten, oben = netz.bounds
    punkte = rng.uniform(unten - 1.0, oben + 1.0, size=(60, 3))
    erwartet = netz.contains(punkte)

    monkeypatch.setattr(voxel_modul, "PAARBUDGET_BYTE", 1)
    assert voxel_modul.blockgroesse(netz) == 1
    assert np.array_equal(voxel_modul._im_netz(netz, punkte), erwartet)


def test_die_blockgroesse_faellt_mit_der_dreieckszahl():
    """Sie folgt aus dem Netz, nicht aus einer Faustregel."""
    grob = trimesh.creation.cylinder(radius=3.0, height=4.0, sections=12)
    fein = trimesh.creation.cylinder(radius=3.0, height=4.0, sections=512)
    assert len(fein.faces) > len(grob.faces)
    assert voxel_modul.blockgroesse(fein) < voxel_modul.blockgroesse(grob)
    assert voxel_modul.blockgroesse(fein) >= 1
