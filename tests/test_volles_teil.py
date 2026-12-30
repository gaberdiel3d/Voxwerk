# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Hält das Bauteil schon ohne Gewichtsreduktion nicht, sagt es das Programm vor dem Lauf.

Nutzer, 30.12.2026: Halter1 war voll am Netz zu 94 bis 103 % ausgenutzt, das Voxelmodell sagte 81 %.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from test_original_spannung import konfig  # noqa: F401  (Fixture)
from test_weiterrechnen import TestImFenster as _Fenster
from test_weiterrechnen import anwendung, fenster  # noqa: F401  (Fixtures)

from voxwerk import projekt
from voxwerk.config.lesen import lies_konfiguration
from voxwerk.geometry_in.aufbau import baue_aufgabe
from voxwerk.optimize.nachrechnung import voll_text
from voxwerk.validation.am_netz import Netznachweis


@pytest.fixture
def pruefe(konfig, monkeypatch):  # noqa: F811
    """`pruefe_volles_teil` mit festen Auslastungen; die Aufrufe des Netznachweises zählen mit."""
    aufrufe: list[int] = []

    def fahre(voxel: float, netz: float | None, **angaben):
        monkeypatch.setattr(
            projekt,
            "_voller_entwurfsraum",
            lambda *_a: {"auslastung": voxel, "von_mises": None, "kontaktmengen": None},
        )

        def am_netz(*_a, **_k):
            aufrufe.append(1)
            if netz is None:
                return {}, Netznachweis(grund="fTetWild fehlt")
            return {}, Netznachweis(auslastung_netz=netz, tetraeder=1)

        monkeypatch.setattr(projekt, "_original_am_netz", am_netz)
        k = lies_konfiguration(konfig)
        zeilen: list[str] = []
        return projekt.pruefe_volles_teil(k, baue_aufgabe(k), zeilen.append, **angaben), zeilen

    fahre.aufrufe = aufrufe
    return fahre


def test_das_netz_entscheidet_wenn_das_voxelmodell_knapp_ist(pruefe):
    befund, _ = pruefe(0.81, 1.02)
    assert "hält auch ohne Gewichtsreduktion nicht" in befund.text and "102 %" in befund.text
    # Das zweite Mal kommt der Wert aus dem Zwischenspeicher und ist derselbe.
    assert pruefe(0.81, 0.5)[0].auslastung == pytest.approx(1.02)
    assert len(pruefe.aufrufe) == 1


@pytest.mark.parametrize(("voxel", "text"), [(0.3, False), (1.2, True)])
def test_eindeutige_faelle_brauchen_kein_netz(pruefe, voxel, text):
    befund, _ = pruefe(voxel, 0.1)
    assert pruefe.aufrufe == [] and bool(befund.text) is text


def test_ohne_nachweis_nur_das_voxelmodell(pruefe):
    assert pruefe(0.81, 1.02, am_netz=False)[0].text == "" and pruefe.aufrufe == []


def test_eine_gescheiterte_pruefung_haelt_den_lauf_nicht_auf(pruefe):
    befund, zeilen = pruefe(0.81, None)
    assert befund.text == "" and any("fTetWild fehlt" in z for z in zeilen)


# --- Im Lauf -----------------------------------------------------------------------------------


@pytest.fixture
def haelt_nicht(monkeypatch):
    monkeypatch.setattr(
        projekt,
        "pruefe_volles_teil",
        lambda *_a, **_k: projekt.Vollbefund(voll_text(1.02), 1.02),
    )


def test_abgelehnt_wird_nicht_gerechnet(konfig, tmp_path, haelt_nicht):  # noqa: F811
    gefragt: list[str] = []
    ziel = tmp_path / "lauf"
    with pytest.raises(projekt.LaufAbgelehnt):
        projekt.rechne_projekt(
            konfig,
            ziel,
            melde=lambda _z: None,
            bei_voll=lambda text: bool(gefragt.append(text)),
        )
    assert len(gefragt) == 1 and not ziel.exists()


def test_ohne_frage_steht_es_in_meldung_und_bericht(konfig, tmp_path, haelt_nicht):  # noqa: F811
    zeilen: list[str] = []
    ziel = tmp_path / "lauf"
    projekt.rechne_projekt(konfig, ziel, iterationen=3, kein_nachweis=True, melde=zeilen.append)
    assert any("hält auch ohne Gewichtsreduktion nicht" in z for z in zeilen)
    bericht = (ziel / "bericht.html").read_text(encoding="utf-8")
    assert "hält auch ohne Gewichtsreduktion nicht" in bericht


# --- Im Fenster --------------------------------------------------------------------------------


@pytest.mark.parametrize("trotzdem", [True, False])
def test_das_fenster_fragt_und_antwortet_dem_lauf(
    fenster,  # noqa: F811
    tmp_path,
    monkeypatch,
    trotzdem,
):
    f, _lauf = _Fenster.offen.__wrapped__(_Fenster(), fenster, tmp_path, monkeypatch)
    gezeigt: list[str] = []
    antworten: list[bool] = []

    class Werk:
        def antworte(self, weiter: bool) -> None:
            antworten.append(weiter)

        def isRunning(self) -> bool:  # noqa: N802 -- Name von Qt
            return False

    f._laufwerk = Werk()
    monkeypatch.setattr(
        f, "_frage_volles_teil", lambda text: bool(gezeigt.append(text)) or trotzdem
    )
    f._volles_teil_haelt_nicht(voll_text(1.02))
    assert antworten == [trotzdem] and "102 %" in gezeigt[0]


def test_der_rechenfaden_wartet_auf_die_antwort(anwendung):  # noqa: F811
    from voxwerk.ui.qt.laufwerk import Laufwerk

    werk = Laufwerk(Path("x.yaml"), Path("aus"))
    werk.voll_reicht_nicht.connect(lambda _text: werk.antworte(True))
    assert werk._frage("Text") is True
