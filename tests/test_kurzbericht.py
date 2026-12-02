# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Kurzfassung des Berichts (Nutzer, 02.12.2026).

Nach einem Lauf zeigt das Fenster zuerst eine Kurzfassung mit dem Wesentlichen: Urteil mit Gründen,
Festigkeit am fertigen Netz, Masse, Steifigkeit, Druckbarkeit, Berechnungsgrundlage, Lauf. Der volle
Bericht bleibt erhalten und ist über einen Knopf erreichbar.
"""

from __future__ import annotations

import pytest

from voxwerk.report.bericht import als_html
from voxwerk.report.kurzbericht import Kurzangaben, baue_kurzbericht, schwebende_zonen


def _angaben(**aenderung) -> Kurzangaben:
    werte = dict(
        bauteil="Halter1.step",
        erzeugt="02.12.2026 14:00",
        dauer_min=24.9,
        kennung="abc123",
        urteil="beanstandet",
        gruende=(("netznachweis", "beanstandet", "Auslastung 1.008 über der Grenze 1,0."),),
        auslastung=1.008,
        auslastung_am_netz=True,
        sicherheitsfaktor=2.0,
        werkstoff="bambu_asa",
        datenqualitaet=1,
        masse_vorher_g=155.548,
        masse_nachher_g=78.524,
        nachgiebigkeit_vorher=42.4495,
        nachgiebigkeit_nachher=44.5596,
        isotrop=False,
        druckausrichtung="Bauteillage 1",
        startinseln=0,
        bruecken_meldungen=0,
        stuetzen_erlaubt=True,
        duenne_stellen=4,
        duenne_flaeche_mm2=10.4,
        mindestdicke_mm=1.8,
        schwebende_zonen=("lager1_zone1",),
        lasten=("kraft6 (Lastfall 1): 500 N",),
        lager=("lager1: x, y, z gesperrt",),
    )
    werte.update(aenderung)
    return Kurzangaben(**werte)


def _text(bericht) -> str:
    return "\n".join(
        [
            a.titel
            + " "
            + a.hinweis
            + " "
            + " ".join(z.name + " " + z.wert + " " + z.anmerkung for z in a.zeilen)
            for a in bericht.abschnitte
        ]
    )


class TestInhalt:
    def test_abschnitte_in_dieser_reihenfolge(self):
        titel = [a.titel for a in baue_kurzbericht(_angaben()).abschnitte]
        assert titel == [
            "Ergebnis",
            "Festigkeit",
            "Masse",
            "Steifigkeit",
            "Druckbarkeit",
            "Berechnungsgrundlage",
            "Lauf",
        ]

    def test_urteil_mit_gruenden_und_kennwert_hinweis(self):
        text = _text(baue_kurzbericht(_angaben()))
        assert "beanstandet" in text
        assert "1.008 über der Grenze" in text
        assert "angesetzt" in text, "Kennwerte nicht gemessen: muss sichtbar bleiben"

    def test_festigkeit_am_netz_mit_grenze_und_sicherheitsfaktor(self):
        b = baue_kurzbericht(_angaben())
        (zeile,) = [z for a in b.abschnitte if a.titel == "Festigkeit" for z in a.zeilen]
        assert zeile.wert == "1,008"
        assert "Grenze 1,0" in zeile.anmerkung and "Sicherheitsfaktor 2" in zeile.anmerkung
        assert "fertigen Netz" in zeile.anmerkung

    def test_masse_des_fertigen_netzes_mit_ersparnis(self):
        b = baue_kurzbericht(_angaben())
        (zeile,) = [z for a in b.abschnitte if a.titel == "Masse" for z in a.zeilen]
        assert zeile.wert == "155,5 g -> 78,5 g"
        assert "77,0 g" in zeile.anmerkung and "49,5 %" in zeile.anmerkung

    def test_steifigkeit_als_prozent(self):
        b = baue_kurzbericht(_angaben())
        (zeile,) = [z for a in b.abschnitte if a.titel == "Steifigkeit" for z in a.zeilen]
        assert zeile.wert == "+5,0 %"

    def test_duenne_stellen_als_anzahl_und_flaeche_nicht_als_null_prozent(self):
        text = _text(baue_kurzbericht(_angaben()))
        assert "4 Stellen, zusammen 10,4 mm2" in text
        assert "0,00 %" not in text

    def test_schwebende_geschuetzte_zone_wird_genannt(self):
        text = _text(baue_kurzbericht(_angaben()))
        assert "lager1_zone1" in text

    def test_ohne_netznachweis_sagt_es_das(self):
        text = _text(baue_kurzbericht(_angaben(auslastung_am_netz=False)))
        assert "Voxelmodell" in text

    def test_ohne_beide_pruefungen_gilt_das_voxelmodell_nicht_als_geprueft(self):
        text = _text(baue_kurzbericht(_angaben(auslastung=None, auslastung_am_netz=False)))
        assert "keine Festigkeitsprüfung" in text
        assert "geprüft ist nur das Voxelmodell" not in text

    def test_isotrop_ohne_druckbarkeit(self):
        titel = [a.titel for a in baue_kurzbericht(_angaben(isotrop=True)).abschnitte]
        assert "Druckbarkeit" not in titel

    def test_html_hat_verweis_auf_den_vollen_bericht(self):
        from voxwerk.report.kurzbericht import als_kurz_html

        seite = als_kurz_html(baue_kurzbericht(_angaben()), "bericht.html")
        assert 'href="bericht.html"' in seite
        assert seite == als_kurz_html(baue_kurzbericht(_angaben()), "bericht.html")


class TestSchwebendeZonen:
    def test_aus_den_warnungen(self):
        w = [
            "Der geschützte Bereich 'lager1_zone1' schwebt in der Lage 'Bauteillage 1': 16 von "
            "976 Elementen können vom Bett aus nicht gestützt werden ...",
            "etwas anderes",
        ]
        assert schwebende_zonen(w) == ("lager1_zone1",)


def test_als_html_bleibt_fuer_den_vollen_bericht_gleich():
    """Die Kurzfassung nutzt dieselbe Seitenvorlage; der volle Bericht ändert sich dadurch nicht."""
    b = baue_kurzbericht(_angaben())
    assert "<h2>" in als_html(b)


@pytest.mark.parametrize("anteil", [0.0, 1e-5])
def test_kein_null_prozent_text(anteil):
    from voxwerk.report.bericht import _anteil_text

    assert _anteil_text(anteil) in ("0 %", "< 0,01 %")
