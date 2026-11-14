"""Die Pruefansicht vor dem Start.

Konzept, "Oberflaeche": "**Pruefansicht** vor dem Start (nur lesen) mit den
abgeleiteten Groessen, internen Konstanten und Warnungen; sie wird mit dem
Ergebnis gespeichert."

Drei Forderungen, drei Testklassen. Dazu eine vierte Eigenschaft, die das
Konzept an anderer Stelle verlangt und die hier mitgeprueft wird: "Interne
Programmkonstanten sind im Konzept dokumentiert und **stehen im Bericht**."

**Die Pruefansicht ist ein Bericht.** Sie benutzt dieselben Bausteine
(`Abschnitt`, `Zeile`) und denselben HTML-Erzeuger wie der Ergebnisbericht.
Das ist kein Sparen an der falschen Stelle, sondern folgt aus dem Konzept:
Sie "wird mit dem Ergebnis gespeichert", liegt also neben dem Bericht und
soll aussehen wie er.
"""

from __future__ import annotations

from dataclasses import fields

import numpy as np
import pytest

from strukturoptimierer.config.material import Festigkeiten
from strukturoptimierer.core import (
    Aufgabe,
    DruckerVorgaben,
    Gitter,
    Lastfall,
    Zielvorgabe,
    Zonen,
)
from strukturoptimierer.material import OrthotropeKennwerte, Werkstoffprofil
from strukturoptimierer.optimize import Konstanten
from strukturoptimierer.report.bericht import Bericht, als_html
from strukturoptimierer.ui.pruefansicht import pruefansicht

PLA = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=2400.0, nu12=0.36, nu13=0.33, G13_MPa=950.0)
FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=60.0, Zt_MPa=30.0, Zc_MPa=55.0, S_MPa=25.0)


def aufgabe(nelx: int = 8, nely: int = 4, nelz: int = 3, *, mit_zonen: bool = True) -> Aufgabe:
    gitter = Gitter(nelx, nely, nelz, h_mm=1.0)
    nel = gitter.nel
    knoten = gitter.knotenkoordinaten()
    mitten = gitter.elementmittelpunkte()
    fest = mitten[:, 0] > nelx - 1.5 if mit_zonen else np.zeros(nel, dtype=bool)
    leer = np.zeros(nel, dtype=bool)
    kraft = np.zeros(gitter.ndof)
    angriff = np.flatnonzero((knoten[:, 0] > nelx - 1e-9) & (knoten[:, 1] < 1e-9))
    kraft[angriff * 3 + 1] = -100.0 / angriff.size
    return Aufgabe(
        gitter=gitter,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA, festigkeit=FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(aktiv=~(fest | leer), fest=fest, leer=leer),
        gesperrte_dofs=gitter.freiheitsgrade(np.flatnonzero(knoten[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=3.0,
        ),
        ziel=Zielvorgabe(gewichtsreduktion_prozent=60.0),
    )


def alle_zeilen(bericht: Bericht) -> dict[str, str]:
    return {z.name: z.wert for a in bericht.abschnitte for z in a.zeilen}


class TestAbgeleiteteGroessen:
    """Was aus den Eingaben folgt, ohne dass gerechnet wurde."""

    def test_die_groesse_des_gleichungssystems_steht_da(self):
        werte = alle_zeilen(pruefansicht(aufgabe()))
        assert any("Element" in name for name in werte)
        assert any("Freiheitsgrade" in name for name in werte)
        assert any("Matrix" in name for name in werte)

    def test_die_massen_stehen_da_und_das_bauteil_ist_schwerer(self):
        """Die Reduktion bezieht sich auf den Entwurfsraum, gedruckt wird mehr.

        Das ist die Stelle, an der sich ein Nutzer verrechnet, und deshalb
        muss die Pruefansicht beide Zahlen zeigen.
        """
        bericht = pruefansicht(aufgabe(mit_zonen=True))
        werte = alle_zeilen(bericht)
        namen = [n for n in werte if "masse" in n.lower()]
        assert len(namen) >= 3, namen
        text = als_html(bericht)
        assert "Entwurfsraum" in text
        assert "Bauteil" in text

    def test_der_filterradius_und_die_voxelgrenze_stehen_da(self):
        werte = alle_zeilen(pruefansicht(aufgabe()))
        assert any("Filterradius" in n for n in werte)
        assert any("Voxelgröße" in n for n in werte)

    def test_nichts_wird_gerechnet(self):
        """Die Ansicht soll sofort da sein, auch bei einem grossen Bauteil.

        Geprueft an der Groesse: Eine Aufgabe mit 60.000 Elementen darf die
        Ansicht nicht langsamer machen, weil nichts ueber die Elemente
        laeuft, was nicht ohnehin schon da ist.
        """
        import time

        gross = aufgabe(60, 40, 25, mit_zonen=False)
        begonnen = time.perf_counter()
        pruefansicht(gross)
        assert time.perf_counter() - begonnen < 1.0


class TestInterneKonstanten:
    """Konzept: "Interne Programmkonstanten ... stehen im Bericht"."""

    def test_jede_konstante_der_schleife_steht_da(self):
        """Nicht eine Auswahl, sondern **alle** -- und zwar aufgezaehlt aus
        der Klasse selbst. Eine neu dazukommende Konstante erscheint damit
        von allein; eine Liste von Hand waere beim naechsten Mal unvollstaendig.
        """
        werte = alle_zeilen(pruefansicht(aufgabe()))
        for feld in fields(Konstanten):
            assert feld.name in werte, f"{feld.name} fehlt in der Prüfansicht"

    def test_die_werte_stimmen_mit_den_uebergebenen_konstanten(self):
        werte = alle_zeilen(pruefansicht(aufgabe(), konstanten=Konstanten(max_iterationen=42)))
        assert werte["max_iterationen"] == "42"

    def test_die_festigkeitskonstanten_stehen_da(self):
        werte = alle_zeilen(pruefansicht(aufgabe()))
        for name in ("P_NORM", "DAEMPFUNG", "SPANNUNGSEXPONENT", "NACHBARLAGEN", "GRENZE"):
            assert name in werte, f"{name} fehlt"

    def test_jede_konstante_hat_eine_anmerkung(self):
        """Eine Zahl ohne Erklaerung nuetzt dem Leser nichts.

        Er soll erkennen koennen, was sie bewirkt -- sonst ist die Liste
        eine Beruhigung und keine Auskunft.
        """
        bericht = pruefansicht(aufgabe())
        konstanten = next(a for a in bericht.abschnitte if "Konstanten" in a.titel)
        ohne = [z.name for z in konstanten.zeilen if not z.anmerkung.strip()]
        assert not ohne, f"ohne Anmerkung: {ohne}"


class TestDieDichteStehtInDerEinheitDesDatenblatts:
    """Sie stand als g/cm^3 da und war g/mm^3.

    `1 t/mm^3 = 1e6 g/mm^3 = 1e9 g/cm^3`. Gerechnet wurde mit 1e6, an der
    Zahl stand "g/cm^3" -- PLA erschien mit 0,00124 statt 1,24. Keine
    Rechnung war betroffen (intern wird in t/mm^3 gerechnet), aber wer die
    Pruefansicht gegen ein Datenblatt haelt, haette dreimal nachgesehen.
    Aufgefallen beim Bau der Eingabemaske, in der dieselbe Umrechnung in
    beide Richtungen stimmen muss.
    """

    def test_pla_steht_mit_etwa_1_24_da(self):
        bericht = pruefansicht(aufgabe())
        zeile = next(
            z
            for a in bericht.abschnitte
            if a.titel == "Werkstoff"
            for z in a.zeilen
            if z.name == "Dichte"
        )
        assert "g/cm^3" in zeile.wert
        zahl = float(zeile.wert.split()[0])
        assert 0.5 < zahl < 5.0, (
            f"{zahl} g/cm^3 kann kein Kunststoff sein -- Wasser hat 1,0, "
            "PLA 1,24. Die Umrechnung t/mm^3 -> g/cm^3 ist 1e9."
        )


class TestWarnungen:
    def test_uebergebene_warnungen_erscheinen(self):
        bericht = pruefansicht(aufgabe(), warnungen=("Etwas stimmt nicht.",))
        assert "Etwas stimmt nicht." in bericht.warnungen

    def test_jede_warnung_steht_nur_einmal_da(self):
        """Das Fenster übergibt `aufbau.warnungen` -- und das **ist**
        `aufgabe.warnungen`. Jede Warnung stand dadurch zweimal in der
        Prüfansicht, und wer sie liest, hält zwei gleichlautende Zeilen
        für zwei Befunde.
        """
        a = aufgabe()
        mit_warnung = Aufgabe(
            gitter=a.gitter,
            material=a.material,
            zonen=a.zonen,
            gesperrte_dofs=a.gesperrte_dofs,
            lastfaelle=a.lastfaelle,
            drucker=a.drucker,
            ziel=a.ziel,
            warnungen=("Dieselbe Warnung.",),
        )
        bericht = pruefansicht(mit_warnung, warnungen=mit_warnung.warnungen)
        assert bericht.warnungen.count("Dieselbe Warnung.") == 1

    def test_eine_zu_grobe_voxelgroesse_warnt_von_selbst(self):
        """Dieselbe Pruefung wie in der Konfiguration, derselbe Satz.

        Die Aufgabe hat h = 1,0 bei d_min = 3,0 -- genau auf der Grenze.
        Mit d_min = 1,5 liegt sie darueber.
        """
        eng = aufgabe()
        eng = Aufgabe(
            gitter=eng.gitter,
            material=eng.material,
            zonen=eng.zonen,
            gesperrte_dofs=eng.gesperrte_dofs,
            lastfaelle=eng.lastfaelle,
            drucker=DruckerVorgaben(
                schichthoehe_mm=0.2,
                ueberhangwinkel_grad=45.0,
                bruecken_laenge_mm=0.0,
                min_durchmesser_xy_mm=1.5,
            ),
            ziel=eng.ziel,
        )
        bericht = pruefansicht(eng)
        assert any("Druckbarkeit" in w for w in bericht.warnungen), bericht.warnungen


class TestAlsHtml:
    """Sie wird mit dem Ergebnis gespeichert -- also muss sie eine Datei werden."""

    def test_die_ansicht_laesst_sich_als_html_schreiben(self, tmp_path):
        from strukturoptimierer.report.bericht import schreibe_bericht

        ziel = schreibe_bericht(tmp_path / "pruefansicht.html", pruefansicht(aufgabe()))
        text = ziel.read_text(encoding="utf-8")
        assert text.startswith("<!doctype html>")
        assert "Prüfansicht" in text

    def test_der_titel_nennt_sie_beim_namen(self):
        assert "Prüfansicht" in pruefansicht(aufgabe()).titel

    def test_sie_sagt_dass_nichts_gerechnet_wurde(self):
        """Sonst liest sich eine Zahlenliste wie ein Ergebnis."""
        text = als_html(pruefansicht(aufgabe()))
        assert "gerechnet" in text.lower()


class TestZeitschaetzung:
    """Die Zeit fehlt hier bewusst -- sie braucht eine Messung."""

    def test_die_ansicht_verspricht_keine_rechenzeit(self):
        """Konzept: Der Planer nennt auch die Zeit. Sie kostet aber einen
        kurzen Lauf, und die Pruefansicht soll sofort da sein. Statt einer
        geratenen Zahl steht hier, woher die Zeit kommt.
        """
        werte = alle_zeilen(pruefansicht(aufgabe()))
        zeitzeilen = [n for n in werte if "Rechenzeit" in n]
        assert zeitzeilen, "die Prüfansicht soll die Zeit wenigstens benennen"
        assert all("s" != werte[n].strip() and "min" not in werte[n] for n in zeitzeilen), (
            "hier darf keine geratene Dauer stehen"
        )

    def test_mit_einer_schaetzung_steht_sie_drin(self):
        from strukturoptimierer.optimize.planer import aus_zeiten, groessen, schaetze

        a = aufgabe()
        g = groessen(a)
        s = schaetze([aus_zeiten([2.0, 1.0, 1.0], g)], ziel=g, iterationen=150)
        werte = alle_zeilen(pruefansicht(a, schaetzung=s))
        assert any("Rechenzeit" in n and "min" in werte[n] for n in werte) or any(
            "Rechenzeit" in n and "s" in werte[n] for n in werte
        )

    def test_die_warnungen_der_schaetzung_kommen_mit(self):
        """Eine Schaetzung aus dem Anlauf ist eine untere Schranke. Wer sie
        anzeigt, muss das mitanzeigen."""
        from strukturoptimierer.optimize.planer import aus_zeiten, groessen, schaetze

        a = aufgabe()
        g = groessen(a)
        s = schaetze([aus_zeiten([2.0, 1.0, 1.0], g)], ziel=g, iterationen=150)
        bericht = pruefansicht(a, schaetzung=s)
        assert any("Anfang" in w for w in bericht.warnungen)


@pytest.mark.parametrize("mit_zonen", [True, False])
def test_die_ansicht_laeuft_mit_und_ohne_geschuetzte_zonen(mit_zonen: bool):
    bericht = pruefansicht(aufgabe(mit_zonen=mit_zonen))
    assert bericht.abschnitte


class TestDerWerkstoffStehtDa:
    """Konzept, "Sicherheitsfaktor": "wird im Materialprofil eingestellt ...
    und wird in der **Pruefansicht** und im Bericht ausgewiesen."

    Gefunden hat das die Durchsicht nach M8, nicht ein Test: Die
    Pruefansicht hatte ueberhaupt keinen Werkstoffabschnitt. Die Konstanten
    der Schleife standen bis auf die letzte darin -- die Zahl, mit der jede
    zulaessige Spannung geteilt wird, fehlte.
    """

    def test_der_sicherheitsfaktor_steht_da(self):
        werte = alle_zeilen(pruefansicht(aufgabe()))
        assert "Sicherheitsfaktor" in werte
        assert "2" in werte["Sicherheitsfaktor"]

    def test_der_name_des_profils_steht_da(self):
        werte = alle_zeilen(pruefansicht(aufgabe()))
        assert werte.get("Werkstoff") == "PLA"

    def test_die_kennwerte_stehen_da(self):
        """Wer den Bericht spaeter liest, muss wissen, womit gerechnet wurde
        -- auch wenn die Profildatei inzwischen eine andere ist."""
        werte = alle_zeilen(pruefansicht(aufgabe()))
        for name in ("E1", "E3", "Dichte"):
            assert any(name in n for n in werte), f"{name} fehlt"

    def test_die_festigkeiten_stehen_da(self):
        werte = alle_zeilen(pruefansicht(aufgabe()))
        assert any("Zt" in n for n in werte)
        assert any("S" in n and "MPa" in werte[n] for n in werte)

    def test_datenqualitaet_und_probenprofil_stehen_da(self):
        """Konzept, Bericht: "das Materialprofil mit Sicherheitsfaktor,
        Datenqualitaet und Probenprofil". Eine Festigkeit aus einem
        Datenblatt ist etwas anderes als eine gemessene."""
        werte = alle_zeilen(pruefansicht(aufgabe()))
        assert "Datenqualität" in werte
        assert "Probenprofil" in werte

    def test_ein_leeres_probenprofil_wird_benannt_und_nicht_verschwiegen(self):
        """Eine leere Zeile saehe aus wie ein Darstellungsfehler."""
        werte = alle_zeilen(pruefansicht(aufgabe()))
        assert werte["Probenprofil"].strip()


class TestUebersetzung:
    """Die festen Texte der Prüfansicht stehen im Katalog (Nutzer-Nachtrag, 09.11.2026).

    Gemessen am Beispielteil: Fünf feste deutsche Sätze blieben auf Englisch deutsch. Sätze mit
    Zahlen entstehen erst zur Laufzeit und bleiben absichtlich deutsch (`ui/sprache.py`).
    """

    @staticmethod
    def _texte(bericht) -> set[str]:
        texte = {bericht.titel}
        for a in bericht.abschnitte:
            texte.update([a.titel, a.hinweis or ""])
            for z in a.zeilen:
                texte.update([z.name, z.wert, z.anmerkung])
        return texte

    def test_kein_fester_deutscher_text_bleibt_unuebersetzt(self):
        import re

        from hilfen_ui import UNUEBERSETZT

        from strukturoptimierer.ui.sprache import KATALOG

        deutsch = re.compile(
            r"[äöüÄÖÜß]|\b(der|die|das|und|ist|nicht|mit|für|von|wird|oder|bei|zum|zur|ein|eine)\b"
        )
        bericht = pruefansicht(aufgabe(), konstanten=Konstanten())
        fehlend = sorted(
            t
            for t in self._texte(bericht)
            if t.strip()
            and t.strip() not in UNUEBERSETZT
            and t not in KATALOG
            and deutsch.search(t)
            and not re.search(r"\d", t)
        )
        assert fehlend == []


class TestAngenommeneWerkstoffwerte:
    """Datenblatt-Modus: Der Bericht nennt die angenommenen, nicht gemessenen Werkstoffwerte."""

    def _bericht(self, **werkstoff) -> Bericht:
        a = aufgabe()
        material = Werkstoffprofil(
            name="PLA",
            steifigkeit=PLA,
            festigkeit=FEST,
            dichte_t_mm3=1.24e-9,
            **werkstoff,
        )
        from dataclasses import replace

        return pruefansicht(replace(a, material=material), warnungen=())

    def _zeile(self, bericht: Bericht, name: str):
        abschnitt = next(x for x in bericht.abschnitte if x.titel == "Werkstoff")
        return next((z for z in abschnitt.zeilen if z.name == name), None)

    def test_ohne_annahmen_steht_dort_keine(self):
        zeile = self._zeile(self._bericht(), "Angenommene Werte")
        assert zeile is not None and "keine" in zeile.wert

    def test_sie_werden_namentlich_genannt(self):
        bericht = self._bericht(angenommen=("nu12", "G13_MPa", "S_MPa"))
        zeile = self._zeile(bericht, "Angenommene Werte")
        assert "nu12" in zeile.wert and "G13_MPa" in zeile.wert and "S_MPa" in zeile.wert

    def test_der_hinweis_sagt_was_das_fuer_das_ergebnis_heisst(self):
        bericht = self._bericht(angenommen=("S_MPa",))
        zeile = self._zeile(bericht, "Angenommene Werte")
        assert "Entwurfsrechnung" in zeile.anmerkung
        assert "Festigkeitsnachweis" in zeile.anmerkung
