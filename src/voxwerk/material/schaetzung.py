# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Fehlende Werte schätzen aus Dichte, E1, E3, Xt und Zt.

Für Werkstoffe, die zu keiner der Klassen in `klassen.py` passen -- vor allem Fasertypen (CF, GF)
und eigene Mischungen. Eine Klasse "Faser" gibt es nicht: Glas und Carbon unterscheiden sich, und
die Matrix wechselt (Nylon, PET, PETG ...). Die Schätzung hängt deshalb nur an den
Datenblattwerten **E1, E3, Xt, Zt**.

Alle Ergebnisse sind **Annahmen [A]**, keine Messwerte und nicht als konservativ belegt. Die Quellen
(gelesen, `docs/materialwerte_recherche.md`, Nachtrag 7):

- **Querkontraktion nach dem Modul:** 0,40 unter 1500 MPa, 0,35 von 1500 bis 10000 MPa (DuPont,
  "Zytel and Minlon Design Information", für FE-Rechnungen gedacht). Darüber deckt die Quelle
  nichts ab; es gibt dann eine Meldung statt eines stillen Werts.
- **Schubmodul G13:** Huber-Näherung für orthotrope Platten, wie sie Scapin et al. 2021
  (PMC8399301, Gl. 3) für gedrucktes Carbon-Nylon ohne Schubversuch anwenden: G = sqrt(Ea Eb) / (2
  (1 + sqrt(nu_ab nu_ba))). Mit der Gegenseitigkeit nu_31 = nu_13 E3 / E1 folgt die Form in
  `g13_huber`.
- **Schubfestigkeit S = 0,5 Zt:** Ticona, "Designing with Plastic": halbe Zugfestigkeit (Tresca)
  oder Datenblatt-Schubwert, je nachdem was kleiner ist. Gilt für Spritzguss; auf Z-Richtung
  gedruckter Teile übertragen ist es eine Annahme.
- **Druck gleich Zug (Xc = Xt, Zc = Zt):** Bei kleinen Dehnungen sind Zug- und Druckkurve
  praktisch gleich (DuPont). Bei Glasfaser-Nylon liegt Xc/Xt zwischen 1,14 und 1,57. Für Fasern
  ist die Gleichheit **nicht** als konservativ belegt.

Die Streuungen (`STREUUNG`) sind ebenfalls angesetzt; kein Messwert, größer als bei den Klassen.
"""

from __future__ import annotations

import math

from voxwerk.material.klassen import NICHT_IM_DATENBLATT

POISSON_GRENZE_NIEDRIG_MPA = 1500.0
POISSON_GRENZE_HOCH_MPA = 10000.0
SCHUB_ZU_ZUG_QUER = 0.5
"""S / Zt, Ticona (Tresca)."""

STREUUNG: dict[str, float] = {"Zt": 0.3, "S": 0.4, "G13": 0.4}
"""Angesetzte relative Streuung; größer als in den Klassen, weil weniger belegt."""


def _positiv(name: str, wert: float | None) -> float:
    if wert is None or not wert > 0.0:
        raise ValueError(
            f"Für die Schätzung fehlt ein brauchbarer Wert für {name} (angegeben: {wert}). "
            "Der Wert muss positiv sein; die Schätzung hängt an den Datenblattwerten."
        )
    return float(wert)


def poisson_aus_modul(E_MPa: float) -> float:
    """Querkontraktion nach dem Modul (DuPont-Stufen).

    Raises:
        ValueError: bei E <= 0 oder E > 10000 MPa. Darüber deckt die Quelle nichts ab.
    """
    E = _positiv("E", E_MPa)
    if E > POISSON_GRENZE_HOCH_MPA:
        raise ValueError(
            f"Für E = {E:g} MPa gibt die Quelle (DuPont, Zytel/Minlon Design Information) keine "
            f"Querkontraktion an; sie gilt bis {POISSON_GRENZE_HOCH_MPA:g} MPa. "
            "Bitte nu12 und nu13 selbst eintragen."
        )
    return 0.40 if E < POISSON_GRENZE_NIEDRIG_MPA else 0.35


def g13_huber(E1_MPa: float, E3_MPa: float, nu13: float) -> float:
    """Schubmodul quer zu den Schichten nach Huber (Scapin et al. 2021, Gl. 3).

    G = sqrt(E1 E3) / (2 (1 + sqrt(nu13 nu31))) mit nu31 = nu13 E3 / E1 (Gegenseitigkeit). Im
    isotropen Fall (E1 = E3) ist das E / (2 (1 + nu)).

    Args:
        nu13: Kontraktion in z bei Zug in x (Konvention des Projekts).
    """
    E1 = _positiv("E1_MPa", E1_MPa)
    E3 = _positiv("E3_MPa", E3_MPa)
    if nu13 is None or not nu13 >= 0.0:
        raise ValueError(f"nu13 muss mindestens 0 sein (angegeben: {nu13}).")
    nu31 = nu13 * E3 / E1
    return math.sqrt(E1 * E3) / (2.0 * (1.0 + math.sqrt(nu13 * nu31)))


def schaetze_fehlende(
    *,
    E1_MPa: float | None,
    E3_MPa: float | None,
    Xt_MPa: float | None,
    Zt_MPa: float | None,
) -> dict[str, float]:
    """Die sechs fehlenden Werte (`NICHT_IM_DATENBLATT`) aus den Datenblattwerten schätzen.

    Raises:
        ValueError: wenn ein Datenblattwert fehlt oder nicht positiv ist, oder wenn E1 über der
            Grenze der Querkontraktionsquelle liegt.
    """
    E1 = _positiv("E1_MPa", E1_MPa)
    E3 = _positiv("E3_MPa", E3_MPa)
    Xt = _positiv("Xt_MPa", Xt_MPa)
    Zt = _positiv("Zt_MPa", Zt_MPa)
    nu = poisson_aus_modul(E1)
    werte = {
        "nu12": nu,
        "nu13": nu,
        "G13_MPa": g13_huber(E1, E3, nu),
        "Xc_MPa": Xt,
        "Zc_MPa": Zt,
        "S_MPa": SCHUB_ZU_ZUG_QUER * Zt,
    }
    assert set(werte) == set(NICHT_IM_DATENBLATT)
    return werte


def ergaenze_profilwerte(
    *,
    E1_MPa: float,
    E3_MPa: float,
    Xt_MPa: float,
    Zt_MPa: float,
    gegeben: dict[str, float | None],
) -> tuple[dict[str, float], tuple[str, ...]]:
    """Die sechs Werte eines Profils: gegebene bleiben, fehlende werden geschätzt.

    Args:
        gegeben: Werte aus dem Experten-Modus der Profildatei; `None` oder fehlend heißt "schätzen".

    Returns:
        Alle sechs Werte und die Namen der geschätzten (in der Reihenfolge von
        `NICHT_IM_DATENBLATT`).

    Raises:
        ValueError: bei unbrauchbaren Datenblattwerten, oder wenn E1 über der Quellengrenze liegt
            und nu12 oder nu13 fehlen.
    """
    fehlt = [n for n in NICHT_IM_DATENBLATT if gegeben.get(n) is None]
    werte = {n: gegeben[n] for n in NICHT_IM_DATENBLATT if gegeben.get(n) is not None}
    if not fehlt:
        return {n: float(werte[n]) for n in NICHT_IM_DATENBLATT}, ()
    # nu nur schätzen, wenn es fehlt; sonst gilt die Grenze der Quelle nicht.
    nu_gegeben = [n for n in ("nu12", "nu13") if n in werte]
    if len(nu_gegeben) == 2:
        nu_geschaetzt = None
    else:
        nu_geschaetzt = poisson_aus_modul(E1_MPa)
    nu12 = werte.get("nu12", nu_geschaetzt)
    nu13 = werte.get("nu13", nu_geschaetzt)
    E1 = _positiv("E1_MPa", E1_MPa)
    E3 = _positiv("E3_MPa", E3_MPa)
    Xt = _positiv("Xt_MPa", Xt_MPa)
    Zt = _positiv("Zt_MPa", Zt_MPa)
    schaetzung = {
        "nu12": nu12,
        "nu13": nu13,
        "G13_MPa": g13_huber(E1, E3, nu13),
        "Xc_MPa": Xt,
        "Zc_MPa": Zt,
        "S_MPa": SCHUB_ZU_ZUG_QUER * Zt,
    }
    ergebnis = {n: float(werte.get(n, schaetzung[n])) for n in NICHT_IM_DATENBLATT}
    return ergebnis, tuple(n for n in NICHT_IM_DATENBLATT if n in fehlt)


ANNAHMEN_SATZ: str = (
    "Nicht gemessen, als Annahme geschätzt: nu12 = nu13 nach dem Modul (DuPont: 0,40 unter "
    "1500 MPa, sonst 0,35), G13 nach Huber aus E1, E3 und nu13 (Scapin et al. 2021), "
    "Xc = Xt und Zc = Zt (Druck gleich Zug, nicht als konservativ belegt), S = 0,5 * Zt "
    "(Ticona, Spritzguss). Entwurfsrechnung mit angenommenen Werten, kein messtechnisch "
    "abgesicherter Festigkeitsnachweis."
)
"""Der Satz, der die geschätzten Werte benennt; steht in `probenprofil` (eine Herleitung)."""


def schaetzung_herkunft(quelle: str) -> str:
    """Ein Satz für `probenprofil`: was gemessen ist und was angenommen."""
    return f"Dichte, E1, E3, Xt und Zt aus {quelle}. {ANNAHMEN_SATZ}"
