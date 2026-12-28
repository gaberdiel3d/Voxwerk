# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Pfeil einer Kraft auf eine Bohrung: Er liegt am Rand der Bohrung, nicht im Leeren davor.

Nutzer (09.11.2026): "die Kräfte hängen eher am Mesh und nicht an der Oberfläche vom Bauteil".
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("pyvista")
pytest.importorskip("PySide6.QtWidgets")

from voxwerk.ui.qt.szene import _stirnseitenversatz  # noqa: E402


def _bohrung(achse: np.ndarray, radius: float = 7.5, laenge: float = 25.0) -> np.ndarray:
    """Knotenwolke auf dem Mantel eines Zylinders um den Ursprung."""
    achse = achse / np.linalg.norm(achse)
    hilfe = np.array([1.0, 0.0, 0.0]) if abs(achse[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(achse, hilfe)
    u /= np.linalg.norm(u)
    v = np.cross(achse, u)
    punkte = []
    for t in np.linspace(-laenge / 2, laenge / 2, 6):
        for w in np.linspace(0.0, 2 * np.pi, 16, endpoint=False):
            punkte.append(t * achse + radius * (np.cos(w) * u + np.sin(w) * v))
    return np.array(punkte)


def test_eine_senkrechte_bohrung_verschiebt_zur_oberen_stirnseite() -> None:
    punkte = _bohrung(np.array([0.0, 0.0, 1.0]))
    versatz = _stirnseitenversatz(punkte, punkte.mean(axis=0))
    assert versatz == pytest.approx([0.0, 0.0, 12.5], abs=1e-9)


def test_die_achse_wird_nach_oben_gerichtet() -> None:
    punkte = _bohrung(np.array([0.0, 0.0, -1.0]))
    versatz = _stirnseitenversatz(punkte, punkte.mean(axis=0))
    assert versatz[2] == pytest.approx(12.5)


def test_eine_flache_lastflaeche_wird_nicht_verschoben() -> None:
    x, y = np.meshgrid(np.linspace(0, 10, 6), np.linspace(0, 10, 6))
    punkte = np.column_stack([x.ravel(), y.ravel(), np.zeros(36)])
    assert np.allclose(_stirnseitenversatz(punkte, punkte.mean(axis=0)), 0.0)


def test_zu_wenige_punkte_geben_keinen_versatz() -> None:
    assert np.allclose(_stirnseitenversatz(np.zeros((2, 3)), np.zeros(3)), 0.0)


class TestTiefenschattierungBleibtNichtHaengen:
    """Die Tiefenschattierung gehört zu „Ergebnis" und „Spannung", nicht zu Entwurf und Original.

    Gemessen (09.11.2026): `Plotter.clear()` schaltet das Eye-Dome-Lighting nicht ab. Wer erst
    „Ergebnis" und dann „Spannung" wählte, bekam die Skala verschmiert (Nutzer: "das Diagramm ist
    immer noch verschwommen"); in einem frischen Plotter fiel das nicht auf.
    """

    @staticmethod
    def _edl_an(plotter) -> bool:
        return getattr(plotter.renderer._render_passes, "_edl_pass", None) is not None

    def _vorbereiten(self, tmp_path, monkeypatch):
        from types import SimpleNamespace

        import pyvista as pv
        import trimesh

        from voxwerk.core import Gitter
        from voxwerk.strength.spannungsbild import Spannungsbild, schreibe_spannungsbild
        from voxwerk.ui.qt import szene

        monkeypatch.setattr(szene, "_zeichne_kraefte", lambda *a, **k: 0)
        gitter = Gitter(4, 4, 4, h_mm=1.0)
        werte = np.full(gitter.nel, 1.0)
        schreibe_spannungsbild(tmp_path / "s.npz", Spannungsbild(werte, werte), gitter)
        box = trimesh.creation.box(extents=(3.0, 3.0, 3.0))
        box.apply_translation([2.0, 2.0, 2.0])
        box.export(tmp_path / "n.stl")
        aufbau = SimpleNamespace(
            aufgabe=SimpleNamespace(
                gitter=gitter,
                gesperrte_dofs=np.array([], dtype=int),
                lastfaelle=(),
                zonen=SimpleNamespace(fest=np.zeros(gitter.nel, dtype=bool)),
            )
        )
        return pv.Plotter(off_screen=True), aufbau, szene

    def test_spannung_hat_sie_das_ergebnis_nicht(self, tmp_path, monkeypatch) -> None:
        """Nutzer, 02.12.2026: Auf dem hellen Hintergrund machte die Tiefenschattierung das Gold des
        Ergebnisses schmutzig braun; dort geben jetzt die Lichter die Tiefe."""
        plotter, aufbau, szene = self._vorbereiten(tmp_path, monkeypatch)
        szene.zeichne_ergebnis(plotter, aufbau, tmp_path / "n.stl", {})
        assert not self._edl_an(plotter)
        szene.zeichne_spannung(plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "n.stl")
        assert self._edl_an(plotter)

    def test_die_vorschau_schaltet_sie_ebenfalls_aus(self, tmp_path, monkeypatch) -> None:
        plotter, aufbau, szene = self._vorbereiten(tmp_path, monkeypatch)
        szene.zeichne_ergebnis(plotter, aufbau, tmp_path / "n.stl", {})
        monkeypatch.setattr(szene, "_zeichne_bauteil", lambda *a, **k: 0)
        szene.zeichne_vorschau(plotter, SimpleNamespace(system=None, geometrie=None))
        assert not self._edl_an(plotter)


class TestNetzMitMehrerenKoerpern:
    """Audit B36 (05.12.2026): `trimesh.load` gibt für eine Datei mit mehreren Körpern eine
    Szene zurück, die keine `vertices` hat; das Ergebnis und die Spannung fielen dann um."""

    def test_ergebnis_und_spannung_laden_eine_szene_als_ein_netz(self, tmp_path, monkeypatch):
        import trimesh

        plotter, aufbau, szene = TestTiefenschattierungBleibtNichtHaengen._vorbereiten(
            None, tmp_path, monkeypatch
        )
        a = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
        b = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
        a.apply_translation([1.0, 1.0, 1.0])
        b.apply_translation([3.0, 3.0, 3.0])
        trimesh.Scene([a, b]).export(tmp_path / "zwei.glb")
        assert isinstance(trimesh.load(str(tmp_path / "zwei.glb")), trimesh.Scene)
        szene.zeichne_ergebnis(plotter, aufbau, tmp_path / "zwei.glb", {})
        szene.zeichne_spannung(
            plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "zwei.glb"
        )


class TestSkalaIstKeinVtkAkteur:
    """Die Skala zeichnet Qt neben dem Bild (`ui/qt/farbskala.py`), nicht VTK im Bild.

    Gemessen (09.11.2026): Die Tiefenschattierung gab der VTK-Skala einen Schatten, eine zweite
    Renderebene ließ sie verschwinden. Die Spannungsansicht behält die Tiefenschattierung.
    """

    def test_im_bild_steht_keine_vtk_skala_und_der_hoechstwert_kommt_zurueck(
        self, tmp_path, monkeypatch
    ) -> None:
        plotter, aufbau, szene = TestTiefenschattierungBleibtNichtHaengen()._vorbereiten(
            tmp_path, monkeypatch
        )
        gezeigt = szene.zeichne_spannung(
            plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "n.stl"
        )
        assert len(plotter.scalar_bars) == 0
        assert gezeigt["skala_max"] == pytest.approx(1.0)

    def test_die_spannungsansicht_hat_die_tiefenschattierung(self, tmp_path, monkeypatch) -> None:
        plotter, aufbau, szene = TestTiefenschattierungBleibtNichtHaengen()._vorbereiten(
            tmp_path, monkeypatch
        )
        szene.zeichne_spannung(plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "n.stl")
        assert TestTiefenschattierungBleibtNichtHaengen._edl_an(plotter)


class TestSpannungAmTetraedernetz:
    """Mit `spannung_netz.npz` zeigt die Ansicht die Werte des Nachweises statt der Voxelwerte."""

    def _netzdatei(self, tmp_path, werte_optimiert, werte_original=None):
        from voxwerk.strength.netzspannung import schreibe_netzspannung

        knoten = np.array([[0, 0, 0], [3, 0, 0], [0, 3, 0], [0, 0, 3], [3, 3, 3]], dtype=np.float64)
        tetraeder = np.array([[0, 1, 2, 3], [1, 2, 3, 4]], dtype=np.int64)

        def feld(w):
            return None if w is None else (knoten, tetraeder, np.asarray(w, dtype=np.float64))

        datei = tmp_path / "spannung_netz.npz"
        schreibe_netzspannung(datei, original=feld(werte_original), optimiert=feld(werte_optimiert))
        return datei

    def test_die_netzwerte_bestimmen_die_skala(self, tmp_path, monkeypatch) -> None:
        plotter, aufbau, szene = TestTiefenschattierungBleibtNichtHaengen()._vorbereiten(
            tmp_path, monkeypatch
        )
        netz = self._netzdatei(tmp_path, [4.0, 9.0], [2.0, 3.0])
        gezeigt = szene.zeichne_spannung(
            plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "n.stl", netzdatei=netz
        )
        assert gezeigt["netz"] == 1.0
        assert gezeigt["skala_max"] == pytest.approx(9.0)

    def test_ohne_datei_bleiben_es_die_voxelwerte(self, tmp_path, monkeypatch) -> None:
        plotter, aufbau, szene = TestTiefenschattierungBleibtNichtHaengen()._vorbereiten(
            tmp_path, monkeypatch
        )
        gezeigt = szene.zeichne_spannung(
            plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "n.stl", netzdatei=None
        )
        assert gezeigt["netz"] == 0.0
        assert gezeigt["skala_max"] == pytest.approx(1.0)

    def test_fehlt_die_seite_im_netz_gelten_die_voxelwerte(self, tmp_path, monkeypatch) -> None:
        plotter, aufbau, szene = TestTiefenschattierungBleibtNichtHaengen()._vorbereiten(
            tmp_path, monkeypatch
        )
        netz = self._netzdatei(tmp_path, None, [2.0, 3.0])  # nur das Original ist am Netz gerechnet
        gezeigt = szene.zeichne_spannung(
            plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "n.stl", netzdatei=netz
        )
        assert gezeigt["netz"] == 0.0
        assert gezeigt["skala_max"] == pytest.approx(1.0)

    def test_ein_eigens_gerechnetes_original_geht_in_die_skala_ein(
        self, tmp_path, monkeypatch
    ) -> None:
        """Audit B16 (04.12.2026): Dieselbe Skala wie die Ansicht „Spannung Original“.

        Fehlt die Originalseite im Lauf, aber ist sie eigens gerechnet (Knopf, Zwischenspeicher),
        nahm „Spannung optimiert“ den ungedeckelten Voxelwert des Originals; die Originalansicht
        nahm das Quantil beider Netze.
        """
        from voxwerk.strength.netzspannung import Netzspannung

        plotter, aufbau, szene = TestTiefenschattierungBleibtNichtHaengen()._vorbereiten(
            tmp_path, monkeypatch
        )
        netz = self._netzdatei(tmp_path, [4.0, 9.0])  # nur das optimierte Teil
        knoten = np.array([[0, 0, 0], [3, 0, 0], [0, 3, 0], [0, 0, 3], [3, 3, 3]], dtype=float)
        tetraeder = np.array([[0, 1, 2, 3], [1, 2, 3, 4]], dtype=np.int64)
        original = (knoten, tetraeder, np.array([2.0, 30.0]))
        optimiert = (knoten, tetraeder, np.array([4.0, 9.0]))
        gezeigt = szene.zeichne_spannung(
            plotter,
            aufbau,
            tmp_path / "s.npz",
            "optimiert",
            tmp_path / "n.stl",
            netzdatei=netz,
            ergaenzung={"original": original},
        )
        erwartet = Netzspannung({"original": original, "optimiert": optimiert})
        assert gezeigt["skala_max"] == pytest.approx(erwartet.skala)
        assert gezeigt["spitze"] == pytest.approx(erwartet.spitze)

    def test_eine_kaputte_netzdatei_faellt_auf_die_voxelwerte_zurueck(
        self, tmp_path, monkeypatch
    ) -> None:
        plotter, aufbau, szene = TestTiefenschattierungBleibtNichtHaengen()._vorbereiten(
            tmp_path, monkeypatch
        )
        kaputt = tmp_path / "spannung_netz.npz"
        kaputt.write_bytes(b"kein npz")
        gezeigt = szene.zeichne_spannung(
            plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "n.stl", netzdatei=kaputt
        )
        assert gezeigt["netz"] == 0.0


class TestEinPfeilJeStelle:
    """Eine Kraft an mehreren Stellen bekommt an jeder Stelle einen kleineren Pfeil.

    Nutzer, 21.11.2026: „die Pfeile sollten kleiner sein; wenn man mehrere Stellen markiert,
    sollte an jeder Stelle die Kraft mit einem Pfeil angezeigt werden“.
    """

    @staticmethod
    def _aufgabe(stellen: list[tuple[float, float, float]]):
        from voxwerk.core import Gitter, Lastfall

        gitter = Gitter(20, 6, 6, h_mm=1.0)
        koord = gitter.knotenkoordinaten()
        kraft = np.zeros(gitter.ndof)
        for ort in stellen:
            # Eine kleine Fläche aus 2 x 2 Knoten um den Ort, Kraft in -z.
            nah = np.flatnonzero(
                (np.abs(koord[:, 0] - ort[0]) <= 1.0)
                & (np.abs(koord[:, 1] - ort[1]) <= 1.0)
                & (np.abs(koord[:, 2] - ort[2]) < 1e-9)
            )
            kraft[3 * nah + 2] = -1.0
        aufgabe = SimpleNamespace(gitter=gitter, lastfaelle=(Lastfall(1, kraft),))
        return aufgabe, koord

    @staticmethod
    def _pfeile(plotter) -> dict:
        return {
            name: akteur
            for name, akteur in plotter.renderer.actors.items()
            if name.startswith("kraft") and name != "kraftpfeil"
        }

    def test_eine_stelle_ein_pfeil(self) -> None:
        import pyvista as pv

        from voxwerk.ui.qt import szene

        aufgabe, koord = self._aufgabe([(3.0, 3.0, 5.0)])
        plotter = pv.Plotter(off_screen=True)
        anzahl = szene._zeichne_kraefte(plotter, aufgabe, koord, mit_punkten=False)
        assert anzahl == 1
        assert len(self._pfeile(plotter)) == 1

    def test_zwei_entfernte_stellen_zwei_pfeile(self) -> None:
        import pyvista as pv

        from voxwerk.ui.qt import szene

        aufgabe, koord = self._aufgabe([(3.0, 3.0, 5.0), (15.0, 3.0, 5.0)])
        plotter = pv.Plotter(off_screen=True)
        assert szene._zeichne_kraefte(plotter, aufgabe, koord, mit_punkten=False) == 2
        assert len(self._pfeile(plotter)) == 2

    def test_pfeile_bei_mehreren_stellen_sind_kleiner(self) -> None:
        import pyvista as pv

        from voxwerk.ui.qt import szene

        einzeln, koord = self._aufgabe([(3.0, 3.0, 5.0)])
        p1 = pv.Plotter(off_screen=True)
        szene._zeichne_kraefte(p1, einzeln, koord, mit_punkten=False)
        mehrere, koord = self._aufgabe([(3.0, 3.0, 5.0), (15.0, 3.0, 5.0)])
        p2 = pv.Plotter(off_screen=True)
        szene._zeichne_kraefte(p2, mehrere, koord, mit_punkten=False)

        def laenge(plotter) -> float:
            akteur = next(iter(self._pfeile(plotter).values()))
            return float(np.ptp(akteur.GetMapper().GetInput().points[:, 2]))

        assert laenge(p2) < laenge(p1)

    def test_der_einzelne_pfeil_ist_kleiner_als_vorher(self) -> None:
        from voxwerk.ui.qt import szene

        assert szene.PFEILANTEIL < 0.18
        assert szene.PFEILANTEIL_MEHRERE < szene.PFEILANTEIL

    def test_gruppen_trennen_entfernte_punkte(self) -> None:
        from voxwerk.ui.qt.szene import _gruppen

        punkte = np.array([[0, 0, 0], [1, 0, 0], [10, 0, 0], [11, 0, 0], [20, 0, 0]], float)
        gruppen = _gruppen(punkte, 2.5)
        assert sorted(len(g) for g in gruppen) == [1, 2, 2]
        assert len(_gruppen(punkte[:1], 2.5)) == 1


def test_der_kamerabeobachter_haelt_die_ansicht_nicht_fest() -> None:
    """Audit B28 (04.12.2026): Der Beobachter an der VTK-Kamera hielt die Ansicht stark; VTK hält
    den Beobachter, und diesen Kreis sieht die Speicherbereinigung nicht."""
    import gc
    import weakref

    import pyvista as pv

    from voxwerk.ui.qt import szene

    ansicht = pv.Plotter(off_screen=True)
    szene._beobachte_kamera(ansicht)
    ref = weakref.ref(ansicht)
    ansicht.close()
    del ansicht
    gc.collect()
    assert ref() is None
