# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""„So leicht wie möglich“: der Ablauf über mehrere Läufe (Nutzer, 30.12.2026).

Die Wahl der Runden prüft `test_leichtsuche.py`. Hier: der Befund aus `status.json`, die Reihenfolge
der Läufe mit einem Ersatz für `rechne_projekt`, das Beenden, die Kommandozeile und ein echter
kleiner Lauf.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from test_analyse_ablauf import datei as _datei
from test_analyse_ablauf import trimesh  # noqa: F401  (überspringt ohne trimesh)

from voxwerk import leichtsuche, projekt
from voxwerk.config.bibliothek import optimierung_als_daten, optimierung_aus_daten
from voxwerk.config.lesen import lies_konfiguration
from voxwerk.optimize.nachrechnung import STATUS_JSON, voll_text

GRENZE = 0.5
datei = _datei


@pytest.fixture
def mit_grenze(datei: Path) -> Path:
    text = datei.read_text(encoding="utf-8").replace(
        "  gewichtsreduktion: {prozent: 50}",
        f"  gewichtsreduktion: {{prozent: 50}}\n  verformung_mm: {GRENZE}",
    )
    datei.write_text(text, encoding="utf-8")
    return datei


def _status(ordner: Path, *, verformung=0.3, auslastung=0.4, koerper=1, schritte=None) -> None:
    ordner.mkdir(parents=True, exist_ok=True)
    daten = {
        "schritte": schritte or {},
        "messwerte": {
            "koerper": koerper,
            "auslastung_voxel": 0.2,
            "auslastung_netz": auslastung,
            "verformung_mm": verformung,
            "verformung_grenze_mm": GRENZE,
            "grenzausnutzung": verformung / GRENZE,
        },
    }
    (ordner / STATUS_JSON).write_text(json.dumps(daten), encoding="utf-8")


class Ersatz:
    """Steht für `rechne_projekt`: schreibt nur den Status und merkt sich die Aufrufe."""

    def __init__(self, grenze_prozent: float, je_lauf=None) -> None:
        self.grenze = grenze_prozent
        self.je_lauf = je_lauf
        self.aufrufe: list[dict] = []

    def __call__(self, pfad, ordner, **angaben) -> int:
        ziel = lies_konfiguration(pfad).ziel
        self.aufrufe.append({"ziel": ziel, "ordner": Path(ordner), **angaben})
        if self.je_lauf is not None:
            self.je_lauf(len(self.aufrufe), angaben)
        v = (1.0 - self.grenze / 100.0) / (1.0 - ziel.wert / 100.0)
        _status(Path(ordner), verformung=GRENZE * v**1.5)
        return 0


@pytest.fixture
def suche(mit_grenze: Path, tmp_path: Path, monkeypatch):
    """Die Suche mit Ersatzläufen; der Startwert steht fest."""

    def fahre(
        ersatz: Ersatz, start: int = 80, hindernis: str = "", voll_netz: float = 0.2, **angaben
    ):
        monkeypatch.setattr(projekt, "rechne_projekt", ersatz)
        monkeypatch.setattr(
            projekt,
            "pruefe_volles_teil",
            lambda *_a, **_k: projekt.Vollbefund(voll_text(voll_netz), voll_netz),
        )
        monkeypatch.setattr(
            leichtsuche,
            "_erste_reduktion",
            lambda *_: (start, {"festigkeit": 0.1, "verformung": 0.05}, hindernis),
        )
        angaben.setdefault("melde", lambda _s: None)
        return leichtsuche.suche_leichtestes(
            mit_grenze, lambda n: tmp_path / f"runde_{n}", **angaben
        )

    return fahre


# --- Befund ------------------------------------------------------------------------------------


def test_der_befund_nimmt_die_hoehere_auslastung(tmp_path):
    _status(tmp_path, auslastung=1.2)
    b = leichtsuche.lies_befund(tmp_path, 60)
    assert b.kennzahlen["festigkeit"] == 1.2
    assert b.kennzahlen["verformung"] == pytest.approx(0.6)
    assert not b.haelt


def test_lose_teile_und_ein_verlorenes_lager_sind_maengel(tmp_path):
    fehlt = {"zustand": "beanstandet", "grund": "Das fertige Teil erreicht nicht: Lager 'a'"}
    _status(tmp_path, koerper=3, schritte={"erreichbarkeit": fehlt})
    b = leichtsuche.lies_befund(tmp_path, 60)
    assert len(b.maengel) == 2 and not b.haelt


def test_ohne_pruefung_haelt_nichts(tmp_path):
    aus = {"zustand": "nicht_ausfuehrbar", "grund": "Das Netz ließ sich nicht erzeugen."}
    _status(tmp_path, schritte={"netznachweis": aus})
    assert not leichtsuche.lies_befund(tmp_path, 60).haelt


@pytest.mark.parametrize(("im_lauf", "zu_duenn"), [(0.4, False), (0.0393, True)])
def test_die_strengere_grenze_und_zu_duenne_streben(tmp_path, im_lauf, zu_duenn):
    """Motorhalter bei 70 %: 2,31 mm am Netz gegen 0,19 mm im Lauf heißt zu dünne Streben."""
    from voxwerk.optimize.nachrechnung import Verformungsempfehlung

    _status(tmp_path, verformung=2.3)
    daten = json.loads((tmp_path / STATUS_JSON).read_text(encoding="utf-8"))
    empfehlung = Verformungsempfehlung(2.3, GRENZE, im_lauf, 70.0, 70)
    daten["verformungsempfehlung"] = empfehlung.als_json()
    (tmp_path / STATUS_JSON).write_text(json.dumps(daten), encoding="utf-8")
    befund = leichtsuche.lies_befund(tmp_path, 70)
    assert befund.strenge == im_lauf / GRENZE and befund.zu_duenn == zu_duenn


def test_mindestdicke_steuert_die_suche_nicht(tmp_path):
    _status(tmp_path, schritte={"mindestdicke": {"zustand": "beanstandet", "grund": "5 Stellen"}})
    assert leichtsuche.lies_befund(tmp_path, 60).haelt


def test_ein_status_ohne_messwerte_wird_abgelehnt(tmp_path):
    (tmp_path / STATUS_JSON).write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="keine Messwerte"):
        leichtsuche.lies_befund(tmp_path, 60)


# --- Ablauf ------------------------------------------------------------------------------------


def test_von_leicht_nach_schwer(suche, mit_grenze, tmp_path):
    ersatz = Ersatz(grenze_prozent=55)
    ergebnis = suche(ersatz)
    assert ergebnis.bestes is not None and 45 <= ergebnis.bestes.reduktion <= 55
    assert ergebnis.rueckgabewert == 0
    assert ersatz.aufrufe[0]["warmstart_aus"] is None
    assert ersatz.aufrufe[1]["warmstart_aus"] == tmp_path / "runde_1"
    assert all(a["ziel"].verformung_mm == GRENZE for a in ersatz.aufrufe)
    assert f"{ergebnis.bestes.reduktion} % Gewichtsreduktion" in ergebnis.text
    # Die Datei des Nutzers bleibt, die der Runden ist weg.
    assert lies_konfiguration(mit_grenze).ziel.wert == 50
    assert not (mit_grenze.parent / leichtsuche.RUNDENDATEI).exists()


def test_nichts_haelt(suche):
    ergebnis = suche(Ersatz(grenze_prozent=1))
    assert ergebnis.bestes is None and ergebnis.rueckgabewert == 2
    assert "Kein Ergebnis hält" in ergebnis.text


def test_ein_hindernis_beendet_die_suche_vor_der_ersten_runde(suche):
    ersatz = Ersatz(50)
    ergebnis = suche(ersatz, hindernis="Grund")
    assert ersatz.aufrufe == [] and ergebnis.text.startswith("Grund\n")
    assert ergebnis.rueckgabewert == 2 and ergebnis.voll_reicht_nicht


@pytest.mark.parametrize(
    ("voll_netz", "satz"),
    [
        (1.018, "hält auch ohne Gewichtsreduktion nicht"),
        (0.944, "ist schon ohne Gewichtsreduktion an der Grenze"),
    ],
)
def test_haelt_schon_das_volle_teil_nicht_sagt_es_das_sofort(suche, voll_netz, satz):
    """Halter1 (Nutzer, 30.12.2026): voll 0,94 und 1,02 am Netz, 0,81 am Voxelmodell; die Suche
    lief 23 Minuten umsonst."""
    ersatz = Ersatz(50)
    ergebnis = suche(ersatz, voll_netz=voll_netz)
    assert ersatz.aufrufe == [] and ergebnis.bestes is None and ergebnis.voll_reicht_nicht
    assert satz in ergebnis.text and ergebnis.rueckgabewert == 2


def test_mit_reserve_laeuft_die_suche(suche):
    ersatz = Ersatz(55)
    ergebnis = suche(ersatz, voll_netz=0.8)
    assert ersatz.aufrufe and not ergebnis.voll_reicht_nicht
    assert all(a["voll_pruefen"] is False for a in ersatz.aufrufe)


def test_das_voxelmodell_reicht_auch_schon_fuer_die_aussage():
    assert "101 %" in voll_text(1.004)
    assert "hält auch ohne Gewichtsreduktion nicht" in voll_text(1.004)
    assert voll_text(0.9) == ""


def test_beenden_behaelt_das_beste(suche):
    beendet = [False]

    def je_lauf(nummer, angaben):
        if nummer == 2:
            beendet[0] = True
            angaben["je_iteration"](None)

    ersatz = Ersatz(grenze_prozent=70, je_lauf=je_lauf)
    ergebnis = suche(ersatz, start=60, beendet=lambda: beendet[0])
    assert len(ersatz.aufrufe) == 2
    assert ergebnis.bestes is not None and ergebnis.bestes.reduktion == 60
    assert leichtsuche.GRUND_TEXT["beendet"] in ergebnis.text


def test_beenden_waehrend_der_schnellanalyse(mit_grenze, tmp_path, monkeypatch):
    ersatz = Ersatz(50)
    monkeypatch.setattr(projekt, "rechne_projekt", ersatz)
    ergebnis = leichtsuche.suche_leichtestes(
        mit_grenze, lambda n: tmp_path / f"runde_{n}", melde=lambda _s: None, beendet=lambda: True
    )
    assert ersatz.aufrufe == [] and ergebnis.bestes is None


def test_ein_zerfallener_entwurf_beendet_die_suche_nicht(suche):
    def je_lauf(nummer, _angaben):
        if nummer == 1:
            raise RuntimeError("Lastknoten ohne Material")

    ersatz = Ersatz(grenze_prozent=70, je_lauf=je_lauf)
    ergebnis = suche(ersatz, start=85)
    assert ersatz.aufrufe[1]["warmstart_aus"] is None
    assert ergebnis.bestes is not None


def test_ein_fehler_spaeter_kostet_das_ergebnis_nicht(suche):
    def je_lauf(nummer, _angaben):
        if nummer == 2:
            raise ValueError("Speicher: zu wenig frei")

    ergebnis = suche(Ersatz(70, je_lauf), start=60)
    assert ergebnis.bestes is not None and "zu wenig frei" in ergebnis.text
    with pytest.raises(ValueError, match="zu wenig frei"):
        suche(Ersatz(70, lambda *_: je_lauf(2, None)), start=60)


def test_grenze_und_nachweis_sind_pflicht(datei, mit_grenze):
    konfiguration = lies_konfiguration(mit_grenze)
    leichtsuche.pruefe_suche(konfiguration, kein_nachweis=False)
    with pytest.raises(ValueError, match="Nachweis"):
        leichtsuche.pruefe_suche(konfiguration, kein_nachweis=True)
    ohne = replace(konfiguration, ziel=replace(konfiguration.ziel, verformung_mm=None))
    with pytest.raises(ValueError, match="Verformungsgrenze"):
        leichtsuche.pruefe_suche(ohne, kein_nachweis=False)


# --- Startwert, Einstellung, Kommandozeile -----------------------------------------------------


def test_der_startwert_kommt_aus_der_schnellanalyse(mit_grenze):
    zeilen: list[str] = []
    reduktion, voll, hindernis = leichtsuche._erste_reduktion(
        lies_konfiguration(mit_grenze), None, zeilen.append
    )
    assert hindernis == "" and 5 <= reduktion <= 95
    assert 0.0 < voll["verformung"] < 1.0 and 0.0 < voll["festigkeit"] < 1.0


def test_die_einstellung_uebersteht_die_datei():
    daten = {
        "voxelgroesse_mm": 1.0,
        "ziel": {"prozent": 50},
        "nachrechnung": True,
        "nachweis": True,
    }
    o = optimierung_aus_daten(daten, "Test")
    assert not o.so_leicht_wie_moeglich
    assert "so_leicht_wie_moeglich" not in optimierung_als_daten(o)
    an = optimierung_als_daten(replace(o, so_leicht_wie_moeglich=True))
    assert optimierung_aus_daten(an, "Test").so_leicht_wie_moeglich


def test_die_kommandozeile_faehrt_echte_runden(mit_grenze, tmp_path, capsys):
    from voxwerk.cli import haupt

    ziel = tmp_path / "aus"
    code = haupt(
        ["rechne", str(mit_grenze), "--ausgabe", str(ziel), "--iterationen", "12", "--still"]
        + ["--so-leicht-wie-moeglich"]
    )
    aus = capsys.readouterr().out
    assert code in (0, 2, 3), aus[-2000:]
    runden = sorted(p.name for p in ziel.iterdir())
    assert 1 <= len(runden) <= 4 and runden[0] == "runde_1"
    befund = leichtsuche.lies_befund(ziel / "runde_1", 1)
    assert set(befund.kennzahlen) >= {"festigkeit", "verformung"}
    assert "Gewichtsreduktion: hält" in aus and "Ausgenutzt: Festigkeit" in aus


def test_weiter_ab_passt_nicht_zur_suche(mit_grenze, tmp_path, capsys):
    from voxwerk.cli import haupt

    code = haupt(
        ["rechne", str(mit_grenze), "--so-leicht-wie-moeglich", "--weiter-ab", str(tmp_path)]
    )
    assert code == 1 and "--weiter-ab" in capsys.readouterr().err


OFFEN = {"netznachweis": {"zustand": "nicht_ausfuehrbar", "grund": "Netz offen."}}


def test_laesst_sich_nicht_pruefen_hoert_die_suche_auf(suche):
    """Component7 (30.12.2026): Das Netz war undicht, die Suche gab deshalb Material dazu
    (70, 52, 40, 17 %), obwohl die Festigkeit nur zu 24 % ausgenutzt war."""
    aufrufe = []

    def ungeprueft(pfad, ordner, **_angaben) -> int:
        aufrufe.append(pfad)
        _status(Path(ordner), schritte=OFFEN)
        return 3

    ergebnis = suche(ungeprueft)
    assert len(aufrufe) == 1 and ergebnis.bestes is None
    assert "ließ sich nicht prüfen" in ergebnis.text and "nicht geprüft." in ergebnis.text
    assert "hält nicht" not in ergebnis.text and "Netz offen." in ergebnis.text


@pytest.mark.parametrize("zusatz", ({"auslastung": 2.2}, {"koerper": 2}))
def test_haelt_es_schon_ohne_nachweis_nicht_geht_die_suche_weiter(tmp_path, zusatz):
    _status(tmp_path, schritte=OFFEN, **zusatz)
    assert not leichtsuche.lies_befund(tmp_path, 60).ungeprueft
