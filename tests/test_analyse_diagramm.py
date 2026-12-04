# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Diagramm der Schnellanalyse: größte Reduktion je Sicherheitsfaktor."""

from __future__ import annotations

from pathlib import Path

import pytest

from voxwerk.analyse.ablauf import Analyseergebnis
from voxwerk.analyse.diagramm import zeichne_diagramm
from voxwerk.analyse.schnell import (
    Stuetzpunkt,
    bestimme_haltegrenze,
    haltegrenzen_je_sicherheit,
    sicherheitsraster,
)

PNG = b"\x89PNG\r\n\x1a\n"


def ergebnis(punkte: list[Stuetzpunkt], voll: float, sicherheit: float = 2.0) -> Analyseergebnis:
    raster = sicherheitsraster(voll, anzahl=20)
    return Analyseergebnis(
        haltegrenze=bestimme_haltegrenze(punkte, voll, sicherheit=sicherheit),
        auslastung_voll=voll,
        stuetzpunkte=tuple(punkte),
        voxelkante_mm=2.0,
        elemente=1000,
        sicherheit=sicherheit,
        sekunden=1.0,
        auslastung_voll_gitter_mm=2.0,
        sicherheiten=raster,
        grenzen=haltegrenzen_je_sicherheit(punkte, voll, raster),
    )


def potenz(a: float) -> list[Stuetzpunkt]:
    return [Stuetzpunkt(r, (1.0 - r / 100.0) ** -a) for r in (40.0, 70.0, 85.0)]


class TestDiagramm:
    def test_englisches_diagramm_uebersetzt_auch_legende_und_markierung(self):
        from voxwerk.analyse.diagramm import baue_figur
        from voxwerk.ui.sprache import setze_sprache, sprache

        vorher = sprache()
        try:
            setze_sprache("en")
            achse = baue_figur(ergebnis(potenz(0.7), 0.02)).axes[0]
            assert achse.get_title() == "Weight reduction estimate"
            assert achse.get_xlabel() == "Safety factor [–]"
            assert achse.get_ylabel() == "Maximum weight reduction (%)"
            assert {t.get_text() for t in achse.get_legend().get_texts()} == {
                "Range of the estimate",
                "estimated limit",
                "Lower bound",
            }
            assert any(t.get_text().startswith("Factor 2:") for t in achse.texts)
            assert any(t.get_text().startswith("Dashes mark") for t in achse.texts)
        finally:
            setze_sprache(vorher)

    def test_schreibt_ein_png(self, tmp_path: Path):
        pfad = tmp_path / "linie.png"
        zeichne_diagramm(ergebnis(potenz(0.7), 0.1), pfad)
        assert pfad.read_bytes()[:8] == PNG and pfad.stat().st_size > 2000

    def test_auch_ohne_grenze_im_untersuchten_bereich(self, tmp_path: Path):
        """Alle Punkte der Linie sind `mindestens`: gestrichelt gezeichnet, kein Absturz."""
        pfad = tmp_path / "a.png"
        zeichne_diagramm(ergebnis(potenz(0.7), 0.02), pfad)
        assert pfad.stat().st_size > 2000

    def test_der_volle_raum_haelt_nicht(self, tmp_path: Path):
        pfad = tmp_path / "b.png"
        zeichne_diagramm(ergebnis(potenz(0.7), 1.4), pfad)
        assert pfad.stat().st_size > 2000

    def test_flache_kurve_zeigt_den_text_statt_einer_linie(self, tmp_path: Path):
        punkte = [Stuetzpunkt(r, 6.6) for r in (40.0, 70.0, 85.0)]
        pfad = tmp_path / "c.png"
        zeichne_diagramm(ergebnis(punkte, 0.49), pfad)
        assert pfad.stat().st_size > 2000

    def test_ein_ergebnis_ohne_linie_wird_gemeldet(self, tmp_path: Path):
        e = ergebnis(potenz(0.7), 0.1)
        leer = Analyseergebnis(**{**e.__dict__, "sicherheiten": (), "grenzen": ()})
        with pytest.raises(ValueError, match="Linie"):
            zeichne_diagramm(leer, tmp_path / "d.png")

    def test_verwendet_kein_pyplot_und_aendert_keinen_globalen_zustand(self, tmp_path: Path):
        import sys

        vorher = "matplotlib.pyplot" in sys.modules
        zeichne_diagramm(ergebnis(potenz(0.7), 0.1), tmp_path / "e.png")
        assert ("matplotlib.pyplot" in sys.modules) == vorher


class TestLegende:
    """Die Legende liegt neben dem Diagramm, nicht über der Linie (Nutzer, 19.11.2026)."""

    @pytest.mark.parametrize("voll", [0.1, 0.02])
    def test_die_legende_ueberdeckt_die_zeichenflaeche_nicht(self, voll: float):
        from voxwerk.analyse.diagramm import baue_figur

        bild = baue_figur(ergebnis(potenz(0.7), voll))
        bild.canvas.draw()
        achse = bild.axes[0]
        legende = achse.get_legend()
        assert legende is not None
        lb = legende.get_window_extent()
        ab = achse.get_window_extent()
        assert lb.y1 <= ab.y0 + 1, "die Legende muss unter der Zeichenfläche stehen"
        figur = bild.bbox
        assert lb.x0 >= figur.x0 and lb.x1 <= figur.x1 and lb.y0 >= figur.y0
