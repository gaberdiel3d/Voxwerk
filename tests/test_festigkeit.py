"""Tests zu Spannungen und Versagensindex (M6, erster Baustein).

Pflichttest aus dem Konzept, M6: "Index bei einachsigem Zug in mehreren
Winkeln gegen die Handrechnung."

Konzept, "Mathematische Festlegungen":

    f = max(sigma_zz+/Zt, sigma_zz-/Zc, sqrt(tau_xz^2 + tau_yz^2)/S,
            sigma_par+/Xt, sigma_par-/Xc) <= 1/SF

"sigma_par+ ist der positive Teil der groessten, sigma_par- der Betrag des
negativen Teils der kleinsten Hauptspannung in der Schichtebene (aus sigma_xx,
sigma_yy, tau_xy); sigma_zz+ und sigma_zz- entsprechend fuer sigma_zz."

**Warum einachsiger Zug der richtige Pruefstein ist.** Fuer eine Zugspannung
`sigma` in Richtung des Einheitsvektors `n` gilt `sigma_ij = sigma * n_i * n_j`.
Mit `n = (sin a, 0, cos a)` laesst sich jede Mode von Hand hinschreiben:

| Mode | Wert |
|---|---|
| quer zur Schicht, Zug | `sigma cos^2(a) / Zt` |
| Zwischenschichtschub | `sigma |sin a cos a| / S` |
| in der Schichtebene, Zug | `sigma sin^2(a) / Xt` |

Die Druckmoden bleiben null, weil bei Zug keine negative Hauptspannung
auftritt. Und -- das macht den Test scharf -- **die fuehrende Mode wechselt mit
dem Winkel**: bei 0 Grad der Querzug, bei 45 Grad der Schub, bei 90 Grad der
Zug in der Ebene. Ein Vorzeichenfehler oder eine verwechselte Festigkeit fiele
bei einem einzigen Winkel nicht auf.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from strukturoptimierer.core import Gitter
from strukturoptimierer.fem.hexaeder import b_matrix_mitte
from strukturoptimierer.fem.operator import FEOperator
from strukturoptimierer.material import (
    Festigkeiten,
    OrthotropeKennwerte,
    Streuung,
    Werkstoffprofil,
    steifigkeit,
)
from strukturoptimierer.strength.spannung import elementspannungen, spannungsskalierung
from strukturoptimierer.strength.versagen import MODEN, auslastung, versagensindex, versagensmoden

# Dieselben Werte wie ueberall im Projekt: PLA aus dem Konzept.
PLA_STEIF = OrthotropeKennwerte(E1_MPa=3500.0, E3_MPa=3300.0, nu12=0.36, nu13=0.36, G13_MPa=1250.0)
PLA_FEST = Festigkeiten(Xt_MPa=50.0, Xc_MPa=55.0, Zt_MPa=25.0, Zc_MPa=40.0, S_MPa=20.0)
PLA = Werkstoffprofil(
    name="PLA Pruefwert",
    steifigkeit=PLA_STEIF,
    festigkeit=PLA_FEST,
    dichte_t_mm3=1.24e-9,
    sicherheitsfaktor=2.0,
)
C_ORTHO = steifigkeit(PLA_STEIF)


def einachsig(sigma: float, winkel_grad: float) -> np.ndarray:
    """Spannungsvektor fuer einachsigen Zug unter dem Winkel zur z-Achse.

    Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy), Schub als Ingenieurs-Scherung
    -- der Spannungsvektor traegt den Faktor zwei **nicht**, nur die Verzerrung.
    """
    a = math.radians(winkel_grad)
    n = np.array([math.sin(a), 0.0, math.cos(a)])
    t = sigma * np.outer(n, n)
    return np.array([t[0, 0], t[1, 1], t[2, 2], t[1, 2], t[0, 2], t[0, 1]])


def von_hand(sigma: float, winkel_grad: float) -> float:
    """Der Versagensindex fuer einachsigen Zug, von Hand."""
    a = math.radians(winkel_grad)
    return max(
        sigma * math.cos(a) ** 2 / PLA_FEST.Zt_MPa,
        abs(sigma * math.sin(a) * math.cos(a)) / PLA_FEST.S_MPa,
        sigma * math.sin(a) ** 2 / PLA_FEST.Xt_MPa,
    )


class TestBMatrixInDerMitte:
    """Das Konzept will die Spannung **am Elementmittelpunkt**, nicht am Gauss-Punkt.

    Konzept, "Festigkeit": "Spannungen werden im Druckkoordinatensystem aus
    sigma_e = C_0 B u am Elementmittelpunkt gebildet."
    """

    def verschiebung_aus_dehnung(self, dehnung: np.ndarray, h: float) -> np.ndarray:
        """Knotenverschiebungen eines Feldes mit konstanter Verzerrung.

        u_x = e_xx x + 1/2 g_xy y + 1/2 g_xz z, und entsprechend fuer y und z
        -- die halben Scherungen, weil `dehnung` die Ingenieurs-Scherung
        traegt. Ein lineares Feld gibt das trilineare Element exakt wieder,
        also muss `B u` genau diese Verzerrung liefern, an jeder Stelle.
        """
        from strukturoptimierer.fem.hexaeder import knotenkoordinaten

        e_xx, e_yy, e_zz, g_yz, g_xz, g_xy = dehnung
        eps = np.array(
            [
                [e_xx, 0.5 * g_xy, 0.5 * g_xz],
                [0.5 * g_xy, e_yy, 0.5 * g_yz],
                [0.5 * g_xz, 0.5 * g_yz, e_zz],
            ]
        )
        return (knotenkoordinaten(h) @ eps.T).ravel()

    @pytest.mark.parametrize("h", [0.5, 1.0, 2.5])
    def test_konstante_dehnung_kommt_exakt_heraus(self, h):
        dehnung = np.array([1e-3, -2e-3, 3e-4, 5e-4, -7e-4, 2e-4])
        u = self.verschiebung_aus_dehnung(dehnung, h)
        assert np.allclose(b_matrix_mitte(h) @ u, dehnung, rtol=1e-12, atol=1e-15)

    def test_starrkoerperbewegung_erzeugt_keine_dehnung(self):
        from strukturoptimierer.fem.hexaeder import knotenkoordinaten

        knoten = knotenkoordinaten(1.5)
        # Verschiebung plus kleine Drehung um z.
        drehung = np.array([[0.0, -1e-4, 0.0], [1e-4, 0.0, 0.0], [0.0, 0.0, 0.0]])
        u = (knoten @ drehung.T + np.array([0.3, -0.2, 0.7])).ravel()
        assert np.allclose(b_matrix_mitte(1.5) @ u, 0.0, atol=1e-14)

    def test_sie_ist_das_mittel_der_gauss_matrizen(self):
        """Hergeleitet, nicht abgelesen.

        Die Formfunktionsableitungen sind in den natuerlichen Koordinaten
        multilinear: `dN_n/dx` enthaelt `(1 + eta_n eta)(1 + zeta_n zeta)`. Die
        acht Gauss-Punkte liegen symmetrisch um den Mittelpunkt, also heben
        sich die gemischten Glieder im Mittel weg und es bleibt der Wert bei
        (0, 0, 0). Stimmt das nicht, ist eine der beiden Rechnungen falsch.
        """
        from strukturoptimierer.fem.hexaeder import b_matrizen

        for h in (1.0, 3.0):
            assert np.allclose(b_matrix_mitte(h), b_matrizen(h).mean(axis=0), atol=1e-14)

    def test_sie_skaliert_mit_eins_durch_h(self):
        assert np.allclose(b_matrix_mitte(2.0), b_matrix_mitte(1.0) / 2.0)

    @pytest.mark.parametrize("h", [0.0, -1.0, float("nan")])
    def test_unbrauchbare_kantenlaenge_wird_abgelehnt(self, h):
        with pytest.raises(ValueError, match="Kantenlaenge|kantenlaenge"):
            b_matrix_mitte(h)


class TestElementspannungen:
    """Spannung je Element aus den Knotenverschiebungen.

    Gerechnet wird mit einem echten `FEOperator` und nicht mit einer eigenen
    Zuordnung der Freiheitsgrade: Sie kommt aus pyMOTO, und eine Nachbildung
    im Test wuerde gegen sich selbst pruefen. Eine vertauschte
    Knotenreihenfolge ist nach dem Konzept der erste der typischen Fehler.
    """

    def operator(self, gitter: Gitter) -> FEOperator:
        """Ein FE-Modell mit einem gelagerten Knoten.

        Geloest wird hier nichts -- das Verschiebungsfeld wird vorgegeben. Die
        Lager stehen nur da, weil der Operator mindestens eines verlangt:
        pyMOTOs Zusammenbauer kommt mit einer leeren Lagerliste nicht zurecht.
        Auf die Zuordnung der Freiheitsgrade und damit auf die Spannung haben
        sie keinen Einfluss.
        """
        return FEOperator(gitter, C_ORTHO, np.arange(3, dtype=np.int64))

    def feld_mit_dehnung(self, gitter: Gitter, dehnung: np.ndarray) -> np.ndarray:
        """Ein Verschiebungsfeld mit ueberall derselben konstanten Verzerrung."""
        e_xx, e_yy, e_zz, g_yz, g_xz, g_xy = dehnung
        eps = np.array(
            [
                [e_xx, 0.5 * g_xy, 0.5 * g_xz],
                [0.5 * g_xy, e_yy, 0.5 * g_yz],
                [0.5 * g_xz, 0.5 * g_yz, e_zz],
            ]
        )
        return (gitter.knotenkoordinaten() @ eps.T).ravel()

    def test_konstante_dehnung_gibt_c_mal_dehnung(self):
        """Der Grundfall: Ohne Skalierung ist die Spannung genau C e.

        Geprueft ohne Loeser -- so haengt der Test nur an der Spannungsrechnung
        und nicht daran, ob der Loeser richtig rechnet.
        """
        gitter = Gitter(3, 2, 2, h_mm=1.5)
        dehnung = np.array([1e-3, -5e-4, 2e-4, 0.0, 0.0, 0.0])
        u = self.feld_mit_dehnung(gitter, dehnung)
        spannungen = elementspannungen(self.operator(gitter), u)
        assert spannungen.shape == (gitter.nel, 6)
        erwartet = C_ORTHO @ dehnung
        for e in range(gitter.nel):
            assert np.allclose(spannungen[e], erwartet, rtol=1e-10)

    def test_auch_mit_schub(self):
        """Der Faktor zwei zwischen Ingenieurs- und Tensorscherung ist die
        haeufigste Falle des Projekts -- das Konzept nennt sie ausdruecklich."""
        gitter = Gitter(2, 2, 2, h_mm=1.0)
        dehnung = np.array([0.0, 0.0, 0.0, 1e-3, -2e-3, 3e-3])
        u = self.feld_mit_dehnung(gitter, dehnung)
        erwartet = C_ORTHO @ dehnung
        assert np.allclose(elementspannungen(self.operator(gitter), u), erwartet, rtol=1e-10)

    def test_die_skalierung_wirkt_elementweise(self):
        gitter = Gitter(2, 1, 1, h_mm=1.0)
        dehnung = np.array([1e-3, 0.0, 0.0, 0.0, 0.0, 0.0])
        u = self.feld_mit_dehnung(gitter, dehnung)
        skalierung = np.array([1.0, 0.25])
        spannungen = elementspannungen(self.operator(gitter), u, skalierung=skalierung)
        assert np.allclose(spannungen[1], 0.25 * spannungen[0])

    def test_ein_leeres_element_tragt_keine_spannung(self):
        """Der Grund fuer die Skalierung: Das Konzept nennt unter den Fallen
        "Spannung ... in leeren Elementen ausgewertet: Scheinspannungen in
        leeren Bereichen, der Optimierer bleibt haengen"."""
        gitter = Gitter(2, 1, 1, h_mm=1.0)
        u = self.feld_mit_dehnung(gitter, np.array([1e-3, 0, 0, 0, 0, 0]))
        spannungen = elementspannungen(self.operator(gitter), u, skalierung=np.array([1.0, 0.0]))
        assert np.allclose(spannungen[1], 0.0)

    def test_eine_falsche_feldlaenge_wird_abgelehnt(self):
        gitter = Gitter(2, 1, 1, h_mm=1.0)
        with pytest.raises(ValueError, match="Freiheitsgrade"):
            elementspannungen(self.operator(gitter), np.zeros(5))

    def test_eine_falsche_skalierung_wird_abgelehnt(self):
        gitter = Gitter(2, 1, 1, h_mm=1.0)
        u = np.zeros(gitter.ndof)
        with pytest.raises(ValueError, match="Element"):
            elementspannungen(self.operator(gitter), u, skalierung=np.ones(7))


class TestSpannungsskalierung:
    """`rho^q` mit q < p, damit leere Elemente keine Scheinspannungen tragen.

    Konzept: "Spannung je Element sigma_e = rho_e^q C0 B u_e mit gedruckter
    Dichte rho_e und q < p (Startwert q = 0,5 bei p = 3)."
    """

    def test_der_startwert_steht_im_konzept(self):
        dichte = np.array([0.0, 0.25, 1.0])
        assert np.allclose(spannungsskalierung(dichte), np.sqrt(dichte))

    def test_voll_bleibt_voll_und_leer_bleibt_leer(self):
        s = spannungsskalierung(np.array([0.0, 1.0]), q=0.5)
        assert s[0] == 0.0 and s[1] == 1.0

    def test_ein_kleineres_q_hebt_graue_elemente_an(self):
        """Genau dafuer ist q < p da: Die Spannung in halbvollem Material soll
        nicht mit der dritten Potenz verschwinden, sonst sieht der Optimierer
        dort keine Beanspruchung."""
        halb = 0.5
        assert spannungsskalierung(np.array([halb]), q=0.5)[0] > halb**3

    @pytest.mark.parametrize("q", [0.0, -1.0, 3.0, 4.0])
    def test_unbrauchbares_q_wird_abgelehnt(self, q):
        """q muss zwischen 0 und dem Strafexponenten p liegen."""
        with pytest.raises(ValueError, match="q"):
            spannungsskalierung(np.array([0.5]), q=q)

    def test_eine_dichte_ausserhalb_von_null_bis_eins_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Dichte"):
            spannungsskalierung(np.array([-0.1]))


class TestVersagensindex:
    """Der Pflichttest: einachsiger Zug in mehreren Winkeln gegen die Handrechnung."""

    @pytest.mark.parametrize("winkel", [0.0, 15.0, 30.0, 45.0, 60.0, 75.0, 90.0])
    def test_einachsiger_zug_stimmt_mit_der_handrechnung(self, winkel):
        sigma = 10.0
        spannungen = einachsig(sigma, winkel)[None, :]
        index = versagensindex(spannungen, PLA_FEST)
        assert index[0] == pytest.approx(von_hand(sigma, winkel), rel=1e-12)

    @pytest.mark.parametrize(
        ("winkel", "mode"),
        [(0.0, "zug_quer"), (45.0, "schub"), (90.0, "zug_eben")],
    )
    def test_die_fuehrende_mode_wechselt_mit_dem_winkel(self, winkel, mode):
        """Der Kern des Pflichttests. Bei einem einzigen Winkel fiele eine
        verwechselte Festigkeit nicht auf."""
        moden = versagensmoden(einachsig(10.0, winkel)[None, :], PLA_FEST)[0]
        assert MODEN[int(np.argmax(moden))] == mode

    def test_reiner_querzug_laeuft_gegen_zt(self):
        spannungen = np.array([[0.0, 0.0, 25.0, 0.0, 0.0, 0.0]])
        assert versagensindex(spannungen, PLA_FEST)[0] == pytest.approx(1.0)

    def test_reiner_querdruck_laeuft_gegen_zc(self):
        """Zug und Druck sind getrennt, weil PLA in Druck fester ist."""
        spannungen = np.array([[0.0, 0.0, -40.0, 0.0, 0.0, 0.0]])
        moden = versagensmoden(spannungen, PLA_FEST)[0]
        assert moden[MODEN.index("druck_quer")] == pytest.approx(1.0)
        assert moden[MODEN.index("zug_quer")] == 0.0

    def test_reiner_zug_in_der_ebene_laeuft_gegen_xt(self):
        spannungen = np.array([[50.0, 0.0, 0.0, 0.0, 0.0, 0.0]])
        assert versagensindex(spannungen, PLA_FEST)[0] == pytest.approx(1.0)

    def test_reiner_druck_in_der_ebene_laeuft_gegen_xc(self):
        spannungen = np.array([[-55.0, 0.0, 0.0, 0.0, 0.0, 0.0]])
        moden = versagensmoden(spannungen, PLA_FEST)[0]
        assert moden[MODEN.index("druck_eben")] == pytest.approx(1.0)

    def test_der_zwischenschichtschub_nimmt_beide_anteile(self):
        """`sqrt(tau_xz^2 + tau_yz^2)` -- nicht die Summe und nicht das Maximum."""
        spannungen = np.array([[0.0, 0.0, 0.0, 12.0, 16.0, 0.0]])
        moden = versagensmoden(spannungen, PLA_FEST)[0]
        assert moden[MODEN.index("schub")] == pytest.approx(20.0 / PLA_FEST.S_MPa)

    def test_schub_in_der_schichtebene_gehoert_nicht_zum_zwischenschichtschub(self):
        """tau_xy liegt **in** der Schicht und wird ueber die Hauptspannungen
        bewertet, nicht ueber S."""
        spannungen = np.array([[0.0, 0.0, 0.0, 0.0, 0.0, 10.0]])
        moden = versagensmoden(spannungen, PLA_FEST)[0]
        assert moden[MODEN.index("schub")] == 0.0
        # Reiner Schub in der Ebene: Hauptspannungen +-10 MPa.
        assert moden[MODEN.index("zug_eben")] == pytest.approx(10.0 / PLA_FEST.Xt_MPa)
        assert moden[MODEN.index("druck_eben")] == pytest.approx(10.0 / PLA_FEST.Xc_MPa)

    def test_die_hauptspannungen_kommen_aus_der_zwei_mal_zwei_formel(self):
        """Gegenprobe gegen numpy: dieselben Eigenwerte, geschlossen gerechnet."""
        rng = np.random.default_rng(7)
        for _ in range(20):
            sxx, syy, txy = rng.normal(scale=20.0, size=3)
            spannungen = np.array([[sxx, syy, 0.0, 0.0, 0.0, txy]])
            moden = versagensmoden(spannungen, PLA_FEST)[0]
            eigen = np.linalg.eigvalsh(np.array([[sxx, txy], [txy, syy]]))
            assert moden[MODEN.index("zug_eben")] == pytest.approx(
                max(eigen[1], 0.0) / PLA_FEST.Xt_MPa
            )
            assert moden[MODEN.index("druck_eben")] == pytest.approx(
                abs(min(eigen[0], 0.0)) / PLA_FEST.Xc_MPa
            )

    def test_spannungsfrei_heisst_index_null(self):
        assert versagensindex(np.zeros((3, 6)), PLA_FEST).tolist() == [0.0, 0.0, 0.0]

    def test_der_index_waechst_linear_mit_der_spannung(self):
        eins = versagensindex(einachsig(10.0, 30.0)[None, :], PLA_FEST)[0]
        zwei = versagensindex(einachsig(20.0, 30.0)[None, :], PLA_FEST)[0]
        assert zwei == pytest.approx(2.0 * eins)

    def test_eine_falsche_form_wird_abgelehnt(self):
        with pytest.raises(ValueError, match="Form"):
            versagensindex(np.zeros((3, 5)), PLA_FEST)


class TestAuslastung:
    """Zwei Schreibweisen derselben Sache, und das Konzept benutzt beide.

    Im Abschnitt "Mathematische Festlegungen" steht `f <= 1/SF` mit den rohen
    Festigkeiten; im Abschnitt "Festigkeit" steht fuer die Schleife
    `g = Spannung / zulaessige Festigkeit` mit `G_k <= 1`. Es ist dasselbe:
    `g = f * SF`. Beide stehen als eigene Funktion da, damit niemand den
    Sicherheitsfaktor zweimal oder keinmal anwendet.
    """

    def test_auslastung_ist_der_index_mal_sicherheitsfaktor(self):
        spannungen = einachsig(10.0, 35.0)[None, :]
        f = versagensindex(spannungen, PLA_FEST)
        g = auslastung(spannungen, PLA)
        assert g[0] == pytest.approx(f[0] * PLA.sicherheitsfaktor)

    def test_die_grenze_ist_eins(self):
        """Bei SF = 2 ist die halbe Festigkeit gerade ausgeschoepft."""
        spannungen = np.array([[0.0, 0.0, 12.5, 0.0, 0.0, 0.0]])
        assert auslastung(spannungen, PLA)[0] == pytest.approx(1.0)

    def test_der_niedrige_materialwert_ist_strenger(self):
        """Konzept: "ueberschreitet der Index mit dem niedrigen Wert die Grenze,
        erscheint eine Warnung"."""
        profil = Werkstoffprofil(
            name="mit Streuung",
            steifigkeit=PLA_STEIF,
            festigkeit=PLA_FEST,
            dichte_t_mm3=1.24e-9,
            sicherheitsfaktor=2.0,
            streuung=Streuung(Zt=0.2, S=0.2, G13=0.0),
        )
        spannungen = np.array([[0.0, 0.0, 10.0, 0.0, 0.0, 0.0]])
        hoch = auslastung(spannungen, profil.mit_streuung("hoch"))[0]
        mittel = auslastung(spannungen, profil.mit_streuung("mittel"))[0]
        niedrig = auslastung(spannungen, profil.mit_streuung("niedrig"))[0]
        assert hoch < mittel < niedrig


class TestAusEinerEchtenLoesung:
    """Spannung aus einer geloesten Aufgabe, gegen die analytische Antwort.

    Die uebrigen Tests geben das Verschiebungsfeld vor und pruefen damit nur
    die Spannungsrechnung. Hier haengen Loeser, B-Matrix und Spannungsrechnung
    zusammen -- und genau dort lagen die Fehler, die das Projekt bisher
    gefunden hat: nicht in den Bausteinen, sondern zwischen ihnen.

    **Der Aufbau ist so gewaehlt, dass die Antwort exakt ist.** Gelagert wird
    nur die z-Verschiebung der Bodenflaeche; in x und y bleibt der Boden frei,
    also kann sich der Block ungehindert zusammenziehen. Dazu drei
    Freiheitsgrade gegen Starrkoerperbewegung. Unter gleichmaessigem Zug auf
    der Deckflaeche ist die Loesung dann einachsiger Zug -- `sigma_zz` gleich
    der aufgebrachten Spannung, alles andere null, in **jedem** Element.
    """

    def test_einachsiger_zug_ergibt_genau_die_aufgebrachte_spannung(self):
        from strukturoptimierer.fem.lasten import flaechenlast_auf_ebene

        gitter = Gitter(2, 2, 5, h_mm=1.0)
        hoehe = gitter.nelz * gitter.h_mm
        knoten = gitter.knotenkoordinaten()

        # z der ganzen Bodenflaeche; x und y nur so viel, wie
        # Starrkoerperbewegung und Drehung um z verhindert.
        boden = np.flatnonzero(knoten[:, 2] < 1e-9)
        gesperrt = list(3 * boden + 2)
        ecke = boden[np.lexsort((knoten[boden, 1], knoten[boden, 0]))][0]
        gesperrt += [3 * ecke, 3 * ecke + 1]
        zweite = boden[np.flatnonzero((knoten[boden, 1] < 1e-9) & (knoten[boden, 0] > 1e-9))][0]
        gesperrt += [3 * zweite + 1]

        operator = FEOperator(gitter, C_ORTHO, np.array(sorted(set(gesperrt)), dtype=np.int64))
        sigma0 = 7.5
        kraft = flaechenlast_auf_ebene(
            gitter, np.ones(gitter.nel, dtype=bool), 2, hoehe, (0.0, 0.0, sigma0)
        )
        u = operator.loese(np.ones(gitter.nel), kraft)

        spannungen = elementspannungen(operator, u)
        erwartet = np.array([0.0, 0.0, sigma0, 0.0, 0.0, 0.0])
        for e in range(gitter.nel):
            assert np.allclose(spannungen[e], erwartet, atol=1e-8 * sigma0), (
                f"Element {e}: {spannungen[e]}"
            )

    def test_der_index_dieser_loesung_ist_die_querzugmode(self):
        """Zug in Druckrichtung laeuft gegen Zt -- die Schwachstelle von FDM."""
        from strukturoptimierer.fem.lasten import flaechenlast_auf_ebene

        gitter = Gitter(2, 2, 4, h_mm=1.0)
        knoten = gitter.knotenkoordinaten()
        boden = np.flatnonzero(knoten[:, 2] < 1e-9)
        gesperrt = list(3 * boden + 2)
        ecke = boden[np.lexsort((knoten[boden, 1], knoten[boden, 0]))][0]
        gesperrt += [3 * ecke, 3 * ecke + 1]
        zweite = boden[np.flatnonzero((knoten[boden, 1] < 1e-9) & (knoten[boden, 0] > 1e-9))][0]
        gesperrt += [3 * zweite + 1]
        operator = FEOperator(gitter, C_ORTHO, np.array(sorted(set(gesperrt)), dtype=np.int64))

        sigma0 = 12.5  # genau die halbe Zt, bei SF = 2 also Auslastung 1
        kraft = flaechenlast_auf_ebene(
            gitter,
            np.ones(gitter.nel, dtype=bool),
            2,
            gitter.nelz * gitter.h_mm,
            (0.0, 0.0, sigma0),
        )
        u = operator.loese(np.ones(gitter.nel), kraft)
        spannungen = elementspannungen(operator, u)

        from strukturoptimierer.strength.versagen import fuehrende_mode

        assert np.all(fuehrende_mode(spannungen, PLA_FEST) == MODEN.index("zug_quer"))
        assert np.allclose(auslastung(spannungen, PLA), 1.0, atol=1e-6)
