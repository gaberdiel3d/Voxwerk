# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Aus einem angeklickten Dreieck eine Zylinderflaeche bestimmen.

Konzept, "Oberflaeche": Kraefte, Lager, **geschuetzte Bereiche** und
Bettflaechen werden im 3D-Fenster durch Anklicken markiert. Die ersten
drei entstehen aus einem Klick als Ebene; ein geschuetzter Bereich um
eine Bohrung ist ein Hohlzylinder und braucht Achse, Mittelpunkt, Radius
und Laenge. Aus einem Punkt sind die nicht zu haben, aus der Flaeche
unter dem Punkt schon.

**Gepruefet wird an gebauten Netzen mit bekannter Antwort.** Ein Zylinder
mit r = 7,5 muss r = 7,5 ergeben -- und zwar auch dann, wenn er grob
facettiert ist oder schraeg im Raum steht. Dass es am echten Teil
funktioniert, misst `spikes/m8_zylinderfit.py` gegen die Radien, die in
`examples/test1_kragarm.yaml` von Hand aus der STEP-Datei abgelesen sind.

**Und was nicht geht, muss sagen warum.** Wer auf die Deckflaeche neben
einem Loch klickt, bekommt keine stille Naeherung, sondern eine Meldung,
die ihn auf die Wandung schickt.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.ui.flaechen import (
    finde_ebene,
    finde_zylinder,
    naechstes_dreieck,
)


def zylindernetz(
    radius: float = 7.5,
    hoehe: float = 25.0,
    facetten: int = 48,
    achse: tuple[float, float, float] = (0.0, 0.0, 1.0),
    mitte: tuple[float, float, float] = (0.0, 0.0, 0.0),
    *,
    innen: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Ein Zylindermantel ohne Deckel, als Dreiecksnetz.

    `innen=True` dreht die Dreiecke um: Dann zeigen die Normalen zur
    Achse hin, und das ist eine Bohrungswand.
    """
    winkel = np.linspace(0.0, 2.0 * np.pi, facetten, endpoint=False)
    kreis = np.column_stack([np.cos(winkel), np.sin(winkel), np.zeros(facetten)]) * radius

    a = np.asarray(achse, dtype=float)
    a /= np.linalg.norm(a)
    hilfs = np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    e1 = np.cross(a, hilfs)
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(a, e1)
    dreh = np.column_stack([e1, e2, a])

    unten = (kreis + np.array([0.0, 0.0, -hoehe / 2.0])) @ dreh.T + np.asarray(mitte)
    oben = (kreis + np.array([0.0, 0.0, hoehe / 2.0])) @ dreh.T + np.asarray(mitte)
    punkte = np.vstack([unten, oben])

    dreiecke = []
    for i in range(facetten):
        j = (i + 1) % facetten
        dreiecke.append([i, j, facetten + i])
        dreiecke.append([j, facetten + j, facetten + i])
    d = np.asarray(dreiecke, dtype=np.int64)
    if innen:
        d = d[:, ::-1]
    return punkte, d


def plattennetz(kante: float = 20.0) -> tuple[np.ndarray, np.ndarray]:
    """Eine ebene Flaeche aus vielen Dreiecken."""
    n = 6
    x, y = np.meshgrid(np.linspace(0, kante, n), np.linspace(0, kante, n))
    punkte = np.column_stack([x.ravel(), y.ravel(), np.zeros(n * n)])
    dreiecke = []
    for i in range(n - 1):
        for j in range(n - 1):
            a = i * n + j
            dreiecke.append([a, a + 1, a + n])
            dreiecke.append([a + 1, a + n + 1, a + n])
    return punkte, np.asarray(dreiecke, dtype=np.int64)


def kugelnetz(radius: float = 10.0, n: int = 16) -> tuple[np.ndarray, np.ndarray]:
    """Eine Kugel -- gekruemmt, aber ohne Achse."""
    theta = np.linspace(0.1, np.pi - 0.1, n)
    phi = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    t, p = np.meshgrid(theta, phi, indexing="ij")
    punkte = radius * np.column_stack(
        [(np.sin(t) * np.cos(p)).ravel(), (np.sin(t) * np.sin(p)).ravel(), np.cos(t).ravel()]
    )
    dreiecke = []
    for i in range(n - 1):
        for j in range(n):
            k = (j + 1) % n
            a, b = i * n + j, i * n + k
            c, d = (i + 1) * n + j, (i + 1) * n + k
            dreiecke.append([a, b, c])
            dreiecke.append([b, d, c])
    return punkte, np.asarray(dreiecke, dtype=np.int64)


class TestEineBohrungswand:
    def test_radius_und_achse_stimmen(self):
        punkte, dreiecke = zylindernetz(radius=7.5, hoehe=25.0, innen=True)
        fund = finde_zylinder(punkte, dreiecke, zelle=0)
        assert fund.radius_mm == pytest.approx(7.5, rel=1e-3)
        assert abs(float(fund.achse @ np.array([0.0, 0.0, 1.0]))) == pytest.approx(1.0, abs=1e-6)
        assert fund.laenge_mm == pytest.approx(25.0, rel=1e-6)

    def test_der_mittelpunkt_stimmt(self):
        punkte, dreiecke = zylindernetz(radius=2.5, mitte=(10.0, 12.5, 15.0), innen=True)
        fund = finde_zylinder(punkte, dreiecke, zelle=0)
        assert fund.mittelpunkt_mm == pytest.approx(np.array([10.0, 12.5, 15.0]), abs=1e-6)

    def test_sie_wird_als_loch_erkannt(self):
        punkte, dreiecke = zylindernetz(innen=True)
        assert finde_zylinder(punkte, dreiecke, zelle=0).loch is True

    def test_ein_zapfen_nicht(self):
        """Material innen statt aussen -- dieselbe Flaeche, andere Bedeutung."""
        punkte, dreiecke = zylindernetz(innen=False)
        assert finde_zylinder(punkte, dreiecke, zelle=0).loch is False

    def test_eine_schraege_achse_geht_auch(self):
        """Nichts am Verfahren haengt an den Koordinatenachsen."""
        punkte, dreiecke = zylindernetz(radius=4.0, achse=(1.0, 2.0, 3.0), innen=True)
        fund = finde_zylinder(punkte, dreiecke, zelle=0)
        soll = np.array([1.0, 2.0, 3.0])
        soll = soll / np.linalg.norm(soll)
        assert abs(float(fund.achse @ soll)) == pytest.approx(1.0, abs=1e-6)
        assert fund.radius_mm == pytest.approx(4.0, rel=1e-3)

    def test_das_ergebnis_haengt_nicht_am_getroffenen_dreieck(self):
        """Wer an einer anderen Stelle derselben Wand klickt, bekommt
        dasselbe Loch -- sonst waere die Markierung ein Gluecksspiel."""
        punkte, dreiecke = zylindernetz(radius=7.5, innen=True)
        zuerst = finde_zylinder(punkte, dreiecke, zelle=0)
        spaeter = finde_zylinder(punkte, dreiecke, zelle=len(dreiecke) // 2)
        assert spaeter.radius_mm == pytest.approx(zuerst.radius_mm, rel=1e-9)
        assert spaeter.mittelpunkt_mm == pytest.approx(zuerst.mittelpunkt_mm, abs=1e-9)


class TestGrobeFacettierung:
    """Ein Netz, das die Rundung nur andeutet, darf keinen falschen Radius
    liefern -- entweder stimmt er, oder es gibt eine Meldung."""

    @pytest.mark.parametrize("facetten", [16, 24, 48, 96])
    def test_der_radius_bleibt_im_rahmen(self, facetten: int):
        punkte, dreiecke = zylindernetz(radius=7.5, facetten=facetten, innen=True)
        fund = finde_zylinder(punkte, dreiecke, zelle=0)
        assert fund.radius_mm == pytest.approx(7.5, rel=0.01)

    def test_ein_achteck_faellt_heraus_statt_zu_raten(self):
        """Acht Facetten springen um 45 Grad, mehr als der Knickwinkel
        zulaesst. Das Wachstum bleibt stehen, und aus zwei Dreiecken
        einen Radius zu bestimmen waere geraten."""
        punkte, dreiecke = zylindernetz(radius=7.5, facetten=8, innen=True)
        with pytest.raises(ValueError, match="Dreiecke|grob"):
            finde_zylinder(punkte, dreiecke, zelle=0)


class TestWasKeinZylinderIst:
    def test_eine_ebene_flaeche_wird_abgelehnt(self):
        punkte, dreiecke = plattennetz()
        with pytest.raises(ValueError, match="eben"):
            finde_zylinder(punkte, dreiecke, zelle=0)

    def test_und_die_meldung_schickt_zur_wandung(self):
        punkte, dreiecke = plattennetz()
        with pytest.raises(ValueError, match="Wandung"):
            finde_zylinder(punkte, dreiecke, zelle=0)

    def test_eine_kugel_wird_abgelehnt(self):
        punkte, dreiecke = kugelnetz()
        with pytest.raises(ValueError, match="Zylinder|Achse"):
            finde_zylinder(punkte, dreiecke, zelle=len(dreiecke) // 2)

    def test_ein_dreieck_ausserhalb_des_netzes_wird_gemeldet(self):
        punkte, dreiecke = zylindernetz(innen=True)
        with pytest.raises(ValueError, match="gibt es in diesem Netz nicht"):
            finde_zylinder(punkte, dreiecke, zelle=len(dreiecke) + 5)


class TestDasGetroffeneDreieck:
    """Welches Dreieck liegt unter dem Klick?

    **Der erste Entwurf verglich die Dreiecksmitten.** Am Probezylinder
    lag die naechste Mitte 3,3 mm neben dem getroffenen Punkt: Die
    Manteldreiecke sind so lang wie der Zylinder hoch ist. Bei einem
    Loch neben einer Kante kann die naechste Mitte zu einer ganz
    anderen Flaeche gehoeren -- und markiert wuerde dann das Falsche.
    """

    def test_ein_punkt_auf_dem_mantel_findet_ein_manteldreieck(self):
        punkte, dreiecke = zylindernetz(radius=5.0, hoehe=20.0, innen=True)
        zelle = naechstes_dreieck(punkte, dreiecke, np.array([5.0, 0.0, 0.0]))
        ecken = punkte[dreiecke[zelle]]
        assert np.allclose(np.linalg.norm(ecken[:, :2], axis=1), 5.0)

    def test_die_dreiecksmitte_haette_hier_danebengelegen(self):
        """Der Befund als Test: Das richtige Dreieck hat seine Mitte
        weiter weg als der Treffer -- wer die Mitte vergleicht, waehlt
        anders."""
        punkte, dreiecke = zylindernetz(radius=5.0, hoehe=20.0, innen=True)
        ort = np.array([5.0, 0.0, 0.0])
        zelle = naechstes_dreieck(punkte, dreiecke, ort)
        mitte = punkte[dreiecke[zelle]].mean(axis=0)
        assert float(np.linalg.norm(mitte - ort)) > 1.0

    def test_zwei_flaechen_nebeneinander_werden_unterschieden(self):
        """Eine Ebene bei z = 0 und eine bei z = 10. Ein Punkt knapp
        ueber der unteren gehoert zur unteren."""
        unten_p, unten_d = plattennetz()
        oben_p, oben_d = plattennetz()
        oben_p = oben_p + np.array([0.0, 0.0, 10.0])
        punkte = np.vstack([unten_p, oben_p])
        dreiecke = np.vstack([unten_d, oben_d + len(unten_p)])

        zelle = naechstes_dreieck(punkte, dreiecke, np.array([10.0, 10.0, 0.5]))
        assert np.allclose(punkte[dreiecke[zelle]][:, 2], 0.0)

        zelle = naechstes_dreieck(punkte, dreiecke, np.array([10.0, 10.0, 9.5]))
        assert np.allclose(punkte[dreiecke[zelle]][:, 2], 10.0)

    def test_ein_punkt_neben_dem_netz_findet_den_rand(self):
        """Getroffen wird nicht immer mittig; der Abstand zur Kante
        entscheidet dann."""
        punkte, dreiecke = plattennetz(kante=20.0)
        zelle = naechstes_dreieck(punkte, dreiecke, np.array([25.0, 10.0, 0.0]))
        ecken = punkte[dreiecke[zelle]]
        assert float(np.max(ecken[:, 0])) == pytest.approx(20.0)


def rechtecknetz(
    laenge: float = 20.0,
    breite: float = 8.0,
    n: int = 6,
    *,
    drehung_grad: float = 0.0,
    hoehe: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Ein ebenes Rechteck in der xy-Ebene, wahlweise um z gedreht."""
    x, y = np.meshgrid(np.linspace(0.0, laenge, n), np.linspace(0.0, breite, n))
    punkte = np.column_stack([x.ravel(), y.ravel(), np.full(n * n, hoehe)])
    w = np.radians(drehung_grad)
    dreh = np.array([[np.cos(w), -np.sin(w), 0.0], [np.sin(w), np.cos(w), 0.0], [0.0, 0.0, 1.0]])
    punkte = punkte @ dreh.T
    dreiecke = []
    for i in range(n - 1):
        for j in range(n - 1):
            a = i * n + j
            dreiecke.append([a, a + 1, a + n])
            dreiecke.append([a + 1, a + n + 1, a + n])
    return punkte, np.asarray(dreiecke, dtype=np.int64)


class TestDieEbeneFlaecheUnterDemKlick:
    """Fuer den Offset um ein Lager oder eine Kraft.

    Der Nutzer markiert eine Flaeche und gibt einen Offset an; daraus
    wird eine geschuetzte Zone, "wie eine symmetrische Extrusion im CAD".
    Dafuer braucht es die **Ausdehnung der Flaeche** -- aus einem Punkt
    und einer Normalen folgt keine Kiste.
    """

    def test_die_normale_stimmt(self):
        punkte, dreiecke = rechtecknetz()
        fund = finde_ebene(punkte, dreiecke, zelle=0)
        assert abs(float(fund.normale @ np.array([0.0, 0.0, 1.0]))) == pytest.approx(1.0)

    def test_die_ausdehnung_stimmt(self):
        """20 x 8 mm: Die halben Kanten sind 10 und 4."""
        punkte, dreiecke = rechtecknetz(laenge=20.0, breite=8.0)
        fund = finde_ebene(punkte, dreiecke, zelle=0)
        assert sorted(np.round(fund.halbe_kanten_mm, 6)) == pytest.approx([4.0, 10.0])

    def test_der_mittelpunkt_stimmt(self):
        punkte, dreiecke = rechtecknetz(laenge=20.0, breite=8.0)
        fund = finde_ebene(punkte, dreiecke, zelle=0)
        assert fund.mittelpunkt_mm == pytest.approx(np.array([10.0, 4.0, 0.0]))

    def test_eine_gedrehte_flaeche_wird_nicht_groesser(self):
        """**Der Grund fuer die gedrehten Achsen.** Eine um 30 Grad
        gedrehte Flaeche in eine achsparallele Kiste zu fassen, machte
        sie rechnerisch groesser -- und die geschuetzte Zone damit
        groesser als das, was der Nutzer angeklickt hat.
        """
        punkte, dreiecke = rechtecknetz(laenge=20.0, breite=8.0, drehung_grad=30.0)
        fund = finde_ebene(punkte, dreiecke, zelle=0)
        assert sorted(np.round(fund.halbe_kanten_mm, 6)) == pytest.approx([4.0, 10.0])

        achsparallel = punkte.max(axis=0) - punkte.min(axis=0)
        assert achsparallel[0] > 20.5, "Die Probe taugt nur, wenn die Kiste wirklich waechst."

    def test_die_achsen_stehen_senkrecht_aufeinander(self):
        """Sie gehen so in den Quader -- der prueft es und wuerde sonst
        beim Lesen der Datei abbrechen."""
        punkte, dreiecke = rechtecknetz(drehung_grad=17.0)
        fund = finde_ebene(punkte, dreiecke, zelle=0)
        achsen = np.vstack([fund.achse1, fund.achse2, fund.normale])
        assert achsen @ achsen.T == pytest.approx(np.eye(3), abs=1e-9)

    def test_eine_zylinderflaeche_wird_abgelehnt(self):
        """Dort gehoert ein Hohlzylinder hin, keine Kiste."""
        punkte, dreiecke = zylindernetz(innen=True)
        with pytest.raises(ValueError, match="nicht eben|gekrümmt"):
            finde_ebene(punkte, dreiecke, zelle=0)

    def test_das_ergebnis_haengt_nicht_am_getroffenen_dreieck(self):
        punkte, dreiecke = rechtecknetz()
        zuerst = finde_ebene(punkte, dreiecke, zelle=0)
        spaeter = finde_ebene(punkte, dreiecke, zelle=len(dreiecke) // 2)
        assert spaeter.mittelpunkt_mm == pytest.approx(zuerst.mittelpunkt_mm)
        assert sorted(spaeter.halbe_kanten_mm) == pytest.approx(sorted(zuerst.halbe_kanten_mm))

    def test_nur_die_angeklickte_flaeche_zaehlt(self):
        """Zwei Rechtecke uebereinander: Der Klick auf das untere darf
        das obere nicht mitnehmen -- sonst waere die Zone doppelt so
        hoch wie gemeint."""
        unten_p, unten_d = rechtecknetz(hoehe=0.0)
        oben_p, oben_d = rechtecknetz(hoehe=10.0)
        punkte = np.vstack([unten_p, oben_p])
        dreiecke = np.vstack([unten_d, oben_d + len(unten_p)])

        fund = finde_ebene(punkte, dreiecke, zelle=0)
        assert fund.mittelpunkt_mm[2] == pytest.approx(0.0)


def quadratnetz_unregelmaessig(kante: float = 20.0, drehung_grad: float = 0.0, keim: int = 3):
    """Ein Quadrat mit unregelmäßig verteilten Innenpunkten (Delaunay), wahlweise um z gedreht.

    Bei einem Quadrat sagt das zweite Moment nichts über die Richtung; welche Achsen es liefert,
    hängt an der Verteilung der Punkte. So entstand der schräge Quader aus der Discord-Meldung
    vom 13.12.2026 (Bodenfläche 77 x 77 mm).
    """
    from scipy.spatial import Delaunay

    rng = np.random.default_rng(keim)
    ecken = np.array([[0.0, 0.0], [kante, 0.0], [kante, kante], [0.0, kante]])
    innen = rng.uniform(0.1 * kante, 0.9 * kante, size=(40, 2))
    eben = np.vstack([ecken, innen])
    dreiecke = Delaunay(eben).simplices.astype(np.int64)
    w = np.radians(drehung_grad)
    dreh = np.array([[np.cos(w), -np.sin(w)], [np.sin(w), np.cos(w)]])
    eben = eben @ dreh.T
    return np.column_stack([eben, np.zeros(len(eben))]), dreiecke


class TestAusrichtungDerKiste:
    """Die Kiste folgt dem kleinsten umschließenden Rechteck; bei Gleichstand den Bezugsachsen."""

    @pytest.mark.parametrize("keim", [1, 2, 3, 4, 5])
    def test_ein_quadrat_liegt_achsparallel(self, keim: int):
        punkte, dreiecke = quadratnetz_unregelmaessig(keim=keim)
        fund = finde_ebene(punkte, dreiecke, zelle=0)
        assert max(abs(fund.achse1[0]), abs(fund.achse1[1])) == pytest.approx(1.0, abs=1e-9)
        assert fund.halbe_kanten_mm == pytest.approx([10.0, 10.0])
        assert fund.mittelpunkt_mm == pytest.approx([10.0, 10.0, 0.0])

    def test_ein_gedrehtes_quadrat_bleibt_so_klein_wie_es_ist(self):
        """Achsparallel wäre es 27,3 mm breit; die Kiste folgt seinen Kanten."""
        punkte, dreiecke = quadratnetz_unregelmaessig(drehung_grad=30.0)
        fund = finde_ebene(punkte, dreiecke, zelle=0)
        assert fund.halbe_kanten_mm == pytest.approx([10.0, 10.0])
        winkel = np.degrees(np.arctan2(fund.achse1[1], fund.achse1[0])) % 90.0
        assert winkel == pytest.approx(30.0, abs=1e-6)

    def test_die_bezugsachsen_entscheiden_den_gleichstand(self):
        """Im Fenster sind es die CAD-Achsen, ins Druckkoordinatensystem gedreht."""
        punkte, dreiecke = quadratnetz_unregelmaessig(drehung_grad=30.0)
        w = np.radians(30.0)
        bezug = np.array([[np.cos(w), np.sin(w), 0.0], [-np.sin(w), np.cos(w), 0.0], [0, 0, 1.0]])
        fund = finde_ebene(punkte, dreiecke, zelle=0, bezugsachsen=bezug)
        assert abs(float(fund.achse1 @ bezug[0])) == pytest.approx(1.0, abs=1e-9) or abs(
            float(fund.achse1 @ bezug[1])
        ) == pytest.approx(1.0, abs=1e-9)
