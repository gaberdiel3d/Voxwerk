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


def _ein_schritt(filter_: Ueberhangfilter, r: float, n_stuetzen: int) -> float:
    """Eine Schicht weiter: `r_neu = smin(1, smax(r, ..., r))`."""
    gross_xi = (n_stuetzen * r**filter_.p) ** (1.0 / filter_.q)
    return float(
        (1.0 + gross_xi - np.sqrt((1.0 - gross_xi) ** 2 + filter_.eps) + np.sqrt(filter_.eps)) / 2.0
    )


def rest_nach_schichten(filter_: Ueberhangfilter, n_stuetzen: int, schichten: int) -> float:
    """Was nach `schichten` ungestuetzten Schichten ueber dem Bett stehen bleibt.

    `sqrt(eps)/2` ist nicht diese Zahl. Es ist der Rest, den das glatte Minimum
    bei **maximal ungleichen** Eingaben laesst -- der Ueberschuss waechst mit
    dem Unterschied der Eingaben und strebt gegen `sqrt(eps)/2`; bei
    **gleichen** Eingaben ist `smin` dagegen **exakt**. Nachgerechnet mit
    eps = 1e-4: `smin(0,5, 0,5)` laesst 0,000000, `smin(0,5, 0,499)` laesst
    0,000475, `smin(1, 0)` laesst 0,004975, und der Grenzwert ist 0,005000.

    Fuer die erste ungestuetzte Schicht steht deshalb `smin(1, 0)`, also
    0,004975 und nicht 0,005000. Danach
    waechst der Rest: 0,008720, 0,011769, 0,014316 und so fort, dem Fixpunkt
    aus `gesaettigter_rest` entgegen.

    Diese Naeherung hat an einem Tag dreimal zugeschlagen (Fehler 49 und 52).
    Deshalb steht hier die Folge selbst und nicht ihr Grenzwert.
    """
    if schichten < 0:
        raise ValueError(f"Die Schichtzahl darf nicht negativ sein, angegeben ist {schichten}.")
    r = 0.0
    for _ in range(schichten):
        r = _ein_schritt(filter_, r, n_stuetzen)
    return r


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
        weiter = _ein_schritt(filter_, r, n_stuetzen)
        if abs(weiter - r) < 1e-15:
            return weiter
        r = weiter
    raise AssertionError("Der Rest laeuft nicht in einen Fixpunkt -- Formel pruefen.")
