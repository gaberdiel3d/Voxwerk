# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zu den Auswahlobjekten und zur Lasteinleitung.

Pflichttests nach Konzept, M1: "Auswahlobjekte treffen die erwarteten Knoten;
Knotenkraefte aus Kraft und Moment haben dieselbe Resultierende und dasselbe
Moment."

Dazu die Regeln, die das Konzept ausdruecklich nennt:
- Flaechenauswahlen nehmen nur Knoten **materieller** Elemente.
- Zylinder haben eine Laenge, damit keine anderen Bohrungen auf derselben
  Achse mitgenommen werden.
- Jede Auswahl muss etwas treffen, sonst Abbruch mit dem Namen der Auswahl.
"""

from __future__ import annotations

import numpy as np
import pytest
from hilfen_pymoto import pymoto_oder_ueberspringen

from voxwerk.core import Gitter
from voxwerk.fem.lasten import (
    bolzenpressung,
    gleichmaessige_kraft,
    in_kraftvektor,
    knotenkraefte,
    moment_als_kraeftepaar,
    pruefe_resultierende,
)
from voxwerk.geometry_in.auswahl import (
    Ebene,
    Hohlzylinder,
    Quader,
    Zylinder,
)


@pytest.fixture
def gitter() -> Gitter:
    """20 x 20 x 10 mm bei 1 mm Voxelkante."""
    return Gitter(20, 20, 10, h_mm=1.0)


def alles_materiell(gitter: Gitter) -> np.ndarray:
    return np.ones(gitter.nel, dtype=bool)


# --------------------------------------------------------------------------- #
# Gitter: Knoten je Element
# --------------------------------------------------------------------------- #


def test_elementknoten_stimmen_mit_pymoto() -> None:
    pym = pymoto_oder_ueberspringen()
    g = Gitter(3, 2, 2, h_mm=1.0)
    d = pym.VoxelDomain(3, 2, 2)
    assert np.array_equal(g.elementknoten(), d.conn)


def test_materielle_knoten() -> None:
    """Knoten, die nur an leeren Elementen haengen, zaehlen nicht."""
    g = Gitter(2, 1, 1, h_mm=1.0)  # zwei Elemente nebeneinander
    nur_links = np.array([True, False])
    knoten = g.materielle_knoten(nur_links)
    koordinaten = g.knotenkoordinaten()
    # Das linke Element reicht von x = 0 bis 1; Knoten bei x = 2 gehoeren nicht dazu.
    assert np.all(knoten[koordinaten[:, 0] <= 1.0])
    assert not np.any(knoten[koordinaten[:, 0] > 1.0])


# --------------------------------------------------------------------------- #
# Zylinder
# --------------------------------------------------------------------------- #


def test_zylinder_trifft_die_bohrungswandung(gitter: Gitter) -> None:
    auswahl = Zylinder(
        name="loch", mittelpunkt_mm=[10, 10, 5], achse=[0, 0, 1], radius_mm=3.0, laenge_mm=10.0
    )
    knoten = auswahl.knoten(gitter, alles_materiell(gitter))
    koordinaten = gitter.knotenkoordinaten()[knoten]

    radius = np.linalg.norm(koordinaten[:, :2] - [10.0, 10.0], axis=1)
    assert np.all(np.abs(radius - 3.0) <= gitter.h_mm + 1e-9)
    # Es muss ringsum getroffen werden, nicht nur auf einer Seite.
    winkel = np.arctan2(koordinaten[:, 1] - 10.0, koordinaten[:, 0] - 10.0)
    assert winkel.min() < -2.0
    assert winkel.max() > 2.0


def test_zylinderlaenge_begrenzt_die_auswahl(gitter: Gitter) -> None:
    """Konzept: "Zylinder haben eine Laenge, damit keine anderen Bohrungen auf
    derselben Achse mitgenommen werden".
    """
    kurz = Zylinder(
        name="kurz", mittelpunkt_mm=[10, 10, 2], achse=[0, 0, 1], radius_mm=3.0, laenge_mm=4.0
    )
    koordinaten = gitter.knotenkoordinaten()[kurz.knoten(gitter, alles_materiell(gitter))]
    assert koordinaten[:, 2].min() >= 0.0 - 1e-9
    assert koordinaten[:, 2].max() <= 4.0 + 1e-9

    lang = Zylinder(
        name="lang", mittelpunkt_mm=[10, 10, 5], achse=[0, 0, 1], radius_mm=3.0, laenge_mm=10.0
    )
    assert (
        lang.knoten(gitter, alles_materiell(gitter)).size
        > kurz.knoten(gitter, alles_materiell(gitter)).size
    )


def test_zylinder_nimmt_nur_knoten_materieller_elemente(gitter: Gitter) -> None:
    """Konzept: Flaechenauswahlen nehmen "die Knoten materieller Elemente"."""
    auswahl = Zylinder(
        name="loch", mittelpunkt_mm=[10, 10, 5], achse=[0, 0, 1], radius_mm=3.0, laenge_mm=10.0
    )
    # Nur die untere Haelfte ist materiell.
    _i, _j, k = gitter.elementindizes()
    materiell = k < 5
    knoten = auswahl.knoten(gitter, materiell)
    assert gitter.knotenkoordinaten()[knoten][:, 2].max() <= 5.0 + 1e-9


def test_zylinder_im_leeren_wird_gemeldet(gitter: Gitter) -> None:
    auswahl = Zylinder(
        name="loch", mittelpunkt_mm=[10, 10, 5], achse=[0, 0, 1], radius_mm=3.0, laenge_mm=10.0
    )
    with pytest.raises(ValueError, match="im Leeren"):
        auswahl.knoten(gitter, np.zeros(gitter.nel, dtype=bool))


def test_zylinder_ausserhalb_des_gitters_wird_gemeldet(gitter: Gitter) -> None:
    """Konzept: "sonst Abbruch mit dem Namen der Auswahl"."""
    auswahl = Zylinder(
        name="danebenliegend",
        mittelpunkt_mm=[500, 500, 5],
        achse=[0, 0, 1],
        radius_mm=3.0,
        laenge_mm=10.0,
    )
    with pytest.raises(ValueError, match="danebenliegend"):
        auswahl.knoten(gitter, alles_materiell(gitter))


def test_zylinder_liefert_drei_freiheitsgrade_je_knoten(gitter: Gitter) -> None:
    """Konzept: "Lager: Alle drei Freiheitsgrade der Knoten der Auswahl sind gesperrt"."""
    auswahl = Zylinder(
        name="lager", mittelpunkt_mm=[10, 10, 5], achse=[0, 0, 1], radius_mm=3.0, laenge_mm=10.0
    )
    knoten = auswahl.knoten(gitter, alles_materiell(gitter))
    dofs = auswahl.freiheitsgrade(gitter, alles_materiell(gitter))
    assert dofs.size == 3 * knoten.size
    assert np.array_equal(np.sort(dofs), np.sort(gitter.freiheitsgrade(knoten)))


@pytest.mark.parametrize(
    ("kwargs", "stichwort"),
    [
        ({"radius_mm": 0.0}, "radius_mm"),
        ({"laenge_mm": -1.0}, "laenge_mm"),
        ({"achse": [0, 0, 0]}, "Nullvektor"),
        ({"mittelpunkt_mm": [0, 0]}, "mittelpunkt_mm"),
    ],
)
def test_unsinniger_zylinder_wird_abgewiesen(kwargs: dict, stichwort: str) -> None:
    werte = {
        "name": "x",
        "mittelpunkt_mm": [0, 0, 0],
        "achse": [0, 0, 1],
        "radius_mm": 2.0,
        "laenge_mm": 5.0,
    }
    werte.update(kwargs)
    with pytest.raises(ValueError, match=stichwort):
        Zylinder(**werte)


# --------------------------------------------------------------------------- #
# Ebene, Quader, Hohlzylinder
# --------------------------------------------------------------------------- #


def test_ebene_trifft_eine_flaeche(gitter: Gitter) -> None:
    auswahl = Ebene(name="boden", punkt_mm=[0, 0, 0], normale=[0, 0, 1])
    koordinaten = gitter.knotenkoordinaten()[auswahl.knoten(gitter, alles_materiell(gitter))]
    assert np.all(koordinaten[:, 2] <= gitter.h_mm + 1e-9)
    # Die unterste und die zweite Knotenlage liegen beide innerhalb einer Voxelkante.
    assert set(np.unique(np.round(koordinaten[:, 2], 9))) == {0.0, 1.0}


def test_quader_trifft_elemente(gitter: Gitter) -> None:
    auswahl = Quader.aus_ecken("block", unten_mm=[0, 0, 0], oben_mm=[5, 5, 5])
    maske = auswahl.elemente(gitter)
    mitten = gitter.elementmittelpunkte()[maske]
    assert np.all(mitten <= 5.0)
    assert int(np.count_nonzero(maske)) == 5 * 5 * 5


def test_quader_ohne_ausdehnung_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="keine positive Ausdehnung"):
        Quader.aus_ecken("platt", unten_mm=[0, 0, 0], oben_mm=[5, 0, 5])


def test_hohlzylinder_trifft_die_wandung(gitter: Gitter) -> None:
    auswahl = Hohlzylinder(
        name="wandung",
        mittelpunkt_mm=[10, 10, 5],
        achse=[0, 0, 1],
        innen_radius_mm=3.0,
        aussen_radius_mm=5.0,
        laenge_mm=10.0,
    )
    mitten = gitter.elementmittelpunkte()[auswahl.elemente(gitter)]
    radius = np.linalg.norm(mitten[:, :2] - [10.0, 10.0], axis=1)
    assert radius.min() >= 3.0 - 1e-9
    assert radius.max() <= 5.0 + 1e-9


def test_hohlzylinder_mit_falschen_radien_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="Außenradius"):
        Hohlzylinder(
            name="x",
            mittelpunkt_mm=[0, 0, 0],
            achse=[0, 0, 1],
            innen_radius_mm=5.0,
            aussen_radius_mm=3.0,
            laenge_mm=5.0,
        )


def test_quader_ausserhalb_des_gitters_wird_gemeldet(gitter: Gitter) -> None:
    auswahl = Quader.aus_ecken("weit weg", unten_mm=[100, 100, 100], oben_mm=[105, 105, 105])
    with pytest.raises(ValueError, match="weit weg"):
        auswahl.elemente(gitter)


# --------------------------------------------------------------------------- #
# Lasteinleitung
# --------------------------------------------------------------------------- #


def ring(n: int = 16, radius: float = 3.0, hoehe: float = 0.0) -> np.ndarray:
    """Ein symmetrischer Kranz von Knoten, wie an einer Bohrungswandung."""
    winkel = np.linspace(0.0, 2.0 * np.pi, n, endpoint=False)
    return np.stack([radius * np.cos(winkel), radius * np.sin(winkel), np.full(n, hoehe)], axis=1)


def test_gleichmaessige_kraft_hat_die_richtige_resultierende() -> None:
    knoten = ring()
    kraft = np.array([0.0, -120.0, 30.0])
    f = gleichmaessige_kraft(knoten, kraft)
    assert f.shape == knoten.shape
    assert np.allclose(f.sum(axis=0), kraft)
    # Gleichmaessig heisst: jeder Knoten traegt gleich viel.
    assert np.allclose(f, f[0])


def test_moment_erzeugt_keine_resultierende_kraft() -> None:
    """Ein reines Moment darf keine Nettokraft erzeugen."""
    knoten = ring()
    f = moment_als_kraeftepaar(knoten, [0.0, 0.0, 250.0])
    assert np.allclose(f.sum(axis=0), 0.0, atol=1e-10)


def test_moment_hat_den_richtigen_betrag() -> None:
    knoten = ring()
    moment = np.array([0.0, 0.0, 250.0])
    f = moment_als_kraeftepaar(knoten, moment)
    relativ = knoten - knoten.mean(axis=0)
    assert np.allclose(np.cross(relativ, f).sum(axis=0), moment, atol=1e-9)


def test_kraft_und_moment_zusammen() -> None:
    """Konzept, Pflichttest: dieselbe Resultierende und dasselbe Moment."""
    knoten = ring(n=24, radius=2.6, hoehe=5.0)
    kraft = np.array([0.0, 0.0, -120.0])
    moment = np.array([0.0, 40.0, 0.0])
    f = knotenkraefte(knoten, kraft, moment)
    pruefe_resultierende(knoten, f, kraft, moment)  # wirft nicht
    assert np.allclose(f.sum(axis=0), kraft, atol=1e-9)


def test_ebene_knotenmenge_ist_immer_exakt() -> None:
    """Haelt fest, dass die Einschraenkung des Konzepts enger ist als noetig.

    Das Konzept nennt die Momentenformel "gueltig fuer symmetrische
    Knotenmengen". Nachgemessen gilt mehr: Liegen alle Knoten in einer Ebene,
    ist das Moment **exakt**, auch wenn die Menge unsymmetrisch ist. Der Grund
    ist der Term, der die Formel sonst verfaelscht -- er enthaelt den Abstand
    entlang der Momentenachse, und der ist in einer Ebene fuer alle Knoten
    gleich und faellt mit dem Schwerpunkt heraus.

    Geprueft wird hier ein halber Kranz, also eine klar unsymmetrische Menge.
    """
    voll = ring(n=16)
    halb = voll[voll[:, 1] >= 0.0]
    assert halb.shape[0] < voll.shape[0]
    for moment in ([0.0, 0.0, 100.0], [100.0, 0.0, 0.0]):
        f = moment_als_kraeftepaar(halb, moment)
        relativ = halb - halb.mean(axis=0)
        assert np.allclose(np.cross(relativ, f).sum(axis=0), moment, atol=1e-9)


def test_raeumlich_unsymmetrische_knotenmenge_ist_jetzt_exakt() -> None:
    """Hier lag die frühere Formel 3,7 Prozent daneben; die Probe fing es ab.

    Eine Zylinderwand, die auf einer Seite länger ist als auf der anderen: Die Knoten liegen nicht
    in einer Ebene und sind entlang der Momentenachse unsymmetrisch verteilt. Seit der Verteilung
    über den Trägheitstensor (`kraeftepaar_feld`, 11.11.2026) ist das Moment für jede Knotenmenge
    exakt; die Probe bleibt als Absicherung.
    """
    einseitig = np.vstack([ring(n=16, hoehe=0.0), ring(n=16, hoehe=2.0)[:8]])
    f = knotenkraefte(einseitig, moment_Nmm=[100.0, 0.0, 0.0])
    relativ = einseitig - einseitig.mean(axis=0)
    assert np.allclose(np.cross(relativ, f).sum(axis=0), [100.0, 0.0, 0.0], atol=1e-9)
    assert np.allclose(f.sum(axis=0), 0.0, atol=1e-9)


def test_moment_auf_der_achse_wird_abgewiesen() -> None:
    """Knoten entlang der Momentenachse haben keinen Hebelarm."""
    auf_achse = np.stack([np.zeros(5), np.zeros(5), np.linspace(0, 4, 5)], axis=1)
    with pytest.raises(ValueError, match="Momentenachse"):
        moment_als_kraeftepaar(auf_achse, [0.0, 0.0, 10.0])


def test_bolzenpressung_belastet_nur_eine_haelfte() -> None:
    """Ein Bolzen drueckt nur gegen die Haelfte der Wandung in Kraftrichtung."""
    knoten = ring(n=32, radius=3.0)
    kraft = np.array([0.0, -100.0, 0.0])
    f = bolzenpressung(knoten, kraft, achse=[0, 0, 1])

    assert np.allclose(f.sum(axis=0), kraft, atol=1e-9)
    betraege = np.linalg.norm(f, axis=1)
    untere_haelfte = knoten[:, 1] < -1e-9
    obere_haelfte = knoten[:, 1] > 1e-9
    assert np.all(betraege[obere_haelfte] == 0.0)
    assert np.all(betraege[untere_haelfte] > 0.0)
    # Am staerksten genau gegenueber, also beim kleinsten y.
    assert int(np.argmax(betraege)) == int(np.argmin(knoten[:, 1]))


def test_bolzenpressung_entlang_der_achse_wird_abgewiesen() -> None:
    knoten = ring(n=16)
    with pytest.raises(ValueError, match="entlang der Bohrungsachse"):
        bolzenpressung(knoten, [0.0, 0.0, -100.0], achse=[0, 0, 1])


def test_last_ohne_betrag_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="Weder Kraft noch Moment"):
        knotenkraefte(ring())


def test_unbekannte_verteilung_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="Unbekannte Verteilung"):
        knotenkraefte(ring(), kraft_N=[1.0, 0.0, 0.0], verteilung="zauberei")


def test_bolzenpressung_ohne_achse_wird_abgewiesen() -> None:
    with pytest.raises(ValueError, match="Bohrungsachse"):
        knotenkraefte(ring(), kraft_N=[0.0, -1.0, 0.0], verteilung="bolzenpressung")


# --------------------------------------------------------------------------- #
# Eintragen in den globalen Kraftvektor
# --------------------------------------------------------------------------- #


def test_kraftvektor_wird_richtig_belegt(gitter: Gitter) -> None:
    knoten = np.array([0, 5, 9])
    kraefte = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0], [7.0, 8.0, 9.0]])
    vektor = in_kraftvektor(gitter.ndof, knoten, kraefte)
    assert vektor.shape == (gitter.ndof,)
    for nummer, kraft in zip(knoten, kraefte, strict=True):
        assert np.allclose(vektor[nummer * 3 : nummer * 3 + 3], kraft)
    assert vektor.sum() == pytest.approx(kraefte.sum())


def test_mehrere_auswahlen_addieren_sich(gitter: Gitter) -> None:
    """Dieselbe Bohrung kann in mehreren Eintraegen belastet werden."""
    erste = in_kraftvektor(gitter.ndof, np.array([3]), np.array([[1.0, 0.0, 0.0]]))
    beide = in_kraftvektor(gitter.ndof, np.array([3]), np.array([[0.0, 2.0, 0.0]]), erste)
    assert np.allclose(beide[9:12], [1.0, 2.0, 0.0])


def test_knoten_ausserhalb_des_gitters_wird_abgewiesen(gitter: Gitter) -> None:
    with pytest.raises(ValueError, match="außerhalb des Gitters"):
        in_kraftvektor(gitter.ndof, np.array([999999]), np.array([[1.0, 0.0, 0.0]]))


# --------------------------------------------------------------------------- #
# Zusammenspiel: Auswahl, Last, Gleichgewicht
# --------------------------------------------------------------------------- #


def test_auswahl_und_last_ergeben_einen_gueltigen_lastfall(gitter: Gitter) -> None:
    """Von der Bohrung bis zum Kraftvektor, mit der Probe am Ende."""
    auswahl = Zylinder(
        name="last", mittelpunkt_mm=[10, 10, 5], achse=[0, 0, 1], radius_mm=3.0, laenge_mm=10.0
    )
    knoten = auswahl.knoten(gitter, alles_materiell(gitter))
    koordinaten = gitter.knotenkoordinaten()[knoten]
    kraft = np.array([0.0, -120.0, 0.0])

    f_knoten = knotenkraefte(koordinaten, kraft, verteilung="bolzenpressung", achse=[0, 0, 1])
    vektor = in_kraftvektor(gitter.ndof, knoten, f_knoten)

    # Die Resultierende im globalen Vektor muss die Vorgabe sein.
    assert np.allclose(vektor.reshape(-1, 3).sum(axis=0), kraft, atol=1e-9)
    # Und es darf nur dort Kraft stehen, wo auch Knoten ausgewaehlt wurden.
    belegt = np.flatnonzero(np.abs(vektor.reshape(-1, 3)).sum(axis=1) > 0)
    assert set(belegt).issubset(set(knoten.tolist()))


def test_markerdatei_wird_relativ_gelesen_und_gedreht(tmp_path) -> None:
    trimesh = pytest.importorskip("trimesh")
    from voxwerk.config.lesen import AuswahlAngabe

    punkte = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    netz = trimesh.Trimesh(vertices=punkte, faces=np.array([[0, 1, 2]]), process=False)
    netz.export(str(tmp_path / "flaeche.stl"))
    angabe = AuswahlAngabe(art="markerdatei", werte={"datei": "flaeche.stl"}, basis=tmp_path)
    drehung = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])

    auswahl = angabe.erzeuge("markiert", drehung, np.array([0.0, 0.0, 2.0]))

    assert np.isfinite(auswahl.abstand(np.array([[0.0, 1.0, 2.0]]))[0])
    assert np.asarray(auswahl.netz.vertices)[2, 0] == pytest.approx(-1.0)
    assert np.asarray(auswahl.netz.vertices)[2, 2] == pytest.approx(2.0)


class TestDuenneZoneMeldung:
    """Discord, 13.12.2026: Ein Quader 77 x 77 x 6 mm mittig auf der Bodenfläche reicht 3 mm ins
    Bauteil; bei 8 mm Voxelkante liegt kein Elementmittelpunkt in ihm. Die Meldung sagt warum."""

    def _quader(self):
        from voxwerk.geometry_in.auswahl import Quader

        return Quader(
            name="geschuetzt1",
            mittelpunkt_mm=np.array([40.0, 40.0, 0.0]),
            achsen=np.eye(3),
            halbe_kanten_mm=np.array([38.5, 38.5, 3.0]),
        )

    def test_die_meldung_nennt_voxelkante_und_abhilfe(self):
        g = Gitter(10, 10, 5, h_mm=8.0)
        with pytest.raises(ValueError) as fehler:
            self._quader().elemente(g)
        text = str(fehler.value)
        assert "dünner als eine Voxelkante (8 mm)" in text
        assert "halbe Voxelkante (4 mm)" in text
        assert "kleinere Voxelkante" in text
        assert "Offset mindestens 16 mm" in text, (
            "mittig auf der Fläche reicht die halbe Dicke hinein"
        )
        assert "e+0" not in text, "Zahlen lesbar, nicht in Exponentialschreibweise"
        assert "77 x 77 x 6 mm" in text

    def test_mit_kleineren_voxeln_trifft_derselbe_quader(self):
        g = Gitter(20, 20, 10, h_mm=4.0)
        assert self._quader().elemente(g).any()

    def test_weit_weg_bleibt_es_bei_der_alten_meldung(self):
        from voxwerk.geometry_in.auswahl import Quader

        weit = Quader(
            name="weit",
            mittelpunkt_mm=np.array([500.0, 500.0, 500.0]),
            achsen=np.eye(3),
            halbe_kanten_mm=np.array([1.0, 1.0, 1.0]),
        )
        with pytest.raises(ValueError) as fehler:
            weit.elemente(Gitter(10, 10, 5, h_mm=8.0))
        assert "Voxelkante" not in str(fehler.value)
