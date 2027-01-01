# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Klick auf eine vorhandene Definition öffnet das Fenster wie beim Anlegen (Nutzer, 16.11.2026).

Ist kein Markiermodus an, bearbeitet ein Klick auf ein Lager, eine Kraft oder einen geschützten
Bereich diese Definition: Das Fenster zeigt, was beim Anlegen eingestellt wurde (Name, Betrag,
Richtung, Offset, Seite); die Änderung gilt danach in der Konfiguration. Was das Fenster nicht
kann (Druck, Moment, Federlager), geht in die Liste.

Die Treffersuche steht in `test_bearbeiten_unter_klick.py`. Offscreen-Qt wie
`test_ui_strg_auswahl.py`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh

qt = pytest.importorskip("PySide6.QtWidgets", reason="PySide6 ist nicht installiert")


@pytest.fixture(scope="module")
def anwendung():
    yield qt.QApplication.instance() or qt.QApplication([])


@pytest.fixture
def fenster(anwendung):
    from voxwerk.ui.qt.fenster import Hauptfenster

    f = Hauptfenster()
    yield f
    f.close()


@pytest.fixture
def mit_bauteil(fenster, tmp_path: Path, monkeypatch):
    netz = trimesh.creation.box(extents=(60.0, 20.0, 10.0))
    netz.apply_translation([30.0, 10.0, 5.0])
    pfad = tmp_path / "bauteil.stl"
    netz.export(pfad)
    monkeypatch.setattr(
        qt.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(pfad), ""))
    )
    monkeypatch.setattr(
        qt.QInputDialog,
        "getItem",
        staticmethod(
            lambda _e, _t, _x, items, *a, **k: ("mm" if "mm" in items else items[0], True)
        ),
    )
    fenster._neu_aus_modell()
    return fenster


OBEN = (np.array([30.0, 10.0, 10.0]), np.array([0.0, 0.0, 1.0]))
RECHTS = (np.array([60.0, 10.0, 5.0]), np.array([1.0, 0.0, 0.0]))
LINKS = (np.array([0.0, 10.0, 5.0]), np.array([-1.0, 0.0, 0.0]))
UNTEN = (np.array([30.0, 10.0, 0.0]), np.array([0.0, 0.0, -1.0]))


class _Neu:
    """Ersetzt `MarkierDialog` beim **Anlegen**: nimmt an, Werte einstellbar."""

    name_ = "last"
    offset = 0.0

    def __init__(self, art, vorschlag, fund=None, eltern=None, einheiten=None, anzahl=1, **_):
        self._art = art

    def exec(self):
        return qt.QDialog.DialogCode.Accepted

    def name(self):
        return _Neu.name_

    def lastfall(self):
        return 1

    def gegenanteil(self):
        return None

    def zusatzfelder(self):
        return {}

    def richtungen(self):
        return ("x", "y", "z")

    def betrag_N(self):
        return 100.0 if self._art == "kraft" else None

    def richtung(self):
        return np.array([0.0, 0.0, -1.0]) if self._art == "kraft" else None

    def drehung_grad(self, stelle=0):
        return None

    def verlaengerung(self):
        return (0.0, 0.0)

    def offset_mm(self):
        return _Neu.offset

    def seite(self):
        return "beidseitig"

    def unterart(self):
        return self._art


class _Bearbeiten:
    """Ersetzt `MarkierDialog` beim **Bearbeiten**: merkt sich, womit er aufging."""

    gesehen: list[dict] = []
    antwort: dict = {}
    abbrechen = False

    def __init__(
        self,
        art,
        vorschlag,
        fund=None,
        eltern=None,
        einheiten=None,
        anzahl=1,
        vorbelegung=None,
        nach_cad=None,
        unterart=None,
        rahmen=None,
    ):
        _Bearbeiten.gesehen.append(
            {
                "art": art,
                "name": vorschlag,
                "fund": fund,
                "vorbelegung": vorbelegung,
                "unterart": unterart,
            }
        )
        self._vor = vorbelegung
        self._vorschlag = vorschlag
        self._rahmen = rahmen

    def exec(self):
        if _Bearbeiten.abbrechen:
            return qt.QDialog.DialogCode.Rejected
        return qt.QDialog.DialogCode.Accepted

    def name(self):
        return _Bearbeiten.antwort.get("name", self._vorschlag)

    def lastfall(self):
        return _Bearbeiten.antwort.get("lastfall", self._rahmen.lastfall)

    def gegenanteil(self):
        return None

    def zusatzfelder(self):
        return _Bearbeiten.antwort.get("grenzen", self._vor.zusatz)

    def richtungen(self):
        return _Bearbeiten.antwort.get("richtungen", self._vor.richtungen)

    def _werte(self):
        return _Bearbeiten.antwort.get("werte", self._vor.werte)

    def druck_MPa(self):
        return self._werte()[0]

    def torsion_Nmm(self):
        return self._werte()[0]

    def moment_Nmm(self):
        return np.array(self._werte())

    def steifigkeit_N_mm(self):
        return np.array(self._werte())

    def betrag_N(self):
        return _Bearbeiten.antwort.get("betrag", self._vor.betrag_N)

    def richtung(self):
        return np.asarray(_Bearbeiten.antwort.get("richtung", self._vor.richtung), float)

    def drehung_grad(self, stelle=0):
        return None

    def verlaengerung(self):
        return (0.0, 0.0)

    def offset_mm(self):
        return _Bearbeiten.antwort.get("offset", self._vor.offset_mm)

    def seite(self):
        return _Bearbeiten.antwort.get("seite", self._vor.seite)

    def unterart(self):
        return self._vor and "bearbeiten"


@pytest.fixture(autouse=True)
def _dialoge(monkeypatch):
    import voxwerk.ui.qt.fenster as modul

    _Neu.name_, _Neu.offset = "last", 0.0
    _Bearbeiten.gesehen, _Bearbeiten.antwort, _Bearbeiten.abbrechen = [], {}, False
    monkeypatch.setattr(
        modul,
        "MarkierDialog",
        lambda *a, **k: (_Bearbeiten if k.get("vorbelegung") is not None else _Neu)(*a, **k),
    )


def _klicke(fenster, monkeypatch, treffer, *, strg: bool = False) -> None:
    monkeypatch.setattr(type(fenster), "_picke", lambda _s: treffer)
    monkeypatch.setattr(type(fenster), "_strg_gedrueckt", lambda _s: strg)
    fenster._angeklickt()


def _lege_an(fenster, monkeypatch, modus: str, klick, *, offset: float = 0.0, name="last"):
    """Legt eine Definition wie der Nutzer an und übernimmt sie in die Konfiguration."""
    _Neu.name_, _Neu.offset = name, offset
    getattr(fenster, f"_markiermodus_{modus}")()
    _klicke(fenster, monkeypatch, klick)
    getattr(fenster, f"_markiermodus_{modus}")()  # Modus wieder aus
    assert fenster._markierung == "aus"
    fenster.konfiguration = fenster.aktuelle_konfiguration()
    fenster._neue.clear()


class TestKlickOeffnetDasFenster:
    def test_klick_auf_eine_kraft_oeffnet_das_fenster_mit_den_gespeicherten_werten(
        self, mit_bauteil, monkeypatch
    ):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, offset=2.0)
        _klicke(f, monkeypatch, OBEN)
        (gesehen,) = _Bearbeiten.gesehen
        v = gesehen["vorbelegung"]
        assert gesehen["art"] == "kraft" and gesehen["name"] == "last"
        assert v.betrag_N == pytest.approx(100.0)
        assert np.allclose(v.richtung, [0.0, 0.0, -1.0])
        assert v.offset_mm == pytest.approx(2.0) and v.seite == "beidseitig"
        assert v.offset_aenderbar

    def test_ein_klick_auf_nichts_oeffnet_nichts(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN)
        _klicke(f, monkeypatch, UNTEN)
        assert _Bearbeiten.gesehen == []

    def test_ein_klick_im_markiermodus_bearbeitet_nichts(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN)
        f._markiermodus_lager()
        _klicke(f, monkeypatch, OBEN)
        assert _Bearbeiten.gesehen == []
        assert len(f.aktuelle_konfiguration().lager) == 1  # er hat angelegt

    def test_noch_nicht_uebernommene_markierungen_sind_bearbeitbar(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _Neu.name_ = "frisch"
        f._markiermodus_lager()
        _klicke(f, monkeypatch, OBEN)
        f._markiermodus_lager()
        assert f._neue  # noch nicht in der Konfiguration
        _klicke(f, monkeypatch, OBEN)
        assert _Bearbeiten.gesehen and _Bearbeiten.gesehen[0]["name"] == "frisch"

    def test_ohne_bauteil_passiert_nichts(self, fenster, monkeypatch):
        _klicke(fenster, monkeypatch, OBEN)
        assert _Bearbeiten.gesehen == []


class TestAendern:
    def test_betrag_und_richtung_werden_uebernommen(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN)
        _Bearbeiten.antwort = {"betrag": 250.0, "richtung": [1.0, 0.0, 0.0]}
        _klicke(f, monkeypatch, OBEN)
        (kraft,) = f.konfiguration.kraefte
        assert np.allclose(kraft.kraft_N, [250.0, 0.0, 0.0])
        assert kraft.lastfall == 1 and len(kraft.auswahlen) == 1
        assert f._veraltet

    def test_die_eigenen_grenzen_werden_uebernommen(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, offset=2.0)
        grenzen = {
            "verschiebung_mm": 0.3,
            "verschiebung_richtung": "kraft",
            "verdrehung_grad": 0.5,
        }
        _Bearbeiten.antwort = {"grenzen": grenzen}
        _klicke(f, monkeypatch, OBEN)
        (kraft,) = f.konfiguration.kraefte
        assert {n: getattr(kraft, n) for n in grenzen} == grenzen
        _klicke(f, monkeypatch, OBEN)
        assert _Bearbeiten.gesehen[-1]["vorbelegung"].zusatz.items() >= grenzen.items()

    def test_umbenennen_nimmt_die_zone_mit(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, offset=2.0)
        assert [z.name for z in f.konfiguration.geschuetzt] == ["last - Schutzbereich"]
        _Bearbeiten.antwort = {"name": "druckplatte"}
        _klicke(f, monkeypatch, OBEN)
        assert [k.name for k in f.konfiguration.kraefte] == ["druckplatte"]
        assert [z.name for z in f.konfiguration.geschuetzt] == ["druckplatte - Schutzbereich"]

    def test_ein_neuer_offset_baut_die_zone_neu(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, offset=2.0)
        _Bearbeiten.antwort = {"offset": 3.0}
        _klicke(f, monkeypatch, OBEN)
        (zone,) = f.konfiguration.geschuetzt
        assert zone.auswahl.werte["kanten_mm"][2] == pytest.approx(6.0)  # symmetrisch: 2 x Offset

    def test_eine_andere_seite_verschiebt_die_zone(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, offset=2.0)
        _Bearbeiten.antwort = {"seite": "ins Bauteil"}
        _klicke(f, monkeypatch, OBEN)
        (zone,) = f.konfiguration.geschuetzt
        assert zone.auswahl.werte["kanten_mm"][2] == pytest.approx(2.0)
        assert zone.auswahl.werte["mittelpunkt_mm"][2] == pytest.approx(9.0)

    def test_ohne_aenderung_bleibt_die_zone_genau_wie_sie_war(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, offset=2.0)
        vorher = f.konfiguration.geschuetzt[0]
        _klicke(f, monkeypatch, OBEN)
        assert f.konfiguration.geschuetzt[0] == vorher or (
            f.konfiguration.geschuetzt[0].auswahl is vorher.auswahl
        )

    def test_offset_null_nimmt_die_zone_weg(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "lager", OBEN, offset=2.0)
        _Bearbeiten.antwort = {"offset": 0.0}
        _klicke(f, monkeypatch, OBEN)
        assert f.konfiguration.geschuetzt == ()
        assert len(f.konfiguration.lager) == 1

    def test_ein_offset_bei_einem_lager_ohne_zone_legt_sie_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "lager", OBEN)
        assert f.konfiguration.geschuetzt == ()
        _Bearbeiten.antwort = {"offset": 1.5}
        _klicke(f, monkeypatch, OBEN)
        (zone,) = f.konfiguration.geschuetzt
        assert zone.name == "last - Schutzbereich"
        assert zone.auswahl.werte["kanten_mm"][2] == pytest.approx(3.0)

    def test_abbrechen_aendert_nichts(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, offset=2.0)
        vorher, veraltet = f.konfiguration, f._veraltet
        _Bearbeiten.antwort = {"betrag": 999.0, "name": "anders"}
        _Bearbeiten.abbrechen = True
        _klicke(f, monkeypatch, OBEN)
        assert f.konfiguration is vorher and f._veraltet == veraltet

    def test_ein_doppelter_name_wird_gemeldet_und_nichts_geaendert(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, name="eins")
        _lege_an(f, monkeypatch, "kraft", RECHTS, name="zwei")
        meldungen: list[str] = []
        monkeypatch.setattr(
            qt.QMessageBox,
            "warning",
            staticmethod(lambda _e, _t, text, *a, **k: meldungen.append(text)),
        )
        vorher = f.konfiguration
        _Bearbeiten.antwort = {"name": "zwei"}
        _klicke(f, monkeypatch, OBEN)
        assert meldungen and f.konfiguration == vorher

    def test_ein_geschuetzter_bereich_ohne_lager_wird_bearbeitet(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "geschuetzt", OBEN, offset=2.0, name="rand")
        _Bearbeiten.antwort = {"offset": 4.0}
        _klicke(f, monkeypatch, OBEN)
        (zone,) = f.konfiguration.geschuetzt
        assert zone.name == "rand"
        assert zone.auswahl.werte["kanten_mm"][2] == pytest.approx(8.0)
        assert _Bearbeiten.gesehen[0]["art"] == "geschuetzt"


class TestMehrereStellen:
    def _zwei(self, f, monkeypatch):
        _Neu.name_, _Neu.offset = "paar", 1.5
        f._markiermodus_kraft()
        _klicke(f, monkeypatch, OBEN, strg=True)
        _klicke(f, monkeypatch, RECHTS)
        f._markiermodus_kraft()
        f.konfiguration = f.aktuelle_konfiguration()
        f._neue.clear()

    def test_der_offset_gilt_fuer_alle_zonen(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        self._zwei(f, monkeypatch)
        assert [z.name for z in f.konfiguration.geschuetzt] == [
            "paar - Schutzbereich 1",
            "paar - Schutzbereich 2",
        ]
        vorher = [z.auswahl.werte["mittelpunkt_mm"] for z in f.konfiguration.geschuetzt]
        _Bearbeiten.antwort = {"offset": 3.0}
        _klicke(f, monkeypatch, OBEN)
        vor = _Bearbeiten.gesehen[0]["vorbelegung"]
        assert vor.offset_aenderbar and vor.offset_mm == pytest.approx(1.5)
        for zone, mitte in zip(f.konfiguration.geschuetzt, vorher, strict=True):
            assert zone.auswahl.werte["kanten_mm"][2] == pytest.approx(6.0)
            np.testing.assert_allclose(zone.auswahl.werte["mittelpunkt_mm"], mitte, atol=1e-6)

    def test_verschiedene_zonen_sperren_den_offset(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        self._zwei(f, monkeypatch)
        _Bearbeiten.antwort = {"offset": 4.0}
        f._bearbeite_aus_liste("geschuetzt", "paar - Schutzbereich 2")  # einzeln geht es
        dicken = [z.auswahl.werte["kanten_mm"][2] for z in f.konfiguration.geschuetzt]
        assert dicken == pytest.approx([3.0, 8.0])
        _Bearbeiten.antwort = {}
        _klicke(f, monkeypatch, OBEN)
        assert not _Bearbeiten.gesehen[-1]["vorbelegung"].offset_aenderbar

    def test_ohne_zonen_legt_ein_offset_je_stelle_eine_an(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        self._zwei(f, monkeypatch)
        _Bearbeiten.antwort = {"offset": 0.0}
        f._bearbeite_aus_liste("kraft", "paar")
        assert f.konfiguration.geschuetzt == ()
        _Bearbeiten.antwort = {"offset": 2.0}
        f._bearbeite_aus_liste("kraft", "paar")
        assert [z.name for z in f.konfiguration.geschuetzt] == [
            "paar - Schutzbereich 1",
            "paar - Schutzbereich 2",
        ]

    def test_umbenennen_nimmt_alle_zonen_mit(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        self._zwei(f, monkeypatch)
        _Bearbeiten.antwort = {"name": "beide"}
        _klicke(f, monkeypatch, RECHTS)
        assert [z.name for z in f.konfiguration.geschuetzt] == [
            "beide - Schutzbereich 1",
            "beide - Schutzbereich 2",
        ]
        (kraft,) = f.konfiguration.kraefte
        assert kraft.name == "beide" and len(kraft.auswahlen) == 2

    def test_die_gesamtkraft_bleibt_auf_beide_verteilt(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        self._zwei(f, monkeypatch)
        _Bearbeiten.antwort = {"betrag": 40.0, "richtung": [0.0, 0.0, -1.0]}
        _klicke(f, monkeypatch, OBEN)
        (kraft,) = f.konfiguration.kraefte
        assert np.allclose(kraft.kraft_N, [0.0, 0.0, -40.0]) and len(kraft.auswahlen) == 2


class TestAusDerListe:
    """Nutzer, 27.12.2026: Ein Klick in der Projektübersicht öffnet das Fenster vom Festlegen."""

    @pytest.mark.parametrize("seite", ["beidseitig", "ins Bauteil", "nach außen"])
    def test_dieselben_werte_wie_beim_klick_am_bauteil(self, mit_bauteil, monkeypatch, seite):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN, offset=2.0)
        _Bearbeiten.antwort = {"seite": seite}
        _klicke(f, monkeypatch, OBEN)
        _Bearbeiten.antwort = {}
        _klicke(f, monkeypatch, OBEN)
        f._bearbeite_aus_liste("kraft", "last")
        f._bearbeite_aus_liste("geschuetzt", "last - Schutzbereich")
        _, klick, liste, zone = _Bearbeiten.gesehen
        assert liste["vorbelegung"] == klick["vorbelegung"]
        assert klick["vorbelegung"].seite == seite and liste["fund"] is not None
        assert (zone["vorbelegung"].offset_mm, zone["vorbelegung"].seite) == (
            pytest.approx(2.0),
            seite,
        )

    def test_aendern_und_abbrechen(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN)
        _Bearbeiten.abbrechen = True
        vorher = f.konfiguration
        f._bearbeite_aus_liste("kraft", "last")
        assert f.konfiguration is vorher
        _Bearbeiten.abbrechen, _Bearbeiten.antwort = False, {"betrag": 40.0, "lastfall": 1}
        f._bearbeite_aus_liste("kraft", "last")
        assert np.allclose(f.konfiguration.kraefte[0].kraft_N, [0.0, 0.0, -40.0])
        assert f._geaendert and f._veraltet

    def test_ein_offener_markiermodus_geht_aus(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN)
        f._markiermodus_lager()
        f._bearbeite_aus_liste("kraft", "last")
        assert f._markierung == "aus" and len(_Bearbeiten.gesehen) == 1

    def test_solange_ein_fenster_offen_ist_kommt_kein_zweites(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN)
        f._markierbild = object()
        try:
            f._bearbeite_aus_liste("kraft", "last")
        finally:
            f._markierbild = None
        assert _Bearbeiten.gesehen == []

    def test_das_zusaetzliche_moment_einer_kraft(self, mit_bauteil, monkeypatch):
        from dataclasses import replace

        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN)
        kraft = replace(f.konfiguration.kraefte[0], moment_Nmm=np.array([1.0, 2.0, 3.0]))
        f.konfiguration = replace(f.konfiguration, kraefte=(kraft,))
        _Bearbeiten.antwort = {"werte": (1.0, 5.0, 3.0)}
        f._bearbeite_aus_liste("kraft", "last")
        assert _Bearbeiten.gesehen[0]["vorbelegung"].werte == (1.0, 2.0, 3.0)
        np.testing.assert_allclose(f.konfiguration.kraefte[0].moment_Nmm, [1.0, 5.0, 3.0])


class TestMehrereTreffer:
    def test_bei_zwei_definitionen_wird_gefragt_welche(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "lager", OBEN, name="fest")
        _lege_an(f, monkeypatch, "kraft", OBEN, name="last")
        fragen: list[list[str]] = []

        def waehle(_eltern, _titel, _text, eintraege, *a, **k):
            fragen.append(list(eintraege))
            return eintraege[1], True

        monkeypatch.setattr(qt.QInputDialog, "getItem", staticmethod(waehle))
        _klicke(f, monkeypatch, OBEN)
        assert len(fragen[0]) == 2
        assert _Bearbeiten.gesehen[0]["art"] == "kraft"  # der zweite Eintrag

    def test_ein_abgebrochene_wahl_oeffnet_nichts(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "lager", OBEN, name="fest")
        _lege_an(f, monkeypatch, "kraft", OBEN, name="last")
        monkeypatch.setattr(qt.QInputDialog, "getItem", staticmethod(lambda *a, **k: ("", False)))
        _klicke(f, monkeypatch, OBEN)
        assert _Bearbeiten.gesehen == []


class TestJedeLastart:
    """Bis zum 21.12.2026 öffneten Druck, Moment und Federlager die große Liste."""

    @pytest.mark.parametrize("last", ["druck", "moment", "feder"])
    def test_ein_klick_oeffnet_denselben_dialog_mit_den_werten(
        self, mit_bauteil, monkeypatch, last
    ):
        from dataclasses import replace

        f = mit_bauteil
        if last == "feder":
            _lege_an(f, monkeypatch, "lager", OBEN, name="fe")
            lager = f.konfiguration.lager[0]
            from voxwerk.config.lesen import FederAngabe

            feder = FederAngabe(
                name="fe", auswahl=lager.auswahl, steifigkeit_N_mm=np.array([0.0, 0.0, 5.0])
            )
            f.konfiguration = replace(f.konfiguration, lager=(), federn=(feder,))
        else:
            _lege_an(f, monkeypatch, "kraft", OBEN)
            _lege_an(f, monkeypatch, "kraft", LINKS, name="zweite")
            kraft, zweite = f.konfiguration.kraefte
            kraft = replace(
                kraft,
                kraft_N=np.zeros(3),
                druck_MPa=2.0 if last == "druck" else None,
                moment_Nmm=np.array([0.0, 50.0, 0.0]) if last == "moment" else np.zeros(3),
            )
            f.konfiguration = replace(f.konfiguration, kraefte=(kraft, zweite))
        werte = {"druck": (2.0,), "moment": (0.0, 50.0, 0.0), "feder": (0.0, 0.0, 5.0)}[last]
        _Bearbeiten.antwort = {"werte": tuple(2.0 * w for w in werte), "lastfall": 2}
        _klicke(f, monkeypatch, OBEN)
        (gesehen,) = _Bearbeiten.gesehen
        assert gesehen["unterart"] == last and gesehen["vorbelegung"].werte == werte
        k = f.konfiguration
        if last == "feder":
            np.testing.assert_allclose(k.federn[0].steifigkeit_N_mm, [0.0, 0.0, 10.0])
            return
        assert k.kraefte[0].lastfall == 2
        if last == "druck":
            assert k.kraefte[0].druck_MPa == 4.0 and not np.any(k.kraefte[0].moment_Nmm)
        else:
            np.testing.assert_allclose(k.kraefte[0].moment_Nmm, [0.0, 100.0, 0.0])

    def test_mehrere_lasten_in_einem_eintrag_oeffnen_die_liste(self, mit_bauteil, monkeypatch):
        from dataclasses import replace

        f = mit_bauteil
        _lege_an(f, monkeypatch, "kraft", OBEN)
        kraft = replace(
            f.konfiguration.kraefte[0],
            kraft_N=np.zeros(3),
            druck_MPa=2.0,
            moment_Nmm=np.array([0.0, 50.0, 0.0]),
        )
        f.konfiguration = replace(f.konfiguration, kraefte=(kraft,))
        geoeffnet: list[bool] = []
        monkeypatch.setattr(type(f), "_lasten_bearbeiten", lambda _s: geoeffnet.append(True))
        _klicke(f, monkeypatch, OBEN)
        assert geoeffnet == [True] and _Bearbeiten.gesehen == []

    def test_die_richtungen_eines_lagers(self, mit_bauteil, monkeypatch):
        f = mit_bauteil
        _lege_an(f, monkeypatch, "lager", OBEN)
        _Bearbeiten.antwort = {"richtungen": ("z",)}
        _klicke(f, monkeypatch, OBEN)
        assert f.konfiguration.lager[0].richtungen == ("z",)


class TestDerEchteDialog:
    @staticmethod
    def _vor(**kw):
        from voxwerk.ui.qt.markierdialog import Vorbelegung

        werte = {
            "betrag_N": 120.0,
            "richtung": (0.0, 0.0, -1.0),
            "offset_mm": 2.0,
            "seite": "beidseitig",
        }
        werte.update(kw)
        return Vorbelegung(**werte)

    @staticmethod
    def _ebenenfund():
        from voxwerk.ui.flaechen import Ebenenfund

        return Ebenenfund(
            normale=np.array([0.0, 0.0, 1.0]),
            achse1=np.array([1.0, 0.0, 0.0]),
            achse2=np.array([0.0, 1.0, 0.0]),
            mittelpunkt_mm=np.array([30.0, 10.0, 10.0]),
            halbe_kanten_mm=np.array([30.0, 10.0]),
            abweichung_mm=0.0,
            dreiecke=2,
        )

    def test_die_felder_zeigen_die_gespeicherten_werte(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("kraft", "last", self._ebenenfund(), vorbelegung=self._vor(offset_mm=2.5))
        assert d.name() == "last"
        assert d.betrag_N() == pytest.approx(120.0)
        assert np.allclose(d.richtung(), [0.0, 0.0, -1.0])
        assert d.offset_mm() == pytest.approx(2.5)
        assert d.seite() == "beidseitig" and d.unterart() == "kraft"

    def test_beim_bearbeiten_gibt_es_keine_wahl_der_art(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("kraft", "last", self._ebenenfund(), vorbelegung=self._vor())
        assert d.unterart() == "kraft"

    def test_eine_einseitige_zone_zeigt_die_richtung(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog(
            "lager", "fest", self._ebenenfund(), vorbelegung=self._vor(seite="nach außen")
        )
        assert d.seite() == "nach außen" and not d._symmetrisch.isChecked()
        d._richtung_knopf.click()
        assert d.seite() == "ins Bauteil"

    def test_nicht_aenderbarer_offset_ist_gesperrt(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("kraft", "last", None, vorbelegung=self._vor(offset_aenderbar=False))
        assert not d._offset.isEnabled() and "einzeln" in d._offset.toolTip()

    def test_eine_kraft_mit_moment_zeigt_auch_das_moment(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("kraft", "last", None, vorbelegung=self._vor(werte=(1.0, 2.0, 3.0)))
        np.testing.assert_allclose(d.moment_Nmm(), [1.0, 2.0, 3.0])
        assert MarkierDialog("kraft", "last", None, vorbelegung=self._vor()).moment_Nmm() is None

    def test_das_fenster_sagt_dass_es_bearbeitet(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog("kraft", "last", None, vorbelegung=self._vor())
        assert "bearbeit" in d.windowTitle().lower()

    def test_ein_geschuetzter_bereich_braucht_weiter_einen_offset(self, anwendung):
        from voxwerk.ui.qt.markierdialog import MarkierDialog

        d = MarkierDialog(
            "geschuetzt",
            "rand",
            self._ebenenfund(),
            vorbelegung=self._vor(betrag_N=None, richtung=None),
        )
        assert d.betrag_N() is None and d.richtung() is None
        assert d.offset_mm() == pytest.approx(2.0)


def test_bei_einer_senkung_zeigt_der_dialog_die_wand_senkrecht_zur_flaeche(anwendung):
    """Vereinbart mit dem Nutzer (26.11.2026): Der Offset ist radial (Loft); der Dialog sagt, wie
    dick die Wand senkrecht zur Senkung ist, und folgt dem Feld."""
    from voxwerk.ui.flaechen import Kegelfund
    from voxwerk.ui.qt.markierdialog import MarkierDialog

    fund = Kegelfund(
        achse=np.array([0.0, 0.0, 1.0]),
        mittelpunkt_mm=np.zeros(3),
        radius_anfang_mm=2.0,
        radius_ende_mm=4.0,
        laenge_mm=2.0,
        loch=True,
        abweichung_mm=0.0,
        dreiecke=96,
    )
    d = MarkierDialog("geschuetzt", "senkung", fund)
    d._offset.setze_intern(1.0)
    assert "0,71" in d._wandhinweis.text() or "0.71" in d._wandhinweis.text()
    d._offset.setze_intern(2.0)
    assert "1,41" in d._wandhinweis.text() or "1.41" in d._wandhinweis.text()
