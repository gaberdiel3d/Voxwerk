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

from voxwerk.core.rechenkern import NUMBA_DA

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


# ---------------------------------------------------------------------------
# Das Teilproblem ueber das duale Problem (10.12.2026)
# ---------------------------------------------------------------------------
#
# **Gemessen am Fontblock** (0,65 mm, 803.177 Variablen, m = 2): Das Innere-Punkte-Verfahren oben
# brauchte je Teilproblem 0,7 bis 24 s. Nach jeder Verkleinerung von epsi muss es alle 2n
# Komplementaritaetsbedingungen nachziehen; die Schrittweite bricht dabei auf rund 1 % ein (bis 221
# Newton-Schritte und 3.111 Rueckverfolgungen in einem Teilproblem). Frueher aufhoeren geht nicht:
# Die letzten beiden Stufen aendern die Dichten um bis zu 0,1.
#
# **Das duale Problem** (Svanberg 1987, Abschnitt 5). Mit a = 0 entfaellt z (z = 0), und fuer
# lambda >= 0 folgt alles andere in geschlossener Form:
#
#     p_j = p0_j + lambda^T p_.j,   q_j = q0_j + lambda^T q_.j
#     x_j = (sqrt(p_j) l_j + sqrt(q_j) u_j) / (sqrt(p_j) + sqrt(q_j)), auf [alfa_j, beta_j] begrenzt
#     y_i = max(0, (lambda_i - c_i) / d_i)
#     W(lambda) = sum_j (p_j / (u_j - x_j) + q_j / (x_j - l_j))
#                 + sum_i (c_i y_i + d_i y_i^2 / 2 - lambda_i y_i) - lambda^T b
#
# W ist konkav und einmal stetig differenzierbar; grad_i W = g_i(x) - y_i - b_i (die Verletzung der
# Bedingung i). Die zweite Ableitung kommt aus den Variablen im Inneren von [alfa, beta]:
#
#     H = - sum_j v_j v_j^T / psi_j'' - diag(1/d_i fuer y_i > 0),
#     v_ij = p_ij / (u_j - x_j)^2 - q_ij / (x_j - l_j)^2,  psi_j'' = 2 p_j/(u-x)^3 + 2 q_j/(x-l)^3.
#
# Gesucht ist das Maximum von W ueber lambda >= 0: projiziertes Newton-Verfahren in m Unbekannten
# mit Armijo-Rueckverfolgung. Die Loesung ist der KKT-Punkt des Teilproblems, dem sich das
# Innere-Punkte-Verfahren mit epsi -> 0 naehert; es ist **nicht bitgleich** zu diesem (das endet bei
# epsi um 1e-7). Summen ueber die Variablen in NTEIL festen Teilstuecken wie oben: unabhaengig von
# der Threadzahl.
#
# Wo das duale Verfahren nicht gilt (a != 0, d <= 0, P oder Q nicht positiv) oder nicht
# konvergiert, rechnet das Innere-Punkte-Verfahren (`subsolv_numba`).

DUAL_TOLERANZ = 1e-10
"""Abbruch: Verletzung jeder Bedingung (projizierter Gradient) <= DUAL_TOLERANZ * (1 + |b_i|).

Programmkonstante. Das Innere-Punkte-Verfahren endet bei einem groessten Residuum um 1e-7
(epsimin = 1e-10 sqrt(n + m)); 1e-10 relativ liegt darunter und ist bei 1e6 Summanden in float64
noch erreichbar."""

DUAL_MAXIT = 100
"""Hoechstzahl der Newton-Schritte im dualen Verfahren; danach das Innere-Punkte-Verfahren."""

if NUMBA_DA:

    @njit(cache=True, parallel=True)
    def _dual_teilsummen(lam, low, upp, alfa, beta, P0, Q0, P1, Q1, x, t_phi, t_g, t_h):
        """x(lambda) und je Teilstueck: Summe psi_j, g_i und die Hessesche aus dem Inneren."""
        n = x.size
        m = lam.size
        for t in prange(NTEIL):
            lo = t * n // NTEIL
            hi = (t + 1) * n // NTEIL
            v = np.empty(m)
            for k in range(m):
                t_g[t, k] = 0.0
                for r in range(m):
                    t_h[t, k, r] = 0.0
            phi = 0.0
            for j in range(lo, hi):
                p = P0[j]
                q = Q0[j]
                for k in range(m):
                    p += lam[k] * P1[k, j]
                    q += lam[k] * Q1[k, j]
                wp = np.sqrt(p)
                wq = np.sqrt(q)
                xj = (wp * low[j] + wq * upp[j]) / (wp + wq)
                innen = True
                if xj <= alfa[j]:
                    xj = alfa[j]
                    innen = False
                elif xj >= beta[j]:
                    xj = beta[j]
                    innen = False
                x[j] = xj
                iu = 1.0 / (upp[j] - xj)
                il = 1.0 / (xj - low[j])
                phi += p * iu + q * il
                for k in range(m):
                    t_g[t, k] += P1[k, j] * iu + Q1[k, j] * il
                if innen:
                    zweite = 2.0 * p * iu * iu * iu + 2.0 * q * il * il * il
                    for k in range(m):
                        v[k] = P1[k, j] * iu * iu - Q1[k, j] * il * il
                    for k in range(m):
                        for r in range(m):
                            t_h[t, k, r] -= v[k] * v[r] / zweite
            t_phi[t] = phi

    @njit(cache=True)
    def _dual_auswerten(lam, low, upp, alfa, beta, P0, Q0, P1, Q1, b, c, d, x, t_phi, t_g, t_h):
        """W(lambda), Gradient und Hessesche (Summen der Teilstuecke der Reihe nach)."""
        m = lam.size
        _dual_teilsummen(lam, low, upp, alfa, beta, P0, Q0, P1, Q1, x, t_phi, t_g, t_h)
        w = 0.0
        for t in range(NTEIL):
            w += t_phi[t]
        grad = np.zeros(m)
        hess = np.zeros((m, m))
        for t in range(NTEIL):
            for k in range(m):
                grad[k] += t_g[t, k]
                for r in range(m):
                    hess[k, r] += t_h[t, k, r]
        for k in range(m):
            y = max(0.0, (lam[k] - c[k]) / d[k])
            w += c[k] * y + 0.5 * d[k] * y * y - lam[k] * y - lam[k] * b[k]
            grad[k] -= y + b[k]
            if y > 0.0:
                hess[k, k] -= 1.0 / d[k]
        return w, grad, hess

    @njit(cache=True)
    def _verletzung(lam, grad):
        """Groesster Betrag des projizierten Gradienten (0 im Optimum)."""
        groesst = 0.0
        for k in range(lam.size):
            if lam[k] > 0.0 or grad[k] > 0.0:
                groesst = max(groesst, abs(grad[k]))
        return groesst

    @njit(cache=True)
    def _dual_newton(low, upp, alfa, beta, P0, Q0, P1, Q1, b, c, d, toleranz, maxit):
        """Projiziertes Newton-Verfahren fuer max W(lambda), lambda >= 0.

        Rueckgabe (x, lambda, konvergiert).
        """
        n = alfa.size
        m = b.size
        x = np.empty(n)
        x_neu = np.empty(n)
        t_phi = np.empty(NTEIL)
        t_g = np.empty((NTEIL, m))
        t_h = np.empty((NTEIL, m, m))
        lam = np.zeros(m)
        schranke = np.empty(m)
        for k in range(m):
            schranke[k] = toleranz * (1.0 + abs(b[k]))
        w, grad, hess = _dual_auswerten(
            lam, low, upp, alfa, beta, P0, Q0, P1, Q1, b, c, d, x, t_phi, t_g, t_h
        )
        for _ in range(maxit):
            # Optimal: grad_k = 0 fuer lambda_k > 0, grad_k <= 0 fuer lambda_k = 0.
            fertig = True
            frei = np.zeros(m, dtype=np.bool_)
            for k in range(m):
                if lam[k] > 0.0 or grad[k] > 0.0:
                    frei[k] = True
                    if abs(grad[k]) > schranke[k]:
                        fertig = False
            if fertig:
                return x, lam, True
            idx = np.flatnonzero(frei)
            f = idx.size
            hf = np.empty((f, f))
            gf = np.empty(f)
            spur = 0.0
            for a_ in range(f):
                gf[a_] = grad[idx[a_]]
                spur += abs(hess[idx[a_], idx[a_]])
                for b_ in range(f):
                    hf[a_, b_] = hess[idx[a_], idx[b_]]
            # Leicht regularisiert: H ist nur negativ semidefinit (alle Variablen begrenzt, keine
            # y aktiv); das Minus macht die Richtung zu einem Anstieg auch dann.
            delta = 1e-12 * spur / max(f, 1) + 1e-300
            for a_ in range(f):
                hf[a_, a_] -= delta
            richtung_f = np.linalg.solve(hf, -gf)
            richtung = np.zeros(m)
            for a_ in range(f):
                richtung[idx[a_]] = richtung_f[a_]
            anstieg = 0.0
            groesse = 0.0
            for k in range(m):
                anstieg += grad[k] * richtung[k]
                groesse = max(groesse, abs(richtung[k]))
            lam_skala = 1.0
            for k in range(m):
                lam_skala = max(lam_skala, lam[k])
            # Ist H (fast) null -- alle Variablen an ihren Schranken, W dort linear --, taugt die
            # Newton-Richtung nicht: dann dem Gradienten nach, mit wachsender Schrittweite.
            ausdehnen = False
            if not (anstieg > 0.0 and groesse < 1e8 * lam_skala):
                for k in range(m):
                    richtung[k] = grad[k] if frei[k] else 0.0
                ausdehnen = True
            alt_verletzung = _verletzung(lam, grad)
            schritt = 1.0
            if ausdehnen:
                w_vorher = w
                for _a in range(200):
                    lam_neu = np.empty(m)
                    for k in range(m):
                        lam_neu[k] = max(0.0, lam[k] + 2.0 * schritt * richtung[k])
                    w_probe, _g, _h = _dual_auswerten(
                        lam_neu, low, upp, alfa, beta, P0, Q0, P1, Q1, b, c, d, x_neu, t_phi,
                        t_g, t_h,
                    )  # fmt: skip
                    if w_probe <= w_vorher:
                        break
                    w_vorher = w_probe
                    schritt *= 2.0
            angenommen = False
            for _r in range(60):
                lam_neu = np.empty(m)
                zuwachs = 0.0
                for k in range(m):
                    lam_neu[k] = max(0.0, lam[k] + schritt * richtung[k])
                    zuwachs += grad[k] * (lam_neu[k] - lam[k])
                w_neu, grad_neu, hess_neu = _dual_auswerten(
                    lam_neu, low, upp, alfa, beta, P0, Q0, P1, Q1, b, c, d, x_neu, t_phi, t_g, t_h
                )
                # Armijo auf W; nahe am Optimum aendert sich W nur noch unter der Rundung, dann
                # zaehlt, ob die Verletzung der Bedingungen sinkt.
                if w_neu >= w + 1e-4 * zuwachs or (
                    _verletzung(lam_neu, grad_neu) < 0.5 * alt_verletzung
                ):
                    lam = lam_neu
                    w, grad, hess = w_neu, grad_neu, hess_neu
                    x, x_neu = x_neu, x
                    angenommen = True
                    break
                schritt *= 0.5
            if not angenommen:
                return x, lam, False
        return x, lam, False


def subsolv_dual(epsimin, low, upp, alfa, beta, P, Q, a0, a, b, c, d, x0=None):
    """Wie `subsolv_numba`, aber ueber das duale Problem, wo es gilt (Begruendung oben).

    Gleiche Argumente und Rueckgabe wie `pymoto.routines.MMA.subsolv`. Die Multiplikatoren der
    Schranken (xsi, eta) und mu, zet, s kommen aus den KKT-Bedingungen am Ergebnis; pyMOTO nutzt
    davon nur x.

    Raises:
        RuntimeError: wenn Numba nicht installiert ist.
    """
    if not NUMBA_DA:  # pragma: no cover - hängt von der Umgebung ab
        raise RuntimeError("Der Numba-Löser für MMA braucht Numba (Extra 'schnell').")
    a_ = np.asarray(a, dtype=np.float64)
    d_ = np.asarray(d, dtype=np.float64)
    P = np.asarray(P, dtype=np.float64)
    Q = np.asarray(Q, dtype=np.float64)
    gilt = (
        np.all(a_ == 0.0)
        and np.all(d_ > 0.0)
        and P.ndim == 2
        and P.shape == Q.shape
        and P.shape[0] == a_.size + 1
        and np.all(P > 0.0)
        and np.all(Q > 0.0)
    )
    if not gilt:
        return subsolv_numba(epsimin, low, upp, alfa, beta, P, Q, a0, a, b, c, d, x0)
    alfa_ = np.ascontiguousarray(alfa, dtype=np.float64)
    beta_ = np.ascontiguousarray(beta, dtype=np.float64)
    low_ = np.ascontiguousarray(low, dtype=np.float64)
    upp_ = np.ascontiguousarray(upp, dtype=np.float64)
    b_ = np.ascontiguousarray(b, dtype=np.float64)
    c_ = np.ascontiguousarray(c, dtype=np.float64)
    x, lam, konvergiert = _dual_newton(
        low_,
        upp_,
        alfa_,
        beta_,
        np.ascontiguousarray(P[0]),
        np.ascontiguousarray(Q[0]),
        np.ascontiguousarray(P[1:]),
        np.ascontiguousarray(Q[1:]),
        b_,
        c_,
        np.ascontiguousarray(d_),
        DUAL_TOLERANZ,
        DUAL_MAXIT,
    )
    if not konvergiert:
        return subsolv_numba(epsimin, low, upp, alfa, beta, P, Q, a0, a, b, c, d, x0)
    # Die uebrigen Groessen aus den KKT-Bedingungen am Ergebnis.
    y = np.maximum(0.0, (lam - c_) / d_)
    ux, xl = upp_ - x, x - low_
    dpsi = (P[0] + lam @ P[1:]) / ux**2 - (Q[0] + lam @ Q[1:]) / xl**2
    xsi = np.where(x <= alfa_, np.maximum(dpsi, 0.0), 0.0)
    eta = np.where(x >= beta_, np.maximum(-dpsi, 0.0), 0.0)
    mu = c_ + d_ * y - lam
    gi = P[1:] @ (1.0 / ux) + Q[1:] @ (1.0 / xl)
    s = np.maximum(0.0, b_ + y - gi)
    return x, y, 0.0, lam, xsi, eta, mu, float(a0), s
