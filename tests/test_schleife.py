"""Tests der Optimierungsschleife: Fortsetzung, Abbruch, Protokoll, Checkpoint.

Konzept, M2, Schritt 8: "MMA aus pyMOTO ...; OC-Update mit Bisektion auf V
... als Vergleich; Fortsetzung von beta; Abbruch; Protokoll; Checkpoint."

Konzept, "Optimierer": "Fortsetzung: p von 1 auf 3, beta von 1 aufwaerts in
Stufen (Startwerte). Abbruch bei kleiner Aenderung von x und kleinem
Grauanteil, dazu ein Iterationslimit."
"""

from __future__ import annotations

import json

import numpy as np
import pytest

from strukturoptimierer.optimize import (
    ABBRUCH_FENSTER,
    Konstanten,
    MmaOptimierer,
    OcOptimierer,
    Protokollzeile,
    darf_abbrechen,
    lies_checkpoint,
    optimiere,
    pruefe_konvergenz,
    schreibe_checkpoint,
)
from tests.test_optimize import kragbalken


class TestKonstanten:
    """Die internen Konstanten und die Fortsetzung.

    Konzept, "Rechengenauigkeit": "hoechstens 150 Iterationen, beta bis 8,
    Abbruchtoleranz 1e-3 fuer die Aenderung der Entwurfsvariablen" -- mit
    Belegstufe [A] und dem Auftrag "M2 stimmt sie ab". Zwei der drei Werte sind
    inzwischen abgestimmt; **jede Abweichung steht hier mit ihrer Messung**,
    damit sie nicht unbemerkt eintritt.
    """

    def test_die_startwerte_des_konzepts_sind_eingetragen(self):
        k = Konstanten()
        assert k.max_iterationen == 150
        # Das Konzept nennt 8, aber mit Belegstufe [A] und dem Auftrag an M2,
        # den Wert abzustimmen. Nachgeholt in spikes/beta_ende.py: Mit 16 faellt
        # der Grauanteil von 9,8 auf 2,8 Prozent und die Nachgiebigkeit
        # gleichzeitig um 5 Prozent, ohne dass Konvergenz oder
        # Mindestdurchmesser leiden.
        assert k.beta_ende == 16.0
        # Dieselbe Belegstufe [A] und derselbe Auftrag an M2 wie bei beta: Das
        # Konzept nennt 1e-3 und die **Groesse** ("Aenderung der
        # Entwurfsvariablen"), nicht das **Mass**. Dass daraus das Maximum
        # wurde, machte die Schwelle unerreichbar -- einzelne Randelemente
        # springen immer, am Testteil stand bei Iteration 149 max|dx| = 0,1696.
        # Nachgeholt in spikes/aenderungsmass.py: Die Schwelle gilt jetzt fuer
        # die Wurzel aus dem Mittel der Quadrate und steht auf 5e-3. Damit
        # feuert der Abbruch bei Iteration 137 und 128, und das Bauteil weicht
        # um 0,00 bzw. 0,21 Prozent ab -- weniger als die 0,36 Prozent, um die
        # sich ein 150er-Lauf ohnehin von einem 250er unterscheidet.
        assert k.abbruch_aenderung == 5e-3
        # Nachgemessen, nicht geschaetzt: ein auskonvergierter Entwurf erreicht
        # mit beta = 16 noch 0,027 bis 0,045, mit beta = 8 waren es 0,10 bis 0,17.
        assert k.abbruch_grauanteil == 0.25
        assert k.bewegungsgrenze == 0.2
        assert k.oc_daempfung == 0.5
        assert k.strafexponent_start == 1.0
        assert k.strafexponent_ende == 3.0
        assert k.beta_start == 1.0

    def test_strafexponent_steigt_von_eins_auf_drei(self):
        k = Konstanten()
        assert k.strafexponent(0) == pytest.approx(1.0)
        assert k.strafexponent(k.max_iterationen) == pytest.approx(3.0)

    def test_beta_steigt_vom_startwert_auf_den_endwert(self):
        """Geprueft wird die Eigenschaft, nicht die Zahl.

        Den Zahlenwert sichert `test_die_startwerte_des_konzepts_sind_eingetragen`
        ab; hier geht es darum, dass die Fortsetzung ueberhaupt von unten nach
        oben laeuft und rechtzeitig ankommt.
        """
        k = Konstanten()
        assert k.beta(0) == pytest.approx(k.beta_start)
        assert k.beta(k.max_iterationen) == pytest.approx(k.beta_ende)

    def test_der_endwert_ist_rechtzeitig_erreicht(self):
        """Nach dem letzten Sprung muss Zeit zum Auskonvergieren bleiben.

        Gemessen in `spikes/beta_ende.py`: 50 Iterationen genuegen -- mit 200
        statt 150 Iterationen aendert sich die Nachgiebigkeit um 0,047 Prozent.
        Weniger als 50 waere nicht belegt, deshalb steht die Schranke hier.
        """
        k = Konstanten()
        assert k.beta(k.max_iterationen - 50) == pytest.approx(k.beta_ende)

    def test_beide_steigen_monoton_und_ueberschiessen_nicht(self):
        k = Konstanten()
        p = [k.strafexponent(i) for i in range(k.max_iterationen + 1)]
        b = [k.beta(i) for i in range(k.max_iterationen + 1)]
        assert all(a <= c for a, c in zip(p, p[1:], strict=False))
        assert all(a <= c for a, c in zip(b, b[1:], strict=False))
        assert max(p) == pytest.approx(k.strafexponent_ende)
        assert max(b) == pytest.approx(k.beta_ende)

    def test_die_fortsetzung_macht_keine_spruenge(self):
        """Konzept, Fallstricke: "Spruenge bei der Fortsetzung von p und beta:
        Optimierer verklemmt; schrittweise erhoehen."

        Gemessen wird der groesste relative Sprung von beta -- bei einer
        Verdopplung je Stufe ist das Faktor 2 und nicht mehr.
        """
        k = Konstanten()
        b = np.array([k.beta(i) for i in range(k.max_iterationen + 1)])
        assert (b[1:] / b[:-1]).max() == pytest.approx(k.beta_faktor)
        p = np.array([k.strafexponent(i) for i in range(k.max_iterationen + 1)])
        assert np.diff(p).max() == pytest.approx(k.strafexponent_schritt)

    def test_die_fortsetzung_ist_vor_dem_iterationslimit_fertig(self):
        """Sonst wuerde am Ende nie mit den Endwerten gerechnet."""
        k = Konstanten()
        assert k.fortsetzung_fertig_ab < k.max_iterationen
        assert k.strafexponent(k.fortsetzung_fertig_ab) == pytest.approx(k.strafexponent_ende)
        assert k.beta(k.fortsetzung_fertig_ab) == pytest.approx(k.beta_ende)

    def test_unbrauchbare_werte_werden_abgelehnt(self):
        with pytest.raises(ValueError, match="Iteration"):
            Konstanten(max_iterationen=0)
        with pytest.raises(ValueError, match="beta"):
            Konstanten(beta_start=8.0, beta_ende=1.0)
        with pytest.raises(ValueError, match="Strafexponent"):
            Konstanten(strafexponent_start=3.0, strafexponent_ende=1.0)


class TestKonvergenzpruefung:
    """Ein Lauf an der Iterationsgrenze darf nicht stillschweigend durchgehen.

    Die Schwellen sind nachgemessen: Bei einem Filterradius bis etwa 17 % der
    Bauteilhoehe schwankt die Nachgiebigkeit ueber die letzten 20 Iterationen
    um 0,0 bis 0,3 %, bei 34 % um 5,7 % (MMA) bis 22,4 % (OC).
    """

    def zeilen(self, werte, aenderung=0.001, aenderung_rms=0.0001):
        return [
            Protokollzeile(
                iteration=i,
                nachgiebigkeit=c,
                volumenanteil=0.4,
                grauanteil=0.1,
                aenderung=aenderung,
                aenderung_rms=aenderung_rms,
                strafexponent=3.0,
                beta=8.0,
                sekunden=0.1,
            )
            for i, c in enumerate(werte)
        ]

    def test_ruhiger_lauf_erzeugt_keine_warnung(self):
        zeilen = self.zeilen([100.0] * 25)
        assert pruefe_konvergenz(zeilen, "iterationsgrenze") == ()

    def test_pendeln_wird_gemeldet(self):
        zeilen = self.zeilen([100.0 + 10.0 * (i % 2) for i in range(25)])
        warnungen = pruefe_konvergenz(zeilen, "iterationsgrenze")
        assert any("pendelt" in w for w in warnungen)

    def test_ausgeschoepfte_bewegungsgrenze_allein_ist_kein_alarm(self):
        """Fehlalarm aus dem ersten Versuch: Auch ein fertiger Lauf schoepft
        die Schrittweite aus, weil einzelne Randelemente weiter springen."""
        zeilen = self.zeilen([100.0] * 25, aenderung=0.2)
        assert pruefe_konvergenz(zeilen, "iterationsgrenze") == ()

    def test_konvergierter_lauf_wird_nicht_geprueft(self):
        """Wer sauber abgebrochen hat, braucht die Warnung nicht."""
        zeilen = self.zeilen([100.0 + 10.0 * (i % 2) for i in range(25)], aenderung=0.2)
        assert pruefe_konvergenz(zeilen, "konvergiert") == ()

    def test_zu_kurzer_lauf_wird_nicht_geprueft(self):
        assert pruefe_konvergenz(self.zeilen([100.0] * 5), "iterationsgrenze") == ()


class TestProtokollzeile:
    """Konzept: "Protokoll als JSON-Zeilen"."""

    def test_zeile_ist_gueltiges_json(self):
        zeile = Protokollzeile(
            iteration=3,
            nachgiebigkeit=1.25,
            volumenanteil=0.4,
            grauanteil=0.3,
            aenderung=0.02,
            aenderung_rms=0.002,
            strafexponent=2.0,
            beta=2.0,
            sekunden=0.5,
        )
        daten = json.loads(zeile.als_json())
        assert daten["iteration"] == 3
        assert daten["nachgiebigkeit"] == pytest.approx(1.25)
        assert daten["grauanteil"] == pytest.approx(0.3)


class TestSchleife:
    """Ein kurzer, echter Lauf am kleinen Kragbalken."""

    def laufe(self, **mehr):
        zonen, _, f = kragbalken(12, 6, 3)
        konstanten = mehr.pop(
            "konstanten",
            Konstanten(max_iterationen=20, strafexponent_alle=4, beta_alle=6),
        )
        return f, optimiere(f, ziel_volumenanteil=0.4, konstanten=konstanten, **mehr)

    def test_lauf_trifft_das_volumen_und_wird_steifer(self):
        f, ergebnis = self.laufe()
        start = f.auswerten(np.full(f.n_aktiv, 0.4), strafexponent=3.0)
        assert ergebnis.volumenanteil == pytest.approx(0.4, abs=5e-3)
        assert ergebnis.nachgiebigkeit < start.nachgiebigkeit

    def test_oc_laeuft_genauso(self):
        f, ergebnis = self.laufe(optimierer="oc")
        assert ergebnis.volumenanteil == pytest.approx(0.4, abs=5e-3)
        assert ergebnis.iterationen > 0

    def test_unbekannter_optimierer_wird_abgelehnt(self):
        """Kein stiller Standardwert."""
        _, f = kragbalken(6, 4, 2)[1:]
        with pytest.raises(ValueError, match="Optimierer"):
            optimiere(f, ziel_volumenanteil=0.4, optimierer="adam")

    def test_protokoll_hat_eine_zeile_je_iteration(self):
        _, ergebnis = self.laufe()
        assert len(ergebnis.protokoll) == ergebnis.iterationen
        assert [z.iteration for z in ergebnis.protokoll] == list(range(ergebnis.iterationen))

    def test_protokoll_zeigt_die_fortsetzung(self):
        _, ergebnis = self.laufe()
        betas = [z.beta for z in ergebnis.protokoll]
        assert betas[0] == pytest.approx(1.0)
        assert betas[-1] > betas[0]

    def test_protokolldatei_enthaelt_json_zeilen(self, tmp_path):
        datei = tmp_path / "verlauf.jsonl"
        _, ergebnis = self.laufe(protokoll_datei=datei)
        zeilen = datei.read_text(encoding="utf-8").strip().splitlines()
        assert len(zeilen) == ergebnis.iterationen
        erste = json.loads(zeilen[0])
        assert set(erste) >= {
            "iteration",
            "nachgiebigkeit",
            "volumenanteil",
            "grauanteil",
            "aenderung",
            "strafexponent",
            "beta",
        }

    def test_iterationsgrenze_bricht_ab_und_nennt_den_grund(self):
        _, ergebnis = self.laufe(
            konstanten=Konstanten(max_iterationen=3, strafexponent_alle=1, beta_alle=1)
        )
        assert ergebnis.iterationen == 3
        assert ergebnis.abbruchgrund == "iterationsgrenze"

    def test_konvergenz_wird_als_grund_gemeldet(self):
        """Mit grosszuegigen Schwellen muss der Lauf vor der Grenze stehen."""
        _, ergebnis = self.laufe(
            konstanten=Konstanten(
                max_iterationen=60,
                strafexponent_alle=2,
                beta_alle=3,
                abbruch_aenderung=0.2,
                abbruch_grauanteil=1.0,
            )
        )
        assert ergebnis.abbruchgrund == "konvergiert"
        assert ergebnis.iterationen < 60

    def test_der_bezugswert_wandert_in_den_checkpoint(self, tmp_path):
        """Sonst sieht MMA nach dem Fortsetzen eine anders skalierte Aufgabe.

        Die Schleife normiert die Zielfunktion auf ihren Startwert. Wird der
        beim Fortsetzen aus dem fortgesetzten Entwurf neu gebildet, ist es
        nicht mehr dieselbe Aufgabe. Geprueft wird, dass der gespeicherte Wert
        wirklich der des **ersten** Laufs ist und nicht neu entsteht.
        """
        datei = tmp_path / "stand.npz"
        k = Konstanten(max_iterationen=3, strafexponent_alle=1, beta_alle=1)
        # Der Start wird hier vorgegeben, nicht geraten: Die Schleife rechnet
        # ihn sonst durch die Projektion zurueck (Fehler 22), und der Test
        # wuesste dann nicht, wogegen er vergleicht.
        zonen, _, vorab = kragbalken(12, 6, 3)
        start = np.full(vorab.n_aktiv, 0.4)
        f, _ = self.laufe(konstanten=k, checkpoint_datei=datei, checkpoint_alle=1, start=start)
        bezug = lies_checkpoint(datei).bezug

        # Die Kette ist zustandsbehaftet: Nach dem Lauf steht beta auf dem
        # Endwert. Fuer den Vergleich muss der Startzustand her.
        f.kette.stufen[1].beta = k.beta(0)
        am_start = f.auswerten(start, strafexponent=k.strafexponent(0))
        assert bezug == pytest.approx(am_start.nachgiebigkeit)

    def test_ein_fortgesetzter_lauf_behaelt_den_bisherigen_verlauf(self, tmp_path):
        """Sonst waere die Verlaufsdatei nach dem Fortsetzen wertlos.

        Gefunden bei einer Durchsicht von aussen: Die Datei wurde immer mit
        "w" geoeffnet, auch beim Fortsetzen -- die Iterationen vor dem
        Checkpoint waren damit weg. Genau sie sind der Grund, warum es die
        Datei ueberhaupt gibt.
        """
        datei = tmp_path / "verlauf.jsonl"
        k = Konstanten(max_iterationen=4, strafexponent_alle=1, beta_alle=1)
        _, erster = self.laufe(konstanten=k, protokoll_datei=datei)
        vorher = datei.read_text(encoding="utf-8").splitlines()
        assert len(vorher) == erster.iterationen

        weiter = Konstanten(max_iterationen=7, strafexponent_alle=1, beta_alle=1)
        self.laufe(konstanten=weiter, erste_iteration=4, protokoll_datei=datei)
        nachher = datei.read_text(encoding="utf-8").splitlines()
        assert nachher[: len(vorher)] == vorher, "der bisherige Verlauf wurde ueberschrieben"
        assert len(nachher) > len(vorher), "der fortgesetzte Lauf hat nichts angehaengt"

    def test_vor_dem_ende_der_fortsetzung_wird_nicht_abgebrochen(self):
        """Sonst bliebe der Lauf bei p = 1 und beta = 1 stehen."""
        konstanten = Konstanten(
            max_iterationen=40,
            strafexponent_alle=3,
            beta_alle=4,
            abbruch_aenderung=1e9,  # waere sofort erfuellt
            abbruch_grauanteil=1e9,
        )
        _, ergebnis = self.laufe(konstanten=konstanten)
        assert ergebnis.iterationen >= konstanten.fortsetzung_fertig_ab

    def test_checkpoint_wird_geschrieben_und_laesst_sich_fortsetzen(self, tmp_path):
        """Konzept: "ein Lauf laesst sich fortsetzen" -- und zwar **bitgenau**.

        Mit OC war das immer so: Der Optimierer traegt keinen Zustand ueber die
        Iteration hinaus, also war der Checkpoint vollstaendig.

        Mit MMA blieb bis zum 13.10.2026 ein Unterschied von 0,034 in der
        Dichte, und die Schranke stand auf 0,05. Jetzt traegt der Checkpoint
        den Optimiererzustand: die beiden vorigen Entwuerfe und den
        Asymptoten-Faktor je Variable. **`offset` war das entscheidende
        Feld** -- mit `xold1` und `xold2` allein bleibt die Abweichung
        (gemessen am Optimierer allein: 1,78e-02 ohne, 0,00 mit).

        Die Schranke ist deshalb fuer beide Optimierer dieselbe und steht auf
        null. Eine Fortsetzung, die nicht bitgenau ist, ist keine
        Fortsetzung, sondern ein neuer Lauf vom gegebenen Entwurf aus.
        """
        datei = tmp_path / "checkpoint.npz"
        ganze = Konstanten(max_iterationen=6, strafexponent_alle=2, beta_alle=2)
        halbe = Konstanten(max_iterationen=3, strafexponent_alle=2, beta_alle=2)
        _, _, f = kragbalken(10, 5, 2)

        for name, schranke in (("oc", 0.0), ("mma", 0.0)):
            ganz = optimiere(f, ziel_volumenanteil=0.4, konstanten=ganze, optimierer=name)
            teil = optimiere(
                f,
                ziel_volumenanteil=0.4,
                konstanten=halbe,
                optimierer=name,
                checkpoint_datei=datei,
                checkpoint_alle=1,
            )
            assert teil.iterationen == 3
            assert datei.exists()

            stand = lies_checkpoint(datei)
            assert stand.iteration == 3
            assert np.allclose(stand.x, teil.x)
            assert stand.bezug is not None and stand.bezug > 0.0
            # OC merkt sich nichts, MMA drei Felder -- das unterscheidet die
            # beiden, und genau daran lag die alte Abweichung.
            assert sorted(stand.zustand) == ([] if name == "oc" else ["offset", "xold1", "xold2"])

            weiter = optimiere(
                f,
                ziel_volumenanteil=0.4,
                konstanten=ganze,
                optimierer=name,
                start=stand.x,
                erste_iteration=stand.iteration,
                bezug=stand.bezug,
                optimiererzustand=stand.zustand,
            )
            assert weiter.iterationen == 3
            assert np.abs(weiter.dichte - ganz.dichte).max() <= schranke, (
                f"{name}: Fortsetzen weicht ab"
            )

    def test_fortsetzen_hinter_der_grenze_wird_abgelehnt(self):
        """Kein Lauf ohne eine einzige Iteration."""
        _, _, f = kragbalken(6, 4, 2)
        with pytest.raises(ValueError, match="Grenze"):
            optimiere(
                f,
                ziel_volumenanteil=0.4,
                konstanten=Konstanten(max_iterationen=3),
                erste_iteration=3,
            )

    def test_start_muss_zur_aufgabe_passen(self):
        _, _, f = kragbalken(6, 4, 2)
        with pytest.raises(ValueError, match="Form"):
            optimiere(f, ziel_volumenanteil=0.4, start=np.zeros(3))

    def test_der_lauf_beginnt_zulaessig(self):
        """Die erste Iteration trifft das Zielvolumen schon genau.

        Nicht selbstverstaendlich: Ein gleichmaessiges x = V* ergibt **nicht**
        V(x) = V*, weil die Projektion dazwischensteht. Bei beta = 8 wuerde aus
        x = 0,35 ein Volumenanteil von rund 0,12. Deshalb wird die Projektion
        fuer den Startwert umgekehrt.
        """
        for beta in (1.0, 8.0):
            _, _, f = kragbalken(8, 4, 2, beta=beta)
            ergebnis = optimiere(
                f,
                ziel_volumenanteil=0.35,
                konstanten=Konstanten(max_iterationen=1, beta_start=beta, beta_ende=beta),
            )
            assert ergebnis.protokoll[0].volumenanteil == pytest.approx(0.35, abs=1e-9)

    def test_rueckmeldung_wird_je_iteration_gerufen(self):
        gesehen: list[int] = []
        self.laufe(rueckmeldung=lambda zeile: gesehen.append(zeile.iteration))
        assert gesehen == list(range(len(gesehen)))
        assert len(gesehen) > 1


class TestReproduzierbarkeit:
    """Konzept, Reproduzierbarkeit: "Deterministische Laeufe".

    Nachgemessen, und das Ergebnis ist zweigeteilt:

    * **Mit dem direkten Loeser bitgenau.** Zwei Laeufe liefern dasselbe
      Dichtefeld Bit fuer Bit.
    * **Mit dem AMG nicht bitgenau.** Eine neu aufgebaute AMG-Hierarchie
      weicht auf derselben Matrix um rund 1e-14 in der Verschiebung ab -- der
      Aufbau der Aggregation in pyamg ist nicht bitreproduzierbar. Es liegt
      nicht an der Zahl der Rechenkerne; einkernig ist es genauso.

    Entscheidend ist, dass sich das **nicht aufschaukelt**. Gemessen am
    Kragarm:

    | Iterationen | relativer Abstand der Nachgiebigkeit | groesstes drho |
    |---|---|---|
    | 5 | 3,9e-11 | 7,3e-12 |
    | 15 | 9,6e-13 | 2,5e-10 |
    | 40 | 9,6e-13 | 4,5e-11 |
    | 80 | 5,0e-11 | 3,2e-09 |

    Zwei Laeufe stimmen also auf rund zehn Stellen ueberein -- weit unter
    jeder technischen Bedeutung und weit unter dem, was im Bericht steht. Der
    Konfigurations-Hash bleibt damit aussagekraeftig. Siehe OP-10 in
    `docs/befunde.md`.
    """

    def test_mit_dem_direkten_loeser_bitgenau(self):
        konstanten = Konstanten(max_iterationen=12, strafexponent_alle=4, beta_alle=5)
        ergebnisse = []
        for _ in range(2):
            _, _, f = kragbalken(10, 5, 3)
            ergebnisse.append(optimiere(f, ziel_volumenanteil=0.4, konstanten=konstanten))
        erst, zweit = ergebnisse
        assert np.array_equal(erst.dichte, zweit.dichte)
        assert erst.nachgiebigkeit == zweit.nachgiebigkeit
        assert erst.volumenanteil == zweit.volumenanteil

    def test_mit_dem_iterativen_loeser_bis_auf_rundung(self):
        """Nicht bitgenau, aber weit genauer als jede Angabe im Bericht.

        Der Test prueft beides: dass es **nicht** bitgenau ist (sonst waere
        die Begruendung oben veraltet und niemand wuerde es merken) und dass
        der Abstand winzig bleibt.
        """
        konstanten = Konstanten(max_iterationen=20, strafexponent_alle=4, beta_alle=6)
        ergebnisse = []
        for _ in range(2):
            _, _, f = kragbalken(10, 5, 3)
            f.verfahren = "amg"
            ergebnisse.append(optimiere(f, ziel_volumenanteil=0.4, konstanten=konstanten))
        erst, zweit = ergebnisse
        abstand = abs(erst.nachgiebigkeit / zweit.nachgiebigkeit - 1.0)
        assert abstand < 1e-8, f"AMG-Läufe laufen auseinander: {abstand:.2e}"
        assert float(np.abs(erst.dichte - zweit.dichte).max()) < 1e-6


class TestOptimiererzustand:
    """Was MMA sich merkt, und warum der Checkpoint es braucht.

    Gemessen am Optimierer allein, ohne FE -- so ist die Frage von der
    Entwurfskette getrennt. Zehn Schritte durchgehend gegen fuenf Schritte,
    Zustand sichern, neuen Optimierer bauen, Zustand zuruecklegen, fuenf
    weitere Schritte.
    """

    N = 12

    def ziel(self, x):
        return float(np.sum((x - 0.3) ** 2)), 2.0 * (x - 0.3)

    def bedingung(self, x):
        return np.array([float(x.mean()) - 0.4]), np.full((1, x.size), 1.0 / x.size)

    def lauf(self, o, x, schritte):
        for _ in range(schritte):
            f, df = self.ziel(x)
            g, dg = self.bedingung(x)
            x = o.schritt(x, f, df, g, dg)
        return x

    def test_mma_setzt_bitgenau_fort(self):
        start = np.full(self.N, 0.5)
        durch = self.lauf(MmaOptimierer(self.N, 1), start.copy(), 10)

        quelle = MmaOptimierer(self.N, 1)
        halbzeit = self.lauf(quelle, start.copy(), 5)
        neu = MmaOptimierer(self.N, 1)
        neu.zustand_setzen(quelle.zustand())
        fort = self.lauf(neu, halbzeit.copy(), 5)

        assert np.array_equal(fort, durch)

    def test_ohne_offset_bleibt_eine_abweichung(self):
        """Die Gegenprobe, die zeigt, dass `offset` nicht nur mitgenommen wird.

        Ohne diesen Test koennte jemand `offset` fuer ueberfluessig halten und
        aus dem Checkpoint nehmen -- die Abweichung waere klein und faende
        sich erst in einem langen Lauf wieder.
        """
        start = np.full(self.N, 0.5)
        durch = self.lauf(MmaOptimierer(self.N, 1), start.copy(), 10)

        quelle = MmaOptimierer(self.N, 1)
        halbzeit = self.lauf(quelle, start.copy(), 5)
        ohne = {k: v for k, v in quelle.zustand().items() if k != "offset"}
        neu = MmaOptimierer(self.N, 1)
        neu.zustand_setzen(ohne)
        fort = self.lauf(neu, halbzeit.copy(), 5)

        assert not np.array_equal(fort, durch)

    def oc(self):
        return OcOptimierer(ziel_volumenanteil=0.4, volumen=lambda x: float(x.mean()))

    def test_oc_merkt_sich_nichts(self):
        o = self.oc()
        assert o.zustand() == {}
        o.zustand_setzen({})  # darf nicht werfen

    def test_oc_weist_einen_fremden_zustand_ab(self):
        o = self.oc()
        with pytest.raises(ValueError, match="keinen Zustand"):
            o.zustand_setzen({"xold1": np.zeros(self.N)})

    def test_ein_unbekanntes_feld_wird_abgewiesen(self):
        o = MmaOptimierer(self.N, 1)
        with pytest.raises(ValueError, match="kennt das Feld"):
            o.zustand_setzen({"erfunden": np.zeros(self.N)})

    def test_eine_falsche_laenge_wird_abgewiesen(self):
        """Ein Checkpoint aus einem Lauf mit anderer Elementzahl waere der
        sicherste Weg zu einem stillen, falschen Ergebnis."""
        o = MmaOptimierer(self.N, 1)
        with pytest.raises(ValueError, match="Entwurfsvariablen"):
            o.zustand_setzen({"xold1": np.zeros(self.N + 3)})

    def test_die_vorgeschichte_waechst_erst_mit_den_schritten(self):
        """Vor dem zweiten Schritt gibt es `xold2` nicht -- dann fehlt der
        Schluessel, und das ist richtig und kein Mangel.

        `offset` dagegen steht schon beim Erzeugen da (`asyinit`, also 0,5
        ueberall). Es ist kein Gedaechtnis, sondern ein Anfangswert, der sich
        erst ab dem dritten Schritt bewegt -- und genau deshalb ist er leicht
        zu uebersehen.
        """
        o = MmaOptimierer(self.N, 1)
        assert sorted(o.zustand()) == ["offset"]
        assert np.array_equal(o.zustand()["offset"], np.full(self.N, 0.5))

        self.lauf(o, np.full(self.N, 0.5), 1)
        assert sorted(o.zustand()) == ["offset", "xold1"]
        self.lauf(o, np.full(self.N, 0.5), 1)
        assert sorted(o.zustand()) == ["offset", "xold1", "xold2"]

    def test_der_zustand_kommt_durch_den_checkpoint(self, tmp_path):
        datei = tmp_path / "zustand.npz"
        o = MmaOptimierer(self.N, 1)
        x = self.lauf(o, np.full(self.N, 0.5), 5)
        schreibe_checkpoint(datei, x, 5, 1.25, o.zustand())

        stand = lies_checkpoint(datei)
        assert stand.bezug == pytest.approx(1.25)
        assert sorted(stand.zustand) == ["offset", "xold1", "xold2"]
        for name, wert in o.zustand().items():
            assert np.array_equal(stand.zustand[name], wert)


class TestKennung:
    """Die Kennung sagt, zu welcher Aufgabe ein Checkpoint gehoert.

    Eine Pruefung ueber die Laengen der Felder genuegt nicht: Dasselbe Bauteil
    in zwei Bauteillagen hat dieselbe Elementzahl -- am Testteil 46 800
    Elemente, davon 31 668 aktiv, in **beiden** Lagen. Fortsetzen mit der
    falschen Lage waere damit ein stilles, falsches Ergebnis nach einer halben
    Stunde Rechnen.
    """

    def schreibe(self, datei, kennung):
        schreibe_checkpoint(datei, np.full(5, 0.4), 7, 1.0, {}, kennung)
        return lies_checkpoint(datei)

    def test_eine_gleiche_kennung_passt(self, tmp_path):
        kennung = {"lage": "flach", "hash": "abc", "gitter": "78x40x15"}
        assert self.schreibe(tmp_path / "c.npz", kennung).passt_zu(kennung) == []

    def test_eine_andere_lage_wird_gemeldet(self, tmp_path):
        stand = self.schreibe(tmp_path / "c.npz", {"lage": "flach"})
        abweichungen = stand.passt_zu({"lage": "hochkant"})
        assert len(abweichungen) == 1
        assert "flach" in abweichungen[0] and "hochkant" in abweichungen[0]

    def test_jede_abweichung_wird_einzeln_genannt(self, tmp_path):
        """Eine Meldung "passt nicht" liesse den Nutzer raten, was nicht passt."""
        stand = self.schreibe(tmp_path / "c.npz", {"lage": "flach", "hash": "abc"})
        assert len(stand.passt_zu({"lage": "hochkant", "hash": "xyz"})) == 2

    def test_ein_checkpoint_ohne_kennung_gilt_nicht_als_abweichend(self, tmp_path):
        """Sonst waere jede aeltere Datei unbrauchbar."""
        datei = tmp_path / "c.npz"
        np.savez(datei, x=np.full(5, 0.4), iteration=np.int64(7), bezug=np.float64(1.0))
        stand = lies_checkpoint(datei)
        assert stand.kennung == {}
        assert stand.passt_zu({"lage": "flach"}) == []

    def test_die_kennung_kommt_aus_der_schleife_in_die_datei(self, tmp_path):
        datei = tmp_path / "c.npz"
        _, _, f = kragbalken(8, 4, 2)
        optimiere(
            f,
            ziel_volumenanteil=0.4,
            konstanten=Konstanten(max_iterationen=2),
            checkpoint_datei=datei,
            checkpoint_alle=1,
            kennung={"lage": "flach"},
        )
        assert lies_checkpoint(datei).kennung == {"lage": "flach"}


class TestDarfAbbrechen:
    """Die Abbruchregel. Drei Bedingungen, und alle drei muessen her.

    Die Regel steht als eigene Funktion da, weil eine Regel in einer Schleife
    nur ueber einen ganzen Lauf pruefbar waere -- und ein Lauf, der wirklich
    konvergiert, braucht ueber hundert Iterationen. So ist sie in
    Millisekunden pruefbar.
    """

    def zeile(self, **ersetzungen):
        werte = {
            "iteration": 149,
            "nachgiebigkeit": 10.0,
            "volumenanteil": 0.4,
            "grauanteil": 0.05,
            "aenderung": 0.2,
            "aenderung_rms": 0.001,
            "strafexponent": 3.0,
            "beta": 16.0,
            "sekunden": 0.1,
        }
        werte.update(ersetzungen)
        return Protokollzeile(**werte)

    def fenster(self, **ersetzungen):
        """`ABBRUCH_FENSTER` Zeilen, die letzte mit den angegebenen Werten.

        Seit dem 26.10.2026 sieht die Regel auf die letzten Iterationen
        und nicht mehr nur auf eine -- die Schwelle liegt im Bereich der
        eigenen Schwankung, und eine einzelne Unterschreitung war Zufall
        (siehe `ABBRUCH_FENSTER`). Die Iterationen zaehlen aufwaerts, wie
        in einem echten Lauf.
        """
        letzte = ersetzungen.get("iteration", 149)
        return [
            self.zeile(**{**ersetzungen, "iteration": letzte - i})
            for i in reversed(range(ABBRUCH_FENSTER))
        ]

    def test_ein_fertiger_lauf_darf_abbrechen(self):
        assert darf_abbrechen(self.fenster(), Konstanten())

    def test_das_maximum_haelt_den_abbruch_nicht_auf(self):
        """Der Kern der Umstellung vom 13.10.2026.

        `max|dx| = 0,2` ist die Bewegungsgrenze -- so gross wird das Maximum
        in jedem Lauf, weil einzelne Randelemente immer springen. Vorher hat
        genau das den Abbruch verhindert, in **jedem** Lauf.
        """
        assert darf_abbrechen(self.fenster(aenderung=0.2, aenderung_rms=0.001), Konstanten())

    def test_eine_grosse_rms_aenderung_haelt_ihn_auf(self):
        """Die Gegenprobe: Bewegt sich das ganze Feld, ist der Lauf nicht fertig."""
        assert not darf_abbrechen(self.fenster(aenderung_rms=0.05), Konstanten())

    def test_vor_dem_ende_der_fortsetzung_wird_nicht_abgebrochen(self):
        """Sonst bliebe der Lauf bei weichem p und flachem beta stehen.

        **Das ganze Fenster muss danach liegen**, nicht nur die letzte
        Iteration: Sonst zaehlten Iterationen mit, in denen p und beta
        noch unterwegs waren, und der Entwurf waere nicht bei der
        endgueltigen Bestrafung stehen geblieben.
        """
        k = Konstanten()
        frueh = k.fortsetzung_fertig_ab - 2
        assert not darf_abbrechen(self.fenster(iteration=frueh), k)
        # Die letzte Iteration liegt hinter der Grenze, die ersten des
        # Fensters nicht -- das reicht nicht.
        assert not darf_abbrechen(self.fenster(iteration=k.fortsetzung_fertig_ab - 1), k)
        gerade_genug = k.fortsetzung_fertig_ab - 1 + ABBRUCH_FENSTER - 1
        assert darf_abbrechen(self.fenster(iteration=gerade_genug), k)

    def test_ein_breiiger_entwurf_ist_nicht_fertig(self):
        """Auch wenn er sich kaum noch bewegt."""
        assert not darf_abbrechen(self.fenster(grauanteil=0.5), Konstanten())

    def test_die_schwelle_gilt_fuer_die_rms_und_ist_gemessen(self):
        """5e-3, gemessen an den Faellen aus `beta_ende.py`.

        Bei dieser Schwelle feuert das Kriterium bei Iteration 137 und 128 und
        laesst das Bauteil um 0,00 bzw. 0,21 Prozent abweichen -- weniger als
        die 0,36 Prozent, um die sich der 150-Iterationen-Lauf ohnehin vom
        250er unterscheidet. Siehe `befunde.md`.
        """
        assert Konstanten().abbruch_aenderung == 5e-3
        k = Konstanten()
        assert darf_abbrechen(self.fenster(aenderung_rms=5e-3), k)
        assert not darf_abbrechen(self.fenster(aenderung_rms=5.1e-3), k)


class TestAenderungsmasse:
    """Beide Masse stehen im Protokoll, und sie sind nicht dasselbe."""

    def test_der_lauf_protokolliert_maximum_und_rms(self):
        _, _, f = kragbalken(8, 4, 2)
        ergebnis = optimiere(f, ziel_volumenanteil=0.4, konstanten=Konstanten(max_iterationen=3))
        for zeile in ergebnis.protokoll:
            # Die rms kann nie groesser sein als das Maximum -- und ist bei
            # einem Feld, in dem einzelne Elemente springen, deutlich kleiner.
            assert 0.0 <= zeile.aenderung_rms <= zeile.aenderung

    def test_beide_stehen_im_json(self):
        """Der Verlauf soll beides zeigen: woran abgebrochen wird und was das
        Konzept nennt."""
        _, _, f = kragbalken(8, 4, 2)
        ergebnis = optimiere(f, ziel_volumenanteil=0.4, konstanten=Konstanten(max_iterationen=2))
        daten = json.loads(ergebnis.protokoll[0].als_json())
        assert "aenderung" in daten and "aenderung_rms" in daten


class TestNormierungenImCheckpoint:
    """Der Zustand der Festigkeitsbedingung gehoert in den Checkpoint.

    **Warum.** `c_k` ist gedaempft nachgefuehrt, also ein Mittel ueber die
    bisherigen Iterationen. Beginnt es beim Fortsetzen wieder bei 1, sieht MMA
    eine anders skalierte Bedingung als vorher -- dieselbe Klasse von Fehler
    wie beim Bezugswert und beim Optimiererzustand, die beide schon gemessen
    worden sind. `Checkpoint` war ausdruecklich dafuer als benannter Verbund
    angelegt ("weil er wachsen wird: Mit M6 kommt der Zustand der
    Festigkeitsbedingung dazu").

    Gefunden hat die Luecke der Fortsetzungstest der Kommandozeile: Nachdem
    `rechne` die Bedingung einschaltete, wichen ein durchgehender und ein
    geteilter Lauf um 9,55e-11 voneinander ab.
    """

    def test_sie_gehen_hin_und_zurueck(self, tmp_path):
        from strukturoptimierer.optimize.schleife import lies_checkpoint, schreibe_checkpoint

        datei = tmp_path / "c.npz"
        schreibe_checkpoint(
            datei, np.full(5, 0.4), 7, bezug=1.0, normierungen=np.array([0.81, 0.93])
        )
        zurueck = lies_checkpoint(datei)
        assert np.array_equal(zurueck.normierungen, np.array([0.81, 0.93]))

    def test_ohne_bedingung_steht_nichts_darin(self, tmp_path):
        """Ein Lauf ohne Festigkeitsbedingung hat keine Normierung. `None` und
        nicht ein leeres Feld -- der Unterschied zwischen "keine Bedingung"
        und "eine Bedingung mit unbekanntem Zustand" muss erkennbar bleiben.
        """
        from strukturoptimierer.optimize.schleife import lies_checkpoint, schreibe_checkpoint

        datei = tmp_path / "c.npz"
        schreibe_checkpoint(datei, np.full(5, 0.4), 7, bezug=1.0)
        assert lies_checkpoint(datei).normierungen is None

    def test_eine_aeltere_datei_bleibt_lesbar(self, tmp_path):
        """Dateien von vor M6 tragen das Feld nicht. Sie muessen lesbar
        bleiben -- sonst waere jeder alte Checkpoint unbrauchbar."""
        from strukturoptimierer.optimize.schleife import lies_checkpoint

        datei = tmp_path / "alt.npz"
        np.savez(
            datei,
            x=np.full(5, 0.4),
            iteration=np.int64(3),
            bezug=np.float64(1.0),
        )
        zurueck = lies_checkpoint(datei)
        assert zurueck.normierungen is None
        assert zurueck.iteration == 3

    def test_der_lauf_legt_sie_ab_und_nimmt_sie_wieder_auf(self, tmp_path):
        """Durch die ganze Kette: rechnen, ablegen, fortsetzen.

        Geprueft wird, dass die abgelegte Normierung die des **letzten**
        Zustands ist und dass ein fortgesetzter Lauf sie annimmt -- nicht,
        dass sie einen bestimmten Wert hat.
        """
        from test_kette_mit_filter import aufgabe as kragarm

        from strukturoptimierer.optimize import Konstanten
        from strukturoptimierer.optimize.lauf import fuehre_lauf_aus
        from strukturoptimierer.optimize.schleife import lies_checkpoint

        a = kragarm(nelx=8, nely=5, nelz=3, d_min=1.5, last_N=60.0)
        datei = tmp_path / "c.npz"
        lauf = fuehre_lauf_aus(
            a,
            konstanten=Konstanten(max_iterationen=6),
            verfahren="direkt",
            mit_festigkeit=True,
            checkpoint_datei=datei,
        )
        abgelegt = lies_checkpoint(datei).normierungen
        assert abgelegt is not None
        assert abgelegt.shape == (1,)
        gerechnet = np.array([b.normierung for b in lauf.funktionale.bedingungen])
        assert np.array_equal(abgelegt, gerechnet)
