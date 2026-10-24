"""Der ganze Lauf, und was passiert, wenn ein Schritt darin scheitert.

`projekt.rechne_projekt` ist der Weg von der Konfigurationsdatei bis zum
Bericht -- derselbe fuer `strukturoptimierer rechne` und fuer den Knopf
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
    shutil.copy(WURZEL / "materials" / "pla_basic.yaml", tmp_path / "materials" / "pla_basic.yaml")
    return datei


class TestEinGescheiterterNachweisIstKeinGescheiterterLauf:
    def test_der_bericht_entsteht_trotzdem(self, projekt: Path, monkeypatch):
        """Das Kernversprechen: Die Arbeit ist nicht verloren."""
        from strukturoptimierer import projekt as modul

        def scheitert(*_args, **_kwargs):
            raise RuntimeError(
                "Der AMG-Löser hat nach 2000 Iterationen ein Residuum von 1.7e-01 "
                "statt der geforderten 1.0e-07."
            )

        monkeypatch.setattr(modul, "pruefe_festigkeit", scheitert)
        ziel = projekt.parent / "ergebnis"
        code = modul.rechne_projekt(projekt, ziel, iterationen=3, melde=lambda _z: None)

        assert code == 0
        assert (ziel / "bericht.html").is_file()
        assert (ziel / "ergebnis.stl").is_file()

    def test_der_bericht_nennt_den_grund_und_nicht_einen_falschen(self, projekt: Path, monkeypatch):
        """ "Keine Pruefung uebergeben" waere eine Luege.

        Wer das liest, denkt an einen vergessenen Schritt -- und nicht
        daran, dass sein Entwurf das Gleichungssystem gesprengt hat.
        """
        from strukturoptimierer import projekt as modul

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
        from strukturoptimierer import projekt as modul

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
        from strukturoptimierer import projekt as modul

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
        from strukturoptimierer import projekt as modul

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
        from strukturoptimierer import projekt as modul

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
