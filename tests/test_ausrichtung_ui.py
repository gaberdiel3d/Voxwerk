# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Bauteillage in der Oberfläche: Namen, Farben, Tabelle, Voraussetzungen (23.11.2026).

Wunsch des Nutzers: Bettflächen heißen "Bauteillage 1, 2, 3 ...", jede hat im Bild und in der Liste
ihre eigene Farbe, nach der Kurzrechnung wird **gefragt**, welche gilt, und bei nur einer Lage gibt
es weder Rechnung noch Empfehlung (Konzept: "bei nur einer Richtung läuft keine Kurzrechnung").
Geprüft wird hier die Logik ohne Fenster (`ui/ausrichtung.py`).
"""

from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from voxwerk.ui.ausrichtung import (
    LAGEN_FARBEN,
    farbe_der_lage,
    farben_der_lagen,
    kurzrechnung_geht_nicht,
    naechster_name,
    tabellenzeilen,
)


class TestNamen:
    def test_die_erste_lage_heisst_bauteillage_1(self) -> None:
        assert naechster_name([]) == "Bauteillage 1"

    def test_dann_zwei_und_drei(self) -> None:
        assert naechster_name(["Bauteillage 1"]) == "Bauteillage 2"
        assert naechster_name(["Bauteillage 1", "Bauteillage 2"]) == "Bauteillage 3"

    def test_fremde_namen_aus_einer_datei_zaehlen_nicht_mit(self) -> None:
        assert naechster_name(["flach", "hochkant"]) == "Bauteillage 1"

    def test_eine_luecke_wird_gefuellt_und_nichts_doppelt_vergeben(self) -> None:
        assert naechster_name(["Bauteillage 2"]) == "Bauteillage 1"
        assert naechster_name(["Bauteillage 1", "Bauteillage 3"]) == "Bauteillage 2"

    def test_gross_und_kleinschreibung_macht_keinen_neuen_namen(self) -> None:
        assert naechster_name(["bauteillage 1"]) == "Bauteillage 2"

    def test_der_name_ist_ein_gueltiger_name_in_der_konfiguration(self) -> None:
        """Mit Leerzeichen: sie stehen in YAML und im Menü, aber nicht in einem Dateinamen."""
        assert re.fullmatch(r"Bauteillage \d+", naechster_name([]))


class TestFarben:
    def test_es_gibt_mindestens_sechs_verschiedene_farben(self) -> None:
        assert len(LAGEN_FARBEN) >= 6
        assert len(set(LAGEN_FARBEN)) == len(LAGEN_FARBEN)

    def test_jede_farbe_ist_ein_hexwert(self) -> None:
        for farbe in LAGEN_FARBEN:
            assert re.fullmatch(r"#[0-9a-f]{6}", farbe)

    def test_die_farben_kollidieren_nicht_mit_den_markierungen_der_szene(self) -> None:
        from voxwerk.ui.qt import szene

        belegt = {
            szene.FARBE_LAGER,
            szene.FARBE_KRAFT,
            szene.FARBE_GESCHUETZT,
            szene.FARBE_SYMMETRIE,
            szene.FARBE_FEDER,
            szene.FARBE_UNTER_ZEIGER,
        }
        assert not belegt & set(LAGEN_FARBEN)

    def test_die_farbe_haengt_an_der_stelle_in_der_liste(self) -> None:
        assert farbe_der_lage(0) == LAGEN_FARBEN[0]
        assert farbe_der_lage(1) == LAGEN_FARBEN[1]

    def test_nach_der_letzten_farbe_beginnt_es_von_vorn(self) -> None:
        assert farbe_der_lage(len(LAGEN_FARBEN)) == LAGEN_FARBEN[0]

    def test_eine_negative_stelle_wird_gemeldet(self) -> None:
        with pytest.raises(ValueError, match="Stelle"):
            farbe_der_lage(-1)

    def test_je_name_eine_farbe_in_der_reihenfolge_der_liste(self) -> None:
        farben = farben_der_lagen(["a", "b", "c"])
        assert list(farben) == ["a", "b", "c"]
        assert [farben[n] for n in "abc"] == [farbe_der_lage(i) for i in range(3)]

    def test_doppelte_namen_werden_gemeldet(self) -> None:
        with pytest.raises(ValueError, match="doppelt"):
            farben_der_lagen(["a", "b", "a"])


def _befund(name: str, index: float, stuetz: float, bett: float):
    return SimpleNamespace(
        name=name,
        zwischenschicht=index,
        anteil_ueber_schwelle=0.1,
        stuetzbedarf=stuetz,
        bettflaeche_mm2=bett,
        bewertete_elemente=100,
    )


class TestTabelle:
    @staticmethod
    def _vorschlag(support_aktiv: bool = True):
        b = [
            _befund("Bauteillage 2", 0.5, 0.2, 900.0),
            _befund("Bauteillage 1", 1.0, 0.1, 400.0),
            _befund("Bauteillage 3", 2.0, 0.0, 100.0),
        ]
        return SimpleNamespace(
            befunde=tuple(b),
            empfohlen=b[0],
            abstand=1.0,
            support_aktiv=support_aktiv,
            warnungen=(),
        )

    def test_eine_zeile_je_lage_in_der_reihenfolge_der_rangfolge(self) -> None:
        zeilen = tabellenzeilen(self._vorschlag())
        assert [z.name for z in zeilen] == ["Bauteillage 2", "Bauteillage 1", "Bauteillage 3"]
        assert [z.rang for z in zeilen] == [1, 2, 3]

    def test_genau_eine_zeile_ist_empfohlen(self) -> None:
        zeilen = tabellenzeilen(self._vorschlag())
        assert [z.empfohlen for z in zeilen] == [True, False, False]

    def test_die_zahlen_kommen_unveraendert_durch(self) -> None:
        z = tabellenzeilen(self._vorschlag())[0]
        assert (z.zwischenschicht, z.stuetzbedarf, z.bettflaeche_mm2) == (0.5, 0.2, 900.0)

    def test_bei_support_aus_ist_der_stuetzbedarf_nur_auskunft(self) -> None:
        zeilen = tabellenzeilen(self._vorschlag(support_aktiv=False))
        assert all(not z.stuetzbedarf_zaehlt for z in zeilen)
        assert all(z.stuetzbedarf_zaehlt for z in tabellenzeilen(self._vorschlag()))


def _konfiguration(lagen: int, lager: int = 1, kraefte: int = 1, federn: int = 0):
    return SimpleNamespace(
        bettflaechen=tuple(SimpleNamespace(name=f"Bauteillage {i + 1}") for i in range(lagen)),
        lager=tuple(range(lager)),
        kraefte=tuple(
            SimpleNamespace(lastfall=1, masse_g=None, gegenanteil=None) for _ in range(kraefte)
        ),
        federn=tuple(range(federn)),
        modus="fdm",
        beschleunigungen=(),
        schwerkraft=None,
        fliehkraft=None,
    )


class TestVoraussetzungen:
    def test_mit_zwei_lagen_lager_und_kraft_geht_es(self) -> None:
        assert kurzrechnung_geht_nicht(_konfiguration(2)) is None

    def test_bei_einer_lage_gibt_es_keine_rechnung_und_keine_empfehlung(self) -> None:
        grund = kurzrechnung_geht_nicht(_konfiguration(1))
        assert grund is not None and "nur eine" in grund and "Bauteillage" in grund

    def test_ohne_lage_wird_gesagt_wie_man_eine_markiert(self) -> None:
        grund = kurzrechnung_geht_nicht(_konfiguration(0))
        assert grund is not None and "Bettfläche" in grund

    def test_ohne_lager_oder_kraft_wird_das_genannt(self) -> None:
        assert "Lager" in kurzrechnung_geht_nicht(_konfiguration(2, lager=0))
        assert "Kraft" in kurzrechnung_geht_nicht(_konfiguration(2, kraefte=0))

    def test_ein_federlager_genuegt_als_lager(self) -> None:
        """Audit B17 (04.12.2026): Die Kurzrechnung kennt Federn; die Prüfung lehnte sie ab."""
        assert kurzrechnung_geht_nicht(_konfiguration(2, lager=0, federn=1)) is None

    def test_im_isotropen_modus_gibt_es_keine_bauteillage(self) -> None:
        k = _konfiguration(2)
        k.modus = "isotrop"
        assert "isotrop" in kurzrechnung_geht_nicht(k)
