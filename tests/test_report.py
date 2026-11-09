"""Tests der Ausgabedateien und des Berichts.

Konzept, "Ausgabe": `ergebnis.stl`, `bericht.html`, `konfiguration.yaml`,
`dichtefeld.npz`, `verlauf.jsonl`.

Zwei Dinge stehen hier im Mittelpunkt:

1. **Was geschrieben wird, laesst sich wieder lesen.** Ein Dichtefeld ohne
   sein Gitter waere nur eine Zahlenreihe ohne Massstab.
2. **Ein Abschnitt, der noch nicht gerechnet ist, wird als solcher
   ausgewiesen** und nicht weggelassen. Ein Bericht ohne Abschnitt sieht aus
   wie ein Bericht ohne Befund.
"""

from __future__ import annotations

import numpy as np
import pytest

trimesh = pytest.importorskip("trimesh")

from strukturoptimierer.core import Gitter  # noqa: E402
from strukturoptimierer.optimize import Protokollzeile  # noqa: E402
from strukturoptimierer.report.ausgabe import (  # noqa: E402
    BERICHT_HTML,
    DICHTEFELD_NPZ,
    ERGEBNIS_STL,
    VERLAUF_JSONL,
    kopiere_konfiguration,
    kopiere_markerdateien,
    lies_dichtefeld,
    lies_verlauf,
    schreibe_dichtefeld,
    schreibe_stl,
    schreibe_verlauf,
)
from strukturoptimierer.report.bericht import (  # noqa: E402
    NOCH_NICHT,
    Abschnitt,
    Bericht,
    Zeile,
    als_html,
    baue_bericht,
    schreibe_bericht,
)


class _Werkstoff:
    """Nur die Datenqualitaet -- mehr braucht das Festigkeitsurteil nicht.

    Wie die gestellte Pruefung daneben: Der Bericht soll sich gegen den
    **Befund** pruefen lassen, nicht gegen ein geladenes Profil.
    """

    def __init__(self, datenqualitaet: int = 3) -> None:
        self.datenqualitaet = datenqualitaet


#: Gemessene Kennwerte, damit die Urteile hier nicht am Vorbehalt haengen.
WERKSTOFF = _Werkstoff(3)


def protokoll(anzahl: int = 3) -> list[Protokollzeile]:
    return [
        Protokollzeile(
            iteration=i,
            nachgiebigkeit=10.0 - i,
            volumenanteil=0.4,
            grauanteil=0.3 - 0.05 * i,
            aenderung=0.1 / (i + 1),
            aenderung_rms=0.01 / (i + 1),
            strafexponent=3.0,
            beta=8.0,
            sekunden=0.5,
        )
        for i in range(anzahl)
    ]


class TestDateinamen:
    def test_die_namen_stehen_so_im_konzept(self):
        assert ERGEBNIS_STL == "ergebnis.stl"
        assert BERICHT_HTML == "bericht.html"
        assert DICHTEFELD_NPZ == "dichtefeld.npz"
        assert VERLAUF_JSONL == "verlauf.jsonl"


class TestStl:
    def test_das_netz_wird_geschrieben_und_geprueft(self, tmp_path):
        netz = trimesh.creation.box(extents=(10, 4, 6))
        befund = schreibe_stl(netz, tmp_path / ERGEBNIS_STL)
        assert (tmp_path / ERGEBNIS_STL).is_file()
        assert befund.in_ordnung
        gelesen = trimesh.load_mesh(str(tmp_path / ERGEBNIS_STL))
        assert gelesen.volume == pytest.approx(240.0, rel=1e-9)

    def test_ein_mangelhaftes_netz_wird_geschrieben_aber_gemeldet(self, tmp_path):
        """Verschweigen waere schlimmer als melden: Man will es ansehen koennen."""
        a = trimesh.creation.box(extents=(2, 2, 2))
        b = trimesh.creation.box(extents=(2, 2, 2))
        b.apply_translation([10.0, 0.0, 0.0])
        befund = schreibe_stl(trimesh.util.concatenate([a, b]), tmp_path / ERGEBNIS_STL)
        assert (tmp_path / ERGEBNIS_STL).is_file()
        assert not befund.in_ordnung
        assert befund.anzahl_koerper == 2

    def test_ein_leeres_netz_wird_abgelehnt(self, tmp_path):
        leer = trimesh.Trimesh(vertices=np.zeros((0, 3)), faces=np.zeros((0, 3), dtype=int))
        with pytest.raises(ValueError, match="keine Dreiecke"):
            schreibe_stl(leer, tmp_path / ERGEBNIS_STL)

    def test_fehlende_ordner_werden_angelegt(self, tmp_path):
        netz = trimesh.creation.box(extents=(2, 2, 2))
        ziel = tmp_path / "tief" / "drin" / ERGEBNIS_STL
        schreibe_stl(netz, ziel)
        assert ziel.is_file()


class TestDichtefeld:
    def test_geschrieben_und_wieder_gelesen(self, tmp_path):
        gitter = Gitter(6, 5, 4, h_mm=0.75, ursprung_mm=(1.0, -2.0, 3.5))
        dichte = np.linspace(0.0, 1.0, gitter.nel)
        schreibe_dichtefeld(tmp_path / DICHTEFELD_NPZ, dichte, gitter)

        zurueck, gelesen = lies_dichtefeld(tmp_path / DICHTEFELD_NPZ)
        assert np.allclose(zurueck, dichte)
        assert (gelesen.nelx, gelesen.nely, gelesen.nelz) == (6, 5, 4)
        assert gelesen.h_mm == pytest.approx(0.75)
        assert gelesen.ursprung_mm == pytest.approx((1.0, -2.0, 3.5))

    def test_falsche_laenge_wird_abgelehnt(self, tmp_path):
        gitter = Gitter(4, 4, 4, h_mm=1.0)
        with pytest.raises(ValueError, match="Werte"):
            schreibe_dichtefeld(tmp_path / DICHTEFELD_NPZ, np.zeros(5), gitter)

    def test_fehlende_datei_wird_gemeldet(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="nicht vorhanden"):
            lies_dichtefeld(tmp_path / "gibtsnicht.npz")

    def test_eine_fremde_datei_wird_gemeldet(self, tmp_path):
        pfad = tmp_path / "fremd.npz"
        np.savez(pfad, irgendwas=np.zeros(3))
        with pytest.raises(ValueError, match="fehlen die Angaben"):
            lies_dichtefeld(pfad)


class TestVerlauf:
    def test_geschrieben_und_wieder_gelesen(self, tmp_path):
        schreibe_verlauf(tmp_path / VERLAUF_JSONL, protokoll(4))
        zeilen = lies_verlauf(tmp_path / VERLAUF_JSONL)
        assert len(zeilen) == 4
        assert [z["iteration"] for z in zeilen] == [0, 1, 2, 3]
        assert zeilen[0]["nachgiebigkeit"] == pytest.approx(10.0)

    def test_kaputte_zeile_wird_mit_nummer_gemeldet(self, tmp_path):
        pfad = tmp_path / VERLAUF_JSONL
        pfad.write_text('{"a": 1}\nkein json\n', encoding="utf-8")
        with pytest.raises(ValueError, match="Zeile 2"):
            lies_verlauf(pfad)


class TestKonfiguration:
    def test_kopie_und_hash(self, tmp_path):
        quelle = tmp_path / "eingabe.yaml"
        quelle.write_text("version: 1\nname: Halter\n", encoding="utf-8")
        ziel, hashwert = kopiere_konfiguration(quelle, tmp_path / "aus" / "konfiguration.yaml")
        assert ziel.is_file()
        assert ziel.read_text(encoding="utf-8") == quelle.read_text(encoding="utf-8")
        assert len(hashwert) == 64

    def test_derselbe_text_gibt_denselben_hash(self, tmp_path):
        a, b = tmp_path / "a.yaml", tmp_path / "b.yaml"
        a.write_text("x: 1\n", encoding="utf-8")
        b.write_text("x: 1\n", encoding="utf-8")
        _p1, h1 = kopiere_konfiguration(a, tmp_path / "1.yaml")
        _p2, h2 = kopiere_konfiguration(b, tmp_path / "2.yaml")
        assert h1 == h2

    def test_fehlende_datei_wird_gemeldet(self, tmp_path):
        with pytest.raises(FileNotFoundError, match="nicht vorhanden"):
            kopiere_konfiguration(tmp_path / "weg.yaml", tmp_path / "ziel.yaml")


class TestMarkerdateienImArchiv:
    """Die Kopie der YAML im Ergebnisordner soll allein lauffaehig sein.

    Das geht nur, wenn die Markerdateien unter demselben relativen Pfad
    daneben liegen. Was sich so nicht abbilden laesst, wird zur Dokumentation
    nach `marker_extern/` kopiert -- und gemeldet.
    """

    @staticmethod
    def _projekt(tmp_path, lager: str | None, kraft: str | None):
        """Ein Projektordner `projekt/` mit Material; gibt (Konfigurationspfad, Ordner) zurueck."""
        from test_config import MATERIAL, schreibe

        ordner = tmp_path / "projekt"
        (ordner / "materials").mkdir(parents=True)
        (ordner / "materials" / "pruefmaterial.yaml").write_text(MATERIAL, encoding="utf-8")
        (ordner / "bauteil.stl").write_text("", encoding="utf-8")

        def aendern(daten) -> None:
            if lager is not None:
                daten["lager"][0]["auswahl"] = {"markerdatei": {"datei": lager}}
            if kraft is not None:
                daten["kraefte"][0]["auswahl"] = {"markerdatei": {"datei": kraft}}

        return schreibe(ordner, aendern), ordner

    @staticmethod
    def _marker(pfad, z: float = 0.0) -> None:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        netz = trimesh.Trimesh(
            vertices=[[0.0, 0.0, z], [1.0, 0.0, z], [0.0, 1.0, z]], faces=[[0, 1, 2]], process=False
        )
        netz.export(str(pfad))

    def test_relative_marker_liegt_danach_unter_demselben_pfad(self, tmp_path):
        from strukturoptimierer.config import lies_konfiguration

        pfad, ordner = self._projekt(tmp_path, "marker/lager.stl", "kraft.stl")
        self._marker(ordner / "marker" / "lager.stl", 0.0)
        self._marker(ordner / "kraft.stl", 3.0)
        konfiguration = lies_konfiguration(pfad)
        ergebnis = ordner / "ergebnis"

        warnungen = kopiere_markerdateien(konfiguration, ergebnis)

        assert warnungen == []
        assert (ergebnis / "marker" / "lager.stl").read_bytes() == (
            ordner / "marker" / "lager.stl"
        ).read_bytes()
        assert (ergebnis / "kraft.stl").read_bytes() == (ordner / "kraft.stl").read_bytes()
        assert not (ergebnis / "marker_extern").exists()

    def test_die_kopierte_yaml_ist_aus_dem_ergebnisordner_lesbar(self, tmp_path):
        import numpy as np

        from strukturoptimierer.config import lies_konfiguration

        pfad, ordner = self._projekt(tmp_path, "marker/lager.stl", "kraft.stl")
        self._marker(ordner / "marker" / "lager.stl", 0.0)
        self._marker(ordner / "kraft.stl", 3.0)
        ergebnis = tmp_path / "woanders" / "ergebnis"
        kopiere_konfiguration(pfad, ergebnis / "konfiguration.yaml")
        kopiere_markerdateien(lies_konfiguration(pfad), ergebnis)
        # Das Original darf fehlen: Die Kopie muss fuer sich stehen.
        for datei in (ordner / "marker" / "lager.stl", ordner / "kraft.stl"):
            datei.unlink()

        kopie = lies_konfiguration(ergebnis / "konfiguration.yaml", ordner / "materials")

        assert kopie.lager[0].auswahl.markerpfad() == ergebnis.resolve() / "marker" / "lager.stl"
        for eintrag in (kopie.lager[0], kopie.kraefte[0]):
            auswahl = eintrag.auswahl.erzeuge("m", np.eye(3), np.zeros(3))
            assert len(auswahl.netz.faces) == 1
        assert np.asarray(
            kopie.kraefte[0].auswahl.erzeuge("m", np.eye(3), np.zeros(3)).netz.vertices
        )[:, 2].tolist() == [3.0, 3.0, 3.0]

    def test_dieselbe_datei_als_lager_und_kraft_wird_einmal_kopiert(self, tmp_path):
        from strukturoptimierer.config import lies_konfiguration

        pfad, ordner = self._projekt(tmp_path, "f.stl", "f.stl")
        self._marker(ordner / "f.stl")

        warnungen = kopiere_markerdateien(lies_konfiguration(pfad), ordner / "ergebnis")

        assert warnungen == []
        assert (ordner / "ergebnis" / "f.stl").is_file()

    def test_absoluter_marker_landet_in_marker_extern_mit_warnung(self, tmp_path):
        from strukturoptimierer.config import lies_konfiguration

        fremd = tmp_path / "fremd" / "lager.stl"
        self._marker(fremd)
        pfad, ordner = self._projekt(tmp_path, str(fremd), "kraft.stl")
        self._marker(ordner / "kraft.stl", 3.0)
        ergebnis = ordner / "ergebnis"

        warnungen = kopiere_markerdateien(lies_konfiguration(pfad), ergebnis)

        assert (ergebnis / "marker_extern" / "lager.stl").read_bytes() == fremd.read_bytes()
        assert (ergebnis / "kraft.stl").is_file()  # die relative bleibt, wo sie hingehoert
        assert len(warnungen) == 1
        assert "nicht allein lauffähig" in warnungen[0]
        assert "lager.stl" in warnungen[0]

    def test_marker_ausserhalb_des_konfigurationsordners_ist_extern(self, tmp_path):
        from strukturoptimierer.config import lies_konfiguration

        self._marker(tmp_path / "daneben" / "flaeche.stl")
        pfad, ordner = self._projekt(tmp_path, "../daneben/flaeche.stl", None)
        ergebnis = ordner / "ergebnis"

        warnungen = kopiere_markerdateien(lies_konfiguration(pfad), ergebnis)

        assert (ergebnis / "marker_extern" / "flaeche.stl").is_file()
        assert not (tmp_path / "daneben" / "daneben").exists()
        assert len(warnungen) == 1 and "nicht allein lauffähig" in warnungen[0]

    def test_gleiche_dateinamen_ausserhalb_werden_eindeutig(self, tmp_path):
        from strukturoptimierer.config import lies_konfiguration

        eins, zwei = tmp_path / "a" / "f.stl", tmp_path / "b" / "f.stl"
        self._marker(eins, 0.0)
        self._marker(zwei, 5.0)
        pfad, ordner = self._projekt(tmp_path, str(eins), str(zwei))
        ergebnis = ordner / "ergebnis"

        warnungen = kopiere_markerdateien(lies_konfiguration(pfad), ergebnis)

        kopien = sorted(p.name for p in (ergebnis / "marker_extern").iterdir())
        assert len(kopien) == 2 and len(set(kopien)) == 2
        inhalte = {(ergebnis / "marker_extern" / n).read_bytes() for n in kopien}
        assert inhalte == {eins.read_bytes(), zwei.read_bytes()}
        assert len(warnungen) == 2

    def test_ohne_markerdateien_passiert_nichts(self, tmp_path):
        from strukturoptimierer.config import lies_konfiguration

        pfad, ordner = self._projekt(tmp_path, None, None)
        ergebnis = ordner / "ergebnis"

        assert kopiere_markerdateien(lies_konfiguration(pfad), ergebnis) == []
        assert not ergebnis.exists()

    def test_ergebnisordner_gleich_konfigurationsordner_ist_kein_fehler(self, tmp_path):
        from strukturoptimierer.config import lies_konfiguration

        pfad, ordner = self._projekt(tmp_path, "f.stl", None)
        self._marker(ordner / "f.stl")
        vorher = (ordner / "f.stl").read_bytes()

        assert kopiere_markerdateien(lies_konfiguration(pfad), ordner) == []
        assert (ordner / "f.stl").read_bytes() == vorher

    def test_eine_bestehende_ausgabedatei_wird_nicht_ueberschrieben(self, tmp_path):
        """Ein Marker namens `ergebnis.stl` darf das Ergebnis nicht ersetzen."""
        from strukturoptimierer.config import lies_konfiguration

        pfad, ordner = self._projekt(tmp_path, "ergebnis.stl", None)
        self._marker(ordner / "ergebnis.stl")
        ergebnis = ordner / "ergebnis"
        ergebnis.mkdir()
        (ergebnis / "ergebnis.stl").write_bytes(b"das fertige Netz")

        warnungen = kopiere_markerdateien(lies_konfiguration(pfad), ergebnis)

        assert (ergebnis / "ergebnis.stl").read_bytes() == b"das fertige Netz"
        assert (ergebnis / "marker_extern" / "ergebnis.stl").is_file()
        assert len(warnungen) == 1

    def test_fehlende_markerdatei_wird_gemeldet(self, tmp_path):
        from strukturoptimierer.config import lies_konfiguration

        pfad, ordner = self._projekt(tmp_path, "fehlt.stl", None)

        with pytest.raises(FileNotFoundError, match="fehlt.stl.*nicht vorhanden"):
            kopiere_markerdateien(lies_konfiguration(pfad), ordner / "ergebnis")


class TestBerichtHtml:
    def test_die_seite_steht_fuer_sich(self, tmp_path):
        """Keine Verweise nach aussen -- der Bericht soll weitergebbar sein."""
        bericht = Bericht(titel="Probe", erzeugt="01.01.2026 12:00")
        bericht.abschnitt("Massen").zeilen.append(Zeile("Zielmasse", "12,3 g"))
        text = als_html(bericht)
        assert text.startswith("<!doctype html>")
        assert 'lang="de"' in text
        assert "<link" not in text
        assert "<script" not in text
        assert "Zielmasse" in text

    def test_nutzertext_wird_entschaerft(self):
        """Ein Bauteilname aus der Konfiguration darf keine Seite kapern."""
        bericht = Bericht(titel="<script>alarm()</script>")
        bericht.abschnitt("Eingaben").zeilen.append(Zeile("Name", "<img src=x onerror=alarm()>"))
        text = als_html(bericht)
        assert "<script>alarm()" not in text
        assert "&lt;script&gt;" in text
        assert "onerror" not in text or "&lt;img" in text

    def test_ein_offener_abschnitt_wird_ausgewiesen(self):
        bericht = Bericht(titel="Probe")
        bericht.abschnitte.append(Abschnitt(titel="Festigkeit", offen=True))
        text = als_html(bericht)
        assert "Festigkeit" in text
        assert NOCH_NICHT in text

    def test_warnungen_stehen_oben(self):
        bericht = Bericht(titel="Probe", warnungen=["Der Lauf pendelt noch."])
        text = als_html(bericht)
        assert "Der Lauf pendelt noch." in text
        assert text.index("Warnungen") < text.index("</body>")

    def test_die_datei_wird_geschrieben(self, tmp_path):
        ziel = schreibe_bericht(tmp_path / BERICHT_HTML, Bericht(titel="Probe"))
        assert ziel.is_file()
        assert "Probe" in ziel.read_text(encoding="utf-8")


class TestBaueBericht:
    def test_der_bericht_enthaelt_alle_abschnitte_des_konzepts(self):
        bericht = baue_bericht()
        titel = [a.titel for a in bericht.abschnitte]
        for erwartet in ("Eingaben", "Massen", "Steifigkeit", "Netz", "Fertigung", "Festigkeit"):
            assert any(erwartet in t for t in titel), erwartet

    def test_noch_nicht_gerechnetes_wird_ausgewiesen_statt_weggelassen(self):
        """Ein fehlender Abschnitt saehe aus wie ein Abschnitt ohne Befund."""
        bericht = baue_bericht()
        festigkeit = bericht.abschnitt("Festigkeit")
        assert festigkeit.offen
        assert "keine Festigkeitsprüfung" in festigkeit.hinweis
        # Bruecken und Ueberhaenge bleiben ohne Netzpruefung offen -- aber
        # der Grund ist nicht mehr "kommt mit M5". M5 ist erledigt, und ein
        # Hinweis auf einen fertigen Meilenstein schickt den Leser auf eine
        # falsche Spur. Hier stand genau das, bis die Durchsicht es fand.
        bruecken = bericht.abschnitt("Brücken und Überhänge")
        assert bruecken.offen
        assert "M5" not in bruecken.hinweis

    def test_massen_erscheinen_in_gramm(self):
        """Intern wird in Tonnen gerechnet; im Bericht sind Gramm lesbar."""
        bericht = baue_bericht(massen={"Zielmasse": 12.5e-6})
        werte = [z.wert for z in bericht.abschnitt("Massen").zeilen]
        assert werte == ["12,500 g"]

    def test_der_netzbefund_wird_zur_warnung(self, tmp_path):
        a = trimesh.creation.box(extents=(2, 2, 2))
        b = trimesh.creation.box(extents=(2, 2, 2))
        b.apply_translation([10.0, 0.0, 0.0])
        befund = schreibe_stl(trimesh.util.concatenate([a, b]), tmp_path / ERGEBNIS_STL)
        bericht = baue_bericht(netzbefund=befund)
        assert bericht.warnungen
        assert any("Teile" in w for w in bericht.warnungen)

    def _befund(self, *stellen):
        from strukturoptimierer.manufacturing import Duennebefund

        return Duennebefund(
            stellen=stellen,
            schichten=4,
            schnitt_flaeche_mm2=1000.0,
            min_durchmesser_mm=3.0,
            mindestflaeche_mm2=0.48,
        )

    def _messung(self, *durchmesser, flaeche=100.0):
        from strukturoptimierer.manufacturing import Schichtmerkmal, Schichtmessung

        merkmale = tuple(
            Schichtmerkmal(
                schicht=i,
                z_mm=0.2 * i,
                durchmesser_mm=d,
                ort_mm=(1.0, 2.0, 0.2 * i),
                flaeche_mm2=flaeche,
            )
            for i, d in enumerate(durchmesser)
        )
        return Schichtmessung(
            durchmesser_mm=min(durchmesser),
            merkmale=merkmale,
            schichthoehe_mm=0.2,
            kruemelgrenze_mm2=1.0,
        )

    def test_zu_duenne_stellen_werden_mit_ort_aufgefuehrt(self):
        from strukturoptimierer.manufacturing import DuenneStelle

        stelle = DuenneStelle(schicht=3, z_mm=0.7, flaeche_mm2=12.5, ort_mm=(1.0, 2.0, 0.7))
        bericht = baue_bericht(
            duennebefund=self._befund(stelle),
            mindestdurchmesser_mm=3.0,
            mindestmessung=self._messung(1.4),
        )
        text = als_html(bericht)
        assert "zu dünne Stellen" in text
        assert "Schicht 3" in text
        assert "1.00, 2.00, 0.70" in text

    def test_der_flaechenanteil_steht_vor_der_anzahl(self):
        """Die Anzahl haengt an der Schichthoehe, der Anteil nicht.

        Am Testteil waren es 932 Meldungen bei 0,2 mm Schichthoehe und 85 bei
        2,0 mm -- dieselbe Geometrie. Wer nur die Anzahl liest, liest eine
        Eigenschaft der Abtastung.
        """
        from strukturoptimierer.manufacturing import DuenneStelle

        stelle = DuenneStelle(schicht=1, z_mm=0.2, flaeche_mm2=25.0, ort_mm=(0.0, 0.0, 0.2))
        bericht = baue_bericht(duennebefund=self._befund(stelle), mindestdurchmesser_mm=3.0)
        abschnitt = bericht.abschnitt("Fertigung")
        namen = [z.name for z in abschnitt.zeilen]
        assert namen.index("zu dünne Fläche") < namen.index("zu dünne Stellen")
        anteil = next(z for z in abschnitt.zeilen if z.name == "zu dünne Fläche")
        assert anteil.wert == "2,50 %"
        anzahl = next(z for z in abschnitt.zeilen if z.name == "zu dünne Stellen")
        assert "hängt an der Schichthöhe" in anzahl.anmerkung

    def test_die_verteilung_wird_mitgenannt(self):
        """Ein Einzelwert ohne Verteilung laedt zu einem falschen Schluss ein."""
        bericht = baue_bericht(
            mindestmessung=self._messung(1.7, 6.5, 22.8, 30.0, 40.0),
            mindestdurchmesser_mm=6.0,
        )
        zeilen = {z.name: z for z in bericht.abschnitt("Fertigung").zeilen}
        assert zeilen["kleinster Durchmesser in XY"].wert == "1,700 mm"
        assert zeilen["Median der Merkmale"].wert == "22,800 mm"
        assert zeilen["unter der Vorgabe"].wert == "1 von 5"

    def test_bei_gerader_anzahl_ist_der_median_das_mittel_der_beiden_mittleren(self):
        """Sonst steht "Median" ueber dem oberen von beiden, und das ist keiner.

        Am Testteil mit 178 Merkmalen waere der Unterschied 22,765 statt
        22,758 mm -- belanglos in der Sache und falsch in der Beschriftung.
        """
        bericht = baue_bericht(mindestmessung=self._messung(2.0, 4.0, 6.0, 20.0))
        zeilen = {z.name: z for z in bericht.abschnitt("Fertigung").zeilen}
        assert zeilen["Median der Merkmale"].wert == "5,000 mm"

    def test_ohne_messbares_merkmal_steht_kein_wert_da(self):
        """Kein Ersatzwert: Eine erfundene Zahl waere schlimmer als keine."""
        bericht = baue_bericht(
            mindestmessung=self._messung(0.5, flaeche=0.5), mindestdurchmesser_mm=6.0
        )
        zeilen = {z.name: z for z in bericht.abschnitt("Fertigung").zeilen}
        assert zeilen["kleinster Durchmesser in XY"].wert == "nicht messbar"
        assert zeilen["Krümel"].wert == "1"

    def test_interne_konstanten_stehen_im_bericht(self):
        """Konzept: Interne Programmkonstanten stehen im Bericht."""
        bericht = baue_bericht(konstanten={"Iterationsgrenze": "150", "beta": "1 bis 8"})
        abschnitt = bericht.abschnitt("Interne Konstanten")
        assert [z.name for z in abschnitt.zeilen] == ["Iterationsgrenze", "beta"]

    def test_eine_konstante_darf_ihre_bedeutung_mitbringen(self):
        """Eine Zahl ohne Erklärung ist eine Beruhigung und keine Auskunft.

        Wert und Bedeutung als Paar; der reine Text bleibt erlaubt.
        """
        bericht = baue_bericht(
            konstanten={
                "Iterationsgrenze": "150",
                "Band um Lager und Last": ("0.5 mm", "RAND_TOLERANZ_MM: das Band"),
            }
        )
        zeilen = {z.name: z for z in bericht.abschnitt("Interne Konstanten").zeilen}
        assert zeilen["Iterationsgrenze"].wert == "150"
        assert zeilen["Iterationsgrenze"].anmerkung == ""
        assert zeilen["Band um Lager und Last"].wert == "0.5 mm"
        assert zeilen["Band um Lager und Last"].anmerkung == "RAND_TOLERANZ_MM: das Band"
        assert "RAND_TOLERANZ_MM: das Band" in als_html(bericht)


class TestBrueckenabschnitt:
    """Der Abschnitt "Bruecken und Ueberhaenge" ist mit M5 faellig geworden.

    Vorher stand dort "kommt mit M5". Das war richtig und ist es nicht mehr --
    ein Hinweis, der auf einen erledigten Meilenstein verweist, ist schlimmer
    als keiner, weil er den Leser auf eine falsche Spur schickt.
    """

    @staticmethod
    def befund(meldungen=(), flaeche=0.0, schichten=120):
        from strukturoptimierer.manufacturing.brueckenpruefung import Brueckenbefund

        return Brueckenbefund(
            meldungen=tuple(meldungen),
            schichten=schichten,
            ungestuetzte_flaeche_mm2=flaeche,
        )

    def test_ohne_pruefung_bleibt_er_offen_aber_ohne_m5_hinweis(self):
        bericht = baue_bericht()
        bruecken = bericht.abschnitt("Brücken und Überhänge")
        assert bruecken.offen
        assert "M5" not in bruecken.hinweis, bruecken.hinweis

    def test_ein_befund_ohne_meldung_wird_als_in_ordnung_ausgewiesen(self):
        bericht = baue_bericht(brueckenbefund=self.befund(flaeche=1925.8))
        bruecken = bericht.abschnitt("Brücken und Überhänge")
        assert not bruecken.offen
        werte = {z.name: z.wert for z in bruecken.zeilen}
        assert werte["Urteil"] == "in Ordnung"
        # Der Formatierer trennt Tausender mit einem Schmalleerzeichen und
        # schreibt das Komma deutsch: "1 925,8 mm2". Verglichen wird deshalb
        # nur, was Ziffer oder Komma ist -- sonst prueft der Test die
        # Zeichensetzung mit, und die ist nicht sein Gegenstand. Die Einheit
        # muss vorher weg: "mm2" enthaelt selbst eine Ziffer, und die zaehlte
        # beim ersten Anlauf mit ("1925,82").
        ohne_einheit = werte["ungestützte Fläche"].replace("mm2", "")
        nur_zahl = "".join(c for c in ohne_einheit if c.isdigit() or c == ",")
        assert nur_zahl == "1925,8"

    def test_meldungen_erscheinen_mit_schicht_art_und_spanne(self):
        from strukturoptimierer.manufacturing.brueckenpruefung import Meldung

        meldung = Meldung(
            schicht=270,
            hoehe_mm=56.1,
            art="einseitig_zu_weit",
            flaeche_mm2=33.9,
            laenge_mm=11.82,
            ort_mm=(24.0, 14.0),
        )
        bericht = baue_bericht(brueckenbefund=self.befund([meldung], flaeche=1596.2))
        bruecken = bericht.abschnitt("Brücken und Überhänge")
        assert not bruecken.offen
        text = als_html(bericht)
        assert "Schicht 270" in text
        assert "einseitig_zu_weit" in text
        assert "11,82" in text or "11.82" in text
        assert bericht.warnungen, "eine Meldung gehört in die Warnungen"

    def test_viele_meldungen_werden_gekuerzt(self):
        """Wie bei den duennen Stellen: zehn und dann eine Zahl.

        Ein Bericht mit tausend Zeilen wird nicht gelesen, und genau das kam
        am Testteil vor der Mindestbreite heraus (1001 Meldungen).
        """
        from strukturoptimierer.manufacturing.brueckenpruefung import Meldung

        viele = [
            Meldung(
                schicht=k,
                hoehe_mm=0.2 * k,
                art="zu_lang",
                flaeche_mm2=1.0,
                laenge_mm=12.0,
                ort_mm=(0.0, 0.0),
            )
            for k in range(25)
        ]
        bericht = baue_bericht(brueckenbefund=self.befund(viele))
        bruecken = bericht.abschnitt("Brücken und Überhänge")
        kurz = [z for z in bruecken.zeilen if z.name.strip().startswith("...")]
        assert kurz, "die Kuerzung fehlt"
        assert "15 weitere" in kurz[0].wert


class TestAbschnittFestigkeit:
    """Konzept, "Bericht": "Festigkeit: Auslastung als Bereich (niedriger,
    mittlerer, hoher Materialwert), Ort der hoechsten Auslastung, Zahl der
    Neuberechnungen mit geringerer Reduktion und die vorgeschlagene
    Reduktion."

    Die letzten zwei gibt es noch nicht -- sie bleiben als offener Punkt im
    Abschnitt stehen, mit dem richtigen Grund.
    """

    def pruefung(self, mittel: float, niedrig: float | None = None, geschuetzt: float = 0.0):
        """Eine gestellte Pruefung, ohne zu rechnen.

        Der Bericht soll sich gegen den **Befund** pruefen lassen und nicht
        gegen einen FE-Lauf; so bleibt dieser Test schnell und zeigt bei einem
        Fehlschlag auf den Bericht und nicht auf die Physik.
        """
        from strukturoptimierer.strength import Festigkeitspruefung, Spitzenbefund, Stufenbefund

        def stufe(name, wert):
            return Stufenbefund(
                stufe=name,
                lastfall=1,
                spitze=Spitzenbefund(
                    wert=wert,
                    element=42,
                    ort_mm=(1.5, 2.5, 3.5),
                    anzahl_bewertet=100,
                    anzahl_ausgenommen=28,
                ),
                mode="zug_quer",
                in_geschuetzt=geschuetzt,
            )

        return Festigkeitspruefung(
            befunde=(
                stufe("niedrig", mittel if niedrig is None else niedrig),
                stufe("mittel", mittel),
                stufe("hoch", 0.5 * mittel),
            ),
            schwelle=0.5,
        )

    def test_die_auslastung_steht_als_bereich_da(self):
        bericht = baue_bericht(
            werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.8, niedrig=1.1)
        )
        zeilen = {z.name: z for z in bericht.abschnitt("Festigkeit").zeilen}
        assert zeilen["Auslastung"].wert == "0,800"
        assert "1,100" in zeilen["Auslastung"].anmerkung
        assert "0,400" in zeilen["Auslastung"].anmerkung

    def test_das_urteil_faellt_mit_dem_mittleren_wert(self):
        """Das Kriterium ist unveraendert -- nur der Wortlaut ist
        abgestuft. Mittel 0,8 haelt, mittel 1,2 nicht, und dass der
        niedrige Wert bei 1,1 liegt, aendert am **Urteil** nichts;
        es steht jetzt aber im Wort.
        """
        from strukturoptimierer.strength.urteil import ABHAENGIG, UEBERSCHRITTEN

        haelt = baue_bericht(
            werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.8, niedrig=1.1)
        )
        assert haelt.abschnitt("Festigkeit").zeilen[0].wert == ABHAENGIG
        nicht = baue_bericht(werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(1.2))
        assert nicht.abschnitt("Festigkeit").zeilen[0].wert == UEBERSCHRITTEN

    def test_bei_angesetzten_kennwerten_steht_kein_blankes_haelt(self):
        """Der Punkt der ganzen Abstufung."""
        bericht = baue_bericht(
            werkstoff=_Werkstoff(1), festigkeitspruefung=self.pruefung(0.3, niedrig=0.4)
        )
        zeile = bericht.abschnitt("Festigkeit").zeilen[0]
        assert "keine belastbare" in zeile.wert
        assert "angesetzt" in zeile.anmerkung

    def test_ort_lastfall_und_mode_stehen_drin(self):
        """Fuer den Nutzer sind Querzug und Schub verschiedene Massnahmen."""
        bericht = baue_bericht(werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.8))
        text = als_html(bericht)
        assert "1.50, 2.50, 3.50" in text
        assert "Zug quer zur Schicht" in text

    def test_eine_ueberschreitung_wird_zur_warnung(self):
        bericht = baue_bericht(werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(1.2))
        assert any("Festigkeit" in w for w in bericht.warnungen)

    def test_der_niedrige_wert_warnt_auch_wenn_mittel_haelt(self):
        bericht = baue_bericht(
            werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.9, niedrig=1.05)
        )
        assert any("niedrigen Materialwert" in w for w in bericht.warnungen)

    def test_geschuetzte_zonen_erscheinen_als_auskunft(self):
        bericht = baue_bericht(
            werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.8, geschuetzt=1.4)
        )
        zeilen = {z.name: z for z in bericht.abschnitt("Festigkeit").zeilen}
        assert "1,400" in zeilen["in geschützten Zonen"].wert
        assert "kein Urteil" in zeilen["in geschützten Zonen"].anmerkung

    def test_ohne_vorschlag_sagt_der_abschnitt_dass_nicht_optimiert_wurde(self):
        """Ein Bericht, der "haelt" sagt, liest sich wie ein Ergebnis, auf das
        hin optimiert wurde. Ohne Bedingung im Lauf war es das nicht -- die
        Pruefung sagt dann nur, ob es ohne ihr Zutun haelt.
        """
        bericht = baue_bericht(werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.8))
        hinweis = bericht.abschnitt("Festigkeit").hinweis
        assert "nicht Teil der Optimierung" in hinweis

    def test_ohne_pruefung_bleibt_der_abschnitt_offen(self):
        festigkeit = baue_bericht().abschnitt("Festigkeit")
        assert festigkeit.offen
        assert "keine Festigkeitsprüfung" in festigkeit.hinweis


class TestAbschnittFestigkeitMitVorschlag:
    """Konzept, "Bericht": "... Zahl der Neuberechnungen mit geringerer
    Reduktion und die vorgeschlagene Reduktion."

    Das war der offene Punkt des Abschnitts, solange es die
    Volumen-Nachrechnung nicht gab.
    """

    def pruefung(self, mittel: float):
        return TestAbschnittFestigkeit().pruefung(mittel)

    def durchlauf(self, anteil: float, index: float, g: float | None = None):
        from strukturoptimierer.optimize.nachrechnung import Durchlauf

        return Durchlauf(
            volumenanteil=anteil,
            ergebnis=object(),
            pruefung=self.pruefung(index),
            auslastung=index,
            g_max=g,
            r=index,
        )

    def vorschlag(self, *durchlaeufe, grund: str = "Grund"):
        from strukturoptimierer.optimize.nachrechnung import Vorschlag

        return Vorschlag(tuple(durchlaeufe), grund)

    def test_die_zahl_der_neuberechnungen_steht_da(self):
        v = self.vorschlag(self.durchlauf(0.40, 1.2), self.durchlauf(0.44, 0.9))
        zeilen = {
            z.name: z
            for z in baue_bericht(
                werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(1.2), vorschlag=v
            )
            .abschnitt("Festigkeit")
            .zeilen
        }
        assert zeilen["Neuberechnungen"].wert == "1"

    def test_die_vorgeschlagene_reduktion_steht_da(self):
        """Nicht das Volumen, sondern die **Reduktion** -- das ist die
        Groesse, die der Nutzer eingegeben hat."""
        v = self.vorschlag(self.durchlauf(0.40, 1.2), self.durchlauf(0.44, 0.9))
        zeilen = {
            z.name: z
            for z in baue_bericht(
                werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(1.2), vorschlag=v
            )
            .abschnitt("Festigkeit")
            .zeilen
        }
        assert "56" in zeilen["vorgeschlagene Reduktion"].wert

    def test_jeder_durchlauf_wird_aufgefuehrt(self):
        """Damit der Nutzer den Weg sieht und nicht nur das Ziel."""
        v = self.vorschlag(
            self.durchlauf(0.40, 1.2), self.durchlauf(0.44, 1.05), self.durchlauf(0.49, 0.95)
        )
        text = als_html(
            baue_bericht(werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(1.2), vorschlag=v)
        )
        for anteil in ("60", "56", "51"):
            assert anteil in text

    def test_haelt_keiner_wird_das_gesagt_und_nicht_verschwiegen(self):
        v = self.vorschlag(self.durchlauf(0.40, 1.2), self.durchlauf(0.44, 1.1), grund="Schluss")
        bericht = baue_bericht(
            werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(1.2), vorschlag=v
        )
        zeilen = {z.name: z for z in bericht.abschnitt("Festigkeit").zeilen}
        assert "keine" in zeilen["vorgeschlagene Reduktion"].wert.lower()
        assert any("Schluss" in w for w in bericht.warnungen)

    def test_der_grund_steht_im_bericht(self):
        v = self.vorschlag(self.durchlauf(0.40, 0.9), grund="Der erste Lauf hält.")
        text = als_html(
            baue_bericht(werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.9), vorschlag=v)
        )
        assert "Der erste Lauf hält." in text

    def test_mit_vorschlag_faellt_der_satz_ueber_die_fehlende_bedingung_weg(self):
        """Sie fehlt dann nicht mehr. Stehen zu lassen waere falsch."""
        v = self.vorschlag(self.durchlauf(0.40, 0.9))
        hinweis = (
            baue_bericht(werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.9), vorschlag=v)
            .abschnitt("Festigkeit")
            .hinweis
        )
        assert "nicht Teil der Optimierung" not in hinweis

    def test_ein_verworfener_lauf_wird_berichtet(self):
        """Sonst sieht ein Lauf mit eingeschalteter Bedingung aus wie einer
        ohne -- und der Nutzer erfaehrt nicht, dass die Bedingung bei seinem
        Zielvolumen nicht einzuhalten war."""
        v = self.vorschlag(self.durchlauf(0.40, 1.2))
        bericht = baue_bericht(
            werkstoff=WERKSTOFF,
            festigkeitspruefung=self.pruefung(1.2),
            vorschlag=v,
            verworfenes_g=1.168,
        )
        zeilen = {z.name: z for z in bericht.abschnitt("Festigkeit").zeilen}
        assert "1,168" in zeilen["verworfener Lauf"].anmerkung
        assert any("verworfen" in w.lower() for w in bericht.warnungen)

    def test_ohne_verworfenen_lauf_fehlt_die_zeile(self):
        v = self.vorschlag(self.durchlauf(0.40, 0.9))
        zeilen = {
            z.name
            for z in baue_bericht(
                werkstoff=WERKSTOFF, festigkeitspruefung=self.pruefung(0.9), vorschlag=v
            )
            .abschnitt("Festigkeit")
            .zeilen
        }
        assert "verworfener Lauf" not in zeilen


class TestDuenneGeschuetztImBericht:
    def test_geschuetzte_stellen_stehen_getrennt_und_zaehlen_nicht(self):
        from strukturoptimierer.manufacturing import Duennebefund, DuenneStelle

        stelle = DuenneStelle(schicht=1, z_mm=0.2, flaeche_mm2=5.0, ort_mm=(0.0, 0.0, 0.2))
        befund = Duennebefund(
            stellen=(),
            schichten=4,
            schnitt_flaeche_mm2=1000.0,
            min_durchmesser_mm=3.0,
            mindestflaeche_mm2=0.48,
            stellen_geschuetzt=(stelle,),
        )
        bericht = baue_bericht(duennebefund=befund, mindestdurchmesser_mm=3.0)
        zeilen = {z.name: z for z in bericht.abschnitt("Fertigung").zeilen}
        assert zeilen["zu dünne Fläche"].wert == "0,00 %"
        assert zeilen["dünn, aber geschützt"].wert == "1"
        assert "nicht als Mangel" in zeilen["dünn, aber geschützt"].anmerkung


class TestAbdeckungImBericht:
    def test_der_abschnitt_zeigt_je_flaeche_den_anteil(self):
        from strukturoptimierer.postprocess.abdeckung import Abdeckung

        bericht = baue_bericht(
            abdeckung=[
                Abdeckung("Lager", "lager1", 200, 200),
                Abdeckung("Kraft", "kraft5", 100, 40),
            ]
        )
        zeilen = {z.name: z for z in bericht.abschnitt("Lager und Kräfte im Ergebnis").zeilen}
        assert zeilen["Lager 'lager1'"].wert == "100 %"
        assert zeilen["Kraft 'kraft5'"].wert == "40 %"
        assert "40 von 100" in zeilen["Kraft 'kraft5'"].anmerkung
        assert "frei" in zeilen["Kraft 'kraft5'"].anmerkung

    def test_ohne_angabe_ist_der_abschnitt_offen(self):
        bericht = baue_bericht()
        assert bericht.abschnitt("Lager und Kräfte im Ergebnis").offen

    def test_eine_volle_abdeckung_hat_keinen_freihinweis(self):
        from strukturoptimierer.postprocess.abdeckung import Abdeckung

        bericht = baue_bericht(abdeckung=[Abdeckung("Lager", "a", 10, 10)])
        z = bericht.abschnitt("Lager und Kräfte im Ergebnis").zeilen[0]
        assert "frei" not in z.anmerkung
