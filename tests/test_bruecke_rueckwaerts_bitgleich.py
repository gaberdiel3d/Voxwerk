# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Der Rückwärtsweg der Brücke gegen die eingefrorene Referenz: vorwärts bitgleich, rückwärts nahe.

Seit 13.11.2026 bündelt der Rückwärtsweg die Gewichte je Verschiebung (siehe
`test_bruecke_rueckwaerts_buendeln.py`). Die Summationsreihenfolge ändert sich; rückwärts gilt
deshalb `_nahe` (1e-11 relativ) statt `_gleich`. Unten stehen die Tests der Stufe vom 03.11.2026
mit ihrer Bedingung "bitgleich", soweit sie noch gilt.

Alte Fassung des Kopfs:

Am 03.11.2026 wurde `Ueberhangfilter._bruecken_rueckwaerts` auf die im Spike
`spikes/bruecke_buendeln.py` gemessene Fassung D umgestellt: dieselbe
Elementrechnung in weniger NumPy-Aufrufen (Terme eines Paares und
Adjungierte gestapelt, Division und Quadratkette für `u^P` und `u^(P-1)`
geteilt, Zurückstreuen nur auf dem Ausschnitt). Gemessen am 1-mm-Zustand:
Brücke rückwärts 9,29 s -> 6,62 s.

Bedingung für die Umstellung war **Bitgleichheit** (`np.array_equal`). Damit
der Vergleich gegen den echten alten Algorithmus läuft und nicht gegen sich
selbst, steht die alte Fassung unten als eingefrorene Kopie.

Die Bitgleichheitstests (alles außer `TestHochMehrere`) waren schon vor der
Umstellung grün -- sie verglichen dann den Produktcode mit seiner eigenen
Kopie. Rot war vorher nur `TestHochMehrere` (die Funktion gab es nicht).
"""

from __future__ import annotations

from collections.abc import Sequence
from types import MethodType

import numpy as np
import pytest

from voxwerk.core import Gitter, Zonen
from voxwerk.manufacturing.ueberhang import (
    GROESSTE_GANZE_POTENZ,
    Durchlauf,
    Ueberhangfilter,
)

# --------------------------------------------------------------------------- #
# Referenz: Stand vor 03.11.2026 (Commit 9dd75bb), unverändert kopiert.
# Nicht anpassen -- diese Funktionen sind der Maßstab, nicht der Prüfling.
# --------------------------------------------------------------------------- #

_REF_GROESSTE_GANZE_POTENZ = 64


def _hoch_referenz(basis: np.ndarray, exponent: float) -> np.ndarray:
    """Referenz: Stand vor 03.11.2026 (`ueberhang._hoch`)."""
    n = int(exponent)
    if n != exponent or not 2 <= n <= _REF_GROESSTE_GANZE_POTENZ:
        return basis**exponent
    ergebnis = None
    quadrat = basis
    while True:
        if n & 1:
            ergebnis = quadrat if ergebnis is None else ergebnis * quadrat
        n >>= 1
        if not n:
            return ergebnis
        quadrat = quadrat * quadrat


def _versetzt_zurueck_referenz(wert: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """Referenz: Stand vor 03.11.2026 (`ueberhang._versetzt_zurueck`)."""
    aus = np.zeros_like(wert)
    ny, nx = wert.shape
    ya, yb = max(0, -dy), min(ny, ny - dy)
    xa, xb = max(0, -dx), min(nx, nx - dx)
    if ya < yb and xa < xb:
        aus[ya + dy : yb + dy, xa + dx : xb + dx] = wert[ya:yb, xa:xb]
    return aus


def _normierter_anteil_referenz(
    self: Ueberhangfilter, terme: list[np.ndarray], q: float
) -> tuple[np.ndarray, np.ndarray]:
    """Referenz: Stand vor 03.11.2026 (`Ueberhangfilter._normierter_anteil`)."""
    groesster = np.abs(terme[0])
    for weiterer in terme[1:]:
        groesster = np.maximum(groesster, np.abs(weiterer))

    if not np.any(groesster):
        return np.zeros_like(groesster), np.ones_like(groesster)
    gilt = groesster > 0.0
    teiler = np.where(gilt, groesster, 1.0)
    normiert = np.zeros_like(groesster)
    for term in terme:
        normiert = normiert + _hoch_referenz(term / teiler, self.p)

    sicher = np.where(gilt, normiert, 1.0)
    vorfaktor = np.where(gilt, teiler ** (self.p / q - 1.0) * sicher ** (1.0 / q - 1.0), 0.0)
    return vorfaktor, teiler


def _bruecken_rueckwaerts_referenz(
    self: Ueberhangfilter,
    schicht: int,
    feld: np.ndarray,
    lauf: Durchlauf,
    nach_traeger_liste: Sequence[np.ndarray],
    nach_x_liste: Sequence[np.ndarray],
    gewichte=None,  # nur damit `backward_many` sie mitgeben darf; die Referenz rechnet selbst
) -> list[np.ndarray]:
    """Referenz: Stand vor 03.11.2026 (`Ueberhangfilter._bruecken_rueckwaerts`).

    `_brueckenvorrat` und `_brueckenkandidat` kommen aus dem Filter; sie sind
    von der Umstellung nicht berührt und werden auch vorwärts benutzt.
    """
    gross_xi = lauf.gross_xis[schicht]
    anker = lauf.anker[schicht]
    bruecke = lauf.bruecken[schicht]
    rho = feld[schicht]

    vor, teiler = _normierter_anteil_referenz(self, [gross_xi, bruecke], self.p)
    gemeinsam_gross = _hoch_referenz(gross_xi / teiler, self.p - 1.0)
    nach_gross_xi_liste = [nt * gemeinsam_gross * vor for nt in nach_traeger_liste]

    nach_anker_liste = [np.zeros_like(anker) for _ in nach_traeger_liste]
    for (dy, dx), a_max, b_max, paare in self._brueckengruppen:
        vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
        for a, b in paare:
            k = self._brueckenkandidat(vorrat, a, b)
            if not np.any(k.wert):
                continue
            gemeinsam_k = _hoch_referenz(k.wert / teiler, self.p - 1.0)
            if not np.any(gemeinsam_k):
                continue

            vor_k, teiler_k = _normierter_anteil_referenz(self, k.terme, k.q)
            links = _hoch_referenz(vorrat.anker[-a] / teiler_k, self.p - 1.0)
            rechts = _hoch_referenz(vorrat.anker[b] / teiler_k, self.p - 1.0)
            versaetze = range(-(a - 1), b)
            spannen = [
                _hoch_referenz(vorrat.rho[versatz] / teiler_k, self.p - 1.0)
                for versatz in versaetze
            ]

            for nummer, nach_traeger in enumerate(nach_traeger_liste):
                nach_k = nach_traeger * vor * gemeinsam_k
                faktor = nach_k * self.p / k.q * vor_k
                nach_anker_liste[nummer] += _versetzt_zurueck_referenz(
                    faktor * links, -a * dy, -a * dx
                )
                nach_anker_liste[nummer] += _versetzt_zurueck_referenz(
                    faktor * rechts, b * dy, b * dx
                )
                for versatz, spanne in zip(versaetze, spannen, strict=True):
                    nach_x_liste[nummer][schicht] += _versetzt_zurueck_referenz(
                        faktor * spanne, versatz * dy, versatz * dx
                    )

    r_a = rho - gross_xi
    wurzel_a = np.sqrt(r_a * r_a + self.eps)
    ergebnis = []
    for nummer, nach_anker in enumerate(nach_anker_liste):
        gesetzt = np.where(self._leer[schicht], 0.0, nach_anker)
        nach_x_liste[nummer][schicht] += gesetzt * 0.5 * (1.0 - r_a / wurzel_a)
        ergebnis.append(nach_gross_xi_liste[nummer] + gesetzt * 0.5 * (1.0 + r_a / wurzel_a))
    return ergebnis


# --------------------------------------------------------------------------- #
# Fälle
# --------------------------------------------------------------------------- #


def _filter(
    nelx: int, nely: int, nelz: int, h_mm: float, laenge_mm: float, zonen_setzen: bool
) -> Ueberhangfilter:
    gitter = Gitter(nelx, nely, nelz, h_mm=h_mm)
    form = (nelz, nely, nelx)
    fest = np.zeros(form, dtype=bool)
    leer = np.zeros(form, dtype=bool)
    if zonen_setzen:
        fest[2, 1:3, 2] = True  # schwebender Schutz als möglicher Anker
        leer[3, 2:4, 4:6] = True  # Lücke mitten in einer Brückenschicht
        leer[0, 0, :] = True  # leere Randreihe auf dem Bett
    zonen = Zonen(aktiv=~(fest | leer).ravel(), fest=fest.ravel(), leer=leer.ravel())
    return Ueberhangfilter(gitter, zonen, winkel_grad=45.0, bruecken_laenge_mm=laenge_mm)


def _mit_referenz(filt: Ueberhangfilter) -> Ueberhangfilter:
    """Derselbe Filter, aber mit der eingefrorenen alten Fassung (an der Instanz)."""
    filt._bruecken_rueckwaerts = MethodType(  # type: ignore[method-assign]
        _bruecken_rueckwaerts_referenz, filt
    )
    return filt


# (Gitter, h, Brückenlänge, Zonen): Achsen- und Diagonalschritte verschieden lang.
FAELLE = {
    "9x7x6 h1 L4": (9, 7, 6, 1.0, 4.0, False),
    "10x8x6 h1 L6 fest+leer": (10, 8, 6, 1.0, 6.0, True),
    "12x6x5 h0,5 L3,5": (12, 6, 5, 0.5, 3.5, False),
    "8x8x5 h2 L6 (kurze Diagonale)": (8, 8, 5, 2.0, 6.0, False),
    "11x9x7 h1 L8 fest+leer (lange Brücken)": (11, 9, 7, 1.0, 8.0, True),
}


def _entwuerfe(n: int, rng: np.random.Generator) -> dict[str, np.ndarray]:
    """Grau, scharf, mit Nullbereich (Kandidaten überall null) und ganz leer."""
    grau = rng.uniform(0.2, 0.9, n)
    scharf = (rng.uniform(0.0, 1.0, n) > 0.4).astype(np.float64)
    scharf = np.clip(scharf + rng.uniform(-1e-3, 1e-3, n), 0.0, 1.0)
    halb_null = grau.copy()
    halb_null[: n // 2] = 0.0
    return {
        "grau": grau,
        "scharf": scharf,
        "halb null": halb_null,
        "null": np.zeros(n),
        "eins": np.ones(n),
    }


def _gleich(a: Sequence[np.ndarray], b: Sequence[np.ndarray]) -> bool:
    return len(a) == len(b) and all(np.array_equal(x, y) for x, y in zip(a, b, strict=True))


def _nahe(a: Sequence[np.ndarray], b: Sequence[np.ndarray]) -> bool:
    """Gleich bis auf die Summationsreihenfolge des gebuendelten Rueckwaertswegs (13.11.2026)."""
    return len(a) == len(b) and all(
        np.allclose(x, y, rtol=1e-11, atol=1e-12 * max(1.0, float(np.max(np.abs(y), initial=0.0))))
        for x, y in zip(a, b, strict=True)
    )


# --------------------------------------------------------------------------- #
# (a) backward_many gegen die Referenz
# --------------------------------------------------------------------------- #


class TestBackwardManyBitgleichZurReferenz:
    @pytest.mark.parametrize("fall", list(FAELLE))
    @pytest.mark.parametrize("anzahl", [1, 3])
    def test_np_array_equal(self, fall: str, anzahl: int):
        argumente = FAELLE[fall]
        neu = _filter(*argumente)
        alt = _mit_referenz(_filter(*argumente))
        rng = np.random.default_rng(20261103)
        for name, x in _entwuerfe(neu.n_aktiv, rng).items():
            gs = [rng.standard_normal(neu.n_aktiv) for _ in range(anzahl)]
            assert np.array_equal(neu.forward(x), alt.forward(x)), name
            ergebnis_neu = neu.backward_many(x, gs)
            ergebnis_alt = alt.backward_many(x, gs)
            assert _nahe(ergebnis_neu, ergebnis_alt), f"{fall}, {name}"

    def test_die_faelle_haben_wirklich_bruecken(self):
        """Sonst prüfte (a) nur den Weg ohne Brückenterm."""
        for fall, argumente in FAELLE.items():
            assert len(_filter(*argumente).brueckenpaare) >= 4, fall

    def test_anderer_strafexponent(self):
        """P = 7 (ungerade Bits anders als bei 40) und P = 2,5 (Rückfall auf pow)."""
        for p in (7.0, 2.5, 3.0):
            gitter = Gitter(9, 7, 6, h_mm=1.0)
            zonen = Zonen(
                aktiv=np.ones(gitter.nel, bool),
                fest=np.zeros(gitter.nel, bool),
                leer=np.zeros(gitter.nel, bool),
            )
            neu = Ueberhangfilter(gitter, zonen, p=p, bruecken_laenge_mm=4.0)
            alt = _mit_referenz(Ueberhangfilter(gitter, zonen, p=p, bruecken_laenge_mm=4.0))
            rng = np.random.default_rng(7)
            x = rng.uniform(0.2, 0.9, neu.n_aktiv)
            gs = [rng.standard_normal(neu.n_aktiv) for _ in range(3)]
            assert _nahe(neu.backward_many(x, gs), alt.backward_many(x, gs)), p


# --------------------------------------------------------------------------- #
# (d) Direkter Aufruf: Zurückschreiben in nach_x, Schichtgrenzen, Reihenfolge
# --------------------------------------------------------------------------- #


def _direkt(
    filt: Ueberhangfilter,
    funktion,
    schicht: int,
    feld: np.ndarray,
    lauf: Durchlauf,
    nach_traeger: list[np.ndarray],
    nach_x_vorher: list[np.ndarray],
) -> tuple[list[np.ndarray], list[np.ndarray]]:
    nach_x = [n.copy() for n in nach_x_vorher]
    ergebnis = funktion(filt, schicht, feld, lauf, [n.copy() for n in nach_traeger], nach_x)
    return ergebnis, nach_x


class TestZurueckschreibenInNachX:
    """`nach_x[schicht]` wird gestapelt bearbeitet und am Ende zurückgeschrieben."""

    @pytest.mark.parametrize("fall", ["10x8x6 h1 L6 fest+leer", "12x6x5 h0,5 L3,5"])
    @pytest.mark.parametrize("anzahl", [1, 2, 3])
    def test_jede_schicht_bitgleich_und_die_anderen_unberuehrt(self, fall: str, anzahl: int):
        filt = _filter(*FAELLE[fall])
        rng = np.random.default_rng(11)
        x = rng.uniform(0.2, 0.9, filt.n_aktiv)
        feld, lauf = filt._lauf_zu(x)
        form = feld.shape
        for schicht in range(filt.bettschicht + 1, form[0]):  # unterste bis oberste
            nach_traeger = [rng.standard_normal(form[1:]) for _ in range(anzahl)]
            # Vorbelegt, auch in den anderen Schichten: Dort darf sich nichts ändern.
            nach_x_vorher = [rng.standard_normal(form) for _ in range(anzahl)]
            neu = _direkt(
                filt,
                Ueberhangfilter._bruecken_rueckwaerts,
                schicht,
                feld,
                lauf,
                nach_traeger,
                nach_x_vorher,
            )
            alt = _direkt(
                filt,
                _bruecken_rueckwaerts_referenz,
                schicht,
                feld,
                lauf,
                nach_traeger,
                nach_x_vorher,
            )
            assert _nahe(neu[0], alt[0]), f"Rückgabe, Schicht {schicht}"
            assert _nahe(neu[1], alt[1]), f"nach_x, Schicht {schicht}"
            andere = np.arange(form[0]) != schicht
            for vorher, nachher in zip(nach_x_vorher, neu[1], strict=True):
                assert np.array_equal(vorher[andere], nachher[andere])

    def test_die_eingaben_bleiben_unberuehrt(self):
        filt = _filter(*FAELLE["9x7x6 h1 L4"])
        rng = np.random.default_rng(12)
        x = rng.uniform(0.2, 0.9, filt.n_aktiv)
        feld, lauf = filt._lauf_zu(x)
        nach_traeger = [rng.standard_normal(feld.shape[1:]) for _ in range(3)]
        kopie = [n.copy() for n in nach_traeger]
        feld_kopie = feld.copy()
        nach_x = [np.zeros_like(feld) for _ in range(3)]
        filt._bruecken_rueckwaerts(3, feld, lauf, nach_traeger, nach_x)
        assert _gleich(nach_traeger, kopie)
        assert np.array_equal(feld, feld_kopie)

    def test_die_reihenfolge_der_adjungierten_bleibt(self):
        """Vertauschte Adjungierte geben dieselben Felder in vertauschter Folge."""
        filt = _filter(*FAELLE["10x8x6 h1 L6 fest+leer"])
        rng = np.random.default_rng(13)
        x = rng.uniform(0.2, 0.9, filt.n_aktiv)
        feld, lauf = filt._lauf_zu(x)
        nach_traeger = [rng.standard_normal(feld.shape[1:]) for _ in range(3)]
        nach_x_vorher = [rng.standard_normal(feld.shape) for _ in range(3)]
        funktion = Ueberhangfilter._bruecken_rueckwaerts
        gerade = _direkt(filt, funktion, 3, feld, lauf, nach_traeger, nach_x_vorher)
        folge = [2, 0, 1]
        vertauscht = _direkt(
            filt,
            funktion,
            3,
            feld,
            lauf,
            [nach_traeger[i] for i in folge],
            [nach_x_vorher[i] for i in folge],
        )
        assert _gleich(vertauscht[0], [gerade[0][i] for i in folge])
        assert _gleich(vertauscht[1], [gerade[1][i] for i in folge])

    def test_alle_terme_null(self):
        """Anker und Dichte überall 1: im Innern alle Terme 0 und der Vorfaktor null.

        Am Rand bleiben Terme 1 stehen (außerhalb des Gitters liegt nichts),
        daher läuft hier der Zweig `gilt = False` je Zelle, nicht der
        Sprung über ein ganzes Paar.
        """
        filt = _filter(*FAELLE["9x7x6 h1 L4"])
        rng = np.random.default_rng(14)
        x = rng.uniform(0.2, 0.9, filt.n_aktiv)
        feld, lauf = filt._lauf_zu(x)
        schicht = 3
        feld = feld.copy()
        feld[schicht] = 1.0
        anker = list(lauf.anker)
        anker[schicht] = np.ones_like(feld[schicht])
        lauf = lauf._replace(anker=anker)
        nach_traeger = [rng.standard_normal(feld.shape[1:]) for _ in range(3)]
        nach_x_vorher = [rng.standard_normal(feld.shape) for _ in range(3)]
        neu = _direkt(
            filt,
            Ueberhangfilter._bruecken_rueckwaerts,
            schicht,
            feld,
            lauf,
            nach_traeger,
            nach_x_vorher,
        )
        alt = _direkt(
            filt, _bruecken_rueckwaerts_referenz, schicht, feld, lauf, nach_traeger, nach_x_vorher
        )
        assert _nahe(neu[0], alt[0])
        assert _nahe(neu[1], alt[1])


class TestNormierterAnteil:
    def test_bitgleich_zur_referenz(self):
        filt = _filter(*FAELLE["9x7x6 h1 L4"])
        rng = np.random.default_rng(15)
        for anzahl in (2, 5, 9):
            terme = [rng.uniform(-0.01, 1.0, (7, 9)) for _ in range(anzahl)]
            terme[0][0, :3] = 0.0
            for t in terme[1:]:
                t[0, :3] = 0.0  # Spalten, in denen alle Terme null sind
            terme[1][2, 2] = 1e-9  # sehr klein
            for q in (filt.p, filt.q, filt.p + 1.3):
                neu = filt._normierter_anteil(terme, q)
                alt = _normierter_anteil_referenz(filt, terme, q)
                assert _gleich(neu, alt), (anzahl, q)

    def test_alle_null(self):
        filt = _filter(*FAELLE["9x7x6 h1 L4"])
        terme = [np.zeros((3, 4)) for _ in range(3)]
        neu = filt._normierter_anteil(terme, filt.q)
        alt = _normierter_anteil_referenz(filt, terme, filt.q)
        assert _gleich(neu, alt)


# --------------------------------------------------------------------------- #
# (b) Gemeinsame Quadratkette für mehrere Exponenten
# --------------------------------------------------------------------------- #


def _basen() -> dict[str, np.ndarray]:
    rng = np.random.default_rng(16)
    werte = rng.uniform(-0.3, 1.0, 600)
    werte[:20] = 0.0
    werte[20:40] = -0.0
    werte[40:60] = 10.0 ** rng.uniform(-300.0, -8.0, 20)  # sehr klein, bis subnormal
    werte[60:80] = -(10.0 ** rng.uniform(-300.0, -8.0, 20))
    werte[80:90] = 1.0
    werte[90:100] = rng.uniform(1.0, 1.01, 10)
    return {
        "eindimensional": werte,
        "Stapel (Terme x Schicht)": werte.reshape(6, 10, 10),
    }


class TestHochMehrere:
    """`_hoch_mehrere(basis, exponenten)` ist je Exponent bitgleich zum alten `_hoch`."""

    @pytest.mark.parametrize(
        "exponenten",
        [
            (40.0, 39.0),
            (2.0, 1.0),
            (3.0, 2.0),
            (4.0, 3.0),
            (7.0, 6.0),
            (17.0, 16.0),
            (33.0, 32.0),
            (64.0, 63.0),
            (65.0, 64.0),
            (2.5, 1.5),
            (1.0, 0.0),
            (39.0,),
            (5.0, 40.0, 1.0, 2.5, 64.0),
        ],
    )
    def test_bitgleich_zum_alten_hoch(self, exponenten):
        from voxwerk.manufacturing.ueberhang import _hoch_mehrere

        for name, basis in _basen().items():
            kopie = basis.copy()
            ergebnisse = _hoch_mehrere(basis, exponenten)
            assert len(ergebnisse) == len(exponenten)
            for e, ist in zip(exponenten, ergebnisse, strict=True):
                soll = _hoch_referenz(basis, e)
                assert ist.shape == soll.shape, (name, e)
                assert np.array_equal(ist, soll, equal_nan=True), (name, e)
                # Auch das Vorzeichen der Null wie vorher.
                assert np.array_equal(np.signbit(ist), np.signbit(soll)), (name, e)
                assert ist is not basis, (name, e)
            assert np.array_equal(basis, kopie), name

    def test_hoch_einzeln_bleibt_bitgleich(self):
        from voxwerk.manufacturing.ueberhang import _hoch

        for basis in _basen().values():
            for n in range(-2, GROESSTE_GANZE_POTENZ + 3):
                for e in (float(n), n + 0.5):
                    soll = _hoch_referenz(basis, e)
                    assert np.array_equal(_hoch(basis, e), soll, equal_nan=True), e

    def test_gleiche_exponenten_geben_getrennte_felder(self):
        from voxwerk.manufacturing.ueberhang import _hoch_mehrere

        basis = np.linspace(0.0, 1.0, 11)
        erstes, zweites = _hoch_mehrere(basis, (4.0, 4.0))
        assert erstes is not zweites
        assert np.array_equal(erstes, zweites)
