# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Welche Definition liegt unter einem Klick? (Nutzer, 16.11.2026: Klick bearbeitet Vorhandenes.)

Qt-frei: `ui/bearbeiten.py` entscheidet nur, **welche** Lager, Kräfte oder geschützten Bereiche der
Klickpunkt trifft und welches Maß (Offset, Seite) eine zugehörige Zone hat. Das Fenster dazu
steht in `test_ui_bearbeiten.py`.

Das Bauteil der Tests: Quader 60 x 20 x 10 mm, Oberseite bei z = 10, Druckkoordinatensystem =
CAD (Einheitsdrehung).
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from voxwerk.config.lesen import (
    AuswahlAngabe,
    GeschuetztAngabe,
    KraftAngabe,
    LagerAngabe,
)
from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem
from voxwerk.ui.bearbeiten import Treffer, finde_unter_klick, zonen_zu, zonenmass

SYSTEM = Druckkoordinatensystem.aus_bettflaeche([0.0, 0.0, 0.0], [0.0, 0.0, 1.0])
H = 1.0
OBEN = (np.array([30.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
RECHTS = (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0]))
LINKS = (np.array([0.0, 10.0, 5.0]), np.array([-1.0, 0.0, 0.0]))


def _ebene(punkt, normale) -> AuswahlAngabe:
    return AuswahlAngabe(
        art="ebene",
        werte={"punkt_mm": np.array(punkt, float), "normale": np.array(normale, float)},
    )


def _quader(mitte, kanten) -> AuswahlAngabe:
    return AuswahlAngabe(
        art="quader",
        werte={
            "mittelpunkt_mm": np.array(mitte, float),
            "achsen": np.eye(3),
            "kanten_mm": np.array(kanten, float),
        },
    )


def _lager(name, auswahl) -> LagerAngabe:
    return LagerAngabe(name=name, auswahl=auswahl)


def _kraft(name, auswahl) -> KraftAngabe:
    return KraftAngabe(
        name=name,
        lastfall=1,
        auswahl=auswahl,
        kraft_N=np.array([0.0, 0.0, -100.0]),
        moment_Nmm=np.zeros(3),
    )


def _konfig(lager=(), kraefte=(), geschuetzt=(), federn=()) -> SimpleNamespace:
    return SimpleNamespace(
        lager=tuple(lager),
        kraefte=tuple(kraefte),
        geschuetzt=tuple(geschuetzt),
        federn=tuple(federn),
    )


def _finde(konfig, klick, h=H):
    ort, normale = klick
    return finde_unter_klick(SYSTEM, konfig, ort, normale, h)


class TestZonenZu:
    def test_eine_zone_heisst_name_zone_bei_mehreren_mit_nummer(self):
        namen = ("a_zone", "a_zone1", "a_zone2", "b_zone", "a_zonen", "a_1", "xa_zone")
        assert zonen_zu("a", namen) == ("a_zone", "a_zone1", "a_zone2")

    def test_ohne_zone_ist_es_leer(self):
        assert zonen_zu("a", ("b_zone",)) == ()


class TestFindeUnterKlick:
    def test_ein_klick_auf_die_lagerflaeche_trifft_das_lager(self):
        konfig = _konfig(lager=[_lager("fest", _ebene([30, 10, 10], [0, 0, 1]))])
        assert _finde(konfig, OBEN) == [Treffer("lager", "fest")]

    def test_ein_klick_woanders_trifft_nichts(self):
        konfig = _konfig(lager=[_lager("fest", _ebene([30, 10, 10], [0, 0, 1]))])
        assert _finde(konfig, RECHTS) == []

    def test_kraft_und_lager_auf_verschiedenen_flaechen_werden_unterschieden(self):
        konfig = _konfig(
            lager=[_lager("fest", _ebene([0, 10, 5], [-1, 0, 0]))],
            kraefte=[_kraft("last", _ebene([60, 10, 5], [1, 0, 0]))],
        )
        assert _finde(konfig, LINKS) == [Treffer("lager", "fest")]
        assert _finde(konfig, RECHTS) == [Treffer("kraft", "last")]

    def test_liegen_zwei_definitionen_auf_der_flaeche_kommen_beide_in_die_wahl(self):
        konfig = _konfig(
            lager=[_lager("fest", _ebene([30, 10, 10], [0, 0, 1]))],
            kraefte=[_kraft("last", _ebene([30, 10, 10], [0, 0, 1]))],
        )
        assert [t.art for t in _finde(konfig, OBEN)] == ["lager", "kraft"]

    def test_bei_mehreren_auswahlen_genuegt_eine(self):
        lager = LagerAngabe(
            name="zwei",
            auswahl=_ebene([0, 10, 5], [-1, 0, 0]),
            weitere_auswahlen=(_ebene([60, 10, 5], [1, 0, 0]),),
        )
        konfig = _konfig(lager=[lager])
        assert _finde(konfig, LINKS) == [Treffer("lager", "zwei")]
        assert _finde(konfig, RECHTS) == [Treffer("lager", "zwei")]
        assert _finde(konfig, OBEN) == []

    def test_die_zone_eines_lagers_gehoert_zum_lager(self):
        konfig = _konfig(
            lager=[_lager("fest", _ebene([30, 10, 10], [0, 0, 1]))],
            geschuetzt=[
                GeschuetztAngabe("fest_zone", _quader([30, 10, 10], [60, 20, 4])),
            ],
        )
        (treffer,) = _finde(konfig, OBEN)
        assert treffer == Treffer("lager", "fest", ("fest_zone",))

    def test_ein_klick_nur_in_der_zone_findet_deren_lager(self):
        # Das Lager sitzt oben; geklickt wird an der Seite, wo nur die Zone (3 mm) hinreicht.
        konfig = _konfig(
            lager=[_lager("fest", _ebene([30, 10, 10], [0, 0, 1]))],
            geschuetzt=[GeschuetztAngabe("fest_zone", _quader([30, 10, 10], [60, 20, 8]))],
        )
        rechts_oben = (np.array([60.0, 10.0, 8.0]), np.array([1.0, 0.0, 0.0]))
        (treffer,) = _finde(konfig, rechts_oben)
        assert treffer.art == "lager" and treffer.name == "fest"

    def test_ein_eigenstaendiger_geschuetzter_bereich_wird_gefunden(self):
        konfig = _konfig(
            geschuetzt=[GeschuetztAngabe("rand", _quader([30, 10, 8], [60, 20, 4]))],
        )
        assert _finde(konfig, OBEN) == [Treffer("geschuetzt", "rand")]
        assert _finde(konfig, LINKS) == []

    def test_federlager_kommen_als_feder(self):
        from voxwerk.config.lesen import FederAngabe

        feder = FederAngabe(
            name="fe",
            auswahl=_ebene([30, 10, 10], [0, 0, 1]),
            steifigkeit_N_mm=np.array([0.0, 0.0, 5.0]),
        )
        assert _finde(_konfig(federn=[feder]), OBEN) == [Treffer("feder", "fe")]

    def test_eine_auswahl_die_sich_nicht_bauen_laesst_wird_uebergangen(self):
        kaputt = AuswahlAngabe(art="markerdatei", werte={"datei": "gibt_es_nicht.stl"})
        konfig = _konfig(
            lager=[_lager("kaputt", kaputt), _lager("fest", _ebene([30, 10, 10], [0, 0, 1]))]
        )
        assert _finde(konfig, OBEN) == [Treffer("lager", "fest")]


class TestZonenmass:
    def test_symmetrische_zone_auf_der_flaeche(self):
        # Offset 2 symmetrisch: 4 mm dick, Mitte auf der Fläche.
        zone = _quader([30, 10, 10], [60, 20, 4])
        assert zonenmass(SYSTEM, zone, *OBEN) == (pytest.approx(2.0), "beidseitig")

    def test_einseitig_ins_bauteil(self):
        zone = _quader([30, 10, 8.5], [60, 20, 3])
        assert zonenmass(SYSTEM, zone, *OBEN) == (pytest.approx(3.0), "ins Bauteil")

    def test_einseitig_nach_aussen(self):
        zone = _quader([30, 10, 11.5], [60, 20, 3])
        assert zonenmass(SYSTEM, zone, *OBEN) == (pytest.approx(3.0), "nach außen")

    def test_die_wandung_um_eine_bohrung(self):
        zone = AuswahlAngabe(
            art="hohlzylinder",
            werte={
                "mittelpunkt_mm": np.array([30.0, 10.0, 5.0]),
                "achse": np.array([0.0, 0.0, 1.0]),
                "innen_radius_mm": 4.0,
                "aussen_radius_mm": 7.0,
                "laenge_mm": 10.0,
            },
        )
        assert zonenmass(SYSTEM, zone, *OBEN) == (pytest.approx(3.0), "beidseitig")

    def test_eine_form_ohne_mass_gibt_none(self):
        zone = AuswahlAngabe(art="markerdatei", werte={"datei": "x.stl"})
        assert zonenmass(SYSTEM, zone, *OBEN) is None

    def test_im_gedrehten_system_stimmt_die_seite_noch(self):
        # Bauteil auf der Seite liegend: CAD-x wird zu Druck-z.
        system = Druckkoordinatensystem.aus_bettflaeche([0.0, 0.0, 0.0], [1.0, 0.0, 0.0])
        ort = system.punkt_hin(np.array([0.0, 10.0, 5.0]))
        normale = system.richtung_hin(np.array([-1.0, 0.0, 0.0]))
        # CAD: Zone ins Bauteil (+x) von der Fläche x = 0, 3 mm dick.
        zone = _quader([1.5, 10, 5], [3, 20, 10])
        zone.werte["achsen"] = np.array([[0, 1, 0], [0, 0, 1], [1, 0, 0]], float)
        zone.werte["kanten_mm"] = np.array([20.0, 10.0, 3.0])
        assert zonenmass(system, zone, ort, normale) == (pytest.approx(3.0), "ins Bauteil")


def test_der_offset_einer_senkungsschale_wird_zurueckgelesen():
    from voxwerk.config.lesen import AuswahlAngabe, GeschuetztAngabe

    schale = AuswahlAngabe(
        art="hohlkegel",
        werte={
            "mittelpunkt_mm": np.array([0.0, 0.0, -1.0]),
            "achse": np.array([0.0, 0.0, 1.0]),
            "innen_radius_anfang_mm": 2.0,
            "innen_radius_ende_mm": 4.0,
            "aussen_radius_anfang_mm": 3.0,
            "aussen_radius_ende_mm": 5.0,
            "laenge_mm": 2.0,
        },
    )
    zone = GeschuetztAngabe("s", schale)
    assert zonenmass(SYSTEM, zone.auswahl, *OBEN) == (pytest.approx(1.0), "beidseitig")
