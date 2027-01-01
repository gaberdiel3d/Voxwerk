# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Spannungsbild am Tetraedernetz (Roadmap, Nutzerwunsch 09.11.2026).

Der Nachweis am Netz rechnet schon mit quadratischen Tetraedern auf dem geglätteten, geschnittenen
Bauteil. Statt der groben Voxelwerte zeigt die Spannungsansicht dann diese Werte, übertragen auf
die Punkte des feinen Ergebnisnetzes (runde Löcher, keine Treppen).
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from voxwerk.strength.netzspannung import (
    Netzspannung,
    lies_netzspannung,
    schreibe_netzspannung,
    werte_auf_punkte,
)


def _zwei_tetraeder():
    knoten = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1]], dtype=np.float64)
    tetraeder = np.array([[0, 1, 2, 3], [1, 2, 3, 4]], dtype=np.int64)
    return knoten, tetraeder


class TestWerteAufPunkte:
    def test_ein_konstantes_feld_gibt_ueberall_den_wert(self) -> None:
        knoten, tet = _zwei_tetraeder()
        punkte = np.array([[0.1, 0.1, 0.1], [0.5, 0.5, 0.5], [0.9, 0.9, 0.9], [2.0, 2.0, 2.0]])
        werte = werte_auf_punkte(punkte, knoten, tet, np.array([5.0, 5.0]))
        assert werte == pytest.approx(5.0)

    def test_nahe_am_ersten_tetraeder_gilt_dessen_wert(self) -> None:
        knoten, tet = _zwei_tetraeder()
        w = werte_auf_punkte(
            np.array([[0.05, 0.05, 0.05]]), knoten, tet, np.array([1.0, 100.0]), k=1
        )
        assert w[0] == 1.0

    def test_mit_mehreren_nachbarn_wird_gemittelt(self) -> None:
        knoten, tet = _zwei_tetraeder()
        mitten = knoten[tet].mean(axis=1)
        gleichweit = mitten.mean(axis=0, keepdims=True)  # zwischen beiden Mitten
        w = werte_auf_punkte(gleichweit, knoten, tet, np.array([2.0, 4.0]), k=2)
        assert 2.0 < w[0] < 4.0

    def test_ein_punkt_weit_ausserhalb_bekommt_den_naechsten_wert(self) -> None:
        knoten, tet = _zwei_tetraeder()
        w = werte_auf_punkte(np.array([[50.0, 0.0, 0.0]]), knoten, tet, np.array([3.0, 7.0]))
        assert w[0] in (3.0, 7.0) or 3.0 <= w[0] <= 7.0

    def test_falsche_laenge_der_werte_wird_abgelehnt(self) -> None:
        knoten, tet = _zwei_tetraeder()
        with pytest.raises(ValueError, match="Tetraeder"):
            werte_auf_punkte(np.zeros((1, 3)), knoten, tet, np.array([1.0]))

    def test_k_muss_positiv_sein(self) -> None:
        knoten, tet = _zwei_tetraeder()
        with pytest.raises(ValueError, match="positiv"):
            werte_auf_punkte(np.zeros((1, 3)), knoten, tet, np.array([1.0, 2.0]), k=0)


class TestAblage:
    def _feld(self, faktor: float = 1.0):
        knoten, tet = _zwei_tetraeder()
        return knoten, tet, np.array([1.0, 3.0]) * faktor

    def test_schreiben_und_lesen(self, tmp_path) -> None:
        schreibe_netzspannung(tmp_path / "n.npz", original=self._feld(), optimiert=self._feld(2.0))
        n = lies_netzspannung(tmp_path / "n.npz")
        assert isinstance(n, Netzspannung)
        k, t, v = n.feld("optimiert")
        assert np.allclose(v, [2.0, 6.0]) and t.shape == (2, 4) and k.shape == (5, 3)
        assert np.allclose(n.feld("original")[2], [1.0, 3.0])

    def test_die_skala_ist_fuer_beide_gleich(self, tmp_path) -> None:
        schreibe_netzspannung(tmp_path / "n.npz", original=self._feld(), optimiert=self._feld(2.0))
        assert lies_netzspannung(tmp_path / "n.npz").skala_max == pytest.approx(6.0)

    def test_eine_seite_darf_fehlen(self, tmp_path) -> None:
        schreibe_netzspannung(tmp_path / "n.npz", original=None, optimiert=self._feld())
        n = lies_netzspannung(tmp_path / "n.npz")
        assert n.hat("optimiert") and not n.hat("original")
        assert n.skala_max == pytest.approx(3.0)

    def test_nichts_zu_schreiben_wird_abgelehnt(self, tmp_path) -> None:
        with pytest.raises(ValueError, match="nichts"):
            schreibe_netzspannung(tmp_path / "n.npz", original=None, optimiert=None)

    def test_fehlende_datei_wird_gemeldet(self, tmp_path) -> None:
        with pytest.raises(ValueError, match="gibt es nicht"):
            lies_netzspannung(tmp_path / "weg.npz")

    def test_eine_unbekannte_seite_wird_abgelehnt(self, tmp_path) -> None:
        schreibe_netzspannung(tmp_path / "n.npz", original=None, optimiert=self._feld())
        with pytest.raises(ValueError, match="Seite"):
            lies_netzspannung(tmp_path / "n.npz").feld("links")


class TestImNachweis:
    """`nachweis_am_netz` gibt auf Wunsch das Spannungsfeld heraus (an einem Balken)."""

    def _lauf(self, tmp_path, spannungsfeld):
        pytest.importorskip("pytetwild")
        pytest.importorskip("skfem")
        trimesh = pytest.importorskip("trimesh")
        from types import SimpleNamespace

        from voxwerk.config.lesen import AuswahlAngabe
        from voxwerk.geometry_in.druckkoordinaten import Druckkoordinatensystem
        from voxwerk.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil
        from voxwerk.validation.am_netz import nachweis_am_netz

        laenge = 60.0
        haut = trimesh.creation.box(extents=(laenge, 10.0, 10.0))
        haut.apply_translation((laenge / 2.0, 5.0, 5.0))
        stl = tmp_path / "ergebnis.stl"
        haut.export(str(stl))

        def ebene(punkt, normale):
            return AuswahlAngabe(
                art="ebene",
                werte={
                    "punkt_mm": np.asarray(punkt, dtype=float),
                    "normale": np.asarray(normale, dtype=float),
                },
            )

        konfiguration = SimpleNamespace(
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
                    auswahl=ebene((laenge, 0, 0), (1, 0, 0)),
                    kraft_N=np.array([0.0, 0.0, -100.0]),
                    moment_Nmm=np.zeros(3),
                    druck_MPa=None,
                    torsion_Nmm=None,
                    angriffspunkt_mm=None,
                    verteilung="gleichmaessig",
                ),
            ),
        )
        profil = Werkstoffprofil(
            name="PLA Nachweis",
            steifigkeit=OrthotropeKennwerte(
                E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
            ),
            festigkeit=Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0),
            dichte_t_mm3=1.24e-9,
        )
        aufgabe = SimpleNamespace(
            gitter=SimpleNamespace(h_mm=4.0),
            material=profil,
            ziel=SimpleNamespace(verformung_mm=None),
            kraftgrenzen=(),
        )
        system = Druckkoordinatensystem.aus_bettflaeche(
            np.zeros(3), np.array([0.0, 0.0, 1.0]), "flach"
        )
        return nachweis_am_netz(
            aufgabe,
            konfiguration,
            system,
            stl,
            nachgiebigkeit_entwurf=None,
            nachgiebigkeit_voxel=None,
            auslastung_voxel=None,
            loeser="superlu",
            spannungsfeld=spannungsfeld,
        )

    def test_das_feld_wird_gefuellt(self, tmp_path) -> None:
        feld: dict = {}
        nachweis = self._lauf(tmp_path, feld)
        assert nachweis.gelaufen, nachweis.grund
        assert feld["tetraeder"].shape == (nachweis.tetraeder, 4)
        assert feld["werte"].shape == (nachweis.tetraeder,)
        assert feld["knoten"].shape[1] == 3
        assert np.all(feld["werte"] >= 0.0) and feld["werte"].max() > 0.0

    def test_ohne_wunsch_aendert_sich_nichts(self, tmp_path) -> None:
        nachweis = self._lauf(tmp_path, None)
        assert nachweis.gelaufen, nachweis.grund

    def test_die_auslastung_wird_nicht_geglaettet(self, tmp_path, monkeypatch) -> None:
        """Entscheidung 28.11.2026: Bewertet wird der Wert je Tetraeder, ohne Glättung im Radius.

        Gemessen an der Lochplatte (`spikes/auswertung_lochplatte.py`): Die Glättung über eine
        Voxelkante drückte die Kerbspitze bei 2 mm Netz von −10 % auf −11 bis −21 %."""
        from voxwerk.validation import festigkeit_netz

        def verboten(*_a, **_k):
            raise AssertionError("Der Nachweis darf die Auslastung nicht glätten.")

        monkeypatch.setattr(festigkeit_netz, "glaette_im_radius", verboten)
        nachweis = self._lauf(tmp_path, None)
        assert nachweis.gelaufen, nachweis.grund
        assert nachweis.auslastung_netz > 0.0

    def test_die_auslastung_ist_die_gemittelte_knotenspannung(self, tmp_path, monkeypatch) -> None:
        """Entscheidung 30.11.2026: bewertet wird die gemittelte Knotenspannung an bewertbaren
        Randknoten (Konzept, Nachweis, Auswertung), nicht mehr der Wert in der Elementmitte."""
        from voxwerk.strength.versagen import auslastung
        from voxwerk.validation import festigkeit_netz

        gesehen: list = []
        mittel_roh = festigkeit_netz.knotenmittel
        rand_roh = festigkeit_netz.bewertbare_randknoten

        def mittel(basis, eck):
            werte = mittel_roh(basis, eck)
            gesehen.append(["mittel", werte])
            return werte

        def rand(basis, bewertbar):
            werte = rand_roh(basis, bewertbar)
            gesehen.append(["rand", werte])
            return werte

        monkeypatch.setattr(festigkeit_netz, "knotenmittel", mittel)
        monkeypatch.setattr(festigkeit_netz, "bewertbare_randknoten", rand)
        nachweis = self._lauf(tmp_path, None)
        assert nachweis.gelaufen, nachweis.grund
        knoten = [w for art, w in gesehen if art == "mittel"]
        bewertbar = [w for art, w in gesehen if art == "rand"]
        assert len(knoten) == len(bewertbar) == 1  # ein Lastfall
        from voxwerk.material import Festigkeiten, OrthotropeKennwerte, Werkstoffprofil

        profil = Werkstoffprofil(
            name="PLA Nachweis",
            steifigkeit=OrthotropeKennwerte(
                E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0
            ),
            festigkeit=Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0),
            dichte_t_mm3=1.24e-9,
        )
        erwartet = float(np.max(auslastung(knoten[0], profil)[bewertbar[0]]))
        assert nachweis.auslastung_netz == pytest.approx(erwartet, rel=1e-12)

    def test_die_biegespannung_am_rand_stimmt_grob_mit_der_handrechnung(self, tmp_path) -> None:
        """Kragbalken 60 x 10 x 10 mm, 100 N am Ende: sigma = M c / I = 100 N x 5 mm / (10^4/12).

        An der Einspannung (x = 0) sind das 36 MPa; die Netzwerte dort liegen darunter (Mittelpunkt
        der Tetraeder, Randeffekt der Einspannung), aber in der Größenordnung."""
        feld: dict = {}
        self._lauf(tmp_path, feld)
        mitten = feld["knoten"][feld["tetraeder"]].mean(axis=1)
        nahe_lager = feld["werte"][(mitten[:, 0] > 5.0) & (mitten[:, 0] < 15.0)]
        assert nahe_lager.max() > 10.0
        assert nahe_lager.max() < 60.0
        weit_weg = feld["werte"][mitten[:, 0] > 50.0]
        assert nahe_lager.max() > weit_weg.mean()  # nahe der Einspannung ist die Biegung größer


class TestImLauf:
    """Ein Lauf mit Nachweis legt `spannung_netz.npz` ab (Original und optimiert)."""

    @pytest.fixture(autouse=True)
    def eigene_ordner(self, tmp_path, monkeypatch) -> None:
        monkeypatch.setenv("VOXWERK_BIBLIOTHEK", str(tmp_path / "bibliothek"))
        monkeypatch.setenv("VOXWERK_PROFILE", str(tmp_path / "bibliothek" / "materials"))
        monkeypatch.setenv("VOXWERK_ARBEIT", str(tmp_path / "arbeit"))

    def _projekt(self, tmp_path, original_spannung: bool = True):
        import shutil

        trimesh = pytest.importorskip("trimesh")
        from test_projekt import KONFIGURATION

        from voxwerk.config import projektdatei as pd
        from voxwerk.config.lesen import mitgelieferte_profile

        ordner = tmp_path / "alt"
        ordner.mkdir()
        netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
        netz.apply_translation([12.0, 6.0, 3.0])
        netz.export(ordner / "bauteil.stl")
        (ordner / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")
        (ordner / "materials").mkdir()
        shutil.copy(
            mitgelieferte_profile() / "pla_basic.yaml", ordner / "materials" / "pla_basic.yaml"
        )
        return pd.packe_projekt(
            tmp_path / "Teil.sopt",
            ordner / "lauf.yaml",
            name="Teil",
            iterationen=3,
            nachrechnung=False,
            nachweis=True,
            original_spannung=original_spannung,
        )

    @staticmethod
    def _ersatz(original_scheitert: bool = False):
        """Ein Nachweis mit kleinem Spannungsfeld (die echte Rechnung deckt `TestImNachweis`).

        Am Testkörper erreicht das Ergebnis nach drei Iterationen die Kraftfläche nicht, der echte
        Nachweis liefe also gar nicht; hier geht es nur um den Weg in die Datei. Das Original
        erkennt er an der Netzdatei: Es rechnet mal vor, mal nach dem optimierten Teil, je nachdem,
        wessen Netz zuerst fertig ist. Seine Spannung endet auf 4, die optimierte auf 2.
        """
        from voxwerk.validation.am_netz import Netznachweis

        knoten = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], [1, 1, 1]], dtype=np.float64)
        tetraeder = np.array([[0, 1, 2, 3], [1, 2, 3, 4]], dtype=np.int64)
        aufrufe: list[int] = []

        def ersatz(*args, spannungsfeld=None, bruchfeld=None, **kwargs):
            aufrufe.append(1)
            original = Path(args[3]).name == "original.stl"
            if original and original_scheitert:
                raise RuntimeError("Probe: das Original ließ sich nicht rechnen")
            if spannungsfeld is not None:
                spannungsfeld.update(
                    knoten=knoten,
                    tetraeder=tetraeder,
                    werte=np.array([1.0, 4.0 if original else 2.0]),
                )
            if bruchfeld is not None:
                from voxwerk.strength.bruchgefahr import Bruchgefahr

                assert not original  # am vollen Bauraum fragt niemand danach
                bruchfeld["bruchgefahr"] = Bruchgefahr(
                    knoten,
                    tetraeder,
                    np.full(5, 0.1),
                    np.ones(5, bool),
                    (1, 1, 1),
                    0.1,
                    "schub",
                    "",
                    2.0,
                )
            return Netznachweis(
                nachgiebigkeit_netz=1.0,
                auslastung_netz=0.1,
                tetraeder=2,
                freiheitsgrade=15,
                elementgroesse_mm=2.0,
                sekunden=0.1,
            )

        return ersatz, aufrufe

    def test_die_datei_liegt_im_laufordner(self, tmp_path, monkeypatch) -> None:
        from voxwerk import projekt as modul
        from voxwerk.cli import haupt
        from voxwerk.config import projektdatei as pd

        ersatz, aufrufe = self._ersatz()
        monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
        projekt = self._projekt(tmp_path)
        haupt(["rechne", str(projekt), "--still"])
        assert len(aufrufe) == 2  # optimiert und Original
        n = lies_netzspannung(pd.ergebnisordner(projekt) / "lauf_001" / "spannung_netz.npz")
        assert n.hat("optimiert") and n.hat("original")
        assert n.feld("optimiert")[2].tolist() == [1.0, 2.0]
        assert n.feld("original")[2].tolist() == [1.0, 4.0]
        from voxwerk.strength.bruchgefahr import lies_bruchgefahr

        b = lies_bruchgefahr(pd.ergebnisordner(projekt) / "lauf_001" / "bruchgefahr.npz")
        assert b.hoechste == 0.1 and b.mode == "schub"

    def test_scheitert_das_original_bleibt_das_optimierte_feld(self, tmp_path, monkeypatch) -> None:
        from voxwerk import projekt as modul
        from voxwerk.cli import haupt
        from voxwerk.config import projektdatei as pd

        ersatz, _ = self._ersatz(original_scheitert=True)
        monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
        projekt = self._projekt(tmp_path)
        haupt(["rechne", str(projekt), "--still"])
        lauf = pd.ergebnisordner(projekt) / "lauf_001"
        n = lies_netzspannung(lauf / "spannung_netz.npz")
        assert n.hat("optimiert") and not n.hat("original")
        assert "Original ließ sich am Netz nicht berechnen" in (lauf / "bericht.html").read_text(
            encoding="utf-8"
        )

    def test_kein_original_rechnet_nur_das_optimierte_teil(self, tmp_path, monkeypatch) -> None:
        from voxwerk import projekt as modul
        from voxwerk.cli import haupt
        from voxwerk.config import projektdatei as pd

        ersatz, aufrufe = self._ersatz()
        monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
        projekt = self._projekt(tmp_path)
        haupt(["rechne", str(projekt), "--still", "--kein-original"])
        assert len(aufrufe) == 1  # nur das optimierte Teil
        lauf = pd.ergebnisordner(projekt) / "lauf_001"
        n = lies_netzspannung(lauf / "spannung_netz.npz")
        assert n.hat("optimiert") and not n.hat("original")
        # Abgewählt ist keine Störung: keine Warnung im Bericht
        assert "Original ließ sich am Netz nicht berechnen" not in (
            lauf / "bericht.html"
        ).read_text(encoding="utf-8")

    def test_die_projektoption_schaltet_das_original_ab(self, tmp_path, monkeypatch) -> None:
        from voxwerk import projekt as modul
        from voxwerk.cli import haupt

        ersatz, aufrufe = self._ersatz()
        monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
        projekt = self._projekt(tmp_path, original_spannung=False)
        haupt(["rechne", str(projekt), "--still"])
        assert len(aufrufe) == 1

    def test_ohne_schalter_und_ohne_option_rechnet_das_original(
        self, tmp_path, monkeypatch
    ) -> None:
        from voxwerk import projekt as modul
        from voxwerk.cli import haupt

        ersatz, aufrufe = self._ersatz()
        monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
        haupt(["rechne", str(self._projekt(tmp_path)), "--still"])
        assert len(aufrufe) == 2

    def test_abgewaehlt_wird_auch_der_zwischenspeicher_nicht_gelesen(
        self, tmp_path, monkeypatch
    ) -> None:
        """Mit Schalter aus steht das Original nie in der Ausgabe, auch nicht aus dem Speicher."""
        from voxwerk import projekt as modul
        from voxwerk.cli import haupt
        from voxwerk.config import projektdatei as pd

        ersatz, aufrufe = self._ersatz()
        monkeypatch.setattr(modul, "nachweis_am_netz", ersatz)
        projekt = self._projekt(tmp_path)
        haupt(["rechne", str(projekt), "--still"])  # legt es ab
        haupt(["rechne", str(projekt), "--still", "--kein-original"])
        n = lies_netzspannung(pd.ergebnisordner(projekt) / "lauf_002" / "spannung_netz.npz")
        assert n.hat("optimiert") and not n.hat("original")

    def test_ohne_nachweis_gibt_es_keine_datei(self, tmp_path) -> None:
        from voxwerk.cli import haupt
        from voxwerk.config import projektdatei as pd

        projekt = self._projekt(tmp_path)
        haupt(["rechne", str(projekt), "--still", "--kein-nachweis"])
        assert not (pd.ergebnisordner(projekt) / "lauf_001" / "spannung_netz.npz").exists()


class TestSkalaBisZumQuantil:
    """Einzelne Spitzen (Kanten, Lasteinleitung) sollen die Farbskala nicht auseinanderziehen.

    Gemessen an „Winkel test" (1,5 mm): Höchstwert am Netz 4,755 MPa, 99,9-%-Wert 2,324 MPa, Median
    0,663 MPa. Bis zum Höchstwert wäre fast das ganze Teil blau gewesen.
    """

    def test_das_gewichtete_quantil_folgt_den_gewichten(self) -> None:
        from voxwerk.strength.netzspannung import gewichtetes_quantil

        werte = np.array([1.0, 2.0, 3.0, 100.0])
        gleich = np.ones(4)
        assert gewichtetes_quantil(werte, gleich, 0.5) == 2.0
        assert gewichtetes_quantil(werte, gleich, 1.0) == 100.0
        # Die Spitze trägt fast kein Volumen: Das 99-%-Quantil ignoriert sie
        gewichte = np.array([100.0, 100.0, 100.0, 0.1])
        assert gewichtetes_quantil(werte, gewichte, 0.99) == 3.0

    def test_ein_leeres_feld_gibt_null(self) -> None:
        from voxwerk.strength.netzspannung import gewichtetes_quantil

        assert gewichtetes_quantil(np.array([]), np.array([]), 0.9) == 0.0

    def test_das_quantil_muss_zwischen_null_und_eins_liegen(self) -> None:
        from voxwerk.strength.netzspannung import gewichtetes_quantil

        with pytest.raises(ValueError, match="Quantil"):
            gewichtetes_quantil(np.array([1.0]), np.array([1.0]), 1.5)

    def _viele(self, tmp_path):
        """1000 gleich große Tetraeder: eines mit der Spitze 100, der Rest bei 1."""
        k = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=np.float64)
        knoten = np.vstack([k + [i * 2.0, 0, 0] for i in range(1000)])
        tetraeder = np.arange(4000).reshape(1000, 4)
        werte = np.ones(1000)
        werte[0] = 100.0
        datei = tmp_path / "n.npz"
        schreibe_netzspannung(datei, original=None, optimiert=(knoten, tetraeder, werte))
        return lies_netzspannung(datei)

    def test_die_skala_liegt_unter_der_spitze(self, tmp_path) -> None:
        n = self._viele(tmp_path)
        assert n.spitze == pytest.approx(100.0)
        assert n.skala == pytest.approx(1.0)
        assert n.skala_max == pytest.approx(100.0)  # der alte Höchstwert bleibt abrufbar

    def test_ohne_spitze_ist_die_skala_der_hoechstwert(self, tmp_path) -> None:
        knoten = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1]], dtype=np.float64)
        schreibe_netzspannung(
            tmp_path / "n.npz",
            original=None,
            optimiert=(knoten, np.array([[0, 1, 2, 3]]), np.array([5.0])),
        )
        n = lies_netzspannung(tmp_path / "n.npz")
        assert n.skala == pytest.approx(5.0) and n.spitze == pytest.approx(5.0)
