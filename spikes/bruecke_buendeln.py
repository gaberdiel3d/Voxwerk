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

* `heute`  -- `Ueberhangfilter._bruecken_rueckwaerts` unveraendert.
* `A`      -- gebuendelt wie oben beschrieben, sonst Rechenweg wie heute.
* `B`      -- A und zusaetzlich die Potenz geteilt: `_normierter_anteil` des
  Kandidaten rechnet `(t/teiler_k)^P`, die Gewichte brauchen dieselben
  `(t/teiler_k)^(P-1)`. B bildet die Division und `^(P-1)` einmal und
  `^P` als `^(P-1) * u` (mathematisch gleich, andere Rundung).

Gemessen am echten 1-mm-Zustand (Checkpoint `amg_150_frisch`, Iteration 150,
Kette vorwaerts bis vor den Ueberhangfilter) mit so vielen Adjungierten, wie
`Funktionale.auswerten` real uebergibt (Nachgiebigkeit, je Lastfall eine
Festigkeit, Volumen). Zeit mit `perf_counter`, Speicher mit `tracemalloc`
(NumPy meldet seine Puffer dort an) in einem eigenen Durchgang.

Aufruf (PowerShell, aus dem Projektordner):
    $py = "C:\\Users\\<user>\\AppData\\Local\\Temp\\so_pardiso_venv\\Scripts\\python.exe"
    & $py -u spikes\\bruecke_buendeln.py --konfig examples\\.lauf_claude.yaml `
        --checkpoint ergebnisse\\amg_150_frisch_checkpoint.npz [--wiederholungen 7]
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
)

sys.path.insert(0, str(Path(__file__).resolve().parent))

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


FASSUNGEN: dict[str, Callable[..., list[np.ndarray]] | None] = {
    "heute": None,
    "A": bruecken_rueckwaerts_a,
    "B": bruecken_rueckwaerts_b,
}


def einsetzen(filt: Ueberhangfilter, name: str, uhr: dict[str, float] | None = None) -> None:
    """Setzt die Fassung `name` in die Instanz ein, wahlweise mit Zeitmessung."""
    funktion = FASSUNGEN[name]
    if funktion is None:

        def roh(self, *args):
            return Ueberhangfilter._bruecken_rueckwaerts(self, *args)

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
        for fassung in ("A", "B"):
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
        if name != "heute":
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
    del filt._bruecken_rueckwaerts
    gleich = all(np.array_equal(a, b) for a, b in zip(zweimal, ergebnisse["heute"], strict=True))
    print(f"\nc) Abweichung gegen heute (heute zweimal gerechnet bitgleich: {gleich}):")
    for name in ("A", "B"):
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--konfig", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--wiederholungen", type=int, default=7)
    parser.add_argument(
        "--teile", default="gradient,abweichung,zeit,speicher,profil", help="Komma-Liste"
    )
    args = parser.parse_args()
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
