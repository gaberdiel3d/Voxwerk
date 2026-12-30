# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""„So leicht wie möglich“: die Wahl der nächsten Runde (Nutzer, 30.12.2026).

Hier nur die reine Logik; den Ablauf mit Läufen prüft `test_leichtsuche_ablauf.py`.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

from voxwerk.core.problem import REDUKTION_MAX_PROZENT, REDUKTION_MIN_PROZENT
from voxwerk.optimize.leichtsuche import (
    AUFLOESUNG_PP,
    RUNDEN_MAX,
    Ende,
    Runde,
    Rundenbefund,
    bestes_ergebnis,
    naechste_runde,
    startreduktion,
)

VOLL = {"festigkeit": 0.1, "verformung": 0.2}


def befund(reduktion: int, festigkeit=0.3, verformung=0.5, maengel=(), **zusatz) -> Rundenbefund:
    return Rundenbefund(
        reduktion=reduktion,
        kennzahlen={"festigkeit": festigkeit, "verformung": verformung},
        maengel=tuple(maengel),
        ordner=Path(f"r{reduktion}"),
        **zusatz,
    )


def test_haelt_nur_ohne_mangel_und_unter_der_grenze():
    assert befund(50).haelt
    assert not befund(50, verformung=1.01).haelt
    assert not befund(50, maengel=["3 lose Teile"]).haelt


def test_haelt_nicht_dann_weniger_reduktion_und_weiterrechnen():
    schritt = naechste_runde([befund(70, verformung=2.0)], VOLL)
    assert isinstance(schritt, Runde)
    assert REDUKTION_MIN_PROZENT <= schritt.reduktion < 70
    assert schritt.weiter_ab == Path("r70")


def test_haelt_dann_mehr_reduktion_und_frisch():
    """Material wegnehmen ab einem fertigen Ergebnis: Halter1 wurde 29 % weicher (30.12.2026)."""
    schritt = naechste_runde([befund(50)], VOLL)
    assert isinstance(schritt, Runde)
    assert schritt.reduktion > 50 and schritt.weiter_ab is None


def test_zwischen_haelt_und_haelt_nicht():
    schritt = naechste_runde([befund(70, verformung=1.6), befund(50, verformung=0.7)], VOLL)
    assert isinstance(schritt, Runde)
    assert 50 < schritt.reduktion < 70
    assert schritt.weiter_ab == Path("r70")  # von leicht nach schwer


def test_ab_einem_zerfallenen_entwurf_wird_nicht_weitergerechnet():
    schritt = naechste_runde([befund(80, maengel=["3 lose Teile"])], VOLL)
    assert isinstance(schritt, Runde)
    assert schritt.reduktion < 80 and schritt.weiter_ab is None


def test_ab_einem_zu_duennen_entwurf_wird_nicht_weitergerechnet():
    schritt = naechste_runde([befund(70, verformung=4.6, zu_duenn=True)], VOLL)
    assert isinstance(schritt, Runde) and schritt.weiter_ab is None


def test_die_strengere_grenze_im_lauf_wird_mitgenommen():
    schritt = naechste_runde([befund(70, verformung=1.3, im_lauf_mm=0.4)], VOLL)
    assert isinstance(schritt, Runde) and schritt.im_lauf_mm == 0.4


def test_schluss_wenn_eingeschachtelt():
    befunde = [befund(50 + int(AUFLOESUNG_PP), verformung=1.1), befund(50, verformung=0.9)]
    ende = naechste_runde(befunde, VOLL)
    assert isinstance(ende, Ende) and ende.art == "eingeschachtelt"


def test_schluss_nach_der_letzten_runde():
    befunde = [befund(90 - 10 * i, verformung=2.0 - 0.1 * i) for i in range(RUNDEN_MAX)]
    ende = naechste_runde(befunde, VOLL)
    assert isinstance(ende, Ende) and ende.art == "runden"


def test_haengt_nicht_am_material():
    """Halter1 am Netz: 1,277 bei 60 %, 1,269 bei 50 %; mehr Material hilft dort nicht."""
    befunde = [befund(60, festigkeit=1.277), befund(50, festigkeit=1.269)]
    ende = naechste_runde(befunde, VOLL)
    assert isinstance(ende, Ende) and ende.art == "haengt_nicht_am_material"
    # Fällt die Auslastung deutlich, geht es weiter.
    weiter = naechste_runde([befund(60, festigkeit=1.4), befund(50, festigkeit=1.1)], VOLL)
    assert isinstance(weiter, Runde)
    # Die Verformung ist eine Bedingung der Optimierung und steht immer nahe an ihrer Grenze.
    nahe = naechste_runde([befund(60, verformung=1.1), befund(50, verformung=1.1)], VOLL)
    assert isinstance(nahe, Runde)


def test_die_raender():
    ende = naechste_runde([befund(int(REDUKTION_MIN_PROZENT), verformung=1.2)], VOLL)
    assert isinstance(ende, Ende) and ende.art == "rand"
    ende = naechste_runde([befund(int(REDUKTION_MAX_PROZENT))], VOLL)
    assert isinstance(ende, Ende) and ende.art == "obergrenze"


@pytest.mark.parametrize("grenze", range(12, 93, 5))
@pytest.mark.parametrize("start", [40, 60, 85])
def test_die_suche_naehert_sich_der_grenze(grenze: int, start: int):
    """Erfundenes Bauteil: Verformung ~ V^-n, sie erreicht 1 genau bei `grenze` Prozent."""
    v_grenze = 1.0 - grenze / 100.0
    n = 1.6
    voll = {"festigkeit": 0.05, "verformung": v_grenze**n}

    def rechne(reduktion: int) -> Rundenbefund:
        return befund(reduktion, 0.2, (v_grenze / (1.0 - reduktion / 100.0)) ** n)

    befunde = [rechne(start)]
    while isinstance(schritt := naechste_runde(befunde, voll), Runde):
        assert schritt.reduktion not in {b.reduktion for b in befunde}
        befunde.append(rechne(schritt.reduktion))
        assert len(befunde) <= RUNDEN_MAX
    bestes = bestes_ergebnis(befunde)
    assert bestes is not None and bestes.reduktion <= grenze
    assert grenze - bestes.reduktion <= 8


def test_auch_mit_zu_guenstigem_vollen_raum_gibt_es_ein_ergebnis():
    """Der volle Raum am Voxelmodell ist günstiger als das fertige Netz (hier sechsfach)."""
    voll = {"festigkeit": 0.05, "verformung": 0.05}
    befunde = [befund(80, 0.2, (0.45 / 0.2) ** 1.5)]
    while isinstance(schritt := naechste_runde(befunde, voll), Runde):
        v = 1.0 - schritt.reduktion / 100.0
        befunde.append(befund(schritt.reduktion, 0.2, (0.45 / v) ** 1.5))
    bestes = bestes_ergebnis(befunde)
    assert bestes is not None and 40 <= bestes.reduktion <= 55


def test_das_beste_ist_das_leichteste_das_haelt():
    befunde = [befund(70, verformung=1.2), befund(50), befund(60)]
    bestes = bestes_ergebnis(befunde)
    assert bestes is not None and bestes.reduktion == 60
    assert bestes_ergebnis([befund(70, verformung=1.2)]) is None


def test_startreduktion_aus_den_kurzlaeufen():
    # Festigkeit unkritisch, die Verformung erreicht 1 zwischen 40 und 70 Prozent.
    punkte = [
        (40.0, {"festigkeit": 0.2, "verformung": 0.6}),
        (70.0, {"festigkeit": 0.3, "verformung": 1.8}),
    ]
    start = startreduktion(punkte, VOLL)
    assert 45 <= start <= 65
    # Nichts begrenzt: die leichteste untersuchte Reduktion, nicht darüber hinaus.
    frei = [(r, {"festigkeit": 0.1, "verformung": 0.3}) for r in (40.0, 70.0, 85.0)]
    assert startreduktion(frei, VOLL) == 85
    # Ein zerfallener Kurzlauf (keine Werte) begrenzt nach oben.
    zerfall = [(40.0, {"festigkeit": 0.1, "verformung": 0.3}), (70.0, None)]
    assert startreduktion(zerfall, VOLL) == 40


def test_unbrauchbares_wird_abgelehnt():
    with pytest.raises(ValueError, match="mindestens eine Runde"):
        naechste_runde([], VOLL)
    with pytest.raises(ValueError, match="Kurzlauf"):
        startreduktion([], VOLL)
    with pytest.raises(ValueError, match="keine brauchbare Zahl"):
        befund(50, festigkeit=math.nan)
