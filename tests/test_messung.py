# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Tests zum Messaufbau fuer Laufzeiten (`spikes/_messung.py`).

**Warum es diesen Helfer gibt.** In der Durchsicht nach M6 wollte ich wissen,
was die Festigkeitsbedingung einen Lauf kostet, und bekam viermal eine
Antwort, die nicht stimmte. Vier verschiedene Fehler im Aufbau, keiner davon
am Ergebnis sichtbar:

1. Gesamtzeiten verglichen, obwohl die Laeufe an verschiedenen Punkten
   abbrachen (40 gegen 34 Iterationen).
2. Den **ersten** Lauf des Prozesses gegen den zweiten gemessen.
3. Nur **eine** Reihenfolge gemessen. Dass A vor B lief, war Teil des
   Ergebnisses.
4. Und schliesslich eine Zahl veroeffentlicht ("plus 36 Prozent"), die aus
   einer einzigen Reihenfolge stammte. Sie hielt sich laenger als die drei
   davor, weil ihr Vorzeichen plausibel war.

Dieselbe Fehlerklasse wie 54, 59 und 61, fuer die es `_bemassung.py` schon
gibt: Was mehrfach vergessen wurde, gehoert in eine Funktion, die es von
selbst macht, statt in eine Lehre, an die man sich erinnern muss (Lektion 38).

**Die Tests rechnen nicht wirklich.** `vergleiche` nimmt eine Uhr entgegen;
hier ist es eine gestellte, die vorgegebene Zeitspannen liefert. Damit sind
die Erwartungen exakt statt ungefaehr, und die Tests kosten Millisekunden --
ein Messhelfer, dessen Tests selbst von der Maschinenlast abhaengen, waere ein
schlechter Scherz.

**Die Abfolge, auf die sich die Erwartungen beziehen**, bei zwei Kandidaten
a und b: Vorlaufrunde 1 (a, b), Vorlaufrunde 2 (a, b) -- und weitere Runden,
bis zwei aufeinanderfolgende dicht beieinander liegen --, dann hin (a, b),
dann zurueck (b, a).
"""

from __future__ import annotations

import pytest
from _messung import EINLAUF_HOECHSTENS, MINDESTKANDIDATEN, Vergleich, vergleiche


class Uhr:
    """Eine gestellte Uhr: liefert die vorgegebenen Zeitspannen der Reihe nach.

    `perf_counter` wird je Lauf zweimal gerufen (vorher, nachher). Die Uhr
    zaehlt deshalb in Schritten: Jede Spanne wird einmal aufgeschlagen. Nach
    der Liste liefert sie `rest`, damit ein Test nur die Spannen aufschreiben
    muss, auf die es ihm ankommt.
    """

    def __init__(self, *spannen: float, rest: float = 1.0) -> None:
        self.spannen = list(spannen)
        self.rest = rest
        self.jetzt = 0.0
        self.aufrufe = 0

    def __call__(self) -> float:
        if self.aufrufe % 2 == 1:
            nummer = self.aufrufe // 2
            self.jetzt += self.spannen[nummer] if nummer < len(self.spannen) else self.rest
        self.aufrufe += 1
        return self.jetzt


def kandidat(einheiten: int, mitschrift: list[str] | None = None, name: str = ""):
    def rechne() -> int:
        if mitschrift is not None:
            mitschrift.append(name)
        return einheiten

    return rechne


def zwei(mitschrift: list[str] | None = None, einheiten: int = 1):
    return {
        "a": kandidat(einheiten, mitschrift, "a"),
        "b": kandidat(einheiten, mitschrift, "b"),
    }


# Ruhige Uhr: alle Spannen gleich, also laeuft es nach zwei Runden ein.
RUHIG = 1.0


class TestDerVorlauf:
    """Der Prozess braucht mehrere Laeufe, bis er sich einlaeuft."""

    def test_eine_runde_ist_je_ein_lauf_aller_kandidaten(self):
        """Nicht nur des ersten: Die Kandidaten gehen verschiedene Wege durch
        den Code -- hier mit und ohne adjungierte Loesung --, und ein Vorlauf,
        der nur den einen waermt, benachteiligt den anderen."""
        mitschrift: list[str] = []
        v = vergleiche(zwei(mitschrift), uhr=Uhr(rest=RUHIG))
        assert v.vorlaufrunden == 2
        assert mitschrift[:4] == ["a", "b", "a", "b"]

    def test_er_laeuft_weiter_bis_es_sich_beruhigt(self):
        """**Diese Regel hat eine Messung erzwungen.** Fuenf gleiche Laeufe mit
        5808 Elementen: 1368,7 -- 1111,9 -- 930,8 -- 946,1 -- 944,6 ms je
        Iteration. Erst ab der dritten Runde ist es stabil. Mit nur einem
        verworfenen Vorlauf fielen die beiden naechsten Messungen in die
        Aufwaermphase -- genau das hat den ersten Einsatz dieses Helfers einen
        Vergleich mit 67 Prozent Streuung liefern lassen.

        Hier: Runde 1 summiert 20, Runde 2 summiert 4, Runde 3 summiert 4.
        Erst 2 gegen 3 liegen dicht genug beieinander.
        """
        v = vergleiche(zwei(), uhr=Uhr(10.0, 10.0, 2.0, 2.0, 2.0, 2.0, rest=1.0))
        assert v.vorlaufrunden == 3
        assert v.eingelaufen

    def test_er_zaehlt_nicht_mit(self):
        """Der teure Vorlauf darf das Ergebnis nicht faerben."""
        v = vergleiche(zwei(), uhr=Uhr(10.0, 10.0, 1.0, 1.0, rest=1.0))
        assert v["a"].je_einheit == pytest.approx(1.0)
        assert v["b"].je_einheit == pytest.approx(1.0)

    def test_laeuft_es_nie_ein_wird_das_gesagt(self):
        """Dann war die Maschine bis zuletzt nicht in einem stabilen Zustand,
        und alle Zahlen darunter stehen auf Sand. Das gehoert berichtet, nicht
        weggewartet."""
        immer_anders = Uhr(*[2.0**i for i in range(20)], rest=1e9)
        v = vergleiche(zwei(), uhr=immer_anders)
        assert not v.eingelaufen
        assert v.vorlaufrunden == EINLAUF_HOECHSTENS
        assert not v.verlaesslich
        assert "nicht eingelaufen" in str(v).lower()


class TestBeideReihenfolgen:
    def test_jeder_kandidat_wird_zweimal_gemessen(self):
        mitschrift: list[str] = []
        vergleiche(zwei(mitschrift), uhr=Uhr(rest=RUHIG))
        gemessen = mitschrift[4:]
        assert gemessen == ["a", "b", "b", "a"]

    def test_gemittelt_wird_ueber_beide(self):
        """Vorlauf viermal 1, dann hin a=2, b=4 und zurueck b=6, a=8.
        Also a = (2+8)/2 = 5 und b = (4+6)/2 = 5 je Einheit."""
        v = vergleiche(zwei(), uhr=Uhr(1.0, 1.0, 1.0, 1.0, 2.0, 4.0, 6.0, 8.0))
        assert v["a"].je_einheit == pytest.approx(5.0)
        assert v["b"].je_einheit == pytest.approx(5.0)


class TestDieNormierung:
    def test_auf_die_arbeitsmenge_geteilt(self):
        """Ein Lauf, der doppelt so viel Arbeit macht, darf nicht doppelt so
        teuer aussehen. Genau das war der erste der vier Fehler."""
        v = vergleiche(
            {"wenig": kandidat(10), "viel": kandidat(20)},
            uhr=Uhr(1.0, 2.0, 1.0, 2.0, 10.0, 20.0, 20.0, 10.0),
        )
        assert v["wenig"].je_einheit == pytest.approx(1.0)
        assert v["viel"].je_einheit == pytest.approx(1.0)
        assert v.aufpreis("wenig", "viel") == pytest.approx(0.0)

    def test_der_aufpreis_ist_das_verhaeltnis(self):
        v = vergleiche(zwei(), uhr=Uhr(1.0, 1.0, 1.0, 1.0, 10.0, 13.0, 13.0, 10.0))
        assert v.aufpreis("a", "b") == pytest.approx(0.30)

    def test_eine_arbeitsmenge_von_null_wird_gemeldet(self):
        """Dann liesse sich nicht normieren, und das Ergebnis waere eine
        Division durch null statt einer Meldung."""
        with pytest.raises(ValueError, match="Arbeitsmenge"):
            vergleiche({"a": kandidat(0), "b": kandidat(1)}, uhr=Uhr(rest=RUHIG))


class TestWennDieReihenfolgenSichWidersprechen:
    """Der eigentliche Zweck: sagen, wann das Ergebnis keine Zahl ist."""

    def test_einig_heisst_nicht_strittig(self):
        v = vergleiche(zwei(), uhr=Uhr(1.0, 1.0, 1.0, 1.0, 10.0, 20.0, 20.0, 10.0))
        assert not v.strittig
        assert v.verlaesslich

    def test_widerspruch_wird_gemeldet(self):
        """Hin ist a schneller, zurueck ist b schneller -- dann sagt der
        Aufbau nichts ueber die Kandidaten, sondern ueber die Reihenfolge.

        Hin a=10, b=20; zurueck b=10, a=20. Beide Mittel sind 15, die
        Streuung je Kandidat ist aber 10.
        """
        v = vergleiche(zwei(), uhr=Uhr(1.0, 1.0, 1.0, 1.0, 10.0, 20.0, 10.0, 20.0))
        assert v.strittig
        assert not v.verlaesslich

    def test_streuung_groesser_als_der_unterschied_ist_strittig(self):
        """Auch ohne Vorzeichenwechsel: Ist die Schwankung je Kandidat
        groesser als der Abstand zwischen ihnen, ist nichts entschieden.

        **Das ist der Fall, der die veroeffentlichte Zahl gekippt hat.** Bei
        5808 Elementen lagen die Reihenfolgen 67 bis 70 Prozent auseinander,
        der gesuchte Unterschied bei rund 50 -- die "plus 36 Prozent" waren
        Rauschen.
        """
        v = vergleiche(zwei(), uhr=Uhr(1.0, 1.0, 1.0, 1.0, 10.0, 11.0, 20.0, 19.0))
        assert v.strittig

    def test_eine_strittige_messung_sagt_es_im_klartext(self):
        v = vergleiche(zwei(), uhr=Uhr(1.0, 1.0, 1.0, 1.0, 10.0, 20.0, 10.0, 20.0))
        assert "strittig" in str(v).lower()


class TestFehlerbehandlung:
    def test_ein_einzelner_kandidat_ist_kein_vergleich(self):
        with pytest.raises(ValueError, match="mindestens"):
            vergleiche({"a": kandidat(1)}, uhr=Uhr(rest=RUHIG))
        assert MINDESTKANDIDATEN == 2

    def test_ein_unbekannter_name_im_aufpreis_wird_gemeldet(self):
        v = vergleiche(zwei(), uhr=Uhr(rest=RUHIG))
        with pytest.raises(KeyError, match="c"):
            v.aufpreis("a", "c")


class TestDieAusgabe:
    def test_sie_nennt_jeden_kandidaten_mit_seiner_zahl(self):
        v = vergleiche(
            {"ohne": kandidat(1), "mit": kandidat(1)},
            uhr=Uhr(1.0, 1.0, 1.0, 1.0, 10.0, 13.0, 13.0, 10.0),
        )
        text = str(v)
        assert "ohne" in text and "mit" in text
        assert "Vorlaufrunden" in text
        assert isinstance(v, Vergleich)
