"""Die Dokumente duerfen sich nicht widersprechen.

**Warum es diesen Test gibt.** Zweimal an einem Tag stand dieselbe Aussage
an zwei Orten, und ich habe nur einen gepflegt:

* Der Satz, welcher Nachweis noch fehlt, stand im Ablauf (damals `cli.py`,
  heute `projekt.py`) und im README. In
  der Kommandozeile habe ich ihn berichtigt -- er nannte faelschlich M7 und
  behauptete, den Nachweis gebe es gar nicht --, im README blieb er falsch
  stehen.
* Der Stand von M7 stand im README als "abgeschlossen" und im Arbeitsstand
  als "Rechenteil fertig". Beides habe ich selbst geschrieben, im Abstand
  von einer Stunde.

Lektion 27 sagt, eine Herleitung gehoere an **eine** Stelle. Fuer
Statusaussagen gilt dasselbe, nur laesst sich ein README nicht auf einen
Verweis eindampfen -- ein Aussenstehender soll es lesen koennen, ohne
`docs/` zu oeffnen. Was bleibt, ist eine Pruefung: Wo dieselbe Aussage
zweimal steht, muss sie uebereinstimmen.

Geprueft wird die **Aussage**, nicht der Wortlaut: ob ein Meilenstein als
abgeschlossen gilt, nicht wie es formuliert ist.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[1]
README = WURZEL / "README.md"
ARBEITSSTAND = WURZEL / "docs" / "arbeitsstand.md"

# "abgeschlossen" ist das Wort, mit dem beide Dokumente einen fertigen
# Meilenstein bezeichnen. Es steht mal mit, mal ohne Sternchen.
FERTIG = "abgeschlossen"

# **Und die Verneinung zaehlt.** Am 19.10.2026 bekam M8 die Ueberschrift
# "im Kern gebaut, noch **nicht** abgeschlossen" -- und dieser Test las sie
# als abgeschlossen, weil er nach dem blossen Wort suchte. Ein Statustest,
# der die Verneinung uebersieht, prueft den Wortlaut und nicht die Aussage,
# also genau das, was sein eigener Kopf ihm verbietet.
VERNEINUNGEN = ("nicht abgeschlossen", "noch nicht", "unvollstaendig")


def _gilt_als_fertig(text: str) -> bool:
    """Ob dieser Text einen Meilenstein als abgeschlossen fuehrt."""
    klein = text.lower()
    if any(v in klein for v in VERNEINUNGEN):
        return False
    return FERTIG in klein


def _readme_stand() -> dict[str, bool]:
    """Die Meilensteintabelle des README: `| M7 Druckausrichtung | ... |`."""
    stand = {}
    for zeile in README.read_text(encoding="utf-8").splitlines():
        treffer = re.match(r"\|\s*(M\d)\b[^|]*\|([^|]*)\|", zeile)
        if treffer:
            stand[treffer.group(1)] = _gilt_als_fertig(treffer.group(2))
    return stand


def _arbeitsstand_stand() -> dict[str, bool]:
    """Die Ueberschriften des Arbeitsstands: `### M7 ... -- abgeschlossen`.

    Ein Meilenstein kann mehrere Ueberschriften haben -- M6 hat eine fuer
    die erste Haelfte und eine fuer den Abschluss. Es zaehlt, ob **eine**
    davon ihn als abgeschlossen fuehrt.
    """
    stand: dict[str, bool] = {}
    for zeile in ARBEITSSTAND.read_text(encoding="utf-8").splitlines():
        treffer = re.match(r"###\s+(M\d)\b(.*)", zeile)
        if treffer:
            name = treffer.group(1)
            stand[name] = stand.get(name, False) or _gilt_als_fertig(treffer.group(2))
    return stand


class TestDerStandIstInBeidenDokumentenDerselbe:
    def test_beide_fuehren_dieselben_meilensteine(self):
        assert set(_readme_stand()) == set(_arbeitsstand_stand())

    @pytest.mark.parametrize("meilenstein", sorted(_readme_stand()))
    def test_abgeschlossen_heisst_in_beiden_dasselbe(self, meilenstein: str):
        """Eine Tabelle, die 'abgeschlossen' sagt, waehrend der Arbeitsstand
        'Rechenteil fertig' sagt, ist keine Nachlaessigkeit in der Form --
        sie sagt einem Leser etwas anderes."""
        readme = _readme_stand()[meilenstein]
        arbeitsstand = _arbeitsstand_stand()[meilenstein]
        assert readme == arbeitsstand, (
            f"{meilenstein}: README sagt "
            f"{'abgeschlossen' if readme else 'offen'}, arbeitsstand.md sagt "
            f"{'abgeschlossen' if arbeitsstand else 'offen'}."
        )


class TestKeinMeilensteinWirdFalschZugeordnet:
    """Der Hinweis am Ende eines Laufs nannte zweimal den falschen
    Meilenstein -- erst M6, dann M7 -- und blieb beide Male stehen, nachdem
    er falsch geworden war.

    Eine Meilensteinnummer in einem Text, den der Nutzer sieht, veraltet
    stiller als eine Zahl: Sie faellt niemandem auf, weil sie nie
    nachgerechnet wird.
    """

    def test_der_hinweis_des_ablaufs_nennt_keine_meilensteinnummer(self):
        from strukturoptimierer.projekt import FEHLT_NOCH

        assert not re.search(r"\bM\d\b", FEHLT_NOCH), (
            f"Der Hinweis nennt eine Meilensteinnummer: {FEHLT_NOCH!r}. Sie veraltet "
            "still -- besser die Sache benennen."
        )


def _ohne_umbrueche(text: str) -> str:
    """Zusammengezogen auf einfache Leerzeichen, ohne Zitatzeichen."""
    return " ".join(text.replace("\n>", " ").replace(">", " ").split())


class TestDieLueckeStehtNurEinmal:
    """Der Satz, welcher Nachweis fehlt, steht in `cli.py` **und** im README.

    Genau diese Verdopplung ist schon zweimal auseinandergelaufen: einmal
    nannte sie den falschen Meilenstein, einmal behauptete sie, den Nachweis
    gebe es gar nicht -- berichtigt wurde jeweils nur die Kommandozeile. Ein
    dritter Fall kam am 18.10.2026 dazu: Nachdem die Festigkeit auf dem
    Tetraedernetz gebaut war, stand in beiden Dokumenten weiter, sie fehle.

    Statt beide Stellen zu pflegen, traegt das README den Satz **wortgleich**
    als Zitat, und dieser Test prueft es. Wer `FEHLT_NOCH` aendert und das
    README vergisst, bekommt es hier gesagt.
    """

    def test_das_readme_zitiert_den_hinweis_wortgleich(self):
        from strukturoptimierer.projekt import FEHLT_NOCH

        readme = _ohne_umbrueche(README.read_text(encoding="utf-8"))
        assert _ohne_umbrueche(FEHLT_NOCH) in readme, (
            "Das README zitiert den Hinweis der Kommandozeile nicht mehr wortgleich. "
            "Wurde FEHLT_NOCH geaendert? Dann gehoert das Zitat im Abschnitt "
            "'Was fehlt, fehlt sichtbar' mitgeaendert."
        )
