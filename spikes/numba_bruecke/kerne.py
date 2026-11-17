"""Numba-Kerne fuer den Brueckenterm (Spike, nur Arbeitsordner)."""

# ruff: noqa -- Spike mit dichter Rechenschreibweise (Semikolons, lange Zeilen), kein Produktcode

from numba import njit, prange


@njit(cache=True, inline="always")
def ipow(r, n):
    """r hoch n (n ganz >= 1) durch Quadrieren."""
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
def vor_kern(anker_p, rho_p, g_dy, g_dx, p_g, p_a, p_b, p_inv, p, frueh, out):
    """Vorwaerts: Summe der Kandidaten^p; bitgleich zu NumPy (gleiche pow, gleiche Reihenfolge)."""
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
                aus = False
                for v in range(-(a - 1), b):
                    yy = y + v * dy
                    xx = x + v * dx
                    t = 1.0
                    if 0 <= yy < ny and 0 <= xx < nx:
                        t = rho_p[yy, xx]
                    s += t
                    if frueh and s >= 1.0:
                        aus = True
                        break
                if aus:
                    continue
                w = 1.0 - s ** p_inv[k]
                if w > 0.0:
                    summe += w**p
            out[y, x] = summe ** (1.0 / p)


@njit(cache=True, parallel=True)
def rueck_kern(
    UA,
    UR,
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
    scr_u,
    scr_r,
    WA,
    WX,
    W0,
):
    """Gewichte des Brueckenterms rueckwaerts (siehe `_brueckengewichte`), eine Zelle in einem Zug."""
    ny, nx = UA.shape
    for y in prange(ny):
        u = scr_u[y]
        r = scr_r[y]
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
                    t = UA[yy, xx]
                u[0] = t
                yy = y + b * dy
                xx = x + b * dx
                t = 1.0
                if 0 <= yy < ny and 0 <= xx < nx:
                    t = UA[yy, xx]
                u[1] = t
                s = u[0] ** p + u[1] ** p
                if frueh and s >= 1.0:
                    continue
                aus = False
                i = 2
                for v in range(-(a - 1), b):
                    yy = y + v * dy
                    xx = x + v * dx
                    t = 1.0
                    if 0 <= yy < ny and 0 <= xx < nx:
                        t = UR[yy, xx]
                    u[i] = t
                    i += 1
                    s += t**p
                    if frueh and s >= 1.0:
                        aus = True
                        break
                if aus:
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
                big_s = 0.0
                for i in range(n):
                    ri = u[i] / m
                    if pn > 1:
                        r39 = ipow(ri, pn - 1)
                        r[i] = r39
                        big_s += r39 * ri
                    else:
                        r[i] = ri ** (p - 1.0)
                        big_s += ri**p
                if m**p >= 1e-290:
                    vor_k = wurzel / (m * big_s)
                else:
                    vor_k = m ** (p / q - 1.0) * big_s ** (1.0 / q - 1.0)
                gk = (kand / teiler[y, x]) ** (p - 1.0)
                c = gk * (p / q) * vor_k
                am = amax_g[g]
                WA[off_a[g] + am - a, y, x] += c * r[0]
                WA[off_a[g] + am + b, y, x] += c * r[1]
                i = 2
                for v in range(-(a - 1), b):
                    w = c * r[i]
                    i += 1
                    if v == 0:
                        W0[y, x] += w
                    else:
                        WX[off_x[g] + v + am - 1, y, x] += w
