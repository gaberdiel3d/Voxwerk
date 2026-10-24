"""Der unabhaengige Nachweis am fertigen Netz, im Ablauf.

Konzept, Ebene 3: "Gmsh-Tetraedernetz des geglaetteten Endnetzes [...]
Nachweis am tatsaechlichen Bauteil", und: "Bei Grenzwertueberschreitung
im Nachweis meldet das Programm Auslastung und Abweichung zum
Voxel-FE."

**Was unabhaengig ist und was nicht.** Unabhaengig sind die
Diskretisierung (quadratische Tetraeder statt linearer Hexaeder) und
die Geometrie (das geglaettete, geschnittene Netz statt des
Voxelmodells). **Nicht** unabhaengig sind Werkstoff und
Auswahlobjekte -- sonst verglichen die beiden Rechnungen nicht
dieselbe Aufgabe.

**Was dieser Nachweis nicht ist: geeicht.** Gemessen am Testteil haengt
die Auslastung kaum an der Netzfeinheit (0,836 bei 2 mm gegen 0,806 bei
1 mm Elementen), aber stark an der Auswertevorschrift: Zone 10 statt
6 mm halbiert sie, Glaettung ueber 4 statt 2 mm ebenso. Der rohe
Spitzenwert ist eine Singularitaet (45,8). Jede Zahl aus dem Nachweis
traegt deshalb diesen Hinweis.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from strukturoptimierer.validation.am_netz import (
    VORSCHRIFT_UNGEEICHT,
    Netznachweis,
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
        fuer Physik."""
        assert "0,849" in VORSCHRIFT_UNGEEICHT
        assert "0,835" in VORSCHRIFT_UNGEEICHT
        assert "nicht geeicht" in VORSCHRIFT_UNGEEICHT

    def test_er_sagt_was_das_konzept_verlangt(self):
        assert "feste" in VORSCHRIFT_UNGEEICHT


class TestOhneGmsh:
    def test_der_nachweis_faellt_aus_und_sagt_warum(self, monkeypatch):
        """Ein fehlendes Programm darf einen fertigen Lauf nicht
        wegwerfen -- aber der Nachweis darf auch nicht als bestanden
        durchgehen."""
        import strukturoptimierer.validation.gmsh as gmsh_modul

        monkeypatch.setattr(gmsh_modul, "gmsh_benutzbar", lambda: "nicht gefunden")
        nachweis = nachweis_am_netz(
            aufgabe=SimpleNamespace(gitter=SimpleNamespace(h_mm=2.0)),
            konfiguration=SimpleNamespace(lager=(), kraefte=()),
            system=None,
            stl="gibt_es_nicht.stl",
            nachgiebigkeit_entwurf=1.2,
            nachgiebigkeit_voxel=1.0,
            auslastung_voxel=0.5,
        )
        assert nachweis.gelaufen is False
        assert "Gmsh" in nachweis.grund


class TestDieRandbedingungen:
    """Lager und Lasten der echten Aufgabe auf ein Tetraedernetz.

    Der Punkt, an dem der Nachweis frueher nicht weiterkam: Er rechnete
    nur mit Ebenen als Lager und Last (`Nachweisfall`), die Aufgabe hat
    aber Zylinder, Ebenen und Quader. Die Auswahlobjekte rechnen auf
    Koordinaten -- deshalb geht es doch.
    """

    def _basis(self):
        skfem = pytest.importorskip("skfem")
        from strukturoptimierer.validation.tetraeder_fe import baue_basis, quadernetz

        knoten, tetraeder = quadernetz((20.0, 10.0, 10.0), (10, 5, 5))
        assert skfem is not None
        return baue_basis(knoten, tetraeder, ordnung=2)

    def _konfiguration(self):
        from strukturoptimierer.config.lesen import AuswahlAngabe

        def ebene(punkt, normale):
            return AuswahlAngabe(
                art="ebene",
                werte={
                    "punkt_mm": np.asarray(punkt, dtype=float),
                    "normale": np.asarray(normale, dtype=float),
                },
            )

        return SimpleNamespace(
            lager=(SimpleNamespace(name="links", auswahl=ebene((0, 0, 0), (-1, 0, 0))),),
            kraefte=(
                SimpleNamespace(
                    name="rechts",
                    lastfall=1,
                    auswahl=ebene((20, 0, 0), (1, 0, 0)),
                    kraft_N=np.array([0.0, 0.0, -100.0]),
                    moment_Nmm=np.zeros(3),
                    verteilung="gleichmaessig",
                ),
            ),
        )

    def _system(self):
        from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem

        return Druckkoordinatensystem.aus_bettflaeche(
            np.zeros(3), np.array([0.0, 0.0, 1.0]), "flach"
        )

    def test_lager_und_last_finden_ihre_freiheitsgrade(self):
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz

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
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz

        basis = self._basis()
        _gesperrt, lasten = randbedingungen_am_netz(
            self._konfiguration(), self._system(), basis, toleranz_mm=2.0
        )
        summe = lasten[1].reshape(-1, 3).sum(axis=0)
        assert summe == pytest.approx([0.0, 0.0, -100.0], abs=1e-6)

    def test_eine_auswahl_neben_dem_netz_wird_gemeldet(self):
        """Und zwar als Befund ueber das Bauteil, nicht als Absturz."""
        from strukturoptimierer.config.lesen import AuswahlAngabe
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz

        k = self._konfiguration()
        k.lager = (
            SimpleNamespace(
                name="daneben",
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
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz

        k = self._konfiguration()
        k.lager = ()
        with pytest.raises(ValueError, match="kein Lager"):
            randbedingungen_am_netz(k, self._system(), self._basis(), toleranz_mm=2.0)


class TestFehlendeVergleichswerteSindKeineNullen:
    """Scheitert die Festigkeitspruefung, gibt es nichts zu vergleichen.

    Bis zum 24.10.2026 ging dafuer `0.0` in den Nachweis, und die
    Abweichung rechnete `netz / 0.0`. Das warf einen
    `ZeroDivisionError` -- nach dem ganzen Lauf, und genau in dem Fall,
    in dem der Nachweis am dringendsten gebraucht wird.
    """

    def test_ohne_voxelwert_gibt_es_keine_abweichung(self):
        from strukturoptimierer.validation.am_netz import Netznachweis

        nachweis = Netznachweis(
            nachgiebigkeit_netz=5.0, auslastung_netz=0.8, tetraeder=1, freiheitsgrade=3
        )
        assert nachweis.abweichung_nachgiebigkeit is None
        assert nachweis.abweichung_auslastung is None

    def test_eine_null_als_vergleichswert_ebenso(self):
        """Null ist kein Vergleichswert, sondern ein unmoegliches Ergebnis."""
        from strukturoptimierer.validation.am_netz import Netznachweis

        nachweis = Netznachweis(
            nachgiebigkeit_voxel=0.0,
            nachgiebigkeit_netz=5.0,
            auslastung_voxel=0.0,
            auslastung_netz=0.8,
        )
        assert nachweis.abweichung_nachgiebigkeit is None
        assert nachweis.abweichung_auslastung is None

    def test_der_satz_dazu_nennt_die_luecke(self):
        from strukturoptimierer.validation.am_netz import OHNE_VERGLEICH, Netznachweis

        text = Netznachweis(
            nachgiebigkeit_netz=5.0, auslastung_netz=0.8, tetraeder=12, freiheitsgrade=99
        ).als_text()
        assert OHNE_VERGLEICH in text
        assert "ohne Vergleich" in text
        assert "0,0" not in text and "0.0000" not in text

    def test_mit_werten_steht_die_abweichung_wieder_da(self):
        from strukturoptimierer.validation.am_netz import Netznachweis

        nachweis = Netznachweis(
            nachgiebigkeit_voxel=4.0,
            nachgiebigkeit_netz=5.0,
            auslastung_voxel=0.5,
            auslastung_netz=0.6,
        )
        assert nachweis.abweichung_nachgiebigkeit == pytest.approx(0.25)
        assert nachweis.abweichung_auslastung == pytest.approx(0.2)
        assert "+25" in nachweis.als_text()


class TestDerEntwurfIstKeinVergleichswert:
    """Drei Modelle, drei Zahlen -- und nur zwei davon sind vergleichbar."""

    def test_die_nachgiebigkeit_des_entwurfs_steht_getrennt(self):
        from strukturoptimierer.validation.am_netz import Netznachweis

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

        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz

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
