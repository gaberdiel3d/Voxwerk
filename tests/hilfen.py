"""Hergeleitete Schranken, die mehrere Testreihen brauchen.

Hier steht nichts, was man sich merken muesste -- hier steht, was sich
**herleiten** laesst. Eine Schranke, die an zwei Stellen gebraucht wird,
gehoert an eine: sonst kann sie an einer Stelle falsch werden, ohne dass es
an der anderen auffaellt. Genau so ist sie einmal falsch geblieben (siehe
`gesaettigter_rest`).
"""

from __future__ import annotations

import numpy as np

from strukturoptimierer.manufacturing import Ueberhangfilter


def gesaettigter_rest(filter_: Ueberhangfilter, n_stuetzen: int) -> float:
    """Obere Schranke fuer alles, was der Filter entfernt haben sollte.

    `sqrt(eps)/2` gilt nur fuer die **erste** ungestuetzte Schicht. Danach
    geht der Rest einer Schicht als Stuetzwert in die naechste ein und
    waechst: gemessen 0,0050, dann 0,0087, 0,0116, 0,0141 und so fort. Die
    Folge

        r_neu = smin(1, smax(r, ..., r))

    laeuft aber in einen Fixpunkt, weil `smax` mit Q < P kleine Werte
    schrumpfen laesst und das glatte Minimum nur `sqrt(eps)/2` wieder
    hinzufuegt. Mit den Vorgabewerten liegt er bei 0,0288 fuer drei Stuetzen
    und bei 0,0319 fuer fuenf -- also bei etwa 6 Prozent der
    Entscheidungsschwelle.

    **Das ist eine echte obere Schranke, keine Faustregel:** Liegen alle
    Stuetzen eines Elements auf dem Fixpunkt, kommt genau er wieder heraus.
    Per Induktion kann damit kein Element darueber steigen, dessen Blaupause
    hoechstens 1 ist.

    `n_stuetzen` ist die Zahl der Stuetzen, die **wirksam** werden, und die
    haengt am Gitter: In einer Scheibe von einem Element Dicke sind es drei,
    im vollen Gitter fuenf. `Q` kommt in beiden Faellen unveraendert aus
    n_S = 5, wie es die Arbeit am Gebietsrand auch haelt. Der Wert steht
    deshalb ohne Vorgabewert da -- er ist eine Eigenschaft des Falls, keine
    Voreinstellung, und ein stillschweigend falscher Vorgabewert waere genau
    die Art Fehler, die diese Datei verhindern soll.
    """
    r = 0.0
    for _ in range(1000):
        gross_xi = (n_stuetzen * r**filter_.p) ** (1.0 / filter_.q)
        neu = (
            1.0 + gross_xi - np.sqrt((1.0 - gross_xi) ** 2 + filter_.eps) + np.sqrt(filter_.eps)
        ) / 2.0
        if abs(neu - r) < 1e-15:
            return float(neu)
        r = neu
    raise AssertionError("Der Rest laeuft nicht in einen Fixpunkt -- Formel pruefen.")
