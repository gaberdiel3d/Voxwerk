# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Sätze mit Werten werden übersetzt: Vorlagen mit Lücken (Nutzer, 27.11.2026).

Die Meldungen entstehen im Quelltext als f-Strings auf Deutsch (CLAUDE.md: deutsche Fehlermeldung).
Angezeigt werden sie in der eingestellten Sprache: `uebersetze` erkennt einen fertigen deutschen
Satz an seiner Vorlage (`VORLAGEN`, Lücken `{0}`, `{1}` ...), nimmt die Werte heraus und setzt sie
in die englische Vorlage ein. Ein Wert, der selbst eine Meldung ist, wird mitübersetzt.
"""

from __future__ import annotations

import pytest

from voxwerk.ui import sprache


@pytest.fixture
def englisch(monkeypatch):
    monkeypatch.setattr(
        sprache,
        "VORLAGEN",
        {
            "Die Kraft '{0}' braucht {1} N.": "The force '{0}' needs {1} N.",
            "Vom Bereich '{0}' liegen {1} von {2} Elementen außerhalb.": (
                "Of the region '{0}', {1} of {2} elements lie outside."
            ),
            "{0} Elemente, {1} s je Iteration": "{1} s per iteration, {0} elements",
            "Lage {0}: {1}": "Orientation {0}: {1}",
        },
    )
    monkeypatch.setattr(sprache, "_VORLAGEN_GEBAUT", None)
    monkeypatch.setitem(sprache.KATALOG, "Fertig.", "Done.")
    sprache.setze_sprache("en")
    yield
    sprache.setze_sprache("de")


def test_ein_satz_mit_werten_wird_uebersetzt(englisch) -> None:
    assert sprache.uebersetze("Die Kraft 'k1' braucht 12,5 N.") == "The force 'k1' needs 12,5 N."


def test_mehrere_luecken(englisch) -> None:
    text = "Vom Bereich 'lager1_zone1' liegen 4 von 5712 Elementen außerhalb."
    assert (
        sprache.uebersetze(text) == "Of the region 'lager1_zone1', 4 of 5712 elements lie outside."
    )


def test_die_reihenfolge_darf_sich_aendern(englisch) -> None:
    assert sprache.uebersetze("1200 Elemente, 0.25 s je Iteration") == (
        "0.25 s per iteration, 1200 elements"
    )


def test_ein_wert_der_selbst_eine_meldung_ist_wird_mituebersetzt(englisch) -> None:
    assert sprache.uebersetze("Lage oben: Fertig.") == "Orientation oben: Done."


def test_mehrere_zeilen_werden_einzeln_uebersetzt(englisch) -> None:
    text = "Die Kraft 'a' braucht 1 N.\n\nFertig."
    assert sprache.uebersetze(text) == "The force 'a' needs 1 N.\n\nDone."


def test_ohne_passende_vorlage_bleibt_der_text(englisch) -> None:
    assert (
        sprache.uebersetze("Ganz anderer Satz mit 3 Werten.") == "Ganz anderer Satz mit 3 Werten."
    )


def test_auf_deutsch_wird_nichts_veraendert() -> None:
    assert sprache.uebersetze("Die Kraft 'k1' braucht 12,5 N.") == "Die Kraft 'k1' braucht 12,5 N."


def test_die_vorlagen_haben_in_beiden_sprachen_dieselben_luecken() -> None:
    import re

    luecke = re.compile(r"{(\d+)}")
    falsch = [
        k
        for k, v in sprache.VORLAGEN.items()
        if sorted(luecke.findall(k)) != sorted(luecke.findall(v))
    ]
    assert not falsch, falsch[:10]
