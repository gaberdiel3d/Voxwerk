"""Pfeil einer Kraft auf eine Bohrung: Er liegt am Rand der Bohrung, nicht im Leeren davor.

Nutzer (09.11.2026): "die Kräfte hängen eher am Mesh und nicht an der Oberfläche vom Bauteil".
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

pytest.importorskip("pyvista")
pytest.importorskip("PySide6.QtWidgets")

from strukturoptimierer.ui.qt.szene import _stirnseitenversatz  # noqa: E402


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

        from strukturoptimierer.core import Gitter
        from strukturoptimierer.strength.spannungsbild import Spannungsbild, schreibe_spannungsbild
        from strukturoptimierer.ui.qt import szene

        monkeypatch.setattr(szene, "_zeichne_kraefte", lambda *a, **k: 0)
        gitter = Gitter(4, 4, 4, h_mm=1.0)
        werte = np.full(gitter.nel, 1.0)
        schreibe_spannungsbild(tmp_path / "s.npz", Spannungsbild(werte, werte), gitter)
        box = trimesh.creation.box(extents=(3.0, 3.0, 3.0))
        box.apply_translation([2.0, 2.0, 2.0])
        box.export(tmp_path / "n.stl")
        aufbau = SimpleNamespace(
            aufgabe=SimpleNamespace(
                gitter=gitter, gesperrte_dofs=np.array([], dtype=int), lastfaelle=()
            )
        )
        return pv.Plotter(off_screen=True), aufbau, szene

    def test_ergebnis_und_spannung_haben_sie(self, tmp_path, monkeypatch) -> None:
        plotter, aufbau, szene = self._vorbereiten(tmp_path, monkeypatch)
        szene.zeichne_ergebnis(plotter, aufbau, tmp_path / "n.stl", {})
        assert self._edl_an(plotter)
        szene.zeichne_spannung(plotter, aufbau, tmp_path / "s.npz", "optimiert", tmp_path / "n.stl")
        assert self._edl_an(plotter)

    def test_die_vorschau_schaltet_sie_ebenfalls_aus(self, tmp_path, monkeypatch) -> None:
        plotter, aufbau, szene = self._vorbereiten(tmp_path, monkeypatch)
        szene.zeichne_ergebnis(plotter, aufbau, tmp_path / "n.stl", {})
        monkeypatch.setattr(szene, "_zeichne_bauteil", lambda *a, **k: 0)
        szene.zeichne_vorschau(plotter, SimpleNamespace(system=None, geometrie=None))
        assert not self._edl_an(plotter)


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
        from strukturoptimierer.strength.netzspannung import schreibe_netzspannung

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
