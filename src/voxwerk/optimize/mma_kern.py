# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Numba-Löser für das MMA-Teilproblem (17.11.2026, Testliste T4).

MMA löst in jeder Iteration ein Teilproblem mit einem primal-dualen Newton-Verfahren (`subsolv` in
`pymoto/common/mma.py`, MIT-Lizenz, Svanberg/Aage). Dort legt jeder Newton-Schritt Dutzende Felder
der Länge n an; bei 268.550 Variablen kostete MMA 2,4 s je Iteration, ein Fünftel der Zeit (1 mm,
gemessen 17.11.2026). Dieser Kern rechnet jede Variable in einem Zug.

**Derselbe Algorithmus** wie in pyMOTO, Schritt für Schritt (Residuen, Newton-Schritt, Schrittweite,
Rückverfolgung mit Halbierung), nur die Summen über die Variablen laufen in **96 festen
Teilstücken**, die der Reihe nach addiert werden. Das Ergebnis hängt damit **nicht von der Zahl der
Threads** ab. Gegenüber pyMOTO ist er nicht bitgleich (Summationsreihenfolge, `np.dot` gegen
Schleifen), aber auf Rundungsniveau.
"""

from __future__ import annotations

import numpy as np

from voxwerk.manufacturing.bruecke_kerne import NUMBA_DA

NTEIL = 96
"""Feste Zahl der Teilstücke für die Summen über die Variablen (unabhängig von der Threadzahl).

Bis zum 29.11.2026 waren es 16: Auf 12 Threads rechneten dann 4 eine zweite Runde, während 8
warteten. 96 ist durch 8, 12, 16, 24, 32 und 48 teilbar. Fontblock (803.177 Variablen): MMA-Schritt
2,59 -> 1,98 s; Ergebnis nur auf Rundungsniveau anders (andere Summationsreihenfolge)."""

MAXITTT = 400
"""Höchstzahl der Newton- und Rückverfolgungsschritte, wie in pyMOTO."""

if NUMBA_DA:
    from numba import njit, prange

    @njit(cache=True, parallel=True)
    def _residuum(
        x, y, z, lam, xsi, eta, mu, zet, s, epsi, low, upp, alfa, beta, P0, Q0, P1, Q1,
        a0, a, b, c, d, t_g, t_q, t_max,
    ):  # fmt: skip
        """Quadratsumme und Maximum der Quadrate aller Residuen (Teilstücke)."""
        n = x.size
        m = lam.size
        for t in prange(NTEIL):
            lo = t * n // NTEIL
            hi = (t + 1) * n // NTEIL
            for k in range(m):
                t_g[t, k] = 0.0
            quad = 0.0
            mx = 0.0
            for i in range(lo, hi):
                ux1 = upp[i] - x[i]
                xl1 = x[i] - low[i]
                sp = 0.0
                sq = 0.0
                for k in range(m):
                    sp += lam[k] * P1[k, i]
                    sq += lam[k] * Q1[k, i]
                plam = P0[i] + sp
                qlam = Q0[i] + sq
                rex = plam / (ux1 * ux1) - qlam / (xl1 * xl1) - xsi[i] + eta[i]
                rexsi = xsi[i] * (x[i] - alfa[i]) - epsi
                reeta = eta[i] * (beta[i] - x[i]) - epsi
                r1 = rex * rex
                r2 = rexsi * rexsi
                r3 = reeta * reeta
                quad += r1 + r2 + r3
                mx = max(mx, max(r1, max(r2, r3)))
                for k in range(m):
                    t_g[t, k] += P1[k, i] / ux1 + Q1[k, i] / xl1
            t_q[t] = quad
            t_max[t] = mx
        summe = 0.0
        groesst = 0.0
        for t in range(NTEIL):
            summe += t_q[t]
            groesst = max(groesst, t_max[t])
        sa = 0.0
        for k in range(m):
            sa += a[k] * lam[k]
        rez = a0 - zet - sa
        summe += rez * rez
        groesst = max(groesst, rez * rez)
        for k in range(m):
            gvec = 0.0
            for t in range(NTEIL):
                gvec += t_g[t, k]
            rey = c[k] + d[k] * y[k] - mu[k] - lam[k]
            relam = gvec - a[k] * z - y[k] + s[k] - b[k]
            remu = mu[k] * y[k] - epsi
            res = lam[k] * s[k] - epsi
            for r in (rey, relam, remu, res):
                summe += r * r
                groesst = max(groesst, r * r)
        rezet = zet * z - epsi
        summe += rezet * rezet
        groesst = max(groesst, rezet * rezet)
        return summe, groesst

    @njit(cache=True, parallel=True)
    def _newton_links(
        x, xsi, eta, lam, low, upp, alfa, beta, P0, Q0, P1, Q1, epsi, gg, delx, diagx,
        t_g, t_aa, t_bb,
    ):  # fmt: skip
        """Linke und rechte Seiten des Newton-Schritts; Summen je Teilstück."""
        n = x.size
        m = lam.size
        for t in prange(NTEIL):
            lo = t * n // NTEIL
            hi = (t + 1) * n // NTEIL
            for k in range(m):
                t_g[t, k] = 0.0
                t_bb[t, k] = 0.0
                for q in range(m):
                    t_aa[t, k, q] = 0.0
            for i in range(lo, hi):
                ux1 = upp[i] - x[i]
                xl1 = x[i] - low[i]
                ux2 = ux1 * ux1
                xl2 = xl1 * xl1
                uxinv1 = 1.0 / ux1
                xlinv1 = 1.0 / xl1
                uxinv2 = 1.0 / ux2
                xlinv2 = 1.0 / xl2
                sp = 0.0
                sq = 0.0
                for k in range(m):
                    sp += lam[k] * P1[k, i]
                    sq += lam[k] * Q1[k, i]
                plam = P0[i] + sp
                qlam = Q0[i] + sq
                xa = x[i] - alfa[i]
                bx = beta[i] - x[i]
                delx[i] = plam / ux2 - qlam / xl2 - epsi / xa + epsi / bx
                dg = 2.0 * (plam / (ux1 * ux2) + qlam / (xl1 * xl2)) + xsi[i] / xa + eta[i] / bx
                diagx[i] = dg
                for k in range(m):
                    t_g[t, k] += P1[k, i] * uxinv1 + Q1[k, i] * xlinv1
                    gg[k, i] = P1[k, i] * uxinv2 - Q1[k, i] * xlinv2
                for k in range(m):
                    gk = gg[k, i]
                    t_bb[t, k] += gk * (delx[i] / dg)
                    for q in range(m):
                        t_aa[t, k, q] += (gk / dg) * gg[q, i]

    @njit(cache=True, parallel=True)
    def _newton_rechts(x, xsi, eta, dlam, alfa, beta, epsi, gg, delx, diagx, dx, dxsi, deta, t_min):
        """Schritte in x, xsi, eta und deren Schrittweitengrenzen je Teilstück."""
        n = x.size
        m = dlam.size
        for t in prange(NTEIL):
            lo = t * n // NTEIL
            hi = (t + 1) * n // NTEIL
            m_xsi = np.inf
            m_eta = np.inf
            m_alfa = np.inf
            m_beta = -np.inf
            for i in range(lo, hi):
                gd = 0.0
                for k in range(m):
                    gd += dlam[k] * gg[k, i]
                dxi = -delx[i] / diagx[i] - gd / diagx[i]
                dx[i] = dxi
                xa = x[i] - alfa[i]
                bx = beta[i] - x[i]
                dxsi[i] = -xsi[i] + epsi / xa - (xsi[i] * dxi) / xa
                deta[i] = -eta[i] + epsi / bx + (eta[i] * dxi) / bx
                m_xsi = min(m_xsi, dxsi[i] / xsi[i])
                m_eta = min(m_eta, deta[i] / eta[i])
                m_alfa = min(m_alfa, dxi / xa)
                m_beta = max(m_beta, dxi / bx)
            t_min[t, 0] = m_xsi
            t_min[t, 1] = m_eta
            t_min[t, 2] = m_alfa
            t_min[t, 3] = m_beta

    @njit(cache=True, parallel=True)
    def _setze(x, xsi, eta, x_alt, xsi_alt, eta_alt, dx, dxsi, deta, steg):
        for i in prange(x.size):
            x[i] = x_alt[i] + steg * dx[i]
            xsi[i] = xsi_alt[i] + steg * dxsi[i]
            eta[i] = eta_alt[i] + steg * deta[i]

    @njit(cache=True)
    def _teilproblem(epsimin, low, upp, alfa, beta, P0, Q0, P1, Q1, a0, a, b, c, d, x):
        n = x.size
        m = a.size
        epsi = 1.0
        y = np.ones(m)
        z = 1.0
        lam = np.ones(m)
        xsi = np.empty(n)
        eta = np.empty(n)
        for i in range(n):
            xsi[i] = max(1.0 / (x[i] - alfa[i]), 1.0)
            eta[i] = max(1.0 / (beta[i] - x[i]), 1.0)
        mu = np.empty(m)
        for k in range(m):
            mu[k] = max(1.0, 0.5 * c[k])
        zet = 1.0
        s = np.ones(m)

        gg = np.empty((m, n))
        delx = np.empty(n)
        diagx = np.empty(n)
        dx = np.empty(n)
        dxsi = np.empty(n)
        deta = np.empty(n)
        x_alt = np.empty(n)
        xsi_alt = np.empty(n)
        eta_alt = np.empty(n)
        t_g = np.empty((NTEIL, m))
        t_aa = np.empty((NTEIL, m, m))
        t_bb = np.empty((NTEIL, m))
        t_q = np.empty(NTEIL)
        t_max = np.empty(NTEIL)
        t_min = np.empty((NTEIL, 4))
        aa = np.empty((m + 1, m + 1))
        bb = np.empty(m + 1)

        while epsi > epsimin:
            residunorm, residumax = _residuum(
                x, y, z, lam, xsi, eta, mu, zet, s, epsi, low, upp, alfa, beta, P0, Q0, P1, Q1,
                a0, a, b, c, d, t_g, t_q, t_max,
            )  # fmt: skip
            ittt = 0
            while residumax > (0.9 * epsi) ** 2 and ittt < MAXITTT:
                ittt += 1
                _newton_links(
                    x, xsi, eta, lam, low, upp, alfa, beta, P0, Q0, P1, Q1, epsi, gg, delx, diagx,
                    t_g, t_aa, t_bb,
                )  # fmt: skip
                gvec = np.zeros(m)
                for k in range(m):
                    for t in range(NTEIL):
                        gvec[k] += t_g[t, k]
                dely = np.empty(m)
                diagy = np.empty(m)
                dellam = np.empty(m)
                for k in range(m):
                    dely[k] = c[k] + d[k] * y[k] - lam[k] - epsi / y[k]
                    dellam[k] = gvec[k] - a[k] * z - y[k] - b[k] + epsi / lam[k]
                    diagy[k] = d[k] + mu[k] / y[k]
                sa = 0.0
                for k in range(m):
                    sa += a[k] * lam[k]
                delz = a0 - sa - epsi / z
                for k in range(m):
                    bsum = 0.0
                    for t in range(NTEIL):
                        bsum += t_bb[t, k]
                    bb[k] = dellam[k] + dely[k] / diagy[k] - bsum
                    for q in range(m):
                        asum = 0.0
                        for t in range(NTEIL):
                            asum += t_aa[t, k, q]
                        aa[k, q] = asum
                    aa[k, k] += s[k] / lam[k] + 1.0 / diagy[k]
                    aa[m, k] = a[k]
                    aa[k, m] = a[k]
                aa[m, m] = -zet / z
                bb[m] = delz
                solut = np.linalg.solve(aa, bb)
                dlam = solut[:m].copy()
                dz = solut[m]

                _newton_rechts(
                    x, xsi, eta, dlam, alfa, beta, epsi, gg, delx, diagx, dx, dxsi, deta, t_min
                )
                dy = np.empty(m)
                dmu = np.empty(m)
                ds = np.empty(m)
                for k in range(m):
                    dy[k] = -dely[k] / diagy[k] + dlam[k] / diagy[k]
                    dmu[k] = -mu[k] + epsi / y[k] - (mu[k] * dy[k]) / y[k]
                    ds[k] = -s[k] + epsi / lam[k] - (s[k] * dlam[k]) / lam[k]
                dzet = -zet + epsi / z - zet * dz / z

                stmy = np.inf
                stmlam = np.inf
                stmmu = np.inf
                stms = np.inf
                for k in range(m):
                    stmy = min(stmy, dy[k] / y[k])
                    stmlam = min(stmlam, dlam[k] / lam[k])
                    stmmu = min(stmmu, dmu[k] / mu[k])
                    stms = min(stms, ds[k] / s[k])
                stmxsi = np.inf
                stmeta = np.inf
                stmalfa = np.inf
                stmbeta = -np.inf
                for t in range(NTEIL):
                    stmxsi = min(stmxsi, t_min[t, 0])
                    stmeta = min(stmeta, t_min[t, 1])
                    stmalfa = min(stmalfa, t_min[t, 2])
                    stmbeta = max(stmbeta, t_min[t, 3])
                stmxx = max(
                    max(-1.01 * stmy, -1.01 * dz / z),
                    max(
                        max(-1.01 * stmlam, -1.01 * stmxsi),
                        max(
                            max(-1.01 * stmeta, -1.01 * stmmu),
                            max(-1.01 * dzet / zet, -1.01 * stms),
                        ),
                    ),
                )
                steg = 1.0 / max(max(-1.01 * stmalfa, 1.01 * stmbeta), max(stmxx, 1.0))

                x_alt[:] = x
                xsi_alt[:] = xsi
                eta_alt[:] = eta
                y_alt = y.copy()
                z_alt = z
                lam_alt = lam.copy()
                mu_alt = mu.copy()
                zet_alt = zet
                s_alt = s.copy()

                resinorm_ii = residunorm
                resimax_ii = residumax
                for _itto in range(MAXITTT):
                    _setze(x, xsi, eta, x_alt, xsi_alt, eta_alt, dx, dxsi, deta, steg)
                    for k in range(m):
                        y[k] = y_alt[k] + steg * dy[k]
                        lam[k] = lam_alt[k] + steg * dlam[k]
                        mu[k] = mu_alt[k] + steg * dmu[k]
                        s[k] = s_alt[k] + steg * ds[k]
                    z = z_alt + steg * dz
                    zet = zet_alt + steg * dzet
                    resinorm_ii, resimax_ii = _residuum(
                        x, y, z, lam, xsi, eta, mu, zet, s, epsi, low, upp, alfa, beta, P0, Q0, P1,
                        Q1, a0, a, b, c, d, t_g, t_q, t_max,
                    )  # fmt: skip
                    if resinorm_ii < residunorm:
                        break
                    steg /= 2.0
                residunorm = resinorm_ii
                residumax = resimax_ii
            epsi /= 10.0
        return x, y, z, lam, xsi, eta, mu, zet, s


def subsolv_numba(epsimin, low, upp, alfa, beta, P, Q, a0, a, b, c, d, x0=None):
    """Wie `pymoto.routines.MMA.subsolv`, mit dem Numba-Kern; gleiche Argumente und Rückgabe.

    Raises:
        ValueError: bei Feldern, deren Formen nicht zusammenpassen.
        RuntimeError: wenn Numba nicht installiert ist.
    """
    if not NUMBA_DA:  # pragma: no cover - hängt von der Umgebung ab
        raise RuntimeError("Der Numba-Löser für MMA braucht Numba (Extra 'schnell').")
    alfa = np.ascontiguousarray(alfa, dtype=np.float64)
    beta = np.ascontiguousarray(beta, dtype=np.float64)
    low = np.ascontiguousarray(low, dtype=np.float64)
    upp = np.ascontiguousarray(upp, dtype=np.float64)
    a = np.ascontiguousarray(a, dtype=np.float64)
    n, m = alfa.size, a.size
    P = np.asarray(P, dtype=np.float64)
    Q = np.asarray(Q, dtype=np.float64)
    formen_ok = (
        P.shape == (m + 1, n)
        and Q.shape == (m + 1, n)
        and beta.shape == (n,)
        and low.shape == (n,)
        and upp.shape == (n,)
    )
    if not formen_ok:
        raise ValueError(
            f"Die Form von P {P.shape}, Q {Q.shape} und der Schranken passt nicht zu n = {n} "
            f"Variablen und m = {m} Bedingungen."
        )
    b = np.ascontiguousarray(b, dtype=np.float64)
    c = np.ascontiguousarray(c, dtype=np.float64)
    d = np.ascontiguousarray(d, dtype=np.float64)
    if b.shape != (m,) or c.shape != (m,) or d.shape != (m,):
        raise ValueError(f"Die Form von b {b.shape}, c {c.shape} und d {d.shape} muss ({m},) sein.")
    if x0 is None:
        x = 0.5 * (alfa + beta)
    else:
        x = np.clip(np.asarray(x0, dtype=np.float64), alfa + 1e-10, beta - 1e-10)
    return _teilproblem(
        float(epsimin),
        low,
        upp,
        alfa,
        beta,
        np.ascontiguousarray(P[0]),
        np.ascontiguousarray(Q[0]),
        np.ascontiguousarray(P[1:]),
        np.ascontiguousarray(Q[1:]),
        float(a0),
        a,
        b,
        c,
        d,
        np.ascontiguousarray(x),
    )
