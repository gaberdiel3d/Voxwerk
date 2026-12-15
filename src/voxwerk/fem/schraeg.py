# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Schräge Sperren: ein Knoten ist in Richtungen gesperrt, die nicht x, y oder z sind.

Ein Lager sperrt Freiheitsgrade in x, y oder z. Das **Bolzenlager** (Nutzer, 12.12.2026, Weg A)
hält die Wand einer Bohrung dagegen **radial** (auf Wunsch auch axial oder tangential), und die
radiale Richtung wechselt von Knoten zu Knoten. Je gesperrtem Knoten n steht hier der Projektor
Q_n = Σ e e^T auf die gesperrten Einheitsrichtungen e; frei bleibt Π_n = I - Q_n.

**Exakt, nicht als steife Feder.** Gelöst wird

    A u = f,   A = Π K Π + b Q,   (Π, Q blockdiagonal; außerhalb der Sperrknoten Π = I, Q = 0)

mit b dem Diagonalwert gesperrter Freiheitsgrade (`bcdiag`, größter Eintrag von K_e). Das ist
die Verallgemeinerung von "Zeile und Spalte null, b auf der Diagonalen" auf schräge Richtungen:
Für Q = e_i e_i^T ist es genau ein gesperrter Freiheitsgrad. Mit Q f = 0 folgt Q u = 0, und Π u
löst die Aufgabe mit der Zwangsbedingung. Eine steife Feder (Straffaktor) war der erste Versuch:
Mit 10, 100 und 1000 E h brauchte das Mehrgitter 155, 429 und keine Konvergenz (12.12.2026,
Arbeitsstand); die Projektion hat keinen Straffaktor und lässt die Kondition, wie sie ist.

Im Mehrgitter wird die feinste Prolongation zu Π P; die Grobmatrizen sind dann P^T Π K Π P
(der Q-Teil fällt heraus, weil Q Π = 0), elementweise wie bei gesperrten Freiheitsgraden mit
Π_e statt der Diagonalmaske D_e.
"""

from __future__ import annotations

import numpy as np
import scipy.sparse as sp

Sperren = tuple[np.ndarray, np.ndarray]
"""(Knoten (m,), Q (m, 3, 3) Projektoren auf die gesperrten Richtungen), Knoten aufsteigend."""

BOLZEN_RICHTUNGEN: tuple[str, ...] = ("radial", "axial", "tangential")
"""Die Richtungen, die ein Bolzenlager sperren kann, bezogen auf die Achse der Bohrung."""

PROJEKTOR_TOLERANZ = 1e-10
"""Absolute Toleranz für Symmetrie und Idempotenz eines Projektors (Einträge liegen in [-1, 1])."""

LASTANTEIL_TOLERANZ = 1e-9
"""Relativer Anteil einer Kraft in gesperrter Richtung, ab dem sie als "nicht null" gilt."""


def keine_sperren() -> Sperren:
    """Leere schräge Sperren."""
    return np.empty(0, dtype=np.int64), np.empty((0, 3, 3), dtype=np.float64)


def pruefe_sperren(sperren: Sperren | None, ndof: int, gesperrte_dofs: np.ndarray) -> Sperren:
    """Die schrägen Sperren sortiert und geprüft.

    Raises:
        ValueError: bei falscher Form, Knoten außerhalb des Gitters, doppelten Knoten, einem
            Block, der kein symmetrischer Projektor ist, oder einem Knoten, an dem ein Lager
            schon einen Freiheitsgrad sperrt.
    """
    if sperren is None:
        return keine_sperren()
    knoten = np.asarray(sperren[0], dtype=np.int64).ravel()
    q = np.array(sperren[1], dtype=np.float64)
    if q.shape != (knoten.size, 3, 3):
        raise ValueError(
            f"Schräge Sperren brauchen je Knoten eine 3x3-Matrix: {knoten.size} Knoten, Blöcke "
            f"der Form {q.shape}."
        )
    if knoten.size == 0:
        return keine_sperren()
    reihenfolge = np.argsort(knoten, kind="stable")
    knoten, q = knoten[reihenfolge], q[reihenfolge]
    if knoten[0] < 0 or 3 * knoten[-1] + 2 >= ndof:
        raise ValueError(f"Schräge Sperren liegen außerhalb der Knoten 0 bis {ndof // 3 - 1}.")
    if np.any(np.diff(knoten) == 0):
        raise ValueError("Ein Knoten hat zwei schräge Sperren; sie gehören in einen Projektor.")
    if not np.all(np.isfinite(q)):
        raise ValueError("Eine schräge Sperre hat einen nicht endlichen Wert.")
    if (
        np.max(np.abs(q - q.transpose(0, 2, 1))) > PROJEKTOR_TOLERANZ
        or np.max(np.abs(q @ q - q)) > PROJEKTOR_TOLERANZ
    ):
        raise ValueError(
            "Eine schräge Sperre ist kein Projektor (symmetrisch und Q Q = Q); sie muss aus "
            "Einheitsrichtungen e e^T gebildet sein, die senkrecht aufeinander stehen."
        )
    if np.any(np.trace(q, axis1=1, axis2=2) < 0.5):
        raise ValueError("Eine schräge Sperre sperrt keine Richtung.")
    knoten_der_lager = np.unique(np.asarray(gesperrte_dofs, dtype=np.int64) // 3)
    if np.intersect1d(knoten, knoten_der_lager).size:
        raise ValueError(
            "Ein Knoten ist zugleich in einem Lager und schräg gesperrt (Bolzenlager); ein Knoten "
            "gehört zu einem von beiden."
        )
    q = 0.5 * (q + q.transpose(0, 2, 1))
    # Rundungsreste auf exakt 0 und 1: Sonst bleibt in Π = I - Q bei voller Sperre ein Rest um
    # 1e-16, und die Grob-Freiheitsgrade an der Bohrung gelten im Mehrgitter nicht als tot (die
    # gröbste Matrix wurde fast singulär; gemessen 64 statt 21 CG-Schritte, 12.12.2026).
    q[np.abs(q) < PROJEKTOR_TOLERANZ] = 0.0
    q[np.abs(q - 1.0) < PROJEKTOR_TOLERANZ] = 1.0
    return knoten, q


def sperr_dofs(sperren: Sperren) -> np.ndarray:
    """Alle drei Freiheitsgrade je schräg gesperrtem Knoten, aufsteigend."""
    return (3 * sperren[0][:, None] + np.arange(3)[None, :]).ravel()


def gesperrter_anteil(v: np.ndarray, sperren: Sperren) -> np.ndarray:
    """Q_n v_n je Sperrknoten, Form (m, 3)."""
    return np.einsum("mij,mj->mi", sperren[1], v.reshape(-1, 3)[sperren[0]])


def projiziere(v: np.ndarray, sperren: Sperren) -> np.ndarray:
    """Π v: eine Kopie von `v` ohne die gesperrten Anteile an den Sperrknoten."""
    w = np.array(v, dtype=np.float64)
    if sperren[0].size:
        w.reshape(-1, 3)[sperren[0]] -= gesperrter_anteil(v, sperren)
    return w


def projektor(ndof: int, sperren: Sperren) -> sp.csr_matrix:
    """Π als dünne Matrix (Einheitsmatrix bis auf die 3x3-Blöcke I - Q_n)."""
    return (sp.identity(ndof, format="csr") - blockmatrix(ndof, sperren)).tocsr()


def blockmatrix(ndof: int, sperren: Sperren, gewicht: np.ndarray | None = None) -> sp.csr_matrix:
    """Q (oder B Q mit einem Gewicht je Sperrknoten) als dünne Matrix aus den 3x3-Blöcken."""
    knoten, q = sperren
    if gewicht is not None:
        q = q * np.asarray(gewicht, dtype=np.float64)[:, None, None]
    basis = 3 * knoten[:, None, None]
    i = np.arange(3)
    zeilen = np.broadcast_to(basis + i[None, :, None], q.shape).ravel()
    spalten = np.broadcast_to(basis + i[None, None, :], q.shape).ravel()
    m = sp.coo_matrix((q.ravel(), (zeilen, spalten)), shape=(ndof, ndof)).tocsr()
    m.eliminate_zeros()
    return m


def sperrdiagonale(knotenbloecke: np.ndarray) -> np.ndarray:
    """Der Wert B je Sperrknoten für die gesperrten Richtungen: Spur(K_nn) / 3.

    Für die Lösung ist B gleichgültig (mit Q f = 0 ist Q u = 0), nicht aber für den Glätter.
    Mit einem festen Wert (zuerst der größte Eintrag von K_e wie bei gesperrten Freiheitsgraden)
    ist der Block Π K_nn Π + b Q bei schräger Richtung stark gekoppelt, und der Jacobi-Glätter
    wirkt dort schlecht: gemessen an einer gleitenden Fläche 21 CG-Schritte achsparallel gegen 56
    bei 30° und 64 bei 45° (27.648 Elemente, 12.12.2026). Mit B = Spur(K_nn) / 3 ist der Block bei
    annähernd isotropem K_nn nahe B I.
    """
    b = np.trace(knotenbloecke, axis1=1, axis2=2) / 3.0
    if np.any(b <= 0.0) or not np.all(np.isfinite(b)):
        raise ValueError("Ein schräg gesperrter Knoten hat keine Steifigkeit.")
    return b


def knotenbloecke(
    abmessungen: tuple[int, int, int],
    elementmatrix: np.ndarray,
    skalierung: np.ndarray,
    knoten: np.ndarray,
) -> np.ndarray:
    """Die 3x3-Diagonalblöcke K_nn der Steifigkeit an `knoten`, Form (m, 3, 3).

    `skalierung` hat Null an Elementen, die nicht im System sind. Lokale Knoten wie in
    `fem/matrixfrei.py`: x am schnellsten, dann y, dann z.
    """
    nx, ny, nz = (int(a) for a in abmessungen)
    nnx, nny = nx + 1, ny + 1
    ix = knoten % nnx
    iy = (knoten // nnx) % nny
    iz = knoten // (nnx * nny)
    bloecke = np.zeros((knoten.size, 3, 3))
    for cz in range(2):
        for cy in range(2):
            for cx in range(2):
                ex, ey, ez = ix - 1 + cx, iy - 1 + cy, iz - 1 + cz
                da = (ex >= 0) & (ex < nx) & (ey >= 0) & (ey < ny) & (ez >= 0) & (ez < nz)
                e = np.where(da, ex + nx * (ey + ny * ez), 0)
                gewicht = np.where(da, skalierung[e], 0.0)
                r0 = 3 * ((1 - cx) + 2 * (1 - cy) + 4 * (1 - cz))
                bloecke += gewicht[:, None, None] * elementmatrix[r0 : r0 + 3, r0 : r0 + 3]
    return bloecke


def radialrichtungen(
    koordinaten: np.ndarray, mittelpunkt: np.ndarray, achse: np.ndarray, radius_mm: float
) -> tuple[np.ndarray, np.ndarray]:
    """Die Einheitsachse und je Knoten die radiale Richtung (vom nächsten Achspunkt nach außen).

    Raises:
        ValueError: bei einer Achse der Länge null oder einem Knoten auf der Achse.
    """
    a = np.asarray(achse, dtype=np.float64)
    laenge = float(np.linalg.norm(a))
    if not np.isfinite(laenge) or laenge == 0.0:
        raise ValueError("Die Achse des Bolzenlagers hat die Länge null.")
    a = a / laenge
    relativ = np.atleast_2d(np.asarray(koordinaten, dtype=np.float64)) - np.asarray(
        mittelpunkt, dtype=np.float64
    )
    quer = relativ - np.outer(relativ @ a, a)
    abstand = np.linalg.norm(quer, axis=1)
    if np.any(abstand <= 1e-9 * radius_mm):
        raise ValueError(
            "Ein Knoten des Bolzenlagers liegt auf der Achse der Bohrung; dort gibt es keine "
            "radiale Richtung. Die Auswahl muss die Wand der Bohrung treffen."
        )
    return a, quer / abstand[:, None]


def bolzenprojektoren(
    koordinaten: np.ndarray,
    mittelpunkt: np.ndarray,
    achse: np.ndarray,
    richtungen: tuple[str, ...],
    radius_mm: float,
) -> np.ndarray:
    """Die Projektoren Σ e e^T der Bolzensperre an den Knoten `koordinaten` (m, 3).

    Radial ist die Richtung vom nächsten Achspunkt zum Knoten, axial die Achse, tangential
    Achse x radial. Alles im Druckkoordinatensystem.

    Raises:
        ValueError: bei unbekannter oder doppelter Richtung, ohne Richtung, bei einer Achse der
            Länge null oder einem Knoten auf der Achse.
    """
    unbekannt = [r for r in richtungen if r not in BOLZEN_RICHTUNGEN]
    if unbekannt or not richtungen or len(set(richtungen)) != len(richtungen):
        raise ValueError(
            f"Ein Bolzenlager sperrt eine oder mehrere der Richtungen "
            f"{', '.join(BOLZEN_RICHTUNGEN)}, jede höchstens einmal; angegeben ist "
            f"{', '.join(richtungen) if richtungen else 'keine'}."
        )
    a, radial = radialrichtungen(koordinaten, mittelpunkt, achse, radius_mm)
    einheiten = {
        "radial": radial,
        "axial": np.broadcast_to(a, radial.shape),
        "tangential": np.cross(a, radial),
    }
    q = np.zeros((radial.shape[0], 3, 3))
    for r in richtungen:
        e = einheiten[r]
        q += np.einsum("mi,mj->mij", e, e)
    return q


def vereinige(q_a: np.ndarray, q_b: np.ndarray) -> np.ndarray:
    """Der Projektor auf die Summe der gesperrten Richtungen zweier Projektoren je Knoten.

    Zwei Bolzenlager an einem Knoten (überlappende Auswahlen) sperren zusammen den Raum, den
    beide aufspannen.
    """
    werte, vektoren = np.linalg.eigh(np.asarray(q_a) + np.asarray(q_b))
    gross = (werte > 1e-9).astype(np.float64)
    return np.einsum("mik,mk,mjk->mij", vektoren, gross, vektoren)


STARRKOERPER_TOLERANZ = 1e-9
"""Relativer Eigenwert der Lagerungsmatrix, unter dem eine Starrkörperbewegung als frei gilt."""


def freie_starrkoerperbewegung(
    koordinaten: np.ndarray,
    gestuetzte_dofs: np.ndarray,
    sperren: Sperren,
) -> np.ndarray | None:
    """Eine Starrkörperbewegung, die keine Lagerung hindert, oder None.

    Für jede der sechs Starrkörperbewegungen (drei Verschiebungen, drei Drehungen um den
    Schwerpunkt der gestützten Knoten) wird gemessen, wie stark die Lager, Federn und schrägen
    Sperren sie hemmen: G = Σ R_d^T R_d über die gestützten Freiheitsgrade plus Σ R_n^T Q_n R_n
    über die Sperrknoten. Ein Eigenwert von G nahe null ist eine freie Bewegung; zurück kommt
    sie als (6,)-Vektor (Verschiebung, Drehung) im Druckkoordinatensystem.

    Federn zählen als Stütze: Sie halten, wenn auch weich. Wie viel Material zwischen den
    Stützen liegt, prüft diese Rechnung nicht (das tut die Suche nach losen Teilen).
    """
    xyz = np.asarray(koordinaten, dtype=np.float64)
    dofs = np.asarray(gestuetzte_dofs, dtype=np.int64)
    knoten_aller = np.concatenate([dofs // 3, sperren[0]])
    if knoten_aller.size == 0:
        return np.ones(6) / np.sqrt(6.0)
    mitte = xyz[knoten_aller].mean(axis=0)
    groesse = max(float(np.ptp(xyz[knoten_aller], axis=0).max()), 1e-12)

    def modi(knoten: np.ndarray) -> np.ndarray:
        """Je Knoten die 3x6-Matrix R = [I, -[r]x] (Drehung mit der Bauteilgröße skaliert)."""
        r = (xyz[knoten] - mitte) / groesse
        m = np.zeros((knoten.size, 3, 6))
        m[:, [0, 1, 2], [0, 1, 2]] = 1.0
        # u = w x r: Spalten der Drehung
        m[:, 1, 3], m[:, 2, 3] = -r[:, 2], r[:, 1]
        m[:, 0, 4], m[:, 2, 4] = r[:, 2], -r[:, 0]
        m[:, 0, 5], m[:, 1, 5] = -r[:, 1], r[:, 0]
        return m

    g = np.zeros((6, 6))
    if dofs.size:
        zeilen = modi(dofs // 3)[np.arange(dofs.size), dofs % 3]  # (d, 6)
        g += zeilen.T @ zeilen
    if sperren[0].size:
        m = modi(sperren[0])
        g += np.einsum("mia,mij,mjb->ab", m, sperren[1], m)
    werte, vektoren = np.linalg.eigh(g)
    if werte[0] > STARRKOERPER_TOLERANZ * max(float(werte[-1]), 1e-300):
        return None
    return vektoren[:, 0]
