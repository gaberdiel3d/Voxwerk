# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Versagensindex nach dem Maximalspannungs-Kriterium.

Konzept, "Mathematische Festlegungen":

    f = max(sigma_zz+/Zt, sigma_zz-/Zc, sqrt(tau_xz^2 + tau_yz^2)/S,
            sigma_par+/Xt, sigma_par-/Xc) <= 1/SF

"sigma_par+ ist der positive Teil der groessten, sigma_par- der Betrag des
negativen Teils der kleinsten Hauptspannung in der Schichtebene (aus sigma_xx,
sigma_yy, tau_xy); sigma_zz+ und sigma_zz- entsprechend fuer sigma_zz."

**Die Richtungen haben verschiedene Festigkeiten, und das ist der Kern.** X
liegt in der Schichtebene, Z quer dazu, S ist der Zwischenschichtschub. Bei
FDM ist Z die Schwachstelle -- die Schichten haften schlechter aneinander als
das Material in sich zusammenhaelt. Deshalb wird nicht eine
Vergleichsspannung gebildet, sondern jede Mode einzeln gegen ihre eigene
Festigkeit gestellt.

**Was das Kriterium nicht kann.** Es ignoriert Wechselwirkungen: Querzug und
Schub zusammen sind schaedlicher als jeder einzeln, und das sieht ein Maximum
nicht. Seit dem 24.10.2026 wird wenigstens **gezeigt**, wie viel das ausmacht
(`auslastung_mit_wechselwirkung`) -- entschieden wird weiter mit dem Maximum.

Das Konzept sagt dazu: "In der Literatur weichen klassische Kriterien
(Maximalspannung, Tsai-Hill, Tsai-Wu, Hashin) bei mittleren Winkeln am
staerksten von Versuchen ab [L]; Tsai-Wu oder Hoffman kommen dazu, wenn
Messungen des Nutzers eine Wechselwirkung zeigen."

**Zwei Schreibweisen, eine Sache.** Das Konzept nennt in den mathematischen
Festlegungen `f <= 1/SF` mit den rohen Festigkeiten und in der Schleife
`g = Spannung / zulaessige Festigkeit` mit `g <= 1`. Es gilt `g = f * SF`.
Beides steht hier als eigene Funktion (`versagensindex` und `auslastung`),
damit der Sicherheitsfaktor nicht zweimal oder keinmal angewandt wird.
"""

from __future__ import annotations

import numpy as np

from voxwerk.material import Festigkeiten, Werkstoffprofil

# Reihenfolge wie in der Formel des Konzepts.
MODEN: tuple[str, ...] = ("zug_quer", "druck_quer", "schub", "zug_eben", "druck_eben")

VON_MISES = "von_mises"
"""Die einzige Mode eines isotropen Werkstoffs (`Festigkeiten.von_mises`)."""


def moden_von(festigkeit: Festigkeiten) -> tuple[str, ...]:
    """Die Moden, die zu dieser Festigkeit gehören: die fünf des FDM-Modells oder von Mises."""
    return (VON_MISES,) if festigkeit.von_mises else MODEN


def von_mises_quadrat(s: np.ndarray) -> np.ndarray:
    """Das Quadrat der Vergleichsspannung nach von Mises, je Zeile (xx, yy, zz, yz, xz, xy).

        sxx^2 + syy^2 + szz^2 - sxx syy - syy szz - szz sxx + 3 (tyz^2 + txz^2 + txy^2)

    Eine quadratische Form in den Spannungen: überall glatt, ihr Gradient steht in
    `von_mises_quadrat_ableitung`.
    """
    sxx, syy, szz, tyz, txz, txy = (s[:, i] for i in range(6))
    return (
        sxx * sxx
        + syy * syy
        + szz * szz
        - sxx * syy
        - syy * szz
        - szz * sxx
        + 3.0 * (tyz * tyz + txz * txz + txy * txy)
    )


def von_mises_quadrat_ableitung(s: np.ndarray) -> np.ndarray:
    """`d(sigma_v^2) / d sigma`, Form (n, 6)."""
    sxx, syy, szz, tyz, txz, txy = (s[:, i] for i in range(6))
    d = np.empty_like(s)
    d[:, 0] = 2.0 * sxx - syy - szz
    d[:, 1] = 2.0 * syy - sxx - szz
    d[:, 2] = 2.0 * szz - sxx - syy
    d[:, 3] = 6.0 * tyz
    d[:, 4] = 6.0 * txz
    d[:, 5] = 6.0 * txy
    return d


# Klartext fuer den Bericht. "quer" heisst quer zur Schichtebene, also in
# Druckrichtung -- die Richtung, in der FDM am schwaechsten ist.
MODENNAMEN: dict[str, str] = {
    "zug_quer": "Zug quer zur Schicht (Zt)",
    "druck_quer": "Druck quer zur Schicht (Zc)",
    "schub": "Zwischenschichtschub (S)",
    "zug_eben": "Zug in der Schichtebene (Xt)",
    "druck_eben": "Druck in der Schichtebene (Xc)",
    VON_MISES: "Vergleichsspannung nach von Mises (Streckgrenze)",
}


def _hauptspannungen_eben(
    sxx: np.ndarray, syy: np.ndarray, txy: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Groesste und kleinste Hauptspannung in der Schichtebene.

    Die geschlossene 2x2-Formel, die das Konzept fuer die Schleife verlangt
    ("groesste und kleinste Hauptspannung in der Schichtebene ueber die
    geschlossene 2x2-Formel"). Sie wird auch hier benutzt, damit Nachweis und
    Schleife dieselbe Rechnung verwenden und nicht zwei verschiedene.
    """
    mitte = 0.5 * (sxx + syy)
    radius = np.sqrt((0.5 * (sxx - syy)) ** 2 + txy**2)
    return mitte + radius, mitte - radius


def versagensmoden(spannungen: np.ndarray, festigkeit: Festigkeiten) -> np.ndarray:
    """Die fuenf Moden des Versagensindex, einzeln.

    Args:
        spannungen: (nel, 6) in Voigt-Reihenfolge (xx, yy, zz, yz, xz, xy), MPa.
        festigkeit: Die Festigkeiten des Werkstoffs, **ohne** Sicherheitsfaktor.

    Returns:
        (nel, 5) in der Reihenfolge von `MODEN`. Jeder Wert ist Spannung durch
        Festigkeit, also dimensionslos und nie negativ.

    Raises:
        ValueError: wenn die Form nicht (n, 6) ist.
    """
    s = np.asarray(spannungen, dtype=np.float64)
    if s.ndim != 2 or s.shape[1] != 6:
        raise ValueError(f"Die Spannungen brauchen die Form (n, 6), angegeben ist {s.shape}.")

    if festigkeit.von_mises:
        # Isotrop: eine Mode, die Vergleichsspannung durch die Streckgrenze (alle fünf Werte
        # tragen sie; `Xt_MPa` ist ihre Stimme).
        return (np.sqrt(von_mises_quadrat(s)) / festigkeit.Xt_MPa)[:, None]

    sxx, syy, szz, tyz, txz, txy = (s[:, i] for i in range(6))
    gross, klein = _hauptspannungen_eben(sxx, syy, txy)

    moden = np.empty((s.shape[0], len(MODEN)), dtype=np.float64)
    moden[:, 0] = np.maximum(szz, 0.0) / festigkeit.Zt_MPa
    moden[:, 1] = np.maximum(-szz, 0.0) / festigkeit.Zc_MPa
    # Beide Zwischenschicht-Schubanteile zusammen, als Betrag des Vektors --
    # nicht ihre Summe und nicht das Maximum.
    moden[:, 2] = np.sqrt(txz**2 + tyz**2) / festigkeit.S_MPa
    # tau_xy liegt **in** der Schicht und gehoert deshalb nicht hierher; es
    # steckt in den Hauptspannungen der Ebene.
    moden[:, 3] = np.maximum(gross, 0.0) / festigkeit.Xt_MPa
    moden[:, 4] = np.maximum(-klein, 0.0) / festigkeit.Xc_MPa
    return moden


def versagensindex(spannungen: np.ndarray, festigkeit: Festigkeiten) -> np.ndarray:
    """Der Versagensindex `f` je Element, ohne Sicherheitsfaktor.

    Die Grenze ist `1/SF` -- siehe `auslastung` fuer die Schreibweise mit der
    Grenze 1.
    """
    return versagensmoden(spannungen, festigkeit).max(axis=1)


def fuehrende_mode(spannungen: np.ndarray, festigkeit: Festigkeiten) -> np.ndarray:
    """Welche Mode je Element den Index bestimmt, als Index in `MODEN`.

    Fuer den Bericht: "Zug quer zur Schicht" und "Zwischenschichtschub" sind
    fuer einen Nutzer verschiedene Massnahmen -- das eine heisst anders
    ausrichten, das andere mehr Material.
    """
    return versagensmoden(spannungen, festigkeit).argmax(axis=1)


def index_mit_wechselwirkung(spannungen: np.ndarray, festigkeit: Festigkeiten) -> np.ndarray:
    """Querzug und Zwischenschichtschub **quadratisch überlagert**.

        f_w = sqrt((sigma_zz+/Zt)^2 + (tau/S)^2)

    **Warum gerade diese beiden.** Sie wirken auf dieselbe Schwachstelle,
    die Grenzfläche zwischen zwei Schichten: Der Querzug zieht sie
    auseinander, der Schub schiebt sie gegeneinander. Zusammen sind sie
    schädlicher als jeder für sich, und ein Maximum sieht das nicht. Für
    Delamination in Faserverbunden ist diese quadratische Form die
    übliche; sie braucht **keinen neuen Kennwert** -- Zt und S stehen
    schon im Profil.

    **Das ist nicht das Kriterium des Programms.** Das Konzept legt das
    Maximalspannungs-Kriterium fest und sagt zur Wechselwirkung:
    "Tsai-Wu oder Hoffman kommen dazu, **wenn Messungen des Nutzers eine
    Wechselwirkung zeigen**." Solange die fehlen, wird hier nichts
    entschieden -- es wird nur gezeigt, wie viel die Vereinfachung
    ausmacht.

    Rechnerisch liegt der Wert zwischen dem Maximum der beiden und dem
    Wurzel-zwei-fachen davon: gleich, wenn nur eine Mode wirkt, am
    höchsten, wenn beide gleich stark sind.
    """
    moden = versagensmoden(spannungen, festigkeit)
    if festigkeit.von_mises:
        # Von Mises überlagert alle Spannungen schon; es gibt keinen Zusatzwert.
        return moden[:, 0]
    return np.sqrt(moden[:, 0] ** 2 + moden[:, 2] ** 2)


def auslastung_mit_wechselwirkung(spannungen: np.ndarray, profil: Werkstoffprofil) -> np.ndarray:
    """`index_mit_wechselwirkung` mit Sicherheitsfaktor; Grenze 1."""
    return index_mit_wechselwirkung(spannungen, profil.festigkeit) * profil.sicherheitsfaktor


def auslastung(spannungen: np.ndarray, profil: Werkstoffprofil) -> np.ndarray:
    """Die Auslastung `g = f * SF` je Element. Die Grenze ist 1.

    Das ist die Form, die die Schleife braucht: "g ist Spannung durch
    zulaessige Festigkeit (mittlerer Materialwert geteilt durch den
    Sicherheitsfaktor)".
    """
    return versagensindex(spannungen, profil.festigkeit) * profil.sicherheitsfaktor
