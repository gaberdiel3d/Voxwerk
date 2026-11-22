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
    def vor_kern(anker_p, rho_p, g_dy, g_dx, p_g, p_a, p_b, p_inv, p, frueh, aus):
        """Vorwärts: Summe der `Kandidat^p` je Zelle; bitgleich zu `Ueberhangfilter._bruecke`.

        `anker_p` und `rho_p` sind `(1 - Anker)^p` und `(1 - rho)^p` der Schicht; außerhalb des
        Gitters gilt der Wert 1 (`(1 - 0)^p`). `p_inv` ist `1/q` je Paar, `frueh` schaltet den
        vorzeitigen Abbruch ein (nur bei geradem `p`).
        """
        ny, nx = anker_p.shape
        for y in prange(ny):
            for x in range(nx):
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
                    elif w != w:
                        # NaN (negative Summe bei ungeradem oder nichtganzem p) bleibt NaN wie in
                        # NumPy (`np.clip` reicht es durch); ein stilles Weglassen verdeckte es.
                        summe += w
                aus[y, x] = summe ** (1.0 / p)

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
        wa,
        wx,
        w0,
    ):
        """Rückwärts: die Gewichte des Brückenterms je Verschiebung (`_brueckengewichte`).

        `ua = 1 - Anker`, `ur = 1 - rho`; Gewichte je Richtung und Verschiebung in `wa` (Anker),
        `wx` (Dichte der Spanne) und `w0` (Verschiebung null, über alle Richtungen summiert).
        `pn` ist `p` als ganze Zahl oder 0, `kurz` erlaubt die Kurzform `Wurzel/(M S)` des
        Vorfaktors (nur bei geradem `p`, wie im NumPy-Weg). `arbeit_u` und `arbeit_r` sind je
        Zeile ein Arbeitsfeld für die Terme einer Spanne.
        """
        ny, nx = ua.shape
        for y in prange(ny):
            u = arbeit_u[y]
            r = arbeit_r[y]
            for x in range(nx):
                for k in range(p_a.size):
                    g = p_g[k]
                    dy = g_dy[g]
                    dx = g_dx[g]
                    a = p_a[k]
                    b = p_b[k]
                    q = p_q[k]
                    n = a + b + 1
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
                    gem_k = (kand / teiler[y, x]) ** (p - 1.0)
                    c = gem_k * (p / q) * vor_k
                    am = amax_g[g]
                    wa[off_a[g] + am - a, y, x] += c * r[0]
                    wa[off_a[g] + am + b, y, x] += c * r[1]
                    i = 2
                    for v in range(-(a - 1), b):
                        w = c * r[i]
                        i += 1
                        if v == 0:
                            w0[y, x] += w
                        else:
                            wx[off_x[g] + v + am - 1, y, x] += w
