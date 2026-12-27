# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Kennzahlen eines Laufs: schreiben, lesen und der Rückfall auf ältere Berichte."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from voxwerk.report.kennzahlen import (
    KENNZAHLEN_JSON,
    Kennzahlen,
    lies_gruende,
    lies_kennzahlen,
    schreibe_kennzahlen,
)
from voxwerk.ui.laufanzeige import laufname, zeitpunkt
from voxwerk.ui.sprache import setze_sprache


@pytest.fixture(autouse=True)
def deutsch():
    setze_sprache("de")
    yield
    setze_sprache("de")


VOLL = Kennzahlen(
    masse_vorher_g=350.0,
    masse_nachher_g=70.0,
    auslastung=0.34,
    auslastung_am_netz=True,
    verformung_mm=0.262,
    startinseln=0,
)


def test_schreiben_und_lesen_ergibt_dasselbe(tmp_path: Path) -> None:
    schreibe_kennzahlen(tmp_path, VOLL)
    assert lies_kennzahlen(tmp_path) == VOLL


def test_leichter_in_prozent() -> None:
    assert VOLL.leichter_prozent == pytest.approx(80.0)
    assert Kennzahlen().leichter_prozent is None


def test_ohne_dateien_ist_alles_unbekannt(tmp_path: Path) -> None:
    assert lies_kennzahlen(tmp_path) == Kennzahlen()


def test_eine_kaputte_datei_zaehlt_wie_keine(tmp_path: Path) -> None:
    (tmp_path / KENNZAHLEN_JSON).write_text("[1, 2", encoding="utf-8")
    assert lies_kennzahlen(tmp_path) == Kennzahlen()
    (tmp_path / KENNZAHLEN_JSON).write_text('{"auslastung": "viel"}', encoding="utf-8")
    assert lies_kennzahlen(tmp_path).auslastung is None


ALT_DE = """<h2>Vorher und nachher</h2><table>
<tr><th>Masse</th><td>350.0 g -&gt; 70.0 g (20.0 %)</td><td></td></tr></table>
<h2>Nachweis am fertigen Netz</h2><table>
<tr><th>Auslastung</th><td>0.2000 -&gt; 0.3400</td><td></td></tr></table>
<h2>Verformung und Lagerkräfte</h2><table>
<tr><th>Größte Verformung im Lastfall 1</th><td>0,100 mm</td><td></td></tr>
<tr><th>Größte Verformung im Lastfall 2</th><td>0,262 mm</td><td></td></tr></table>
<h2>Festigkeit</h2><table><tr><th>Auslastung</th><td>0.200</td><td></td></tr></table>"""

ALT_EN = """<h2>Before and after</h2><table>
<tr><th>Mass</th><td>350.0 g -&gt; 70.0 g (20.0 %)</td><td></td></tr></table>
<h2>Strength</h2><table><tr><th>Auslastung</th><td>0.200</td><td></td></tr></table>"""


def test_aeltere_laeufe_lesen_die_werte_aus_dem_bericht(tmp_path: Path) -> None:
    (tmp_path / "bericht.html").write_text(ALT_DE, encoding="utf-8")
    k = lies_kennzahlen(tmp_path)
    assert (k.masse_vorher_g, k.masse_nachher_g) == (350.0, 70.0)
    assert k.auslastung == 0.34 and k.auslastung_am_netz
    assert k.verformung_mm == 0.262
    assert k.startinseln is None


def test_ohne_nachweis_gilt_die_auslastung_am_voxelmodell(tmp_path: Path) -> None:
    (tmp_path / "bericht.html").write_text(ALT_EN, encoding="utf-8")
    k = lies_kennzahlen(tmp_path)
    assert k.auslastung == 0.2 and not k.auslastung_am_netz


def test_gruende_nur_was_nicht_bestanden_ist(tmp_path: Path) -> None:
    schritte = {
        "festigkeit": {"zustand": "bestanden", "grund": "", "pflicht": True},
        "mindestdicke": {"zustand": "beanstandet", "grund": "zu dünn", "pflicht": True},
        "knicken": {"zustand": "nicht_angefordert", "grund": "", "pflicht": False},
    }
    (tmp_path / "status.json").write_text(json.dumps({"schritte": schritte}), encoding="utf-8")
    assert lies_gruende(tmp_path) == (("Mindestdicke", "zu dünn"),)
    assert lies_gruende(tmp_path / "fehlt") == ()


def test_laufname_nennt_zeit_masse_und_ersparnis() -> None:
    zeit = datetime(2026, 12, 8, 17, 19)
    assert laufname("", zeit, VOLL) == "8.12. 17:19 · 70 g · 80 % leichter"
    assert laufname("Mit Rippe", zeit, VOLL) == "Mit Rippe · 70 g · 80 % leichter"
    assert laufname("", zeit, Kennzahlen()) == "8.12. 17:19"
    setze_sprache("en")
    assert laufname("", zeit, VOLL) == "8 Dec 17:19 · 70 g · 80 % lighter"
    assert zeitpunkt(zeit) == "8 Dec 17:19"
