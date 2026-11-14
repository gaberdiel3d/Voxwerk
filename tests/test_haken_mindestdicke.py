"""Haken 'Mindestdicke' in den Druckereinstellungen (14.11.2026, vom Nutzer freigegeben).

Haken aus heißt: Es gibt keine Forderung des Nutzers an die Mindestdicke. Das Feld
`min_durchmesser_xy_mm` (oder Wandzahl mit Wandbreite) wird dann nicht verlangt. Der Dichtefilter
bleibt, rechnet aber mit dem kleinsten Radius, den das Gitter trägt (d_rechnen =
VOXELTEILER * Voxelkante). Übersprungen werden die Messung "zu dünn" am Netz, der Rechen- und der
Knappheitshinweis und alles, was nur aus der Mindestdicke kommt. Fehlt der Haken in einer Datei,
gilt er als an, mit Hinweis (wie bei Brücke und Support).
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest
import yaml
from test_config import KONFIGURATION, MATERIAL, schreibe
from test_ui_pruefansicht import aufgabe as pruefaufgabe

from strukturoptimierer import projekt
from strukturoptimierer.config import lies_konfiguration
from strukturoptimierer.config.bibliothek import (
    lies_maschine,
    maschine_als_daten,
    maschine_aus_daten,
    schreibe_maschine,
    vergleiche_maschine,
)
from strukturoptimierer.config.lesen import vorgabenwarnungen
from strukturoptimierer.config.profile import druckerprofil_aus_daten
from strukturoptimierer.config.schreiben import als_daten
from strukturoptimierer.core import DruckerVorgaben
from strukturoptimierer.core.problem import (
    VOXELTEILER,
    knappheitshinweis,
    rechenhinweis,
    wirksamer_mindestdurchmesser,
)
from strukturoptimierer.design.stufen import r_xy_der_aufgabe, radius_aus_mindestdurchmesser
from strukturoptimierer.urteil import BEANSTANDET, BESTANDEN, NICHT_ANGEFORDERT


def _drucker(d: float = 3.0, **kw) -> DruckerVorgaben:
    return DruckerVorgaben(0.2, 45.0, 10.0, d, **kw)


# --------------------------------------------------------------------------- #
# Kern: DruckerVorgaben und der wirksame Mindestdurchmesser
# --------------------------------------------------------------------------- #


class TestVorgaben:
    def test_voreinstellung_ist_an(self) -> None:
        d = _drucker()
        assert d.mindestdicke_aktiv is True
        assert d.geforderter_mindestdurchmesser_mm == 3.0

    def test_aus_ohne_wert_ist_kein_fehler(self) -> None:
        d = _drucker(0.0, mindestdicke_aktiv=False)
        assert d.geforderter_mindestdurchmesser_mm is None

    def test_aus_behaelt_den_eingegebenen_wert(self) -> None:
        d = _drucker(2.5, mindestdicke_aktiv=False)
        assert d.min_durchmesser_xy_mm == 2.5
        assert d.geforderter_mindestdurchmesser_mm is None

    def test_an_ohne_wert_ist_ein_fehler(self) -> None:
        with pytest.raises(ValueError, match="min_durchmesser_xy_mm"):
            _drucker(0.0)

    @pytest.mark.parametrize("wert", [-1.0, float("nan"), float("inf")])
    def test_aus_mit_unsinn_ist_ein_fehler(self, wert: float) -> None:
        with pytest.raises(ValueError, match="min_durchmesser_xy_mm"):
            _drucker(wert, mindestdicke_aktiv=False)

    def test_wandangaben_bleiben_geprueft(self) -> None:
        with pytest.raises(ValueError, match="widersprüchlich"):
            _drucker(3.0, wandzahl=2, wandbreite_mm=0.45, mindestdicke_aktiv=False)

    def test_kein_wahrheitswert_ist_ein_fehler(self) -> None:
        with pytest.raises(ValueError, match="mindestdicke_aktiv"):
            _drucker(mindestdicke_aktiv=1)  # type: ignore[arg-type]


class TestWirksamerMindestdurchmesser:
    def test_aus_gilt_die_rechenuntergrenze(self) -> None:
        w = wirksamer_mindestdurchmesser(None, 0.5)
        assert w.bindet == "aus"
        assert w.wert == pytest.approx(VOXELTEILER * 0.5)
        assert w.d_rechnen == pytest.approx(VOXELTEILER * 0.5)
        assert w.d_druck is None

    def test_filterradius_bei_aus_ist_der_der_rechenuntergrenze(self) -> None:
        # Ein eingegebener (großer) Wert zählt bei aus nicht.
        h = 0.5
        d = _drucker(10.0, mindestdicke_aktiv=False)
        erwartet = radius_aus_mindestdurchmesser(VOXELTEILER * h)
        assert r_xy_der_aufgabe(d, h) == pytest.approx(erwartet)
        assert r_xy_der_aufgabe(_drucker(10.0), h) > erwartet

    def test_keine_hinweise_aus_der_mindestdicke(self) -> None:
        assert rechenhinweis(None, 2.0) is None
        assert knappheitshinweis(None, 4.0 / 3.0) is None


class TestAufgabe:
    def test_aus_gibt_keinen_rechen_oder_knappheitshinweis(self) -> None:
        a = pruefaufgabe()
        # Voxelkante 1 mm: 1,5 mm verlangten den Rechenhinweis, 3,5 mm den Knappheitshinweis.
        for wert in (1.5, 3.5):
            an = dataclasses.replace(
                a, drucker=dataclasses.replace(a.drucker, min_durchmesser_xy_mm=wert), warnungen=()
            )
            assert any("Voxel" in w for w in an.warnungen), an.warnungen
            aus = dataclasses.replace(
                a,
                drucker=dataclasses.replace(
                    a.drucker, min_durchmesser_xy_mm=wert, mindestdicke_aktiv=False
                ),
                warnungen=(),
            )
            assert not any("Mindestdurchmesser" in w or "Druckbarkeit" in w for w in aus.warnungen)


# --------------------------------------------------------------------------- #
# Konfigurationsdatei
# --------------------------------------------------------------------------- #


@pytest.fixture
def ordner(tmp_path: Path) -> Path:
    (tmp_path / "materials").mkdir()
    (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    (tmp_path / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "bauteil.stl").write_text("", encoding="utf-8")
    return tmp_path


def _ohne_mindestdicke(d: dict) -> None:
    del d["druck"]["min_durchmesser_xy_mm"]


class TestLesen:
    def test_haken_wird_gelesen(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            d["druck"]["mindestdicke_aktiv"] = False

        k = lies_konfiguration(schreibe(ordner, aender))
        assert k.drucker.mindestdicke_aktiv is False
        assert not k.drucker.mindestdicke_haken_fehlte
        assert k.drucker.min_durchmesser_xy_mm == 3.0  # bleibt für das Wiedereinschalten

    def test_aus_ohne_mindestdicke_ist_kein_fehler(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            _ohne_mindestdicke(d)
            d["druck"]["mindestdicke_aktiv"] = False

        k = lies_konfiguration(schreibe(ordner, aender))
        assert k.drucker.mindestdicke_aktiv is False
        assert k.drucker.geforderter_mindestdurchmesser_mm is None

    def test_an_ohne_mindestdicke_ist_ein_fehler_wie_bisher(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            _ohne_mindestdicke(d)
            d["druck"]["mindestdicke_aktiv"] = True

        with pytest.raises(ValueError, match="fehlt die Mindestdicke"):
            lies_konfiguration(schreibe(ordner, aender))

    def test_aus_mit_unpositiver_mindestdicke_ist_ein_fehler(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            d["druck"]["mindestdicke_aktiv"] = False
            d["druck"]["min_durchmesser_xy_mm"] = 0

        with pytest.raises(ValueError, match="min_durchmesser_xy_mm"):
            lies_konfiguration(schreibe(ordner, aender))

    def test_fehlender_haken_gilt_als_an_mit_hinweis(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            del d["druck"]["mindestdicke_aktiv"]

        k = lies_konfiguration(schreibe(ordner, aender))
        assert k.drucker.mindestdicke_aktiv is True
        assert k.drucker.mindestdicke_haken_fehlte
        hinweise = [h for h in k.warnungen if "fehlt" in h or "fehlen" in h]
        assert len(hinweise) == 1 and "mindestdicke_aktiv" in hinweise[0]
        assert "bruecke_aktiv" not in hinweise[0]

    def test_fehlender_haken_ohne_mindestdicke_ist_ein_fehler(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            del d["druck"]["mindestdicke_aktiv"]
            _ohne_mindestdicke(d)

        with pytest.raises(ValueError, match="fehlt die Mindestdicke"):
            lies_konfiguration(schreibe(ordner, aender))

    def test_alle_drei_haken_fehlen_ein_einziger_hinweis(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            for feld in ("bruecke_aktiv", "support_aktiv", "mindestdicke_aktiv"):
                del d["druck"][feld]

        k = lies_konfiguration(schreibe(ordner, aender))
        assert k.drucker.haken_fehlten and k.drucker.mindestdicke_haken_fehlte
        hinweise = [h for h in k.warnungen if "fehlen" in h or "fehlt" in h]
        assert len(hinweise) == 1, hinweise
        for feld in ("bruecke_aktiv", "support_aktiv", "mindestdicke_aktiv"):
            assert feld in hinweise[0]

    @pytest.mark.parametrize("wert", [1, "ja", None, 0.0])
    def test_kein_wahrheitswert(self, ordner: Path, wert: object) -> None:
        def aender(d: dict) -> None:
            d["druck"]["mindestdicke_aktiv"] = wert

        with pytest.raises(ValueError, match="mindestdicke_aktiv"):
            lies_konfiguration(schreibe(ordner, aender))


class TestHinweise:
    def test_aus_nennt_die_rechenuntergrenze_und_keine_mindestdicke_hinweise(self) -> None:
        # 1,5 mm bei Voxelkante 1 mm gäbe an den Rechenhinweis, 3,5 mm den Knappheitshinweis.
        for wert in (1.5, 3.5):
            an = vorgabenwarnungen(_drucker(wert), 1.0, ())
            assert any("Voxel" in h for h in an)
            aus = vorgabenwarnungen(_drucker(wert, mindestdicke_aktiv=False), 1.0, ())
            assert not any("Druckbarkeit" in h or "knapp" in h for h in aus), aus
            ausgeschaltet = [h for h in aus if "Mindestdicke ist aus" in h]
            assert len(ausgeschaltet) == 1
            assert "3 mm" in ausgeschaltet[0]

    def test_an_gibt_keinen_aus_hinweis(self) -> None:
        assert not any("Mindestdicke ist aus" in h for h in vorgabenwarnungen(_drucker(), 1.0, ()))


class TestSchreiben:
    def test_haken_steht_immer_in_der_datei(self, ordner: Path) -> None:
        druck = als_daten(lies_konfiguration(ordner / "lauf.yaml"), ordner)["druck"]
        assert druck["mindestdicke_aktiv"] is True

    def test_rundreise_aus_ohne_wert(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            _ohne_mindestdicke(d)
            d["druck"]["mindestdicke_aktiv"] = False

        k = lies_konfiguration(schreibe(ordner, aender))
        druck = als_daten(k, ordner)["druck"]
        assert druck["mindestdicke_aktiv"] is False
        assert "min_durchmesser_xy_mm" not in druck and "wandzahl" not in druck
        (ordner / "zurueck.yaml").write_text(
            yaml.safe_dump(als_daten(k, ordner), allow_unicode=True), encoding="utf-8"
        )
        k2 = lies_konfiguration(ordner / "zurueck.yaml")
        assert k2.drucker == k.drucker

    def test_rundreise_aus_mit_wert(self, ordner: Path) -> None:
        def aender(d: dict) -> None:
            d["druck"]["mindestdicke_aktiv"] = False

        k = lies_konfiguration(schreibe(ordner, aender))
        (ordner / "zurueck.yaml").write_text(
            yaml.safe_dump(als_daten(k, ordner), allow_unicode=True), encoding="utf-8"
        )
        k2 = lies_konfiguration(ordner / "zurueck.yaml")
        assert k2.drucker.mindestdicke_aktiv is False
        assert k2.drucker.min_durchmesser_xy_mm == 3.0


class TestProfil:
    DATEN = {
        "name": "P",
        "schichthoehe_mm": 0.2,
        "ueberhangwinkel_grad": 45,
        "bruecken_laenge_mm": 10,
        "bruecke_aktiv": True,
        "support_aktiv": True,
    }

    def test_ohne_haken_wie_bisher(self) -> None:
        p = druckerprofil_aus_daten({**self.DATEN, "min_durchmesser_xy_mm": 3.0})
        assert p.vorgaben.mindestdicke_aktiv and p.vorgaben.mindestdicke_haken_fehlte

    def test_aus_ohne_mindestdicke(self) -> None:
        p = druckerprofil_aus_daten({**self.DATEN, "mindestdicke_aktiv": False})
        assert p.vorgaben.geforderter_mindestdurchmesser_mm is None
        assert not p.vorgaben.mindestdicke_haken_fehlte

    def test_an_ohne_mindestdicke_ist_ein_fehler(self) -> None:
        with pytest.raises(ValueError, match="min_durchmesser_xy_mm"):
            druckerprofil_aus_daten({**self.DATEN, "mindestdicke_aktiv": True})


class TestBibliothek:
    @pytest.fixture(autouse=True)
    def eigener_ordner(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("STRUKTUROPTIMIERER_BIBLIOTHEK", str(tmp_path / "bibliothek"))

    def test_rundreise_aus_ohne_wert(self) -> None:
        m = _drucker(0.0, mindestdicke_aktiv=False)
        daten = maschine_als_daten(m)
        assert daten["mindestdicke_aktiv"] is False and "min_durchmesser_xy_mm" not in daten
        schreibe_maschine("ohne", m)
        assert lies_maschine("ohne") == m

    def test_rundreise_aus_mit_wandfeldern(self) -> None:
        m = DruckerVorgaben(
            0.2, 45.0, 10.0, 1.8, wandzahl=2, wandbreite_mm=0.45, mindestdicke_aktiv=False
        )
        schreibe_maschine("wand", m)
        assert lies_maschine("wand") == m

    def test_fehlender_haken_gilt_als_an(self) -> None:
        daten = maschine_als_daten(_drucker())
        del daten["mindestdicke_aktiv"]
        m = maschine_aus_daten(daten, "dem Test")
        assert m.mindestdicke_aktiv and m.mindestdicke_haken_fehlte

    def test_an_ohne_mindestdicke_ist_ein_fehler(self) -> None:
        daten = maschine_als_daten(_drucker())
        del daten["min_durchmesser_xy_mm"]
        with pytest.raises(ValueError, match="min_durchmesser_xy_mm"):
            maschine_aus_daten(daten, "dem Test")

    def test_vergleich_nennt_den_haken(self) -> None:
        abw = vergleiche_maschine(_drucker(), _drucker(mindestdicke_aktiv=False))
        assert [a.feld for a in abw] == ["Mindestdicke"]
        assert abw[0].projekt == "ja" and abw[0].bibliothek == "nein"

    def test_vergleich_ohne_abweichung(self) -> None:
        assert vergleiche_maschine(_drucker(), _drucker()) == []


# --------------------------------------------------------------------------- #
# Lauf: Messung am Netz, Urteil, Berichtszeile
# --------------------------------------------------------------------------- #


class TestLauf:
    def test_duenne_stellen_werden_bei_aus_nicht_gesucht(self, monkeypatch) -> None:
        aufrufe: list[float] = []

        def zaehler(netz, **kw):
            aufrufe.append(kw["min_durchmesser_mm"])
            return "befund"

        monkeypatch.setattr(projekt, "finde_duenne_stellen", zaehler)
        monkeypatch.setattr(projekt, "geschuetzt_test", lambda a: None)
        a = pruefaufgabe()
        assert projekt._duenne_stellen(object(), a) == "befund"
        assert aufrufe == [3.0]
        aus = dataclasses.replace(
            a, drucker=dataclasses.replace(a.drucker, mindestdicke_aktiv=False)
        )
        assert projekt._duenne_stellen(object(), aus) is None
        assert aufrufe == [3.0]

    def test_mindestdicke_text_bei_aus(self) -> None:
        a = pruefaufgabe()
        aus = dataclasses.replace(
            a,
            drucker=dataclasses.replace(
                a.drucker, min_durchmesser_xy_mm=0.0, mindestdicke_aktiv=False
            ),
        )
        text = projekt._mindestdicke_text(aus)
        assert text.startswith("aus")
        assert "d_druck" not in text
        assert "3 mm" in text  # d_rechnen bei Voxelkante 1 mm
        assert "R_xy" in text

    def test_mindestdicke_text_bei_an_wie_bisher(self) -> None:
        text = projekt._mindestdicke_text(pruefaufgabe())
        assert "d_druck 3 mm" in text and "Druckbarkeit" in text


class _Gut:
    boolean = True
    in_ordnung = True
    maengel = ()
    meldungen = ()


def _urteil(duennebefund, mindestdicke_aktiv: bool):
    return projekt._gesamturteil(
        _Gut(),
        _Gut(),
        [],
        _Gut(),
        duennebefund,
        _Gut(),
        "",
        None,
        True,
        support_aktiv=True,
        mindestdicke_aktiv=mindestdicke_aktiv,
    )


class TestUrteil:
    def _schritt(self, urteil):
        return next(s for s in urteil.schritte if s.name == "mindestdicke")

    def test_aus_ist_nicht_angefordert_und_nicht_beanstandet(self) -> None:
        u = _urteil(None, mindestdicke_aktiv=False)
        assert self._schritt(u).zustand == NICHT_ANGEFORDERT
        assert all(s.zustand != BEANSTANDET for s in u.schritte)

    def test_an_wie_bisher(self) -> None:
        assert self._schritt(_urteil(_Gut(), mindestdicke_aktiv=True)).zustand == BESTANDEN

    def test_an_ohne_befund_ist_ein_programmfehler(self) -> None:
        with pytest.raises(ValueError, match="Mindestdicke"):
            _urteil(None, mindestdicke_aktiv=True)
