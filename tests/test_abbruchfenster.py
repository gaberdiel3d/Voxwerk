"""Die Abbruchbedingung muss über mehrere Iterationen halten.

**Warum.** `rms|dx|` endet bei 0,004 bis 0,005, die Schwelle liegt bei
5e-3 -- also *innerhalb* der eigenen Schwankung. Der Abbruchpunkt war
damit Zufall. Gemessen an derselben Aufgabe bei 3 mm, mit
verschiedenen Einstellungen:

    100 / 111 / 112 / 113 / 114 / 115 / 117 / 118 / 120 / 121 / 126 /
    133 / 135 Iterationen

Eine Spanne von 35 Prozent, ohne dass sich am Bauteil etwas ändert.
Bei 73 s je Iteration bei 1 mm sind das **43 Minuten** Unterschied aus
reinem Glück.

Fehler 62 hat gezeigt, was daran hängt: Ein Rundungsunterschied von
1e-16 im Löser entschied über 113 oder 114 Iterationen und damit über
zwei Prozent im Ergebnis.

**Das spart keine Zeit** -- es macht sie vorhersagbar. Und erst dann
lässt sich eine Änderung wie Grob-zu-fein gegen den vollen Lauf
messen: Solange die Streuung größer ist als der Unterschied, den man
prüfen will, misst der Vergleich nichts.

Der Eintrag stand seit dem 13.10.2026 in der Vormerkliste
("Abbruchbedingung über mehrere Iterationen halten, nicht nur in
einer").
"""

from __future__ import annotations

import pytest

from strukturoptimierer.optimize.schleife import (
    ABBRUCH_FENSTER,
    Konstanten,
    Protokollzeile,
    darf_abbrechen,
)


def _zeile(iteration: int, aenderung_rms: float, grauanteil: float) -> Protokollzeile:
    return Protokollzeile(
        iteration=iteration,
        nachgiebigkeit=1.0,
        volumenanteil=0.5,
        grauanteil=grauanteil,
        aenderung=aenderung_rms,
        aenderung_rms=aenderung_rms,
        strafexponent=3.0,
        beta=8.0,
        sekunden=1.0,
    )


def _reihe(n: int, aenderung_rms: float, grauanteil: float, ab: int = 200):
    return [_zeile(ab + i, aenderung_rms, grauanteil) for i in range(n)]


@pytest.fixture
def k():
    return Konstanten()


class TestEineEinzigeIterationReichtNicht:
    def test_eine_gute_iteration_bricht_nicht_ab(self, k):
        assert not darf_abbrechen(_reihe(1, 1e-4, 0.1), k)

    def test_eine_unter_dem_fenster_bricht_nicht_ab(self, k):
        assert not darf_abbrechen(_reihe(ABBRUCH_FENSTER - 1, 1e-4, 0.1), k)

    def test_das_volle_fenster_bricht_ab(self, k):
        assert darf_abbrechen(_reihe(ABBRUCH_FENSTER, 1e-4, 0.1), k)

    def test_mehr_als_das_fenster_ebenfalls(self, k):
        assert darf_abbrechen(_reihe(ABBRUCH_FENSTER + 5, 1e-4, 0.1), k)


class TestEsZaehltNurDasEnde:
    def test_eine_schlechte_letzte_iteration_verhindert_den_abbruch(self, k):
        """Sonst wuerde ein Ausreisser am Ende uebergangen."""
        verlauf = _reihe(ABBRUCH_FENSTER + 3, 1e-4, 0.1)
        verlauf.append(_zeile(999, 0.2, 0.1))
        assert not darf_abbrechen(verlauf, k)

    def test_eine_schlechte_iteration_mittendrin_setzt_zurueck(self, k):
        verlauf = _reihe(ABBRUCH_FENSTER, 1e-4, 0.1)
        verlauf.append(_zeile(900, 0.2, 0.1))
        verlauf.extend(_reihe(ABBRUCH_FENSTER - 1, 1e-4, 0.1, ab=901))
        assert not darf_abbrechen(verlauf, k)

    def test_danach_wieder_genug_gute_bricht_ab(self, k):
        verlauf = _reihe(2, 1e-4, 0.1)
        verlauf.append(_zeile(900, 0.2, 0.1))
        verlauf.extend(_reihe(ABBRUCH_FENSTER, 1e-4, 0.1, ab=901))
        assert darf_abbrechen(verlauf, k)


class TestDieDreiBedingungenGeltenWeiter:
    def test_ein_zu_grosser_grauanteil_verhindert_den_abbruch(self, k):
        assert not darf_abbrechen(_reihe(ABBRUCH_FENSTER + 2, 1e-4, 0.9), k)

    def test_eine_zu_grosse_aenderung_verhindert_ihn(self, k):
        assert not darf_abbrechen(_reihe(ABBRUCH_FENSTER + 2, 0.5, 0.1), k)

    def test_vor_dem_ende_der_fortsetzung_nie(self, k):
        """p und beta stehen dann noch nicht auf ihren Endwerten."""
        frueh = [_zeile(i, 1e-4, 0.1) for i in range(ABBRUCH_FENSTER)]
        assert not darf_abbrechen(frueh, k)

    def test_ein_leerer_verlauf_bricht_nicht_ab(self, k):
        assert not darf_abbrechen([], k)


class TestDasFensterIstEineKonstante:
    def test_es_ist_groesser_als_eins(self):
        """Bei eins waere es die alte, zufaellige Regel."""
        assert ABBRUCH_FENSTER > 1

    def test_es_bleibt_bezahlbar(self):
        """Jede Iteration im Fenster kostet bei 1 mm 73 Sekunden."""
        assert ABBRUCH_FENSTER <= 10


class TestDerLaufWirdVorhersagbar:
    def test_zwei_laeufe_brechen_an_derselben_stelle_ab(self):
        """Seit dem festen Loeserkeim muss das gelten -- hier festgehalten."""
        from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415

        aufgabe = _kragarm()
        konstanten = Konstanten(max_iterationen=6)
        erste = fuehre_lauf_aus(aufgabe, konstanten=konstanten)
        zweite = fuehre_lauf_aus(aufgabe, konstanten=konstanten)
        assert erste.ergebnis.iterationen == zweite.ergebnis.iterationen
        assert erste.ergebnis.abbruchgrund == zweite.ergebnis.abbruchgrund
