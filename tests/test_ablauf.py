"""Tests zum Ablauf mit Festigkeitsbedingung (M6).

**Die Frage, die hier entschieden wird.** Die Schleife rechnet mit
Festigkeitsbedingung. Kann sie sie beim bestellten Volumen nicht einhalten,
liefert sie keinen bloss etwas schlechteren Entwurf, sondern einen
zerstoerten. Gemessen am bemassten Kragarm (62 x 31 x 6, h = 0,5 mm):

| Last N | G am Ende | Nachweis ohne Bedingung | Nachweis mit |
|---|---|---|---|
| 63,7 | 1,001 (erfuellt) | 1,036 | **0,966** |
| 75,3 | 1,168 (verletzt) | 1,224 | **14,655** |

Bei 63,7 N rettet die Bedingung das Bauteil beim bestellten Volumen -- von
"haelt nicht" auf "haelt". Bei 75,3 N macht sie es zehnmal schlechter. `G` am
Laufende unterscheidet die beiden Faelle.

Festgelegt (Entscheidung des Nutzers, 15.10.2026): Ist `G` am Ende verletzt,
wird der Lauf **verworfen** und einmal unbeschraenkt nachgerechnet; dieser
Entwurf wird abgeliefert. Das kostet einen Lauf, aber nur im schlechten Fall,
und der Nutzer bekommt nie ein zerstoertes Bauteil als "sein Ergebnis".

**Warum als eigene Funktion und nicht in der Kommandozeile.** Dieselbe
Ueberlegung wie bei `darf_abbrechen`, `nebenbedingungen` und `rechne_nach`:
In der Kommandozeile waere die Regel nur ueber einen ganzen Programmlauf
pruefbar, hier in Millisekunden.
"""

from __future__ import annotations

import pytest

from strukturoptimierer.optimize.ablauf import (
    TOLERANZ_G,
    fuehre_festigkeitslauf_aus,
)


class Bedingungsattrappe:
    def __init__(self, wert: float) -> None:
        self.wert = wert


class Ergebnisattrappe:
    def __init__(self, *g: float) -> None:
        self.festigkeit = tuple(Bedingungsattrappe(w) for w in g)


class Laufattrappe:
    def __init__(self, *g: float) -> None:
        self.ergebnis = Ergebnisattrappe(*g)


class Laeuferattrappe:
    """Liefert je Aufruf einen vorgegebenen Lauf und merkt sich die Schalter."""

    def __init__(self, *laeufe: Laufattrappe) -> None:
        self.laeufe = list(laeufe)
        self.schalter: list[bool] = []

    def __call__(self, mit_festigkeit: bool):
        self.schalter.append(mit_festigkeit)
        return self.laeufe[len(self.schalter) - 1]


class TestWennDieBedingungHaelt:
    def test_der_beschraenkte_lauf_wird_abgeliefert(self):
        mit = Laufattrappe(0.9)
        laeufer = Laeuferattrappe(mit)
        ergebnis = fuehre_festigkeitslauf_aus(laeufer)
        assert ergebnis.lauf is mit
        assert ergebnis.verworfen is None
        assert ergebnis.bedingung_erfuellt

    def test_es_wird_nur_einmal_gerechnet(self):
        laeufer = Laeuferattrappe(Laufattrappe(0.9), Laufattrappe(0.5))
        fuehre_festigkeitslauf_aus(laeufer)
        assert laeufer.schalter == [True], "Der zweite Lauf war ueberfluessig."

    def test_knapp_darueber_gilt_noch_als_erfuellt(self):
        """MMA laesst eine Bedingung am Ende knapp verletzt stehen -- das ist
        der Verfahrensfehler, nicht ein zerstoerter Entwurf. Gemessen lag der
        Gewinnfall bei G = 1,001."""
        laeufer = Laeuferattrappe(Laufattrappe(1.0 + TOLERANZ_G / 2))
        assert fuehre_festigkeitslauf_aus(laeufer).bedingung_erfuellt
        assert laeufer.schalter == [True]

    def test_der_schlimmste_lastfall_entscheidet(self):
        """Je Lastfall eine Bedingung. Haelt eine nicht, ist der Entwurf
        verdaechtig -- nicht erst, wenn alle nicht halten."""
        laeufer = Laeuferattrappe(Laufattrappe(0.5, 0.6, 1.5), Laufattrappe())
        ergebnis = fuehre_festigkeitslauf_aus(laeufer)
        assert not ergebnis.bedingung_erfuellt


class TestWennDieBedingungVerletztIst:
    def test_der_lauf_wird_verworfen_und_unbeschraenkt_neu_gerechnet(self):
        mit, ohne = Laufattrappe(1.17), Laufattrappe()
        laeufer = Laeuferattrappe(mit, ohne)
        ergebnis = fuehre_festigkeitslauf_aus(laeufer)
        assert ergebnis.lauf is ohne, "Abgeliefert wurde der zerstoerte Entwurf."
        assert ergebnis.verworfen is mit
        assert not ergebnis.bedingung_erfuellt

    def test_der_zweite_lauf_laeuft_ohne_bedingung(self):
        laeufer = Laeuferattrappe(Laufattrappe(1.17), Laufattrappe())
        fuehre_festigkeitslauf_aus(laeufer)
        assert laeufer.schalter == [True, False]

    def test_der_verworfene_lauf_bleibt_greifbar(self):
        """Nicht weggeworfen, sondern beiseitegelegt: Der Bericht soll sagen
        koennen, dass es ihn gab und warum er es nicht wurde."""
        mit = Laufattrappe(1.17)
        ergebnis = fuehre_festigkeitslauf_aus(Laeuferattrappe(mit, Laufattrappe()))
        assert ergebnis.verworfen is mit
        assert ergebnis.verworfenes_g == pytest.approx(1.17)

    def test_knapp_ueber_der_schranke_wird_verworfen(self):
        laeufer = Laeuferattrappe(Laufattrappe(1.0 + 2 * TOLERANZ_G), Laufattrappe())
        assert not fuehre_festigkeitslauf_aus(laeufer).bedingung_erfuellt
        assert laeufer.schalter == [True, False]


class TestOhneBedingungImErgebnis:
    def test_ein_leeres_festigkeitsfeld_gilt_als_erfuellt(self):
        """Dann wurde ohne Bedingung gerechnet -- es gibt nichts zu verletzen
        und nichts zu verwerfen. Das tritt auf, wenn der Aufrufer die
        Bedingung gar nicht einschaltet."""
        ohne = Laufattrappe()
        laeufer = Laeuferattrappe(ohne)
        ergebnis = fuehre_festigkeitslauf_aus(laeufer)
        assert ergebnis.lauf is ohne
        assert ergebnis.bedingung_erfuellt
        assert ergebnis.verworfen is None
        assert ergebnis.verworfenes_g is None


class TestDieSchranke:
    def test_sie_ist_dieselbe_wie_in_der_abnahme(self):
        """Ein Prozent, und zwar derselbe Wert wie im Abnahmetest der
        Bedingung. Zwei verschiedene Schranken fuer dieselbe Frage waeren
        zwei Wahrheiten."""
        assert TOLERANZ_G == 0.01
