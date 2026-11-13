"""Lager und Federlager auf mehrere Flächen oder Bohrungen (Nutzer, 13.11.2026).

Wie bei der Kraft (`test_kraft_mehrere_flaechen.py`) darf `auswahl` eine Liste sein. Ein Lager mit
Liste sperrt die Vereinigung aller Auswahlen in seinen Richtungen, nicht mehr und nicht weniger als
dieselben Auswahlen als einzelne Lager. Ein Federlager mit Liste verteilt seine Gesamtsteifigkeit
gleichmäßig auf die Knoten der Vereinigung (am Netz als Flächenfeder über die Vereinigung der
Randfacetten).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import trimesh
import yaml

LAENGE, BREITE, HOEHE = 60.0, 20.0, 10.0
VOXEL = 1.5
MATERIAL = """
name: Pruefmaterial
steifigkeit: {E1_MPa: 3500, E3_MPa: 3300, nu12: 0.36, nu13: 0.36, G13_MPa: 1250}
festigkeit: {Xt_MPa: 50, Xc_MPa: 55, Zt_MPa: 25, Zc_MPa: 40, S_MPa: 20}
dichte_t_mm3: 1.24e-9
sicherheitsfaktor: 2.0
"""


def _ebene(punkt, normale):
    return {"ebene": {"punkt_mm": list(punkt), "normale": list(normale)}}


LINKS = _ebene((0, BREITE / 2, HOEHE / 2), (-1, 0, 0))
RECHTS = _ebene((LAENGE, BREITE / 2, HOEHE / 2), (1, 0, 0))
UNTEN = _ebene((LAENGE / 2, BREITE / 2, 0), (0, 0, -1))
OBEN = _ebene((LAENGE / 2, BREITE / 2, HOEHE), (0, 0, 1))
# Querschnitt in der Mitte: beruehrt keines der Lager an den Kanten (die Last wirkt in x, das auch
# ein Lager auf UNTEN in y und z nicht sperrt).
MITTE = _ebene((LAENGE / 2, BREITE / 2, HOEHE / 2), (1, 0, 0))
# Ein Lager im Inneren: beruehrt keine der Flaechen, auf denen die Federn sitzen.
ZYLINDERLAGER = {
    "zylinder": {
        "mittelpunkt_mm": [10, BREITE / 2, HOEHE / 2],
        "achse": [0, 1, 0],
        "radius_mm": 1.5,
        "laenge_mm": 10.0,
    }
}


# Am Netz braucht die Last eine Randflaeche (der Querschnitt in der Mitte hat keine passende).
NETZLAST = [{"name": "last", "lastfall": 1, "auswahl": OBEN, "kraft_N": [0, 0, -10]}]


def _text(lager, federn=None, kraefte=None) -> str:
    daten = {
        "version": 1,
        "bauraum": {"datei": "balken.stl", "einheit": "mm"},
        "druck": {
            "schichthoehe_mm": 0.2,
            "ueberhangwinkel_grad": 45,
            "bruecken_laenge_mm": 10,
            "min_durchmesser_xy_mm": 3.0 * VOXEL,
            "druckrichtungen": [
                {"name": "lage", "ebene": {"punkt_mm": [0, 0, 0], "normale": [0, 0, 1]}}
            ],
            "richtung_wahl": "lage",
        },
        "material": "pruefmaterial",
        "voxelgroesse_mm": VOXEL,
        "ziel": {"gewichtsreduktion": {"prozent": 50}},
        "lager": lager,
        "kraefte": kraefte
        or [
            {
                "name": "last",
                "lastfall": 1,
                "auswahl": MITTE,
                "kraft_N": [10, 0, 0],
            }
        ],
    }
    if federn is not None:
        daten["federn"] = federn
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("lfm")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _lies(ordner, lager, federn=None, kraefte=None):
    from strukturoptimierer.config.lesen import lies_konfiguration

    (ordner / "lauf.yaml").write_text(_text(lager, federn, kraefte), encoding="utf-8")
    return lies_konfiguration(ordner / "lauf.yaml")


def _aufgabe(ordner, lager, federn=None, kraefte=None):
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    return baue_aufgabe(_lies(ordner, lager, federn, kraefte))


def _lager(auswahl, name="halt", **felder):
    return {"name": name, "auswahl": auswahl, **felder}


def _feder(auswahl, k=(0, 20, 0), name="gummi"):
    return {"name": name, "auswahl": auswahl, "steifigkeit_N_mm": list(k)}


class TestKonfiguration:
    def test_lager_mit_liste(self, ordner):
        lg = _lies(ordner, [_lager([LINKS, RECHTS])]).lager[0]
        assert len(lg.auswahlen) == 2 and lg.auswahl is lg.auswahlen[0]
        assert np.allclose(lg.weitere_auswahlen[0].werte["normale"], [1, 0, 0])

    def test_feder_mit_liste(self, ordner):
        f = _lies(ordner, [_lager(LINKS)], [_feder([RECHTS, OBEN])]).federn[0]
        assert len(f.auswahlen) == 2

    def test_eine_einzelne_auswahl_bleibt_wie_sie_war(self, ordner):
        k = _lies(ordner, [_lager(LINKS)], [_feder(RECHTS)])
        assert k.lager[0].weitere_auswahlen == () and k.federn[0].weitere_auswahlen == ()

    @pytest.mark.parametrize("art", ["lager", "feder"])
    def test_leere_liste_und_fehler_in_der_zweiten_auswahl(self, ordner, art):
        def bauen(auswahl):
            if art == "lager":
                return _lies(ordner, [_lager(auswahl)])
            return _lies(ordner, [_lager(LINKS)], [_feder(auswahl)])

        with pytest.raises(ValueError, match="mindestens eine Auswahl"):
            bauen([])
        with pytest.raises(ValueError, match="Auswahl 2"):
            bauen([RECHTS, {"kugel": {"radius_mm": 3}}])

    def test_schreiben_und_wieder_lesen(self, ordner, tmp_path):
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, [_lager([LINKS, RECHTS], richtungen=["x", "y"])], [_feder([OBEN, UNTEN])])
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        daten = yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))
        assert isinstance(daten["lager"][0]["auswahl"], list)
        assert isinstance(daten["federn"][0]["auswahl"], list)
        (tmp_path / "materials").mkdir()
        (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
        (tmp_path / "balken.stl").write_bytes((ordner / "balken.stl").read_bytes())
        k2 = lies_konfiguration(ziel)
        assert len(k2.lager[0].auswahlen) == 2 and k2.lager[0].richtungen == ("x", "y")
        assert len(k2.federn[0].auswahlen) == 2

    def test_eine_einzelne_auswahl_wird_wieder_als_zuordnung_geschrieben(self, ordner, tmp_path):
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, [_lager(LINKS)], [_feder(RECHTS)])
        daten = yaml.safe_load(
            Path(schreibe_konfiguration(tmp_path / "aus.yaml", k)).read_text(encoding="utf-8")
        )
        assert isinstance(daten["lager"][0]["auswahl"], dict)
        assert isinstance(daten["federn"][0]["auswahl"], dict)


class TestImAufbau:
    def test_ein_lager_auf_zwei_flaechen_sperrt_die_vereinigung(self, ordner):
        zusammen = _aufgabe(ordner, [_lager([LINKS, RECHTS])]).aufgabe.gesperrte_dofs
        einzeln = _aufgabe(ordner, [_lager(LINKS, "a"), _lager(RECHTS, "b")]).aufgabe.gesperrte_dofs
        assert np.array_equal(zusammen, einzeln)
        assert zusammen.size > _aufgabe(ordner, [_lager(LINKS)]).aufgabe.gesperrte_dofs.size

    def test_die_richtungen_gelten_fuer_alle_auswahlen(self, ordner):
        a = _aufgabe(
            ordner,
            [
                _lager([LINKS, RECHTS], richtungen=["x"]),
                _lager(UNTEN, "boden", richtungen=["y", "z"]),
            ],
        ).aufgabe
        achsen = {int(d) % 3 for d in a.gesperrte_dofs}
        assert achsen == {0, 1, 2}
        x_dofs = a.gesperrte_dofs[a.gesperrte_dofs % 3 == 0]
        knoten = a.gitter.knotenkoordinaten()[x_dofs // 3]
        assert np.all((knoten[:, 0] <= VOXEL + 1e-9) | (knoten[:, 0] >= LAENGE - VOXEL - 1e-9))

    def test_eine_feder_auf_zwei_flaechen_hat_ihren_gesamtwert(self, ordner):
        a = _aufgabe(ordner, [_lager(ZYLINDERLAGER)], [_feder([RECHTS, OBEN])]).aufgabe
        assert a.feder_N_mm.sum() == pytest.approx(20.0)
        assert np.allclose(a.feder_N_mm, a.feder_N_mm[0])

    def test_die_vereinigung_zaehlt_gemeinsame_knoten_einmal(self, ordner):
        nur_a = _aufgabe(ordner, [_lager(ZYLINDERLAGER)], [_feder(OBEN)]).aufgabe.feder_dofs.size
        nur_b = _aufgabe(ordner, [_lager(ZYLINDERLAGER)], [_feder(RECHTS)]).aufgabe.feder_dofs.size
        beide = _aufgabe(
            ordner, [_lager(ZYLINDERLAGER)], [_feder([OBEN, RECHTS])]
        ).aufgabe.feder_dofs.size
        assert max(nur_a, nur_b) < beide < nur_a + nur_b

    def test_dieselbe_flaeche_zweimal_aendert_nichts(self, ordner):
        eine = _aufgabe(ordner, [_lager(ZYLINDERLAGER)], [_feder(RECHTS)]).aufgabe
        zwei = _aufgabe(ordner, [_lager(ZYLINDERLAGER)], [_feder([RECHTS, RECHTS])]).aufgabe
        assert np.array_equal(eine.feder_dofs, zwei.feder_dofs)
        assert np.allclose(eine.feder_N_mm, zwei.feder_N_mm)

    def test_die_stuetzung_zaehlt_ueber_alle_auswahlen(self, ordner):
        """Lager in x auf links, Lager in y und z auf rechts: zusammen stuetzen sie alle drei."""
        a = _aufgabe(
            ordner,
            [
                _lager(LINKS, "a", richtungen=["x"]),
                _lager([RECHTS, UNTEN], "b", richtungen=["y", "z"]),
            ],
            kraefte=[
                {
                    "name": "oben",
                    "lastfall": 1,
                    "auswahl": MITTE,
                    "kraft_N": [10, 0, 0],
                }
            ],
        ).aufgabe
        assert {int(d) % 3 for d in a.gesperrte_dofs} == {0, 1, 2}

    def test_eine_auswahl_ohne_knoten_nennt_ihre_nummer(self, ordner):
        weg = _ebene((500, 500, 500), (1, 0, 0))
        with pytest.raises(ValueError, match="Auswahl 2"):
            _aufgabe(ordner, [_lager([LINKS, weg])])
        with pytest.raises(ValueError, match="Auswahl 2"):
            _aufgabe(ordner, [_lager(ZYLINDERLAGER)], [_feder([RECHTS, weg])])


class TestAmNetz:
    def _basis(self):
        from strukturoptimierer.validation.tetraeder_fe import baue_basis, quadernetz

        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (12, 4, 2))
        return baue_basis(knoten, tets, ordnung=2)

    def test_lager_auf_zwei_flaechen(self, ordner):
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz

        basis = self._basis()
        system = _aufgabe(ordner, [_lager(LINKS)]).system
        zusammen = randbedingungen_am_netz(
            _lies(ordner, [_lager([LINKS, RECHTS])], kraefte=NETZLAST), system, basis, 1.5
        )[0]
        einzeln = randbedingungen_am_netz(
            _lies(ordner, [_lager(LINKS, "a"), _lager(RECHTS, "b")], kraefte=NETZLAST),
            system,
            basis,
            1.5,
        )[0]
        assert np.array_equal(zusammen, einzeln)

    def test_feder_auf_zwei_flaechen_traegt_den_gesamtwert(self, ordner):
        from strukturoptimierer.validation.am_netz import federn_am_netz

        basis = self._basis()
        konfig = _lies(ordner, [_lager(LINKS)], [_feder([OBEN, RECHTS], k=(5, 0, 20))])
        system = _aufgabe(ordner, [_lager(LINKS)]).system
        m = federn_am_netz(konfig, system, basis, 1.5).tocsr()
        for achse, k in enumerate((5.0, 0.0, 20.0)):
            dofs = np.arange(achse, basis.N, 3)
            assert m[dofs][:, dofs].sum() == pytest.approx(k)

    def test_dieselbe_flaeche_zweimal_aendert_nichts(self, ordner):
        from strukturoptimierer.validation.am_netz import federn_am_netz

        basis = self._basis()
        system = _aufgabe(ordner, [_lager(LINKS)]).system
        eine = federn_am_netz(_lies(ordner, [_lager(LINKS)], [_feder(OBEN)]), system, basis, 1.5)
        zwei = federn_am_netz(
            _lies(ordner, [_lager(LINKS)], [_feder([OBEN, OBEN])]), system, basis, 1.5
        )
        assert abs(eine - zwei).max() < 1e-12


class TestUeberall:
    def test_die_erreichbarkeit_nennt_jede_auswahl(self, ordner):
        from strukturoptimierer.validation.am_netz import pruefe_erreichbarkeit

        konfig = _lies(ordner, [_lager([LINKS, RECHTS])], [_feder([OBEN, UNTEN])])
        aufbau = _aufgabe(ordner, [_lager([LINKS, RECHTS])], [_feder([OBEN, UNTEN])])
        netz = aufbau.system.netz_hin(aufbau.geometrie.netz)
        befunde = pruefe_erreichbarkeit(konfig, aufbau.system, netz, VOXEL)
        assert [b.name for b in befunde if b.art == "Lager"] == ["halt", "halt (Auswahl 2)"]
        assert [b.name for b in befunde if b.art == "Feder"] == ["gummi", "gummi (Auswahl 2)"]

    def test_die_liste_beschreibt_alle_auswahlen_und_der_rundweg_behaelt_sie(self, ordner):
        from strukturoptimierer.ui.lasten import uebernimm, zeilen_aus

        k = _lies(ordner, [_lager([LINKS, RECHTS])], [_feder([OBEN, UNTEN])])
        zeilen = zeilen_aus(k)
        lager = next(z for z in zeilen if z.art == "lager")
        feder = next(z for z in zeilen if z.art == "feder")
        assert "2 Auswahlen" in lager.beschreibung and "2 Auswahlen" in feder.beschreibung
        neu = uebernimm(k, zeilen)
        assert len(neu.lager[0].auswahlen) == 2 and len(neu.federn[0].auswahlen) == 2
