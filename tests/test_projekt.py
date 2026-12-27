# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der ganze Lauf, und was passiert, wenn ein Schritt darin scheitert.

`projekt.rechne_projekt` ist der Weg von der Konfigurationsdatei bis zum
Bericht -- derselbe fuer `voxwerk rechne` und fuer den Knopf
"Generieren". Dass er im Guten durchlaeuft, pruefen die Tests der
Kommandozeile. Hier geht es um den anderen Fall.

**Der Anlass.** Beim ersten Lauf aus der Oberflaeche heraus (sechs
Iterationen, Grauanteil 71 Prozent) scheiterte die Festigkeitspruefung: Ein
noch grauer Entwurf zerfaellt binarisiert in freischwebende Inseln, und der
AMG-Loeser meldete richtig ein unbrauchbares Residuum. Die Ausnahme flog bis
nach oben durch -- Dichtefeld, STL und Checkpoint lagen schon im Ordner,
aber der **Bericht wurde nie geschrieben**.

Nach einem langen Lauf ist das die schlechteste aller Antworten: Die Arbeit
ist getan, das Ergebnis liegt da, und der Nutzer bekommt eine Abbruchspur
statt einer Auskunft. Ein gescheiterter **Nachweis** ist kein gescheiterter
**Lauf**.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

trimesh = pytest.importorskip("trimesh")

from voxwerk.config.lesen import mitgelieferte_profile  # noqa: E402
from voxwerk.report.kennzahlen import KENNZAHLEN_JSON, lies_kennzahlen  # noqa: E402
from voxwerk.urteil import (  # noqa: E402
    RUECKGABE_BEANSTANDET,
    RUECKGABE_UNVOLLSTAENDIG,
)

WURZEL = Path(__file__).resolve().parents[1]

# **Ein Quader statt des echten Teils, und das aus gemessenem Grund.** Der
# erste Entwurf dieser Datei nahm `examples/Test 1.step`: fuenf Tests, 251 s.
# Geprueft wird hier aber der **Weg** durch den Ablauf, nicht die Geometrie,
# und der ist derselbe. Vier Minuten, die jeder Suite-Lauf bezahlt haette,
# fuer nichts.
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


@pytest.fixture
def projekt(tmp_path: Path) -> Path:
    """Geometrie, Konfiguration und Werkstoff, wie ein Nutzer sie anlegt."""
    netz = trimesh.creation.box(extents=(24.0, 12.0, 6.0))
    netz.apply_translation([12.0, 6.0, 3.0])
    netz.export(tmp_path / "bauteil.stl")
    datei = tmp_path / "lauf.yaml"
    datei.write_text(KONFIGURATION, encoding="utf-8")
    (tmp_path / "materials").mkdir()
    shutil.copy(
        mitgelieferte_profile() / "pla_basic.yaml", tmp_path / "materials" / "pla_basic.yaml"
    )
    return datei


@pytest.fixture
def projekt_mit_lastplatte(projekt: Path) -> Path:
    with projekt.open("a", encoding="utf-8") as datei:
        datei.write(
            "geschuetzt:\n"
            "  - name: lastplatte\n"
            "    auswahl:\n"
            "      quader: {unten_mm: [21, 0, 0], oben_mm: [24, 12, 6]}\n"
            "  - name: steg_zum_lager\n"
            "    auswahl:\n"
            "      quader: {unten_mm: [0, 4, 2], oben_mm: [24, 8, 4]}\n"
        )
    return projekt


class TestEinGescheiterterNachweisIstKeinGescheiterterLauf:
    @pytest.mark.parametrize("art", [RuntimeError, ValueError, MemoryError])
    def test_der_bericht_entsteht_trotzdem(self, projekt: Path, monkeypatch, art):
        """Das Kernversprechen: Die Arbeit ist nicht verloren, was auch immer die Prüfung wirft."""
        from voxwerk import projekt as modul

        def scheitert(*_args, **_kwargs):
            raise art(
                "Der AMG-Löser hat nach 2000 Iterationen ein Residuum von 1.7e-01 "
                "statt der geforderten 1.0e-07."
            )

        monkeypatch.setattr(modul, "pruefe_festigkeit", scheitert)
        ziel = projekt.parent / "ergebnis"
        code = modul.rechne_projekt(projekt, ziel, iterationen=3, melde=lambda _z: None)

        # Dateien und Bericht sind da -- das ist das Versprechen.
        assert (ziel / "bericht.html").is_file()
        assert (ziel / "ergebnis.stl").is_file()
        # Die Kennzahlen für den Reiter Ergebnis: die Masse ist da, die Auslastung ehrlich leer.
        kennzahlen = lies_kennzahlen(ziel)
        assert (ziel / KENNZAHLEN_JSON).is_file()
        assert 0.0 < kennzahlen.masse_nachher_g < kennzahlen.masse_vorher_g
        # **Aber nicht mehr "alles in Ordnung".** Bis zum 24.10.2026 stand
        # hier `code == 0`, und das hiess beides zugleich: "der Lauf ist
        # nicht weggeworfen" und "es ist nichts zu beanstanden". Seit es
        # einen abgestuften Status gibt, heisst 3: Lauf fertig, aber eine
        # verlangte Pruefung fehlt. Genau das ist hier der Fall.
        assert code == RUECKGABE_UNVOLLSTAENDIG

    def test_der_bericht_nennt_den_grund_und_nicht_einen_falschen(self, projekt: Path, monkeypatch):
        """ "Keine Pruefung uebergeben" waere eine Luege.

        Wer das liest, denkt an einen vergessenen Schritt -- und nicht
        daran, dass sein Entwurf das Gleichungssystem gesprengt hat.
        """
        from voxwerk import projekt as modul

        def scheitert(*_args, **_kwargs):
            raise RuntimeError("freischwebende Materialinseln ohne Anbindung")

        monkeypatch.setattr(modul, "pruefe_festigkeit", scheitert)
        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(projekt, ziel, iterationen=3, melde=lambda _z: None)

        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        assert "gescheitert" in text.lower()
        assert "freischwebende Materialinseln" in text
        assert "keine Festigkeitsprüfung übergeben" not in text

    def test_es_steht_auch_in_den_warnungen(self, projekt: Path, monkeypatch):
        """Wer nur die Warnungen liest, darf es nicht uebersehen."""
        from voxwerk import projekt as modul

        monkeypatch.setattr(
            modul,
            "pruefe_festigkeit",
            lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("Residuum zu groß")),
        )
        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(projekt, ziel, iterationen=3, melde=lambda _z: None)

        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        assert "weder als haltend noch als nicht haltend" in text

    def test_der_nutzer_erfaehrt_es_auch_auf_der_konsole(self, projekt: Path, monkeypatch):
        """Nicht jeder oeffnet den Bericht."""
        from voxwerk import projekt as modul

        monkeypatch.setattr(
            modul,
            "pruefe_festigkeit",
            lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("Residuum zu groß")),
        )
        zeilen: list[str] = []
        modul.rechne_projekt(
            projekt, projekt.parent / "ergebnis", iterationen=3, melde=zeilen.append
        )
        gesamt = "\n".join(zeilen)
        assert "GESCHEITERT" in gesamt
        assert "unbekannt" in gesamt

    def test_ein_anderer_fehler_bleibt_ein_fehler(self, projekt: Path, monkeypatch):
        """Abgefangen wird das Scheitern des **Loesers**, nicht jeder Fehler.

        Ein Programmierfehler in der Pruefung soll weiter auffallen -- sonst
        verschwindet er hinter einer freundlichen Zeile im Bericht.
        """
        from voxwerk import projekt as modul

        monkeypatch.setattr(
            modul,
            "pruefe_festigkeit",
            lambda *_a, **_k: (_ for _ in ()).throw(TypeError("falsches Argument")),
        )
        with pytest.raises(TypeError):
            modul.rechne_projekt(
                projekt, projekt.parent / "ergebnis", iterationen=3, melde=lambda _z: None
            )


class TestVoxelUndNetzMeinenDasselbeBauteil:
    """Dieselbe Binarisierungsschwelle auf beiden Seiten.

    Die Nachbearbeitung sucht die Schwelle, die das Zielvolumen trifft.
    Die Festigkeitspruefung nahm bis zum 24.10.2026 ihren Vorgabewert
    0,5 -- geprueft wurde damit ein anderes Bauteil als das exportierte.
    """

    def test_die_pruefung_bekommt_die_schwelle_der_nachbearbeitung(
        self, projekt: Path, monkeypatch
    ):
        from voxwerk import projekt as modul

        gesehen: dict[str, float] = {}
        echte_pruefung = modul.pruefe_festigkeit
        echtes_netz = modul.fertiges_netz

        def merke_netz(*args, **kwargs):
            fertig = echtes_netz(*args, **kwargs)
            gesehen["nachbearbeitung"] = fertig.schwelle
            return fertig

        def merke_pruefung(aufgabe, dichte, schwelle=0.5, *args, **kwargs):
            gesehen["pruefung"] = schwelle
            return echte_pruefung(aufgabe, dichte, schwelle, *args, **kwargs)

        monkeypatch.setattr(modul, "fertiges_netz", merke_netz)
        monkeypatch.setattr(modul, "pruefe_festigkeit", merke_pruefung)
        modul.rechne_projekt(
            projekt,
            projekt.parent / "ergebnis",
            iterationen=3,
            kein_nachweis=True,
            melde=lambda _z: None,
        )

        assert "nachbearbeitung" in gesehen and "pruefung" in gesehen
        assert gesehen["pruefung"] == pytest.approx(gesehen["nachbearbeitung"])


class TestDerGesamtstatus:
    """Fertig gerechnet ist nicht geprueft.

    Bis zum 24.10.2026 gab `rechne_projekt` immer 0 zurueck und die
    Oberflaeche meldete pauschal "Fertig" -- auch bei gescheitertem
    Boolean, ausgefallener Festigkeitspruefung oder einem Lager, das
    das fertige Netz nicht erreicht.
    """

    def test_die_datei_entsteht_und_passt_zum_rueckgabewert(self, projekt: Path):
        import json

        from voxwerk import projekt as modul

        ziel = projekt.parent / "ergebnis"
        code = modul.rechne_projekt(projekt, ziel, iterationen=3, melde=lambda _z: None)

        inhalt = json.loads((ziel / "status.json").read_text(encoding="utf-8"))
        assert inhalt["lauf"] == "abgeschlossen"
        assert inhalt["rueckgabewert"] == code
        # Jeder Schritt, den der Ablauf kennt, steht drin.
        assert set(inhalt["schritte"]) == {
            "nachbearbeitung",
            "netzpruefung",
            "erreichbarkeit",
            "bruecken",
            "mindestdicke",
            "festigkeit",
            "netznachweis",
        }

    def test_ein_abgewaehlter_nachweis_ist_kein_mangel(self, projekt: Path):
        import json

        from voxwerk import projekt as modul

        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
        )
        inhalt = json.loads((ziel / "status.json").read_text(encoding="utf-8"))
        assert inhalt["schritte"]["netznachweis"]["zustand"] == "nicht_angefordert"

    def test_ein_unerreichbares_lager_beanstandet_den_lauf(
        self, projekt_mit_lastplatte: Path, monkeypatch
    ):
        """Der Befund, der den ganzen Nachweis ausgeloest hat -- jetzt
        schlaegt er bis in den Rueckgabewert durch.

        Das Lager wird hier vorgetaeuscht statt verstellt: Eine
        Konfiguration mit einem Lager neben dem Bauteil scheitert schon
        beim Aufbau, lange vor dieser Pruefung.
        """
        import json

        from voxwerk import projekt as modul
        from voxwerk.validation.am_netz import Erreichbarkeit

        def daneben(*_args, **_kwargs):
            return (Erreichbarkeit(art="Lager", name="links", abstand_mm=2.18, grenze_mm=1.0),)

        monkeypatch.setattr(modul, "pruefe_erreichbarkeit", daneben)
        projekt = projekt_mit_lastplatte
        ziel = projekt.parent / "ergebnis"
        code = modul.rechne_projekt(
            projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
        )

        assert code == RUECKGABE_BEANSTANDET
        inhalt = json.loads((ziel / "status.json").read_text(encoding="utf-8"))
        assert inhalt["schritte"]["erreichbarkeit"]["zustand"] == "beanstandet"
        assert "2.180 mm" in inhalt["schritte"]["erreichbarkeit"]["grund"]
        # Und der Bericht entsteht trotzdem.
        assert (ziel / "bericht.html").is_file()

    def test_die_konstanten_des_nachweises_stehen_im_bericht(self, projekt: Path, monkeypatch):
        """CONTRIBUTING.md: "Interne Programmkonstanten stehen im Konzept und im Bericht".

        Bis zum 01.11.2026 listete der Abschnitt nur die Konstanten des
        Optimierers; die des Nachweises (Band, Mindestkante, Ordnung,
        Warnschwelle) fehlten, obwohl sie das Ergebnis verändern.
        """
        from voxwerk import projekt as modul
        from voxwerk.validation.am_netz import interne_konstanten

        gesehen: dict[str, object] = {}
        echter_bericht = modul.baue_bericht

        def merke(*args, **kwargs):
            gesehen.update(kwargs["konstanten"])
            return echter_bericht(*args, **kwargs)

        monkeypatch.setattr(modul, "baue_bericht", merke)
        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt, ziel, iterationen=3, kein_nachweis=True, melde=lambda _z: None
        )

        # Voxelkante der Konfiguration: 2 mm.
        for name, zeile in interne_konstanten(2.0).items():
            assert gesehen.get(name) == zeile, name
        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        assert "RAND_TOLERANZ_MM" in text

    def test_der_bericht_traegt_das_urteil_ganz_oben(self, projekt: Path):
        from voxwerk import projekt as modul

        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(projekt, ziel, iterationen=3, melde=lambda _z: None)
        text = (ziel / "bericht.html").read_text(encoding="utf-8")
        assert "Urteil" in text
        assert text.index("Urteil") < text.index("Modellannahmen")


class TestFestigkeitsbedingungInDerSchleife:
    """Die Bedingung läuft nicht mehr in der Schleife mit (Entscheidung nach Messung 19.11.2026).

    Gemessen am Kragarm (3 mm, 1.500 N, ohne gegen mit Bedingung, Auslastung am binarisierten
    Ergebnis): 75 % 0,630 gegen 0,637, 80 % 0,808 gegen 0,790, 82 % 0,910 gegen 0,897, 85 % 1,094
    gegen 1,035 (dort Volumenziel verfehlt); Laufzeit +50 bis 60 %. Ein Lauf, nicht zwei.
    """

    def lauf(self, projekt: Path):
        from voxwerk import projekt as modul

        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt,
            ziel,
            iterationen=3,
            kein_nachweis=True,
            kein_original=True,
            melde=lambda _z: None,
        )
        return ziel

    def test_standard_ist_ein_lauf_ohne_bedingung(self, projekt: Path, monkeypatch):
        from voxwerk import projekt as modul

        def nie(*_a, **_k):
            raise AssertionError("der Lauf mit Bedingung darf nicht gerufen werden")

        monkeypatch.setattr(modul, "fuehre_festigkeitslauf_aus", nie)
        assert (self.lauf(projekt) / "bericht.html").is_file()

    def test_der_schalter_stellt_den_alten_weg_wieder_her(self, projekt: Path, monkeypatch):
        from voxwerk import projekt as modul
        from voxwerk.optimize.ablauf import fuehre_festigkeitslauf_aus

        gerufen = []

        def zaehle(laeufer, *a, **k):
            gerufen.append(1)
            return fuehre_festigkeitslauf_aus(laeufer, *a, **k)

        monkeypatch.setattr(modul, "FESTIGKEIT_IN_SCHLEIFE", True)
        monkeypatch.setattr(modul, "fuehre_festigkeitslauf_aus", zaehle)
        self.lauf(projekt)
        assert gerufen

    def test_die_meldung_verworfen_erscheint_nicht_ohne_verworfenen_lauf(self, projekt: Path):
        from voxwerk import projekt as modul

        meldungen: list[str] = []
        modul.rechne_projekt(
            projekt,
            projekt.parent / "ergebnis",
            iterationen=3,
            kein_nachweis=True,
            kein_original=True,
            melde=meldungen.append,
        )
        assert not any("Lauf verworfen" in m for m in meldungen)

    def test_haelt_die_festigkeit_nicht_steht_die_empfehlung_im_status(
        self, projekt_mit_lastplatte: Path
    ):
        """Nutzerentscheidung 18.12.2026: keine automatischen Durchläufe mehr, sondern eine
        Empfehlung im `status.json` (für die Rückfrage im Fenster) und im Protokoll."""
        from voxwerk import projekt as modul
        from voxwerk.optimize.nachrechnung import lies_empfehlung

        projekt = projekt_mit_lastplatte
        projekt.write_text(
            projekt.read_text(encoding="utf-8").replace("-50]", "-50000]"), encoding="utf-8"
        )
        meldungen: list[str] = []
        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt,
            ziel,
            iterationen=3,
            kein_nachweis=True,
            kein_original=True,
            melde=meldungen.append,
        )
        empfehlung = lies_empfehlung(ziel)
        assert empfehlung is not None and empfehlung.auslastung > 1.0
        assert any("Die Festigkeit hält nicht" in m for m in meldungen)
        assert not any("Durchlauf" in m for m in meldungen)
