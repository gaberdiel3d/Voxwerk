# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Vorschaulauf: rechnen ohne den unabhängigen Nachweis.

Gemessen am Bauteil aus `examples` bei 3 mm verteilt sich ein ganzer
Durchlauf so:

| Phase | Zeit | Anteil |
|---|---|---|
| Konfiguration | 6,4 s | 0,8 % |
| Aufbau und Optimierung | 279,7 s | 33,8 % |
| Nachbearbeitung | 50,9 s | 6,2 % |
| Festigkeitsprüfung | 47,9 s | 5,8 % |
| **Nachweis am Tetraedernetz** | **442,4 s** | **53,5 %** |

Mehr als die Hälfte geht in die unabhängige Gegenprobe. Wer eine
Topologie ansehen will, braucht sie nicht -- wer ein Bauteil abnimmt,
sehr wohl.

Den Schalter gab es schon (`--kein-nachweis`), aber nur versteckt auf
der Kommandozeile: `Laufwerk` reichte ihn nicht durch, die Oberfläche
kannte ihn nicht. Und ein Lauf ohne Nachweis meldete am Ende "Alle
Prüfungen bestanden" -- richtig gezählt, aber irreführend gelesen.
"""

from __future__ import annotations

from voxwerk.urteil import (
    BESTANDEN,
    NICHT_ANGEFORDERT,
    Gesamturteil,
    Schritt,
)


def urteil(*schritte: Schritt) -> Gesamturteil:
    return Gesamturteil(schritte=schritte)


class TestDasUrteilSagtWasFehlt:
    def test_ohne_abgewaehlte_pruefung_bleibt_der_satz(self):
        ergebnis = urteil(Schritt("festigkeit", BESTANDEN), Schritt("netznachweis", BESTANDEN))
        text = ergebnis.als_text()
        assert "bestanden" in text
        assert "nicht angefordert" not in text.lower()

    def test_eine_abgewaehlte_pruefung_steht_im_text(self):
        """Sonst liest sich ein Vorschaulauf wie ein abgenommener."""
        ergebnis = urteil(
            Schritt("festigkeit", BESTANDEN),
            Schritt("netznachweis", NICHT_ANGEFORDERT),
        )
        text = ergebnis.als_text()
        assert "netznachweis" in text
        assert "nicht angefordert" in text.lower()

    def test_der_rueckgabewert_bleibt_bestanden(self):
        """Abgewählt ist kein Mangel -- der Lauf ist nicht gescheitert."""
        ergebnis = urteil(
            Schritt("festigkeit", BESTANDEN),
            Schritt("netznachweis", NICHT_ANGEFORDERT),
        )
        assert ergebnis.rueckgabewert == 0

    def test_die_zahl_zaehlt_nur_die_verlangten(self):
        ergebnis = urteil(
            Schritt("festigkeit", BESTANDEN),
            Schritt("netznachweis", NICHT_ANGEFORDERT),
        )
        assert "Alle 1 " in ergebnis.als_text()


class TestDasLaufwerkReichtDenSchalterDurch:
    def test_es_nimmt_kein_nachweis_entgegen(self, tmp_path):
        from voxwerk.ui.qt.laufwerk import Laufwerk

        werk = Laufwerk(tmp_path / "lauf.yaml", tmp_path / "aus", kein_nachweis=True)
        assert werk._kein_nachweis is True

    def test_die_vorgabe_ist_der_volle_nachweis(self, tmp_path):
        """Wer nichts sagt, bekommt die Gegenprobe."""
        from voxwerk.ui.qt.laufwerk import Laufwerk

        werk = Laufwerk(tmp_path / "lauf.yaml", tmp_path / "aus")
        assert werk._kein_nachweis is False

    def test_er_kommt_bei_rechne_projekt_an(self):
        import inspect

        from voxwerk.ui.qt import laufwerk

        quelle = inspect.getsource(laufwerk)
        assert "kein_nachweis=self._kein_nachweis" in quelle

    def test_es_nimmt_kein_original_entgegen_und_reicht_es_durch(self, tmp_path):
        import inspect

        from voxwerk.ui.qt import laufwerk
        from voxwerk.ui.qt.laufwerk import Laufwerk

        werk = Laufwerk(tmp_path / "lauf.yaml", tmp_path / "aus", kein_original=True)
        assert werk._kein_original is True
        assert Laufwerk(tmp_path / "lauf.yaml", tmp_path / "aus")._kein_original is False
        assert "kein_original=self._kein_original" in inspect.getsource(laufwerk)


class TestDieLeisteHatEinenKnopf:
    def test_es_gibt_einen_vorschaubefehl(self):
        from voxwerk.ui.qt.leiste import GRUPPEN

        kennungen = [b.kennung for gruppe in GRUPPEN for b in gruppe.befehle]
        assert "rechnen.vorschau" in kennungen

    def test_er_steht_bei_den_rechenbefehlen(self):
        from voxwerk.ui.qt.leiste import GRUPPEN

        rechnen = next(g for g in GRUPPEN if g.name == "RECHNEN")
        assert any(b.kennung == "rechnen.vorschau" for b in rechnen.befehle)

    def test_seine_beschreibung_nennt_den_preis(self):
        """Ein Schalter ohne Begruendung wird falsch benutzt."""
        from voxwerk.ui.qt.leiste import GRUPPEN

        befehl = next(b for g in GRUPPEN for b in g.befehle if b.kennung == "rechnen.vorschau")
        assert "Nachweis" in befehl.hinweis

    def test_das_fenster_kennt_die_methode(self):
        from voxwerk.ui.qt.leiste import GRUPPEN

        befehl = next(b for g in GRUPPEN for b in g.befehle if b.kennung == "rechnen.vorschau")
        from voxwerk.ui.qt import fenster as fenstermodul

        assert f"def {befehl.ruft}" in inspect_quelltext(fenstermodul)


def inspect_quelltext(modul) -> str:
    import inspect

    return inspect.getsource(modul)
