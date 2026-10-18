"""Spannungen auf dem Tetraedernetz -- die Grundlage des Festigkeitsnachweises.

Konzept, Ebene 3 der Validierung: "**Auswertung.** Dieselbe
Festigkeitsformel wie in der Optimierung, aus dem Spannungstensor je
Element." Dafuer braucht das Tetraeder-FE Spannungen; bisher lieferte es nur
Verschiebung und Nachgiebigkeit.

**Warum diese Tests misstrauisch sind.** Das Konzept fuehrt unter "typische
Fehler" zwei Faelle, die hier beide lauern und beide **stille** falsche
Ergebnisse geben:

* "Ingenieurs- und Tensor-Scherung verwechselt: Faktor 2 in den
  Schubtermen." Die Normalspannungen stimmen dabei, nur der Schub ist um das
  Doppelte daneben -- und der Zwischenschichtschub ist eine der fuenf Moden
  des Versagensindex.
* "Reihenfolge der Freiheitsgrade vertauscht." Dann stehen `sigma_zz` und
  `sigma_yy` am falschen Platz, und `sigma_zz` ist genau die Komponente, auf
  die es bei FDM ankommt.

Geprueft wird deshalb gegen **Handrechnungen** und gegen das Hexaeder-FE,
nicht gegen sich selbst. Der Zugblock kommt aus `hilfen.zugversuch` -- er
traegt zwei teuer gelernte Korrekturen (echte Flaechenlast, Querverschiebung
nicht gemittelt), und ihn nachzubauen hiesse, beide noch einmal falsch
machen zu koennen.
"""

from __future__ import annotations

import numpy as np
import pytest

pytest.importorskip("skfem")

from hilfen import ISOTROP_TET, PLA_TET, zugversuch  # noqa: E402

from strukturoptimierer.validation.tetraeder_fe import tetspannungen  # noqa: E402

# Die Zugspannung, mit der `zugversuch` rechnet.
ZUGSPANNUNG = 10.0


class TestEinachsigerZug:
    """Die Spannung ist von Hand bekannt -- in jeder der drei Achsen."""

    @pytest.mark.parametrize("richtung", [0, 1, 2])
    def test_die_zugspannung_steht_an_der_richtigen_stelle(self, richtung: int):
        """**Der Test gegen vertauschte Komponenten.** Gezogen wird in einer
        Achse; genau die zugehoerige Voigt-Komponente muss die Zugspannung
        tragen, die beiden anderen Normalspannungen null.
        """
        z = zugversuch(PLA_TET, richtung=richtung)
        s = tetspannungen(z.basis, z.ergebnis.verschiebung, z.c_matrix)
        assert s.shape[1] == 6
        assert s[:, richtung].mean() == pytest.approx(ZUGSPANNUNG, rel=1e-3)
        for andere in (k for k in (0, 1, 2) if k != richtung):
            assert np.abs(s[:, andere]).max() < 0.02 * ZUGSPANNUNG

    @pytest.mark.parametrize("richtung", [0, 1, 2])
    def test_die_schubspannungen_bleiben_null(self, richtung: int):
        """Bei einachsigem Zug entlang einer Achse gibt es keinen Schub.

        Ein falscher Faktor 2 waere hier **nicht** zu sehen -- dafuer gibt es
        `TestDieIngenieursscherung`.
        """
        z = zugversuch(PLA_TET, richtung=richtung)
        s = tetspannungen(z.basis, z.ergebnis.verschiebung, z.c_matrix)
        assert np.abs(s[:, 3:]).max() < 0.02 * ZUGSPANNUNG

    def test_das_feld_hat_einen_wert_je_tetraeder(self):
        """Die Festigkeitsformel in `strength/` erwartet `(n, 6)`, einen Wert
        je Element -- das Konzept legt die Spannung am Elementmittelpunkt
        fest."""
        z = zugversuch(PLA_TET, richtung=2)
        s = tetspannungen(z.basis, z.ergebnis.verschiebung, z.c_matrix)
        assert s.shape == (z.ergebnis.anzahl_tetraeder, 6)


class TestDieIngenieursscherung:
    """Der Faktor 2, den das Konzept als typischen Fehler fuehrt.

    Geprueft wird gegen die **Definition**: Fuer eine aufgepraegte
    Verschiebung `u = (gamma * y, 0, 0)` ist die Ingenieursscherung
    `gamma_xy = gamma`, und es gilt `tau_xy = G_12 * gamma_xy`. Mit der
    Tensor-Scherung kaeme die Haelfte heraus -- und zwar lautlos.
    """

    def test_tau_ist_g_mal_gamma(self):
        from strukturoptimierer.material import steifigkeit
        from strukturoptimierer.validation.tetraeder_fe import (
            baue_basis,
            dof_richtungen,
            doflagen,
            quadernetz,
        )

        knoten, tets = quadernetz((4.0, 4.0, 4.0), 2)
        basis = baue_basis(knoten, tets, ordnung=2)
        orte, richtungen = doflagen(basis), dof_richtungen(basis)

        gamma = 1e-3
        u = np.zeros(basis.N)
        in_x = richtungen == 0
        u[in_x] = gamma * orte[in_x, 1]

        c = steifigkeit(ISOTROP_TET)
        s = tetspannungen(basis, u, c)
        # Die letzte Voigt-Komponente ist xy.
        assert s[:, 5] == pytest.approx(c[5, 5] * gamma, rel=1e-9)
        assert np.abs(s[:, :3]).max() < 1e-9 * ZUGSPANNUNG


class TestGegenDasHexaederFe:
    """Dieselbe Aufgabe, zwei ganz verschiedene Elemente.

    Die Hexaeder kommen aus `fem/`, die Tetraeder aus `validation/`, und sie
    teilen nur die Konstitutivmatrix. Treffen beide die Handrechnung, stimmt
    die Konvention in beiden -- und das ist mehr wert als jeder Vergleich
    einer Rechnung mit sich selbst.
    """

    def test_beide_treffen_die_einachsige_handrechnung(self):
        from strukturoptimierer.core.problem import Gitter
        from strukturoptimierer.fem.lasten import flaechenlast_auf_ebene
        from strukturoptimierer.fem.operator import FEOperator, simp_skalierung
        from strukturoptimierer.material import steifigkeit
        from strukturoptimierer.strength.spannung import elementspannungen

        z = zugversuch(PLA_TET, richtung=2)
        tet = tetspannungen(z.basis, z.ergebnis.verschiebung, z.c_matrix)

        # Derselbe Wuerfel (10 mm Kante), dieselbe Spannung in z, Hexaeder.
        gitter = Gitter(4, 4, 4, h_mm=2.5)
        kn = gitter.knotenkoordinaten()
        c = steifigkeit(PLA_TET)
        operator = FEOperator(gitter, c, gitter.freiheitsgrade(np.flatnonzero(kn[:, 2] < 1e-9)))
        kraft = flaechenlast_auf_ebene(
            gitter, np.ones(gitter.nel, dtype=bool), 2, 10.0, (0.0, 0.0, ZUGSPANNUNG)
        )
        u = operator.loese(simp_skalierung(np.ones(gitter.nel)), kraft)
        hexa = elementspannungen(operator, u)

        assert tet[:, 2].mean() == pytest.approx(ZUGSPANNUNG, rel=1e-3)
        assert hexa[:, 2].mean() == pytest.approx(ZUGSPANNUNG, rel=1e-2)


class TestFehlerbehandlung:
    def test_eine_falsche_konstitutivmatrix_wird_gemeldet(self):
        z = zugversuch(PLA_TET, richtung=2)
        with pytest.raises(ValueError, match="6x6"):
            tetspannungen(z.basis, z.ergebnis.verschiebung, np.eye(5))

    def test_ein_falsch_langer_verschiebungsvektor_wird_gemeldet(self):
        z = zugversuch(PLA_TET, richtung=2)
        with pytest.raises(ValueError, match="Freiheitsgrad"):
            tetspannungen(z.basis, np.zeros(z.basis.N + 1), z.c_matrix)
