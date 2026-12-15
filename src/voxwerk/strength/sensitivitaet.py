# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die adjungierte Ableitung der Festigkeitsbedingung.

Konzept, "Festigkeit": "Sensitivitaet: je Lastfall eine adjungierte Loesung
`K lambda_k = -dG_k/du` mit derselben Faktorisierung;
`dG_k/drho_e = dG_k/drho_e (ueber rho_e^q) + lambda_k^T (dK/drho_e) u_k`."

**Die Dichte wirkt zweimal auf die Spannung.** Unmittelbar ueber den Vorfaktor
`rho^q`, und mittelbar ueber das Verschiebungsfeld, das sich mit der
Steifigkeit aendert. Beide Anteile gehoeren in den Gradienten. Faellt einer
weg, stimmt er trotzdem "fast" -- und der Lauf konvergiert langsam oder in die
falsche Richtung, ohne dass etwas offensichtlich kaputt ist. Deshalb lassen
sich die Anteile hier einzeln abfragen (`nur="unmittelbar"` oder
`"mittelbar"`), und die Tests pruefen jeden fuer sich.

**Warum das Vorzeichen so herauskommt.** Fuer `G(rho, u(rho))` mit
`K(rho) u = F` gilt

    dG/drho = dG/drho|_u + (dG/du)^T du/drho ,   du/drho = -K^(-1) (dK/drho) u

Mit `lambda` aus `K lambda = -dG/du` wird daraus
`dG/drho = dG/drho|_u + lambda^T (dK/drho) u` -- genau die Form des Konzepts.
Das Minuszeichen steckt in `lambda`, nicht im zweiten Term; wer es an beiden
Stellen setzt, bekommt einen Gradienten mit richtiger Groesse und falscher
Richtung.

**Eine Faktorisierung fuer alles.** Zustandsloesung und Adjungierte benutzen
dieselbe Matrix -- das Konzept verlangt es ausdruecklich ("mit derselben
Faktorisierung"), und es ist der teure Teil einer Iteration. Deshalb nimmt
diese Funktion fertige Loesungen und den Loeser entgegen, statt selbst zu
faktorisieren; `Funktionale` baut beides einmal und gibt es an Nachgiebigkeit
und Festigkeit weiter.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

from voxwerk.fem.operator import FEOperator, simp_skalierung
from voxwerk.strength.bedingung import Bedingungswert, Festigkeitsbedingung
from voxwerk.strength.spannung import SPANNUNGSEXPONENT, elementspannungen

ANTEILE = ("beide", "unmittelbar", "mittelbar")


def _ableitung_der_spannungsskalierung(rho: np.ndarray, q: float) -> np.ndarray:
    """`d(rho^q)/drho = q rho^(q-1)`, bei `rho = 0` auf null gesetzt.

    Bei `q < 1` ist die Ableitung an der Null unendlich. Ein leeres Element
    traegt aber keine Spannung -- genau dafuer steht `q` in der Rechnung --,
    und ein unendlicher Gradient wuerde den Optimierer dort festnageln.
    Dieselbe Behandlung wie bei der Nachgiebigkeit, wo `rho^(p-1)` an der Null
    ebenfalls abgefangen wird.
    """
    with np.errstate(divide="ignore", invalid="ignore"):
        wert = q * rho ** (q - 1.0)
    return np.where(np.isfinite(wert), wert, 0.0)


def festigkeit_und_ableitung(
    operator: FEOperator,
    dichte: np.ndarray,
    kraefte: Sequence[np.ndarray],
    bedingungen: Sequence[Festigkeitsbedingung],
    e_min: float = 1e-9,
    strafexponent: float = 3.0,
    spannungsexponent: float = SPANNUNGSEXPONENT,
    nachfuehren: bool = True,
    verfahren: str = "automatisch",
    loeser=None,
    loesungen: Sequence[np.ndarray] | None = None,
    nur: str = "beide",
    warmstart=None,
    volumen: Sequence | None = None,
    operatoren: Sequence[FEOperator] | None = None,
) -> tuple[list[Bedingungswert], list[np.ndarray]]:
    """Wert und Ableitung jeder Festigkeitsbedingung nach der Dichte.

    Args:
        operator: Das FE-Modell.
        dichte: Die **gedruckte** Dichte je Element, Form (nel,).
        kraefte: Ein Kraftvektor je Lastfall.
        bedingungen: Eine `Festigkeitsbedingung` je Lastfall, in derselben
            Reihenfolge. Sie tragen ihre Normierung ueber die Iterationen.
        e_min: Reststeifigkeit leerer Elemente.
        strafexponent: Der SIMP-Exponent p der **Steifigkeit**.
        spannungsexponent: Der Exponent q der **Spannung**, q < p.
        nachfuehren: Ob die Normierung `c_k` nachgefuehrt wird. In der Schleife
            ja, einmal je Iteration; fuer einen Differenzenquotienten nein.
        loeser: Ein fertiger Loeser fuer `K(rho)`. Ohne Angabe wird selbst
            zusammengebaut und faktorisiert -- bequem fuer Tests, in der
            Schleife aber Verschwendung.
        loesungen: Fertige Zustandsloesungen je Lastfall. Ohne Angabe werden
            sie geloest. **Nur fuer Tests**, die das Verschiebungsfeld
            festhalten wollen.
        nur: Welcher Anteil der Ableitung gebildet wird. "beide" ist der
            Normalfall; "unmittelbar" und "mittelbar" dienen den Tests, die
            jeden Anteil einzeln pruefen.
        warmstart: Gedaechtnis fuer die adjungierte Loesung, als Startvektor
            der naechsten Iteration (siehe `fem.loeser.Warmstart`). Ohne
            Angabe beginnt jede Loesung bei null -- so rechnet jeder Aufruf
            ausserhalb der Optimierungsschleife.

        volumen: Je Lastfall die Matrix V der Volumenlast (Form (ndof, nel)) oder None; `kraefte`
            sind dann die Lasten bei dieser Dichte. Die Last haengt von der Dichte ab; der
            mittelbare Anteil bekommt `- lambda^T V` (mit `K lambda = -dg/du`).
        operatoren: Je Lastfall der Operator, mit dessen Sperren gelöst wurde (Bolzenkontakt,
            `fem/kontakt.py`: je Lastfall eine eigene Kontaktmenge), oder None für `operator`.
            `loeser` ist dann eine Liste mit einem Löser je Lastfall.

    Returns:
        Je Lastfall der Bedingungswert und die Ableitung nach der Dichte,
        Form (nel,).

    Raises:
        ValueError: bei falschen Formen, falscher Zahl von Bedingungen oder
            unbekanntem `nur`.
    """
    if nur not in ANTEILE:
        raise ValueError(f"`nur` muss eines von {', '.join(ANTEILE)} sein, angegeben ist '{nur}'.")
    rho = np.asarray(dichte, dtype=np.float64).ravel()
    if rho.size != operator.nel:
        raise ValueError(
            f"Die Dichte braucht einen Wert je Element ({operator.nel}), angegeben sind {rho.size}."
        )
    lasten = [np.asarray(f, dtype=np.float64).ravel() for f in kraefte]
    if len(bedingungen) != len(lasten):
        raise ValueError(
            f"Es gibt {len(lasten)} Lastfälle, aber {len(bedingungen)} Bedingungen -- je "
            "Lastfall gehört genau eine dazu, weil jede ihre eigene Normierung trägt."
        )

    skalierung = simp_skalierung(rho, e_min=e_min, strafexponent=strafexponent)
    if operatoren is not None:
        if len(operatoren) != len(lasten) or not isinstance(loeser, (list, tuple)):
            raise ValueError(
                "Mit einem Operator je Lastfall gehört auch je Lastfall ein Löser dazu: "
                f"{len(lasten)} Lastfälle, {len(operatoren)} Operatoren."
            )
        if loesungen is None:
            raise ValueError("Mit einem Operator je Lastfall müssen die Lösungen angegeben sein.")
    if loeser is None:
        loeser = operator.faktorisieren(
            operator.matrix_zum_loesen(skalierung, verfahren), verfahren, skalierung=skalierung
        )
    if loesungen is None:
        loesungen = [loeser.solve(f) for f in lasten]
    elif len(loesungen) != len(lasten):
        raise ValueError(f"Es gibt {len(lasten)} Lastfälle, aber {len(loesungen)} Lösungen.")

    s_spannung = np.clip(rho, 0.0, 1.0) ** spannungsexponent
    d_s_spannung = _ableitung_der_spannungsskalierung(np.clip(rho, 0.0, 1.0), spannungsexponent)
    # d s_steifigkeit / d rho = p rho^(p-1) (1 - E_min).
    with np.errstate(divide="ignore", invalid="ignore"):
        d_s_steif = strafexponent * rho ** (strafexponent - 1.0) * (1.0 - e_min)
    d_s_steif = np.where(np.isfinite(d_s_steif), d_s_steif, 0.0)

    werte: list[Bedingungswert] = []
    ableitungen: list[np.ndarray] = []
    matrizen = [None] * len(lasten) if volumen is None else list(volumen)
    if len(matrizen) != len(lasten):
        raise ValueError(f"Es gibt {len(lasten)} Lastfälle, aber {len(matrizen)} Volumenlasten.")
    for nummer, (bedingung, u) in enumerate(zip(bedingungen, loesungen, strict=True)):
        # Die unskalierte Spannung: sie haengt nur an u, nicht an rho.
        roh = elementspannungen(operator, u)  # (nel, 6)
        wert = bedingung.auswerten(roh * s_spannung[:, None], nachfuehren=nachfuehren)
        d_sigma = wert.ableitung  # (nel, 6)

        ableitung = np.zeros(operator.nel, dtype=np.float64)

        if nur in ("beide", "unmittelbar"):
            # dG/drho|_u = (dG/dsigma . sigma_roh) * d(rho^q)/drho
            ableitung += np.einsum("ek,ek->e", d_sigma, roh) * d_s_spannung

        if nur in ("beide", "mittelbar"):
            # dG/du: je Element s_q * (C B)^T (dG/dsigma), aufsummiert auf die
            # globalen Freiheitsgrade. `elementspannungen` bildet sigma = C B u,
            # also ist die Transponierte genau die Rueckwaertsrichtung davon.
            from voxwerk.fem.hexaeder import b_matrix_mitte

            cb = operator.konstitutivmatrix @ b_matrix_mitte(operator.gitter.h_mm)  # (6, 24)
            je_element = (d_sigma * s_spannung[:, None]) @ cb  # (nel, 24)
            dg_du = np.zeros(operator.ndof, dtype=np.float64)
            np.add.at(dg_du, operator.dofzuordnung, je_element)
            # Gelagerte Freiheitsgrade tragen nichts: Dort ist u vorgegeben (auch in den schräg
            # gesperrten Richtungen eines Bolzenlagers).
            dg_du = (operator if operatoren is None else operatoren[nummer]).sperre(dg_du)

            fall_loeser = loeser[nummer] if isinstance(loeser, (list, tuple)) else loeser
            lam = fall_loeser.solve(
                -dg_du,
                start=None if warmstart is None else warmstart.start("adjungiert", nummer),
            )
            if warmstart is not None:
                warmstart.merke("adjungiert", nummer, lam)
            ableitung += d_s_steif * operator.elementenergie(lam, u)
            if matrizen[nummer] is not None:
                ableitung -= np.asarray(matrizen[nummer].T @ lam)

        werte.append(wert)
        ableitungen.append(ableitung)
    return werte, ableitungen
