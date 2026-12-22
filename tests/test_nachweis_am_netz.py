# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der unabhaengige Nachweis am fertigen Netz, im Ablauf.

Konzept, Ebene 3: "Tetraedernetz des geglaetteten Endnetzes (fTetWild)
[...] Nachweis am tatsaechlichen Bauteil", und: "Bei Grenzwertueberschreitung
im Nachweis meldet das Programm Auslastung und Abweichung zum
Voxel-FE."

**Was unabhaengig ist und was nicht.** Unabhaengig sind die
Diskretisierung (quadratische Tetraeder statt linearer Hexaeder) und
die Geometrie (das geglaettete, geschnittene Netz statt des
Voxelmodells). **Nicht** unabhaengig sind Werkstoff und
Auswahlobjekte -- sonst verglichen die beiden Rechnungen nicht
dieselbe Aufgabe.

**Was dieser Nachweis nicht ist: geeicht.** Gemessen am Testteil mit
fTetWild-Netzen (03.11.2026) misst die Auslastung bei Zonen bis etwa 8 mm
den Abfall der Lasteinleitung am Zonenrand; Zone 10 statt 6 mm senkt sie
um 19 %. Jede Zahl aus dem Nachweis traegt deshalb diesen Hinweis.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from voxwerk.validation.am_netz import (
    VORSCHRIFT_UNGEEICHT,
    Netznachweis,
    ausnahmezone_mm,
    nachweis_am_netz,
)


class TestDasErgebnisobjekt:
    def test_ohne_grund_gilt_es_als_gelaufen(self):
        assert Netznachweis(nachgiebigkeit_voxel=1.0, nachgiebigkeit_netz=1.0).gelaufen

    def test_mit_grund_nicht(self):
        nachweis = Netznachweis(grund="Gmsh fehlt")
        assert nachweis.gelaufen is False
        assert "Gmsh fehlt" in nachweis.als_text()

    def test_die_abweichung_zeigt_in_die_richtige_richtung(self):
        """Positiv heisst beim Netz: weicher beziehungsweise hoeher
        ausgelastet -- die Richtung, die zaehlt."""
        nachweis = Netznachweis(
            nachgiebigkeit_voxel=20.0,
            nachgiebigkeit_netz=22.0,
            auslastung_voxel=0.5,
            auslastung_netz=0.6,
        )
        assert nachweis.abweichung_nachgiebigkeit == pytest.approx(0.1)
        assert nachweis.abweichung_auslastung == pytest.approx(0.2)

    def test_der_text_nennt_beide_seiten(self):
        text = Netznachweis(
            nachgiebigkeit_voxel=20.0,
            nachgiebigkeit_netz=22.0,
            auslastung_voxel=0.5,
            auslastung_netz=0.6,
            tetraeder=2078,
            freiheitsgrade=12573,
            sekunden=2.6,
        ).als_text()
        assert "20" in text and "22" in text
        assert "2078" in text


class TestDerHinweisZurVorschrift:
    def test_er_nennt_die_gemessene_empfindlichkeit(self):
        """Ohne diese Zahlen liest jemand eine Abweichung und haelt sie
        fuer Physik. Gemessen am 03.11.2026 mit fTetWild-Netzen
        (`spikes/auslastung_zone.py`)."""
        assert "nicht geeicht" in VORSCHRIFT_UNGEEICHT
        assert "0,0411" in VORSCHRIFT_UNGEEICHT and "0,0332" in VORSCHRIFT_UNGEEICHT
        assert "19 %" in VORSCHRIFT_UNGEEICHT

    def test_er_nennt_die_streuung_ueber_vernetzungen(self):
        """Gemessen am 30.11.2026 an drei Bauteilen: 3 bis 10 %. Die 0,6 % vom 03.11.2026
        galten mit Glättung und am Testteil; sie dürfen nicht mehr dastehen."""
        assert "3 bis 10 %" in VORSCHRIFT_UNGEEICHT
        assert "0,6 %" not in VORSCHRIFT_UNGEEICHT

    def test_er_nennt_die_streuung_an_scharfen_kanten(self):
        """Gemessen am 13.12.2026: U-Halter, 10 Netze mit 2 mm, 2,06 bis 2,70, Mittel 2,24,
        1,5-mm-Netz 2,25. Das Mittel stimmt, der Einzelwert streut an der Kante."""
        assert "±15 %" in VORSCHRIFT_UNGEEICHT
        assert "2,25" in VORSCHRIFT_UNGEEICHT

    def test_er_nennt_die_auswertung_und_ihre_genauigkeit_an_kerben(self):
        """Entscheidung 30.11.2026: gemittelte Knotenspannung; Lochplatte gegen Heywood -1 bis
        +5 %, die Elementmitte vorher 4 bis 13 % darunter. Die Zonenzahlen vom 03.11. galten
        noch mit Glättung und sind nicht neu gemessen; das muss dastehen."""
        assert "Knotenspannung" in VORSCHRIFT_UNGEEICHT
        assert "Bohrung" in VORSCHRIFT_UNGEEICHT and "Heywood" in VORSCHRIFT_UNGEEICHT
        assert "-1 bis +5 %" in VORSCHRIFT_UNGEEICHT
        assert "nicht neu gemessen" in VORSCHRIFT_UNGEEICHT
        assert "rund 10 %" not in VORSCHRIFT_UNGEEICHT

    def test_er_sagt_was_die_kennzahl_misst(self):
        """Bis etwa 8 mm sitzt das Maximum am Zonenrand eines Lagers."""
        assert "Zonenrand" in VORSCHRIFT_UNGEEICHT
        assert "11 %" in VORSCHRIFT_UNGEEICHT

    def test_er_sagt_was_das_konzept_verlangt(self):
        assert "feste" in VORSCHRIFT_UNGEEICHT

    def test_er_sagt_womit_gemessen_wurde(self):
        """Die Zonenzahlen sind mit fTetWild gemessen; die Gmsh-Zahlen vom
        24.10.2026 ("halbiert auf 0,424") gelten fuer fTetWild nicht."""
        assert "fTetWild" in VORSCHRIFT_UNGEEICHT
        assert "0,424" not in VORSCHRIFT_UNGEEICHT
        assert "halbiert" not in VORSCHRIFT_UNGEEICHT

    def test_der_hinweis_am_laufende_sagt_es_auch(self):
        """`projekt.FEHLT_NOCH` nennt dieselbe Messung und muss dasselbe sagen."""
        from voxwerk.projekt import FEHLT_NOCH

        assert "nicht geeicht" in FEHLT_NOCH
        assert "fTetWild" in FEHLT_NOCH and "19 %" in FEHLT_NOCH
        assert "Bohrung" in FEHLT_NOCH and "-1 bis +5 %" in FEHLT_NOCH
        assert "rund 10 %" not in FEHLT_NOCH
        assert "halbiert" not in FEHLT_NOCH


class TestDieAusnahmezoneAmNetz:
    """Die Netzzone entspricht der effektiven Voxelzone (Entscheidung 03.11.2026).

    Die Voxelzone (getroffene Elemente plus `NACHBARLAGEN` Lagen) bewertet
    gemessen erst ab 4,01 mm Abstand und nimmt bis 4,52 mm aus; die Netzzone
    war `(NACHBARLAGEN + 1) * h` = 3 mm bei h = 1 mm. Jetzt
    `(NACHBARLAGEN + 2) * h`.
    """

    @pytest.mark.parametrize(("h", "zone"), [(1.0, 4.0), (0.5, 2.0), (2.0, 8.0), (1.5, 6.0)])
    def test_vier_voxelkanten(self, h, zone):
        assert ausnahmezone_mm(h) == pytest.approx(zone)

    def test_sie_folgt_den_nachbarlagen(self, monkeypatch):
        from voxwerk.validation import am_netz

        monkeypatch.setattr(am_netz, "NACHBARLAGEN", 3)
        assert am_netz.ausnahmezone_mm(1.0) == pytest.approx(5.0)

    @pytest.mark.parametrize("h", [0.0, -1.0, float("nan"), float("inf")])
    def test_eine_unbrauchbare_voxelkante_wird_gemeldet(self, h):
        with pytest.raises(ValueError, match="Voxelkante"):
            ausnahmezone_mm(h)

    def test_der_nachweis_benutzt_sie(self):
        import inspect

        from voxwerk.validation import am_netz

        quelle = inspect.getsource(am_netz.nachweis_am_netz)
        assert "zone_mm=ausnahmezone_mm(h)" in quelle
        assert "(NACHBARLAGEN + 1) * h" not in quelle

    def test_der_bericht_nennt_sie_mit_dem_wert_dieses_laufs(self):
        from voxwerk.validation.am_netz import interne_konstanten

        treffer = [
            (wert, anmerkung)
            for wert, anmerkung in interne_konstanten(1.0).values()
            if anmerkung.startswith("NACHBARLAGEN:")
        ]
        assert len(treffer) == 1
        assert "(hier 4 mm)" in treffer[0][0]
        wert_fein = [
            w for w, a in interne_konstanten(0.5).values() if a.startswith("NACHBARLAGEN:")
        ][0]
        assert "(hier 2 mm)" in wert_fein


class TestOhneFTetWild:
    """Seit dem 01.11.2026 vernetzt fTetWild den Nachweis, nicht mehr Gmsh (GPL)."""

    def test_der_nachweis_faellt_aus_und_sagt_warum(self, monkeypatch):
        """Ein fehlender Vernetzer darf einen fertigen Lauf nicht
        wegwerfen -- aber der Nachweis darf auch nicht als bestanden
        durchgehen."""
        import voxwerk.validation.ftetwild as ftetwild_modul

        monkeypatch.setattr(
            ftetwild_modul,
            "ftetwild_benutzbar",
            lambda: "Das Paket pytetwild ist nicht installiert (pip install pytetwild)",
        )
        nachweis = nachweis_am_netz(
            aufgabe=SimpleNamespace(gitter=SimpleNamespace(h_mm=2.0)),
            konfiguration=SimpleNamespace(lager=(), kraefte=(), schwerkraft=None),
            system=None,
            stl="gibt_es_nicht.stl",
            nachgiebigkeit_entwurf=1.2,
            nachgiebigkeit_voxel=1.0,
            auslastung_voxel=0.5,
        )
        assert nachweis.gelaufen is False
        assert nachweis.grund.startswith("fTetWild ist nicht benutzbar (")
        assert "pytetwild" in nachweis.grund
        assert "Gmsh" not in nachweis.grund


class TestDieRandbedingungen:
    """Lager und Lasten der echten Aufgabe auf ein Tetraedernetz.

    Der Punkt, an dem der Nachweis frueher nicht weiterkam: Er rechnete
    nur mit Ebenen als Lager und Last (`Nachweisfall`), die Aufgabe hat
    aber Zylinder, Ebenen und Quader. Die Auswahlobjekte rechnen auf
    Koordinaten -- deshalb geht es doch.
    """

    def _basis(self):
        skfem = pytest.importorskip("skfem")
        from voxwerk.validation.tetraeder_fe import baue_basis, quadernetz

        knoten, tetraeder = quadernetz((20.0, 10.0, 10.0), (10, 5, 5))
        assert skfem is not None
        return baue_basis(knoten, tetraeder, ordnung=2)

    def _konfiguration(self):
        from voxwerk.config.lesen import AuswahlAngabe

        def ebene(punkt, normale):
            return AuswahlAngabe(
                art="ebene",
                werte={
                    "punkt_mm": np.asarray(punkt, dtype=float),
                    "normale": np.asarray(normale, dtype=float),
                },
            )

        return SimpleNamespace(
            schwerkraft=None,
            lager=(
                SimpleNamespace(
                    name="links",
                    richtungen=("x", "y", "z"),
                    ist_bolzenlager=False,
                    auswahl=ebene((0, 0, 0), (-1, 0, 0)),
                ),
            ),
            kraefte=(
                SimpleNamespace(
                    name="rechts",
                    lastfall=1,
                    auswahl=ebene((20, 0, 0), (1, 0, 0)),
                    kraft_N=np.array([0.0, 0.0, -100.0]),
                    moment_Nmm=np.zeros(3),
                    druck_MPa=None,
                    torsion_Nmm=None,
                    angriffspunkt_mm=None,
                    verteilung="gleichmaessig",
                ),
            ),
        )

    def _system(self):
        from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

        return Druckkoordinatensystem.aus_bettflaeche(
            np.zeros(3), np.array([0.0, 0.0, 1.0]), "flach"
        )

    def test_lager_und_last_finden_ihre_freiheitsgrade(self):
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        basis = self._basis()
        gesperrt, lasten = randbedingungen_am_netz(
            self._konfiguration(), self._system(), basis, toleranz_mm=2.0
        )
        assert gesperrt.size > 0
        assert set(lasten) == {1}
        assert lasten[1].shape == (basis.N,)

    def test_die_gesamtkraft_stimmt(self):
        """Verteilt wird sie auf viele Knoten -- die Summe muss die
        eingegebene Kraft sein, sonst rechnet der Nachweis eine andere
        Aufgabe."""
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        basis = self._basis()
        _gesperrt, lasten = randbedingungen_am_netz(
            self._konfiguration(), self._system(), basis, toleranz_mm=2.0
        )
        summe = lasten[1].reshape(-1, 3).sum(axis=0)
        assert summe == pytest.approx([0.0, 0.0, -100.0], abs=1e-6)

    def test_eine_auswahl_neben_dem_netz_wird_gemeldet(self):
        """Und zwar als Befund ueber das Bauteil, nicht als Absturz."""
        from voxwerk.config.lesen import AuswahlAngabe
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        k = self._konfiguration()
        k.lager = (
            SimpleNamespace(
                name="daneben",
                ist_bolzenlager=False,
                auswahl=AuswahlAngabe(
                    art="ebene",
                    werte={
                        "punkt_mm": np.array([100.0, 0.0, 0.0]),
                        "normale": np.array([1.0, 0.0, 0.0]),
                    },
                ),
            ),
        )
        with pytest.raises(ValueError, match="trifft das fertige Netz nicht"):
            randbedingungen_am_netz(k, self._system(), self._basis(), toleranz_mm=2.0)

    def test_ohne_lager_geht_es_nicht(self):
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        k = self._konfiguration()
        k.lager = ()
        with pytest.raises(ValueError, match="kein Lager"):
            randbedingungen_am_netz(k, self._system(), self._basis(), toleranz_mm=2.0)


def _gesperrte_knoten(gesperrt: np.ndarray) -> np.ndarray:
    """Die Knoten hinter den gesperrten Freiheitsgraden (Freiheitsgrad = 3*Knoten + Richtung)."""
    return np.unique(np.asarray(gesperrt) // 3)


def _randknoten(basis) -> np.ndarray:
    """Alle P2-Knoten, die auf einer Randfacette liegen (Ecken und Kantenmitten)."""
    return np.unique(basis.get_dofs(basis.mesh.boundary_facets()).all() // 3)


def _ebene(punkt, normale):
    from voxwerk.config.lesen import AuswahlAngabe

    return AuswahlAngabe(
        art="ebene",
        werte={
            "punkt_mm": np.asarray(punkt, dtype=float),
            "normale": np.asarray(normale, dtype=float),
        },
    )


class TestDieLagerregelIstDieFacettenregel:
    """Lager = alle Knoten der Randfacetten, deren Mittelpunkt im Band liegt.

    **Bis zum 31.10.2026 sperrte das Lager jeden P2-Knoten im Band**, auch
    innere. Gemessen (docs/arbeitsstand.md, "Lagerregel, eigenes Gitter-Netz
    und Verkaufsfrage"; spikes/rand_regel_vergleich.py): Diese Regel haengt
    stark von der Toleranz ab, klemmt Innenknoten und verdeckt Unterschiede
    zwischen Vernetzern (fTetWild klemmte 3.290 gegen 1.285 Knoten bei Gmsh).
    Die Facettenregel ist von der Toleranz praktisch unabhaengig (0,5 gegen
    0,3 mm: Gmsh +0,1 %, fTetWild +0,2 %).
    """

    _pruefstand = TestDieRandbedingungen()

    def _basis(self):
        return self._pruefstand._basis()

    def _system(self):
        return self._pruefstand._system()

    def _mit_lager(self, auswahl):
        k = self._pruefstand._konfiguration()
        k.lager = (
            SimpleNamespace(
                name="lager", richtungen=("x", "y", "z"), ist_bolzenlager=False, auswahl=auswahl
            ),
        )
        return k

    def test_an_einer_aussenflaeche_genau_deren_knoten(self):
        """Band 0,5 mm um x = 0 (Elementkante 2 mm): gesperrt sind genau die
        P2-Knoten der Stirnflaeche, Ecken und Kantenmitten, in allen drei
        Richtungen."""
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        basis = self._basis()
        gesperrt, _lasten = randbedingungen_am_netz(
            self._mit_lager(_ebene((0, 0, 0), (-1, 0, 0))), self._system(), basis, 0.5
        )
        knoten = _gesperrte_knoten(gesperrt)
        punkte = basis.doflocs.T[::3]
        soll = np.flatnonzero(np.abs(punkte[:, 0]) < 1e-9)
        np.testing.assert_array_equal(knoten, soll)
        np.testing.assert_array_equal(
            np.sort(gesperrt), np.sort(np.concatenate([3 * soll + r for r in range(3)]))
        )

    def test_ein_breites_band_klemmt_keine_innenknoten(self):
        """Bei 2 mm (eine Elementkante) haette die alte Knotenregel die
        Innenknoten bei x = 1 und x = 2 gesperrt. Die Facettenregel nimmt
        dann zwar die Seitenfacetten der ersten Lage mit, aber keinen
        Knoten im Inneren."""
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        basis = self._basis()
        gesperrt, _lasten = randbedingungen_am_netz(
            self._mit_lager(_ebene((0, 0, 0), (-1, 0, 0))), self._system(), basis, 2.0
        )
        rand = _randknoten(basis)
        assert set(_gesperrte_knoten(gesperrt).tolist()) <= set(rand.tolist())

        # Der Test unterscheidet die Regeln: Im Band liegen Innenknoten.
        punkte = basis.doflocs.T[::3]
        innen = np.setdiff1d(np.arange(len(punkte)), rand)
        assert np.any(punkte[innen, 0] <= 2.0)

    def test_eine_ebene_durch_das_innere_sperrt_nur_randknoten(self):
        """Die Ebene x = 10 durchschneidet den Quader. Die alte Regel sperrte
        den ganzen Querschnitt, die neue nur die Knoten der Randfacetten,
        deren Mittelpunkt naeher als 1 mm liegt (Seitenfacetten bei
        x = 9,33 und 10,67)."""
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        basis = self._basis()
        gesperrt, _lasten = randbedingungen_am_netz(
            self._mit_lager(_ebene((10, 0, 0), (1, 0, 0))), self._system(), basis, 1.0
        )
        knoten = _gesperrte_knoten(gesperrt)
        rand = _randknoten(basis)
        assert knoten.size > 0
        assert set(knoten.tolist()) <= set(rand.tolist())

        punkte = basis.doflocs.T[::3]
        innen_im_schnitt = np.setdiff1d(np.flatnonzero(np.abs(punkte[:, 0] - 10.0) < 1e-9), rand)
        assert innen_im_schnitt.size > 0
        assert not set(innen_im_schnitt.tolist()) & set(knoten.tolist())

    def test_die_toleranz_aendert_das_ergebnis_nicht(self):
        """0,3 gegen 0,5 mm auf einem sauberen Netz: dieselben gesperrten
        Freiheitsgrade und dieselbe Last."""
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        basis = self._basis()
        k = self._pruefstand._konfiguration()
        g3, l3 = randbedingungen_am_netz(k, self._system(), basis, 0.3)
        g5, l5 = randbedingungen_am_netz(k, self._system(), basis, 0.5)
        np.testing.assert_array_equal(g3, g5)
        assert set(l3) == set(l5) == {1}
        np.testing.assert_array_equal(l3[1], l5[1])

    def test_ein_lager_ohne_randfacette_wird_gemeldet(self):
        """Die Ebene x = 10 trifft Knoten (das Netz reicht hin), aber keine
        Randfacette hat ihren Mittelpunkt naeher als 0,3 mm. Dann gibt es
        nichts zu lagern -- gemeldet mit Ursache, nicht still leer."""
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        with pytest.raises(ValueError, match="Das Lager 'lager' trifft keine Randfläche") as info:
            randbedingungen_am_netz(
                self._mit_lager(_ebene((10, 0, 0), (1, 0, 0))), self._system(), self._basis(), 0.3
            )
        assert "Toleranz" in str(info.value)
        assert "0.3" in str(info.value) or "0,3" in str(info.value)
        assert "geschützten Bereich" in str(info.value)


class TestEineHautNebenDemBand:
    """Die Haut liegt weiter als das Band, aber naeher als die halbe Voxelkante.

    Dann warnt die Erreichbarkeitspruefung nicht (Grenze 0,5 h, sie misst das
    gedruckte Teil), und der Nachweis findet die Auswahl nicht. **Sein Grund
    ist die einzige Meldung** -- er muss Toleranz und Abhilfe selbst nennen.
    Bis zum 01.11.2026 stand dort nur "trifft das fertige Netz nicht".
    """

    _pruefstand = TestDieRandbedingungen()

    def _rechne(self, k):
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        return randbedingungen_am_netz(
            k, self._pruefstand._system(), self._pruefstand._basis(), 0.5
        )

    def test_ein_lager_0_7_mm_neben_der_haut(self):
        k = self._pruefstand._konfiguration()
        k.lager = (
            SimpleNamespace(
                name="links",
                richtungen=("x", "y", "z"),
                ist_bolzenlager=False,
                auswahl=_ebene((-0.7, 0, 0), (-1, 0, 0)),
            ),
        )
        with pytest.raises(
            ValueError, match="Das Lager 'links' trifft das fertige Netz nicht"
        ) as info:
            self._rechne(k)
        text = str(info.value)
        assert "0.5 mm" in text and "Toleranz" in text
        assert "geschützten Bereich" in text

    def test_eine_kraft_0_7_mm_neben_der_haut(self):
        k = self._pruefstand._konfiguration()
        kraft = k.kraefte[0]
        k.kraefte = (
            SimpleNamespace(**{**vars(kraft), "auswahl": _ebene((20.7, 0, 0), (1, 0, 0))}),
        )
        with pytest.raises(
            ValueError, match="Die Kraft 'rechts' trifft das fertige Netz nicht"
        ) as info:
            self._rechne(k)
        text = str(info.value)
        assert "0.5 mm" in text and "Toleranz" in text
        assert "geschützten Bereich" in text


class TestDieProgrammkonstanteDesBandes:
    """Das Band um Lager und Last ist eine feste interne Konstante.

    Bis zum 31.10.2026 war es die Voxelkante `h`. Mit der Knotenregel hing
    das Ergebnis daran; mit der Facettenregel nicht mehr, und dann gehoert
    die Toleranz nicht an das Entwurfsgitter.
    """

    def test_sie_liegt_im_gemessenen_bereich(self):
        """Gemessen sind 0,3 und 0,5 mm; beide geben dasselbe c (+0,1 bzw. +0,2 %)."""
        from voxwerk.validation.am_netz import RAND_TOLERANZ_MM

        assert RAND_TOLERANZ_MM == pytest.approx(0.5)
        assert 0.3 <= RAND_TOLERANZ_MM <= 0.5

    def test_der_nachweis_benutzt_sie_statt_der_voxelkante(self):
        import inspect

        from voxwerk.validation import am_netz

        quelle = inspect.getsource(am_netz.nachweis_am_netz)
        assert "randbedingungen_am_netz(konfiguration, system, basis, RAND_TOLERANZ_MM)" in quelle
        assert "randbedingungen_am_netz(konfiguration, system, basis, h)" not in quelle


class TestDerNachweisRechnetMitExakterQuadratur:
    """Nachweis schneller (03.11.2026): 4 statt 11 Punkte je Tetraeder.

    Gemessen am Bauteil aus `examples` auf demselben 3-mm-Netz: Nachgiebigkeit
    und Auslastung relativ 1e-13 gleich, Ort des Maximums gleich.
    """

    def test_der_nachweis_baut_die_basis_damit(self):
        import inspect

        from voxwerk.validation import am_netz

        quelle = inspect.getsource(am_netz.nachweis_am_netz)
        assert "quadraturgrad=exakter_quadraturgrad(ORDNUNG)" in quelle


class TestFehlendeVergleichswerteSindKeineNullen:
    """Scheitert die Festigkeitspruefung, gibt es nichts zu vergleichen.

    Bis zum 24.10.2026 ging dafuer `0.0` in den Nachweis, und die
    Abweichung rechnete `netz / 0.0`. Das warf einen
    `ZeroDivisionError` -- nach dem ganzen Lauf, und genau in dem Fall,
    in dem der Nachweis am dringendsten gebraucht wird.
    """

    def test_ohne_voxelwert_gibt_es_keine_abweichung(self):
        from voxwerk.validation.am_netz import Netznachweis

        nachweis = Netznachweis(
            nachgiebigkeit_netz=5.0, auslastung_netz=0.8, tetraeder=1, freiheitsgrade=3
        )
        assert nachweis.abweichung_nachgiebigkeit is None
        assert nachweis.abweichung_auslastung is None

    def test_eine_null_als_vergleichswert_ebenso(self):
        """Null ist kein Vergleichswert, sondern ein unmoegliches Ergebnis."""
        from voxwerk.validation.am_netz import Netznachweis

        nachweis = Netznachweis(
            nachgiebigkeit_voxel=0.0,
            nachgiebigkeit_netz=5.0,
            auslastung_voxel=0.0,
            auslastung_netz=0.8,
        )
        assert nachweis.abweichung_nachgiebigkeit is None
        assert nachweis.abweichung_auslastung is None

    def test_der_satz_dazu_nennt_die_luecke(self):
        from voxwerk.validation.am_netz import OHNE_VERGLEICH, Netznachweis

        text = Netznachweis(
            nachgiebigkeit_netz=5.0, auslastung_netz=0.8, tetraeder=12, freiheitsgrade=99
        ).als_text()
        assert OHNE_VERGLEICH in text
        assert "ohne Vergleich" in text
        assert "0,0" not in text and "0.0000" not in text

    def test_mit_werten_steht_die_abweichung_wieder_da(self):
        from voxwerk.validation.am_netz import Netznachweis

        nachweis = Netznachweis(
            nachgiebigkeit_voxel=4.0,
            nachgiebigkeit_netz=5.0,
            auslastung_voxel=0.5,
            auslastung_netz=0.6,
        )
        assert nachweis.abweichung_nachgiebigkeit == pytest.approx(0.25)
        assert nachweis.abweichung_auslastung == pytest.approx(0.2)
        assert "+25" in nachweis.als_text()


class TestDerLoeserIstSichtbar:
    """Seit 07.11.2026: `automatisch` waehlt ohne PARDISO den iterativen Loeser.

    Welcher gerechnet hat, steht im Nachweis und im Bericht -- keine stille Wahl.
    """

    def _nachweis(self):
        from voxwerk.validation.am_netz import Netznachweis

        return Netznachweis(
            nachgiebigkeit_netz=5.0,
            auslastung_netz=0.8,
            tetraeder=12,
            freiheitsgrade=99,
            loeser="iterativ",
            iterationen=180,
            residuum=9.2e-11,
        )

    def test_der_text_nennt_loeser_iterationen_und_residuum(self):
        text = self._nachweis().als_text()
        assert "iterativ" in text and "180 Iterationen" in text and "9.2e-11" in text

    def test_ein_direkter_loeser_steht_ohne_iterationen_da(self):
        from voxwerk.validation.am_netz import Netznachweis

        nachweis = Netznachweis(nachgiebigkeit_netz=5.0, loeser="superlu")
        assert nachweis.loeser_text == "superlu"

    def test_der_bericht_hat_eine_zeile_loeser(self):
        from voxwerk.report.bericht import Bericht, _netznachweis_in_bericht

        bericht = Bericht(titel="t")
        _netznachweis_in_bericht(bericht, self._nachweis())
        zeilen = {z.name: z for z in bericht.abschnitt("Nachweis am fertigen Netz").zeilen}
        assert zeilen["Löser"].wert == "iterativ"
        assert "180 Iterationen" in zeilen["Löser"].anmerkung

    def test_toleranz_und_schrittgrenze_stehen_bei_den_konstanten(self):
        from voxwerk.validation.am_netz import interne_konstanten
        from voxwerk.validation.tetraeder_fe import ITERATIV_MAXIT, ITERATIV_TOLERANZ

        konstanten = interne_konstanten(1.0)
        toleranz = konstanten["Toleranz des iterativen Nachweislösers"]
        assert f"{ITERATIV_TOLERANZ:g}" in toleranz[0]
        assert toleranz[1].startswith("ITERATIV_TOLERANZ")
        assert konstanten["Schrittgrenze des iterativen Nachweislösers"][0] == f"{ITERATIV_MAXIT}"


class TestDerEntwurfIstKeinVergleichswert:
    """Drei Modelle, drei Zahlen -- und nur zwei davon sind vergleichbar."""

    def test_die_nachgiebigkeit_des_entwurfs_steht_getrennt(self):
        from voxwerk.validation.am_netz import Netznachweis

        nachweis = Netznachweis(
            nachgiebigkeit_entwurf=9.0,
            nachgiebigkeit_voxel=4.0,
            nachgiebigkeit_netz=5.0,
        )
        assert nachweis.nachgiebigkeit_entwurf == 9.0
        # Verglichen wird mit dem binarisierten Voxelmodell, nicht mit
        # dem grauen Entwurf.
        assert nachweis.abweichung_nachgiebigkeit == pytest.approx(0.25)


class TestDieLastWirdIntegriert:
    """Die Einleitung auf dem Tetraedernetz, im Zusammenspiel.

    Die Messung am bekannten Spannungszustand steht in
    `test_lasteinleitung_netz.py`. Hier geht es nur darum, dass der
    Nachweis diesen Weg auch wirklich geht.
    """

    def test_die_knotenkraefte_sind_nicht_mehr_alle_gleich(self):
        """Das Kennzeichen der alten, falschen Verteilung."""
        import numpy as np

        from voxwerk.validation.am_netz import randbedingungen_am_netz

        pruefstand = TestDieRandbedingungen()
        basis = pruefstand._basis()
        _gesperrt, lasten = randbedingungen_am_netz(
            pruefstand._konfiguration(), pruefstand._system(), basis, toleranz_mm=2.0
        )
        belastet = lasten[1][2::3]
        traegt = belastet[belastet != 0.0]
        assert traegt.size > 3
        # Gleiche Anteile haetten genau einen Betrag ergeben.
        assert np.unique(np.round(np.abs(traegt), 9)).size > 1
        # Und bei P2 tragen Eckknoten gegen die Lastrichtung.
        assert np.any(traegt > 0.0) and np.any(traegt < 0.0)


class TestDieNachweishaut:
    def test_degenerierte_dreiecke_werden_entfernt(self, tmp_path):
        trimesh = pytest.importorskip("trimesh")
        from voxwerk.validation.am_netz import _lies_haut

        quader = trimesh.creation.box()
        punkte = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [2.0, 0.0, 0.0]])
        degeneriert = trimesh.Trimesh(vertices=punkte, faces=np.array([[0, 1, 2]]), process=False)
        netz = trimesh.util.concatenate(quader, degeneriert)
        stl = tmp_path / "haut.stl"
        netz.export(str(stl))

        knoten, dreiecke = _lies_haut(stl)

        assert len(dreiecke) == len(quader.faces)
        assert len(knoten) == len(quader.vertices)
        assert np.all(
            np.linalg.norm(
                np.cross(
                    knoten[dreiecke[:, 1]] - knoten[dreiecke[:, 0]],
                    knoten[dreiecke[:, 2]] - knoten[dreiecke[:, 0]],
                ),
                axis=1,
            )
            > 0.0
        )

    def test_sliver_an_einer_t_kreuzung_laesst_kein_loch(self, tmp_path):
        """Ein Sliver (drei Punkte auf einer Geraden) schliesst eine T-Kreuzung.

        Wird er nur entfernt, bleibt ein Loch (gemessen am 0,8-mm-Ergebnis des
        Produktlaufs, 3 offene Kanten). Die Haut muss danach dicht bleiben.
        """
        trimesh = pytest.importorskip("trimesh")
        from voxwerk.validation.am_netz import _lies_haut

        box = trimesh.creation.box()
        knoten = box.vertices.copy()
        flaechen = box.faces.copy()
        p, q, x = flaechen[0]
        m = len(knoten)
        knoten = np.vstack([knoten, 0.37 * knoten[p] + 0.63 * knoten[q]])
        flaechen = np.vstack([flaechen[1:], [[p, m, x], [m, q, x], [p, m, q]]])
        netz = trimesh.Trimesh(vertices=knoten, faces=flaechen, process=False)
        stl = tmp_path / "haut.stl"
        netz.export(str(stl))

        k, f = _lies_haut(stl)

        kanten = np.sort(f[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
        _u, anzahl = np.unique(kanten, axis=0, return_counts=True)
        assert np.all(anzahl == 2)
        assert trimesh.Trimesh(k, f, process=False).volume == pytest.approx(1.0, rel=1e-9)


class TestDasNetzKommtVorabAusDemHintergrund:
    """29.11.2026: fTetWild nutzt rund 1,7 Kerne; das Netz entsteht neben der Festigkeitsprüfung."""

    def test_ein_gescheitertes_vorab_netz_ist_ein_grund_kein_absturz(self):
        from concurrent.futures import Future

        vorab: Future = Future()
        vorab.set_exception(RuntimeError("fTetWild hat keine Tetraeder erzeugt"))
        nachweis = nachweis_am_netz(
            aufgabe=SimpleNamespace(gitter=SimpleNamespace(h_mm=2.0)),
            konfiguration=SimpleNamespace(lager=(), kraefte=(), schwerkraft=None),
            system=None,
            stl="gibt_es_nicht.stl",
            nachgiebigkeit_entwurf=1.2,
            nachgiebigkeit_voxel=1.0,
            auslastung_voxel=0.5,
            netz_vorab=vorab,
        )
        assert nachweis.gelaufen is False
        assert nachweis.grund.startswith("Das Tetraedernetz entstand nicht")
        assert "keine Tetraeder" in nachweis.grund

    def test_zu_wenig_arbeitsspeicher_ist_ein_grund_kein_absturz(self):
        """Der Nachweis ist die Speicherspitze; der Bericht darf daran nicht verloren gehen."""
        from concurrent.futures import Future

        vorab: Future = Future()
        vorab.set_exception(MemoryError())
        nachweis = nachweis_am_netz(
            aufgabe=SimpleNamespace(gitter=SimpleNamespace(h_mm=2.0)),
            konfiguration=SimpleNamespace(lager=(), kraefte=(), schwerkraft=None),
            system=None,
            stl="gibt_es_nicht.stl",
            nachgiebigkeit_entwurf=1.2,
            nachgiebigkeit_voxel=1.0,
            auslastung_voxel=0.5,
            netz_vorab=vorab,
        )
        assert nachweis.gelaufen is False
        assert "Arbeitsspeicher" in nachweis.grund

    def test_der_lauf_vernetzt_vorab_in_einem_eigenen_prozess(self, tmp_path, monkeypatch):
        import shutil
        from concurrent.futures import Future

        from test_projekt import KONFIGURATION

        from voxwerk import projekt as modul
        from voxwerk.config.lesen import mitgelieferte_profile

        trimesh = pytest.importorskip("trimesh")
        netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
        netz.apply_translation([12.0, 6.0, 3.0])
        netz.export(tmp_path / "bauteil.stl")
        (tmp_path / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
        (tmp_path / "materials").mkdir()
        shutil.copy(mitgelieferte_profile() / "pla_basic.yaml", tmp_path / "materials")
        gesehen = []
        echt = modul.nachweis_am_netz

        def merken(*a, **k):
            gesehen.append(k.get("netz_vorab"))
            return echt(*a, **k)

        monkeypatch.setattr(modul, "nachweis_am_netz", merken)
        # Ohne Original: Je nach Last des Rechners rechnet es vor dem Nachweis und zählte dann mit.
        modul.rechne_projekt(
            tmp_path / "lauf.yaml",
            tmp_path / "aus",
            iterationen=3,
            kein_original=True,
            melde=lambda _z: None,
        )
        assert len(gesehen) == 1 and isinstance(gesehen[0], Future)
        knoten, tetraeder, _ = gesehen[0].result()
        assert len(tetraeder) > 0 and knoten.shape[1] == 3

    def test_faellt_der_prozess_aus_wird_hier_vernetzt(self, monkeypatch):
        from concurrent.futures import BrokenExecutor, Future

        import voxwerk.validation.am_netz as modul

        vorab: Future = Future()
        vorab.set_exception(BrokenExecutor("Prozess beendet"))
        hier = []

        def vernetze(*a, **k):
            hier.append(a)
            raise ValueError("Haut nicht geschlossen")

        monkeypatch.setattr(modul, "vernetze_fuer_nachweis", vernetze)
        meldungen = []
        nachweis = modul.nachweis_am_netz(
            aufgabe=SimpleNamespace(gitter=SimpleNamespace(h_mm=2.0)),
            konfiguration=SimpleNamespace(lager=(), kraefte=(), schwerkraft=None),
            system=None,
            stl="gibt_es_nicht.stl",
            nachgiebigkeit_entwurf=1.2,
            nachgiebigkeit_voxel=1.0,
            auslastung_voxel=0.5,
            netz_vorab=vorab,
            melde=meldungen.append,
        )
        assert len(hier) == 1
        assert any("eigenen Prozess" in m for m in meldungen)
        assert "Haut nicht geschlossen" in nachweis.grund
