# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die AMG-Hierarchie über mehrere Entwurfsschritte halten.

Bei 1 mm Voxelkante kostet der Hierarchieaufbau **20,75 s je
Iteration** -- 26 Prozent der ganzen Iteration -- obwohl sich die
Dichten von einem Entwurfsschritt zum nächsten kaum ändern.

Gemessen am Bauteil aus `examples`, wie die Krylov-Zahl mit dem Alter
der Hierarchie wächst:

    Alter (Entwurfsschritte)   0    1    3    5   10   20
    CG-Iterationen            27   31   33   36   41   51

Sie wächst langsam. Eine Hierarchie fünf Schritte zu halten kostet
etwa 15 Prozent mehr Krylov-Iterationen und spart vier Fünftel der
Aufbauzeit.

**Die Falle, und sie hat beim ersten Versuch zugeschlagen:**
`hierarchie.solve(b)` löst `A x = b` mit dem `A`, aus dem die
Hierarchie gebaut wurde -- also der **alten** Matrix. Das Residuum lag
bei 1,5 und fiel nur auf, weil es nachgeprüft wurde. Eine alte
Hierarchie darf ausschließlich als **Vorkonditionierer** dienen; gelöst
wird immer gegen die aktuelle Matrix.
"""

from __future__ import annotations

import numpy as np
import pytest

from voxwerk.core.problem import Gitter
from voxwerk.fem.loeser import (
    DECKEL_FAKTOR,
    DECKEL_UNTERGRENZE,
    HOECHSTALTER,
    KRYLOV_ANSTIEG,
    STANDARD_MAXIT,
    AmgLoeser,
    Vorkonditionierer,
    starrkoerpermoden,
)
from voxwerk.fem.operator import FEOperator, simp_skalierung


@pytest.fixture
def modell():
    gitter = Gitter(14, 8, 8, h_mm=1.0)
    c = np.eye(6) * 1000.0
    c[:3, :3] = np.array([[2000.0, 800.0, 800.0], [800.0, 2000.0, 800.0], [800.0, 800.0, 2000.0]])
    knoten = gitter.knotenkoordinaten()
    fest = np.flatnonzero(knoten[:, 0] <= 1e-9)
    gesperrt = np.concatenate([3 * fest, 3 * fest + 1, 3 * fest + 2])
    operator = FEOperator(gitter, c, gesperrt)
    kraft = np.zeros(operator.ndof)
    kraft[-3] = -1.0
    return operator, kraft, starrkoerpermoden(knoten)


def _matrix(operator, dichte):
    return operator.zusammenbauen(simp_skalierung(dichte))


class TestDieLoesungGiltDerAktuellenMatrix:
    """Die Zusage, auf die alles andere aufbaut."""

    def test_mit_alter_hierarchie_stimmt_die_loesung(self, modell):
        operator, kraft, moden = modell
        rng = np.random.default_rng(0)
        alt = _matrix(operator, np.full(operator.nel, 0.5))
        neu = _matrix(operator, np.clip(rng.uniform(0.2, 0.8, operator.nel), 1e-3, 1.0))

        vor = Vorkonditionierer(moden)
        vor.fuer(alt).solve(kraft)  # Hierarchie entsteht an `alt`
        u = vor.fuer(neu).solve(kraft)

        rest = np.linalg.norm(neu @ u - kraft) / np.linalg.norm(kraft)
        assert rest < 1e-7, f"Residuum {rest:.2e} -- gegen die falsche Matrix geloest?"

    def test_dieselbe_loesung_wie_mit_frischer_hierarchie(self, modell):
        operator, kraft, moden = modell
        rng = np.random.default_rng(1)
        alt = _matrix(operator, np.full(operator.nel, 0.5))
        neu = _matrix(operator, np.clip(rng.uniform(0.2, 0.8, operator.nel), 1e-3, 1.0))

        frisch = AmgLoeser(neu, moden).solve(kraft)
        vor = Vorkonditionierer(moden)
        vor.fuer(alt).solve(kraft)
        gehalten = vor.fuer(neu).solve(kraft)

        abstand = np.linalg.norm(frisch - gehalten) / np.linalg.norm(frisch)
        assert abstand < 1e-6

    def test_ein_unbrauchbares_residuum_wird_gemeldet(self, modell):
        """Die Nachpruefung muss auch mit gehaltener Hierarchie greifen."""
        operator, kraft, moden = modell
        matrix = _matrix(operator, np.full(operator.nel, 0.5))
        vor = Vorkonditionierer(moden)
        loeser = vor.fuer(matrix)
        loeser._maxit = 1
        with pytest.raises(RuntimeError, match="Residuum"):
            loeser.solve(kraft)


class TestWannNeuGebautWird:
    def test_der_erste_aufruf_baut(self, modell):
        operator, _, moden = modell
        vor = Vorkonditionierer(moden)
        vor.fuer(_matrix(operator, np.full(operator.nel, 0.5)))
        assert vor.aufbauten == 1

    def test_eine_winzige_aenderung_baut_nicht_neu(self, modell):
        operator, kraft, moden = modell
        dichte = np.full(operator.nel, 0.5)
        vor = Vorkonditionierer(moden)
        vor.fuer(_matrix(operator, dichte)).solve(kraft)
        dichte2 = dichte.copy()
        dichte2[0] = 0.51
        vor.fuer(_matrix(operator, dichte2)).solve(kraft)
        assert vor.aufbauten == 1

    def test_nach_dem_hoechstalter_wird_neu_gebaut(self, modell):
        """Auch wenn die Krylov-Zahl nicht auffaellt -- eine Obergrenze muss sein."""
        operator, kraft, moden = modell
        dichte = np.full(operator.nel, 0.5)
        vor = Vorkonditionierer(moden)
        # Ein Aufbau, danach HOECHSTALTER Wiederverwendungen -- der
        # Aufruf danach baut neu.
        for _ in range(HOECHSTALTER + 2):
            vor.fuer(_matrix(operator, dichte)).solve(kraft)
        assert vor.aufbauten == 2

    def test_eine_grosse_aenderung_baut_neu(self, modell):
        """Steigt die Krylov-Zahl deutlich, taugt die alte Hierarchie nicht mehr."""
        operator, kraft, moden = modell
        rng = np.random.default_rng(2)
        vor = Vorkonditionierer(moden)
        vor.fuer(_matrix(operator, np.full(operator.nel, 0.5))).solve(kraft)
        # Ein voellig anderes Dichtefeld mit grossem Kontrast.
        wild = np.where(rng.uniform(0, 1, operator.nel) > 0.5, 1.0, 1e-6)
        vor.fuer(_matrix(operator, wild)).solve(kraft)
        vor.fuer(_matrix(operator, wild)).solve(kraft)
        assert vor.aufbauten >= 2

    def test_frisch_erzwingen_baut_immer(self, modell):
        """Die Schlussrechnung braucht eine Hierarchie zur aktuellen Matrix."""
        operator, kraft, moden = modell
        dichte = np.full(operator.nel, 0.5)
        vor = Vorkonditionierer(moden)
        vor.fuer(_matrix(operator, dichte)).solve(kraft)
        vor.fuer(_matrix(operator, dichte), frisch=True).solve(kraft)
        assert vor.aufbauten == 2


class TestDieKonstantenStehenFest:
    def test_das_hoechstalter_ist_endlich(self):
        assert 1 <= HOECHSTALTER <= 100

    def test_der_anstieg_ist_groesser_als_eins(self):
        """Unter 1 wuerde jede Iteration neu bauen, bei 1 schon Rauschen."""
        assert KRYLOV_ANSTIEG > 1.0


class TestDerLaufBleibtBrauchbar:
    def test_die_voreinstellung_baut_frische_hierarchien(self):
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415
        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus

        lauf = fuehre_lauf_aus(_kragarm(), konstanten=Konstanten(max_iterationen=1))
        assert lauf.funktionale._vorkonditionierer is None

    def test_dasselbe_ergebnis_wie_ohne_halten(self):
        from tests.test_warmstart_fortsetzen import _kragarm  # noqa: PLC0415
        from voxwerk.optimize import Konstanten
        from voxwerk.optimize.lauf import fuehre_lauf_aus

        # Beide ausdruecklich mit AMG: Das Halten gilt der AMG-Hierarchie,
        # und oberhalb der Grenze ist der Standard seit dem 03.11.2026 das
        # Mehrgitter. Verglichen wird gehalten gegen frisch, gleiches Verfahren.
        aufgabe = _kragarm()
        konstanten = Konstanten(max_iterationen=8)
        ohne = fuehre_lauf_aus(
            aufgabe, konstanten=konstanten, verfahren="amg", hierarchie_halten=False
        )
        mit = fuehre_lauf_aus(
            aufgabe, konstanten=konstanten, verfahren="amg", hierarchie_halten=True
        )
        a = ohne.ergebnis.nachgiebigkeit
        b = mit.ergebnis.nachgiebigkeit
        assert abs(b - a) / a < 1e-4, f"ohne {a}, mit {b}"
        assert np.allclose(ohne.ergebnis.dichte, mit.ergebnis.dichte, atol=1e-3)


class TestEineVeralteteHierarchieDarfDenLaufNichtKillen:
    """Der Sprung, den die Tests der langsamen Veraenderung nie machen.

    Aufgefallen ist es bei der Kreuzbewertung zweier Entwuerfe, die sich in
    12 Prozent der Zellen unterscheiden: Die Hierarchie des einen diente als
    Vorkonditionierer fuer die Matrix des anderen, das CG kam in 2000
    Iterationen nicht an (Residuum 10,55), und `AmgLoeser.solve` warf. Die
    Regel "bei steigender Krylov-Zahl neu bauen" greift erst **nach** dem
    Loesen -- und das Loesen selbst war es, das scheiterte.

    In einem Lauf, der drei Stunden rechnet, wuerde ein einziger grosser
    Sprung des Entwurfs (etwa ein beta-Schritt) alles wegwerfen. Gehalten
    wird die Hierarchie nur, um Zeit zu sparen; sie darf nie der Grund sein,
    dass ein Lauf stirbt.
    """

    def _stagnierendes_cg(self, monkeypatch):
        """Ein CG, das nicht ankommt -- der Zustand mit der veralteten Hierarchie."""
        import scipy.sparse.linalg as sla

        aufrufe = {"n": 0}

        def faules_cg(a, b, *args, **kwargs):
            aufrufe["n"] += 1
            return np.zeros_like(b), 1

        monkeypatch.setattr(sla, "cg", faules_cg)
        return aufrufe

    def test_ein_gescheiterter_gehaltener_weg_wird_frisch_wiederholt(self, modell, monkeypatch):
        operator, kraft, moden = modell
        dichte = np.full(operator.nel, 0.5)
        vor = Vorkonditionierer(moden)
        vor.fuer(_matrix(operator, dichte)).solve(kraft)  # baut
        aufrufe = self._stagnierendes_cg(monkeypatch)

        u = vor.fuer(_matrix(operator, dichte * 0.9)).solve(kraft)  # gehalten, scheitert

        assert aufrufe["n"] == 1, "Der gehaltene Weg sollte genau einmal versucht worden sein."
        rest = np.linalg.norm(_matrix(operator, dichte * 0.9) @ u - kraft) / np.linalg.norm(kraft)
        assert rest < 1e-6, f"Die Wiederholung mit frischer Hierarchie ist falsch: {rest:.1e}"

    def test_danach_ist_die_hierarchie_frisch(self, modell, monkeypatch):
        operator, kraft, moden = modell
        dichte = np.full(operator.nel, 0.5)
        vor = Vorkonditionierer(moden)
        vor.fuer(_matrix(operator, dichte)).solve(kraft)
        self._stagnierendes_cg(monkeypatch)
        vor.fuer(_matrix(operator, dichte * 0.9)).solve(kraft)
        assert vor.aufbauten == 2, "Die Wiederholung muss als Neuaufbau zaehlen."

    def test_die_frische_hierarchie_wird_weiter_gehalten(self, modell, monkeypatch):
        """Sonst baute jede Iteration nach einem Sprung wieder neu."""
        operator, kraft, moden = modell
        dichte = np.full(operator.nel, 0.5)
        vor = Vorkonditionierer(moden)
        vor.fuer(_matrix(operator, dichte)).solve(kraft)
        aufrufe = self._stagnierendes_cg(monkeypatch)
        vor.fuer(_matrix(operator, dichte * 0.9)).solve(kraft)  # scheitert, baut neu
        monkeypatch.undo()
        vor.fuer(_matrix(operator, dichte * 0.85)).solve(kraft)
        assert vor.aufbauten == 2
        assert aufrufe["n"] == 1

    def test_scheitert_auch_die_frische_hierarchie_bleibt_der_fehler(self, modell):
        """Eine wirklich unloesbare Aufgabe darf nicht still durchgehen."""
        operator, kraft, moden = modell
        matrix = _matrix(operator, np.full(operator.nel, 0.5))
        vor = Vorkonditionierer(moden, maxit=1)
        with pytest.raises(RuntimeError, match="Residuum"):
            vor.fuer(matrix).solve(kraft)

    def test_ein_frischer_weg_wird_nicht_wiederholt(self, modell, monkeypatch):
        """Nur der gehaltene Weg bekommt einen zweiten Versuch."""
        operator, kraft, moden = modell
        vor = Vorkonditionierer(moden, maxit=1)
        matrix = _matrix(operator, np.full(operator.nel, 0.5))
        with pytest.raises(RuntimeError, match="Residuum"):
            vor.fuer(matrix).solve(kraft)
        assert vor.aufbauten == 1


def _cg_mitschneiden(monkeypatch):
    """Das echte CG, aber mit Protokoll: welche Grenze, wie viele Schritte."""
    import scipy.sparse.linalg as sla

    echt = sla.cg
    aufrufe: list[dict[str, int]] = []

    def protokolliertes_cg(a, b, *args, **kwargs):
        eintrag = {"maxiter": int(kwargs["maxiter"]), "schritte": 0}
        aufrufe.append(eintrag)
        weiter = kwargs.pop("callback", None)

        def zaehle(x):
            eintrag["schritte"] += 1
            if weiter is not None:
                weiter(x)

        return echt(a, b, *args, callback=zaehle, **kwargs)

    monkeypatch.setattr(sla, "cg", protokolliertes_cg)
    return aufrufe


class TestDerGehalteneWegHatEinenDeckel:
    """Eine gehaltene Hierarchie darf nur wenig mehr kosten als eine frische.

    Gemessen im vollen 1-mm-Lauf (150 Iterationen, `ergebnisse/amg_150_*`):
    Gehalten 16.827 s gegen 12.505 s frisch. 13 Ausreisser, vor allem direkt
    nach beta-Spruengen (2.059 s, 1.610 s, 1.002 s), trugen 7.036 s. An
    einem Kragbalken nachgestellt: Bei der Suchtoleranz 1e-4 braucht das CG
    mit alter Hierarchie 1.304 Schritte gegen 13 frisch -- und **kommt an**.
    Es scheitert also nicht einmal, der Rueckfall greift nie; es ist nur
    hundertmal so teuer.
    """

    def _gehalten_nach_sprung(self, modell, monkeypatch, toleranz=1e-8):
        operator, kraft, moden = modell
        rng = np.random.default_rng(3)
        vor = Vorkonditionierer(moden, toleranz=toleranz)
        vor.fuer(_matrix(operator, np.full(operator.nel, 0.5))).solve(kraft)  # baut
        frisch = vor._krylov_frisch
        wild = _matrix(operator, np.where(rng.uniform(0, 1, operator.nel) > 0.5, 1.0, 1e-3))
        aufrufe = _cg_mitschneiden(monkeypatch)
        loeser = vor.fuer(wild)
        u = loeser.solve(kraft)
        return vor, frisch, aufrufe, wild, kraft, u, loeser

    def test_nach_einem_sprung_bricht_das_cg_am_deckel_ab(self, modell, monkeypatch):
        _, frisch, aufrufe, *_ = self._gehalten_nach_sprung(modell, monkeypatch)
        deckel = max(DECKEL_UNTERGRENZE, int(DECKEL_FAKTOR * frisch))
        assert len(aufrufe) == 1, "Der gehaltene Weg sollte genau einmal versucht worden sein."
        assert aufrufe[0]["maxiter"] == deckel
        assert aufrufe[0]["schritte"] <= deckel

    def test_danach_wird_genau_einmal_frisch_gebaut(self, modell, monkeypatch):
        vor, *_ = self._gehalten_nach_sprung(modell, monkeypatch)
        assert vor.aufbauten == 2

    def test_die_loesung_gilt_der_aktuellen_matrix(self, modell, monkeypatch):
        *_, wild, kraft, u, _ = self._gehalten_nach_sprung(modell, monkeypatch)
        rest = np.linalg.norm(wild @ u - kraft) / np.linalg.norm(kraft)
        assert rest < 1e-7, f"Residuum {rest:.2e}"

    def test_nach_dem_rueckfall_hat_der_loeser_keinen_deckel(self, modell, monkeypatch):
        """Derselbe Loeser loest danach weiter (Lastfaelle, Adjungierte) -- frisch, ohne Deckel."""
        *_, loeser = self._gehalten_nach_sprung(modell, monkeypatch)
        assert loeser.neu_gebaut
        assert loeser._maxit == STANDARD_MAXIT

    def test_ein_frischer_loeser_hat_keinen_deckel(self, modell):
        operator, kraft, moden = modell
        vor = Vorkonditionierer(moden)
        loeser = vor.fuer(_matrix(operator, np.full(operator.nel, 0.5)))
        loeser.solve(kraft)
        assert loeser.neu_gebaut
        assert loeser._maxit == STANDARD_MAXIT

    def test_der_deckel_liegt_nie_ueber_der_grenze_des_aufrufers(self, modell, monkeypatch):
        operator, kraft, moden = modell
        dichte = np.full(operator.nel, 0.5)
        vor = Vorkonditionierer(moden, maxit=DECKEL_UNTERGRENZE // 2 + 20)
        vor.fuer(_matrix(operator, dichte)).solve(kraft)
        aufrufe = _cg_mitschneiden(monkeypatch)
        vor.fuer(_matrix(operator, dichte)).solve(kraft)
        assert aufrufe[0]["maxiter"] <= DECKEL_UNTERGRENZE // 2 + 20

    def test_bei_unveraenderter_matrix_bleibt_alles_wie_es_war(self, modell, monkeypatch):
        operator, kraft, moden = modell
        matrix = _matrix(operator, np.full(operator.nel, 0.5))
        frisch = AmgLoeser(matrix, moden).solve(kraft)
        vor = Vorkonditionierer(moden)
        vor.fuer(matrix).solve(kraft)
        aufrufe = _cg_mitschneiden(monkeypatch)
        for _ in range(3):
            u = vor.fuer(matrix).solve(kraft)
        assert vor.aufbauten == 1
        assert len(aufrufe) == 3
        assert np.linalg.norm(u - frisch) / np.linalg.norm(frisch) < 1e-6


class TestDieDeckelkonstanten:
    def test_der_faktor_laesst_den_normalen_anstieg_zu(self):
        """Unter KRYLOV_ANSTIEG wuerde der Deckel schon im Normalbetrieb greifen."""
        assert DECKEL_FAKTOR > KRYLOV_ANSTIEG

    def test_die_untergrenze_ist_positiv(self):
        assert DECKEL_UNTERGRENZE >= 1
