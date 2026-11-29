# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Rechenkerne für den Brückenterm des Überhangfilters, mit Numba (17.11.2026).

**Warum:** Der Brückenterm braucht je Schicht und Zelle die Summe über rund 130 Ankerpaare
(1 mm, Brückenlänge 10 mm). In NumPy legt jede Verschiebung ein ganzes Schichtfeld an; die
Rechnung hängt am Arbeitsspeicher, nicht am Rechnen (gemessen: drei Prozesse nebeneinander
bremsen sich je auf das 1,8-Fache, ein Schichtfeld aus dem RAM statt aus dem Cache kostet das
Sechsfache). Ein Kern, der **jede Zelle in einem Zug** rechnet, braucht keine Zwischenfelder und
läuft auf allen Kernen.

**Gemessen** (Spike `spikes/numba_bruecke/`, 1 mm, 318.087 Elemente, echter Entwurf, 25 Schichten,
12 Threads): vorwärts 1.783 -> 204 ms (9,5-fach, **bitgleich**), Gewichte rückwärts 3.808 ->
1.076 ms (4,8-fach, Abweichung 1e-15 relativ).

**Vorwärts bitgleich:** gleiche Potenzen (`pow`, dieselben Felder), gleiche Reihenfolge der Summen.
**Rückwärts nicht bitgleich:** die Potenzen `(u/M)^(P-1)` laufen über eine Quadratkette statt
`pow`, wie schon der NumPy-Weg (`_hoch`); Abweichung gemessen 1e-15 relativ, Tests prüfen 1e-12.

**Vorzeitiger Abbruch** (nur bei geradem `P`): Alle Summanden sind dann nicht negativ; erreicht die
Teilsumme eins, ist der Kandidat `1 - Summe^(1/q)` null und die Zelle trägt nichts bei -- genau das,
was NumPy am Ende ausrechnet. Das spart die meisten Paare bei einem scharfen Entwurf.

Numba ist **optional** (Extra `schnell`): Ohne Numba läuft der NumPy-Weg unverändert. Welcher Kern
gilt, sagt `kern_info`; der Lauf nennt ihn in seinen Meldungen.
"""

from __future__ import annotations

import numpy as np

try:
    import numba
    from numba import njit, prange

    NUMBA_DA = True
except ImportError:  # pragma: no cover - hängt von der Umgebung ab
    numba = None
    NUMBA_DA = False

KERNE = ("automatisch", "numba", "numpy")


def waehle_kern(kern: str) -> str:
    """`"numba"` oder `"numpy"` aus der Wahl.

    `"automatisch"` nimmt Numba, wenn es installiert ist, sonst NumPy. Ausdrücklich `"numba"` ohne
    Numba ist ein Fehler und kein stiller Rückfall.

    Raises:
        ValueError: bei unbekannter Wahl oder `"numba"` ohne installiertes Numba.
    """
    if not isinstance(kern, str) or kern not in KERNE:
        raise ValueError(f"Der Rechenkern '{kern}' ist unbekannt; erlaubt sind {', '.join(KERNE)}.")
    if kern == "numba" and not NUMBA_DA:
        raise ValueError(
            "Der Rechenkern 'numba' ist verlangt, aber Numba ist nicht installiert. Installation: "
            'pip install "voxwerk[schnell]" -- oder den Rechenkern "numpy" bzw. "automatisch" '
            "wählen."
        )
    if kern == "automatisch":
        return "numba" if NUMBA_DA else "numpy"
    return kern


def kern_info(kern: str) -> str:
    """Der Satz für die Meldungen: welcher Kern rechnet den Brückenterm."""
    if kern == "numba" and NUMBA_DA:
        return f"Numba {numba.__version__} mit {numba.config.NUMBA_NUM_THREADS} Threads"
    return "NumPy"


def ganze_potenz(p: float) -> int:
    """`p` als ganze Zahl >= 2, sonst 0 (dann rechnen die Kerne über `pow`)."""
    return int(p) if p == int(p) and p >= 2.0 else 0


VORPRUEFUNG_RAND = 1e-9
"""Sicherheitsrand der Vorprüfung in `rueck_kern`: Eine Präfixsumme über einige hundert Summanden
zwischen 0 und 1 rundet um höchstens rund 1e-13 anders als die Summe Summand für Summand; erst ab
`1 + VORPRUEFUNG_RAND` gilt ein Paar sicher als null."""


if NUMBA_DA:

    @njit(cache=True, inline="always")
    def _ipow(r, n):
        """r hoch n (n ganz, >= 1) durch Quadrieren."""
        erg = 1.0
        basis = r
        while n > 0:
            if n & 1:
                erg *= basis
            n >>= 1
            if n:
                basis *= basis
        return erg

    @njit(cache=True, parallel=True)
    def vor_kern(anker_p, rho_p, g_dy, g_dx, p_g, p_a, p_b, p_inv, p, frueh, aus, je_aus):
        """Vorwärts: Summe der `Kandidat^p` je Zelle; bitgleich zu `Ueberhangfilter._bruecke`.

        `anker_p` und `rho_p` sind `(1 - Anker)^p` und `(1 - rho)^p` der Schicht; außerhalb des
        Gitters gilt der Wert 1 (`(1 - 0)^p`). `p_inv` ist `1/q` je Paar, `frueh` schaltet den
        vorzeitigen Abbruch ein (nur bei geradem `p`).

        `je_aus` (G, ny, nx) bekommt zusätzlich den Term je Richtung, `(Summe_g k^p)^(1/p)`
        (`Ueberhangfilter._bruecke_je_richtung`); mit null Zeilen (`je_aus.shape[0] == 0`)
        entfällt das.
        """
        ny, nx = anker_p.shape
        n_g = je_aus.shape[0]
        for y in prange(ny):
            teil = np.zeros(max(n_g, 1))
            for x in range(nx):
                for g in range(n_g):
                    teil[g] = 0.0
                summe = 0.0
                for k in range(p_a.size):
                    dy = g_dy[p_g[k]]
                    dx = g_dx[p_g[k]]
                    a = p_a[k]
                    b = p_b[k]
                    yy = y - a * dy
                    xx = x - a * dx
                    s = 1.0
                    if 0 <= yy < ny and 0 <= xx < nx:
                        s = anker_p[yy, xx]
                    yy = y + b * dy
                    xx = x + b * dx
                    t = 1.0
                    if 0 <= yy < ny and 0 <= xx < nx:
                        t = anker_p[yy, xx]
                    s = s + t
                    if frueh and s >= 1.0:
                        continue
                    abbruch = False
                    for v in range(-(a - 1), b):
                        yy = y + v * dy
                        xx = x + v * dx
                        t = 1.0
                        if 0 <= yy < ny and 0 <= xx < nx:
                            t = rho_p[yy, xx]
                        s += t
                        if frueh and s >= 1.0:
                            abbruch = True
                            break
                    if abbruch:
                        continue
                    w = 1.0 - s ** p_inv[k]
                    if w > 0.0:
                        summe += w**p
                        if n_g:
                            teil[p_g[k]] += w**p
                    elif w != w:
                        # NaN (negative Summe bei ungeradem oder nichtganzem p) bleibt NaN wie in
                        # NumPy (`np.clip` reicht es durch); ein stilles Weglassen verdeckte es.
                        summe += w
                        if n_g:
                            teil[p_g[k]] += w
                aus[y, x] = summe ** (1.0 / p)
                for g in range(n_g):
                    je_aus[g, y, x] = teil[g] ** (1.0 / p)

    @njit(cache=True, parallel=True)
    def rueck_kern(
        ua,
        ur,
        teiler,
        g_dy,
        g_dx,
        amax_g,
        off_a,
        off_x,
        p_g,
        p_a,
        p_b,
        p_q,
        p,
        pn,
        frueh,
        kurz,
        arbeit_u,
        arbeit_r,
        traegt,
        wa,
        wx,
        w0,
    ):
        """Rückwärts: die Gewichte des Brückenterms je Verschiebung (`_brueckengewichte`).

        `traegt` (G, ny, nx): ob der Vorwärtslauf in Richtung g an der Zelle einen Kandidaten über
        null fand (Term > 0). Wo nicht, bricht jeder Kandidat ohne Beitrag ab; die Zelle wird
        übersprungen (Durchsicht 29.11.2026; bitgleich, nur schneller).

        `ua = 1 - Anker`, `ur = 1 - rho`; Gewichte je Richtung und Verschiebung in `wa` (Anker),
        `wx` (Dichte der Spanne) und `w0` (Verschiebung null, je Richtung, Form (G, ny, nx)).
        `teiler` hat die Form (G, ny, nx): Ohne `eine_richtung` steht in jeder Zeile derselbe
        Teiler des Trägers, mit ihr der Term `B_g` der Richtung.
        `pn` ist `p` als ganze Zahl oder 0, `kurz` erlaubt die Kurzform `Wurzel/(M S)` des
        Vorfaktors (nur bei geradem `p`, wie im NumPy-Weg). `arbeit_u` und `arbeit_r` sind je
        Zeile ein Arbeitsfeld für die Terme einer Spanne.

        **Vorprüfung mit Präfixsummen** (Durchsicht 29.11.2026): Die Summe `s` eines Paars ist
        `ua^p` an beiden Enden plus `ur^p` über die Spanne; die Spanne kommt aus einer Präfixsumme
        längs der Richtung in einem Schritt. Liegt diese Schätzung sicher über eins (Rand
        `VORPRUEFUNG_RAND` für die Rundung der Präfixsumme), wäre der Kandidat null -- das Paar
        fällt weg, ohne die Spanne abzulaufen. Ein Ende außerhalb des Gitters zählt als Summand 1
        und fällt ebenso weg. Alle übrigen Paare rechnen wie vorher, Summand für Summand; das
        Ergebnis bleibt bitgleich.
        """
        ny, nx = ua.shape
        n_g = g_dy.size
        urp = ur**p
        uap = ua**p
        praefix = np.empty((n_g, ny, nx))
        for g in range(n_g):
            for y in range(ny):
                for x in range(nx):
                    vy = y - g_dy[g]
                    vx = x - g_dx[g]
                    if 0 <= vy < ny and 0 <= vx < nx:
                        praefix[g, y, x] = praefix[g, vy, vx] + urp[y, x]
                    else:
                        praefix[g, y, x] = urp[y, x]
        for y in prange(ny):
            u = arbeit_u[y]
            r = arbeit_r[y]
            for x in range(nx):
                for k in range(p_a.size):
                    g = p_g[k]
                    if not traegt[g, y, x]:
                        continue
                    dy = g_dy[g]
                    dx = g_dx[g]
                    a = p_a[k]
                    b = p_b[k]
                    q = p_q[k]
                    n = a + b + 1
                    ay = y - a * dy
                    ax = x - a * dx
                    by = y + b * dy
                    bx = x + b * dx
                    if not (0 <= ay < ny and 0 <= ax < nx and 0 <= by < ny and 0 <= bx < nx):
                        continue
                    spanne = praefix[g, by - dy, bx - dx] - praefix[g, ay, ax]
                    if uap[ay, ax] + uap[by, bx] + spanne >= 1.0 + VORPRUEFUNG_RAND:
                        continue
                    yy = y - a * dy
                    xx = x - a * dx
                    t = 1.0
                    if 0 <= yy < ny and 0 <= xx < nx:
                        t = ua[yy, xx]
                    u[0] = t
                    yy = y + b * dy
                    xx = x + b * dx
                    t = 1.0
                    if 0 <= yy < ny and 0 <= xx < nx:
                        t = ua[yy, xx]
                    u[1] = t
                    s = u[0] ** p + u[1] ** p
                    if frueh and s >= 1.0:
                        continue
                    abbruch = False
                    i = 2
                    for v in range(-(a - 1), b):
                        yy = y + v * dy
                        xx = x + v * dx
                        t = 1.0
                        if 0 <= yy < ny and 0 <= xx < nx:
                            t = ur[yy, xx]
                        u[i] = t
                        i += 1
                        s += t**p
                        if frueh and s >= 1.0:
                            abbruch = True
                            break
                    if abbruch:
                        continue
                    wurzel = s ** (1.0 / q)
                    kand = 1.0 - wurzel
                    if kand <= 0.0:
                        continue
                    m = 0.0
                    for i in range(n):
                        if abs(u[i]) > m:
                            m = abs(u[i])
                    if m <= 0.0:
                        continue
                    gross_s = 0.0
                    for i in range(n):
                        ri = u[i] / m
                        if pn > 1:
                            r_p1 = _ipow(ri, pn - 1)
                            r[i] = r_p1
                            gross_s += r_p1 * ri
                        else:
                            r[i] = ri ** (p - 1.0)
                            gross_s += ri**p
                    if kurz and m**p >= 1e-290:
                        vor_k = wurzel / (m * gross_s)
                    else:
                        vor_k = m ** (p / q - 1.0) * gross_s ** (1.0 / q - 1.0)
                    gem_k = (kand / teiler[g, y, x]) ** (p - 1.0)
                    c = gem_k * (p / q) * vor_k
                    am = amax_g[g]
                    wa[off_a[g] + am - a, y, x] += c * r[0]
                    wa[off_a[g] + am + b, y, x] += c * r[1]
                    i = 2
                    for v in range(-(a - 1), b):
                        w = c * r[i]
                        i += 1
                        if v == 0:
                            w0[g, y, x] += w
                        else:
                            wx[off_x[g] + v + am - 1, y, x] += w

    @njit(cache=True, inline="always")
    def _h(v, beta, h0, nenner):
        """Heaviside-Projektion um 0,5 (`Ueberhangfilter._schaerfe`), Wert."""
        return (h0 + np.tanh(beta * (v - 0.5))) / nenner

    @njit(cache=True, parallel=True)
    def quer_vor_kern(je, frei, quer, n_quer, runden, beta, stufen):
        """Die Erosion "eine Richtung je Brueckenflaeche" vorwaerts (`Ueberhangfilter._quer`).

        `je` (G, ny, nx) ist B_g, `frei` (ny, nx) ist `H(1 - Anker) * H(gesamt)`, `quer`
        (G, 4, 2) die Versaetze der Quernachbarn je Richtung (`n_quer` davon gueltig). `stufen`
        (K + 1, G, ny, nx) bekommt E^0 = B bis zum Fixpunkt. Je Runde erst die Stoerung D aller
        Zellen, dann das Produkt -- dieselbe Rechnung wie in NumPy, nur ohne Zwischenfelder.

        Gibt den Index des Fixpunkts zurueck: die erste Stufe k, deren Nachfolger bitgleich ist
        (dann gilt `stufen[k]` fuer alle weiteren Runden), sonst K.
        """
        n_g, ny, nx = je.shape
        h0 = np.tanh(beta * 0.5)
        nenner = h0 + np.tanh(beta * 0.5)
        stoerung = np.empty((n_g, ny, nx))
        anders = np.zeros(ny, dtype=np.bool_)
        stufen[0] = je
        for k in range(runden):
            for y in prange(ny):
                for g in range(n_g):
                    for x in range(nx):
                        b = _h(stufen[k, g, y, x], beta, h0, nenner)
                        stoerung[g, y, x] = (1.0 - b) * frei[y, x]
            for y in prange(ny):
                for g in range(n_g):
                    for x in range(nx):
                        wert = je[g, y, x]
                        for j in range(n_quer[g]):
                            yy = y + quer[g, j, 0]
                            xx = x + quer[g, j, 1]
                            if 0 <= yy < ny and 0 <= xx < nx:
                                wert = wert * (1.0 - stoerung[g, yy, xx])
                        stufen[k + 1, g, y, x] = wert
            for y in prange(ny):
                anders[y] = False
                for g in range(n_g):
                    for x in range(nx):
                        if stufen[k + 1, g, y, x] != stufen[k, g, y, x]:
                            anders[y] = True
            if not anders.any():
                return k
        return runden

    @njit(cache=True, parallel=True)
    def quer_rueck_kern(
        je, frei, quer, n_quer, runden, beta, stufen, fix, nach_e, nach_je, nach_frei
    ):
        """Rueckwaerts durch `quer_vor_kern`, fuer A Adjungierte zugleich.

        Runde k rechnet mit `stufen[min(k, fix)]` (Fixpunkt aus `quer_vor_kern`).

        `nach_e` (A, G, ny, nx) ist beim Aufruf die Adjungierte nach E^K und wird ueberschrieben.
        `nach_je` (A, G, ny, nx) und `nach_frei` (A, ny, nx) werden aufaddiert. Gerechnet wird
        gesammelt statt gestreut (je Zelle q die Beitraege aller p = q - o), damit die Zeilen
        ohne Wettlauf nebeneinander laufen.
        """
        n_a = nach_e.shape[0]
        n_g, ny, nx = je.shape
        h0 = np.tanh(beta * 0.5)
        nenner = h0 + np.tanh(beta * 0.5)
        stoerung = np.empty((n_g, ny, nx))
        einsb = np.empty((n_g, ny, nx))
        b_ab = np.empty((n_g, ny, nx))
        nach_d = np.empty((n_a, n_g, ny, nx))
        for k in range(runden - 1, -1, -1):
            s = min(k, fix)
            for y in prange(ny):
                for g in range(n_g):
                    for x in range(nx):
                        t = np.tanh(beta * (stufen[s, g, y, x] - 0.5))
                        b = (h0 + t) / nenner
                        b_ab[g, y, x] = beta * (1.0 - t * t) / nenner
                        einsb[g, y, x] = 1.0 - b
                        stoerung[g, y, x] = (1.0 - b) * frei[y, x]
            for y in prange(ny):
                for g in range(n_g):
                    for x in range(nx):
                        # direkter Weg: E^(k+1) = B * Produkt c
                        alle = 1.0
                        for j in range(n_quer[g]):
                            yy = y + quer[g, j, 0]
                            xx = x + quer[g, j, 1]
                            if 0 <= yy < ny and 0 <= xx < nx:
                                alle = alle * (1.0 - stoerung[g, yy, xx])
                        for a in range(n_a):
                            nach_je[a, g, y, x] += nach_e[a, g, y, x] * alle
                        # gesammelt: q = (y, x) ist Quernachbar o_j von p = q - o_j
                        for a in range(n_a):
                            nach_d[a, g, y, x] = 0.0
                        for j in range(n_quer[g]):
                            py = y - quer[g, j, 0]
                            px = x - quer[g, j, 1]
                            if not (0 <= py < ny and 0 <= px < nx):
                                continue
                            andere = je[g, py, px]
                            for i in range(n_quer[g]):
                                if i == j:
                                    continue
                                yy = py + quer[g, i, 0]
                                xx = px + quer[g, i, 1]
                                if 0 <= yy < ny and 0 <= xx < nx:
                                    andere = andere * (1.0 - stoerung[g, yy, xx])
                            for a in range(n_a):
                                nach_d[a, g, y, x] -= nach_e[a, g, py, px] * andere
            for y in prange(ny):
                for x in range(nx):
                    for a in range(n_a):
                        summe = 0.0
                        for g in range(n_g):
                            summe += nach_d[a, g, y, x] * einsb[g, y, x]
                            nach_e[a, g, y, x] = -nach_d[a, g, y, x] * frei[y, x] * b_ab[g, y, x]
                        nach_frei[a, y, x] += summe
        for a in range(n_a):
            for g in range(n_g):
                for y in range(ny):
                    for x in range(nx):
                        nach_je[a, g, y, x] += nach_e[a, g, y, x]
