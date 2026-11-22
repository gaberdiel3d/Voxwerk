# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Löserangaben im Verlaufsprotokoll: Verfahren, CG-Schritte, Rückfälle.

Anlass: Der `MehrgitterLoeser` hielt `rueckfaelle`, `rueckfallgrund` und
`verfahren_zuletzt` nur am Löser selbst (`docs/arbeitsstand.md`,
"Geometrischer Multigrid, Stufe 2", "Angenommen oder offen"). Vor dem vollen
Lauf (Stufe 3 des Plans) müssen sie je Iteration in `verlauf.jsonl` stehen,
sonst ist nicht sichtbar, wie oft der Rückfall auf AMG greift.

Geprüft wird:

* die Mitschrift jeder Lösung (Art, Verfahren, Schritte, Rückfall) für den
  direkten Löser, AMG und das Mehrgitter -- auch, welcher Lösung ein Rückfall
  zuzuschreiben ist;
* die Felder der Protokollzeile, je Iteration und aufsummiert;
* dass Läufe mit AMG oder direktem Löser sinnvolle Werte schreiben;
* dass die Summe "bisher" über den Checkpoint weiterläuft und eine ältere
  Datei ohne diese Angabe ehrlich `null` ergibt, statt bei null anzufangen.
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from tests.test_mehrgitter import _aufgabe, _loeser, _modell
from tests.test_optimize import kragbalken
from voxwerk.fem import mehrgitter as mg
from voxwerk.fem.loeser import (
    GRENZE_DIREKT_NDOF,
    Loesungsbericht,
    Mitschrift,
    waehle_loeser,
)
from voxwerk.optimize import Konstanten, lies_checkpoint, optimiere
from voxwerk.optimize.lauf import baue_entwurfskette, baue_funktionale
from voxwerk.optimize.schleife import loeserfelder, schreibe_checkpoint

KURZ = Konstanten(max_iterationen=3, strafexponent_alle=1, beta_alle=2)

NEUE_FELDER = {
    "verfahren",
    "cg_zustand",
    "cg_adjungiert",
    "rueckfaelle_zustand",
    "rueckfaelle_adjungiert",
    "rueckfallgrund",
    "rueckfaelle_zustand_bisher",
    "rueckfaelle_adjungiert_bisher",
}


def _mg_funktionale(konstanten: Konstanten = KURZ):
    a = _aufgabe()
    kette = baue_entwurfskette(a, beta_start=konstanten.beta(0))
    return a, baue_funktionale(
        a, kette, verfahren="mehrgitter", mit_festigkeit=True, warmstart=True, suche_grob=True
    )


def _zeilen(datei):
    return [json.loads(z) for z in datei.read_text(encoding="utf-8").splitlines()]


class TestMitschrift:
    def test_amg_meldet_verfahren_und_schritte(self):
        operator, k, _, f = _modell((17, 9, 9), hohlraum=0.0)
        roh = waehle_loeser(k, operator.gitter.knotenkoordinaten(), "amg", 1e-8)
        eintraege: list[Loesungsbericht] = []
        loeser = Mitschrift(roh, "zustand", eintraege)
        loeser.solve(f)
        assert eintraege == [Loesungsbericht("zustand", "amg", roh.iterationen, None)]
        assert roh.iterationen > 0

    def test_direkt_hat_keine_schritte(self):
        operator, k, _, f = _modell((5, 3, 3))
        eintraege: list[Loesungsbericht] = []
        Mitschrift(waehle_loeser(k, None, "direkt"), "zustand", eintraege).solve(f)
        assert eintraege == [Loesungsbericht("zustand", "direkt", None, None)]

    def test_mehrgitter_ohne_rueckfall(self):
        operator, k, s, f = _modell((9, 5, 5))
        eintraege: list[Loesungsbericht] = []
        roh = _loeser(operator, k, s, toleranz=1e-8)
        Mitschrift(roh, "zustand", eintraege).solve(f)
        assert eintraege == [Loesungsbericht("zustand", "mehrgitter", roh.iterationen, None)]

    def test_rueckfall_gehoert_zur_ausloesenden_loesung(self, monkeypatch):
        """Der Löser bleibt nach einem Rückfall bei AMG; die Adjungierte
        rechnet dann mit AMG, ist aber kein zweiter Rückfall."""
        operator, k, s, f = _modell((9, 5, 5))
        monkeypatch.setattr(mg, "MEHRGITTER_DECKEL", 1)
        eintraege: list[Loesungsbericht] = []
        zustand = Mitschrift(_loeser(operator, k, s, toleranz=1e-8), "zustand", eintraege)
        zustand.solve(f)
        zustand.als("adjungiert").solve(-f)
        assert [(e.art, e.verfahren, e.rueckfall) for e in eintraege] == [
            ("zustand", "amg", "deckel"),
            ("adjungiert", "amg", None),
        ]
        assert all(isinstance(e.iterationen, int) for e in eintraege)

    def test_rueckfall_erst_bei_der_adjungierten(self):
        """Ein Löser, der erst bei der zweiten Lösung zurückfällt."""

        class Halb:
            rueckfaelle = 0
            rueckfallgrund = None
            verfahren_zuletzt = None
            iterationen = None

            def solve(self, b, start=None):
                if self.verfahren_zuletzt is None:
                    self.verfahren_zuletzt, self.iterationen = "mehrgitter", 7
                else:
                    self.rueckfaelle, self.rueckfallgrund = 1, "indefinit"
                    self.verfahren_zuletzt, self.iterationen = "amg", 12
                return b

        eintraege: list[Loesungsbericht] = []
        m = Mitschrift(Halb(), "zustand", eintraege)
        m.solve(np.ones(3))
        m.als("adjungiert").solve(np.ones(3), start=np.zeros(3))
        assert eintraege == [
            Loesungsbericht("zustand", "mehrgitter", 7, None),
            Loesungsbericht("adjungiert", "amg", 12, "indefinit"),
        ]

    def test_reicht_die_uebrigen_eigenschaften_durch(self):
        operator, k, s, f = _modell((9, 5, 5))
        roh = _loeser(operator, k, s)
        m = Mitschrift(roh, "zustand", [])
        assert m.speicher_bytes() == roh.speicher_bytes()
        assert m.roh is roh

    def test_unbekannte_art_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Art"):
            Mitschrift(object(), "nebenbei", [])


class TestLoeserfelder:
    def test_ohne_loesungen(self):
        assert loeserfelder(()) == {
            "verfahren": None,
            "cg_zustand": (),
            "cg_adjungiert": (),
            "rueckfaelle_zustand": 0,
            "rueckfaelle_adjungiert": 0,
            "rueckfallgrund": None,
        }

    def test_gemischt(self):
        felder = loeserfelder(
            (
                Loesungsbericht("zustand", "mehrgitter", 18, None),
                Loesungsbericht("zustand", "amg", 30, "deckel"),
                Loesungsbericht("adjungiert", "amg", 4, None),
            )
        )
        assert felder == {
            "verfahren": "amg",
            "cg_zustand": (18, 30),
            "cg_adjungiert": (4,),
            "rueckfaelle_zustand": 1,
            "rueckfaelle_adjungiert": 0,
            "rueckfallgrund": "deckel",
        }


class TestAuswerten:
    def test_zustand_und_adjungierte_werden_mitgeschrieben(self):
        a, f = _mg_funktionale()
        x = np.full(a.zonen.n_aktiv, 0.5)
        erste = f.auswerten(x, strafexponent=3.0)
        assert [(e.art, e.verfahren, e.rueckfall) for e in erste.loesungen] == [
            ("zustand", "mehrgitter", None),
            ("adjungiert", "mehrgitter", None),
        ]
        assert all(isinstance(e.iterationen, int) for e in erste.loesungen)
        # Je Auswertung neu, nicht angehaengt.
        zweite = f.auswerten(x + 1e-3, strafexponent=3.0)
        assert len(zweite.loesungen) == 2

    def test_ohne_festigkeit_nur_der_zustand(self):
        _, _, f = kragbalken(6, 4, 2)
        werte = f.auswerten(np.full(f.n_aktiv, 0.4), strafexponent=3.0)
        assert [(e.art, e.verfahren) for e in werte.loesungen] == [("zustand", "direkt")]


class TestVerlauf:
    def test_direkter_loeser_schreibt_sinnvolle_werte(self, tmp_path):
        datei = tmp_path / "verlauf.jsonl"
        _, _, f = kragbalken(8, 4, 2)
        optimiere(f, ziel_volumenanteil=0.4, konstanten=KURZ, protokoll_datei=datei)
        zeilen = _zeilen(datei)
        assert all(NEUE_FELDER <= set(z) for z in zeilen)
        for z in zeilen:
            assert z["verfahren"] == "direkt"
            assert z["cg_zustand"] == [None]
            assert z["cg_adjungiert"] == []
            assert (z["rueckfaelle_zustand"], z["rueckfaelle_adjungiert"]) == (0, 0)
            assert z["rueckfallgrund"] is None
            assert (z["rueckfaelle_zustand_bisher"], z["rueckfaelle_adjungiert_bisher"]) == (0, 0)

    def test_mehrgitter_ohne_rueckfall(self, tmp_path):
        datei = tmp_path / "verlauf.jsonl"
        _, f = _mg_funktionale()
        optimiere(f, ziel_volumenanteil=0.4, konstanten=KURZ, protokoll_datei=datei)
        for z in _zeilen(datei):
            assert z["verfahren"] == "mehrgitter"
            assert len(z["cg_zustand"]) == 1 and len(z["cg_adjungiert"]) == 1
            assert all(isinstance(n, int) for n in z["cg_zustand"] + z["cg_adjungiert"])
            assert z["rueckfaelle_zustand_bisher"] == 0

    def test_standard_ueber_der_grenze_rechnet_mit_mehrgitter(self, tmp_path):
        """Der Produktpfad ohne Löserangabe: oberhalb der Grenze das Mehrgitter."""
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415
        from voxwerk.optimize.lauf import fuehre_lauf_aus  # noqa: PLC0415

        datei = tmp_path / "verlauf.jsonl"
        aufgabe = _kragarm()
        assert aufgabe.gitter.ndof >= GRENZE_DIREKT_NDOF
        fuehre_lauf_aus(aufgabe, konstanten=KURZ, protokoll_datei=datei)
        zeilen = _zeilen(datei)
        assert len(zeilen) == KURZ.max_iterationen
        for z in zeilen:
            assert z["verfahren"] == "mehrgitter"
            assert (z["rueckfaelle_zustand"], z["rueckfaelle_adjungiert"]) == (0, 0)

    def test_amg_ueber_der_grenze_bleibt_erzwingbar(self, tmp_path):
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415
        from voxwerk.optimize.lauf import fuehre_lauf_aus  # noqa: PLC0415

        datei = tmp_path / "verlauf.jsonl"
        fuehre_lauf_aus(
            _kragarm(),
            konstanten=Konstanten(max_iterationen=1),
            verfahren="amg",
            protokoll_datei=datei,
        )
        assert {z["verfahren"] for z in _zeilen(datei)} == {"amg"}

    def test_rueckfaelle_je_iteration_und_aufsummiert(self, tmp_path, monkeypatch):
        monkeypatch.setattr(mg, "MEHRGITTER_DECKEL", 1)
        datei = tmp_path / "verlauf.jsonl"
        _, f = _mg_funktionale()
        ergebnis = optimiere(f, ziel_volumenanteil=0.4, konstanten=KURZ, protokoll_datei=datei)
        zeilen = _zeilen(datei)
        assert [z["rueckfaelle_zustand"] for z in zeilen] == [1, 1, 1]
        assert [z["rueckfaelle_adjungiert"] for z in zeilen] == [0, 0, 0]
        assert [z["rueckfaelle_zustand_bisher"] for z in zeilen] == [1, 2, 3]
        assert [z["rueckfaelle_adjungiert_bisher"] for z in zeilen] == [0, 0, 0]
        assert {z["rueckfallgrund"] for z in zeilen} == {"deckel"}
        assert {z["verfahren"] for z in zeilen} == {"amg"}
        # Die Zeilen im Speicher sind dieselben wie in der Datei.
        assert [json.loads(z.als_json()) for z in ergebnis.protokoll] == zeilen
        assert ergebnis.rueckfaelle_bisher == (3, 0)


class TestFortsetzung:
    def test_die_summe_laeuft_ueber_den_checkpoint_weiter(self, tmp_path, monkeypatch):
        monkeypatch.setattr(mg, "MEHRGITTER_DECKEL", 1)
        stand = tmp_path / "checkpoint.npz"
        datei = tmp_path / "verlauf.jsonl"
        halb = Konstanten(max_iterationen=2, strafexponent_alle=1, beta_alle=2)
        _, f = _mg_funktionale(halb)
        optimiere(
            f,
            ziel_volumenanteil=0.4,
            konstanten=halb,
            checkpoint_datei=stand,
            protokoll_datei=datei,
        )
        cp = lies_checkpoint(stand)
        assert cp.rueckfaelle_bisher == (2, 0)

        ganz = Konstanten(max_iterationen=4, strafexponent_alle=1, beta_alle=2)
        _, f2 = _mg_funktionale(ganz)
        optimiere(
            f2,
            ziel_volumenanteil=0.4,
            konstanten=ganz,
            start=cp.x,
            erste_iteration=cp.iteration,
            bezug=cp.bezug,
            optimiererzustand=cp.zustand,
            rueckfaelle_bisher=cp.rueckfaelle_bisher,
            protokoll_datei=datei,
        )
        assert [z["rueckfaelle_zustand_bisher"] for z in _zeilen(datei)] == [1, 2, 3, 4]

    def test_aeltere_datei_ohne_angabe_ergibt_null_statt_null_rueckfaelle(self, tmp_path):
        """Keine stillen Standardwerte: Unbekannt bleibt unbekannt."""
        stand = tmp_path / "alt.npz"
        _, _, f = kragbalken(8, 4, 2)
        schreibe_checkpoint(stand, np.full(f.n_aktiv, 0.4), 2, bezug=1.0)
        cp = lies_checkpoint(stand)
        assert cp.rueckfaelle_bisher is None

        datei = tmp_path / "verlauf.jsonl"
        ergebnis = optimiere(
            f,
            ziel_volumenanteil=0.4,
            konstanten=Konstanten(max_iterationen=4, strafexponent_alle=1, beta_alle=2),
            start=cp.x,
            erste_iteration=cp.iteration,
            rueckfaelle_bisher=cp.rueckfaelle_bisher,
            protokoll_datei=datei,
        )
        zeilen = _zeilen(datei)
        assert [z["rueckfaelle_zustand_bisher"] for z in zeilen] == [None, None]
        assert [z["rueckfaelle_adjungiert_bisher"] for z in zeilen] == [None, None]
        # Je Iteration ist die Zahl trotzdem bekannt.
        assert [z["rueckfaelle_zustand"] for z in zeilen] == [0, 0]
        assert ergebnis.rueckfaelle_bisher is None

    def test_checkpoint_ohne_lauf_mit_angabe(self, tmp_path):
        stand = tmp_path / "neu.npz"
        schreibe_checkpoint(stand, np.zeros(3), 5, rueckfaelle_bisher=(4, 1))
        assert lies_checkpoint(stand).rueckfaelle_bisher == (4, 1)

    @pytest.mark.parametrize("falsch", [(-1, 0), (1,), (1.5, 0), (1, 2, 3)])
    def test_unbrauchbare_angabe_wird_abgelehnt(self, falsch):
        _, _, f = kragbalken(6, 4, 2)
        with pytest.raises(ValueError, match="Rückfälle"):
            optimiere(
                f,
                ziel_volumenanteil=0.4,
                konstanten=KURZ,
                erste_iteration=1,
                rueckfaelle_bisher=falsch,
            )

    def test_angabe_beim_frischen_lauf_widerspricht(self):
        """Ein Lauf ab Iteration 0 hat keine Vorgeschichte."""
        _, _, f = kragbalken(6, 4, 2)
        with pytest.raises(ValueError, match="Iteration 0"):
            optimiere(f, ziel_volumenanteil=0.4, konstanten=KURZ, rueckfaelle_bisher=(1, 0))
