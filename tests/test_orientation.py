"""Tests zur Druckausrichtung aus Nutzerflaechen (M7).

Konzept, "Zusatzfunktion: Druckausrichtung aus Nutzerflaechen":

* "Das Programm waehlt nie eine Richtung, die der Nutzer nicht genannt hat;
  bei nur einer Richtung laeuft keine Kurzrechnung."
* "Je Ausrichtung wird das Modell neu voxelisiert (grob) und einmal linear
  gerechnet, am vollen Bauraum mit den orthotropen Materialwerten. Bewertet
  wird der Versagensindex der Zwischenschicht (Normal- und Schubanteil):
  Anteil des belasteten Volumens ueber einem Schwellwert und ein aggregierter
  Wert statt des Maximums, weil das Maximum an Lasteinleitungen vom Netz
  abhaengt."
* "Zusatzkriterien ohne Gewichte, der Reihe nach: Liegen Kandidaten beim
  Zwischenschicht-Index innerhalb von 10 % des besten, entscheidet der
  Stuetzbedarf ..., danach die Groesse der Bettflaeche."
* "Aggregiert wird mit dem P-Mittel (p = 8), also (Mittelwert von f^p)^(1/p),
  ueber alle Elemente ausserhalb der Lasteinleitungszonen, damit verschiedene
  Elementzahlen je Ausrichtung vergleichbar bleiben."

**Was hier geprueft wird und was nicht.** Die Rangfolge, das P-Mittel und der
Zwischenschicht-Index sind reine Rechnungen und werden hier gegen Hand- und
Grenzfallwerte gehalten. Die Pflichttests, die eine FE-Loesung brauchen --
Spiegelsymmetrie und Zugstab --, stehen weiter unten und rechnen wirklich,
aber an gestellten Quadern statt an einer STEP-Datei.
"""

from __future__ import annotations

import math

import numpy as np
import pytest
from test_festigkeitspruefung import PLA_FEST

from strukturoptimierer.config.lesen import mitgelieferte_profile  # noqa: E402
from strukturoptimierer.manufacturing.orientation import (
    P_MITTEL,
    SCHWELLE,
    Ausrichtungsbefund,
    p_mittel,
    rangfolge,
    zwischenschichtindex,
)


def befund(
    name: str,
    zwischenschicht: float,
    stuetzbedarf: float = 0.0,
    bettflaeche_mm2: float = 100.0,
) -> Ausrichtungsbefund:
    return Ausrichtungsbefund(
        name=name,
        zwischenschicht=zwischenschicht,
        anteil_ueber_schwelle=0.0,
        stuetzbedarf=stuetzbedarf,
        bettflaeche_mm2=bettflaeche_mm2,
        bewertete_elemente=100,
    )


class TestDasPMittel:
    """`(Mittelwert von f^p)^(1/p)` -- **Mittel**, nicht Norm."""

    def test_ein_konstantes_feld_ergibt_seinen_wert(self):
        """Das ist der Unterschied zur P-Norm der Festigkeitsbedingung: Die
        waechst mit der Elementzahl, das P-Mittel nicht. Genau deshalb steht
        im Konzept 'damit verschiedene Elementzahlen je Ausrichtung
        vergleichbar bleiben'."""
        for n in (1, 10, 1000):
            assert p_mittel(np.full(n, 0.3)) == pytest.approx(0.3)

    def test_es_liegt_zwischen_mittel_und_maximum(self):
        werte = np.array([0.1, 0.2, 0.9])
        assert werte.mean() < p_mittel(werte) < werte.max()

    def test_mit_wachsendem_p_waechst_es_zum_maximum_hin(self):
        werte = np.array([0.1, 0.2, 0.9])
        assert p_mittel(werte, p=2) < p_mittel(werte, p=8) < p_mittel(werte, p=64)
        assert p_mittel(werte, p=64) < werte.max()

    @pytest.mark.parametrize("n", [3, 100, 10_000])
    @pytest.mark.parametrize("p", [2, 8, 64])
    def test_eine_einzelne_spitze_wird_um_n_hoch_minus_eins_durch_p_gedaempft(self, n: int, p: int):
        """**Das Gesetz, und es hat Folgen.** Liegt die ganze Belastung in
        einem Element von n, ist das P-Mittel exakt `max * n^(-1/p)`:

            (1/n * max^p)^(1/p) = max * n^(-1/p)

        Mein erster Test hier verlangte, das P-Mittel liege bei p = 200 auf
        ein Promille am Maximum. Es liegt bei 0,8951 statt 0,9 -- nicht weil
        die Rechnung falsch ist, sondern weil `(1/3)^(1/200)` nun einmal
        0,9945 ist. Geprueft wird deshalb das geschlossene Gesetz und nicht
        eine gelockerte Schranke.

        Die Folge steht in `befunde.md`: Bei 10 000 Elementen und p = 8 meldet
        das P-Mittel fuer eine einzelne Spitze nur 32 Prozent ihres Werts, und
        **zwei Ausrichtungen mit verschieden vielen Elementen werden dadurch
        verschieden stark gedaempft**.
        """
        werte = np.zeros(n)
        werte[0] = 0.9
        assert p_mittel(werte, p=p) == pytest.approx(0.9 * n ** (-1.0 / p))

    def test_das_konzept_nennt_acht(self):
        assert P_MITTEL == 8

    def test_ein_leeres_feld_wird_gemeldet(self):
        """Dann lag jedes Element in einer Lasteinleitungszone, und es gibt
        nichts zu bewerten -- das ist eine Auskunft, kein Mittelwert von
        nichts."""
        with pytest.raises(ValueError, match="kein Element"):
            p_mittel(np.array([]))


class TestDerZwischenschichtindex:
    """Nur Normal- und Schubanteil quer zur Schicht, nicht alle fuenf Moden."""

    def spannung(self, **komponenten) -> np.ndarray:
        s = np.zeros((1, 6))
        for name, wert in komponenten.items():
            s[0, ("xx", "yy", "zz", "yz", "xz", "xy").index(name)] = wert
        return s

    def test_zug_quer_zur_schicht_zaehlt(self):
        s = self.spannung(zz=10.0)
        assert zwischenschichtindex(s, PLA_FEST)[0] == pytest.approx(10.0 / PLA_FEST.Zt_MPa)

    def test_schub_quer_zur_schicht_zaehlt(self):
        """`sqrt(txz^2 + tyz^2) / S`."""
        s = self.spannung(xz=3.0, yz=4.0)
        assert zwischenschichtindex(s, PLA_FEST)[0] == pytest.approx(5.0 / PLA_FEST.S_MPa)

    def test_zug_in_der_schichtebene_zaehlt_nicht(self):
        """Er ist eine andere Mode. Das Konzept nennt fuer die Ausrichtung
        ausdruecklich nur 'sigma_zz+/Z_t und Schub/S' -- die Schichtebene ist
        gerade die Richtung, in der FDM stark ist."""
        s = self.spannung(xx=40.0)
        assert zwischenschichtindex(s, PLA_FEST)[0] == pytest.approx(0.0)

    def test_druck_quer_zur_schicht_zaehlt_nicht(self):
        """Das Konzept nennt den **positiven** Anteil. Druck quer zur Schicht
        presst die Lagen zusammen, statt sie zu trennen."""
        s = self.spannung(zz=-10.0)
        assert zwischenschichtindex(s, PLA_FEST)[0] == pytest.approx(0.0)

    def test_der_groessere_der_beiden_entscheidet(self):
        s = self.spannung(zz=10.0, xz=20.0)
        quer = 10.0 / PLA_FEST.Zt_MPa
        schub = 20.0 / PLA_FEST.S_MPa
        assert zwischenschichtindex(s, PLA_FEST)[0] == pytest.approx(max(quer, schub))


class TestDieRangfolge:
    """Der Reihe nach, ohne Gewichte."""

    def test_der_beste_zwischenschichtindex_gewinnt(self):
        v = rangfolge([befund("a", 0.8), befund("b", 0.4), befund("c", 0.6)])
        assert v.empfohlen.name == "b"

    def test_die_reihenfolge_steht_nach_dem_index(self):
        v = rangfolge([befund("a", 0.8), befund("b", 0.4), befund("c", 0.6)])
        assert [b.name for b in v.befunde] == ["b", "c", "a"]

    def test_der_abstand_zur_zweiten_wahl_wird_genannt(self):
        """Konzept: 'Ausgabe als Tabelle mit Abstand zur zweiten Wahl.'"""
        v = rangfolge([befund("a", 0.5), befund("b", 0.4)])
        assert v.abstand == pytest.approx(0.25)

    def test_der_stuetzbedarf_verschiebt_die_reihenfolge_nicht(self):
        """**Das 10-Prozent-Band ist gestrichen**, und mit ihm die
        Stufenfolge. Es sollte praktische Gleichstaende erkennen; die Abnahme
        hat gezeigt, dass es genau den einen vorliegenden verfehlte: 244
        Prozent gemeldet, 0,39 Prozent nach der Optimierung.

        Hier ist b beim Index besser und braucht viel mehr Stuetzen. Frueher
        haette das Band a empfohlen; jetzt gilt der Index, und der
        Stuetzbedarf steht daneben.
        """
        v = rangfolge([befund("a", 0.42, stuetzbedarf=0.05), befund("b", 0.40, stuetzbedarf=0.60)])
        assert v.empfohlen.name == "b"

    def test_bei_exakt_gleichem_index_entscheidet_der_stuetzbedarf(self):
        """Das ist keine Schwelle, sondern Bestimmtheit: Bei zwei bis auf die
        letzte Stelle gleichen Indizes -- etwa an einem spiegelsymmetrischen
        Teil -- soll nicht die Reihenfolge im Verzeichnis entscheiden.
        """
        v = rangfolge(
            [befund("viel", 0.40, stuetzbedarf=0.60), befund("wenig", 0.40, stuetzbedarf=0.05)]
        )
        assert v.empfohlen.name == "wenig"

    def test_bei_gleichem_index_und_stuetzbedarf_entscheidet_die_bettflaeche(self):
        """Groesser ist besser -- das Teil steht stabiler."""
        v = rangfolge(
            [
                befund("klein", 0.40, stuetzbedarf=0.1, bettflaeche_mm2=100.0),
                befund("groß", 0.40, stuetzbedarf=0.1, bettflaeche_mm2=400.0),
            ]
        )
        assert v.empfohlen.name == "groß"

    def test_der_text_warnt_vor_dem_abstand(self):
        """Der Abstand ordnet, aber er misst nicht -- und das muss dabeistehen,
        sonst liest der Nutzer ihn als "um so viel besser"."""
        text = str(rangfolge([befund("a", 0.40), befund("b", 0.90)]))
        assert "nicht" in text.lower()
        assert "1,004" in text or "1.004" in text

    def test_der_text_nennt_jede_ausrichtung(self):
        v = rangfolge([befund("flach", 0.40), befund("hochkant", 0.90)])
        text = str(v)
        assert "flach" in text and "hochkant" in text


class TestWannNichtGerechnetWird:
    def test_eine_einzige_richtung_braucht_keine_kurzrechnung(self):
        """Konzept: 'bei nur einer Richtung laeuft keine Kurzrechnung.'"""
        with pytest.raises(ValueError, match="mindestens zwei"):
            rangfolge([befund("nur eine", 0.4)])

    def test_ohne_kandidaten_erst_recht_nicht(self):
        with pytest.raises(ValueError, match="mindestens zwei"):
            rangfolge([])


class TestDieSchwelle:
    def test_das_konzept_nennt_null_komma_fuenf(self):
        assert SCHWELLE == pytest.approx(0.5)


# --------------------------------------------------------------------------
# Die Pflichttests, die eine FE-Loesung brauchen. Sie rechnen wirklich, aber
# an gestellten Quadern statt an einer STEP-Datei: Der Zusammenbau ueber
# `baue_aufgabe` kostet Voxelisierung und Netzerzeugung und prueft nichts,
# was hier gefragt ist.
# --------------------------------------------------------------------------


def quader(nelx, nely, nelz, kraft_richtung, h=1.0, last_N=200.0):
    """Ein beidseitig gehaltener Block, auf Zug in einer Achsrichtung.

    Gelagert wird die Flaeche bei x = 0 vollstaendig, gezogen wird an der
    gegenueberliegenden. `kraft_richtung` ist die Achse, in der gezogen wird.
    """
    from test_festigkeitspruefung import PLA_STEIF

    from strukturoptimierer.core.problem import (
        Aufgabe,
        DruckerVorgaben,
        Gitter,
        Lastfall,
        Zielvorgabe,
        Zonen,
    )
    from strukturoptimierer.material import Werkstoffprofil

    g = Gitter(nelx, nely, nelz, h_mm=h)
    kn = g.knotenkoordinaten()
    kraft = np.zeros(g.ndof)
    angriff = np.flatnonzero(kn[:, 0] > nelx * h - 1e-9)
    kraft[angriff * 3 + kraft_richtung] = last_N / angriff.size
    return Aufgabe(
        gitter=g,
        material=Werkstoffprofil(
            name="PLA", steifigkeit=PLA_STEIF, festigkeit=PLA_FEST, dichte_t_mm3=1.24e-9
        ),
        zonen=Zonen(
            aktiv=np.ones(g.nel, dtype=bool),
            fest=np.zeros(g.nel, dtype=bool),
            leer=np.zeros(g.nel, dtype=bool),
        ),
        gesperrte_dofs=g.freiheitsgrade(np.flatnonzero(kn[:, 0] < 1e-9)),
        lastfaelle=(Lastfall(1, kraft),),
        drucker=DruckerVorgaben(
            schichthoehe_mm=0.2,
            ueberhangwinkel_grad=45.0,
            bruecken_laenge_mm=0.0,
            min_durchmesser_xy_mm=3.0,
        ),
        ziel=Zielvorgabe(60.0),
    )


class TestDerZugstab:
    """Pflichttest: "Zugstab: Last in der Schichtebene schlaegt Last quer zu
    den Schichten."

    Derselbe Stab, dieselbe Last -- einmal in x gezogen (in der Schichtebene,
    das Material ist dort stark) und einmal in z (quer zu den Schichten, die
    Schwaeche von FDM). Die Kurzrechnung muss den ersten Fall besser
    bewerten, sonst taugt sie fuer ihre eigentliche Aufgabe nicht.
    """

    def test_last_in_der_schichtebene_schlaegt_last_quer_dazu(self):
        from strukturoptimierer.manufacturing.orientation import bewerte_festigkeit

        eben = bewerte_festigkeit(quader(8, 4, 4, kraft_richtung=0), verfahren="direkt")
        quer = bewerte_festigkeit(quader(8, 4, 4, kraft_richtung=2), verfahren="direkt")
        assert eben.zwischenschicht < quer.zwischenschicht, (
            f"In der Schichtebene {eben.zwischenschicht:.4f}, quer dazu "
            f"{quer.zwischenschicht:.4f} -- die Kurzrechnung sieht die Schichtschwaeche "
            "nicht."
        )

    def test_quer_zur_schicht_belastet_auch_mehr_elemente(self):
        from strukturoptimierer.manufacturing.orientation import bewerte_festigkeit

        eben = bewerte_festigkeit(quader(8, 4, 4, kraft_richtung=0), verfahren="direkt")
        quer = bewerte_festigkeit(quader(8, 4, 4, kraft_richtung=2), verfahren="direkt")
        assert quer.anteil_ueber_schwelle >= eben.anteil_ueber_schwelle

    def test_die_lasteinleitungszone_bleibt_aussen_vor(self):
        """Konzept: "ueber alle Elemente ausserhalb der Lasteinleitungszonen"
        -- "weil das Maximum an Lasteinleitungen vom Netz abhaengt"."""
        from strukturoptimierer.manufacturing.orientation import bewerte_festigkeit

        a = quader(8, 4, 4, kraft_richtung=2)
        befund = bewerte_festigkeit(a, verfahren="direkt")
        assert 0 < befund.bewertete_elemente < a.gitter.nel


class TestDieSpiegelsymmetrie:
    """Pflichttest: "ein spiegelsymmetrisches Bauteil mit gespiegelten
    Kandidaten ergibt gleiche Werte."

    Der Quader ist in y symmetrisch. Wird die Last in y gespiegelt, muss
    dieselbe Zahl herauskommen -- auf Rechengenauigkeit, nicht ungefaehr.
    Eine Abweichung hiesse, dass irgendwo eine Richtung bevorzugt wird, wo
    keine bevorzugt sein darf.
    """

    def test_gespiegelte_last_ergibt_denselben_wert(self):
        from strukturoptimierer.manufacturing.orientation import bewerte_festigkeit

        hin = quader(8, 4, 4, kraft_richtung=1, last_N=200.0)
        her = quader(8, 4, 4, kraft_richtung=1, last_N=-200.0)
        a = bewerte_festigkeit(hin, verfahren="direkt")
        b = bewerte_festigkeit(her, verfahren="direkt")
        assert a.zwischenschicht == pytest.approx(b.zwischenschicht, rel=1e-9)
        assert a.anteil_ueber_schwelle == pytest.approx(b.anteil_ueber_schwelle)


class TestDerStuetzbedarf:
    """Konzept, Zeile 231: "Der Ueberhangwinkel wird **von der Senkrechten**
    gemessen: 0 Grad ist eine senkrechte Wand, 90 Grad eine waagerechte
    Flaeche."

    Fuer eine nach unten zeigende Flaeche mit Normale `n` heisst das:
    Neigung = `arcsin(-n_z)`. Senkrechte Wand `n_z = 0` gibt 0 Grad, Decke
    `n_z = -1` gibt 90. Bei genau 45 Grad stimmen beide denkbaren
    Konventionen ueberein -- deshalb wird hier mit 30 und 60 Grad geprueft,
    wo sie auseinandergehen.
    """

    def flaechen(self, *normalen, flaeche: float = 1.0):
        """Ein Platzhalter statt eines Netzes: Normalen und Flaecheninhalte."""

        class Netz:
            face_normals = np.array(normalen, dtype=np.float64)
            area_faces = np.full(len(normalen), flaeche)

        return Netz()

    def test_eine_senkrechte_wand_braucht_keine_stuetze(self):
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        assert stuetzbedarf(self.flaechen((1.0, 0.0, 0.0)), winkel_grad=45.0) == 0.0

    def test_eine_waagerechte_decke_braucht_stuetze(self):
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        assert stuetzbedarf(self.flaechen((0.0, 0.0, -1.0)), winkel_grad=45.0) == 1.0

    def test_eine_nach_oben_zeigende_flaeche_zaehlt_nie(self):
        """Sie liegt auf dem, was darunter schon gedruckt ist."""
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        assert stuetzbedarf(self.flaechen((0.0, 0.0, 1.0)), winkel_grad=10.0) == 0.0

    @pytest.mark.parametrize(
        ("neigung_grad", "grenze_grad", "erwartet"),
        [(30.0, 45.0, 0.0), (60.0, 45.0, 1.0), (30.0, 20.0, 1.0), (60.0, 70.0, 0.0)],
    )
    def test_die_neigung_wird_von_der_senkrechten_gemessen(
        self, neigung_grad: float, grenze_grad: float, erwartet: float
    ):
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        n = (math.cos(math.radians(neigung_grad)), 0.0, -math.sin(math.radians(neigung_grad)))
        assert stuetzbedarf(self.flaechen(n), winkel_grad=grenze_grad) == erwartet

    def test_gewichtet_wird_mit_dem_flaecheninhalt(self):
        """Nicht die Zahl der Dreiecke zaehlt -- ein Netz kann dieselbe
        Flaeche in einem oder in hundert Dreiecken darstellen."""
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        class Netz:
            face_normals = np.array([(0.0, 0.0, -1.0), (1.0, 0.0, 0.0)])
            area_faces = np.array([1.0, 3.0])

        assert stuetzbedarf(Netz(), winkel_grad=45.0) == pytest.approx(0.25)

    def test_der_bezug_ist_die_gesamte_oberflaeche(self):
        """**Eine Lesart, die das Konzept offenlaesst.** Dort steht "Anteil
        der nach unten zeigenden Oberflaeche ..., deren Neigung groesser ist
        als der Ueberhangwinkel" -- das laesst sich auf die nach unten
        zeigende oder auf die gesamte Oberflaeche beziehen.

        Genommen ist die **gesamte**: Verglichen werden Ausrichtungen
        desselben Bauteils, deren Gesamtflaeche gleich ist, waehrend die nach
        unten zeigende Flaeche je Ausrichtung verschieden ist. Mit ihr als
        Nenner bekaeme ein Teil mit winziger, aber waagerechter Unterseite
        100 Prozent -- und waere damit schlechter bewertet als eines mit
        grosser, teils geneigter.
        """
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        class Netz:
            # Eine kleine waagerechte Unterseite, eine grosse senkrechte Wand.
            face_normals = np.array([(0.0, 0.0, -1.0), (1.0, 0.0, 0.0)])
            area_faces = np.array([1.0, 99.0])

        assert stuetzbedarf(Netz(), winkel_grad=45.0) == pytest.approx(0.01)

    def test_ein_netz_ohne_flaeche_wird_gemeldet(self):
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        class Netz:
            face_normals = np.zeros((0, 3))
            area_faces = np.zeros(0)

        with pytest.raises(ValueError, match="keine Oberfläche"):
            stuetzbedarf(Netz(), winkel_grad=45.0)


class TestDieBettflaeche:
    """Das dritte Kriterium: wie gross das Teil auf dem Bett aufliegt."""

    def netz(self, dreiecke, normalen):
        class Netz:
            triangles = np.array(dreiecke, dtype=np.float64)
            face_normals = np.array(normalen, dtype=np.float64)
            area_faces = np.array(
                [
                    0.5 * np.linalg.norm(np.cross(d[1] - d[0], d[2] - d[0]))
                    for d in np.array(dreiecke, dtype=np.float64)
                ]
            )

        return Netz()

    def test_ein_dreieck_auf_dem_bett_zaehlt(self):
        from strukturoptimierer.manufacturing.orientation import bettflaeche_mm2

        unten = [[(0, 0, 0), (2, 0, 0), (0, 2, 0)]]
        assert bettflaeche_mm2(self.netz(unten, [(0, 0, -1)])) == pytest.approx(2.0)

    def test_ein_dreieck_weiter_oben_zaehlt_nicht(self):
        from strukturoptimierer.manufacturing.orientation import bettflaeche_mm2

        dreiecke = [
            [(0, 0, 0), (2, 0, 0), (0, 2, 0)],
            [(0, 0, 5), (2, 0, 5), (0, 2, 5)],
        ]
        flaeche = bettflaeche_mm2(self.netz(dreiecke, [(0, 0, -1), (0, 0, -1)]))
        assert flaeche == pytest.approx(2.0)

    def test_eine_nach_oben_zeigende_flaeche_am_boden_zaehlt_nicht(self):
        """Die Oberseite eines flachen Teils liegt auch tief, beruehrt das
        Bett aber nicht."""
        from strukturoptimierer.manufacturing.orientation import bettflaeche_mm2

        unten = [[(0, 0, 0), (2, 0, 0), (0, 2, 0)]]
        assert bettflaeche_mm2(self.netz(unten, [(0, 0, 1)])) == pytest.approx(0.0)

    def test_eine_senkrechte_wand_am_boden_zaehlt_nicht(self):
        """Sie reicht bis ans Bett, liegt aber nicht darauf."""
        from strukturoptimierer.manufacturing.orientation import bettflaeche_mm2

        wand = [[(0, 0, 0), (2, 0, 0), (0, 0, 2)]]
        assert bettflaeche_mm2(self.netz(wand, [(0, -1, 0)])) == pytest.approx(0.0)

    def test_die_toleranz_laesst_sich_setzen(self):
        """Ein reales Netz liegt nicht exakt auf z = 0 -- Facettierung und
        Rundung versetzen es um Bruchteile. Die Toleranz ist deshalb ein
        Parameter und kein verstecktes Epsilon."""
        from strukturoptimierer.manufacturing.orientation import bettflaeche_mm2

        dreiecke = [
            [(0, 0, 0.0), (2, 0, 0.0), (0, 2, 0.0)],
            [(4, 0, 0.05), (6, 0, 0.05), (4, 2, 0.05)],
        ]
        netz = self.netz(dreiecke, [(0, 0, -1), (0, 0, -1)])
        assert bettflaeche_mm2(netz, toleranz_mm=0.2) == pytest.approx(4.0)
        assert bettflaeche_mm2(netz, toleranz_mm=0.01) == pytest.approx(2.0)

    def test_die_toleranz_misst_gegen_die_tiefste_stelle_des_netzes(self):
        """**Mein erster Entwurf dieses Tests lag daneben.** Er stellte ein
        einzelnes Dreieck bei z = 0,05 hin und erwartete, eine Toleranz von
        0,01 schliesse es aus. Das kann nicht sein: Mit nur einem Dreieck ist
        dieses selbst die tiefste Stelle, und der Bezug der Toleranz ist der
        Boden des Netzes, nicht der Nullpunkt. Ein Teil liegt auf dem Bett,
        wo auch immer sein Netz im Koordinatensystem steht.
        """
        from strukturoptimierer.manufacturing.orientation import bettflaeche_mm2

        hoch = [[(0, 0, 7.0), (2, 0, 7.0), (0, 2, 7.0)]]
        netz = self.netz(hoch, [(0, 0, -1)])
        assert bettflaeche_mm2(netz, toleranz_mm=0.01) == pytest.approx(2.0)


# --------------------------------------------------------------------------
# Die Orchestrierung ueber die Kandidaten. Sie baut je Ausrichtung eine
# Aufgabe auf und braucht deshalb Geometrie und Konfiguration -- hier ein
# Quader als STL, wie ihn ein Nutzer ablegen wuerde.
# --------------------------------------------------------------------------

# **Der Quader ist mit Absicht gross.** Die Kurzrechnung vergroebert auf die
# doppelte Voxelkante und nimmt dann die Lasteinleitungszonen aus -- und die
# sind in **Elementlagen** definiert, nicht in Millimetern. Gemessen am
# 24 x 12 x 6 mm grossen Quader der uebrigen Tests:
#
#   h (mm)    Gitter   Material   Zone   bewertbar
#      2,0   14x8x5         216    144          72
#      3,0   10x6x4          64     64           0
#      4,0    8x5x4          18     18           0
#
# Bei 6 mm Dicke und 4 mm Voxeln ist das Teil anderthalb Voxel dick; dann
# bleibt nach dem Ausnehmen nichts. Das ist kein Fehler der Rechnung, sondern
# eine Anforderung an die Aufgabe -- dieselbe Klasse wie bei `_bemassung`.
ZWEI_RICHTUNGEN = """version: 1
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
    - name: hochkant
      ebene: {punkt_mm: [0, 0, 0], normale: [1, 0, 0]}
  richtung_wahl: kurzsimulation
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
      ebene: {punkt_mm: [48, 0, 0], normale: [1, 0, 0]}
    kraft_N: [0, 0, -50]
experte: {}
"""


def lege_projekt_an(ordner, text: str):
    """Geometrie, Konfiguration und Werkstoff, wie ein Nutzer sie ablegt."""
    import trimesh

    ordner.mkdir(parents=True, exist_ok=True)
    netz = trimesh.creation.box(extents=(48.0, 32.0, 24.0))
    netz.apply_translation([24.0, 16.0, 12.0])
    netz.export(ordner / "bauteil.stl")
    (ordner / "lauf.yaml").write_text(text, encoding="utf-8")
    quelle = mitgelieferte_profile() / "pla_basic.yaml"
    (ordner / "materials").mkdir(exist_ok=True)
    (ordner / "materials" / "pla_basic.yaml").write_text(
        quelle.read_text(encoding="utf-8"), encoding="utf-8"
    )
    return ordner / "lauf.yaml"


@pytest.fixture(scope="module")
def zwei_richtungen(tmp_path_factory):
    from strukturoptimierer.config.lesen import lies_konfiguration

    pfad = lege_projekt_an(tmp_path_factory.mktemp("ausrichtung"), ZWEI_RICHTUNGEN)
    return lies_konfiguration(pfad)


@pytest.fixture(scope="module")
def gerechnet(zwei_richtungen):
    """Eine Kurzrechnung fuer alle Pruefungen daran -- sie kostet Sekunden."""
    from strukturoptimierer.manufacturing.orientation import kurzrechnung

    return kurzrechnung(zwei_richtungen, verfahren="direkt")


class TestDieKurzrechnung:
    def test_nur_die_genannten_kandidaten_werden_bewertet(self, gerechnet, zwei_richtungen):
        """Pflichttest: "nur Kandidaten des Nutzers werden bewertet."

        Konzept: "Das Programm waehlt nie eine Richtung, die der Nutzer nicht
        genannt hat." Der Quader haette sechs ebene Seiten; bewertet werden
        genau die zwei, die in der Datei stehen.
        """
        genannt = {f.name for f in zwei_richtungen.bettflaechen}
        assert {b.name for b in gerechnet.befunde} == genannt
        assert gerechnet.empfohlen.name in genannt

    def test_bei_einer_einzigen_richtung_wird_nicht_gerechnet(self, tmp_path):
        """Pflichttest: "bei einer Richtung keine Rechnung."

        Geprueft wird, dass gar nicht erst gerechnet wird -- nicht nur, dass
        am Ende dieselbe Richtung herauskommt. Eine Kurzrechnung, die eine
        Minute laeuft, um die einzige Moeglichkeit zu bestaetigen, waere
        verschenkte Zeit.
        """
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.manufacturing.orientation import kurzrechnung

        eine = ZWEI_RICHTUNGEN.replace(
            """    - name: hochkant
      ebene: {punkt_mm: [0, 0, 0], normale: [1, 0, 0]}
""",
            "",
        ).replace("richtung_wahl: kurzsimulation", "richtung_wahl: flach")
        pfad = lege_projekt_an(tmp_path / "eine", eine)
        with pytest.raises(ValueError, match="mindestens zwei"):
            kurzrechnung(lies_konfiguration(pfad), verfahren="direkt")

    def test_gerechnet_wird_mit_doppelter_voxelgroesse(self, gerechnet, zwei_richtungen):
        """Konzept: "Je Kandidat drehen, mit doppelter Voxelgroesse
        voxelisieren." Die Kurzrechnung soll kurz sein."""
        from strukturoptimierer.manufacturing.orientation import GROBFAKTOR

        assert GROBFAKTOR == 2.0
        # Bei doppelter Kante hat das Gitter rund ein Achtel der Elemente.
        assert all(b.bewertete_elemente > 0 for b in gerechnet.befunde)

    def test_jede_ausrichtung_bekommt_alle_drei_kennwerte(self, gerechnet):
        for b in gerechnet.befunde:
            assert b.zwischenschicht > 0.0
            assert 0.0 <= b.anteil_ueber_schwelle <= 1.0
            assert 0.0 <= b.stuetzbedarf <= 1.0
            assert b.bettflaeche_mm2 > 0.0

    def test_der_quader_liegt_flach_mit_groesserer_bettflaeche_auf(self, gerechnet):
        """48 x 32 gegen 32 x 24 -- das ist Geometrie und haengt an keiner
        Rechnung."""
        flaechen = {b.name: b.bettflaeche_mm2 for b in gerechnet.befunde}
        assert flaechen["flach"] > flaechen["hochkant"]

    def test_das_ergebnis_laesst_sich_vorlesen(self, gerechnet):
        text = str(gerechnet)
        assert "flach" in text and "hochkant" in text
        assert "Vorschlag" in text


class TestDasBettStuetztSelbst:
    """Was auf dem Bett aufliegt, braucht keine Stuetze.

    **Gefunden an der ersten echten Kurzrechnung.** Der Quader bekam
    22,2 Prozent Stuetzbedarf in der Lage "flach" und 11,1 in "hochkant" --
    das sind genau die beiden Bettflaechen (1536 und 768 von 6912 mm^2). Die
    aufliegende Flaeche zeigt nach unten und ist waagerecht, faellt also
    unter jedes Ueberhangkriterium; sie ruht aber auf dem Druckbett.

    Die Folge waere handfest: Kriterium 2 haette die Ausrichtung bestraft,
    die besser aufliegt, und Kriterium 3 sie belohnt. Zwei Kriterien
    derselben Rangfolge, die sich widersprechen.
    """

    def netz(self, dreiecke, normalen):
        d = np.array(dreiecke, dtype=np.float64)

        class Netz:
            triangles = d
            face_normals = np.array(normalen, dtype=np.float64)
            area_faces = np.array(
                [0.5 * np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])) for t in d]
            )

        return Netz()

    def test_die_aufliegende_flaeche_zaehlt_nicht_als_ueberhang(self):
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        nur_bett = [[(0, 0, 0), (2, 0, 0), (0, 2, 0)]]
        assert stuetzbedarf(self.netz(nur_bett, [(0, 0, -1)]), winkel_grad=45.0) == 0.0

    def test_eine_decke_darueber_zaehlt_sehr_wohl(self):
        """Der Unterschied ist die Hoehe: Das eine liegt auf, das andere
        haengt."""
        from strukturoptimierer.manufacturing.orientation import stuetzbedarf

        dreiecke = [
            [(0, 0, 0), (2, 0, 0), (0, 2, 0)],
            [(0, 0, 9), (2, 0, 9), (0, 2, 9)],
        ]
        netz = self.netz(dreiecke, [(0, 0, -1), (0, 0, -1)])
        assert stuetzbedarf(netz, winkel_grad=45.0) == pytest.approx(0.5)

    def test_bettflaeche_und_stuetzbedarf_widersprechen_sich_nicht(self):
        """Dieselbe Flaeche darf nicht zugleich als Vorteil (Bettflaeche) und
        als Nachteil (Stuetzbedarf) zaehlen."""
        from strukturoptimierer.manufacturing.orientation import (
            bettflaeche_mm2,
            stuetzbedarf,
        )

        nur_bett = [[(0, 0, 0), (2, 0, 0), (0, 2, 0)]]
        netz = self.netz(nur_bett, [(0, 0, -1)])
        assert bettflaeche_mm2(netz) == pytest.approx(2.0)
        assert stuetzbedarf(netz, winkel_grad=45.0) == 0.0


class TestWarnungenGehenDurch:
    """Eine Warnung, die bei der Kurzrechnung verschwindet, sieht der Nutzer nie.

    **Gefunden bei der Durchsicht nach M7**, nicht von einem Test: Die
    Kurzrechnung verwarf **alle** Warnungen von `baue_aufgabe`, weil eine
    davon -- die zur groberen Voxelkante -- erwartet ist. Eine schwebende
    geschuetzte Zone waere damit stillschweigend untergegangen.
    """

    def test_die_erwarteten_warnungen_zur_voxelkante_gehen_nicht_durch(self, gerechnet):
        """Sie gehoeren zur Methode: Die Kurzrechnung vergroebert absichtlich, und die
        Voxelregeln (Rechenuntergrenze, Knappheit) zielen auf den Entwurf, nicht auf eine
        einzelne lineare Loesung.

        Der Filter suchte lange einen Satz, den es nicht mehr gab; der Test pruefte damit nichts
        (Durchsicht 14.11.2026). Jetzt wird nach den **tatsaechlichen** Hinweistexten gefragt.
        """
        text = " ".join(gerechnet.warnungen)
        assert "löst erst" not in text and "umfasst nur" not in text

    def test_der_filter_kennt_beide_voxelhinweise_zur_groben_voxelkante(self):
        """Bei d = 6 mm und grober Voxelkante 4 mm bindet die Rechenuntergrenze; bei d = 4 mm und
        h = 1,33 mm die Knappheit. Beide Texte stehen im Filter."""
        from strukturoptimierer.manufacturing.orientation import erwartete_warnungen

        rechnen = erwartete_warnungen(6.0, 4.0)
        assert any("löst erst" in t for t in rechnen)
        knapp = erwartete_warnungen(4.0, 4.0 / 3.0)
        assert any("umfasst nur" in t for t in knapp)
        assert erwartete_warnungen(4.0, 0.5) == frozenset()
        assert erwartete_warnungen(None, 4.0) == frozenset()

    def test_jede_andere_warnung_wird_mit_ausrichtung_genannt(self):
        from strukturoptimierer.manufacturing.orientation import rangfolge

        v = rangfolge(
            [befund("a", 0.4), befund("b", 0.9)],
            warnungen=("hochkant: eine geschützte Zone schwebt",),
        )
        assert v.warnungen == ("hochkant: eine geschützte Zone schwebt",)
        assert "schwebt" in str(v)

    def test_ohne_warnungen_steht_nichts_davon_da(self):
        from strukturoptimierer.manufacturing.orientation import rangfolge

        v = rangfolge([befund("a", 0.4), befund("b", 0.9)])
        assert v.warnungen == ()
        assert "Warnungen" not in str(v)


class TestSupportAus:
    """Bei „Support aus" gibt es Stützmaterial: Der Stützbedarf zählt nicht mehr.

    Er bleibt in der Tabelle als Auskunft, entscheidet aber auch bei gleichem Index nicht mehr.
    """

    def test_bei_gleichem_index_entscheidet_jetzt_die_bettflaeche(self):
        befunde = [
            befund("viel", 0.40, stuetzbedarf=0.60, bettflaeche_mm2=500.0),
            befund("wenig", 0.40, stuetzbedarf=0.05, bettflaeche_mm2=100.0),
        ]
        assert rangfolge(befunde).empfohlen.name == "wenig"  # Support an: Stützbedarf entscheidet
        assert rangfolge(befunde, support_aktiv=False).empfohlen.name == "viel"

    def test_der_index_entscheidet_weiter_zuerst(self):
        v = rangfolge(
            [befund("a", 0.42, stuetzbedarf=0.05), befund("b", 0.40, stuetzbedarf=0.60)],
            support_aktiv=False,
        )
        assert v.empfohlen.name == "b"

    def test_der_vorschlag_merkt_sich_den_haken(self):
        v = rangfolge([befund("a", 0.4), befund("b", 0.5)], support_aktiv=False)
        assert v.support_aktiv is False
        assert rangfolge([befund("a", 0.4), befund("b", 0.5)]).support_aktiv is True

    def test_die_ausgabe_sagt_dass_der_stuetzbedarf_nicht_zaehlt(self):
        v = rangfolge([befund("a", 0.4), befund("b", 0.5)], support_aktiv=False)
        text = str(v)
        assert "Support aus" in text
        assert "Stützbedarf" in text  # bleibt als Auskunft
        assert "Support aus" not in str(rangfolge([befund("a", 0.4), befund("b", 0.5)]))


class TestEineLageDieSichNichtAufbauenLaesst:
    """Durchsicht 12.11.2026: Eine Symmetrieebene senkrecht zur Druckrichtung ist in einer Lage
    nicht erlaubt (Überhangfilter), in einer anderen schon. Die Kurzrechnung darf daran nicht
    scheitern, sondern bewertet die übrigen und sagt, welche Lage warum fehlt."""

    SYMMETRIE = (
        "symmetrie:\n  - name: mitte\n    ebene: {punkt_mm: [24, 0, 0], normale: [1, 0, 0]}\n"
    )

    def _text(self, dritte=True):
        # in "flach" und "quer" ist x eine Achse der Ebene (erlaubt), in "hochkant" wird x zur
        # Druckrichtung (nicht erlaubt)
        text = ZWEI_RICHTUNGEN.replace("kraefte:", self.SYMMETRIE + "kraefte:", 1)
        if dritte:
            text = text.replace(
                "  richtung_wahl: kurzsimulation",
                "    - name: quer\n      ebene: {punkt_mm: [0, 0, 0], normale: [0, 1, 0]}\n"
                "  richtung_wahl: kurzsimulation",
                1,
            )
        return text

    def test_die_uebrigen_lagen_werden_bewertet_und_die_fehlende_genannt(self, tmp_path):
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.manufacturing.orientation import kurzrechnung

        pfad = lege_projekt_an(tmp_path / "symm", self._text())
        ergebnis = kurzrechnung(lies_konfiguration(pfad), verfahren="direkt")
        assert sorted(b.name for b in ergebnis.befunde) == ["flach", "quer"]
        assert any("hochkant" in w and "nicht möglich" in w for w in ergebnis.warnungen)

    def test_bleibt_nur_eine_lage_wird_nicht_still_gewaehlt(self, tmp_path):
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.manufacturing.orientation import kurzrechnung

        pfad = lege_projekt_an(tmp_path / "eine", self._text(dritte=False))
        with pytest.raises(ValueError, match="Nur eine der genannten Lagen"):
            kurzrechnung(lies_konfiguration(pfad), verfahren="direkt")

    def test_geht_keine_lage_wird_der_erste_grund_gemeldet(self, tmp_path):
        from strukturoptimierer.config.lesen import lies_konfiguration
        from strukturoptimierer.manufacturing.orientation import kurzrechnung

        text = self._text(dritte=False).replace(
            "ebene: {punkt_mm: [0, 0, 0], normale: [0, 0, 1]}",
            "ebene: {punkt_mm: [0, 0, 0], normale: [1, 0, 0]}",
            1,
        )
        pfad = lege_projekt_an(tmp_path / "keine", text)
        with pytest.raises(ValueError, match="Keine der genannten Lagen"):
            kurzrechnung(lies_konfiguration(pfad), verfahren="direkt")
