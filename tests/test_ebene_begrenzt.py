# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Eine Ebenenauswahl gilt nur für das angeklickte Flächenstück (24.11.2026).

Der Befund (M8-Test am Wandwinkel): Zwei „Ebenen“ als Lager sperrten 5.304 Knoten über das ganze
Bauteil, darunter 3.792 direkt am Kraftende. Eine Ebene ist unendlich; sie sperrt jede Stelle des
Bauteils, die auf ihr liegt. Der Optimierer baute einen kurzen Lastweg zu diesen unbeabsichtigten
Lagern, und die Bohrungen blieben unversorgt.

Jetzt trägt eine Ebene, die aus einem Klick entsteht, eine **Begrenzung** (ein Quader um das
angeklickte Stück), und eine gekrümmte Fläche fällt nicht mehr still auf eine unbegrenzte Ebene
zurück.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.config.lesen import AuswahlAngabe
from voxwerk.geometry_in.auswahl import Ebene, Quader


def _begrenzung(mitte, halbe_a, halbe_b, achse1=(1, 0, 0), achse2=(0, 1, 0), normale=(0, 0, 1)):
    return Quader(
        name="b",
        mittelpunkt_mm=np.array(mitte, float),
        achsen=np.array([achse1, achse2, normale], float),
        halbe_kanten_mm=np.array([halbe_a, halbe_b, 3.0]),
    )


class TestDasAuswahlobjekt:
    def test_ohne_begrenzung_ist_die_ebene_unbegrenzt_wie_bisher(self):
        e = Ebene(name="e", punkt_mm=np.zeros(3), normale=np.array([0.0, 0.0, 1.0]))
        d = e.abstand(np.array([[0.0, 0.0, 0.0], [500.0, -300.0, 0.5], [1.0, 1.0, 2.0]]))
        assert d == pytest.approx([0.0, 0.5, 2.0])

    def test_ein_punkt_auf_der_ebene_ausserhalb_der_begrenzung_zaehlt_nicht(self):
        e = Ebene(
            name="e",
            punkt_mm=np.zeros(3),
            normale=np.array([0.0, 0.0, 1.0]),
            begrenzung=_begrenzung((5.0, 5.0, 0.0), 5.0, 5.0),
        )
        d = e.abstand(np.array([[5.0, 5.0, 0.0], [35.0, 5.0, 0.0]]))
        assert d[0] == pytest.approx(0.0)
        assert np.isinf(d[1])

    def test_zwei_gleichhohe_flaechen_nur_eine_wird_getroffen(self):
        """Der Wandwinkel im Kleinen: zwei Stege mit gleich hoher Oberseite."""
        e = Ebene(
            name="steg1",
            punkt_mm=np.array([0.0, 0.0, 9.0]),
            normale=np.array([0.0, 0.0, 1.0]),
            begrenzung=_begrenzung((3.0, 7.0, 9.0), 3.0, 7.0),
        )
        steg1 = np.array([[1.0, 2.0, 9.0], [5.0, 12.0, 9.0]])
        steg2 = np.array([[19.0, 2.0, 9.0], [23.0, 12.0, 9.0]])
        assert np.all(np.isfinite(e.abstand(steg1)))
        assert np.all(np.isinf(e.abstand(steg2)))

    def test_der_abstand_zur_ebene_bleibt_innerhalb_der_begrenzung_erhalten(self):
        e = Ebene(
            name="e",
            punkt_mm=np.zeros(3),
            normale=np.array([0.0, 0.0, 1.0]),
            begrenzung=_begrenzung((0.0, 0.0, 0.0), 10.0, 10.0),
        )
        assert e.abstand(np.array([[1.0, 1.0, 1.25]]))[0] == pytest.approx(1.25)

    def test_eine_schiefe_ebene_mit_begrenzung(self):
        n = np.array([1.0, 0.0, 1.0]) / np.sqrt(2.0)
        a1 = np.array([0.0, 1.0, 0.0])
        a2 = np.cross(n, a1)
        e = Ebene(
            name="e",
            punkt_mm=np.zeros(3),
            normale=n,
            begrenzung=Quader(
                name="b",
                mittelpunkt_mm=np.zeros(3),
                achsen=np.array([a1, a2, n]),
                halbe_kanten_mm=np.array([5.0, 5.0, 3.0]),
            ),
        )
        auf_der_ebene_nah = 3.0 * a1 + 2.0 * a2
        auf_der_ebene_fern = 30.0 * a1
        d = e.abstand(np.array([auf_der_ebene_nah, auf_der_ebene_fern]))
        assert d[0] == pytest.approx(0.0, abs=1e-12)
        assert np.isinf(d[1])


class TestAuswahlAngabe:
    def test_die_begrenzung_wird_mit_der_ebene_ins_druckkoordinatensystem_gedreht(self):
        # Drehung um 90 Grad um z: x -> y
        r = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
        angabe = AuswahlAngabe(
            art="ebene",
            werte={
                "punkt_mm": np.array([0.0, 0.0, 0.0]),
                "normale": np.array([0.0, 0.0, 1.0]),
                "begrenzung": {
                    "mittelpunkt_mm": np.array([10.0, 0.0, 0.0]),
                    "achsen": np.eye(3),
                    "kanten_mm": np.array([8.0, 8.0, 6.0]),
                },
            },
        )
        e = angabe.erzeuge("e", r, np.zeros(3))
        assert e.begrenzung is not None
        assert e.begrenzung.mittelpunkt_mm == pytest.approx([0.0, 10.0, 0.0])
        assert np.isfinite(e.abstand(np.array([[0.0, 10.0, 0.0]]))[0])
        assert np.isinf(e.abstand(np.array([[10.0, 0.0, 0.0]]))[0])

    def test_ohne_begrenzung_bleibt_alles_wie_vorher(self):
        angabe = AuswahlAngabe(
            art="ebene",
            werte={"punkt_mm": np.zeros(3), "normale": np.array([0.0, 0.0, 1.0])},
        )
        assert angabe.erzeuge("e", np.eye(3), np.zeros(3)).begrenzung is None


class TestDieDatei:
    """Lesen und Schreiben der Begrenzung in der Konfigurationsdatei."""

    @staticmethod
    def _text(begrenzung: str = "") -> str:
        import yaml
        from test_aufbau import konfigurationstext

        daten = yaml.safe_load(konfigurationstext())
        ebene = {"punkt_mm": [0, 0, 0], "normale": [-1, 0, 0]}
        if begrenzung:
            ebene["begrenzung"] = yaml.safe_load(begrenzung)
        daten["lager"][0]["auswahl"] = {"ebene": ebene}
        return yaml.safe_dump(daten, allow_unicode=True)

    @staticmethod
    def _lies(tmp_path, text):
        from voxwerk.config import lies_konfiguration

        (tmp_path / "materials").mkdir(exist_ok=True)
        from test_aufbau import MATERIAL

        (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
        (tmp_path / "k.yaml").write_text(text, encoding="utf-8")
        import trimesh

        trimesh.creation.box(extents=(1, 1, 1)).export(str(tmp_path / "platte.stl"))
        return lies_konfiguration(tmp_path / "k.yaml")

    GUTE = (
        "{mittelpunkt_mm: [0, 7, 3], achsen: [[0, 1, 0], [0, 0, 1], [-1, 0, 0]], "
        "kanten_mm: [14, 6, 6]}"
    )

    def test_eine_begrenzte_ebene_wird_gelesen(self, tmp_path):
        k = self._lies(tmp_path, self._text(self.GUTE))
        w = k.lager[0].auswahl.werte
        assert w["begrenzung"]["mittelpunkt_mm"] == pytest.approx([0, 7, 3])
        assert w["begrenzung"]["achsen"].shape == (3, 3)
        assert w["begrenzung"]["kanten_mm"] == pytest.approx([14, 6, 6])

    def test_eine_unbegrenzte_ebene_wird_weiter_gelesen(self, tmp_path):
        k = self._lies(tmp_path, self._text())
        assert "begrenzung" not in k.lager[0].auswahl.werte

    def test_schreiben_und_wieder_lesen_gibt_dasselbe(self, tmp_path):
        from voxwerk.config.schreiben import schreibe_konfiguration

        k = self._lies(tmp_path, self._text(self.GUTE))
        ziel = tmp_path / "zwei" / "k.yaml"
        schreibe_konfiguration(ziel, k)
        (ziel.parent / "materials").mkdir()
        (ziel.parent / "materials" / "pruefmaterial.yaml").write_text(
            (tmp_path / "materials" / "pruefmaterial.yaml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (ziel.parent / "platte.stl").write_bytes((tmp_path / "platte.stl").read_bytes())
        from voxwerk.config import lies_konfiguration

        w = lies_konfiguration(ziel).lager[0].auswahl.werte["begrenzung"]
        assert w["kanten_mm"] == pytest.approx([14, 6, 6])
        assert w["achsen"] == pytest.approx(np.array([[0, 1, 0], [0, 0, 1], [-1, 0, 0]]))

    def test_ein_fehlendes_feld_der_begrenzung_wird_benannt(self, tmp_path):
        with pytest.raises(ValueError, match="begrenzung.*kanten_mm"):
            self._lies(
                tmp_path,
                self._text(
                    "{mittelpunkt_mm: [0, 7, 3], achsen: [[0, 1, 0], [0, 0, 1], [-1, 0, 0]]}"
                ),
            )

    def test_ein_unbekanntes_feld_der_begrenzung_wird_gemeldet(self, tmp_path):
        with pytest.raises(ValueError, match="Unbekannte Felder.*dicke"):
            self._lies(
                tmp_path,
                self._text(
                    "{mittelpunkt_mm: [0, 7, 3], achsen: [[0, 1, 0], [0, 0, 1], [-1, 0, 0]], "
                    "kanten_mm: [14, 6, 6], dicke: 3}"
                ),
            )

    def test_schiefe_achsen_werden_abgelehnt(self, tmp_path):
        with pytest.raises(ValueError, match="senkrecht"):
            self._lies(
                tmp_path,
                self._text(
                    "{mittelpunkt_mm: [0, 7, 3], achsen: [[1, 0, 0], [1, 1, 0], [0, 0, 1]], "
                    "kanten_mm: [14, 6, 6]}"
                ),
            )


class TestDerKlick:
    """Aus einem Klick wird eine begrenzte Ebene, im CAD-System gespeichert."""

    @staticmethod
    def _fund():
        from voxwerk.ui.flaechen import Ebenenfund

        return Ebenenfund(
            normale=np.array([0.0, 0.0, 1.0]),
            achse1=np.array([1.0, 0.0, 0.0]),
            achse2=np.array([0.0, 1.0, 0.0]),
            mittelpunkt_mm=np.array([10.0, 20.0, 5.0]),
            halbe_kanten_mm=np.array([4.0, 6.0]),
            abweichung_mm=0.0,
            dreiecke=2,
        )

    @staticmethod
    def _system(normale=(0.0, 0.0, 1.0)):
        from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem

        return Druckkoordinatensystem.aus_bettflaeche(
            np.zeros(3), np.array(normale, dtype=float), "lage"
        )

    def test_die_ebene_traegt_die_begrenzung_des_angeklickten_stuecks(self):
        from voxwerk.ui.klick import auswahl_aus_klick

        a = auswahl_aus_klick(
            self._system(), [10.0, 20.0, 5.0], [0.0, 0.0, 1.0], art="lager", fund=self._fund()
        )
        b = a.werte["begrenzung"]
        assert b["mittelpunkt_mm"] == pytest.approx([10.0, 20.0, 5.0])
        # Rand: das Stück plus ein Rand, damit die Knoten am Rand mitgenommen werden
        assert b["kanten_mm"][0] > 8.0 and b["kanten_mm"][1] > 12.0
        assert b["kanten_mm"][0] < 8.0 + 2 * 3.0 and b["kanten_mm"][1] < 12.0 + 2 * 3.0
        assert np.allclose(b["achsen"] @ b["achsen"].T, np.eye(3))

    def test_ohne_fund_gibt_es_keine_unbegrenzte_ebene_mehr(self):
        """Eine gekrümmte Fläche (Kegel, Verrundung) ist weder Ebene noch Bohrung."""
        from voxwerk.ui.klick import auswahl_aus_klick

        with pytest.raises(ValueError, match="gekrümmt|keine ebene Fläche"):
            auswahl_aus_klick(
                self._system(), [10.0, 20.0, 5.0], [0.0, 0.0, 1.0], art="lager", fund=None
            )

    def test_die_symmetrie_und_die_bettflaeche_brauchen_weiter_nur_punkt_und_normale(self):
        """Eine Symmetrieebene ist unendlich gemeint; sie bleibt ohne Begrenzung."""
        from voxwerk.ui.klick import auswahl_aus_klick

        a = auswahl_aus_klick(
            self._system(), [10.0, 20.0, 5.0], [0.0, 0.0, 1.0], art="ebene", fund=None
        )
        assert "begrenzung" not in a.werte

    def test_im_gedrehten_system_stimmt_die_begrenzung_nach_dem_erzeugen_wieder(self):
        """Die Lage im Druckkoordinatensystem: Der Fund steht dort, das Ergebnis muss passen."""
        from voxwerk.ui.klick import auswahl_aus_klick

        system = self._system(normale=(0.0, 1.0, 0.0))
        fund = self._fund()  # im Druck-System gegeben
        a = auswahl_aus_klick(system, [10.0, 20.0, 5.0], [0.0, 0.0, 1.0], art="lager", fund=fund)
        e = a.erzeuge("e", system.drehmatrix, system.punkt_hin(np.zeros(3)))
        assert np.isfinite(e.abstand(np.array([[10.0, 20.0, 5.0]]))[0])
        assert np.isinf(e.abstand(np.array([[60.0, 20.0, 5.0]]))[0])
