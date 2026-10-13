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

**Was der Bericht sagen muss:** Ohne M6 gibt es keinen Festigkeitsnachweis.
Ein Ergebnis, das steif ist und die Zielmasse trifft, sieht fertig aus und
ist es nicht. Der Bericht weist den Abschnitt deshalb als offen aus, und der
Befehl sagt es auch auf der Konsole -- das prueft dieser Test.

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

trimesh = pytest.importorskip("trimesh")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from strukturoptimierer.cli import haupt  # noqa: E402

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


def _lege_projekt_an(ordner: Path) -> Path:
    """Legt Geometrie, Konfiguration und Werkstoff an, wie ein Nutzer es tut."""
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(KONFIGURATION, encoding="utf-8")

    quelle = Path(__file__).resolve().parents[1] / "materials" / "pla_basic.yaml"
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
    ordner = _lege_projekt_an(tmp_path_factory.mktemp("rechne"))
    ziel = ordner / "ergebnis"
    code = haupt(
        ["rechne", str(ordner / "lauf.yaml"), "--ausgabe", str(ziel), "--iterationen", "12"]
    )
    return code, ziel


class TestPruefe:
    """`pruefe` beantwortet in Sekunden, ob die Konfiguration traegt."""

    def test_eine_gueltige_konfiguration_wird_angenommen(self, projekt, capsys):
        assert haupt(["pruefe", str(projekt / "lauf.yaml")]) == 0
        ausgabe = capsys.readouterr().out
        # 14 x 8 x 5, nicht 12 x 6 x 3 -- siehe den Kommentar an KONFIGURATION.
        assert "14 x 8 x 5" in ausgabe, ausgabe
        assert "Elemente" in ausgabe

    def test_pruefe_rechnet_nicht(self, projekt, capsys):
        """Sonst waere der Unterbefehl sinnlos -- er soll ja Zeit sparen."""
        haupt(["pruefe", str(projekt / "lauf.yaml")])
        assert not list(projekt.glob("ergebnis*"))
        assert "Nachgiebigkeit" not in capsys.readouterr().out

    def test_eine_kaputte_konfiguration_wird_gemeldet(self, projekt, capsys):
        pfad = projekt / "lauf.yaml"
        pfad.write_text(
            KONFIGURATION.replace("voxelgroesse_mm: 2.0", "voxelgroesse_mm: -1"), encoding="utf-8"
        )
        assert haupt(["pruefe", str(pfad)]) != 0
        assert "voxelgroesse_mm" in capsys.readouterr().err

    def test_eine_fehlende_datei_wird_gemeldet(self, projekt, capsys):
        assert haupt(["pruefe", str(projekt / "gibtsnicht.yaml")]) != 0
        fehler = capsys.readouterr().err
        assert "gibtsnicht.yaml" in fehler


class TestRechne:
    """Der ganze Weg, einmal durch."""

    def test_der_lauf_geht_durch(self, gerechnet):
        code, _ziel = gerechnet
        assert code == 0

    @pytest.mark.parametrize(
        "name",
        ["bericht.html", "ergebnis.stl", "dichtefeld.npz", "verlauf.jsonl", "konfiguration.yaml"],
    )
    def test_jede_ausgabedatei_entsteht(self, gerechnet, name):
        _code, ziel = gerechnet
        assert (ziel / name).is_file(), sorted(p.name for p in ziel.iterdir())

    def test_die_konfiguration_wird_mitkopiert(self, gerechnet):
        """Ohne sie laesst sich ein Ergebnis spaeter nicht mehr zuordnen."""
        _code, ziel = gerechnet
        assert (ziel / "konfiguration.yaml").read_text(encoding="utf-8") == KONFIGURATION

    def test_der_bericht_weist_die_fehlende_festigkeit_aus(self, gerechnet):
        """Der wichtigste Test hier.

        Ein Ergebnis, das steif ist und die Zielmasse trifft, sieht fertig
        aus. Ohne M6 ist es das nicht, und das darf der Bericht nicht
        verschweigen.
        """
        _code, ziel = gerechnet
        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        assert "Festigkeit" in text
        assert "noch nicht gerechnet" in text
        assert "M6" in text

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
        assert "Festigkeit" in ausgabe
        assert "M6" in ausgabe

    def test_das_dichtefeld_laesst_sich_wieder_lesen(self, gerechnet):
        from strukturoptimierer.report.ausgabe import lies_dichtefeld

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
            [sys.executable, "-m", "strukturoptimierer", "pruefe", str(projekt / "lauf.yaml")],
            capture_output=True,
            text=True,
            env=umgebung,
            cwd=str(wurzel),
            check=False,
        )
        assert fertig.returncode == 0, fertig.stderr
        assert "14 x 8 x 5" in fertig.stdout
