# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Was "hält" heisst, haengt davon ab, wie gut die Kennwerte sind.

**Der Anlass.** Im Bericht stand ein nacktes "hält", entschieden mit
dem mittleren Materialwert. Bei `datenqualitaet: 1` -- angesetzte
Werte, nicht gemessene -- ist das kein konservatives Urteil, sondern
eine Zusage, die niemand decken kann.

**Das Kriterium bleibt.** Das Konzept legt fest: entschieden wird mit
der mittleren Stufe, gewarnt mit der niedrigen. Geaendert wird nur,
**was dasteht** -- und das kostet nichts, weil alle drei Stufen ohnehin
gerechnet werden.
"""

from __future__ import annotations

import pytest

from voxwerk.strength.urteil import (
    ABHAENGIG,
    EINGEHALTEN,
    MIT_UNGUENSTIGEN,
    UEBERSCHRITTEN,
    festigkeitsurteil,
)


class Pruefung:
    """Nur die drei Zahlen -- mehr braucht das Urteil nicht."""

    def __init__(self, niedrig: float, mittel: float, hoch: float) -> None:
        self.bereich = (niedrig, mittel, hoch)

    @property
    def in_ordnung(self) -> bool:
        return self.bereich[1] <= 1.0


class Profil:
    def __init__(self, datenqualitaet: int) -> None:
        self.datenqualitaet = datenqualitaet


GEMESSEN = Profil(3)
ANGESETZT = Profil(1)


class TestDieVierStufen:
    def test_ueberschritten_wenn_der_mittlere_wert_reisst(self):
        wort, _grund = festigkeitsurteil(Pruefung(1.4, 1.2, 1.0), GEMESSEN)
        assert wort == UEBERSCHRITTEN

    def test_mit_unguenstigen_werten_eingehalten_ist_die_staerkste_aussage(self):
        """Haelt es auch mit dem niedrigen Materialwert, traegt die
        Streuung das Urteil nicht mehr."""
        wort, _grund = festigkeitsurteil(Pruefung(0.9, 0.7, 0.6), GEMESSEN)
        assert wort == MIT_UNGUENSTIGEN

    def test_haengt_an_der_streuung_wenn_nur_der_mittlere_wert_haelt(self):
        wort, grund = festigkeitsurteil(Pruefung(1.1, 0.9, 0.8), GEMESSEN)
        assert wort == ABHAENGIG
        assert "1,100" in grund or "1,1" in grund

    def test_bei_angesetzten_kennwerten_gibt_es_keine_belastbare_aussage(self):
        """Auch wenn die Zahlen gut aussehen: Angesetzt ist nicht gemessen."""
        wort, grund = festigkeitsurteil(Pruefung(0.4, 0.3, 0.25), ANGESETZT)
        assert wort == EINGEHALTEN
        assert "angesetzt" in grund
        assert "nicht gemessen" in grund or "nicht belastbar" in grund


class TestDieDatenqualitaetUeberschreibtKeinUrteil:
    def test_ueberschritten_bleibt_ueberschritten(self):
        """Schlechte Daten machen aus einem Riss keine Unsicherheit."""
        wort, _grund = festigkeitsurteil(Pruefung(1.5, 1.3, 1.1), ANGESETZT)
        assert wort == UEBERSCHRITTEN

    def test_bei_stufe_zwei_wird_der_hinweis_milder(self):
        _wort, grund = festigkeitsurteil(Pruefung(0.9, 0.7, 0.6), Profil(2))
        assert "abgeleitet" in grund

    def test_bei_gemessenen_werten_steht_kein_vorbehalt(self):
        _wort, grund = festigkeitsurteil(Pruefung(0.9, 0.7, 0.6), GEMESSEN)
        assert "angesetzt" not in grund


class TestDieGrenzeSteckt:
    def test_genau_auf_der_grenze_gilt_als_eingehalten(self):
        """Die Grenze ist 1,0 und sie ist eingeschlossen -- so rechnet
        `Festigkeitspruefung.in_ordnung` auch."""
        wort, grund = festigkeitsurteil(Pruefung(1.0, 1.0, 1.0), GEMESSEN)
        assert wort == MIT_UNGUENSTIGEN
        assert "unter der Grenze" not in grund

    def test_knapp_darueber_nicht_mehr(self):
        wort, _grund = festigkeitsurteil(Pruefung(1.2, 1.000001, 0.9), GEMESSEN)
        assert wort == UEBERSCHRITTEN


class TestWasFehlendeAngabenAngeht:
    def test_eine_unbekannte_datenqualitaet_wird_nicht_erraten(self):
        with pytest.raises(ValueError, match="datenqualitaet"):
            festigkeitsurteil(Pruefung(0.5, 0.4, 0.3), Profil(7))
