# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bolzenlager (Nutzer, 12.12.2026, Weg A): Konfiguration und Aufbau.

Ein Lager mit `richtungen: [radial, axial]` (oder `tangential`) auf einer Bohrung sperrt diese
Richtungen zur Bohrungsachse; die Drehung um den Bolzen bleibt frei. Geprüft an der Platte mit zwei
Bohrungen aus `test_aufbau.py`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

trimesh = pytest.importorskip("trimesh")

from test_aufbau import (  # noqa: E402
    LOCH_LINKS,
    LOCH_RADIUS,
    LOCH_RECHTS,
    MATERIAL,
    PLATTE,
    baue_platte,
    konfigurationstext,
)

from voxwerk.config import lies_konfiguration  # noqa: E402
from voxwerk.config.schreiben import schreibe_konfiguration  # noqa: E402
from voxwerk.fem.operator import FEOperator, simp_skalierung  # noqa: E402
from voxwerk.geometry_in.aufbau import baue_aufgabe  # noqa: E402
from voxwerk.material import steifigkeit  # noqa: E402
from voxwerk.validation.vollraumspeicher import schluessel_vollraum  # noqa: E402


def _loch(mitte, name: str, richtungen=None) -> dict:
    eintrag = {
        "name": name,
        "auswahl": {
            "zylinder": {
                "mittelpunkt_mm": [*mitte, PLATTE[2] / 2],
                "achse": [0, 0, 1],
                "radius_mm": LOCH_RADIUS,
                "laenge_mm": PLATTE[2],
            }
        },
    }
    if richtungen is not None:
        eintrag["richtungen"] = list(richtungen)
    return eintrag


KRAFT_STIRN = [
    {
        "name": "last_stirn",
        "lastfall": 1,
        "auswahl": {
            "ebene": {"punkt_mm": [PLATTE[0], 0, 0], "normale": [1, 0, 0]},
        },
        "kraft_N": [0, -80, 0],
    }
]


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    ordner = tmp_path_factory.mktemp("bolzen")
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    baue_platte().export(str(ordner / "platte.stl"))
    return ordner


def _konfiguration(ordner: Path, lager: list[dict], **weitere):
    pfad = ordner / f"lauf_{abs(hash(repr((lager, weitere))))}.yaml"
    pfad.write_text(
        konfigurationstext(lager=lager, kraefte=KRAFT_STIRN, geschuetzt=[], **weitere),
        encoding="utf-8",
    )
    return lies_konfiguration(pfad)


ZWEI_BOLZEN = [
    _loch(LOCH_LINKS, "bolzen_links", ("radial", "axial")),
    _loch(LOCH_RECHTS, "bolzen_rechts", ("radial", "axial")),
]


class TestKonfiguration:
    def test_bolzenrichtungen_werden_gelesen(self, ordner):
        k = _konfiguration(ordner, ZWEI_BOLZEN)
        assert [g.richtungen for g in k.lager] == [("radial", "axial")] * 2
        assert all(g.ist_bolzenlager for g in k.lager)

    def test_reihenfolge_wird_festgelegt(self, ordner):
        k = _konfiguration(
            ordner,
            [
                _loch(LOCH_LINKS, "a", ("tangential", "radial")),
                _loch(LOCH_RECHTS, "b", ("axial", "radial")),
            ],
        )
        assert k.lager[0].richtungen == ("radial", "tangential")
        assert k.lager[1].richtungen == ("radial", "axial")

    def test_gemischte_richtungen_werden_abgewiesen(self, ordner):
        with pytest.raises(ValueError, match="mischt x, y, z"):
            _konfiguration(ordner, [_loch(LOCH_LINKS, "a", ("radial", "z"))])

    def test_unbekannte_richtung_nennt_die_bolzenrichtungen(self, ordner):
        with pytest.raises(ValueError, match="'radial', 'axial', 'tangential'"):
            _konfiguration(ordner, [_loch(LOCH_LINKS, "a", ("quer",))])

    def test_bolzenlager_braucht_eine_bohrung(self, ordner):
        lager = [
            {
                "name": "flaeche",
                "auswahl": {"ebene": {"punkt_mm": [0, 0, 0], "normale": [1, 0, 0]}},
                "richtungen": ["radial"],
            }
        ]
        with pytest.raises(ValueError, match="braucht Bohrungen"):
            _konfiguration(ordner, lager)

    def test_schreiben_und_wieder_lesen(self, ordner, tmp_path):
        k = _konfiguration(ordner, ZWEI_BOLZEN)
        ziel = schreibe_konfiguration(tmp_path / "kopie.yaml", k)
        daten = yaml.safe_load(ziel.read_text(encoding="utf-8"))
        assert daten["lager"][0]["richtungen"] == ["radial", "axial"]


class TestAufbau:
    def test_zwei_bolzen_ergeben_schraege_sperren(self, ordner):
        aufbau = baue_aufgabe(_konfiguration(ordner, ZWEI_BOLZEN))
        aufgabe = aufbau.aufgabe
        assert aufgabe.gesperrte_dofs.size == 0
        knoten, q = aufgabe.schraeg
        assert knoten.size > 20
        # Rang 2 (radial + axial), die Achse z ist gesperrt
        assert np.allclose(np.trace(q, axis1=1, axis2=2), 2.0)
        assert np.allclose(q[:, 2, 2], 1.0)
        # Frei bleibt die Tangente: senkrecht zu Achse und Radius zur nächsten Bohrung.
        xyz = aufgabe.gitter.knotenkoordinaten()[knoten]
        mitten = aufbau.system.punkt_hin(np.array([[*LOCH_LINKS, 0.0], [*LOCH_RECHTS, 0.0]]))
        naechste = mitten[np.argmin(np.abs(xyz[:, None, 0] - mitten[None, :, 0]), axis=1)]
        radial = xyz - naechste
        radial[:, 2] = 0.0
        tangential = np.cross([0.0, 0.0, 1.0], radial)
        assert (
            np.abs(np.einsum("mij,mj->mi", q, tangential)).max() < 1e-9 * np.abs(tangential).max()
        )
        assert np.allclose(np.einsum("mij,mj->mi", q, radial), radial)

    def test_drehbar_ist_nachgiebiger_als_fest(self, ordner):
        """Dieselben Bohrungen fest gelagert halten steifer als mit Bolzen."""
        bolzen = baue_aufgabe(_konfiguration(ordner, ZWEI_BOLZEN)).aufgabe
        fest = baue_aufgabe(
            _konfiguration(
                ordner,
                [_loch(LOCH_LINKS, "fest_links"), _loch(LOCH_RECHTS, "fest_rechts")],
            )
        ).aufgabe
        c = []
        for a in (bolzen, fest):
            op = FEOperator(
                a.gitter,
                steifigkeit(a.material.steifigkeit),
                a.gesperrte_dofs,
                aktiv=~a.zonen.leer,
                schraeg=a.schraeg,
            )
            s = simp_skalierung(np.ones(a.gitter.nel))
            f = a.lastfaelle[0].kraft_N
            c.append(float(f @ op.loese(s, f, verfahren="direkt")))
        assert c[0] > 1.05 * c[1]

    def test_ein_bolzen_allein_laesst_die_drehung_frei(self, ordner):
        with pytest.raises(ValueError, match="frei bewegen: um die Achse"):
            baue_aufgabe(_konfiguration(ordner, [ZWEI_BOLZEN[0]]))

    def test_ohne_axial_gleitet_das_bauteil(self, ordner):
        lager = [
            _loch(LOCH_LINKS, "a", ("radial",)),
            _loch(LOCH_RECHTS, "b", ("radial",)),
        ]
        with pytest.raises(ValueError, match="frei bewegen: entlang"):
            baue_aufgabe(_konfiguration(ordner, lager))

    def test_ein_bolzen_und_ein_festes_lager_genuegen(self, ordner):
        lager = [ZWEI_BOLZEN[0], _loch(LOCH_RECHTS, "fest_rechts", ("y",))]
        aufgabe = baue_aufgabe(_konfiguration(ordner, lager)).aufgabe
        assert aufgabe.gesperrte_dofs.size and aufgabe.schraeg is not None

    def test_schwerkraft_mit_bolzen(self, ordner):
        k = _konfiguration(
            ordner,
            ZWEI_BOLZEN,
            schwerkraft={"richtung": [0, -1, 0], "lastfall": 1},
        )
        aufgabe = baue_aufgabe(k).aufgabe
        from voxwerk.fem.schraeg import gesperrter_anteil

        f = aufgabe.lastfaelle[0].kraft_N
        assert np.abs(gesperrter_anteil(f, aufgabe.schraeg)).max() < 1e-12 * np.abs(f).max()

    def test_der_schluessel_des_vollraums_kennt_die_bolzen(self, ordner):
        bolzen = baue_aufgabe(_konfiguration(ordner, ZWEI_BOLZEN)).aufgabe
        nur_radial_axial_links_tangential = baue_aufgabe(
            _konfiguration(
                ordner,
                [
                    _loch(LOCH_LINKS, "bolzen_links", ("radial", "axial", "tangential")),
                    ZWEI_BOLZEN[1],
                ],
            )
        ).aufgabe
        assert schluessel_vollraum(bolzen) != schluessel_vollraum(nur_radial_axial_links_tangential)


class TestOberflaeche:
    """Die Liste der Lasten nimmt Bolzenrichtungen nur auf Bohrungen an."""

    @staticmethod
    def _zeile(auswahl, richtungen):
        from voxwerk.config.lesen import LagerAngabe
        from voxwerk.ui.lasten import Zeile

        lager = LagerAngabe(name="b", auswahl=auswahl)
        return Zeile(art="lager", name="b", beschreibung="", quelle=lager, richtungen=richtungen)

    def test_auf_der_bohrung_in_fester_reihenfolge(self):
        from test_ui_lasten import zylinder

        from voxwerk.ui.lasten import _richtungen_aus_zeile

        zeile = self._zeile(zylinder(), ("tangential", "radial"))
        assert zeile.ist_bohrungslager
        assert _richtungen_aus_zeile(zeile, "b") == ("radial", "tangential")

    def test_auf_einer_ebene_nicht_und_gemischt_nicht(self):
        from test_ui_lasten import zylinder
        from test_ui_lasten_arten import ebene

        from voxwerk.ui.lasten import _richtungen_aus_zeile

        with pytest.raises(ValueError, match="ausschließlich Bohrungen"):
            _richtungen_aus_zeile(self._zeile(ebene(), ("radial",)), "b")
        with pytest.raises(ValueError, match="mischt"):
            _richtungen_aus_zeile(self._zeile(zylinder(), ("x", "radial")), "b")


class TestInselnAmBolzen:
    """Die Festigkeitsprüfung behält nur Teile, die alle Starrkörperbewegungen sperren."""

    @staticmethod
    def _haelt(richtungen, mitten):
        """Ein Quader 6 x 2 x 2 mm, je Mitte eine Bohrung mit Achse in x an der Stirnfläche."""
        from voxwerk.core import Gitter
        from voxwerk.fem.schraeg import bolzenprojektoren
        from voxwerk.strength.zusammenhang import _haelt_alle_bewegungen, _stuetzrichtungen

        g = Gitter(6, 2, 2, 1.0)
        xyz = g.knotenkoordinaten()
        achse = np.array([1.0, 0.0, 0.0])
        knoten, qs = [], []
        for mitte in map(np.asarray, mitten):
            abstand = np.linalg.norm(xyz[:, 1:] - mitte[1:], axis=1)
            k = np.flatnonzero(np.isclose(xyz[:, 0], mitte[0]) & (abstand > 1e-9))
            knoten.append(k)
            qs.append(bolzenprojektoren(xyz[k], mitte, achse, richtungen, 1.0))
        stuetz = _stuetzrichtungen(
            np.empty(0, dtype=np.int64), (np.concatenate(knoten), np.concatenate(qs))
        )
        return _haelt_alle_bewegungen(g.elementknoten(), *stuetz, xyz)

    def test_eine_bohrung_ohne_tangential_ist_ein_gelenk(self):
        assert not self._haelt(("radial", "axial"), [(0.0, 1.0, 1.0)])

    def test_zwei_bohrungen_auf_einer_achse_sind_ein_scharnier(self):
        assert not self._haelt(("radial", "axial"), [(0.0, 1.0, 1.0), (6.0, 1.0, 1.0)])

    def test_mit_tangential_oder_versetzter_zweiter_achse_haelt_es(self):
        assert self._haelt(("radial", "axial", "tangential"), [(0.0, 1.0, 1.0)])
        assert self._haelt(("radial", "axial"), [(0.0, 1.0, 1.0), (6.0, 0.5, 1.0)])


ZWEI_LASTFAELLE = [
    KRAFT_STIRN[0],
    {**KRAFT_STIRN[0], "name": "last_hoch", "lastfall": 2, "kraft_N": [0, 80, 0]},
]


def _kontaktaufgabe(ordner, kraefte=None):
    pfad = ordner / f"kontakt_{len(kraefte or [])}.yaml"
    pfad.write_text(
        konfigurationstext(lager=ZWEI_BOLZEN, kraefte=kraefte or KRAFT_STIRN, geschuetzt=[]),
        encoding="utf-8",
    )
    return baue_aufgabe(lies_konfiguration(pfad))


class TestKontakt:
    """Weg B (`fem/kontakt.py`): radial hält der Bolzen nur auf Druck."""

    def test_die_aufgabe_kennt_die_radiale_richtung(self, ordner):
        aufbau = _kontaktaufgabe(ordner)
        kontakt = aufbau.aufgabe.bolzenkontakt
        assert kontakt is not None and kontakt.einseitig.all()
        xyz = aufbau.aufgabe.gitter.knotenkoordinaten()[kontakt.knoten]
        mitten = aufbau.system.punkt_hin(np.array([[*LOCH_LINKS, 0.0], [*LOCH_RECHTS, 0.0]]))
        naechste = mitten[np.argmin(np.abs(xyz[:, None, 0] - mitten[None, :, 0]), axis=1)]
        nach_aussen = np.einsum("mi,mi->m", kontakt.radial[:, :2], (xyz - naechste)[:, :2])
        assert np.all(nach_aussen > 0) and np.allclose(kontakt.radial[:, 2], 0.0)

    def test_ohne_radial_kein_kontakt(self, ordner):
        lager = [
            _loch(m, n, ("axial", "tangential")) for m, n in ((LOCH_LINKS, "a"), (LOCH_RECHTS, "b"))
        ]
        aufgabe = baue_aufgabe(_konfiguration(ordner, lager)).aufgabe
        assert aufgabe.schraeg is not None and aufgabe.bolzenkontakt is None

    def test_loesung_erfuellt_die_kontaktbedingungen(self, ordner):
        a = _kontaktaufgabe(ordner).aufgabe
        kontakt = a.bolzenkontakt
        argumente = dict(aktiv=~a.zonen.leer, schraeg=a.schraeg)
        c = steifigkeit(a.material.steifigkeit)
        mit = FEOperator(a.gitter, c, a.gesperrte_dofs, kontakt=kontakt, **argumente)
        ohne = FEOperator(a.gitter, c, a.gesperrte_dofs, **argumente)
        s = simp_skalierung(np.ones(a.gitter.nel))
        f = a.lastfaelle[0].kraft_N
        u = mit.loese(s, f, verfahren="direkt")
        an = mit.kontaktmenge(0)
        assert 0 < an.sum() < an.size
        r = (mit.reaktionskraefte(s, u) - f).reshape(-1, 3)[kontakt.knoten]
        druck = np.einsum("mi,mi->m", r, kontakt.radial)
        abstand = np.einsum("mi,mi->m", u.reshape(-1, 3)[kontakt.knoten], kontakt.radial)
        assert druck[an].min() >= -1e-6 * np.abs(druck).max()
        assert abstand[~an].min() >= -1e-6 * np.abs(u).max()
        assert f @ u > f @ ohne.loese(s, f, verfahren="direkt")
        # Ein zweiter Aufruf beginnt bei der gemerkten Menge und kommt zum selben Ergebnis.
        assert np.allclose(
            mit.loese(s, f, verfahren="direkt"), u, rtol=0, atol=1e-12 * np.abs(u).max()
        )

    def test_mit_werkstoff_teilt_das_kontaktgedaechtnis_nicht(self, ordner):
        """16.12.2026: Die flache Kopie teilte das Gedächtnis; die Prüfung des vollen
        Entwurfsraums überschrieb so die Kontaktmenge des optimierten Teils."""
        a = _kontaktaufgabe(ordner).aufgabe
        c = steifigkeit(a.material.steifigkeit)
        vorlage = FEOperator(
            a.gitter,
            c,
            a.gesperrte_dofs,
            kontakt=a.bolzenkontakt,
            aktiv=~a.zonen.leer,
            schraeg=a.schraeg,
        )
        s = simp_skalierung(np.ones(a.gitter.nel))
        vorlage.loese(s, a.lastfaelle[0].kraft_N, verfahren="direkt")
        gemerkt = vorlage.kontaktmenge(0)
        kopie = vorlage.mit_werkstoff(0.5 * c)
        assert np.array_equal(kopie.kontaktmenge(0), gemerkt)  # beginnt bei der Vorlage
        kopie.merke_kontaktmenge(0, ~gemerkt)
        assert np.array_equal(vorlage.kontaktmenge(0), gemerkt)
        assert vorlage.kontakt_zugrest() == 0.0

    def test_jede_stufe_beginnt_bei_der_menge_der_vorigen(self, ordner, monkeypatch):
        """16.12.2026: Jede Stufe begann bei der Menge der Vorlage; am U-Halter je Stufe 10
        Lösungen, obwohl die vorige die fast gleiche Menge gerade gefunden hatte."""
        import voxwerk.fem.operator as operator_modul
        from voxwerk.strength.pruefung import STUFEN, pruefe_festigkeit

        a = _kontaktaufgabe(ordner, ZWEI_LASTFAELLE).aufgabe
        vorlage = FEOperator(
            a.gitter,
            steifigkeit(a.material.steifigkeit),
            a.gesperrte_dofs,
            kontakt=a.bolzenkontakt,
            aktiv=~a.zonen.leer,
            schraeg=a.schraeg,
        )
        aufrufe = []
        original = operator_modul.gleiche_aus

        def gleiche_aus(kontakt, loese, anliegend=None, *args, **kwargs):
            ergebnis = original(kontakt, loese, anliegend, *args, **kwargs)
            aufrufe.append((None if anliegend is None else anliegend.copy(), ergebnis))
            return ergebnis

        monkeypatch.setattr(operator_modul, "gleiche_aus", gleiche_aus)
        pruefe_festigkeit(a, np.ones(a.gitter.nel), verfahren="direkt", vorlage=vorlage)
        faelle = len(a.lastfaelle)
        assert len(aufrufe) == len(STUFEN) * faelle
        for i in range(faelle, len(aufrufe)):
            anfang, _ = aufrufe[i]
            assert np.array_equal(anfang, aufrufe[i - faelle][1].anliegend)
        assert vorlage.kontaktmenge(0) is None

    def test_festigkeit_nennt_ihre_kontaktmengen_und_laesst_die_vorlage(self, ordner):
        from voxwerk.strength.pruefung import ENTSCHEIDENDE_STUFE, pruefe_festigkeit

        a = _kontaktaufgabe(ordner, ZWEI_LASTFAELLE).aufgabe
        c = steifigkeit(a.material.steifigkeit)
        vorlage = FEOperator(
            a.gitter,
            c,
            a.gesperrte_dofs,
            kontakt=a.bolzenkontakt,
            aktiv=~a.zonen.leer,
            schraeg=a.schraeg,
        )
        pruefung = pruefe_festigkeit(a, np.ones(a.gitter.nel), verfahren="direkt", vorlage=vorlage)
        assert vorlage.kontaktmenge(0) is None and vorlage.kontaktmenge(1) is None
        mengen = pruefung.kontaktmengen
        assert sorted(mengen) == sorted(f.nummer for f in a.lastfaelle)
        unten, oben = (mengen[f.nummer] for f in a.lastfaelle)
        assert 0 < unten.sum() < unten.size and not np.array_equal(unten, oben)
        # Die Mengen sind die der entscheidenden Stufe: Mit ihr als Anfang steht der Kontakt sofort.
        werkstoff = a.material.mit_streuung(ENTSCHEIDENDE_STUFE)
        op = FEOperator(
            a.gitter,
            steifigkeit(werkstoff.steifigkeit),
            a.gesperrte_dofs,
            kontakt=a.bolzenkontakt,
            aktiv=~a.zonen.leer,
            schraeg=a.schraeg,
        )
        op.merke_kontaktmenge(0, unten)
        op.loese(simp_skalierung(np.ones(a.gitter.nel)), a.lastfaelle[0].kraft_N, "direkt")
        assert np.array_equal(op.kontaktmenge(0), unten)

    def test_ohne_kontakt_keine_kontaktmengen(self, ordner):
        from voxwerk.strength.pruefung import pruefe_festigkeit

        lager = [_loch(m, n) for m, n in ((LOCH_LINKS, "a"), (LOCH_RECHTS, "b"))]
        a = baue_aufgabe(_konfiguration(ordner, lager)).aufgabe
        pruefung = pruefe_festigkeit(a, np.ones(a.gitter.nel), verfahren="direkt")
        assert pruefung.kontaktmengen is None and pruefung.kontakt_zugrest == 0.0

    def test_zwei_lastfaelle_zwei_kontaktseiten(self, ordner):
        from voxwerk.optimize.lauf import baue_funktionale

        a = _kontaktaufgabe(ordner, ZWEI_LASTFAELLE).aufgabe
        f = baue_funktionale(a, verfahren="direkt")
        x = np.full(a.zonen.n_aktiv, 0.6)
        for _ in range(12):
            f.auswerten(x, strafexponent=3.0)
        unten, oben = f.kontaktmengen
        assert not np.array_equal(unten, oben)
        y = a.gitter.knotenkoordinaten()[a.bolzenkontakt.knoten, 1]
        # Zug nach unten: Der Bolzen trägt an der oberen Wand; nach oben an der unteren.
        assert y[unten].mean() > y[oben].mean()

    @pytest.mark.parametrize("mit_festigkeit", [False, True])
    def test_gradient_bei_fester_kontaktmenge(self, ordner, mit_festigkeit):
        from voxwerk.optimize.lauf import baue_funktionale

        a = _kontaktaufgabe(ordner, ZWEI_LASTFAELLE).aufgabe
        f = baue_funktionale(a, verfahren="direkt", mit_festigkeit=mit_festigkeit)
        rng = np.random.default_rng(3)
        x = rng.uniform(0.4, 0.8, a.zonen.n_aktiv)
        for _ in range(4):  # die Mengen ein paar Schritte nachführen lassen
            f.auswerten(x, strafexponent=3.0)
        assert not all(m.all() for m in f.kontaktmengen)
        werte = f.auswerten(x, strafexponent=3.0, nachfuehren=False)
        h = 1e-6
        for k in rng.choice(a.zonen.n_aktiv, 5, replace=False):
            auf, ab = x.copy(), x.copy()
            auf[k] += h
            ab[k] -= h
            wa = f.auswerten(auf, 3.0, nachfuehren=False)
            wb = f.auswerten(ab, 3.0, nachfuehren=False)
            numerisch = (wa.nachgiebigkeit - wb.nachgiebigkeit) / (2 * h)
            assert werte.d_nachgiebigkeit[k] == pytest.approx(numerisch, rel=1e-4, abs=1e-9)
            for i, d in enumerate(werte.d_festigkeit):
                num = (wa.festigkeit[i].wert - wb.festigkeit[i].wert) / (2 * h)
                assert d[k] == pytest.approx(num, rel=1e-4, abs=1e-9)


class TestAnfangAmNetz:
    """Woher der Bolzenkontakt am Netz seinen Anfang nimmt (16.12.2026)."""

    def test_der_anfang_kommt_aus_den_mengen_je_lastfallnummer(self, ordner):
        from voxwerk.projekt import _kontakt_anfang

        a = _kontaktaufgabe(ordner, ZWEI_LASTFAELLE).aufgabe
        n = a.bolzenkontakt.knoten.size
        mengen = {f.nummer: np.arange(n) % (i + 2) == 0 for i, f in enumerate(a.lastfaelle)}
        anfang = _kontakt_anfang(a, mengen)
        punkte = a.gitter.knotenkoordinaten()[a.bolzenkontakt.knoten]
        assert sorted(anfang) == sorted(mengen)
        for nummer, (xyz, menge) in anfang.items():
            np.testing.assert_array_equal(xyz, punkte)
            np.testing.assert_array_equal(menge, mengen[nummer])
        assert _kontakt_anfang(a, None) is None

    def test_das_original_beginnt_bei_der_menge_des_vollen_raums(self, ordner, monkeypatch):
        from voxwerk import projekt
        from voxwerk.validation import vollraumspeicher
        from voxwerk.validation.am_netz import Netznachweis

        pfad = ordner / "original_anfang.yaml"
        pfad.write_text(
            konfigurationstext(lager=ZWEI_BOLZEN, kraefte=KRAFT_STIRN, geschuetzt=[]),
            encoding="utf-8",
        )
        a = baue_aufgabe(lies_konfiguration(pfad)).aufgabe
        menge = np.arange(a.bolzenkontakt.knoten.size) % 3 == 0
        nummer = a.lastfaelle[0].nummer
        vollraumspeicher.speichere_vollraum(
            vollraumspeicher.schluessel_vollraum(a), kontaktmengen={nummer: menge}
        )
        gesehen = []

        def ersatz(*args, spannungsfeld=None, **kwargs):
            gesehen.append(kwargs.get("kontakt_anfang"))
            spannungsfeld.update(
                knoten=np.eye(4, 3), tetraeder=np.array([[0, 1, 2, 3]]), werte=np.ones(1)
            )
            return Netznachweis(
                nachgiebigkeit_netz=1.0,
                auslastung_netz=0.1,
                tetraeder=1,
                freiheitsgrade=12,
                elementgroesse_mm=2.0,
                sekunden=0.1,
            )

        monkeypatch.setattr(projekt, "nachweis_am_netz", ersatz)
        projekt.rechne_original_spannung(pfad, melde=lambda _z: None)
        assert len(gesehen) == 1 and sorted(gesehen[0]) == [nummer]
        np.testing.assert_array_equal(gesehen[0][nummer][1], menge)
