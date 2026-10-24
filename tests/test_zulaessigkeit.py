"""War der Entwurf beim Abbruch ueberhaupt zulaessig?

**Der Anlass.** `darf_abbrechen` sieht auf drei Dinge: ob die
Fortsetzung von p und beta durch ist, ob sich die Entwurfsvariablen
kaum noch aendern und ob der Grauanteil klein ist. Volumen- und
Festigkeitsbedingung gehen **nicht** ein. Ein Lauf kann damit
"konvergiert" melden und die Bedingung reissen.

**Das Kriterium bleibt.** Das Konzept nennt genau diese drei
Bedingungen ("Abbruch bei kleiner Aenderung von x und kleinem
Grauanteil, dazu ein Iterationslimit"); eine vierte waere eine
Konzeptabweichung. Was dazukommt, ist eine **Auskunft**: Bericht und
Konsole sagen, ob beim Abbruch Volumen und Festigkeit eingehalten
waren. Damit sieht man an echten Laeufen, ob der Fall ueberhaupt
vorkommt -- und erst dann lohnt die Diskussion ueber das Kriterium.
"""

from __future__ import annotations

import dataclasses

import pytest

from strukturoptimierer.optimize.schleife import (
    MASSE_TOLERANZ,
    Zulaessigkeit,
    zulaessigkeit,
)


class Bedingung:
    def __init__(self, wert: float) -> None:
        self.wert = wert


class Ergebnis:
    def __init__(self, abbruchgrund: str = "konvergiert", festigkeit=()) -> None:
        self.abbruchgrund = abbruchgrund
        self.festigkeit = festigkeit


class Lauf:
    def __init__(self, abweichung: float, ergebnis: Ergebnis) -> None:
        self.massenabweichung = abweichung
        self.ergebnis = ergebnis


class TestDieMasse:
    def test_innerhalb_der_toleranz_ist_zulaessig(self):
        befund = zulaessigkeit(Lauf(0.5 * MASSE_TOLERANZ, Ergebnis()))
        assert befund.masse_eingehalten

    def test_darueber_nicht(self):
        befund = zulaessigkeit(Lauf(2.0 * MASSE_TOLERANZ, Ergebnis()))
        assert not befund.masse_eingehalten

    def test_auch_nach_unten_nicht(self):
        """Zu wenig Material ist genauso eine verletzte Bedingung wie zu viel."""
        befund = zulaessigkeit(Lauf(-2.0 * MASSE_TOLERANZ, Ergebnis()))
        assert not befund.masse_eingehalten


class TestDieFestigkeit:
    def test_ohne_bedingung_gibt_es_nichts_zu_pruefen(self):
        befund = zulaessigkeit(Lauf(0.0, Ergebnis(festigkeit=())))
        assert befund.festigkeit_eingehalten is None

    def test_unter_der_grenze_eingehalten(self):
        befund = zulaessigkeit(Lauf(0.0, Ergebnis(festigkeit=(Bedingung(0.8), Bedingung(0.95)))))
        assert befund.festigkeit_eingehalten is True

    def test_darueber_nicht(self):
        befund = zulaessigkeit(Lauf(0.0, Ergebnis(festigkeit=(Bedingung(0.8), Bedingung(1.05)))))
        assert befund.festigkeit_eingehalten is False

    def test_genau_auf_der_grenze_gilt_als_eingehalten(self):
        befund = zulaessigkeit(Lauf(0.0, Ergebnis(festigkeit=(Bedingung(1.0),))))
        assert befund.festigkeit_eingehalten is True


class TestDasGesamturteil:
    def test_alles_eingehalten(self):
        befund = zulaessigkeit(Lauf(0.0, Ergebnis(festigkeit=(Bedingung(0.5),))))
        assert befund.zulaessig

    def test_eine_verletzte_bedingung_genuegt(self):
        befund = zulaessigkeit(Lauf(0.0, Ergebnis(festigkeit=(Bedingung(1.4),))))
        assert not befund.zulaessig

    def test_der_text_nennt_die_verletzte_bedingung(self):
        befund = zulaessigkeit(Lauf(0.09, Ergebnis(festigkeit=(Bedingung(1.4),))))
        text = befund.als_text()
        assert "Masse" in text and "Festigkeit" in text

    def test_und_bei_zulaessigem_entwurf_sagt_er_das(self):
        assert "eingehalten" in zulaessigkeit(Lauf(0.0, Ergebnis())).als_text()


class TestDieWarnung:
    def test_ein_konvergierter_aber_unzulaessiger_lauf_wird_gemeldet(self):
        """Der Fall, um den es geht: Das Abbruchkriterium sagt fertig,
        die Bedingung ist verletzt."""
        befund = zulaessigkeit(
            Lauf(0.0, Ergebnis(abbruchgrund="konvergiert", festigkeit=(Bedingung(1.4),)))
        )
        assert befund.warnungen
        assert "konvergiert" in befund.warnungen[0]

    def test_an_der_iterationsgrenze_wird_nicht_zusaetzlich_gewarnt(self):
        """Dort sagt schon `pruefe_konvergenz`, was los ist -- zwei
        Warnungen zu derselben Sache sind eine zu viel."""
        befund = zulaessigkeit(
            Lauf(0.0, Ergebnis(abbruchgrund="iterationsgrenze", festigkeit=(Bedingung(1.4),)))
        )
        assert not befund.warnungen

    def test_ein_zulaessiger_lauf_warnt_nicht(self):
        assert not zulaessigkeit(Lauf(0.0, Ergebnis())).warnungen


class TestDerBefundIstUnveraenderlich:
    def test_er_laesst_sich_nicht_nachtraeglich_verstellen(self):
        befund = zulaessigkeit(Lauf(0.0, Ergebnis()))
        with pytest.raises(dataclasses.FrozenInstanceError):
            befund.masse_eingehalten = False  # type: ignore[misc]
        assert isinstance(befund, Zulaessigkeit)
