# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Moden des Versagensindex, geglaettet -- fuer die Optimierungsschleife.

Konzept, "Festigkeit": "Die Moden des Versagensindex werden geglaettet:
positiver Teil max(s, 0) ~ 1/2 (s + sqrt(s^2 + eps^2)), Wurzeln mit + eps^2,
groesste und kleinste Hauptspannung in der Schichtebene ueber die geschlossene
2x2-Formel (eps = 1e-3 der jeweiligen Festigkeit [A])."

**Warum ueberhaupt glaetten.** Die harte Fassung in `versagen.py` nimmt
`max(s, 0)` und am Ende ein Maximum ueber fuenf Moden. Beides hat einen Knick,
und an einem Knick gibt es keine Ableitung. Die Optimierung braucht eine --
also wird der Knick abgerundet. Die harte Fassung bleibt, wo sie hingehoert:
im Nachweisschritt, der nichts ableiten muss und deshalb auch nicht runden
soll.

**Die Schranke, hergeleitet.** Fuer `p(s) = 1/2 (s + sqrt(s^2 + eps^2))` gilt

    p(s) - max(s, 0) = 1/2 (sqrt(s^2 + eps^2) - |s|)

Der Ueberschuss ist **maximal bei s = 0**, naemlich `eps/2`, und faellt fuer
`|s| -> oo` gegen null (wie `eps^2/(4|s|)`). Bei der Wurzel
`sqrt(a^2 + b^2 + eps^2)` ist er entsprechend hoechstens `eps` bei `a = b = 0`.
Die Glaettung rundet also immer **nach oben** ab: Die Bedingung wird dadurch
strenger und nie lascher.

Diese Richtung steht hier ausdruecklich, weil im Ueberhangfilter dieselbe Art
Schranke dreimal falsch hingeschrieben und ihre Erklaerung verdreht war
(Fehler 49 und 52). Dort geht es um das glatte **Minimum**, und dessen
Ueberschuss ist null bei gleichen Eingaben und waechst mit ihrem Unterschied
-- genau umgekehrt zu hier. Zwei verschiedene Formeln, zwei verschiedene
Aussagen.

**eps haengt an der Festigkeit der jeweiligen Mode.** `s` ist eine Spannung,
`eps` muss also eine sein. In Einheiten der fertigen Mode (Spannung durch
Festigkeit) ist der Ueberschuss damit fuer jede Mode gleich gross -- das macht
die Schranke aussagekraeftig, denn die fuenf Moden werden anschliessend
miteinander verglichen.
"""

from __future__ import annotations

import numpy as np

from voxwerk.material import Festigkeiten, Werkstoffprofil
from voxwerk.strength.versagen import (
    MODEN,
    von_mises_quadrat,
    von_mises_quadrat_ableitung,
)

# Konzept: "eps = 1e-3 der jeweiligen Festigkeit [A]".
EPS_ANTEIL = 1e-3


def _pruefe(spannungen: np.ndarray, eps_anteil: float) -> np.ndarray:
    s = np.asarray(spannungen, dtype=np.float64)
    if s.ndim != 2 or s.shape[1] != 6:
        raise ValueError(f"Die Spannungen brauchen die Form (n, 6), angegeben ist {s.shape}.")
    if not np.isfinite(eps_anteil) or not 0.0 < eps_anteil < 1.0:
        raise ValueError(
            f"Der eps-Anteil muss zwischen 0 und 1 liegen (Konzept: 1e-3), angegeben ist "
            f"{eps_anteil}."
        )
    return s


def _positiv(s: np.ndarray, eps: float) -> np.ndarray:
    """Geglaetteter positiver Teil: `1/2 (s + sqrt(s^2 + eps^2))`."""
    return 0.5 * (s + np.sqrt(s * s + eps * eps))


def _positiv_ableitung(s: np.ndarray, eps: float) -> np.ndarray:
    """`dp/ds = 1/2 (1 + s / sqrt(s^2 + eps^2))`.

    Bei `s = 0` ist das genau 1/2 -- die Glaettung ersetzt den Sprung der
    Stufenfunktion durch einen weichen Uebergang. Der Nenner wird nie null,
    weil `eps > 0` ist.
    """
    return 0.5 * (1.0 + s / np.sqrt(s * s + eps * eps))


def _eps_je_mode(festigkeit: Festigkeiten, anteil: float) -> dict[str, float]:
    """`eps` je Mode, als Anteil der Festigkeit, mit der die Mode normiert ist."""
    return {
        "zug_quer": anteil * festigkeit.Zt_MPa,
        "druck_quer": anteil * festigkeit.Zc_MPa,
        "schub": anteil * festigkeit.S_MPa,
        "zug_eben": anteil * festigkeit.Xt_MPa,
        "druck_eben": anteil * festigkeit.Xc_MPa,
    }


def _festigkeit_je_mode(festigkeit: Festigkeiten) -> dict[str, float]:
    return {
        "zug_quer": festigkeit.Zt_MPa,
        "druck_quer": festigkeit.Zc_MPa,
        "schub": festigkeit.S_MPa,
        "zug_eben": festigkeit.Xt_MPa,
        "druck_eben": festigkeit.Xc_MPa,
    }


def geglaettete_moden(
    spannungen: np.ndarray,
    festigkeit: Festigkeiten,
    eps_anteil: float = EPS_ANTEIL,
) -> np.ndarray:
    """Die fuenf Moden, geglaettet und differenzierbar.

    Args:
        spannungen: (n, 6) in Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy), MPa.
        festigkeit: Die Festigkeiten, **ohne** Sicherheitsfaktor.
        eps_anteil: `eps` als Anteil der jeweiligen Festigkeit.

    Returns:
        (n, 5) in der Reihenfolge von `MODEN`, dimensionslos.
    """
    s = _pruefe(spannungen, eps_anteil)
    if festigkeit.von_mises:
        # Isotrop: sqrt(sigma_v^2 + eps^2) / Re, nach oben um höchstens eps / Re abgerundet.
        re = festigkeit.Xt_MPa
        return (np.sqrt(von_mises_quadrat(s) + (eps_anteil * re) ** 2) / re)[:, None]
    eps = _eps_je_mode(festigkeit, eps_anteil)
    fest = _festigkeit_je_mode(festigkeit)
    sxx, syy, szz, tyz, txz, txy = (s[:, i] for i in range(6))

    moden = np.empty((s.shape[0], len(MODEN)), dtype=np.float64)
    moden[:, 0] = _positiv(szz, eps["zug_quer"]) / fest["zug_quer"]
    moden[:, 1] = _positiv(-szz, eps["druck_quer"]) / fest["druck_quer"]
    moden[:, 2] = np.sqrt(txz * txz + tyz * tyz + eps["schub"] ** 2) / fest["schub"]

    # Die geschlossene 2x2-Formel, Radius mit eps^2 unter der Wurzel. Der
    # Radius wird je Mode mit **ihrem** eps gebildet, weil das Konzept eps an
    # die jeweilige Festigkeit bindet; das kostet eine zweite Wurzel und haelt
    # die Vorschrift wortgetreu.
    mitte = 0.5 * (sxx + syy)
    halbe_differenz = 0.5 * (sxx - syy)
    quadrat = halbe_differenz * halbe_differenz + txy * txy
    radius_zug = np.sqrt(quadrat + eps["zug_eben"] ** 2)
    radius_druck = np.sqrt(quadrat + eps["druck_eben"] ** 2)
    moden[:, 3] = _positiv(mitte + radius_zug, eps["zug_eben"]) / fest["zug_eben"]
    moden[:, 4] = _positiv(-(mitte - radius_druck), eps["druck_eben"]) / fest["druck_eben"]
    return moden


def geglaettete_moden_ableitung(
    spannungen: np.ndarray,
    festigkeit: Festigkeiten,
    eps_anteil: float = EPS_ANTEIL,
) -> np.ndarray:
    """Die Ableitung der Moden nach dem Spannungsvektor.

    Returns:
        (n, 5, 6): `d g_m / d sigma_k`.

    **Hier haengt die adjungierte Rechnung dran.** Ein Vorzeichenfehler faellt
    sonst erst an einem Lauf auf, der nicht konvergiert -- und dann sucht man
    ihn im Optimierer. Deshalb prueft ein Test jede Ableitung gegen den
    Differenzenquotienten, auch genau an den Knicken.
    """
    s = _pruefe(spannungen, eps_anteil)
    if festigkeit.von_mises:
        re = festigkeit.Xt_MPa
        wurzel = np.sqrt(von_mises_quadrat(s) + (eps_anteil * re) ** 2)
        return (von_mises_quadrat_ableitung(s) / (2.0 * wurzel[:, None] * re))[:, None, :]
    eps = _eps_je_mode(festigkeit, eps_anteil)
    fest = _festigkeit_je_mode(festigkeit)
    sxx, syy, szz, tyz, txz, txy = (s[:, i] for i in range(6))
    n = s.shape[0]
    d = np.zeros((n, len(MODEN), 6), dtype=np.float64)

    # Mode 0 und 1 haengen nur an sigma_zz.
    d[:, 0, 2] = _positiv_ableitung(szz, eps["zug_quer"]) / fest["zug_quer"]
    d[:, 1, 2] = -_positiv_ableitung(-szz, eps["druck_quer"]) / fest["druck_quer"]

    # Mode 2 haengt nur an den beiden Zwischenschicht-Schubspannungen.
    wurzel = np.sqrt(txz * txz + tyz * tyz + eps["schub"] ** 2)
    d[:, 2, 3] = tyz / (wurzel * fest["schub"])
    d[:, 2, 4] = txz / (wurzel * fest["schub"])

    # `d mitte / d sigma_xx = d mitte / d sigma_yy = 1/2`.
    mitte = 0.5 * (sxx + syy)
    mitte_d = 0.5
    halbe_differenz = 0.5 * (sxx - syy)
    quadrat = halbe_differenz * halbe_differenz + txy * txy

    # Mode 3: gross = mitte + radius, dann positiver Teil.
    radius = np.sqrt(quadrat + eps["zug_eben"] ** 2)
    aussen = _positiv_ableitung(mitte + radius, eps["zug_eben"]) / fest["zug_eben"]
    d[:, 3, 0] = aussen * (mitte_d + 0.5 * halbe_differenz / radius)
    d[:, 3, 1] = aussen * (mitte_d - 0.5 * halbe_differenz / radius)
    d[:, 3, 5] = aussen * (txy / radius)

    # Mode 4: klein = mitte - radius, bewertet wird der positive Teil von -klein.
    radius_d = np.sqrt(quadrat + eps["druck_eben"] ** 2)
    klein = mitte - radius_d
    aussen_d = _positiv_ableitung(-klein, eps["druck_eben"]) / fest["druck_eben"]
    # d(-klein)/d sigma = -(d klein / d sigma)
    d[:, 4, 0] = aussen_d * -(mitte_d - 0.5 * halbe_differenz / radius_d)
    d[:, 4, 1] = aussen_d * -(mitte_d + 0.5 * halbe_differenz / radius_d)
    d[:, 4, 5] = aussen_d * (txy / radius_d)
    return d


def geglaettete_auslastung(
    spannungen: np.ndarray,
    profil: Werkstoffprofil,
    eps_anteil: float = EPS_ANTEIL,
) -> np.ndarray:
    """Die geglaetteten Moden als Auslastung `g`, Grenze 1.

    Konzept, "Festigkeit", fuer die Schleife: "g ist Spannung durch zulaessige
    Festigkeit (mittlerer Materialwert geteilt durch den Sicherheitsfaktor)."

    Dieselbe Zweiteilung wie bei der harten Fassung (`versagensindex` gegen
    `auslastung`): Die Moden rechnen gegen die rohen Festigkeiten, die
    Auslastung nimmt den Sicherheitsfaktor dazu. So wird er nicht zweimal und
    nicht keinmal angewandt -- bei fuenf Moden und zwei Schreibweisen ist das
    sonst eine Frage der Zeit.
    """
    return geglaettete_moden(spannungen, profil.festigkeit, eps_anteil) * profil.sicherheitsfaktor


def geglaettete_auslastung_ableitung(
    spannungen: np.ndarray,
    profil: Werkstoffprofil,
    eps_anteil: float = EPS_ANTEIL,
) -> np.ndarray:
    """Die Ableitung von `geglaettete_auslastung` nach dem Spannungsvektor."""
    ableitung = geglaettete_moden_ableitung(spannungen, profil.festigkeit, eps_anteil)
    return ableitung * profil.sicherheitsfaktor
