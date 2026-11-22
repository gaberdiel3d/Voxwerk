# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Gesamtanalyse aller Lastarten (Nutzer, 13.11.2026): Fehler an den Übergängen finden.

Die Einzeltests (`test_torsion`, `test_fernkraft`, `test_druck_last`, `test_schwerkraft`,
`test_fliehkraft`, `test_kraeftepaar`, ...) prüfen je eine Art. Hier geht es um das, was zwischen
den Arten und zwischen den Koordinatensystemen schiefgehen kann:

* **Lage-Invarianz.** Dasselbe Bauteil mit denselben CAD-Angaben (Lager mit Richtungen, Federlager,
  Kraft auf zwei Flächen mit Moment und Fernkraft, Druck, Torsion, Schwerkraft, Fliehkraft) in drei
  Bettlagen. Bei isotropem Werkstoff und achsparalleler Lage ist das Gitter dasselbe, nur die Achsen
  sind vertauscht. Summe der Kräfte und Momente (in CAD gelesen) und die Nachgiebigkeit je Lastfall
  müssen gleich sein. Ein vergessenes Drehen von Moment, Achse, Angriffspunkt, Richtung oder
  Federrichtung zeigt sich hier.
* **Addierbarkeit.** Jede Last zusätzlich zu einer Grundlast ergibt dieselbe Differenz, ob allein
  oder zusammen mit den anderen. Eine Art, die eine andere überschreibt, fällt auf.
* **Voxel gegen Netz.** Dieselben Angaben liefern am Tetraedernetz dieselbe Gesamtkraft und, bis auf
  die Diskretisierung der Fläche, dasselbe Moment.
* **Lastfall-Trennung.** Eine Last wirkt nur in ihrem Lastfall.
* **Widersprüche** in den Angaben werden mit einer Meldung abgewiesen.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

LAENGE, BREITE, HOEHE = 60.0, 20.0, 10.0
VOXEL = 1.0
E_MODUL = 3500.0
QUER = 0.3
# Isotrop: Dann haengt die Steifigkeit nicht von der Druckrichtung ab, und die Nachgiebigkeit muss
# in jeder Lage gleich sein.
SCHUB = E_MODUL / (2 * (1 + QUER))
MATERIAL = f"""
name: Pruefmaterial
steifigkeit: {{E1_MPa: {E_MODUL}, E3_MPa: {E_MODUL}, nu12: {QUER}, nu13: {QUER}, G13_MPa: {SCHUB}}}
festigkeit: {{Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""


def _ebene(punkt, normale):
    return {"ebene": {"punkt_mm": list(punkt), "normale": list(normale)}}


def _zylinder(mitte, achse, radius, laenge):
    return {
        "zylinder": {
            "mittelpunkt_mm": list(mitte),
            "achse": list(achse),
            "radius_mm": radius,
            "laenge_mm": laenge,
        }
    }


LINKS = _ebene((0, BREITE / 2, HOEHE / 2), (-1, 0, 0))
RECHTS = _ebene((LAENGE, BREITE / 2, HOEHE / 2), (1, 0, 0))
OBEN = _ebene((LAENGE / 2, BREITE / 2, HOEHE), (0, 0, 1))
VORNE = _ebene((LAENGE / 2, 0, HOEHE / 2), (0, -1, 0))
# Lager im Inneren, damit sie keine der Lastflaechen beruehren
LAGER_A = _zylinder((10, BREITE / 2, HOEHE / 2), (0, 1, 0), 1.5, 10.0)
LAGER_B = _zylinder((20, BREITE / 2, HOEHE / 2), (0, 0, 1), 1.5, 4.0)
WELLE = _zylinder((45, BREITE / 2, HOEHE / 2), (0, 1, 0), 2.0, 10.0)

BETTEN = {
    "flach (z)": (0, 0, 1),
    "auf der Seite (y)": (0, 1, 0),
    "stehend (x)": (1, 0, 0),
}


def _daten(bett=(0, 0, 1), lager=None, federn=None, kraefte=None, extras=None) -> dict:
    daten = {
        "version": 1,
        "bauraum": {"datei": "balken.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 3.0 * VOXEL,
            "druckrichtungen": [
                {"name": "lage", "ebene": {"punkt_mm": [0, 0, 0], "normale": list(bett)}}
            ],
            "richtung_wahl": "lage",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": VOXEL,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": lager if lager is not None else [{"name": "a", "auswahl": LAGER_A}],
        "kraefte": kraefte,
    }
    if federn is not None:
        daten["federn"] = federn
    daten.update(extras or {})
    return daten


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("gesamt")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _aufgabe(ordner, daten):
    from voxwerk.config.lesen import lies_konfiguration
    from voxwerk.geometry_in.aufbau import baue_aufgabe

    (ordner / "lauf.yaml").write_text(yaml.safe_dump(daten, allow_unicode=True), encoding="utf-8")
    return baue_aufgabe(lies_konfiguration(ordner / "lauf.yaml"))


def _summen_cad(aufbau, kraft_N: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Gesamtkraft und Moment um den CAD-Ursprung, aus dem Lastvektor im Druckkoordinatensystem."""
    system = aufbau.system
    f = kraft_N.reshape(-1, 3)
    x = aufbau.aufgabe.gitter.knotenkoordinaten()
    f_cad = system.richtung_zurueck(f)
    x_cad = system.punkt_zurueck(x)
    return f_cad.sum(axis=0), np.cross(x_cad, f_cad).sum(axis=0)


def _nachgiebigkeit(aufgabe, kraft_N: np.ndarray) -> float:
    from voxwerk.fem.operator import FEOperator, simp_skalierung
    from voxwerk.material import steifigkeit

    op = FEOperator(
        aufgabe.gitter,
        steifigkeit(aufgabe.material.steifigkeit),
        aufgabe.gesperrte_dofs,
        federn=aufgabe.federn,
    )
    skal = simp_skalierung(np.where(aufgabe.zonen.leer, 0.0, 1.0))
    return float(kraft_N @ op.loese(skal, kraft_N, verfahren="direkt"))


def _alles() -> dict:
    """Alle Lastarten zugleich, in zwei Lastfaellen."""
    return {
        "lager": [
            {"name": "a", "auswahl": LAGER_A},
            {"name": "b", "auswahl": LAGER_B, "richtungen": ["y", "z"]},
        ],
        "federn": [
            {"name": "feder", "auswahl": LINKS, "steifigkeit_N_mm": [50.0, 0.0, 200.0]},
        ],
        "kraefte": [
            {
                "name": "mehrfach",
                "lastfall": 1,
                "auswahl": [OBEN, RECHTS],
                "kraft_N": [10.0, -20.0, -30.0],
                "moment_Nmm": [100.0, 200.0, 300.0],
                "angriffspunkt_mm": [70.0, 5.0, 30.0],
            },
            {"name": "druck", "lastfall": 1, "auswahl": VORNE, "druck_MPa": 0.5},
            {"name": "welle", "lastfall": 1, "auswahl": WELLE, "torsion_Nmm": 800.0},
            {"name": "zweit", "lastfall": 2, "auswahl": RECHTS, "kraft_N": [0.0, 0.0, -50.0]},
            {
                "name": "moment_mehrfach",
                "lastfall": 2,
                "auswahl": [OBEN, VORNE],
                "kraft_N": [0.0, 0.0, 0.0],
                "moment_Nmm": [0.0, 500.0, 0.0],
            },
        ],
        "extras": {
            "schwerkraft": {"lastfall": 1, "richtung": [0, 0, -1]},
            "fliehkraft": {
                "lastfall": 2,
                "achse_punkt_mm": [-30.0, 10.0, 5.0],
                "achse_richtung": [0, 0, 1],
                "drehzahl_U_min": 1500.0,
            },
        },
    }


# --------------------------------------------------------------------------- #
# Lage-Invarianz
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def ergebnisse(ordner):
    ergebnis = {}
    for name, bett in BETTEN.items():
        aufbau = _aufgabe(ordner, _daten(bett=bett, **_alles()))
        a = aufbau.aufgabe
        ergebnis[name] = [
            (
                *_summen_cad(aufbau, lastfall.kraft_N),
                _nachgiebigkeit(a, lastfall.kraft_N),
                a.gitter.nel,
                int(a.gesperrte_dofs.size),
                int(a.feder_dofs.size),
                float(a.feder_N_mm.sum()),
            )
            for lastfall in a.lastfaelle
        ]
    return ergebnis


class TestLageInvarianz:
    def test_alle_lagen_lassen_sich_aufbauen_und_haben_zwei_lastfaelle(self, ergebnisse):
        assert all(len(v) == 2 for v in ergebnisse.values())

    def test_das_gitter_ist_dasselbe_nur_die_achsen_sind_vertauscht(self, ergebnisse):
        referenz = ergebnisse["flach (z)"][0]
        for name, werte in ergebnisse.items():
            assert werte[0][3:] == pytest.approx(referenz[3:], rel=1e-12), name

    @pytest.mark.parametrize("lastfall", [0, 1])
    def test_die_gesamtkraft_im_cad_ist_in_jeder_lage_gleich(self, ergebnisse, lastfall):
        referenz = ergebnisse["flach (z)"][lastfall][0]
        massstab = max(1.0, float(np.abs(referenz).max()))
        for name, werte in ergebnisse.items():
            assert np.allclose(werte[lastfall][0], referenz, atol=1e-9 * massstab), name

    @pytest.mark.parametrize("lastfall", [0, 1])
    def test_das_moment_im_cad_ist_in_jeder_lage_gleich(self, ergebnisse, lastfall):
        referenz = ergebnisse["flach (z)"][lastfall][1]
        massstab = max(1.0, float(np.abs(referenz).max()))
        for name, werte in ergebnisse.items():
            assert np.allclose(werte[lastfall][1], referenz, atol=1e-9 * massstab), name

    @pytest.mark.parametrize("lastfall", [0, 1])
    def test_die_nachgiebigkeit_ist_in_jeder_lage_gleich(self, ergebnisse, lastfall):
        referenz = ergebnisse["flach (z)"][lastfall][2]
        for name, werte in ergebnisse.items():
            assert werte[lastfall][2] == pytest.approx(referenz, rel=1e-8), name

    def test_die_lastfaelle_unterscheiden_sich(self, ergebnisse):
        a, b = ergebnisse["flach (z)"]
        assert not np.allclose(a[0], b[0])


# --------------------------------------------------------------------------- #
# Addierbarkeit
# --------------------------------------------------------------------------- #

GRUND = {
    "name": "grund",
    "lastfall": 1,
    "auswahl": [OBEN, RECHTS],
    "kraft_N": [5.0, 0.0, -10.0],
}

ZUSAETZE = {
    "kraft": {"name": "k2", "lastfall": 1, "auswahl": RECHTS, "kraft_N": [0.0, 20.0, 0.0]},
    "moment": {
        "name": "m",
        "lastfall": 1,
        "auswahl": [OBEN, VORNE],
        "kraft_N": [0.0, 0.0, 0.0],
        "moment_Nmm": [300.0, 0.0, -100.0],
    },
    "fernkraft": {
        "name": "f",
        "lastfall": 1,
        "auswahl": OBEN,
        "kraft_N": [0.0, 0.0, 15.0],
        "angriffspunkt_mm": [80.0, 0.0, 40.0],
    },
    "druck": {"name": "p", "lastfall": 1, "auswahl": [VORNE, RECHTS], "druck_MPa": 0.3},
    "torsion": {"name": "t", "lastfall": 1, "auswahl": WELLE, "torsion_Nmm": 500.0},
}
EXTRAS = {
    "schwerkraft": {"schwerkraft": {"lastfall": 1, "richtung": [0, 1, -1]}},
    "fliehkraft": {
        "fliehkraft": {
            "lastfall": 1,
            "achse_punkt_mm": [-20.0, 5.0, 0.0],
            "achse_richtung": [0, 1, 1],
            "drehzahl_U_min": 900.0,
        }
    },
}


def _last(ordner, kraefte, extras=None):
    a = _aufgabe(ordner, _daten(kraefte=kraefte, extras=extras)).aufgabe
    return a.lastfaelle[0].kraft_N


@pytest.fixture(scope="module")
def grundlast(ordner):
    return _last(ordner, [GRUND])


@pytest.fixture(scope="module")
def einzeln(ordner, grundlast):
    d = {}
    for name, z in ZUSAETZE.items():
        d[name] = _last(ordner, [GRUND, z]) - grundlast
    for name, e in EXTRAS.items():
        d[name] = _last(ordner, [GRUND], e) - grundlast
    return d


class TestAddierbarkeit:
    def _last(self, ordner, kraefte, extras=None):
        return _last(ordner, kraefte, extras)

    def test_jede_art_traegt_etwas_bei(self, einzeln):
        for name, d in einzeln.items():
            assert np.abs(d).max() > 0.0, name

    def test_alle_zusammen_sind_die_summe_der_einzelnen(self, ordner, grundlast, einzeln):
        extras = {}
        for e in EXTRAS.values():
            extras.update(e)
        zusammen = self._last(ordner, [GRUND, *ZUSAETZE.values()], extras) - grundlast
        summe = sum(einzeln.values())
        massstab = float(np.abs(summe).max())
        assert np.allclose(zusammen, summe, atol=1e-9 * massstab)

    def test_die_reihenfolge_der_eintraege_ist_gleichgueltig(self, ordner):
        a = self._last(ordner, [GRUND, *ZUSAETZE.values()])
        b = self._last(ordner, [*ZUSAETZE.values(), GRUND][::-1])
        assert np.allclose(a, b, atol=1e-9 * float(np.abs(a).max()))

    def test_ein_eintrag_ist_gleich_zwei_haelften(self, ordner):
        """Eine Kraft auf zwei Flächen = dieselbe Kraft zur Hälfte auf je einer, wenn die Knoten
        der beiden Flächen sich nicht überlappen."""
        # Flaechen ohne gemeinsame Knoten: links/rechts
        zweimal = [
            {"name": "l", "lastfall": 1, "auswahl": LINKS, "kraft_N": [0.0, 0.0, -5.0]},
            {"name": "r", "lastfall": 1, "auswahl": RECHTS, "kraft_N": [0.0, 0.0, -5.0]},
        ]
        ein = [{"name": "lr", "lastfall": 1, "auswahl": [LINKS, RECHTS], "kraft_N": [0, 0, -10.0]}]
        a = self._last(ordner, zweimal)
        b = self._last(ordner, ein)
        # gleich viele Knoten je Flaeche: dieselbe Verteilung
        assert np.allclose(a, b, atol=1e-12)


# --------------------------------------------------------------------------- #
# Lastfall-Trennung
# --------------------------------------------------------------------------- #


class TestLastfallTrennung:
    def _lasten(self, ordner, kraefte, extras=None):
        a = _aufgabe(ordner, _daten(kraefte=kraefte, extras=extras)).aufgabe
        return [lf.kraft_N for lf in a.lastfaelle]

    BASIS = [
        {"name": "eins", "lastfall": 1, "auswahl": RECHTS, "kraft_N": [0, 0, -10.0]},
        {"name": "zwei", "lastfall": 2, "auswahl": RECHTS, "kraft_N": [0, 0, -30.0]},
    ]

    def test_schwerkraft_wirkt_nur_im_gewaehlten_lastfall(self, ordner):
        ohne = self._lasten(ordner, self.BASIS)
        mit = self._lasten(
            ordner, self.BASIS, {"schwerkraft": {"lastfall": 2, "richtung": [0, 0, -1]}}
        )
        assert np.array_equal(ohne[0], mit[0])
        assert not np.allclose(ohne[1], mit[1])

    def test_fliehkraft_wirkt_nur_im_gewaehlten_lastfall(self, ordner):
        ohne = self._lasten(ordner, self.BASIS)
        mit = self._lasten(
            ordner,
            self.BASIS,
            {
                "fliehkraft": {
                    "lastfall": 1,
                    "achse_punkt_mm": [-30.0, 10.0, 5.0],
                    "achse_richtung": [0, 0, 1],
                    "drehzahl_U_min": 1000.0,
                }
            },
        )
        assert np.array_equal(ohne[1], mit[1])
        assert not np.allclose(ohne[0], mit[0])

    def test_schwerkraft_und_fliehkraft_im_selben_lastfall_addieren_sich(self, ordner):
        s = {"schwerkraft": {"lastfall": 1, "richtung": [0, 0, -1]}}
        f = {
            "fliehkraft": {
                "lastfall": 1,
                "achse_punkt_mm": [-30.0, 10.0, 5.0],
                "achse_richtung": [0, 0, 1],
                "drehzahl_U_min": 1000.0,
            }
        }
        basis = self._lasten(ordner, self.BASIS)[0]
        nur_s = self._lasten(ordner, self.BASIS, s)[0] - basis
        nur_f = self._lasten(ordner, self.BASIS, f)[0] - basis
        beide = self._lasten(ordner, self.BASIS, {**s, **f})[0] - basis
        assert np.allclose(beide, nur_s + nur_f, atol=1e-12)

    def test_die_zahl_der_lastfaelle_folgt_den_kraeften(self, ordner):
        assert len(self._lasten(ordner, self.BASIS)) == 2
        assert len(self._lasten(ordner, self.BASIS[:1])) == 1


# --------------------------------------------------------------------------- #
# Voxel gegen Netz
# --------------------------------------------------------------------------- #

NETZ_FAELLE = {
    "kraft": {"auswahl": RECHTS, "kraft_N": [0.0, 30.0, -80.0]},
    "kraft auf zwei Flaechen": {"auswahl": [OBEN, RECHTS], "kraft_N": [10.0, -20.0, -30.0]},
    "reines moment": {
        "auswahl": RECHTS,
        "kraft_N": [0.0, 0.0, 0.0],
        "moment_Nmm": [0.0, 800.0, 300.0],
    },
    "moment auf zwei Flaechen": {
        "auswahl": [OBEN, RECHTS],
        "kraft_N": [0.0, 0.0, 0.0],
        "moment_Nmm": [200.0, 0.0, -400.0],
    },
    "fernkraft": {
        "auswahl": RECHTS,
        "kraft_N": [0.0, 0.0, -40.0],
        "angriffspunkt_mm": [70.0, 3.0, 20.0],
    },
    "druck": {"auswahl": [OBEN, RECHTS], "druck_MPa": 0.7},
}


class TestVoxelGegenNetz:
    @pytest.fixture(scope="class")
    def basis(self):
        from voxwerk.validation.tetraeder_fe import baue_basis, quadernetz

        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (24, 8, 4))
        return baue_basis(knoten, tets, ordnung=2)

    @pytest.mark.parametrize("fall", list(NETZ_FAELLE))
    def test_gesamtkraft_und_moment_stimmen_ueberein(self, ordner, basis, fall):
        from voxwerk.config.lesen import lies_konfiguration
        from voxwerk.validation.am_netz import randbedingungen_am_netz
        from voxwerk.validation.tetraeder_fe import doflagen

        kraft = {"name": "k", "lastfall": 1, **NETZ_FAELLE[fall]}
        # Voxel: Lager im Inneren, damit die Last an der Kante nichts Gesperrtes trifft
        aufbau = _aufgabe(ordner, _daten(kraefte=[kraft]))
        f_voxel = aufbau.aufgabe.lastfaelle[0].kraft_N
        # Netz: dieselbe Datei, Lager an der Kante ist fuer die Last am Netz unerheblich
        (ordner / "netz.yaml").write_text(
            yaml.safe_dump(
                _daten(lager=[{"name": "w", "auswahl": LINKS}], kraefte=[kraft]), allow_unicode=True
            ),
            encoding="utf-8",
        )
        konfig = lies_konfiguration(ordner / "netz.yaml")
        f_netz = randbedingungen_am_netz(konfig, aufbau.system, basis, 1.5)[1][1]

        # beide im Druckkoordinatensystem, Moment um den Balkenmittelpunkt
        mitte = aufbau.system.punkt_hin(np.array([LAENGE / 2, BREITE / 2, HOEHE / 2]))
        x_voxel = aufbau.aufgabe.gitter.knotenkoordinaten()
        x_netz = doflagen(basis)[0::3]
        kv, kn = f_voxel.reshape(-1, 3), f_netz.reshape(-1, 3)
        f_v, f_n = kv.sum(axis=0), kn.sum(axis=0)
        m_v = np.cross(x_voxel - mitte, kv).sum(axis=0)
        m_n = np.cross(x_netz - mitte, kn).sum(axis=0)

        betrag = max(np.linalg.norm(f_v), 1.0)
        assert np.allclose(f_v, f_n, atol=1e-6 * betrag + 1e-9), fall
        # Das Moment weicht um die Lage des Flaechenschwerpunkts ab: Die Voxel nehmen alle Knoten
        # im Abstand einer Voxelkante, das Netz die Randfacetten im Abstand 1,5 mm.
        # Bei zwei Flaechen kommt dazu: Die Voxel verteilen gleich je Knoten, das Netz nach Flaeche
        # (RECHTS bekommt 15,5 statt 14,3 Prozent, weil seine Randknoten voll zaehlen). Gemessen
        # beim Fall "kraft auf zwei Flaechen": 24,1 N mm Abweichung bei 187 N mm Moment, also 13 %
        # des Moments; die Grenze ist 8 % der Bezugsgroesse 561 N mm.
        grenze = 0.08 * max(np.linalg.norm(m_v), betrag * 15.0)
        assert np.linalg.norm(m_v - m_n) < grenze, (fall, m_v, m_n)


# --------------------------------------------------------------------------- #
# Widersprueche in den Angaben
# --------------------------------------------------------------------------- #


class TestWiderspruecheWerdenAbgewiesen:
    def _lies(self, ordner, kraefte, extras=None, lager=None, federn=None):
        from voxwerk.config.lesen import lies_konfiguration

        (ordner / "x.yaml").write_text(
            yaml.safe_dump(
                _daten(kraefte=kraefte, extras=extras, lager=lager, federn=federn),
                allow_unicode=True,
            ),
            encoding="utf-8",
        )
        return lies_konfiguration(ordner / "x.yaml")

    K = {"name": "k", "lastfall": 1, "auswahl": RECHTS, "kraft_N": [0, 0, -10.0]}

    @pytest.mark.parametrize(
        "aenderung, muster",
        [
            ({"druck_MPa": 1.0}, "zugleich"),
            ({"kraft_N": [0, 0, 0]}, "weder Kraft noch Moment"),
            ({"torsion_Nmm": 100.0}, "Zylinder"),
            ({"verteilung": "bolzenpressung"}, "Bolzenpressung"),
            ({"angriffspunkt_mm": [1, 2]}, "drei"),
            ({"lastfall": 0}, "lastfall"),
            ({"lastfall": 3}, "fortlaufend"),
            ({"moment_Nmm": [1, 2]}, "drei"),
            ({"auswahl": []}, "mindestens eine Auswahl"),
            ({"auswahl": [RECHTS, {"kugel": {}}]}, "Auswahl 2"),
        ],
    )
    def test_kraft(self, ordner, aenderung, muster):
        with pytest.raises(ValueError, match=muster):
            self._lies(ordner, [{**self.K, **aenderung}])

    def test_angriffspunkt_ohne_kraft(self, ordner):
        k = {
            "name": "k",
            "lastfall": 1,
            "auswahl": RECHTS,
            "kraft_N": [0, 0, 0],
            "moment_Nmm": [0, 1, 0],
        }
        with pytest.raises(ValueError, match="Angriffspunkt"):
            self._lies(ordner, [{**k, "angriffspunkt_mm": [1, 2, 3]}])

    def test_torsion_und_mehrere_zylinder(self, ordner):
        k = {"name": "k", "lastfall": 1, "auswahl": [WELLE, WELLE], "torsion_Nmm": 10.0}
        with pytest.raises(ValueError, match="einzelne"):
            self._lies(ordner, [k])

    @pytest.mark.parametrize(
        "extras, muster",
        [
            ({"schwerkraft": {"lastfall": 2, "richtung": [0, 0, -1]}}, "keine Kraft"),
            ({"schwerkraft": {"lastfall": 1, "richtung": [0, 0, 0]}}, "nicht null"),
            (
                {"schwerkraft": {"lastfall": 1, "richtung": [0, 0, -1], "beschleunigung_m_s2": -1}},
                "positiv",
            ),
            (
                {
                    "fliehkraft": {
                        "lastfall": 1,
                        "achse_punkt_mm": [0, 0, 0],
                        "achse_richtung": [0, 0, 1],
                        "drehzahl_U_min": 0,
                    }
                },
                "positiv",
            ),
            (
                {
                    "fliehkraft": {
                        "lastfall": 1,
                        "achse_punkt_mm": [0, 0, 0],
                        "achse_richtung": [0, 0, 0],
                        "drehzahl_U_min": 100,
                    }
                },
                "nicht null",
            ),
        ],
    )
    def test_schwerkraft_und_fliehkraft(self, ordner, extras, muster):
        with pytest.raises(ValueError, match=muster):
            self._lies(ordner, [self.K], extras=extras)

    @pytest.mark.parametrize(
        "lager, federn, muster",
        [
            ([{"name": "a", "auswahl": LAGER_A, "richtungen": []}], None, "mindestens eine"),
            ([{"name": "a", "auswahl": LAGER_A, "richtungen": ["w"]}], None, "gibt es nicht"),
            (
                None,
                [{"name": "f", "auswahl": LINKS, "steifigkeit_N_mm": [0, 0, 0]}],
                "keiner Richtung",
            ),
            (
                None,
                [{"name": "f", "auswahl": LINKS, "steifigkeit_N_mm": [-1, 0, 0]}],
                "nicht negativ",
            ),
        ],
    )
    def test_lager_und_federn(self, ordner, lager, federn, muster):
        with pytest.raises(ValueError, match=muster):
            self._lies(ordner, [self.K], lager=lager, federn=federn)

    def test_eine_last_an_einem_gesperrten_freiheitsgrad_wird_abgewiesen(self, ordner):
        """Last auf der Wand, die das Lager vollstaendig sperrt."""
        daten = _daten(
            lager=[{"name": "wand", "auswahl": LINKS}],
            kraefte=[{"name": "k", "lastfall": 1, "auswahl": LINKS, "kraft_N": [1.0, 0, 0]}],
        )
        # Seit dem 16.11.2026 tragen nur einzelne Lagerknoten nichts (Rand einer Bohrung); liegt
        # die ganze Fläche am Lager, gibt es nichts zu verteilen und der Aufbau meldet es.
        with pytest.raises(ValueError, match="ganz am Lager"):
            _aufgabe(ordner, daten)

    def test_dieselbe_last_an_einer_feder_ist_erlaubt(self, ordner):
        daten = _daten(
            federn=[{"name": "f", "auswahl": LINKS, "steifigkeit_N_mm": [10, 10, 10]}],
            kraefte=[{"name": "k", "lastfall": 1, "auswahl": LINKS, "kraft_N": [1.0, 0, 0]}],
        )
        assert _aufgabe(ordner, daten).aufgabe.lastfaelle[0].kraft_N.any()

    def test_ein_bauteil_ohne_stuetzung_einer_richtung_wird_abgewiesen(self, ordner):
        daten = _daten(
            lager=[{"name": "a", "auswahl": LAGER_A, "richtungen": ["x", "y"]}],
            kraefte=[dict(self.K)],
        )
        with pytest.raises(ValueError, match="Druckrichtung z"):
            _aufgabe(ordner, daten)


# --------------------------------------------------------------------------- #
# Randstreifen angrenzender Flaechen am Netz (Fund der Gesamtanalyse, 13.11.2026)
# --------------------------------------------------------------------------- #


class TestFacettenFilterAmNetz:
    """Das Band um eine Ebene nimmt Randstreifen der Nachbarflaechen mit (andere Normale).

    Fuer eine Last ist das falsch: Ein Druck von 0,7 MPa auf oben und rechts ergab am Netz
    (-122,5 / -822,5) N statt (-140 / -840) N; das Voxelmodell filtert nach der Normalen und lag
    richtig. Der Filter gilt fuer ebene Auswahlen; Zylinder haben keine Normale.
    """

    @pytest.fixture(scope="class")
    def basis(self):
        from voxwerk.validation.tetraeder_fe import baue_basis, quadernetz

        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (24, 8, 4))
        return baue_basis(knoten, tets, ordnung=2)

    def _abstand(self, punkt, normale):
        punkt, normale = np.asarray(punkt, float), np.asarray(normale, float)
        return lambda p: np.abs((np.asarray(p) - punkt) @ normale)

    def test_ohne_normale_bleibt_alles_wie_bisher(self, basis):
        from voxwerk.validation.tetraeder_fe import randfacetten_nahe

        f = randfacetten_nahe(basis, self._abstand((LAENGE, 0, 0), (1, 0, 0)), 1.5)
        assert f.size > 0

    def test_mit_normale_bleiben_nur_facetten_in_deren_richtung(self, basis):
        from skfem import FacetBasis

        from voxwerk.validation.tetraeder_fe import randfacetten_nahe

        alle = randfacetten_nahe(basis, self._abstand((LAENGE, 0, 0), (1, 0, 0)), 1.5)
        nur = randfacetten_nahe(
            basis, self._abstand((LAENGE, 0, 0), (1, 0, 0)), 1.5, normale=(1, 0, 0)
        )
        assert 0 < nur.size < alle.size
        n = FacetBasis(basis.mesh, basis.elem, facets=nur).normals[:, :, 0].T
        assert np.all(n @ np.array([1.0, 0, 0]) >= 0.9)

    def test_mit_vorzeichen_zaehlt_die_ausrichtung_nach_aussen(self, basis):
        from voxwerk.validation.tetraeder_fe import randfacetten_nahe

        abstand = self._abstand((LAENGE, 0, 0), (1, 0, 0))
        richtig = randfacetten_nahe(basis, abstand, 1.5, normale=(1, 0, 0), mit_vorzeichen=True)
        falsch = randfacetten_nahe(basis, abstand, 1.5, normale=(-1, 0, 0), mit_vorzeichen=True)
        ohne = randfacetten_nahe(basis, abstand, 1.5, normale=(-1, 0, 0), mit_vorzeichen=False)
        assert richtig.size > 0 and falsch.size == 0
        assert np.array_equal(ohne, richtig)  # ohne Vorzeichen zaehlt die Richtung beider Seiten

    def test_der_druck_auf_zwei_flaechen_stimmt_jetzt(self, ordner, basis):
        from voxwerk.config.lesen import lies_konfiguration
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        kraft = {"name": "p", "lastfall": 1, "auswahl": [OBEN, RECHTS], "druck_MPa": 0.7}
        aufbau = _aufgabe(ordner, _daten(kraefte=[kraft]))
        (ordner / "netz2.yaml").write_text(
            yaml.safe_dump(
                _daten(lager=[{"name": "w", "auswahl": LINKS}], kraefte=[kraft]), allow_unicode=True
            ),
            encoding="utf-8",
        )
        f = randbedingungen_am_netz(
            lies_konfiguration(ordner / "netz2.yaml"), aufbau.system, basis, 1.5
        )[1][1].reshape(-1, 3)
        # CAD: -p (200 mm^2 in +x, 1200 mm^2 in +z); flach gelegt ist Druck-KS = CAD
        assert f.sum(axis=0) == pytest.approx([-140.0, 0.0, -840.0], rel=1e-6)

    def test_der_druck_auf_eine_unsymmetrische_flaeche_stimmt(self, ordner, basis):
        """Nur oben: Die Streifen der Stirnseiten (+-x) und Seiten (+-y) heben sich nicht mehr
        durch die Symmetrie des Quaders auf, sondern sind schon aussortiert."""
        from voxwerk.config.lesen import lies_konfiguration
        from voxwerk.validation.am_netz import randbedingungen_am_netz

        kraft = {"name": "p", "lastfall": 1, "auswahl": RECHTS, "druck_MPa": 1.0}
        aufbau = _aufgabe(ordner, _daten(kraefte=[kraft]))
        (ordner / "netz3.yaml").write_text(
            yaml.safe_dump(
                _daten(lager=[{"name": "w", "auswahl": LINKS}], kraefte=[kraft]), allow_unicode=True
            ),
            encoding="utf-8",
        )
        f = randbedingungen_am_netz(
            lies_konfiguration(ordner / "netz3.yaml"), aufbau.system, basis, 1.5
        )[1][1].reshape(-1, 3)
        assert f.sum(axis=0) == pytest.approx([-200.0, 0.0, 0.0], abs=1e-6)
