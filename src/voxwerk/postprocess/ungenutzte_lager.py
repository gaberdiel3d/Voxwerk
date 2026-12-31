# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lager, die bei den gegebenen Kräften nichts tragen, aus dem Ergebnis nehmen (Nutzer, 31.12.2026).

Ein festes Lager wirkt wie eingeklebt; eine einzige Bohrung kann deshalb alles halten. Die
Optimierung nimmt dann die Verbindung zu den übrigen weg, und deren geschützte Ringe stehen lose
neben dem Bauteil (U-Halter, Halter1). Das ist kein Fehler des Bauteils: Ein Lager, das nicht
gebraucht wird, muss nicht verbunden sein. Der lose Ring kommt aus dem Netz, und das Lager zählt
bei den folgenden Prüfungen nicht mehr mit; der Nachweis rechnet also ohne es.

Beanstandet bleibt ein loses Stück, wenn
- eine Kraft oder Punktmasse daran angreift,
- gar kein Lager daran hängt (dann ist es kein ungenutztes Lager), oder
- es im Entwurf noch verbunden war: Dann ist die Verbindung erst beim Erzeugen des Netzes
  gerissen, und ob das Lager trägt, ist offen.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

import numpy as np
from scipy import ndimage

from voxwerk.core.problem import Gitter
from voxwerk.postprocess.netz import SCHWELLE


@dataclass(frozen=True)
class OhneUngenutzteLager:
    """Netz und Konfiguration ohne die Lager, die nicht gebraucht werden."""

    netz: Any
    konfiguration: Any
    """Wie eingegeben, nur ohne die weggelassenen Auswahlen; nur für die Prüfungen am Ergebnis."""

    namen: tuple[str, ...] = ()
    """Die weggelassenen Auswahlen, wie sie in Meldungen heißen."""

    volumen_mm3: float = 0.0
    """Was aus dem Netz genommen wurde."""

    @property
    def hinweise(self) -> tuple[str, ...]:
        """Ein Satz, wenn etwas weggelassen wurde."""
        if not self.volumen_mm3 > 0.0:
            return ()
        return (hinweis_ungenutzt(self.namen, self.volumen_mm3),)


def hinweis_ungenutzt(namen: tuple[str, ...], volumen_mm3: float) -> str:
    """Der Satz über weggelassene Lager; ohne Namen sind es nur Stücke einer Lagerfläche."""
    if not namen:
        return (
            "Lose Stücke einer Lagerfläche tragen bei diesen Kräften nichts und wurden "
            f"weggelassen ({volumen_mm3:.0f} mm^3). "
            "Das Programm rechnet ein festes Lager wie angeklebt. Kann sich das Bauteil in "
            "Wirklichkeit um eine einzelne Schraube drehen, wird das Lager doch gebraucht: Dann "
            "eine Kraft anlegen, die das Bauteil dreht."
        )
    return (
        f"Bei diesen Kräften nicht gebraucht und deshalb weggelassen: {', '.join(namen)} "
        f"({volumen_mm3:.0f} mm^3). "
        "Das Programm rechnet ein festes Lager wie angeklebt. Kann sich das Bauteil in "
        "Wirklichkeit um eine einzelne Schraube drehen, wird das Lager doch gebraucht: Dann "
        "eine Kraft anlegen, die das Bauteil dreht."
    )


def _etiketten_an(teil, etiketten: np.ndarray, gitter: Gitter) -> np.ndarray:
    """Die Nummern der Voxelkörper, die knapp unter der Oberfläche eines Netzkörpers liegen."""
    h = gitter.h_mm
    innen = np.asarray(teil.triangles_center) - 0.5 * h * np.asarray(teil.face_normals)
    ursprung = np.asarray(gitter.ursprung_mm)
    ijk = np.floor((innen - ursprung) / h).astype(np.int64)
    grenze = np.array([gitter.nelx, gitter.nely, gitter.nelz])
    ijk = ijk[np.all((ijk >= 0) & (ijk < grenze), axis=1)]
    nummern = np.unique(etiketten[ijk[:, 2], ijk[:, 1], ijk[:, 0]])
    return nummern[nummern > 0]


def nimm_ungenutzte_lager_weg(
    netz, konfiguration, system, gitter: Gitter, entwurf: np.ndarray, schwelle: float
) -> OhneUngenutzteLager:
    """Entfernt lose Körper, an denen nur Lager hängen, und deren Auswahlen.

    Args:
        netz: Das fertige Netz im Druckkoordinatensystem.
        konfiguration: Die gelesene Konfiguration mit Lagern, Federn und Kräften.
        system: Das Druckkoordinatensystem.
        gitter: Das Gitter der Aufgabe.
        entwurf: Das Dichtefeld **vor** der Glättung mit den geschützten Zonen, Form (nel,).
        schwelle: Die Schwelle des fertigen Netzes.

    Returns:
        Gibt es nichts wegzunehmen, kommen dieselben Objekte zurück.
    """
    from voxwerk.config.lesen import auswahlen_von
    from voxwerk.geometry_in.aufbau import (
        auswahlname,
        flaechenauswahl_fuer,
        volumenauswahl_fuer,
    )
    from voxwerk.validation.am_netz import RAND_TOLERANZ_MM

    unveraendert = OhneUngenutzteLager(netz, konfiguration)
    if int(netz.body_count) < 2:
        return unveraendert
    schalen = netz.split(only_watertight=False)
    volumen = np.array([float(s.volume) for s in schalen])
    if np.count_nonzero(volumen > 0.0) < 2:
        return unveraendert
    haupt = int(np.argmax(volumen))

    def flaechen(eintrag):
        rohe = auswahlen_von(eintrag)
        return [
            (
                i,
                # "lager1" allein klänge nach dem ganzen Lager.
                f"{eintrag.name} (Auswahl 1)"
                if len(rohe) > 1 and i == 0
                else auswahlname(eintrag.name, i),
                flaechenauswahl_fuer(roh, eintrag.name, system),
            )
            for i, roh in enumerate(rohe)
        ]

    def liegt_an(auswahl, teil) -> bool:
        """Dieselbe Regel wie im Nachweis: Mittelpunkt eines Dreiecks im Band der Auswahl."""
        return bool(np.any(auswahl.abstand(np.asarray(teil.triangles_center)) <= RAND_TOLERANZ_MM))

    def kraft_nahe(auswahl, teil) -> bool:
        """Großzügiger als beim Lager: Im Zweifel gilt das Stück als belastet."""
        punkte = np.vstack([teil.vertices, teil.triangles_center])
        return bool(np.any(auswahl.zonenabstand(punkte) <= gitter.h_mm))

    lager = {
        (feld, k): flaechen(eintrag)
        for feld in ("lager", "federn")
        for k, eintrag in enumerate(getattr(konfiguration, feld))
    }
    alle_lager = [f for liste in lager.values() for f in liste]
    if not any(liegt_an(a, schalen[haupt]) for _, _, a in alle_lager):
        return unveraendert  # das Bauteil selbst hängt an keinem Lager: das bleibt ein Mangel
    kraefte = [a for k in konfiguration.kraefte for _, _, a in flaechen(k)]

    form = (gitter.nelz, gitter.nely, gitter.nelx)
    material = np.asarray(entwurf, dtype=np.float64).reshape(form) >= min(SCHWELLE, schwelle)
    # Auch eine gemeinsame Kante oder Ecke überträgt im FE-Modell Kraft.
    etiketten, _ = ndimage.label(material, structure=np.ones((3, 3, 3), dtype=bool))
    am_haupt = _etiketten_an(schalen[haupt], etiketten, gitter)

    weg = np.zeros(len(schalen), dtype=bool)
    for i, teil in enumerate(schalen):
        if i == haupt or volumen[i] <= 0.0:
            continue
        weg[i] = (
            any(liegt_an(a, teil) for _, _, a in alle_lager)
            and not any(kraft_nahe(a, teil) for a in kraefte)
            and not np.intersect1d(am_haupt, _etiketten_an(teil, etiketten, gitter)).size
        )
    if not weg.any():
        return unveraendert
    # Ein Hohlraum in einem weggenommenen Körper geht mit.
    for i, teil in enumerate(schalen):
        if volumen[i] < 0.0:
            weg[i] = any(
                np.all(teil.bounds[0] >= schalen[j].bounds[0])
                and np.all(teil.bounds[1] <= schalen[j].bounds[1])
                for j in np.flatnonzero(weg & (volumen > 0.0))
            )
    bleibt = [s for s, w in zip(schalen, weg, strict=True) if not w]
    fort = [s for s, w in zip(schalen, weg, strict=True) if w]

    namen: list[str] = []
    neu: dict[str, list] = {"lager": [], "federn": []}
    for (feld, k), liste in lager.items():
        eintrag = getattr(konfiguration, feld)[k]
        ungenutzt = {
            i
            for i, _, a in liste
            if any(liegt_an(a, t) for t in fort) and not any(liegt_an(a, t) for t in bleibt)
        }
        namen.extend(name for i, name, _ in liste if i in ungenutzt)
        rest = [roh for i, roh in enumerate(auswahlen_von(eintrag)) if i not in ungenutzt]
        if len(rest) == len(liste):
            neu[feld].append(eintrag)
        elif rest:
            neu[feld].append(replace(eintrag, auswahl=rest[0], weitere_auswahlen=tuple(rest[1:])))
    # Der geschützte Ring eines weggelassenen Lagers: Der STEP-Export setzte ihn sonst wieder ein.
    nummern_fort = np.unique(np.concatenate([_etiketten_an(t, etiketten, gitter) for t in fort]))
    mitten, flach = gitter.elementmittelpunkte(), etiketten.ravel()

    def zone_fort(zone) -> bool:
        innen = volumenauswahl_fuer(zone.auswahl, zone.name, system).enthaelt(mitten) & (flach > 0)
        return bool(innen.any()) and bool(np.isin(flach[innen], nummern_fort).all())

    import trimesh

    return OhneUngenutzteLager(
        netz=bleibt[0] if len(bleibt) == 1 else trimesh.util.concatenate(bleibt),
        konfiguration=replace(
            konfiguration,
            lager=tuple(neu["lager"]),
            federn=tuple(neu["federn"]),
            geschuetzt=tuple(z for z in konfiguration.geschuetzt if not zone_fort(z)),
        ),
        namen=tuple(namen),
        volumen_mm3=float(volumen[weg].sum()),
    )
