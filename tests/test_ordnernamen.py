# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ordner, die der Nutzer sieht, heißen in der Sprache des Programms (Nutzer, 01.01.2027).

Gelesen werden immer beide Sprachen: Ein Archiv kann von jemandem mit anderer Sprache kommen, und
die Sprache lässt sich umstellen.
"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_ui_laeufe import (  # noqa: F401
    _dialoge,
    _lauf,
    anwendung,
    eigene_ordner,
    fenster,
    projekt,
)

from voxwerk import ordnernamen
from voxwerk.config import projektdatei as pd
from voxwerk.ui.sprache import setze_sprache


@pytest.fixture
def englisch():
    setze_sprache("en")
    yield
    setze_sprache("de")


def test_deutsch_bleibt_wie_bisher() -> None:
    assert ordnernamen.ergebnis() == "ergebnis"
    assert ordnernamen.runde(2) == "runde_2"
    assert ordnernamen.archiv("Teil") == "Teil_ergebnisse"
    assert ordnernamen.lauf(3) == "lauf_003"


def test_englisch(englisch) -> None:
    assert ordnernamen.ergebnis() == "results"
    assert ordnernamen.runde(2) == "round_2"
    assert ordnernamen.archiv("Teil") == "Teil_results"
    assert ordnernamen.lauf(3) == "run_003"


def test_jede_sprache_hat_ihre_namen() -> None:
    from voxwerk.ui.sprache import SPRACHEN

    for tabelle in (
        ordnernamen.ERGEBNIS,
        ordnernamen.RUNDE,
        ordnernamen.ARCHIV,
        ordnernamen.LAUF,
    ):
        assert set(tabelle) == set(SPRACHEN)


@pytest.mark.parametrize(
    ("name", "nummer"),
    [("lauf_007", 7), ("run_012", 12), ("run_x", None), ("runde_1", None), ("bilder", None)],
)
def test_laufnummer_aus_beiden_sprachen(name: str, nummer: int | None) -> None:
    assert ordnernamen.laufnummer(name) == nummer


@pytest.mark.parametrize("gepackt_auf", ["de", "en"])
def test_ein_ausgepacktes_archiv_bringt_seine_laeufe_in_jeder_sprache_mit(
    projekt: Path,  # noqa: F811
    tmp_path: Path,
    gepackt_auf: str,
) -> None:
    _lauf(projekt, 1, "bestanden")
    _lauf(projekt, 2, "bestanden")
    try:
        setze_sprache(gepackt_auf)
        archiv = pd.packe_archiv(projekt, tmp_path / "weiter.zip")
    finally:
        setze_sprache("de")
    vorn = {"de": "Teil_ergebnisse/lauf_001/", "en": "Teil_results/run_001/"}[gepackt_auf]
    with zipfile.ZipFile(archiv) as z:
        assert vorn + "ergebnis.stl" in z.namelist()
        z.extractall(tmp_path / "anderswo")
    assert [x.nummer for x in pd.lies_laeufe(tmp_path / "anderswo" / "Teil.sopt")] == [1, 2]


def test_fortsetzen_findet_den_ordner_der_anderen_sprache(tmp_path: Path) -> None:
    """Im englischen Fenster gerechnet, auf der Kommandozeile (deutsch) fortgesetzt."""
    from voxwerk.cli import fortsetze

    (tmp_path / "results").mkdir()
    (tmp_path / "results" / "checkpoint.npz").write_bytes(b"kein Archiv")
    args = SimpleNamespace(konfiguration=str(tmp_path / "x.yaml"), ausgabe=None)
    with pytest.raises(Exception) as fehler:  # noqa: PT011 -- gefunden, aber unlesbar
        fortsetze(args)
    assert not isinstance(fehler.value, FileNotFoundError)
    shutil.rmtree(tmp_path / "results")
    with pytest.raises(FileNotFoundError, match="'.*ergebnis'"):
        fortsetze(args)


@pytest.mark.parametrize(("sprache", "name"), [("de", "ergebnis"), ("en", "results")])
def test_das_fenster_rechnet_in_den_ordner_seiner_sprache(
    fenster,  # noqa: F811
    projekt: Path,  # noqa: F811
    monkeypatch,
    sprache: str,
    name: str,
) -> None:
    _dialoge(monkeypatch)
    fenster.oeffne(projekt.parent / "alt" / "lauf.yaml")
    monkeypatch.setattr(fenster, "_starte_laufwerk", lambda **_k: None)
    try:
        setze_sprache(sprache)
        fenster._generieren()
    finally:
        setze_sprache("de")
    assert Path(fenster._letzter_lauf["ziel"]) == projekt.parent / "alt" / name
