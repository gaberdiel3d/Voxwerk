# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Befehl, mit dem ein Nutzer ein eigenes Bauteil rechnen kann.

Bis hierher ging das nur, indem man ein Python-Skript schrieb. Der Anlass ist
gemessen: Der Abnahmefall mit echter CAD-Geometrie hat vier Fehler gefunden,
die 800 Einheitentests nicht gefunden haben -- den 11,2-GiB-Speicherblock,
den Filter, der jedes CAD-Teil fuer schwebend hielt, drei Messfehler in der
Netzpruefung und den schwebenden Brueckenanker. Alle vier treten nur bei
echter Geometrie auf. Wer selbst rechnen kann, findet mehr davon.

Zwei Unterbefehle:

* `pruefe` liest die Konfiguration und baut die Aufgabe, **ohne** zu rechnen.
  Das kostet Sekunden statt einer halben Stunde und faengt Tippfehler in der
  Konfiguration, bevor sie Rechenzeit kosten.
* `rechne` zieht den ganzen Weg durch und legt Ergebnisse ab.

**Was der Bericht sagen muss:** Was am Nachweis offen ist, gehoert auf die
Konsole und in den Bericht -- ein Ergebnis, das steif ist und die Zielmasse
trifft, sieht fertig aus und ist es damit noch nicht. Der Satz dazu steht in
`projekt.FEHLT_NOCH`; dass er ankommt, prueft dieser Test.

Die Konfiguration hier ist bewusst die **kleinste**, mit der ein Lauf
durchgeht, und nicht die aus `test_aufbau.py`: Sie ist zugleich das Beispiel
dafuer, was ein Nutzer mindestens hinschreiben muss.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402

trimesh = pytest.importorskip("trimesh")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from voxwerk.cli import haupt  # noqa: E402
from voxwerk.urteil import RUECKGABE_PROGRAMMFEHLER  # noqa: E402

# Ein flacher Quader: 24 x 12 x 6 mm, Voxelkante 2 mm. Das Gitter ist dann
# nicht 12 x 6 x 3, sondern 14 x 8 x 5: `pruefe_bettflaeche` legt ringsum eine
# Voxelschicht Rand dazu, damit die Oberflaeche nicht auf der Gittergrenze
# liegt. Davon sind 216 Elemente Material.
# Klein genug fuer einen Test, gross genug fuer einen vollstaendigen Lauf.
KONFIGURATION = """version: 1
bauraum:
  datei: bauteil.stl
  einheit: mm
druck:
  schichthoehe_mm: 0.2
  ueberhangwinkel_grad: 45
  bruecken_laenge_mm: 6
  min_durchmesser_xy_mm: 6.0
  druckrichtungen:
    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
  richtung_wahl: flach
material: pla_basic
voxelgroesse_mm: 2.0
ziel:
  gewichtsreduktion: {prozent: 50}
lager:
  - name: links
    auswahl:
      ebene: {punkt_mm: [0, 0, 0], normale: [-1, 0, 0]}
kraefte:
  - name: rechts
    lastfall: 1
    auswahl:
      ebene: {punkt_mm: [24, 0, 0], normale: [1, 0, 0]}
    kraft_N: [0, 0, -50]
experte: {}
"""

# Die Berichtstests brauchen eine vollständige Festigkeitsprüfung. Die Lastplatte
# nimmt die verteilte Last auf, der Steg verbindet sie auch im kurzen Lauf mit dem Lager.
KONFIGURATION_BERICHT = (
    KONFIGURATION
    + """geschuetzt:
  - name: lastplatte
    auswahl:
      quader: {unten_mm: [21, 0, 0], oben_mm: [24, 12, 6]}
  - name: steg_zum_lager
    auswahl:
      quader: {unten_mm: [0, 4, 2], oben_mm: [24, 8, 4]}
"""
)


def _lege_projekt_an(ordner: Path, konfiguration: str = KONFIGURATION) -> Path:
    """Legt Geometrie, Konfiguration und Werkstoff an, wie ein Nutzer es tut."""
    ordner.mkdir(parents=True, exist_ok=True)
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(konfiguration, encoding="utf-8")

    quelle = mitgelieferte_profile() / "pla_basic.yaml"
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pla_basic.yaml").write_text(
        quelle.read_text(encoding="utf-8"), encoding="utf-8"
    )
    return ordner


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    """Ein vollstaendiges kleines Projekt: Geometrie, Konfiguration, Material."""
    return _lege_projekt_an(tmp_path)


@pytest.fixture(scope="module")
def gerechnet(tmp_path_factory):
    """Ein einziger Lauf fuer alle Pruefungen an seinem Ergebnis.

    Der Lauf kostet Sekunden, aber nicht nichts; ihn je Test zu wiederholen
    waere Verschwendung ohne Erkenntnis.
    """
    ordner = _lege_projekt_an(tmp_path_factory.mktemp("rechne"), KONFIGURATION_BERICHT)
    ziel = ordner / "ergebnis"
    code = haupt(
        ["rechne", str(ordner / "lauf.yaml"), "--ausgabe", str(ziel), "--iterationen", "12"]
    )
    return code, ziel


@pytest.mark.parametrize("modus", ["ohne", "minimieren", "unbeschraenkt"])
def test_stuetzmodus_waehlt_einen_lauf_und_steht_im_bericht(projekt, modus, capsys):
    from voxwerk.core.problem import STUETZMODI

    datei = projekt / "lauf.yaml"
    original = datei.read_bytes()
    code = haupt(
        [
            "rechne",
            str(datei),
            "--stuetzmodus",
            modus,
            "--iterationen",
            "5",
            "--kein-nachweis",
            "--keine-nachrechnung",
            "--still",
        ]
    )
    assert code in (0, 2, 3)
    assert datei.read_bytes() == original
    ziel = projekt / "ergebnis"
    bericht = (ziel / "bericht.html").read_text(encoding="utf-8")
    assert STUETZMODI[modus] in bericht
    assert ("Stützkennwert der Optimierung" in bericht) is (modus == "minimieren")
    assert capsys.readouterr().out.count("Lauf, höchstens") == 1


class TestPruefe:
    """`pruefe` beantwortet in Sekunden, ob die Konfiguration traegt."""

    def test_eine_gueltige_konfiguration_wird_angenommen(self, projekt, capsys):
        assert haupt(["prüfe", str(projekt / "lauf.yaml")]) == 0
        ausgabe = capsys.readouterr().out
        # 14 x 8 x 5, nicht 12 x 6 x 3 -- siehe den Kommentar an KONFIGURATION.
        assert "14 x 8 x 5" in ausgabe, ausgabe
        assert "Elemente" in ausgabe

    def test_die_pruefansicht_nennt_die_groesse_des_gleichungssystems(self, projekt, capsys):
        """Konzept, "Regeln fuer die Numerik": Der Planer nennt vor jedem Lauf
        Elementzahl, Freiheitsgrade, Speicher und Zeit.

        Die ersten drei kosten keine Rechnung und gehoeren deshalb schon in
        die Pruefansicht. Die Zeit braucht eine Messung und kommt waehrend
        des Laufs als Hochrechnung.
        """
        haupt(["prüfe", str(projekt / "lauf.yaml")])
        ausgabe = capsys.readouterr().out
        assert "Freiheitsgrade" in ausgabe
        assert "Matrix" in ausgabe
        assert "MB" in ausgabe

    def test_pruefe_rechnet_nicht(self, projekt, capsys):
        """Sonst waere der Unterbefehl sinnlos -- er soll ja Zeit sparen."""
        haupt(["prüfe", str(projekt / "lauf.yaml")])
        assert not list(projekt.glob("ergebnis*"))
        assert "Nachgiebigkeit" not in capsys.readouterr().out

    def test_eine_kaputte_konfiguration_wird_gemeldet(self, projekt, capsys):
        pfad = projekt / "lauf.yaml"
        pfad.write_text(
            KONFIGURATION.replace("voxelgroesse_mm: 2.0", "voxelgroesse_mm: -1"), encoding="utf-8"
        )
        assert haupt(["prüfe", str(pfad)]) != 0
        assert "voxelgroesse_mm" in capsys.readouterr().err

    def test_eine_fehlende_datei_wird_gemeldet(self, projekt, capsys):
        assert haupt(["prüfe", str(projekt / "gibtsnicht.yaml")]) != 0
        fehler = capsys.readouterr().err
        assert "gibtsnicht.yaml" in fehler


class TestRechne:
    """Der ganze Weg, einmal durch."""

    def test_der_lauf_geht_durch(self, gerechnet):
        """Der Weg geht durch -- was das Bauteil angeht, sagt der Status.

        **Hier stand bis zum 24.10.2026 `code == 0`.** Das hiess
        zweierlei zugleich: "der Weg ging durch" und "nichts zu
        beanstanden". Lastplatte und Steg ermöglichen die Festigkeitsprüfung.
        Die übrigen Prüfungen können den grob aufgelösten Quader beanstanden.

        Geprueft wird deshalb: Der Lauf kam durch (kein Programmfehler)
        und sein Urteil ist in sich stimmig.
        """
        import json

        from voxwerk.urteil import RUECKGABE_PROGRAMMFEHLER

        code, ziel = gerechnet
        assert code != RUECKGABE_PROGRAMMFEHLER
        inhalt = json.loads((Path(ziel) / "status.json").read_text(encoding="utf-8"))
        assert inhalt["lauf"] == "abgeschlossen"
        assert inhalt["rueckgabewert"] == code

    def test_der_lauf_rechnet_seine_restzeit_hoch(self, projekt, tmp_path, capsys):
        """Ein halbstuendiger Lauf soll sagen, wie lange er noch braucht.

        Die Zahl kostet nichts: Die Schleife stoppt jede Iteration ohnehin.
        Ein eigener Kalibrierlauf waere bei 150 Iterationen rund drei
        Prozent Rechenzeit fuer eine Zahl, die schon da ist.
        """
        haupt(
            [
                "rechne",
                str(projekt / "lauf.yaml"),
                "--ausgabe",
                str(tmp_path / "hochrechnung"),
                "--iterationen",
                "6",
            ]
        )
        ausgabe = capsys.readouterr().out
        assert "Hochrechnung nach 4 Iterationen" in ausgabe, ausgabe
        assert "s je Iteration" in ausgabe
        assert "untere Schranke" in ausgabe

    @pytest.mark.parametrize(
        "name",
        [
            "bericht.html",
            "ergebnis.stl",
            "dichtefeld.npz",
            "verlauf.jsonl",
            "konfiguration.yaml",
            "pruefansicht.html",
        ],
    )
    def test_jede_ausgabedatei_entsteht(self, gerechnet, name):
        _code, ziel = gerechnet
        assert (ziel / name).is_file(), sorted(p.name for p in ziel.iterdir())

    def test_die_pruefansicht_nennt_die_konstanten_des_laufs(self, gerechnet):
        """Konzept: Sie "wird mit dem Ergebnis gespeichert" und traegt die
        internen Konstanten. Ein Ergebnis ohne sie liesse sich spaeter nicht
        mehr nachvollziehen -- man wuesste nicht, womit gerechnet wurde."""
        _code, ziel = gerechnet
        text = (ziel / "pruefansicht.html").read_text(encoding="utf-8")
        assert "max_iterationen" in text
        assert "P_NORM" in text
        assert "erwartete Bauteilmasse" in text

    def test_die_konfiguration_wird_mitkopiert(self, gerechnet):
        """Ohne sie laesst sich ein Ergebnis spaeter nicht mehr zuordnen."""
        _code, ziel = gerechnet
        assert (ziel / "konfiguration.yaml").read_text(encoding="utf-8") == KONFIGURATION_BERICHT

    def test_der_bericht_weist_die_festigkeit_mit_ihren_grenzen_aus(self, gerechnet):
        """Der wichtigste Test hier.

        Ein Ergebnis, das steif ist und die Zielmasse trifft, sieht fertig
        aus. Seit der ersten Haelfte von M6 **prueft** das Programm die
        Festigkeit -- aber die Bedingung war nicht Teil der Optimierung, und
        eine Neuberechnung mit geringerer Reduktion gibt es noch nicht.
        Genau diese Einschraenkung darf der Bericht nicht verschweigen, sonst
        liest sich ein "haelt" wie ein Ergebnis, auf das hin optimiert wurde.
        """
        _code, ziel = gerechnet
        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        assert "Festigkeit" in text
        assert "Auslastung" in text
        assert "nicht Teil der Optimierung" in text
        assert "Neuberechnung" in text

    def test_der_bericht_stellt_die_auslastung_vorher_und_nachher(self, gerechnet):
        """Konzept, Oberfläche: "Kennzahlen vorher und nachher (Masse,
        Steifigkeit, **Auslastungsbereich**)". Die Masse und die
        Steifigkeit standen da, die Auslastung nur nachher.
        """
        _code, ziel = gerechnet
        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        abschnitt = text.split("Vorher und nachher", 1)[1]
        assert "Auslastung" in abschnitt
        assert "Grenze ist 1,0" in abschnitt

    def test_der_bericht_nennt_die_auslastung_als_bereich(self, gerechnet):
        """Konzept: "Auslastung als Bereich (niedriger, mittlerer, hoher
        Materialwert)"."""
        _code, ziel = gerechnet
        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        assert "niedriger Materialwert" in text
        assert "Sicherheitsfaktor eingerechnet" in text

    def test_der_befehl_sagt_es_auch_auf_der_konsole(self, projekt, capsys, tmp_path):
        """Wer den Bericht nicht oeffnet, muss es trotzdem erfahren."""
        haupt(
            [
                "rechne",
                str(projekt / "lauf.yaml"),
                "--ausgabe",
                str(tmp_path / "aus"),
                "--iterationen",
                "6",
            ]
        )
        ausgabe = capsys.readouterr().out
        # **Gegen die Quelle, nicht gegen den Wortlaut.** Was noch fehlt, hat
        # sich dreimal geaendert: erst die Bedingung in der Schleife (bis
        # M6), dann -- falsch -- "der unabhaengige Nachweis", den es seit M3
        # gibt, dann die Festigkeit auf dem Tetraedernetz (gebaut am
        # 18.10.2026). Jedes Mal stand hier der alte Wortlaut und musste
        # nachgezogen werden. Geprueft wird deshalb, dass der Hinweis
        # **ueberhaupt** erscheint, und zwar der aus `projekt.py` -- denselben
        # Satz zitiert auch das README, siehe `tests/test_dokumente.py`.
        from voxwerk.projekt import FEHLT_NOCH

        assert FEHLT_NOCH in ausgabe, ausgabe

    def test_der_schalter_gegen_die_nachrechnung_wird_angenommen(self, projekt, tmp_path):
        """Die Nachrechnung kostet bis zu drei weitere Laeufe. Wer einen
        langen Lauf fuer eine Pruefung anstoesst, soll das abschalten koennen,
        ohne dass die Rechenzeit unversehens vervierfacht wird.

        Geprueft wird, dass der Schalter angenommen wird und der Lauf
        durchlaeuft -- ob die Nachrechnung ausbleibt, haengt daran, ob die
        Festigkeit des Pruefprojekts ueberhaupt ueberschritten ist, und das
        soll dieser Test nicht erzwingen. Die Regel selbst prueft
        `test_nachrechnung.py`.
        """
        code = haupt(
            [
                "rechne",
                str(projekt / "lauf.yaml"),
                "--ausgabe",
                str(tmp_path / "aus"),
                "--iterationen",
                "4",
                "--still",
                "--keine-nachrechnung",
            ]
        )
        # Nicht `== 0`: Der Pruefkoerper dieser Datei ist beanstandet
        # (siehe `test_der_lauf_geht_durch`). Geprueft wird hier, dass der
        # Schalter angenommen wird und der Lauf durchkommt.
        assert code != RUECKGABE_PROGRAMMFEHLER
        assert (tmp_path / "aus" / "bericht.html").is_file()

    def test_das_dichtefeld_laesst_sich_wieder_lesen(self, gerechnet):
        from voxwerk.report.ausgabe import lies_dichtefeld

        _code, ziel = gerechnet
        dichte, gitter = lies_dichtefeld(ziel / "dichtefeld.npz")
        assert dichte.shape == (gitter.nel,)
        assert gitter.abmessungen == (14, 8, 5)
        assert np.all((dichte >= 0.0) & (dichte <= 1.0 + 1e-6))


class TestFortschritt:
    """Ein halbstuendiger Lauf ohne Lebenszeichen laesst den Nutzer raten, ob
    das Programm rechnet oder haengt."""

    def test_jede_iteration_gibt_eine_zeile(self, projekt, capsys, tmp_path):
        haupt(
            [
                "rechne",
                str(projekt / "lauf.yaml"),
                "--ausgabe",
                str(tmp_path / "aus"),
                "--iterationen",
                "4",
            ]
        )
        ausgabe = capsys.readouterr().out
        assert ausgabe.count("c = ") == 4, ausgabe

    def test_still_schweigt(self, projekt, capsys, tmp_path):
        haupt(
            [
                "rechne",
                str(projekt / "lauf.yaml"),
                "--ausgabe",
                str(tmp_path / "aus"),
                "--iterationen",
                "4",
                "--still",
            ]
        )
        ausgabe = capsys.readouterr().out
        assert "c = " not in ausgabe
        # Die Zusammenfassung bleibt -- "still" heisst nicht "stumm".
        assert "Nachgiebigkeit" in ausgabe


class TestAufruf:
    def test_ohne_unterbefehl_gibt_es_eine_hilfe(self, capsys):
        with pytest.raises(SystemExit) as abbruch:
            haupt([])
        assert abbruch.value.code != 0

    def test_eine_unbekannte_lage_wird_gemeldet(self, projekt, capsys, tmp_path):
        code = haupt(
            [
                "rechne",
                str(projekt / "lauf.yaml"),
                "--lage",
                "gibtsnicht",
                "--ausgabe",
                str(tmp_path / "aus"),
                "--iterationen",
                "3",
            ]
        )
        assert code != 0
        assert "gibtsnicht" in capsys.readouterr().err

    def test_python_m_funktioniert(self, projekt):
        """Prueft `__main__.py` und den Rueckgabewert als Prozess.

        Der einzige Test, der den Befehl so aufruft, wie ein Nutzer es tut.
        Alles andere ruft `haupt` direkt und wuerde einen Fehler in
        `__main__.py` oder im Rueckgabewert nicht bemerken.
        """
        import subprocess

        umgebung = dict(os.environ)
        wurzel = Path(__file__).resolve().parents[1]
        umgebung["PYTHONPATH"] = str(wurzel / "src")
        fertig = subprocess.run(
            [sys.executable, "-m", "voxwerk", "prüfe", str(projekt / "lauf.yaml")],
            capture_output=True,
            text=True,
            env=umgebung,
            cwd=str(wurzel),
            check=False,
        )
        assert fertig.returncode == 0, fertig.stderr
        assert "14 x 8 x 5" in fertig.stdout


class TestFortsetze:
    """Ein unterbrochener Lauf muss dem durchgehenden gleichen.

    Das ist der Test, auf den es ankommt: Alles andere an der Fortsetzung
    (Checkpoint, Optimiererzustand, Bezugswert) ist nur Mittel dazu. Gerechnet
    wird durch den **ganzen** Befehl, nicht nur durch die Schleife -- der
    Befehl ist die Stelle, an der die Teile zusammenkommen.
    """

    def dichte(self, ordner: Path):
        from voxwerk.report.ausgabe import lies_dichtefeld

        return lies_dichtefeld(ordner / "dichtefeld.npz")[0]

    def test_unterbrochen_ergibt_dasselbe_wie_durchgehend(self, tmp_path):
        durch = _lege_projekt_an(tmp_path / "durch")
        geteilt = _lege_projekt_an(tmp_path / "geteilt")

        # Verglichen werden die Dichtefelder; der Rueckgabewert sagt hier
        # nur, dass kein Programmfehler dazwischenkam. Der Pruefkoerper
        # selbst ist beanstandet (siehe `test_der_lauf_geht_durch`).
        fehler = RUECKGABE_PROGRAMMFEHLER
        assert (
            haupt(["rechne", str(durch / "lauf.yaml"), "--iterationen", "8", "--still"]) != fehler
        )
        assert (
            haupt(["rechne", str(geteilt / "lauf.yaml"), "--iterationen", "4", "--still"]) != fehler
        )
        assert (
            haupt(["fortsetze", str(geteilt / "lauf.yaml"), "--iterationen", "8", "--still"])
            != fehler
        )

        a = self.dichte(durch / "ergebnis")
        b = self.dichte(geteilt / "ergebnis")
        assert np.array_equal(a, b), f"max. Abweichung {np.abs(a - b).max():.3e}"

    def test_der_verlauf_wird_fortgeschrieben_und_nicht_ueberschrieben(self, tmp_path):
        """Sonst waere der Verlauf der ersten Iterationen verloren -- und genau
        dafuer gibt es die Datei."""
        from voxwerk.report.ausgabe import lies_verlauf

        projekt = _lege_projekt_an(tmp_path / "p")
        haupt(["rechne", str(projekt / "lauf.yaml"), "--iterationen", "4", "--still"])
        haupt(["fortsetze", str(projekt / "lauf.yaml"), "--iterationen", "7", "--still"])
        zeilen = lies_verlauf(projekt / "ergebnis" / "verlauf.jsonl")
        assert [z["iteration"] for z in zeilen] == list(range(7))
        # Die Summe der Rückfälle kommt über den Checkpoint mit; ohne ihn
        # stünde ab Iteration 4 `null` (unbekannt).
        assert [z["rueckfaelle_zustand_bisher"] for z in zeilen] == [0] * 7
        assert {z["verfahren"] for z in zeilen} == {"direkt"}

    def test_ein_fehlender_checkpoint_wird_gemeldet(self, projekt, capsys):
        assert haupt(["fortsetze", str(projekt / "lauf.yaml")]) != 0
        assert "checkpoint.npz" in capsys.readouterr().err

    def test_eine_andere_bauteillage_wird_abgewiesen(self, tmp_path, capsys):
        """Der Fall, den eine Pruefung der Elementzahl nicht faengt.

        Dieselbe Geometrie in zwei Lagen hat dieselbe Elementzahl. Ohne die
        Kennung wuerde hier still weitergerechnet und ein falsches Ergebnis
        herauskommen.
        """
        projekt = _lege_projekt_an(tmp_path / "p")
        zeilen = KONFIGURATION.splitlines()
        stelle = zeilen.index("  richtung_wahl: flach")
        zeilen[stelle:stelle] = [
            "    - name: hochkant",
            "      ebene: {punkt_mm: [0, 0, 0], normale: [0, 1, 0]}",
        ]
        (projekt / "lauf.yaml").write_text("\n".join(zeilen) + "\n", encoding="utf-8")
        haupt(["rechne", str(projekt / "lauf.yaml"), "--iterationen", "3", "--still"])
        code = haupt(
            [
                "fortsetze",
                str(projekt / "lauf.yaml"),
                "--lage",
                "hochkant",
                "--iterationen",
                "6",
                "--still",
            ]
        )
        assert code != 0
        fehler = capsys.readouterr().err
        assert "bauteillage" in fehler and "hochkant" in fehler

    def test_ein_erschoepfter_checkpoint_wird_gemeldet(self, tmp_path, capsys):
        """Ohne Meldung saehe es aus wie ein Lauf, der nichts geaendert hat."""
        projekt = _lege_projekt_an(tmp_path / "p")
        haupt(["rechne", str(projekt / "lauf.yaml"), "--iterationen", "4", "--still"])
        assert haupt(["fortsetze", str(projekt / "lauf.yaml"), "--iterationen", "4"]) != 0
        assert "nichts mehr zu rechnen" in capsys.readouterr().err


# Dieselbe Geometrie wie oben, aber mit zwei Druckrichtungen und
# 'richtung_wahl: kurzsimulation'. Der Quader ist groesser als der der
# uebrigen Tests: Die Kurzrechnung vergroebert auf die doppelte Voxelkante
# und nimmt dann die Lasteinleitungszonen aus -- bei 6 mm Dicke und 4 mm
# Voxeln bliebe nichts uebrig (siehe `befunde.md`, "Die Kurzrechnung zur
# Druckausrichtung").
ZWEI_RICHTUNGEN = KONFIGURATION.replace(
    """    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
  richtung_wahl: flach""",
    """    - name: flach
      ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}
    - name: hochkant
      ebene: {punkt_mm: [0, 0, 0], normale: [1, 0, 0]}
  richtung_wahl: kurzsimulation""",
).replace("punkt_mm: [24, 0, 0]", "punkt_mm: [48, 0, 0]")


@pytest.fixture
def projekt_zwei_richtungen(tmp_path: Path) -> Path:
    ordner = tmp_path / "zwei"
    ordner.mkdir(parents=True, exist_ok=True)
    netz = trimesh.creation.box(extents=(48.0, 32.0, 24.0))
    netz.apply_translation([24.0, 16.0, 12.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(ZWEI_RICHTUNGEN, encoding="utf-8")
    quelle = mitgelieferte_profile() / "pla_basic.yaml"
    (ordner / "materials").mkdir()
    (ordner / "materials" / "pla_basic.yaml").write_text(
        quelle.read_text(encoding="utf-8"), encoding="utf-8"
    )
    return ordner


class TestAusrichtung:
    """Der Befehl zur Kurzrechnung (M7).

    Konzept: "Vorschlag. Mit Zahlen (Kennwert je Ausrichtung, Abstand zur
    zweiten Wahl, Ueberhang-Aufschlag). Bei knapper Entscheidung sagt das
    Programm das. **Der Nutzer bestaetigt oder legt die Ausrichtung selbst
    fest.**"
    """

    def test_der_befehl_laeuft_und_schlaegt_eine_lage_vor(self, projekt_zwei_richtungen, capsys):
        code = haupt(["ausrichtung", str(projekt_zwei_richtungen / "lauf.yaml")])
        ausgabe = capsys.readouterr().out
        assert code == 0
        assert "Vorschlag" in ausgabe
        assert "flach" in ausgabe and "hochkant" in ausgabe

    def test_er_nennt_die_zahlen_je_ausrichtung(self, projekt_zwei_richtungen, capsys):
        haupt(["ausrichtung", str(projekt_zwei_richtungen / "lauf.yaml")])
        ausgabe = capsys.readouterr().out
        assert "Zwischenschicht" in ausgabe
        assert "Stützbedarf" in ausgabe
        assert "Bett" in ausgabe
        assert "Abstand zur zweiten Wahl" in ausgabe

    def test_er_waehlt_nicht_fuer_den_nutzer(self, projekt_zwei_richtungen, capsys):
        """Der Vorschlag bleibt ein Vorschlag: Das Programm schreibt die
        Konfiguration nicht um, sondern sagt, was zu tun ist."""
        vorher = (projekt_zwei_richtungen / "lauf.yaml").read_text(encoding="utf-8")
        haupt(["ausrichtung", str(projekt_zwei_richtungen / "lauf.yaml")])
        assert (projekt_zwei_richtungen / "lauf.yaml").read_text(encoding="utf-8") == vorher
        assert "richtung_wahl" in capsys.readouterr().out

    def test_bei_einer_einzigen_richtung_sagt_er_das(self, projekt, capsys):
        """Das Pruefprojekt nennt nur eine Richtung."""
        code = haupt(["ausrichtung", str(projekt / "lauf.yaml")])
        # 1 ist der Code fuer eine gemeldete, erwartbare Fehlbedienung --
        # dieselbe Konvention wie fuer alle anderen Meldungen des Programms.
        assert code == 1
        assert "mindestens zwei" in capsys.readouterr().err

    def test_rechne_verweist_auf_den_befehl_statt_auf_einen_meilenstein(
        self, projekt_zwei_richtungen, capsys, tmp_path
    ):
        """Vorher stand da "gehoert zu M7 und ist noch nicht gebaut". Jetzt
        gibt es den Befehl, und die Meldung muss ihn nennen."""
        code = haupt(
            [
                "rechne",
                str(projekt_zwei_richtungen / "lauf.yaml"),
                "--ausgabe",
                str(tmp_path / "aus"),
                "--iterationen",
                "2",
            ]
        )
        assert code == 1
        fehler = capsys.readouterr().err
        assert "ausrichtung" in fehler
        assert "M7" not in fehler


class TestBeideSchreibweisenDesPruefbefehls:
    """`pruefe` ist der Hauptname, `prüfe` bleibt als Zweitname gueltig.

    Die uebrigen Befehle heissen schon ohne Umlaut (`oberflaeche`,
    nicht `oberfläche`) -- `prüfe` war der Ausreisser, und genau er
    stand in der Anleitung in der ASCII-Form. Wer bisher `prüfe` tippt,
    soll davon nichts merken.
    """

    def test_ohne_umlaut_wie_im_readme(self, projekt):
        assert haupt(["pruefe", str(projekt / "lauf.yaml")]) == 0

    def test_mit_umlaut_wie_bisher(self, projekt):
        assert haupt(["prüfe", str(projekt / "lauf.yaml")]) == 0

    def test_beide_tun_dasselbe(self, projekt, capsys):
        haupt(["pruefe", str(projekt / "lauf.yaml")])
        ohne = capsys.readouterr().out
        haupt(["prüfe", str(projekt / "lauf.yaml")])
        assert capsys.readouterr().out == ohne

    def test_als_unterprozess_genau_wie_dokumentiert(self, projekt):
        """Die Zeile aus dem README, abgetippt.

        `haupt` direkt aufzurufen haette den Fehler nie gezeigt: Die
        Tests tippten immer die Umlautform.
        """
        import subprocess

        umgebung = dict(os.environ)
        wurzel = Path(__file__).resolve().parents[1]
        umgebung["PYTHONPATH"] = str(wurzel / "src")
        fertig = subprocess.run(
            [sys.executable, "-m", "voxwerk", "pruefe", str(projekt / "lauf.yaml")],
            capture_output=True,
            text=True,
            env=umgebung,
            cwd=str(wurzel),
            check=False,
        )
        assert fertig.returncode == 0, fertig.stderr
