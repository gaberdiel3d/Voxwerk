"""Wie viel spart es, die Rueckwaertsrechnung der Bruecke vor der Adjungierten zu buendeln?

Frage: In `Ueberhangfilter._bruecken_rueckwaerts` haengt je Ankerpaar alles
ausser `nach_traeger` nicht von der Adjungierten ab. Da `_versetzt_zurueck`
linear ist, gilt

    Summe_k shift_v(nt * W_k) = shift_v(nt * Summe_k W_k).

Die Gewichte W_k (ohne `nach_traeger`, ohne `vor`) lassen sich je Schicht und
je Verschiebung (sy, sx) vorweg buendeln, getrennt nach Ziel (`nach_anker`
fuer die beiden Anker, `nach_x` fuer die Spanne). Danach bleibt je Adjungierter
nur noch eine Multiplikation und ein Verschieben je Verschiebung. Die
Summationsreihenfolge aendert sich, das Ergebnis ist nicht bitgleich.

Fassungen (alle nur in diesem Prozess, der Produktcode bleibt unberuehrt;
eingesetzt per Zuweisung an die **Instanz**, `backward_many` findet sie dort
vor der Klassenmethode):

* `heute`  -- die Fassung vor dem 03.11.2026, seit der Uebernahme von D die
  eingefrorene Kopie `_bruecken_rueckwaerts_referenz` aus
  `tests/test_bruecke_rueckwaerts_bitgleich.py` (Massstab fuer alle).
* `produkt` -- `Ueberhangfilter._bruecken_rueckwaerts`, wie es im Paket steht
  (seit 03.11.2026 Fassung D).
* `A`      -- gebuendelt wie oben beschrieben, sonst Rechenweg wie heute.
* `B`      -- A und zusaetzlich die Potenz geteilt: `_normierter_anteil` des
  Kandidaten rechnet `(t/teiler_k)^P`, die Gewichte brauchen dieselben
  `(t/teiler_k)^(P-1)`. B bildet die Division und `^(P-1)` einmal und
  `^P` als `^(P-1) * u` (mathematisch gleich, andere Rundung).
* `C`      -- Rechenweg wie heute, Ziel **bitgleich**: Division `t/teiler_k`
  einmal, Quadratkette fuer `u^P` und `u^(P-1)` geteilt (heute `_hoch_mehrere`),
  `nach_traeger * vor` einmal je Schicht, Zurueckstreuen nur auf dem
  Ausschnitt.
* `D`      -- C und zusaetzlich gestapelt (Terme eines Paares, Adjungierte):
  dieselbe Elementrechnung in weniger NumPy-Aufrufen, ebenfalls bitgleich.
  Am 03.11.2026 ins Produkt uebernommen; die Spike-Fassung bleibt zum
  Vergleich der Zeit stehen.

Die gemeinsame Quadratkette fuer `u^P` und `u^(P-1)` (frueher `_potenzen`
hier) steht seit der Uebernahme nur noch im Produkt (`_hoch_mehrere`).

Teile: `gradient`, `abweichung` (inkl. `np.array_equal`), `zeit`, `speicher`,
`profil` (cProfile je Fassung), `bloecke` (perf_counter-Bloecke einer
ausgeschriebenen Kopie der heutigen Fassung, `heute_bloecke`).

Gemessen am echten 1-mm-Zustand (Checkpoint `amg_150_frisch`, Iteration 150,
Kette vorwaerts bis vor den Ueberhangfilter) mit so vielen Adjungierten, wie
`Funktionale.auswerten` real uebergibt (Nachgiebigkeit, je Lastfall eine
Festigkeit, Volumen). Zeit mit `perf_counter`, Speicher mit `tracemalloc`
(NumPy meldet seine Puffer dort an) in einem eigenen Durchgang.

Aufruf (PowerShell, aus dem Projektordner):
    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\bruecke_buendeln.py --konfig examples\\.lauf_claude.yaml `
        --checkpoint ergebnisse\\amg_150_frisch_checkpoint.npz [--wiederholungen 7] `
        [--teile zeit,speicher] [--fassungen heute,produkt,D]
"""

from __future__ import annotations

import argparse
import cProfile
import io
import pstats
import sys
import time
import tracemalloc
from collections.abc import Callable, Sequence
from pathlib import Path
from types import MethodType
from typing import Any

import numpy as np

from strukturoptimierer.core import Gitter, Zonen
from strukturoptimierer.manufacturing.ueberhang import (
    Durchlauf,
    Ueberhangfilter,
    _hoch,
    _hoch_mehrere,
    _versetzt_zurueck,
)

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from test_bruecke_rueckwaerts_bitgleich import (  # noqa: E402
    _bruecken_rueckwaerts_referenz,
)

# Zeit der Anwendungsphase (je Adjungierter) innerhalb A/B, zum Trennen von
# der Vorbereitung der Buendelgewichte.
PHASEN: dict[str, float] = {"anwenden": 0.0, "schluessel": 0.0, "schichten": 0.0}


def _streue_dazu(ziel: np.ndarray, wert: np.ndarray, dy: int, dx: int) -> None:
    """`ziel += _versetzt_zurueck(wert, dy, dx)`, ohne das Nullfeld anzulegen."""
    ny, nx = wert.shape
    ya, yb = max(0, -dy), min(ny, ny - dy)
    xa, xb = max(0, -dx), min(nx, nx - dx)
    if ya < yb and xa < xb:
        ziel[ya + dy : yb + dy, xa + dx : xb + dx] += wert[ya:yb, xa:xb]


def _dazu(gewichte: dict[tuple[int, int], np.ndarray], schluessel: tuple[int, int], w) -> None:
    vorhanden = gewichte.get(schluessel)
    if vorhanden is None:
        gewichte[schluessel] = w
    else:
        vorhanden += w


def _anwenden(
    self: Ueberhangfilter,
    schicht: int,
    feld: np.ndarray,
    lauf: Durchlauf,
    vor: np.ndarray,
    gewichte_anker: dict[tuple[int, int], np.ndarray],
    gewichte_x: dict[tuple[int, int], np.ndarray],
    nach_traeger_liste: Sequence[np.ndarray],
    nach_gross_xi_liste: list[np.ndarray],
    nach_x_liste: Sequence[np.ndarray],
) -> list[np.ndarray]:
    """Je Adjungierter: multiplizieren, verschieben, und der Schluss wie heute."""
    beginn = time.perf_counter()
    rho = feld[schicht]
    gross_xi = lauf.gross_xis[schicht]
    nach_anker_liste = []
    for nummer, nach_traeger in enumerate(nach_traeger_liste):
        m = nach_traeger * vor
        nach_anker = np.zeros_like(rho)
        for (sy, sx), w in gewichte_anker.items():
            _streue_dazu(nach_anker, m * w, sy, sx)
        ziel_x = nach_x_liste[nummer][schicht]
        for (sy, sx), w in gewichte_x.items():
            _streue_dazu(ziel_x, m * w, sy, sx)
        nach_anker_liste.append(nach_anker)

    r_a = rho - gross_xi
    wurzel_a = np.sqrt(r_a * r_a + self.eps)
    ergebnis = []
    for nummer, nach_anker in enumerate(nach_anker_liste):
        gesetzt = np.where(self._leer[schicht], 0.0, nach_anker)
        nach_x_liste[nummer][schicht] += gesetzt * 0.5 * (1.0 - r_a / wurzel_a)
        ergebnis.append(nach_gross_xi_liste[nummer] + gesetzt * 0.5 * (1.0 + r_a / wurzel_a))
    PHASEN["anwenden"] += time.perf_counter() - beginn
    PHASEN["schluessel"] += len(gewichte_anker) + len(gewichte_x)
    PHASEN["schichten"] += 1
    return ergebnis


def bruecken_rueckwaerts_a(
    self: Ueberhangfilter,
    schicht: int,
    feld: np.ndarray,
    lauf: Durchlauf,
    nach_traeger_liste: Sequence[np.ndarray],
    nach_x_liste: Sequence[np.ndarray],
) -> list[np.ndarray]:
    """Fassung A: Gewichte je Verschiebung vor der Adjungierten gebuendelt.

    Heute je Paar und Adjungierter:
        faktor = nt * vor * gemeinsam_k * P/q * vor_k
        nach_anker += shift(-a d)(faktor * links) + shift(b d)(faktor * rechts)
        nach_x     += Summe_v shift(v d)(faktor * spanne_v)
    Hier: c = gemeinsam_k * P/q * vor_k je Paar, die Gewichte c * links usw.
    nach Verschiebung (sy, sx) und Ziel aufsummiert; je Adjungierter dann
    m = nt * vor und einmal shift(m * W) je Verschiebung. Gleiche Verschiebung
    (sy, sx) aus verschiedenen Richtungen (nur v = 0 der Spanne) wird
    zusammengelegt -- auch das ist exakt, weil die Verschiebung dieselbe ist.
    """
    gross_xi = lauf.gross_xis[schicht]
    anker = lauf.anker[schicht]
    bruecke = lauf.bruecken[schicht]
    rho = feld[schicht]

    vor, teiler = self._normierter_anteil([gross_xi, bruecke], self.p)
    gemeinsam_gross = _hoch(gross_xi / teiler, self.p - 1.0)
    nach_gross_xi_liste = [nt * gemeinsam_gross * vor for nt in nach_traeger_liste]

    gewichte_anker: dict[tuple[int, int], np.ndarray] = {}
    gewichte_x: dict[tuple[int, int], np.ndarray] = {}
    for (dy, dx), a_max, b_max, paare in self._brueckengruppen:
        vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
        for a, b in paare:
            k = self._brueckenkandidat(vorrat, a, b)
            if not np.any(k.wert):
                continue
            gemeinsam_k = _hoch(k.wert / teiler, self.p - 1.0)
            if not np.any(gemeinsam_k):
                continue
            vor_k, teiler_k = self._normierter_anteil(k.terme, k.q)
            c = gemeinsam_k * (self.p / k.q) * vor_k
            links = _hoch(vorrat.anker[-a] / teiler_k, self.p - 1.0)
            rechts = _hoch(vorrat.anker[b] / teiler_k, self.p - 1.0)
            _dazu(gewichte_anker, (-a * dy, -a * dx), c * links)
            _dazu(gewichte_anker, (b * dy, b * dx), c * rechts)
            for versatz in range(-(a - 1), b):
                spanne = _hoch(vorrat.rho[versatz] / teiler_k, self.p - 1.0)
                _dazu(gewichte_x, (versatz * dy, versatz * dx), c * spanne)

    return _anwenden(
        self,
        schicht,
        feld,
        lauf,
        vor,
        gewichte_anker,
        gewichte_x,
        nach_traeger_liste,
        nach_gross_xi_liste,
        nach_x_liste,
    )


def bruecken_rueckwaerts_b(
    self: Ueberhangfilter,
    schicht: int,
    feld: np.ndarray,
    lauf: Durchlauf,
    nach_traeger_liste: Sequence[np.ndarray],
    nach_x_liste: Sequence[np.ndarray],
) -> list[np.ndarray]:
    """Fassung B: wie A, dazu `(t/teiler_k)^(P-1)` fuer Normierung und Gewichte geteilt.

    `_normierter_anteil(k.terme, k.q)` hier ausgeschrieben: Teiler wie dort
    (groesster Betrag), `u = t/teiler_k`, `u39 = u^(P-1)` einmal, die Summe
    der `u^P` als `u39 * u`. Die Gewichte `links`, `rechts`, `spanne` sind
    genau diese `u39` -- in A und heute werden sie ein zweites Mal gerechnet.
    """
    gross_xi = lauf.gross_xis[schicht]
    anker = lauf.anker[schicht]
    bruecke = lauf.bruecken[schicht]
    rho = feld[schicht]
    p = self.p

    vor, teiler = self._normierter_anteil([gross_xi, bruecke], p)
    gemeinsam_gross = _hoch(gross_xi / teiler, p - 1.0)
    nach_gross_xi_liste = [nt * gemeinsam_gross * vor for nt in nach_traeger_liste]

    gewichte_anker: dict[tuple[int, int], np.ndarray] = {}
    gewichte_x: dict[tuple[int, int], np.ndarray] = {}
    for (dy, dx), a_max, b_max, paare in self._brueckengruppen:
        vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
        for a, b in paare:
            k = self._brueckenkandidat(vorrat, a, b)
            if not np.any(k.wert):
                continue
            gemeinsam_k = _hoch(k.wert / teiler, p - 1.0)
            if not np.any(gemeinsam_k):
                continue
            terme = k.terme
            groesster = np.abs(terme[0])
            for weiterer in terme[1:]:
                groesster = np.maximum(groesster, np.abs(weiterer))
            if not np.any(groesster):
                continue  # vor_k waere ueberall null
            gilt = groesster > 0.0
            teiler_k = np.where(gilt, groesster, 1.0)
            normiert = np.zeros_like(groesster)
            potenzen = []
            for term in terme:
                u = term / teiler_k
                u_p1 = _hoch(u, p - 1.0)
                normiert = normiert + u_p1 * u
                potenzen.append(u_p1)
            sicher = np.where(gilt, normiert, 1.0)
            vor_k = np.where(gilt, teiler_k ** (p / k.q - 1.0) * sicher ** (1.0 / k.q - 1.0), 0.0)
            c = gemeinsam_k * (p / k.q) * vor_k
            _dazu(gewichte_anker, (-a * dy, -a * dx), c * potenzen[0])
            _dazu(gewichte_anker, (b * dy, b * dx), c * potenzen[1])
            for versatz, u_p1 in zip(range(-(a - 1), b), potenzen[2:], strict=True):
                _dazu(gewichte_x, (versatz * dy, versatz * dx), c * u_p1)

    return _anwenden(
        self,
        schicht,
        feld,
        lauf,
        vor,
        gewichte_anker,
        gewichte_x,
        nach_traeger_liste,
        nach_gross_xi_liste,
        nach_x_liste,
    )


def _streue_produkt(
    ziel: np.ndarray, faktor: np.ndarray, gewicht: np.ndarray, dy: int, dx: int
) -> None:
    """`ziel += _versetzt_zurueck(faktor * gewicht, dy, dx)`, nur auf dem Ausschnitt.

    Heute: volles Produkt, volles Nullfeld, Ausschnitt kopieren, volles
    Feld addieren. Ausserhalb des Ausschnitts kommt dort `+ 0.0` dazu -- das
    aendert keinen Wert (hoechstens `-0.0` zu `+0.0`, `np.array_equal`
    wertet beide gleich). Innen sind Produkt und Summe elementweise dieselben.
    """
    ny, nx = faktor.shape
    ya, yb = max(0, -dy), min(ny, ny - dy)
    xa, xb = max(0, -dx), min(nx, nx - dx)
    if ya < yb and xa < xb:
        ziel[ya + dy : yb + dy, xa + dx : xb + dx] += faktor[ya:yb, xa:xb] * gewicht[ya:yb, xa:xb]


def bruecken_rueckwaerts_c(
    self: Ueberhangfilter,
    schicht: int,
    feld: np.ndarray,
    lauf: Durchlauf,
    nach_traeger_liste: Sequence[np.ndarray],
    nach_x_liste: Sequence[np.ndarray],
) -> list[np.ndarray]:
    """Fassung C: Rechenweg wie heute, nur nichts doppelt -- Ziel bitgleich.

    1. `t / teiler_k` je Term einmal statt zweimal (Normierung und Gewichte).
    2. `u^P` und `u^(P-1)` teilen die Quadratkette (`_hoch_mehrere`).
    3. `nach_traeger * vor` einmal je Schicht und Adjungierter statt je Paar
       (heute `(nt * vor) * gemeinsam_k`, die Klammer bleibt).
    4. Zurueckstreuen nur auf dem Ausschnitt (`_streue_produkt`).
    5. `vor_k` ueberall null (alle Terme null): Paar uebersprungen, heute
       werden dort nur Nullen addiert.
    """
    gross_xi = lauf.gross_xis[schicht]
    anker = lauf.anker[schicht]
    bruecke = lauf.bruecken[schicht]
    rho = feld[schicht]
    p = self.p

    vor, teiler = self._normierter_anteil([gross_xi, bruecke], p)
    gemeinsam_gross = _hoch(gross_xi / teiler, p - 1.0)
    nach_gross_xi_liste = [nt * gemeinsam_gross * vor for nt in nach_traeger_liste]
    nt_vor_liste = [nt * vor for nt in nach_traeger_liste]

    nach_anker_liste = [np.zeros_like(anker) for _ in nach_traeger_liste]
    ziel_x_liste = [nach_x[schicht] for nach_x in nach_x_liste]
    for (dy, dx), a_max, b_max, paare in self._brueckengruppen:
        vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
        for a, b in paare:
            k = self._brueckenkandidat(vorrat, a, b)
            if not np.any(k.wert):
                continue
            gemeinsam_k = _hoch(k.wert / teiler, p - 1.0)
            if not np.any(gemeinsam_k):
                continue
            terme = k.terme
            groesster = np.abs(terme[0])
            for weiterer in terme[1:]:
                groesster = np.maximum(groesster, np.abs(weiterer))
            if not np.any(groesster):
                continue
            gilt = groesster > 0.0
            teiler_k = np.where(gilt, groesster, 1.0)
            normiert = np.zeros_like(groesster)
            gewichte = []
            for term in terme:
                hoch_p, hoch_p1 = _hoch_mehrere(term / teiler_k, (p, p - 1.0))
                normiert = normiert + hoch_p
                gewichte.append(hoch_p1)
            sicher = np.where(gilt, normiert, 1.0)
            vor_k = np.where(gilt, teiler_k ** (p / k.q - 1.0) * sicher ** (1.0 / k.q - 1.0), 0.0)

            for nummer, nt_vor in enumerate(nt_vor_liste):
                nach_k = nt_vor * gemeinsam_k
                faktor = nach_k * p / k.q * vor_k
                _streue_produkt(nach_anker_liste[nummer], faktor, gewichte[0], -a * dy, -a * dx)
                _streue_produkt(nach_anker_liste[nummer], faktor, gewichte[1], b * dy, b * dx)
                ziel_x = ziel_x_liste[nummer]
                for versatz, spanne in zip(range(-(a - 1), b), gewichte[2:], strict=True):
                    _streue_produkt(ziel_x, faktor, spanne, versatz * dy, versatz * dx)

    r_a = rho - gross_xi
    wurzel_a = np.sqrt(r_a * r_a + self.eps)
    ergebnis = []
    for nummer, nach_anker in enumerate(nach_anker_liste):
        gesetzt = np.where(self._leer[schicht], 0.0, nach_anker)
        nach_x_liste[nummer][schicht] += gesetzt * 0.5 * (1.0 - r_a / wurzel_a)
        ergebnis.append(nach_gross_xi_liste[nummer] + gesetzt * 0.5 * (1.0 + r_a / wurzel_a))
    return ergebnis


def bruecken_rueckwaerts_d(
    self: Ueberhangfilter,
    schicht: int,
    feld: np.ndarray,
    lauf: Durchlauf,
    nach_traeger_liste: Sequence[np.ndarray],
    nach_x_liste: Sequence[np.ndarray],
) -> list[np.ndarray]:
    """Fassung D: wie C, dazu gestapelt -- weniger NumPy-Aufrufe, gleiche Elementrechnung.

    Die Schichtfelder haben nur 4.131 Zellen; je NumPy-Aufruf zaehlt der feste
    Aufwand mehr als die Rechnung. D fasst deshalb zusammen, was elementweise
    unabhaengig ist:

    * die Terme eines Paares zu einem Stapel (Anker -a, Anker b, Spanne):
      Division, Quadratkette und Aufmultiplikation einmal fuer alle Terme.
      Die Summe `normiert` bleibt eine Schleife in Termreihenfolge
      (Gleitkomma-Addition ist nicht assoziativ), das Maximum darf als
      Reduktion laufen (exakt).
    * die Adjungierten zu einem Stapel (Achse 0): `nach_k`, `faktor` und das
      Zurueckstreuen je Term einmal statt je Adjungierter. Die Ziele
      `nach_x[schicht]` werden dafuer in einen Stapel kopiert und am Ende
      zurueckgeschrieben; die Additionen geschehen je Element in derselben
      Reihenfolge wie heute.
    """
    gross_xi = lauf.gross_xis[schicht]
    anker = lauf.anker[schicht]
    bruecke = lauf.bruecken[schicht]
    rho = feld[schicht]
    p = self.p
    exponenten = (p, p - 1.0)

    vor, teiler = self._normierter_anteil([gross_xi, bruecke], p)
    gemeinsam_gross = _hoch(gross_xi / teiler, p - 1.0)
    nach_gross_xi_liste = [nt * gemeinsam_gross * vor for nt in nach_traeger_liste]
    nt_vor = np.stack([nt * vor for nt in nach_traeger_liste])

    nach_anker = np.zeros((len(nach_traeger_liste), *anker.shape))
    ziel_x = np.stack([nach_x[schicht] for nach_x in nach_x_liste])
    ny, nx = anker.shape
    for (dy, dx), a_max, b_max, paare in self._brueckengruppen:
        vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
        rho_stapel = np.stack([vorrat.rho[v] for v in range(-(a_max - 1), b_max)])
        for a, b in paare:
            k = self._brueckenkandidat(vorrat, a, b)
            if not np.any(k.wert):
                continue
            gemeinsam_k = _hoch(k.wert / teiler, p - 1.0)
            if not np.any(gemeinsam_k):
                continue
            # Terme in derselben Reihenfolge wie `k.terme`.
            terme = np.concatenate(
                (
                    vorrat.anker[-a][None],
                    vorrat.anker[b][None],
                    rho_stapel[a_max - a : a_max - 1 + b],
                )
            )
            groesster = np.abs(terme).max(axis=0)
            if not np.any(groesster):
                continue
            gilt = groesster > 0.0
            teiler_k = np.where(gilt, groesster, 1.0)
            hoch_p, gewichte = _hoch_mehrere(terme / teiler_k, exponenten)
            normiert = np.zeros_like(groesster)
            for zeile in hoch_p:
                normiert = normiert + zeile
            sicher = np.where(gilt, normiert, 1.0)
            vor_k = np.where(gilt, teiler_k ** (p / k.q - 1.0) * sicher ** (1.0 / k.q - 1.0), 0.0)

            nach_k = nt_vor * gemeinsam_k
            faktor = nach_k * p / k.q * vor_k
            verschiebungen = [(-a, nach_anker), (b, nach_anker)]
            verschiebungen += [(v, ziel_x) for v in range(-(a - 1), b)]
            for gewicht, (v, ziel) in zip(gewichte, verschiebungen, strict=True):
                sy, sx = v * dy, v * dx
                ya, yb = max(0, -sy), min(ny, ny - sy)
                xa, xb = max(0, -sx), min(nx, nx - sx)
                if ya < yb and xa < xb:
                    ziel[:, ya + sy : yb + sy, xa + sx : xb + sx] += (
                        faktor[:, ya:yb, xa:xb] * gewicht[ya:yb, xa:xb]
                    )
    for nummer, nach_x in enumerate(nach_x_liste):
        nach_x[schicht] = ziel_x[nummer]

    r_a = rho - gross_xi
    wurzel_a = np.sqrt(r_a * r_a + self.eps)
    ergebnis = []
    for nummer in range(len(nach_traeger_liste)):
        gesetzt = np.where(self._leer[schicht], 0.0, nach_anker[nummer])
        nach_x_liste[nummer][schicht] += gesetzt * 0.5 * (1.0 - r_a / wurzel_a)
        ergebnis.append(nach_gross_xi_liste[nummer] + gesetzt * 0.5 * (1.0 + r_a / wurzel_a))
    return ergebnis


# Blockzeiten der heutigen Fassung (Teil e), Summe ueber einen backward_many.
BLOECKE: dict[str, float] = {}


def _uhr(name: str, beginn: float) -> float:
    jetzt = time.perf_counter()
    BLOECKE[name] = BLOECKE.get(name, 0.0) + jetzt - beginn
    return jetzt


def bruecken_rueckwaerts_heute_bloecke(
    self: Ueberhangfilter,
    schicht: int,
    feld: np.ndarray,
    lauf: Durchlauf,
    nach_traeger_liste: Sequence[np.ndarray],
    nach_x_liste: Sequence[np.ndarray],
) -> list[np.ndarray]:
    """Die heutige Fassung Zeile fuer Zeile, mit Uhren um die Bloecke.

    `_normierter_anteil` und der Rueckstreuschritt sind ausgeschrieben, damit
    Division, Potenz, Nullfeld, Kopie und Addition getrennt messbar sind.
    Operationen und Reihenfolge wie im Produktcode (Bitgleichheit wird in
    Teil c mitgeprueft).
    """
    t = time.perf_counter()
    BLOECKE["aufrufe"] = BLOECKE.get("aufrufe", 0.0) + 1
    gross_xi = lauf.gross_xis[schicht]
    anker = lauf.anker[schicht]
    bruecke = lauf.bruecken[schicht]
    rho = feld[schicht]
    p = self.p
    vor, teiler = self._normierter_anteil([gross_xi, bruecke], p)
    gemeinsam_gross = _hoch(gross_xi / teiler, p - 1.0)
    nach_gross_xi_liste = [nt * gemeinsam_gross * vor for nt in nach_traeger_liste]
    nach_anker_liste = [np.zeros_like(anker) for _ in nach_traeger_liste]
    t = _uhr("01 Kopf (Stuetz/Bruecke, Nullfelder)", t)
    for (dy, dx), a_max, b_max, paare in self._brueckengruppen:
        vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
        t = _uhr("02 _brueckenvorrat", t)
        for a, b in paare:
            BLOECKE["paare"] = BLOECKE.get("paare", 0.0) + 1
            k = self._brueckenkandidat(vorrat, a, b)
            t = _uhr("03 _brueckenkandidat", t)
            if not np.any(k.wert):
                BLOECKE["paare_wert_null"] = BLOECKE.get("paare_wert_null", 0.0) + 1
                t = _uhr("04 np.any-Pruefungen", t)
                continue
            t = _uhr("04 np.any-Pruefungen", t)
            gemeinsam_k = _hoch(k.wert / teiler, p - 1.0)
            t = _uhr("05 gemeinsam_k = _hoch(wert/teiler, P-1)", t)
            if not np.any(gemeinsam_k):
                BLOECKE["paare_gemeinsam_null"] = BLOECKE.get("paare_gemeinsam_null", 0.0) + 1
                t = _uhr("04 np.any-Pruefungen", t)
                continue
            t = _uhr("04 np.any-Pruefungen", t)
            # _normierter_anteil(k.terme, k.q), ausgeschrieben
            terme = k.terme
            BLOECKE["terme"] = BLOECKE.get("terme", 0.0) + len(terme)
            groesster = np.abs(terme[0])
            for weiterer in terme[1:]:
                groesster = np.maximum(groesster, np.abs(weiterer))
            t = _uhr("06 Norm.: groesster |t| (abs, maximum)", t)
            if not np.any(groesster):
                vor_k, teiler_k = np.zeros_like(groesster), np.ones_like(groesster)
                BLOECKE["paare_alle_terme_null"] = BLOECKE.get("paare_alle_terme_null", 0.0) + 1
            else:
                gilt = groesster > 0.0
                teiler_k = np.where(gilt, groesster, 1.0)
                normiert = np.zeros_like(groesster)
                t = _uhr("07 Norm.: any/where/Nullfeld", t)
                for term in terme:
                    u = term / teiler_k
                    t = _uhr("08 Norm.: t/teiler_k", t)
                    hp = _hoch(u, p)
                    t = _uhr("09 Norm.: _hoch(u, P)", t)
                    normiert = normiert + hp
                    t = _uhr("10 Norm.: Summe", t)
                sicher = np.where(gilt, normiert, 1.0)
                vor_k = np.where(
                    gilt, teiler_k ** (p / k.q - 1.0) * sicher ** (1.0 / k.q - 1.0), 0.0
                )
                t = _uhr("11 Norm.: Vorfaktor (2x pow nicht ganz, where)", t)
            t = _uhr("07 Norm.: any/where/Nullfeld", t)
            gewichte = []
            for feld_v in [vorrat.anker[-a], vorrat.anker[b]] + [
                vorrat.rho[v] for v in range(-(a - 1), b)
            ]:
                u = feld_v / teiler_k
                t = _uhr("12 Gewichte: t/teiler_k", t)
                gewichte.append(_hoch(u, p - 1.0))
                t = _uhr("13 Gewichte: _hoch(u, P-1)", t)
            links, rechts, spannen = gewichte[0], gewichte[1], gewichte[2:]
            versaetze = range(-(a - 1), b)
            for nummer, nach_traeger in enumerate(nach_traeger_liste):
                nach_k = nach_traeger * vor * gemeinsam_k
                faktor = nach_k * p / k.q * vor_k
                t = _uhr("14 je Adj.: nach_k, faktor (5 Feldops)", t)
                ziele = [
                    (nach_anker_liste[nummer], links, -a * dy, -a * dx),
                    (nach_anker_liste[nummer], rechts, b * dy, b * dx),
                ] + [
                    (nach_x_liste[nummer][schicht], spanne, versatz * dy, versatz * dx)
                    for versatz, spanne in zip(versaetze, spannen, strict=True)
                ]
                t = _uhr("18 Python-Verwaltung (Listen)", t)
                for ziel, gewicht, sy, sx in ziele:
                    produkt = faktor * gewicht
                    t = _uhr("15 je Adj.: faktor * Gewicht", t)
                    verschoben = _versetzt_zurueck(produkt, sy, sx)
                    t = _uhr("16 je Adj.: _versetzt_zurueck", t)
                    ziel += verschoben
                    t = _uhr("17 je Adj.: += (volles Feld)", t)
    r_a = rho - gross_xi
    wurzel_a = np.sqrt(r_a * r_a + self.eps)
    ergebnis = []
    for nummer, nach_anker in enumerate(nach_anker_liste):
        gesetzt = np.where(self._leer[schicht], 0.0, nach_anker)
        nach_x_liste[nummer][schicht] += gesetzt * 0.5 * (1.0 - r_a / wurzel_a)
        ergebnis.append(nach_gross_xi_liste[nummer] + gesetzt * 0.5 * (1.0 + r_a / wurzel_a))
    _uhr("19 Schluss (Anker -> rho/Stuetz)", t)
    return ergebnis


FASSUNGEN: dict[str, Callable[..., list[np.ndarray]] | None] = {
    "heute": _bruecken_rueckwaerts_referenz,
    "produkt": None,
    "A": bruecken_rueckwaerts_a,
    "B": bruecken_rueckwaerts_b,
    "C": bruecken_rueckwaerts_c,
    "D": bruecken_rueckwaerts_d,
}


def einsetzen(filt: Ueberhangfilter, name: str, uhr: dict[str, float] | None = None) -> None:
    """Setzt die Fassung `name` in die Instanz ein, wahlweise mit Zeitmessung."""
    funktion = bruecken_rueckwaerts_heute_bloecke if name == "heute_bloecke" else FASSUNGEN[name]
    if funktion is None:

        def roh(self, *args):
            return Ueberhangfilter._bruecken_rueckwaerts(self, *args)  # Produkt

    else:
        roh = funktion
    if uhr is None:
        filt._bruecken_rueckwaerts = MethodType(roh, filt)  # type: ignore[method-assign]
        return

    def gemessen(self, *args):
        beginn = time.perf_counter()
        try:
            return roh(self, *args)
        finally:
            uhr["bruecke"] += time.perf_counter() - beginn

    filt._bruecken_rueckwaerts = MethodType(gemessen, filt)  # type: ignore[method-assign]


# --------------------------------------------------------------------------- #
# d) Gradiententest auf kleinen Gittern
# --------------------------------------------------------------------------- #


def _kleiner_filter(nelx, nely, nelz, h_mm, laenge_mm, zonen_setzen: bool) -> Ueberhangfilter:
    gitter = Gitter(nelx, nely, nelz, h_mm=h_mm)
    form = (nelz, nely, nelx)
    fest = np.zeros(form, dtype=bool)
    leer = np.zeros(form, dtype=bool)
    if zonen_setzen:
        fest[2, 1:3, 2] = True  # schwebender Schutz als moeglicher Anker
        leer[3, 2:4, 4:6] = True  # Luecke mitten in einer Brueckenschicht
    zonen = Zonen(aktiv=~(fest | leer).ravel(), fest=fest.ravel(), leer=leer.ravel())
    return Ueberhangfilter(gitter, zonen, winkel_grad=45.0, bruecken_laenge_mm=laenge_mm)


def gradiententest() -> list[dict[str, Any]]:
    """Richtungsableitung gegen zentrale Differenzen der Vorwaertsrechnung."""
    faelle = [
        ("9x7x6, h 1, L 4 (Achse 4, Diag. 2 Schritte)", (9, 7, 6, 1.0, 4.0, False)),
        ("10x8x6, h 1, L 6, fest+leer (Achse 6, Diag. 4)", (10, 8, 6, 1.0, 6.0, True)),
        ("12x6x5, h 0,5, L 3,5 (Achse 7, Diag. 4)", (12, 6, 5, 0.5, 3.5, False)),
    ]
    zeilen = []
    for name, argumente in faelle:
        filt = _kleiner_filter(*argumente)
        rng = np.random.default_rng(20261103)
        n = filt.n_aktiv
        x = rng.uniform(0.2, 0.9, n)
        gs = [rng.standard_normal(n) for _ in range(3)]
        richtungen = [rng.standard_normal(n) for _ in range(3)]
        ergebnisse = {}
        for fassung in FASSUNGEN:
            einsetzen(filt, fassung)
            filt._gemerkt = None
            filt.forward(x)
            ergebnisse[fassung] = filt.backward_many(x, gs)
        del filt._bruecken_rueckwaerts
        paare = len(filt.brueckenpaare)
        for h in (1e-5, 1e-6):
            for j, g in enumerate(gs):
                for i, d in enumerate(richtungen):
                    numerisch = float(g @ (filt.forward(x + h * d) - filt.forward(x - h * d))) / (
                        2 * h
                    )
                    zeile = {"fall": name, "paare": paare, "h": h, "adj": j, "richtung": i}
                    zeile["numerisch"] = numerisch
                    for fassung, werte in ergebnisse.items():
                        analytisch = float(werte[j] @ d)
                        zeile[fassung] = abs(analytisch - numerisch) / abs(numerisch)
                    zeilen.append(zeile)
        for fassung in [f for f in FASSUNGEN if f != "heute"]:
            for j in range(3):
                ref = ergebnisse["heute"][j]
                abw = np.abs(ergebnisse[fassung][j] - ref)
                zeilen.append(
                    {
                        "fall": name,
                        "vergleich": fassung,
                        "adj": j,
                        "max_abs": float(abw.max()),
                        "rel_max": float(abw.max() / np.abs(ref).max()),
                    }
                )
    return zeilen


def drucke_gradiententest(zeilen: list[dict[str, Any]]) -> None:
    print("\nd) Gradiententest (relativer Fehler |analytisch - numerisch| / |numerisch|):")
    faelle = list(dict.fromkeys(z["fall"] for z in zeilen))
    for fall in faelle:
        richt = [z for z in zeilen if z["fall"] == fall and "numerisch" in z]
        print(f"  {fall}, {richt[0]['paare']} Brueckenpaare")
        for h in (1e-5, 1e-6):
            werte = [z for z in richt if z["h"] == h]
            texte = ", ".join(
                f"{f} max {max(z[f] for z in werte):.2e} (Median "
                f"{np.median([z[f] for z in werte]):.2e})"
                for f in FASSUNGEN
            )
            print(f"    h = {h:.0e}, 9 Richtungs-/Adjungiertenpaare: {texte}")
        for z in zeilen:
            if z["fall"] == fall and "vergleich" in z:
                print(
                    f"    {z['vergleich']} gegen heute, Adjungierte {z['adj']}: max abs "
                    f"{z['max_abs']:.2e}, relativ zu max|heute| {z['rel_max']:.2e}"
                )


# --------------------------------------------------------------------------- #
# Echter Zustand
# --------------------------------------------------------------------------- #


def echter_zustand(konfig: Path, checkpoint: Path) -> tuple[Ueberhangfilter, np.ndarray, int]:
    import iteration_profil as ip

    from strukturoptimierer.optimize.lauf import baue_entwurfskette
    from strukturoptimierer.optimize.schleife import Konstanten, lies_checkpoint

    aufgabe, kennung = ip.baue(konfig)
    stand = lies_checkpoint(checkpoint)
    if stand.x.shape != (aufgabe.zonen.n_aktiv,):
        raise ValueError(
            f"Der Checkpoint hat {stand.x.shape[0]} Variablen, die Aufgabe {aufgabe.zonen.n_aktiv}."
        )
    abweichungen = stand.passt_zu(kennung)
    beta = Konstanten().beta(stand.iteration)
    kette = baue_entwurfskette(aufgabe, beta_start=beta)
    kette.forward(stand.x)
    filt = kette.stufen[2]
    if not isinstance(filt, Ueberhangfilter):
        raise TypeError("Stufe 2 der Kette ist nicht der Ueberhangfilter.")
    x_ue = np.array(kette.zwischenwert(1), copy=True)
    g = aufgabe.gitter
    # Funktionale.auswerten: Nachgiebigkeit, je Lastfall eine Festigkeit,
    # Volumen (steigt an dieser Stufe ein) -- alle drei in einem Aufruf.
    n_adj = 2 + len(aufgabe.lastfaelle)
    print(
        f"Gitter {g.nelx} x {g.nely} x {g.nelz} (x, y, z), {filt.n_aktiv} aktive, "
        f"Bettschicht {filt.bettschicht}, {len(filt.brueckenpaare)} Brueckenpaare; "
        f"Checkpoint Iteration {stand.iteration}, beta {beta}; {n_adj} Adjungierte; "
        f"Kennung: {'passt' if not abweichungen else abweichungen}",
        flush=True,
    )
    return filt, x_ue, n_adj


def adjungierte(filt: Ueberhangfilter, anzahl: int) -> list[np.ndarray]:
    """Zufaellige Adjungierte wie in `rest_profil`, die letzte das echte Volumen."""
    rng = np.random.default_rng(20261102)
    gs = [rng.standard_normal(filt.n_aktiv) for _ in range(anzahl - 1)]
    gs.append(np.full(filt.n_aktiv, 1.0 / filt.n_aktiv))
    return gs


def zeitmessung(
    filt: Ueberhangfilter, x: np.ndarray, gs: list[np.ndarray], wiederholungen: int
) -> dict[str, list[dict[str, float]]]:
    """Abwechselnd je Runde alle Fassungen, Reihenfolge rotiert; erste Runde verworfen."""
    namen = list(FASSUNGEN)
    zeiten: dict[str, list[dict[str, float]]] = {n: [] for n in namen}
    filt.forward(x)  # Durchlauf gemerkt wie in der Iteration
    for runde in range(wiederholungen + 1):
        reihe = namen[runde % len(namen) :] + namen[: runde % len(namen)]
        for name in reihe:
            uhr = {"bruecke": 0.0}
            einsetzen(filt, name, uhr)
            for schluessel in PHASEN:
                PHASEN[schluessel] = 0.0
            wand, cpu = time.perf_counter(), time.process_time()
            filt.backward_many(x, gs)
            wand, cpu = time.perf_counter() - wand, time.process_time() - cpu
            if runde > 0:
                zeiten[name].append(
                    {
                        "gesamt": wand,
                        "cpu": cpu,
                        "bruecke": uhr["bruecke"],
                        "anwenden": PHASEN["anwenden"],
                        "schluessel_je_schicht": PHASEN["schluessel"] / max(PHASEN["schichten"], 1),
                    }
                )
            print(
                f"  Runde {runde}{' (Aufwaermen)' if runde == 0 else ''}, {name}: "
                f"{wand:.3f} s (CPU {cpu:.3f} s), Bruecke {uhr['bruecke']:.3f} s",
                flush=True,
            )
    del filt._bruecken_rueckwaerts
    return zeiten


def drucke_zeiten(zeiten: dict[str, list[dict[str, float]]]) -> None:
    print("\na/b) Zeit je backward_many (Mittel, Std, min-max, n):")
    ref = np.mean([z["gesamt"] for z in zeiten["heute"]])
    ref_b = np.mean([z["bruecke"] for z in zeiten["heute"]])
    for name, liste in zeiten.items():
        g = np.array([z["gesamt"] for z in liste])
        b = np.array([z["bruecke"] for z in liste])
        c = np.array([z["cpu"] for z in liste])
        text = (
            f"  {name:6s} gesamt {g.mean():.3f} +- {g.std(ddof=1):.3f} s "
            f"({g.min():.3f}-{g.max():.3f}), Bruecke {b.mean():.3f} +- {b.std(ddof=1):.3f} s "
            f"({b.min():.3f}-{b.max():.3f}), CPU/Wand {c.sum() / g.sum():.3f}, n = {g.size}; "
            f"gesamt {100 * (g.mean() / ref - 1):+.1f} %, "
            f"Bruecke {100 * (b.mean() / ref_b - 1):+.1f} %"
        )
        if name in ("A", "B"):
            a = np.array([z["anwenden"] for z in liste])
            text += (
                f"; davon Anwenden je Adjungierter {a.mean():.3f} s, Vorbereitung "
                f"{b.mean() - a.mean():.3f} s, Verschiebungen je Schicht "
                f"{liste[0]['schluessel_je_schicht']:.1f}"
            )
        print(text, flush=True)


def speichermessung(
    filt: Ueberhangfilter, x: np.ndarray, gs: list[np.ndarray]
) -> dict[str, dict[str, float]]:
    """Spitze der NumPy-Allokationen waehrend backward_many (tracemalloc)."""
    filt.forward(x)
    aus = {}
    for name in FASSUNGEN:
        einsetzen(filt, name)
        tracemalloc.start()
        vorher, _ = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        ergebnis = filt.backward_many(x, gs)
        nachher, spitze = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        del ergebnis
        aus[name] = {"spitze_mb": (spitze - vorher) / 1e6, "rest_mb": (nachher - vorher) / 1e6}
    del filt._bruecken_rueckwaerts
    print("\nb) Speicher (tracemalloc, Spitze waehrend backward_many ueber dem Stand davor):")
    for name, werte in aus.items():
        print(
            f"  {name:6s} Spitze {werte['spitze_mb']:.1f} MB, bleibt danach "
            f"{werte['rest_mb']:.1f} MB (Ergebnisse)"
        )
    return aus


def abweichung(filt: Ueberhangfilter, x: np.ndarray, gs: list[np.ndarray]) -> None:
    filt.forward(x)
    ergebnisse = {}
    for name in FASSUNGEN:
        einsetzen(filt, name)
        ergebnisse[name] = filt.backward_many(x, gs)
    einsetzen(filt, "heute")
    zweimal = filt.backward_many(x, gs)
    einsetzen(filt, "heute_bloecke")
    ergebnisse["heute_bloecke"] = filt.backward_many(x, gs)
    del filt._bruecken_rueckwaerts
    gleich = all(np.array_equal(a, b) for a, b in zip(zweimal, ergebnisse["heute"], strict=True))
    print(f"\nc) Abweichung gegen heute (heute zweimal gerechnet bitgleich: {gleich}):")
    for name, werte in ergebnisse.items():
        if name == "heute":
            continue
        je_adj = [np.array_equal(a, b) for a, b in zip(werte, ergebnisse["heute"], strict=True)]
        print(f"  {name}: np.array_equal je Adjungierter {je_adj}")
    for name in [n for n in FASSUNGEN if n != "heute"]:
        for j, (ref, neu) in enumerate(zip(ergebnisse["heute"], ergebnisse[name], strict=True)):
            abw = np.abs(neu - ref)
            gross = np.abs(ref).max()
            bedeutsam = np.abs(ref) > 1e-6 * gross
            elementweise = abw[bedeutsam] / np.abs(ref[bedeutsam])
            nicht_gleich = int(np.count_nonzero(abw))
            print(
                f"  {name}, Adjungierte {j}: max|heute| {gross:.3e}, max abs {abw.max():.2e}, "
                f"relativ zu max|heute| {abw.max() / gross:.2e}; elementweise relativ "
                f"(|heute| > 1e-6 max): max {elementweise.max():.2e}, 99,9 %-Quantil "
                f"{np.quantile(elementweise, 0.999):.2e}; Elemente mit abs/max > 1e-13: "
                f"{int(np.count_nonzero(abw > 1e-13 * gross))}; nicht bitgleich "
                f"{nicht_gleich} von {abw.size}; Vorzeichen gekippt "
                f"{int(np.count_nonzero(np.sign(neu) != np.sign(ref)))}"
            )


def profil(filt: Ueberhangfilter, x: np.ndarray, gs: list[np.ndarray]) -> None:
    """e) cProfile je Fassung, ein backward_many (Aufwand je Aufruf verschiebt Anteile)."""
    filt.forward(x)
    for name in FASSUNGEN:
        einsetzen(filt, name)
        prof = cProfile.Profile()
        prof.enable()
        filt.backward_many(x, gs)
        prof.disable()
        puffer = io.StringIO()
        pstats.Stats(prof, stream=puffer).sort_stats("tottime").print_stats(12)
        print(f"\ne) cProfile, {name} (tottime):")
        zeilen = puffer.getvalue().splitlines()
        anfang = next(i for i, z in enumerate(zeilen) if "ncalls" in z)
        for z in zeilen[anfang - 3 : anfang + 13]:
            if z.strip():
                print("  " + z)
    del filt._bruecken_rueckwaerts


def blockzeiten(filt: Ueberhangfilter, x: np.ndarray, gs: list[np.ndarray], n: int) -> None:
    """e) Blockzeiten der heutigen Fassung (perf_counter), Aufwaermlauf verworfen."""
    filt.forward(x)
    einsetzen(filt, "heute_bloecke")
    laeufe = []
    for runde in range(n + 1):
        BLOECKE.clear()
        wand = time.perf_counter()
        filt.backward_many(x, gs)
        wand = time.perf_counter() - wand
        if runde > 0:
            laeufe.append((wand, dict(BLOECKE)))
    del filt._bruecken_rueckwaerts
    zaehler = ("aufrufe", "paare", "paare_wert_null", "paare_gemeinsam_null")
    zaehler += ("paare_alle_terme_null", "terme")
    namen = sorted(k for k in laeufe[0][1] if k not in zaehler)
    summe = np.array([sum(b[k] for k in namen) for _, b in laeufe])
    wand = np.array([w for w, _ in laeufe])
    print(
        f"\ne) Blockzeiten heute (perf_counter, n = {n}): backward_many {wand.mean():.3f} s, "
        f"Bruecke instrumentiert {summe.mean():.3f} +- {summe.std(ddof=1):.3f} s"
    )
    print("  " + ", ".join(f"{k} {int(laeufe[0][1].get(k, 0))}" for k in zaehler))
    for k in namen:
        w = np.array([b[k] for _, b in laeufe])
        anteil = 100 * w.mean() / summe.mean()
        print(f"  {k:52s} {w.mean():7.3f} +- {w.std(ddof=1):.3f} s  {anteil:5.1f} %")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--konfig", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--wiederholungen", type=int, default=7)
    parser.add_argument(
        "--teile", default="gradient,abweichung,zeit,speicher,profil,bloecke", help="Komma-Liste"
    )
    parser.add_argument(
        "--fassungen", default=",".join(FASSUNGEN), help="Komma-Liste, muss 'heute' enthalten"
    )
    args = parser.parse_args()
    gewaehlt = args.fassungen.split(",")
    unbekannt = [f for f in gewaehlt if f not in FASSUNGEN]
    if unbekannt or "heute" not in gewaehlt:
        raise ValueError(
            f"Fassungen {gewaehlt}: unbekannt {unbekannt}; 'heute' (Massstab) muss dabei sein."
        )
    for name in [f for f in FASSUNGEN if f not in gewaehlt]:
        del FASSUNGEN[name]
    if args.wiederholungen < 5:
        raise ValueError("Es braucht mindestens fuenf Wiederholungen.")
    for pfad in (args.konfig, args.checkpoint):
        if not pfad.is_file():
            raise FileNotFoundError(f"Die Datei '{pfad}' gibt es nicht.")
    teile = set(args.teile.split(","))

    if "gradient" in teile:
        drucke_gradiententest(gradiententest())

    filt, x, n_adj = echter_zustand(args.konfig, args.checkpoint)
    gs = adjungierte(filt, n_adj)
    if "abweichung" in teile:
        abweichung(filt, x, gs)
    if "zeit" in teile:
        print("\nZeitmessung:", flush=True)
        drucke_zeiten(zeitmessung(filt, x, gs, args.wiederholungen))
    if "speicher" in teile:
        speichermessung(filt, x, gs)
    if "profil" in teile:
        profil(filt, x, gs)
    if "bloecke" in teile:
        blockzeiten(filt, x, gs, args.wiederholungen)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
