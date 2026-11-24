# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Kommandozeile rechnet die Spannung am Original nur auf Wunsch (24.11.2026).

Das Fenster rechnet sie seit dem 24.11.2026 nicht mehr von selbst: Die zweite Netzrechnung kostete
am Wandwinkel 13 von 21 Minuten nach der Optimierung und dient nur der Ansicht. Damit ein Lauf von
der Kommandozeile mit einem Lauf im Fenster vergleichbar bleibt, gilt dieselbe Voreinstellung:
`--mit-original` schaltet sie ein; `--kein-original` bleibt als Schalter erlaubt (er sagt jetzt, was
ohnehin gilt).
"""

from __future__ import annotations

import pytest

from voxwerk import cli


@pytest.fixture
def abgefangen(monkeypatch):
    """`rechne_projekt` durch eine Attrappe ersetzen und festhalten, womit es gerufen wird."""
    gerufen: list[dict] = []

    def attrappe(*args, **kwargs):
        gerufen.append(kwargs)
        return 0

    monkeypatch.setattr(cli, "rechne_projekt", attrappe)
    return gerufen


class TestRechne:
    def test_ohne_schalter_wird_das_original_nicht_gerechnet(self, tmp_path, abgefangen):
        cli.haupt(["rechne", str(tmp_path / "x.yaml"), "--still"])
        assert abgefangen[0]["kein_original"] is True

    def test_mit_original_rechnet_es(self, tmp_path, abgefangen):
        cli.haupt(["rechne", str(tmp_path / "x.yaml"), "--still", "--mit-original"])
        assert abgefangen[0]["kein_original"] is False

    def test_kein_original_bleibt_erlaubt_und_ergibt_dasselbe_wie_die_voreinstellung(
        self, tmp_path, abgefangen
    ):
        cli.haupt(["rechne", str(tmp_path / "x.yaml"), "--still", "--kein-original"])
        assert abgefangen[0]["kein_original"] is True

    def test_beide_schalter_zugleich_sind_ein_fehler(self, tmp_path, abgefangen):
        with pytest.raises(SystemExit):
            cli.haupt(["rechne", str(tmp_path / "x.yaml"), "--mit-original", "--kein-original"])
        assert abgefangen == []


class TestProjektBauen:
    def _gepackt(self, tmp_path, monkeypatch, *schalter):
        gepackt: list[dict] = []

        def attrappe(ziel, quelle, **kwargs):
            gepackt.append(kwargs)
            ziel.write_bytes(b"x")
            return ziel

        monkeypatch.setattr("voxwerk.config.projektdatei.packe_projekt", attrappe)
        (tmp_path / "k.yaml").write_text("version: 1\n", encoding="utf-8")
        cli.haupt(
            [
                "projekt-anlegen",
                str(tmp_path / "k.yaml"),
                "--ziel",
                str(tmp_path / "p.sopt"),
                *schalter,
            ]
        )
        return gepackt[0]

    def test_ein_neues_projekt_rechnet_das_original_nicht(self, tmp_path, monkeypatch):
        assert self._gepackt(tmp_path, monkeypatch)["original_spannung"] is False

    def test_mit_original_wird_gespeichert(self, tmp_path, monkeypatch):
        assert self._gepackt(tmp_path, monkeypatch, "--mit-original")["original_spannung"] is True

    def test_kein_original_wird_gespeichert_als_aus(self, tmp_path, monkeypatch):
        assert self._gepackt(tmp_path, monkeypatch, "--kein-original")["original_spannung"] is False
