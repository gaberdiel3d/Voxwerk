"""Eine Kraft auf mehrere Flächen oder Bohrungen zugleich (Nutzer, 12.11.2026).

Wer etwas anschraubt oder auflegt, belastet mehrere Stellen; die Last verteilt sich darauf. Die
Eingabe: `auswahl` darf eine **Liste** von Auswahlen sein (Flächen, Bohrungen, gemischt) mit einer
Kraft. Verteilt wird **statisch nach Fläche** (Entscheidung des Nutzers): Auf dem Voxelgitter
bekommt jeder Knoten der Vereinigung denselben Anteil (Knoten, die in zwei Auswahlen liegen, zählen
einmal), am Netz ist es eine gleichmäßige Flächenlast über die Vereinigung der Randfacetten. Kraft
und Moment der Gesamtheit stimmen, das Moment wirkt um den Schwerpunkt der Vereinigung. Unabhängig
von der Steifigkeit des Bauteils; eine starre Kopplung (Verteilung nach Steifigkeit) ist eigener
Baustein.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import trimesh
import yaml

from strukturoptimierer.config.lesen import AuswahlAngabe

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
OBEN = _ebene((LAENGE / 2, BREITE / 2, HOEHE), (0, 0, 1))
VORNE = _ebene((LAENGE / 2, 0, HOEHE / 2), (0, -1, 0))
# Ein Lager im Inneren (Zylinderwand in der Balkenmitte): Es beruehrt keine der Lastflaechen, die
# sonst mit dem Lager an der Kante zusammenfielen (Last an gesperrten Freiheitsgraden).
ZYLINDERLAGER = {
    "zylinder": {
        "mittelpunkt_mm": [10, BREITE / 2, HOEHE / 2],
        "achse": [0, 1, 0],
        "radius_mm": 1.5,
        "laenge_mm": 10.0,
    }
}


def _text(kraefte, extras=None, lager=None) -> str:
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
        "lager": [{"name": "wand", "auswahl": lager or LINKS}],
        "kraefte": kraefte,
    }
    daten.update(extras or {})
    return yaml.safe_dump(daten, allow_unicode=True)


@pytest.fixture(scope="module")
def ordner(tmp_path_factory) -> Path:
    o = tmp_path_factory.mktemp("mehrere")
    (o / "materials").mkdir()
    (o / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
    balken = trimesh.creation.box(extents=(LAENGE, BREITE, HOEHE))
    balken.apply_translation([LAENGE / 2, BREITE / 2, HOEHE / 2])
    balken.export(str(o / "balken.stl"))
    return o


def _kraft(auswahl, **felder):
    k = {"name": "last", "lastfall": 1, "auswahl": auswahl, "kraft_N": [0, 0, -100]}
    k.update(felder)
    return k


def _lies(ordner, kraefte, extras=None, lager=None):
    from strukturoptimierer.config.lesen import lies_konfiguration

    (ordner / "lauf.yaml").write_text(_text(kraefte, extras, lager), encoding="utf-8")
    return lies_konfiguration(ordner / "lauf.yaml")


def _aufbau(ordner, kraefte, extras=None):
    from strukturoptimierer.geometry_in.aufbau import baue_aufgabe

    return baue_aufgabe(_lies(ordner, kraefte, extras, lager=ZYLINDERLAGER))


def _summe(kraft_N):
    return np.array([kraft_N[0::3].sum(), kraft_N[1::3].sum(), kraft_N[2::3].sum()])


# --------------------------------------------------------------------------- #
# Konfiguration
# --------------------------------------------------------------------------- #


class TestKonfiguration:
    def test_eine_einzelne_auswahl_bleibt_wie_sie_war(self, ordner):
        k = _lies(ordner, [_kraft(RECHTS)]).kraefte[0]
        assert k.weitere_auswahlen == () and len(k.auswahlen) == 1

    def test_eine_liste_wird_gelesen(self, ordner):
        k = _lies(ordner, [_kraft([OBEN, RECHTS, VORNE])]).kraefte[0]
        assert len(k.auswahlen) == 3
        assert k.auswahl is k.auswahlen[0]
        assert np.allclose(k.auswahlen[1].werte["normale"], [1, 0, 0])
        assert np.allclose(k.weitere_auswahlen[1].werte["normale"], [0, -1, 0])

    def test_eine_liste_aus_einem_element_ist_eine_einzelne_auswahl(self, ordner):
        k = _lies(ordner, [_kraft([RECHTS])]).kraefte[0]
        assert len(k.auswahlen) == 1

    def test_eine_leere_liste_wird_gemeldet(self, ordner):
        with pytest.raises(ValueError, match="mindestens eine Auswahl"):
            _lies(ordner, [_kraft([])])

    def test_ein_fehler_in_der_zweiten_auswahl_nennt_sie(self, ordner):
        with pytest.raises(ValueError, match="Auswahl 2"):
            _lies(ordner, [_kraft([RECHTS, {"kugel": {"radius_mm": 3}}])])

    def test_ein_eintrag_der_keine_zuordnung_ist(self, ordner):
        with pytest.raises(ValueError, match="Auswahl 2"):
            _lies(ordner, [_kraft([RECHTS, "oben"])])

    def test_bolzenpressung_gilt_nur_fuer_eine_einzelne_bohrung(self, ordner):
        zyl = {
            "zylinder": {
                "mittelpunkt_mm": [30, 10, 5],
                "achse": [0, 1, 0],
                "radius_mm": 2.0,
                "laenge_mm": 30,
            }
        }
        with pytest.raises(ValueError, match="einzelne"):
            _lies(ordner, [_kraft([zyl, zyl], verteilung="bolzenpressung")])

    def test_torsion_gilt_nur_fuer_einen_einzelnen_zylinder(self, ordner):
        zyl = {
            "zylinder": {
                "mittelpunkt_mm": [30, 10, 5],
                "achse": [0, 1, 0],
                "radius_mm": 2.0,
                "laenge_mm": 30,
            }
        }
        with pytest.raises(ValueError, match="einzelne"):
            _lies(ordner, [{**_kraft([zyl, zyl]), "torsion_Nmm": 100.0, "kraft_N": [0, 0, 0]}])

    def test_schreiben_und_wieder_lesen(self, ordner, tmp_path):
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, [_kraft([OBEN, RECHTS])])
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        daten = yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))
        assert (
            isinstance(daten["kraefte"][0]["auswahl"], list)
            and len(daten["kraefte"][0]["auswahl"]) == 2
        )
        (tmp_path / "materials").mkdir()
        (tmp_path / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
        (tmp_path / "balken.stl").write_bytes((ordner / "balken.stl").read_bytes())
        assert len(lies_konfiguration(ziel).kraefte[0].auswahlen) == 2

    def test_eine_einzelne_auswahl_wird_wieder_als_zuordnung_geschrieben(self, ordner, tmp_path):
        from strukturoptimierer.config.schreiben import schreibe_konfiguration

        k = _lies(ordner, [_kraft(RECHTS)])
        ziel = schreibe_konfiguration(tmp_path / "aus.yaml", k)
        daten = yaml.safe_load(Path(ziel).read_text(encoding="utf-8"))
        assert isinstance(daten["kraefte"][0]["auswahl"], dict)


# --------------------------------------------------------------------------- #
# Verteilung auf dem Voxelgitter
# --------------------------------------------------------------------------- #


class TestImAufbau:
    def _last(self, ordner, kraefte, extras=None):
        mit = _aufbau(ordner, kraefte, extras).aufgabe
        ohne = _aufbau(ordner, [_kraft(RECHTS, kraft_N=[0, 0, -1e-9])], extras).aufgabe
        return mit.lastfaelle[0].kraft_N - ohne.lastfaelle[0].kraft_N, mit

    def _eine(self, ordner, auswahl, **felder):
        a = _aufbau(ordner, [_kraft(auswahl, **felder)]).aufgabe
        return a.lastfaelle[0].kraft_N

    def test_die_gesamtkraft_stimmt(self, ordner):
        a = _aufbau(ordner, [_kraft([OBEN, RECHTS])]).aufgabe
        assert _summe(a.lastfaelle[0].kraft_N) == pytest.approx([0, 0, -100], abs=1e-9)

    def test_alle_betroffenen_knoten_tragen_gleich_viel(self, ordner):
        f = _aufbau(ordner, [_kraft([OBEN, RECHTS])]).aufgabe.lastfaelle[0].kraft_N
        werte = f[2::3][f[2::3] != 0.0]
        assert werte.size > 10 and np.allclose(werte, werte[0])

    def test_die_vereinigung_zaehlt_gemeinsame_knoten_einmal(self, ordner):
        nur_oben = np.count_nonzero(self._eine(ordner, OBEN)[2::3])
        nur_rechts = np.count_nonzero(self._eine(ordner, RECHTS)[2::3])
        beide = np.count_nonzero(self._eine(ordner, [OBEN, RECHTS])[2::3])
        assert max(nur_oben, nur_rechts) < beide < nur_oben + nur_rechts

    def test_dieselbe_flaeche_zweimal_aendert_nichts(self, ordner):
        assert np.allclose(self._eine(ordner, [RECHTS, RECHTS]), self._eine(ordner, RECHTS))

    def test_die_reihenfolge_ist_gleichgueltig(self, ordner):
        assert np.allclose(self._eine(ordner, [OBEN, RECHTS]), self._eine(ordner, [RECHTS, OBEN]))

    def test_die_grosse_flaeche_traegt_mehr_als_die_kleine(self, ordner):
        """Nach Fläche: Oben (60 x 20) trägt mehr als rechts (20 x 10), je Knoten gleich viel."""
        f = self._eine(ordner, [OBEN, RECHTS])
        k = _aufbau(ordner, [_kraft(OBEN)]).aufgabe.gitter.knotenkoordinaten()
        oben = f.reshape(-1, 3)[:, 2] != 0.0
        auf_oben = np.sum(f[2::3][k[:, 2] >= HOEHE - 1e-6])
        auf_rechts_ohne_kante = np.sum(
            f[2::3][(k[:, 0] >= LAENGE - 1e-6) & (k[:, 2] < HOEHE - 1e-6)]
        )
        assert oben.any() and abs(auf_oben) > 3.0 * abs(auf_rechts_ohne_kante)

    def test_das_moment_wirkt_um_den_schwerpunkt_der_vereinigung(self, ordner):
        moment = [0.0, 5000.0, 0.0]
        a = _aufbau(ordner, [_kraft([OBEN, RECHTS], kraft_N=[0, 0, 0], moment_Nmm=moment)]).aufgabe
        f = a.lastfaelle[0].kraft_N.reshape(-1, 3)
        k = a.gitter.knotenkoordinaten()
        getroffen = np.any(f != 0.0, axis=1)
        schwerpunkt = k[getroffen].mean(axis=0)
        assert f.sum(axis=0) == pytest.approx([0, 0, 0], abs=1e-9)
        m = np.cross(k[getroffen] - schwerpunkt, f[getroffen]).sum(axis=0)
        assert m == pytest.approx(moment, rel=1e-9, abs=1e-9)

    def test_fernkraft_am_angriffspunkt(self, ordner):
        p = np.array([30.0, 10.0, 60.0])
        a = _aufbau(ordner, [_kraft([OBEN, RECHTS], angriffspunkt_mm=p.tolist())]).aufgabe
        f = a.lastfaelle[0].kraft_N.reshape(-1, 3)
        k = a.gitter.knotenkoordinaten()
        getroffen = np.any(f != 0.0, axis=1)
        schwerpunkt = k[getroffen].mean(axis=0)
        erwartet = np.cross(p - schwerpunkt, [0, 0, -100.0])
        m = np.cross(k[getroffen] - schwerpunkt, f[getroffen]).sum(axis=0)
        assert m == pytest.approx(erwartet, rel=1e-9, abs=1e-9)

    def test_druck_ueber_zwei_flaechen(self, ordner):
        """F = -p (A1 n1 + A2 n2): rechts 200 mm^2 in +x, oben 1200 mm^2 in +z."""
        a = _aufbau(
            ordner, [{"name": "d", "lastfall": 1, "auswahl": [OBEN, RECHTS], "druck_MPa": 1.0}]
        ).aufgabe
        assert _summe(a.lastfaelle[0].kraft_N) == pytest.approx([-200.0, 0.0, -1200.0], rel=1e-6)

    def test_druck_dieselbe_flaeche_zweimal_zaehlt_einmal(self, ordner):
        a = _aufbau(
            ordner, [{"name": "d", "lastfall": 1, "auswahl": [RECHTS, RECHTS], "druck_MPa": 1.0}]
        ).aufgabe
        assert _summe(a.lastfaelle[0].kraft_N) == pytest.approx([-200.0, 0.0, 0.0], rel=1e-6)

    def test_zwei_kraefte_im_selben_lastfall_addieren_sich(self, ordner):
        a = _aufbau(
            ordner,
            [_kraft([OBEN, RECHTS]), _kraft(VORNE, name="seite", kraft_N=[0, 0, -50])],
        ).aufgabe
        assert _summe(a.lastfaelle[0].kraft_N) == pytest.approx([0, 0, -150], abs=1e-9)

    def test_eine_auswahl_ohne_knoten_wird_mit_ihrer_nummer_gemeldet(self, ordner):
        weg = _ebene((500, 500, 500), (1, 0, 0))
        with pytest.raises(ValueError, match="Auswahl 2"):
            _aufbau(ordner, [_kraft([RECHTS, weg])])


# --------------------------------------------------------------------------- #
# Am Tetraedernetz
# --------------------------------------------------------------------------- #


class TestAmNetz:
    def _netz(self):
        from strukturoptimierer.validation.tetraeder_fe import baue_basis, quadernetz

        knoten, tets = quadernetz((LAENGE, BREITE, HOEHE), (12, 4, 2))
        return baue_basis(knoten, tets, ordnung=2)

    def _lasten(self, ordner, kraefte):
        from strukturoptimierer.validation.am_netz import randbedingungen_am_netz

        konfig = _lies(ordner, kraefte)
        aufbau = _aufbau(ordner, kraefte)
        return randbedingungen_am_netz(konfig, aufbau.system, self._netz(), 1.5)[1][1]

    def test_die_gesamtkraft_stimmt(self, ordner):
        f = self._lasten(ordner, [_kraft([OBEN, RECHTS])])
        assert _summe(f) == pytest.approx([0, 0, -100], abs=1e-8)

    def test_gleichmaessig_ueber_die_vereinigung_der_facetten(self, ordner):
        """Der Anteil je Fläche ist ihr Flächenanteil (oben 1200, rechts 200 mm^2)."""
        from strukturoptimierer.validation.tetraeder_fe import doflagen

        f = self._lasten(ordner, [_kraft([OBEN, RECHTS])])
        orte = doflagen(self._netz())
        auf_oben = f[2::3][orte[0::3, 2] >= HOEHE - 1e-9].sum()
        assert auf_oben == pytest.approx(-100.0 * 1200.0 / 1400.0, rel=0.05)

    def test_dieselbe_flaeche_zweimal_aendert_nichts(self, ordner):
        assert np.allclose(
            self._lasten(ordner, [_kraft([RECHTS, RECHTS])]), self._lasten(ordner, [_kraft(RECHTS)])
        )

    def test_eine_auswahl_ohne_randflaeche_wird_gemeldet(self, ordner):
        weg = _ebene((500, 500, 500), (1, 0, 0))
        with pytest.raises(ValueError, match="Auswahl 2"):
            self._lasten(ordner, [_kraft([RECHTS, weg])])


# --------------------------------------------------------------------------- #
# Überall, wo eine Kraftfläche gezählt wird
# --------------------------------------------------------------------------- #


class TestUeberall:
    def test_die_erreichbarkeit_prueft_jede_auswahl(self, ordner):
        from strukturoptimierer.validation.am_netz import pruefe_erreichbarkeit

        konfig = _lies(ordner, [_kraft([OBEN, RECHTS])])
        aufbau = _aufbau(ordner, [_kraft([OBEN, RECHTS])])
        netz = aufbau.system.netz_hin(aufbau.geometrie.netz)
        befunde = pruefe_erreichbarkeit(konfig, aufbau.system, netz, VOXEL)
        namen = [b.name for b in befunde if b.art == "Kraft"]
        assert namen == ["last", "last (Auswahl 2)"]
        assert all(b.erreicht for b in befunde)

    def test_die_ausnahmezone_umfasst_alle_auswahlen(self):
        from strukturoptimierer.geometry_in.druckkoordinaten import Druckkoordinatensystem
        from strukturoptimierer.validation.am_netz import _ausgenommen_um_auswahl

        system = Druckkoordinatensystem.aus_bettflaeche((0, 0, 0), (0, 0, 1))

        def angabe(punkt, normale):
            return AuswahlAngabe(
                art="ebene",
                werte={"punkt_mm": np.array(punkt, float), "normale": np.array(normale, float)},
            )

        kraft = SimpleNamespace(
            name="k",
            auswahl=angabe((0, 0, 0), (-1, 0, 0)),
            auswahlen=(angabe((0, 0, 0), (-1, 0, 0)), angabe((50, 0, 0), (1, 0, 0))),
        )
        konfig = SimpleNamespace(lager=(), kraefte=(kraft,), federn=())
        mitten = np.array([[0.2, 0.0, 0.0], [49.9, 0.0, 0.0], [25.0, 0.0, 0.0]])
        assert _ausgenommen_um_auswahl(konfig, system, mitten, 1.0).tolist() == [True, True, False]

    def test_marker_einer_weiteren_auswahl_gehen_in_den_hash_und_die_kopie(self, tmp_path):
        from strukturoptimierer.projekt import _marker_hash
        from strukturoptimierer.report.ausgabe import kopiere_markerdateien

        quelle = tmp_path / "konfig"
        quelle.mkdir()
        (quelle / "zweite.stl").write_bytes(b"stl")
        marker = AuswahlAngabe(art="markerdatei", werte={"datei": "zweite.stl"}, basis=quelle)
        erste = AuswahlAngabe(
            art="ebene", werte={"punkt_mm": np.zeros(3), "normale": np.array([1.0, 0, 0])}
        )
        kraft = SimpleNamespace(auswahl=erste, auswahlen=(erste, marker))
        konfig = SimpleNamespace(lager=(), kraefte=(kraft,), geschuetzt=(), federn=())
        assert _marker_hash(konfig) is not None
        ergebnis = tmp_path / "ergebnis"
        ergebnis.mkdir()
        assert kopiere_markerdateien(konfig, ergebnis) == []
        assert (ergebnis / "zweite.stl").read_bytes() == b"stl"


# --------------------------------------------------------------------------- #
# Liste und Oberfläche
# --------------------------------------------------------------------------- #


class TestListe:
    def _konfig(self, ordner):
        return _lies(ordner, [_kraft([OBEN, RECHTS])])

    def test_die_zeile_nennt_die_zahl_der_auswahlen(self, ordner):
        from strukturoptimierer.ui.lasten import zeilen_aus

        zeile = next(z for z in zeilen_aus(self._konfig(ordner)) if z.ist_kraft)
        assert "2 Auswahlen" in zeile.beschreibung

    def test_eine_einzelne_auswahl_bleibt_beschrieben_wie_bisher(self, ordner):
        from strukturoptimierer.ui.lasten import zeilen_aus

        zeile = next(z for z in zeilen_aus(_lies(ordner, [_kraft(RECHTS)])) if z.ist_kraft)
        assert "Auswahlen" not in zeile.beschreibung and "Ebene" in zeile.beschreibung

    def test_der_rundweg_behaelt_alle_auswahlen(self, ordner):
        from strukturoptimierer.ui.lasten import uebernimm, zeilen_aus

        k = self._konfig(ordner)
        neu = uebernimm(k, zeilen_aus(k))
        assert len(neu.kraefte[0].auswahlen) == 2

    def test_bolzenpressung_mit_mehreren_auswahlen_wird_in_der_liste_gemeldet(self, ordner):
        from dataclasses import replace

        from strukturoptimierer.ui.lasten import uebernimm, zeilen_aus

        k = self._konfig(ordner)
        zeilen = zeilen_aus(k)
        zeilen[next(i for i, z in enumerate(zeilen) if z.ist_kraft)].quelle = replace(
            k.kraefte[0], verteilung="bolzenpressung"
        )
        with pytest.raises(ValueError, match="einzelne"):
            uebernimm(k, zeilen)
