"""Ebenen im Netz erkennen: Dreiecke in einer Ebene werden **eine** CAD-Fläche (Stufe B).

Nutzer (08.11.2026): Dreiecke, die alle in derselben Ebene liegen, zu einer CAD-Fläche zu
machen ist für CAD sehr gut (auswählen, bemaßen, Skizzenebene), auch wenn die Datei dadurch kaum
kleiner wird. Gemessen am 0,8-mm-Ergebnis: Ebenen 9 bis 21 % der Fläche, Zylinder praktisch keine.

Der reine Teil (NumPy, keine CAD-Bibliothek) steht in `postprocess/ebenen.py`:

* `finde_ebenen`: Zusammenhangsgebiete benachbarter Dreiecke mit kleinem Winkel und kleiner
  Abweichung von ihrer Ausgleichsebene;
* `projiziere_auf_ebenen`: die Knoten der Gebiete **exakt** in ihre Ebene (Knoten an mehreren Ebenen
  auf die Schnittgerade oder den Schnittpunkt), damit die Fläche wirklich eben ist;
* `randschleifen`: die Ränder je Gebiet, außen zuerst, Löcher danach.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from strukturoptimierer.postprocess.ebenen import (  # noqa: E402
    EBENEN_MAX_VERSCHIEBUNG_MM,
    Ebene,
    finde_ebenen,
    projiziere_auf_ebenen,
    randschleifen,
)


def _kiste(unterteilungen: int = 2) -> trimesh.Trimesh:
    k = trimesh.creation.box(extents=(10, 20, 30))
    for _ in range(unterteilungen):
        k = k.subdivide()
    return k


def _flaeche(punkte, schleife, normale) -> float:
    """Vorzeichenbehaftete Fläche eines Polygons um die Normale (links herum positiv)."""
    p = np.asarray(punkte)[list(schleife)]
    return float(0.5 * (np.cross(p, np.roll(p, -1, axis=0)) @ normale).sum())


class TestFindeEbenen:
    def test_kiste_hat_sechs_ebenen(self) -> None:
        k = _kiste()
        ebenen = finde_ebenen(k, winkel_grad=1.0, toleranz_mm=0.01, mindestflaeche_mm2=1.0)
        assert len(ebenen) == 6
        assert sum(len(e.dreiecke) for e in ebenen) == len(k.faces)
        flaeche = sum(float(k.area_faces[e.dreiecke].sum()) for e in ebenen)
        assert flaeche == pytest.approx(k.area, rel=1e-9)

    def test_normalen_zeigen_nach_aussen(self) -> None:
        k = _kiste()
        for e in finde_ebenen(k, 1.0, 0.01, 1.0):
            mitte = k.vertices[np.unique(k.faces[e.dreiecke])].mean(axis=0)
            assert (mitte - k.centroid) @ e.normale > 0.0

    def test_kugel_hat_keine_ebene(self) -> None:
        kugel = trimesh.creation.icosphere(subdivisions=4, radius=20.0)
        assert finde_ebenen(kugel, 1.0, 0.01, 1.0) == []

    def test_kleine_gebiete_unter_der_mindestflaeche_entfallen(self) -> None:
        k = _kiste()
        assert finde_ebenen(k, 1.0, 0.01, mindestflaeche_mm2=1e6) == []

    def test_eine_leichte_wellung_ueber_der_toleranz_ist_keine_ebene(self) -> None:
        k = _kiste()
        k.vertices[:, 2] += 0.2 * np.sin(k.vertices[:, 0])  # wellt alle Flaechen
        ebenen = finde_ebenen(k, 1.0, 0.01, 1.0)
        for e in ebenen:
            _, _, abw = e.abweichung(k)
            assert abw <= 0.01

    def test_eine_abgeflachte_kugel_hat_genau_eine_ebene(self) -> None:
        kugel = trimesh.creation.icosphere(subdivisions=4, radius=20.0)
        abgeschnitten = trimesh.intersections.slice_mesh_plane(
            kugel, [0, 0, 1], [0, 0, 10], cap=True
        )
        ebenen = finde_ebenen(abgeschnitten, 1.0, 0.01, 5.0)
        assert len(ebenen) == 1
        assert np.allclose(np.abs(ebenen[0].normale), [0, 0, 1], atol=1e-6)


class TestRandschleifen:
    def test_quadratische_platte_hat_eine_aussenschleife(self) -> None:
        k = _kiste()
        e = max(finde_ebenen(k, 1.0, 0.01, 1.0), key=lambda e: len(e.dreiecke))
        schleifen = randschleifen(k, e.dreiecke)
        assert schleifen is not None and len(schleifen) == 1
        assert _flaeche(k.vertices, schleifen[0], e.normale) > 0.0

    def test_platte_mit_loch_hat_aussenrand_und_lochrand(self) -> None:
        platte = trimesh.creation.box(extents=(40, 40, 4))
        loch = trimesh.creation.cylinder(radius=6, height=10, sections=48)
        k = trimesh.boolean.difference([platte, loch], engine="manifold")
        oben = [e for e in finde_ebenen(k, 1.0, 0.01, 1.0) if e.normale[2] > 0.9]
        assert len(oben) == 1
        schleifen = randschleifen(k, oben[0].dreiecke)
        assert schleifen is not None and len(schleifen) == 2
        flaechen = sorted(_flaeche(k.vertices, s, oben[0].normale) for s in schleifen)
        assert flaechen[0] < 0.0 < flaechen[1]  # Loch rechts herum, Aussenrand links herum
        assert flaechen[1] == pytest.approx(1600.0, rel=1e-6)
        assert -flaechen[0] == pytest.approx(0.5 * 48 * 36 * np.sin(2 * np.pi / 48), rel=1e-6)

    def test_zwei_gebiete_an_einem_knoten_ergeben_keine_schleife(self) -> None:
        # Zwei Dreiecke, die sich nur an einer Ecke beruehren.
        v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [2, 0, 0], [1, 1, 0]], float)
        f = np.array([[0, 1, 2], [1, 3, 4]])
        netz = trimesh.Trimesh(v, f, process=False)
        assert randschleifen(netz, np.array([0, 1])) is None


class TestProjektion:
    def test_die_knoten_liegen_danach_exakt_in_ihrer_ebene(self) -> None:
        rng = np.random.default_rng(0)
        k = _kiste()
        k.vertices += rng.normal(scale=0.004, size=k.vertices.shape)
        ebenen = finde_ebenen(k, 1.0, 0.02, 1.0)
        assert len(ebenen) == 6
        knoten, gueltig, verschiebung = projiziere_auf_ebenen(k.vertices, k.faces, ebenen)
        assert len(gueltig) == 6
        for e in gueltig:
            p = knoten[np.unique(k.faces[e.dreiecke])]
            assert np.abs((p - e.punkt) @ e.normale).max() < 1e-9
        assert verschiebung < 0.05

    def test_die_ecken_der_kiste_liegen_exakt_auf_dem_schnittpunkt(self) -> None:
        rng = np.random.default_rng(1)
        k = _kiste(0)  # nur die 8 Ecken
        k.vertices += rng.normal(scale=0.003, size=k.vertices.shape)
        ebenen = finde_ebenen(k, 3.0, 0.02, 1.0)
        knoten, gueltig, _ = projiziere_auf_ebenen(k.vertices, k.faces, ebenen)
        assert len(gueltig) == 6
        assert np.allclose(np.abs(knoten), [5, 10, 15], atol=0.02)
        # jede Ecke: 3 Ebenen, exakter Schnittpunkt
        for e in gueltig:
            p = knoten[np.unique(k.faces[e.dreiecke])]
            assert np.abs((p - e.punkt) @ e.normale).max() < 1e-9

    def test_unvertraegliche_ebenen_werden_fallengelassen_und_der_rest_bleibt_eben(self) -> None:
        # Pyramide ohne Spitzenschnitt: vier Seitenflaechen, deren Ebenen sich nicht in einem
        # Punkt treffen, wenn die Spitze verschoben wird.
        v = np.array(
            [[-1, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0], [0.3, 0.1, 1.0]],
            float,
        )
        f = np.array([[0, 2, 1], [0, 3, 2], [0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
        netz = trimesh.Trimesh(v, f, process=False)
        ebenen = finde_ebenen(netz, 1.0, 0.01, 0.1)
        knoten, gueltig, _ = projiziere_auf_ebenen(netz.vertices, netz.faces, ebenen)
        for e in gueltig:
            p = knoten[np.unique(netz.faces[e.dreiecke])]
            assert np.abs((p - e.punkt) @ e.normale).max() < 1e-9


class TestAusreisser:
    """Fast parallele Ebenen an einem Knoten: die Schnittgerade liegt weit weg.

    Gemessen am 0,8-mm-Ergebnis (nach der Vereinfachung): Die Projektion verschob einzelne Knoten
    um 35 bis 116 mm, 89 Dreiecke klappten um. Gebiete, die einen Knoten um mehr als
    `EBENEN_MAX_VERSCHIEBUNG_MM` verschieben würden, bleiben deshalb Dreiecke.
    """

    def _zwei_flicken(self) -> trimesh.Trimesh:
        # Zwei Quadrate (je zwei Dreiecke), die sich an einem Knoten beruehren; ihre Ebenen
        # sind um 0,1 Grad gegeneinander geneigt und gegeneinander versetzt.
        neigung = np.tan(np.radians(0.1))
        v = np.array(
            [
                [0, 0, 0],
                [1, 0, 0],
                [1, 1, 0.004],  # gemeinsamer Knoten, 0,004 mm ueber Ebene A
                [0, 1, 0],
                [2, 1, 0.004 + 0.0],
                [2, 2, 0.004 + neigung],
                [1, 2, 0.004 + neigung],
            ],
            float,
        )
        f = np.array([[0, 1, 2], [0, 2, 3], [2, 4, 5], [2, 5, 6]])
        return trimesh.Trimesh(v, f, process=False)

    def test_kein_knoten_wandert_ueber_die_schranke(self) -> None:
        netz = self._zwei_flicken()
        ebenen = finde_ebenen(netz, winkel_grad=1.0, toleranz_mm=0.02, mindestflaeche_mm2=0.1)
        assert len(ebenen) == 2
        knoten, gueltig, verschiebung = projiziere_auf_ebenen(netz.vertices, netz.faces, ebenen)
        assert verschiebung <= EBENEN_MAX_VERSCHIEBUNG_MM
        for e in gueltig:
            p = knoten[np.unique(netz.faces[e.dreiecke])]
            assert np.abs((p - e.punkt) @ e.normale).max() < 1e-9

    def test_die_kiste_bleibt_trotz_der_schranke_komplett(self) -> None:
        k = _kiste()
        ebenen = finde_ebenen(k, 1.0, 0.01, 1.0)
        _, gueltig, verschiebung = projiziere_auf_ebenen(k.vertices, k.faces, ebenen)
        assert len(gueltig) == 6
        assert verschiebung <= EBENEN_MAX_VERSCHIEBUNG_MM


class TestGleicheEbenenZusammenfassen:
    """Gebiete, die fast in derselben Ebene liegen und sich berühren, teilen sich **eine** Ebene.

    Gemessen am 0,8-mm-Ergebnis: Von 304 erkannten Gebieten fielen 150 bei der Projektion
    heraus, weil an einem Knoten zwei fast parallele Ebenen (unter 10 Grad) zusammenstoßen und die
    Schnittgerade weit weg liegt (Verschiebung bis 1 mm). Das waren Teile derselben großen Fläche
    und nicht getrennte Ebenen.
    """

    def _zwei_flicken(self) -> trimesh.Trimesh:
        neigung = np.tan(np.radians(0.1))
        v = np.array(
            [
                [0, 0, 0],
                [1, 0, 0],
                [1, 1, 0.004],
                [0, 1, 0],
                [2, 1, 0.004],
                [2, 2, 0.004 + neigung],
                [1, 2, 0.004 + neigung],
            ],
            float,
        )
        f = np.array([[0, 1, 2], [0, 2, 3], [2, 4, 5], [2, 5, 6]])
        return trimesh.Trimesh(v, f, process=False)

    def test_beruehrende_flicken_teilen_eine_ebene(self) -> None:
        netz = self._zwei_flicken()
        ebenen = finde_ebenen(netz, 1.0, 0.02, 0.1)
        assert len(ebenen) == 2
        assert np.allclose(ebenen[0].normale, ebenen[1].normale, atol=1e-12)
        assert np.allclose(ebenen[0].punkt @ ebenen[0].normale, ebenen[1].punkt @ ebenen[0].normale)

    def test_die_projektion_verschiebt_dann_kaum(self) -> None:
        netz = self._zwei_flicken()
        ebenen = finde_ebenen(netz, 1.0, 0.02, 0.1)
        _, gueltig, verschiebung = projiziere_auf_ebenen(netz.vertices, netz.faces, ebenen)
        assert len(gueltig) == 2
        assert verschiebung < 0.01

    def test_eine_echte_kante_bleibt_zwei_ebenen(self) -> None:
        k = _kiste()
        ebenen = finde_ebenen(k, 1.0, 0.01, 1.0)
        assert len(ebenen) == 6
        normalen = np.array([e.normale for e in ebenen])
        skalar = normalen @ normalen.T
        for i in range(6):
            for j in range(i + 1, 6):
                # gegenueber (-1) oder senkrecht (0), nie gleichgesetzt (+1)
                assert abs(skalar[i, j]) < 1e-9 or abs(skalar[i, j] + 1.0) < 1e-9

    def test_benachbarte_gebiete_in_einer_ebene_werden_ein_gebiet(self) -> None:
        # Eine Platte, deren Oberseite in der Mitte um 1,5 Grad geknickt ist, aber innerhalb der
        # Toleranz einer gemeinsamen Ebene liegt: ein Gebiet statt zwei.
        platte = trimesh.creation.box(extents=(2, 2, 0.5)).subdivide().subdivide()
        oben = platte.vertices[:, 2] > 0.2
        platte.vertices[oben, 2] += 0.0087 * np.abs(platte.vertices[oben, 0]) * 0.5
        ebenen = finde_ebenen(platte, winkel_grad=0.2, toleranz_mm=0.02, mindestflaeche_mm2=0.5)
        oben_ebenen = [e for e in ebenen if e.normale[2] > 0.9]
        assert len(oben_ebenen) == 1


class TestKleineGebieteZuerstFallenLassen:
    def test_die_groessere_ebene_bleibt_bei_einem_konflikt(self) -> None:
        """An einem unvertraeglichen Knoten faellt das kleinere Gebiet heraus, nicht beide."""
        # Pyramide aus der Kiste: Nur die Aufgabe, dass bei einem Konflikt eines bleibt.
        k = _kiste()
        ebenen = finde_ebenen(k, 1.0, 0.01, 1.0)
        # ein kleines Gebiet in einer fast gleichen, aber um 0.2 Grad gekippten Ebene hinzufuegen
        grosse = max(ebenen, key=lambda e: len(e.dreiecke))
        kleine = Ebene(
            dreiecke=grosse.dreiecke[:2],
            normale=np.array(
                [
                    grosse.normale[0],
                    grosse.normale[1] + 0.2,
                    grosse.normale[2],
                ]
            )
            / np.linalg.norm(grosse.normale + np.array([0.0, 0.2, 0.0])),
            punkt=grosse.punkt + np.array([0.0, 0.0, 0.5]),
        )
        _, gueltig, _ = projiziere_auf_ebenen(k.vertices, k.faces, [grosse, kleine])
        assert any(e is grosse for e in gueltig)
