# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein unerwarteter Fehler im Rechenfaden landet im Fehlerprotokoll (22.12.2026).

Die Fäden fangen ihre Fehler selbst ab, der Haken des Fensters sieht sie also nie. Bis dahin blieb
von einem Absturz nur eine Zeile. `conftest.py` lenkt `%LOCALAPPDATA%` in einen eigenen Ordner.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from voxwerk.fehlerprotokoll import protokoll_hinweis, standard_ordner

pytest.importorskip("PySide6")


def _absturz(*_a, **_k):
    raise RuntimeError(f"Probefehler in {Path.home()} und {str(Path.home())!r}")


def _eingabefehler(*_a, **_k):
    raise ValueError("Es fehlt ein Lager.")


def _numpyfehler(*_a, **_k):
    return np.zeros(3) + np.zeros(4)


def _lauf(tmp_path):
    from voxwerk.ui.qt.laufwerk import Laufwerk

    return Laufwerk(tmp_path / "k.yaml", tmp_path / "aus")


def _original(tmp_path):
    from voxwerk.ui.qt.laufwerk import OriginalWerk

    return OriginalWerk(tmp_path / "k.yaml")


def _step(tmp_path):
    from voxwerk.ui.qt.laufwerk import StepWerk

    return StepWerk(tmp_path, tmp_path / "a.step", 1.0)


def _fahre(werk) -> str:
    gemeldet: list[str] = []
    werk.gescheitert.connect(gemeldet.append)
    werk.run()  # im Aufrufer-Faden, ohne Qt-Schleife
    assert len(gemeldet) == 1
    return gemeldet[0]


WERKE = [
    (_lauf, "voxwerk.projekt.rechne_projekt"),
    (_original, "voxwerk.projekt.rechne_original_spannung"),
    (_step, "voxwerk.step_export.exportiere_ergebnis_step"),
]


@pytest.mark.parametrize(("baue", "ziel"), WERKE)
@pytest.mark.parametrize("fehler", [_absturz, _numpyfehler])
def test_ein_absturz_wird_protokolliert_und_der_ort_genannt(
    tmp_path, monkeypatch, baue, ziel, fehler
):
    monkeypatch.setattr(ziel, fehler)
    meldung = _fahre(baue(tmp_path))
    datei = Path(meldung.split("Protokoll: ")[1])
    text = datei.read_text(encoding="utf-8")
    assert "Traceback" in text and fehler.__name__ in text


@pytest.mark.parametrize(("baue", "ziel"), WERKE)
def test_eine_eigene_meldung_braucht_kein_protokoll(tmp_path, monkeypatch, baue, ziel):
    monkeypatch.setattr(ziel, _eingabefehler)
    assert _fahre(baue(tmp_path)).endswith("Es fehlt ein Lager.")
    assert not standard_ordner().exists()


def test_der_benutzerordner_steht_nicht_im_protokoll(tmp_path):
    try:
        _absturz()
    except RuntimeError as fehler:
        hinweis = protokoll_hinweis(fehler, tmp_path)
    text = Path(hinweis.split("Protokoll: ")[1]).read_text(encoding="utf-8")
    assert "Probefehler in ~ und '~'" in text
    assert str(Path.home()) not in text


def test_was_im_fenster_niemand_abfaengt_wird_immer_protokolliert(tmp_path):
    try:
        _eingabefehler()
    except ValueError as fehler:
        assert protokoll_hinweis(fehler, tmp_path) == ""
        assert "Protokoll: " in protokoll_hinweis(fehler, tmp_path, immer=True)


def test_laesst_sich_nichts_schreiben_bleibt_die_meldung(tmp_path):
    (tmp_path / "datei").write_text("")
    try:
        _absturz()
    except RuntimeError as fehler:
        assert protokoll_hinweis(fehler, tmp_path / "datei") == ""


def test_die_meldung_ist_auch_englisch():
    from voxwerk.ui.sprache import _uebersetze_en

    text = _uebersetze_en("ValueError: Es fehlt ein Lager.\n\nProtokoll: C:/x/fehler.log")
    assert text.endswith("\n\nLog: C:/x/fehler.log")
