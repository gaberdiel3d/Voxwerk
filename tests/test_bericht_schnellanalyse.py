# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Berichtsabschnitt „Schnellanalyse (Schätzung vor dem Lauf)".

Er zeigt, was die Schnellanalyse geschätzt hat, das Diagramm und den **Vergleich mit dem
Ergebnis des Laufs**: Der Lauf prüft die Schätzung damit selbst. Ohne passende Analyse steht
ein Hinweis.
"""

# ruff: noqa: F811  (die Fixture `projekt` kommt aus test_projekt)
from __future__ import annotations

import pytest

from voxwerk.analyse.ablauf import Analyseergebnis
from voxwerk.analyse.schnell import (
    Stuetzpunkt,
    bestimme_haltegrenze,
    haltegrenzen_je_sicherheit,
    sicherheitsraster,
)
from voxwerk.analyse.vergleich import Schnellanalysebefund, vergleiche_mit_ergebnis
from voxwerk.report.bericht import als_html, baue_bericht

TITEL = "Schnellanalyse (Schätzung vor dem Lauf)"


def ergebnis(voll: float = 0.2, sicherheit: float = 2.0) -> Analyseergebnis:
    punkte = [Stuetzpunkt(r, (1.0 - r / 100.0) ** -0.7) for r in (40.0, 70.0, 85.0)]
    raster = sicherheitsraster(voll)
    return Analyseergebnis(
        haltegrenze=bestimme_haltegrenze(punkte, voll, sicherheit=sicherheit),
        auslastung_voll=voll,
        stuetzpunkte=tuple(punkte),
        voxelkante_mm=2.0,
        elemente=1000,
        sicherheit=sicherheit,
        sekunden=5.0,
        auslastung_voll_gitter_mm=1.5,
        sicherheiten=raster,
        grenzen=haltegrenzen_je_sicherheit(punkte, voll, raster),
        sicherheit_werkstoff=2.0,
        schluessel="abc",
        erstellt="19.11.2026 10:15",
    )


def abschnitt(bericht):
    return next(a for a in bericht.abschnitte if a.titel == TITEL)


def werte(a) -> dict[str, str]:
    return {z.name: z.wert for z in a.zeilen}


class TestVergleich:
    def test_vorhergesagt_und_gemessen(self):
        e = ergebnis(voll=0.2)
        # Ziel 70 %: R = 0,3^-0,7 = 2,32; roh 0,464; vorhergesagt die 2,155-fache Last.
        # Gemessen: Auslastung 0,9 mit Werkstofffaktor 2, roh 0,45: die 2,222-fache Last.
        v = vergleiche_mit_ergebnis(e, 70.0, 0.9, 2.0)
        assert v is not None
        assert v.faktor_vorhergesagt == pytest.approx(1.0 / (0.3**-0.7 * 0.2), rel=1e-3)
        assert v.faktor_gemessen == pytest.approx(1.0 / 0.45)
        assert v.abweichung == pytest.approx(v.faktor_vorhergesagt / v.faktor_gemessen - 1.0)

    def test_ein_zu_optimistische_schaetzung_hat_positive_abweichung(self):
        e = ergebnis(voll=0.2)
        v = vergleiche_mit_ergebnis(e, 70.0, 2.0, 2.0)  # gemessen viel schlechter
        assert v is not None and v.abweichung > 0.0

    def test_ziel_ueber_dem_untersuchten_bereich_gibt_keine_vorhersage(self):
        e = ergebnis()
        v = vergleiche_mit_ergebnis(e, 90.0, 0.5, 2.0)
        assert v is not None and v.faktor_vorhergesagt is None

    def test_ohne_gemessene_auslastung_kein_vergleich(self):
        assert vergleiche_mit_ergebnis(ergebnis(), 70.0, None, 2.0) is None

    def test_ohne_kurve_kein_vergleich(self):
        e = ergebnis()
        leer = Analyseergebnis(**{**e.__dict__, "stuetzpunkte": ()})
        assert vergleiche_mit_ergebnis(leer, 70.0, 0.9, 2.0) is None


class TestAbschnitt:
    def test_ohne_analyse_steht_ein_hinweis(self):
        b = baue_bericht(schnellanalyse=Schnellanalysebefund("keine", None, 70.0, None, 2.0))
        a = abschnitt(b)
        assert a.offen and "keine Schnellanalyse" in a.hinweis

    def test_eine_veraltete_analyse_wird_nicht_ausgewertet(self):
        b = baue_bericht(
            schnellanalyse=Schnellanalysebefund("veraltet", ergebnis(), 70.0, 0.9, 2.0)
        )
        a = abschnitt(b)
        assert a.offen and "anderen Aufgabe" in a.hinweis and not a.zeilen

    def test_eine_unlesbare_analyse_nennt_den_grund(self):
        b = baue_bericht(
            schnellanalyse=Schnellanalysebefund(
                "unlesbar", None, 70.0, None, 2.0, hinweis="ist kein gültiges JSON"
            )
        )
        a = abschnitt(b)
        assert a.offen and "kein gültiges JSON" in a.hinweis

    def test_eine_passende_analyse_zeigt_schaetzung_vergleich_und_bild(self):
        b = baue_bericht(schnellanalyse=Schnellanalysebefund("passt", ergebnis(), 70.0, 0.9, 2.0))
        a = abschnitt(b)
        assert not a.offen
        w = werte(a)
        assert "Geschätzte Haltegrenze" in w and "Ziel dieses Laufs" in w
        assert "Vorhergesagt bei 70 %" in w and "Gemessen am Ergebnis" in w
        assert "Abweichung" in w
        assert a.bild_png is not None and a.bild_png[:8] == b"\x89PNG\r\n\x1a\n"

    def test_ein_ziel_ueber_der_schaetzung_wird_benannt(self):
        e = ergebnis(voll=0.2)
        b = baue_bericht(schnellanalyse=Schnellanalysebefund("passt", e, 82.0, 0.9, 2.0))
        assert "darüber" in werte(abschnitt(b))["Ziel dieses Laufs"]

    def test_der_werkstofffaktor_wird_genannt(self):
        b = baue_bericht(schnellanalyse=Schnellanalysebefund("passt", ergebnis(), 70.0, 0.9, 2.0))
        zeilen = {z.name: z for z in abschnitt(b).zeilen}
        assert "Werkstoff" in zeilen["Sicherheitsfaktor (Lastreserve)"].anmerkung

    def test_ohne_angabe_steht_der_abschnitt_trotzdem_da(self):
        """Ein fehlender Abschnitt sähe aus wie ein Abschnitt ohne Befund."""
        b = baue_bericht()
        assert abschnitt(b).offen


class TestHtml:
    def test_das_bild_ist_eingebettet(self):
        b = baue_bericht(schnellanalyse=Schnellanalysebefund("passt", ergebnis(), 70.0, 0.9, 2.0))
        html = als_html(b)
        assert TITEL in html and "data:image/png;base64," in html

    def test_ohne_bild_kein_img_der_analyse(self):
        b = baue_bericht(schnellanalyse=Schnellanalysebefund("keine", None, 70.0, None, 2.0))
        assert "data:image/png;base64," in als_html(b), "das Logo bleibt"
        assert als_html(b).count("<img") == 1


pytest.importorskip("trimesh")
from test_projekt import projekt  # noqa: E402,F401  (Fixture: Quader, Konfiguration, Werkstoff)


class TestImLauf:
    """`rechne_projekt` liest die Analyse neben der Konfiguration und prüft ihren Schlüssel."""

    def lauf(self, projekt, monkeypatch) -> str:
        from voxwerk import projekt as modul

        def scheitert(*_args, **_kwargs):
            raise RuntimeError("für diesen Test nicht gerechnet")

        monkeypatch.setattr(modul, "pruefe_festigkeit", scheitert)
        ziel = projekt.parent / "ergebnis"
        modul.rechne_projekt(
            projekt,
            ziel,
            iterationen=3,
            kein_nachweis=True,
            keine_nachrechnung=True,
            kein_original=True,
            melde=lambda _z: None,
        )
        return (ziel / "bericht.html").read_text(encoding="utf-8")

    def schreibe(self, projekt, schluessel: str | None = None) -> None:
        from dataclasses import replace

        from voxwerk.analyse.ablauf import analyse_schluessel
        from voxwerk.analyse.speicher import analyse_pfad, schreibe_analyse
        from voxwerk.config.lesen import lies_konfiguration

        richtig = analyse_schluessel(lies_konfiguration(projekt))
        e = replace(ergebnis(), schluessel=schluessel or richtig)
        schreibe_analyse(analyse_pfad(projekt), e)

    def test_ohne_datei_steht_der_hinweis(self, projekt, monkeypatch):
        assert "keine Schnellanalyse" in self.lauf(projekt, monkeypatch)

    def test_mit_passender_datei_steht_die_schaetzung_mit_bild(self, projekt, monkeypatch):
        self.schreibe(projekt)
        text = self.lauf(projekt, monkeypatch)
        assert "Geschätzte Haltegrenze" in text and "data:image/png;base64," in text

    def test_mit_fremdem_schluessel_wird_sie_nicht_ausgewertet(self, projekt, monkeypatch):
        self.schreibe(projekt, schluessel="fremd")
        text = self.lauf(projekt, monkeypatch)
        assert "anderen Aufgabe" in text and "Geschätzte Haltegrenze" not in text

    def test_eine_kaputte_datei_bricht_den_lauf_nicht_ab(self, projekt, monkeypatch):
        from voxwerk.analyse.speicher import analyse_pfad

        analyse_pfad(projekt).write_text("{kein json", encoding="utf-8")
        assert "konnte nicht gelesen werden" in self.lauf(projekt, monkeypatch)
