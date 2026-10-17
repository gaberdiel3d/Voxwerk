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

from strukturoptimierer.manufacturing.orientation import (
    BAND,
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

    def test_innerhalb_des_bandes_entscheidet_der_stuetzbedarf(self):
        """b ist beim Index knapp besser, a braucht aber viel weniger
        Stuetzen -- und liegt innerhalb der 10 Prozent."""
        v = rangfolge([befund("a", 0.42, stuetzbedarf=0.05), befund("b", 0.40, stuetzbedarf=0.60)])
        assert v.empfohlen.name == "a"
        assert v.knapp

    def test_ausserhalb_des_bandes_entscheidet_der_stuetzbedarf_nicht(self):
        """Der Stuetzbedarf ist ein Zusatzkriterium, kein Gewicht. Liegt der
        Index weit auseinander, zaehlt er nicht."""
        v = rangfolge([befund("a", 0.80, stuetzbedarf=0.05), befund("b", 0.40, stuetzbedarf=0.60)])
        assert v.empfohlen.name == "b"
        assert not v.knapp

    def test_bei_gleichem_stuetzbedarf_entscheidet_die_bettflaeche(self):
        """Groesser ist besser -- das Teil steht stabiler."""
        v = rangfolge(
            [
                befund("klein", 0.40, stuetzbedarf=0.1, bettflaeche_mm2=100.0),
                befund("gross", 0.41, stuetzbedarf=0.1, bettflaeche_mm2=400.0),
            ]
        )
        assert v.empfohlen.name == "gross"

    def test_das_band_steht_auf_zehn_prozent(self):
        assert BAND == pytest.approx(0.10)

    def test_das_band_ist_eine_annahme_und_laesst_sich_setzen(self):
        """Konzept: 'Das Band von 10 % ist eine Annahme, M7 stimmt es ab.'
        Solange es nicht abgestimmt ist, muss es wenigstens beweglich sein."""
        kandidaten = [
            befund("a", 0.42, stuetzbedarf=0.05),
            befund("b", 0.40, stuetzbedarf=0.60),
        ]
        assert rangfolge(kandidaten, band=0.10).empfohlen.name == "a"
        assert rangfolge(kandidaten, band=0.01).empfohlen.name == "b"

    def test_knapp_wird_gesagt(self):
        """Konzept: 'Bei knapper Entscheidung sagt das Programm das.'"""
        assert rangfolge([befund("a", 0.40), befund("b", 0.42)]).knapp
        assert not rangfolge([befund("a", 0.40), befund("b", 0.90)]).knapp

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

        with pytest.raises(ValueError, match="keine Oberflaeche"):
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
