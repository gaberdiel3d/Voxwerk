# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lasten, die in beide Richtungen wirken (`gegenanteil`; Nutzer, 21.12.2026).

Maßstab ist immer die Aufgabe, in der ein Nutzer den zweiten Lastfall von Hand anlegt.
"""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from voxwerk.config import lies_konfiguration
from voxwerk.config.lesen import gegenlastfaelle, lastfallname, wirkende_kraefte
from voxwerk.config.schreiben import als_daten
from voxwerk.fem.lasten import vielfache_lasten
from voxwerk.geometry_in.aufbau import baue_aufgabe

BEISPIEL = "examples/x_achse_test.yaml"


@pytest.fixture(scope="module")
def konfiguration(tmp_path_factory):
    k = lies_konfiguration(BEISPIEL)
    return replace(k, voxelgroesse_mm=2.5)


def _mit(k, anteile: dict[str, float], **weiteres):
    kraefte = tuple(replace(a, gegenanteil=anteile.get(a.name)) for a in k.kraefte)
    return replace(k, kraefte=kraefte, **weiteres)


def test_ohne_angabe_bleibt_alles_wie_es_war(konfiguration):
    assert gegenlastfaelle(konfiguration) == {}
    assert wirkende_kraefte(konfiguration) == konfiguration.kraefte


def test_der_gegenlastfall_kehrt_nur_die_markierten_lasten_um(konfiguration):
    # Beide Lasten in Lastfall 1, nur eine davon wechselt.
    a, b, _ = konfiguration.kraefte
    k = replace(konfiguration, kraefte=(replace(a, gegenanteil=0.4), replace(b, lastfall=1)))
    assert gegenlastfaelle(k) == {1: 2}
    assert k.lastfaelle == (1,)
    gegen = [x for x in wirkende_kraefte(k) if x.lastfall == 2]
    np.testing.assert_allclose(gegen[0].kraft_N, -0.4 * a.kraft_N)
    assert gegen[1].torsion_Nmm == b.torsion_Nmm
    assert all(x.gegenanteil is None for x in gegen)


def test_druck_moment_und_torsion_kehren_sich_um(konfiguration):
    a = konfiguration.kraefte[0]
    k = replace(
        konfiguration,
        kraefte=(
            replace(
                a,
                kraft_N=np.zeros(3),
                druck_MPa=2.0,
                moment_Nmm=np.array([1.0, 2.0, 3.0]),
                torsion_Nmm=5.0,
                gegenanteil=0.5,
            ),
        ),
    )
    gegen = wirkende_kraefte(k)[1]
    assert (gegen.druck_MPa, gegen.torsion_Nmm) == (-1.0, -2.5)
    np.testing.assert_allclose(gegen.moment_Nmm, [-0.5, -1.0, -1.5])


def test_die_namen_nennen_die_gegenrichtung(konfiguration):
    k = _mit(konfiguration, {"torsion_mitte": 1.0})
    assert gegenlastfaelle(k) == {2: 4}
    assert [lastfallname(k, n) for n in (1, 2, 4)] == ["1", "2", "2 (Gegenrichtung)"]


def test_der_aufbau_ist_der_von_hand_angelegte(konfiguration):
    """Auch die Schwerkraft gilt im Gegenlastfall, unverändert."""
    from voxwerk.config.lesen import SchwerkraftAngabe

    sw = SchwerkraftAngabe(lastfall=1, richtung=np.array([0.0, 0.0, -1.0]))
    k = _mit(konfiguration, {"last_zwei_bohrungen": 0.4}, schwerkraft=sw)
    aufgabe = baue_aufgabe(k).aufgabe
    assert [(f.nummer, f.gegen_zu) for f in aufgabe.lastfaelle] == [
        (1, None),
        (2, None),
        (3, None),
        (4, 1),
    ]
    a = konfiguration.kraefte[0]
    hand = replace(konfiguration, kraefte=(replace(a, kraft_N=-0.4 * a.kraft_N),), schwerkraft=sw)
    erwartet = baue_aufgabe(hand).aufgabe.lastfaelle[0]
    np.testing.assert_allclose(aufgabe.lastfaelle[3].kraft_N, erwartet.kraft_N, atol=1e-12)
    np.testing.assert_allclose(
        aufgabe.lastfaelle[3].einleitung_N, erwartet.einleitung_N, atol=1e-12
    )


def test_bolzenpressung_drueckt_in_gegenrichtung_auf_die_andere_seite(konfiguration):
    a = konfiguration.kraefte[0]
    eine = replace(a, weitere_auswahlen=(), verteilung="bolzenpressung", gegenanteil=1.0)
    hin, her = baue_aufgabe(replace(konfiguration, kraefte=(eine,))).aufgabe.lastfaelle
    np.testing.assert_allclose(
        hin.kraft_N.reshape(-1, 3).sum(0), -her.kraft_N.reshape(-1, 3).sum(0), atol=1e-9
    )
    assert np.max(np.abs(hin.kraft_N + her.kraft_N)) > 1e-3  # nicht bloß das Vorzeichen
    assert vielfache_lasten([hin.kraft_N, her.kraft_N]) == [None, None]


def test_warnungen_stehen_nur_einmal_da(konfiguration):
    warnungen = baue_aufgabe(_mit(konfiguration, {"last_zwei_bohrungen": 1.0})).warnungen
    assert len(warnungen) == len(set(warnungen))


def test_schreiben_und_lesen(konfiguration, tmp_path):
    import yaml

    k = _mit(konfiguration, {"last_schraeg": 0.4})
    roh = als_daten(k)
    assert [e.get("gegenanteil") for e in roh["kraefte"]] == [None, None, 0.4]
    roh["bauraum"]["datei"] = str(konfiguration.bauraum_datei)
    datei = tmp_path / "k.yaml"
    datei.write_text(yaml.safe_dump(roh, allow_unicode=True), encoding="utf-8")
    assert lies_konfiguration(datei).kraefte[2].gegenanteil == 0.4
    for falsch in (0, -1, float("inf")):
        roh["kraefte"][0]["gegenanteil"] = falsch
        datei.write_text(yaml.safe_dump(roh, allow_unicode=True), encoding="utf-8")
        with pytest.raises(ValueError, match="gegenanteil"):
            lies_konfiguration(datei)


def test_vielfache_lasten():
    f = np.array([1.0, -2.0, 0.0, 1 / 3])
    g = np.array([0.0, 1.0, 0.0, 0.0])
    aus = vielfache_lasten([f, g, -0.4 * f, 3.0 * g, f + 1e-9])
    assert aus[0] is None and aus[1] is None and aus[4] is None
    assert aus[2] == (0, pytest.approx(-0.4)) and aus[3] == (1, pytest.approx(3.0))


def test_die_gegenrichtung_kostet_keine_zweite_loesung(konfiguration, monkeypatch):
    """Dieselbe Verschiebung mit anderem Vorzeichen: einmal lösen genügt."""
    from voxwerk.fem.operator import erzeuge_operator
    from voxwerk.material import steifigkeit

    aufgabe = baue_aufgabe(_mit(konfiguration, {"last_schraeg": 0.4})).aufgabe
    operator = erzeuge_operator(
        aufgabe.gitter,
        steifigkeit(aufgabe.material.steifigkeit),
        aufgabe.gesperrte_dofs,
        aktiv=~aufgabe.zonen.leer,
    )
    skalierung = np.where(aufgabe.zonen.leer, 1e-9, 1.0)
    lasten = [f.kraft_N for f in aufgabe.lastfaelle]
    einzeln = [operator.loese(skalierung, f, "automatisch") for f in lasten]
    gezaehlt = []
    echt = operator.faktorisieren

    def zaehlend(*args, **kwargs):
        loeser = echt(*args, **kwargs)

        class Zaehler:
            def solve(self, *a, **k):
                gezaehlt.append(1)
                return loeser.solve(*a, **k)

        return Zaehler()

    monkeypatch.setattr(operator, "faktorisieren", zaehlend)
    zusammen = operator.loese_mehrere(skalierung, lasten, "automatisch")
    assert len(gezaehlt) == 3 and len(zusammen) == 4
    for a, b in zip(einzeln, zusammen, strict=True):
        np.testing.assert_allclose(a, b, atol=1e-9 * np.max(np.abs(a)))


def test_am_netz_ist_der_gegenlastfall_das_vielfache(monkeypatch):
    from test_lastfaelle_teilen import C, TestAmNetz

    import voxwerk.validation.tetraeder_fe as tet

    hilfe = TestAmNetz()
    basis = hilfe._basis()
    gesperrt = hilfe._gesperrt(basis)
    f, g = hilfe._krafte(basis, 2)
    erste, gegen, zweite = tet.loese_tetraeder_mehrere(
        basis, C, gesperrt, [f, -0.4 * f, g], loeser="superlu"
    )
    einzeln = tet.loese_tetraeder(basis, C, gesperrt, -0.4 * f, loeser="superlu")
    np.testing.assert_allclose(gegen.verschiebung, einzeln.verschiebung, atol=1e-12)
    assert gegen.nachgiebigkeit == pytest.approx(einzeln.nachgiebigkeit)
    assert gegen.nachgiebigkeit == pytest.approx(0.16 * erste.nachgiebigkeit)
    assert zweite.nachgiebigkeit != pytest.approx(erste.nachgiebigkeit)


def test_die_kurzfassung_nennt_jede_lastart(konfiguration):
    from voxwerk.projekt import lastgroesse
    from voxwerk.ui import sprache

    a, torsion, _ = konfiguration.kraefte
    assert lastgroesse(a) == "120 N"
    assert lastgroesse(torsion) == "1500 N·mm"
    text = f"Kraft 1 (Lastfall 1): {lastgroesse(replace(a, gegenanteil=0.4))}"
    assert text == "Kraft 1 (Lastfall 1): 120 N, in Gegenrichtung 40 %"
    assert (
        sprache._uebersetze_en(text)
        == "Kraft 1 (load case 1): 120 N, 40 % in the opposite direction"
    )
    assert (
        sprache._uebersetze_en("  Lastfall 1 (Gegenrichtung): Auslastung 0.5000 am Netz")
        == "  Load case 1 (opposite direction): utilisation 0.5000 on the mesh"
    )
