# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Kanten eines Dreiecksnetzes und welche davon vom Betrachter wegzeigen.

Ohne Qt und ohne Grafik, damit es sich testen lässt. Der Anlass (Nutzer, 24.11.2026): Das Bauteil
wird durchsichtig gezeichnet, damit man Zonen, Lager und Kräfte darin sieht; dabei scheinen auch
die Kanten der Rückseite durch. Sichtbare Kanten sollen normal aussehen, verdeckte feiner,
gestrichelt oder gar nicht.

**Was „verdeckt“ hier heißt.** Eine Kante liegt hinten, wenn **alle** anliegenden Flächen vom
Betrachter wegzeigen. Das ist eine Näherung: Ein Teil, das vor einer vorderen Fläche verdeckt wird
(eine Kante hinter einem Vorsprung), gilt weiter als sichtbar. Für ein einfaches Bauteil stimmt es,
für ein stark gegliedertes ist es eine Lesehilfe und kein Verdeckungsbeweis. [A] -- nicht an
komplexen Bauteilen gemessen.

Die Normalen setzen ein Netz voraus, dessen Dreiecke einheitlich umlaufen. Ob sie nach außen oder
nach innen zeigen, wird am Vorzeichen des eingeschlossenen Volumens erkannt und zurückgedreht.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Striche:
    """Die Striche einer gestrichelten Kante: je Strich seine Kante und seine zwei Enden."""

    kante: np.ndarray
    """`(m,)` Nummer der Kante, zu der der Strich gehört."""
    anfang: np.ndarray
    """`(m, 3)`."""
    ende: np.ndarray
    """`(m, 3)`."""


def striche_je_kante(
    ende_a: np.ndarray, ende_b: np.ndarray, strich_mm: float, luecke_mm: float
) -> Striche:
    """Schneidet jede Kante in Striche und Lücken, vom Anfang `ende_a` aus.

    Raises:
        ValueError: bei einer Strichlänge, die nicht positiv ist, oder einer negativen Lücke.
    """
    if not strich_mm > 0.0:
        raise ValueError(f"Die Strichlänge muss positiv sein, angegeben ist {strich_mm}.")
    if not luecke_mm >= 0.0:
        raise ValueError(f"Die Lücke darf nicht negativ sein, angegeben ist {luecke_mm}.")
    a = np.asarray(ende_a, dtype=np.float64).reshape(-1, 3)
    b = np.asarray(ende_b, dtype=np.float64).reshape(-1, 3)
    vektor = b - a
    laenge = np.linalg.norm(vektor, axis=1)
    periode = strich_mm + luecke_mm
    anzahl = np.where(laenge > 0.0, np.ceil(laenge / periode), 0.0).astype(np.int64)
    kante = np.repeat(np.arange(len(a), dtype=np.int64), anzahl)
    if not kante.size:
        leer = np.zeros((0, 3))
        return Striche(kante=kante, anfang=leer, ende=leer.copy())
    erste = np.cumsum(anzahl) - anzahl
    nummer = np.arange(kante.size, dtype=np.int64) - np.repeat(erste, anzahl)
    t0 = nummer * periode
    t1 = np.minimum(t0 + strich_mm, laenge[kante])
    richtung = vektor[kante] / laenge[kante, None]
    return Striche(
        kante=kante,
        anfang=a[kante] + richtung * t0[:, None],
        ende=a[kante] + richtung * t1[:, None],
    )


class Kantenbild:
    """Die Merkmalskanten eines Netzes mit den Normalen der anliegenden Flächen.

    Merkmalskante heißt: Randkante (nur eine Fläche) oder Knick (der Winkel zwischen den beiden
    anliegenden Flächen ist größer als `knickwinkel_grad`). Kanten, an denen mehr als zwei
    Flächen liegen, werden nicht gezeigt -- wie bisher bei `extract_feature_edges`.

    **Mit `flaechennummer`** (je Dreieck die Nummer der CAD-Fläche, bei STEP-Teilen bekannt) ist
    auch eine Kante zwischen zwei verschiedenen CAD-Flächen eine Kante, ohne Knick: So zeichnen
    CAD-Programme auch die tangentialen Übergänge (Nutzer, 24.11.2026).
    """

    def __init__(
        self,
        punkte: np.ndarray,
        dreiecke: np.ndarray,
        knickwinkel_grad: float,
        flaechennummer: np.ndarray | None = None,
    ) -> None:
        p = np.asarray(punkte, dtype=np.float64).reshape(-1, 3)
        d = np.asarray(dreiecke, dtype=np.int64).reshape(-1, 3)
        nummer = None
        if flaechennummer is not None:
            nummer = np.asarray(flaechennummer).reshape(-1)
            if len(nummer) != len(d):
                raise ValueError(
                    f"Die Flächennummern passen nicht zum Netz: {len(nummer)} Nummern "
                    f"für {len(d)} Dreiecke."
                )
        if d.size == 0:
            self._leer()
            return

        a, b, c = p[d[:, 0]], p[d[:, 1]], p[d[:, 2]]
        normale = np.cross(b - a, c - a)
        laenge = np.linalg.norm(normale, axis=1)
        normale = np.divide(
            normale, laenge[:, None], out=np.zeros_like(normale), where=laenge[:, None] > 0.0
        )
        # Das eingeschlossene Volumen (Summe der Tetraeder zum Ursprung): negativ heißt, die
        # Dreiecke laufen nach innen; dann zeigen alle Normalen verkehrt herum.
        if float(np.einsum("ij,ij->", a, np.cross(b, c))) < 0.0:
            normale = -normale

        kanten_a = np.concatenate([d[:, 0], d[:, 1], d[:, 2]])
        kanten_b = np.concatenate([d[:, 1], d[:, 2], d[:, 0]])
        dreieck = np.tile(np.arange(len(d), dtype=np.int64), 3)
        klein = np.minimum(kanten_a, kanten_b)
        gross = np.maximum(kanten_a, kanten_b)
        schluessel = klein * np.int64(len(p)) + gross
        ordnung = np.argsort(schluessel, kind="stable")
        sortiert = schluessel[ordnung]
        beginn = np.flatnonzero(np.r_[True, sortiert[1:] != sortiert[:-1]])
        anzahl = np.diff(np.r_[beginn, len(sortiert)])
        erste = ordnung[beginn]
        zweite = ordnung[np.minimum(beginn + 1, len(sortiert) - 1)]
        n1 = normale[dreieck[erste]]
        n2 = np.where((anzahl >= 2)[:, None], normale[dreieck[zweite]], n1)
        kosinus = np.einsum("ij,ij->i", n1, n2)
        grenze = np.cos(np.radians(knickwinkel_grad))
        merkmal = (anzahl == 1) | ((anzahl == 2) & (kosinus < grenze))
        if nummer is not None:
            fremd = (anzahl == 2) & (nummer[dreieck[erste]] != nummer[dreieck[zweite]])
            merkmal = merkmal | fremd

        self.ende_a = p[klein[erste][merkmal]]
        self.ende_b = p[gross[erste][merkmal]]
        self._n1 = n1[merkmal]
        self._n2 = n2[merkmal]
        self._mitte = 0.5 * (self.ende_a + self.ende_b)
        self.anzahl = int(merkmal.sum())

    def _leer(self) -> None:
        self.ende_a = np.zeros((0, 3))
        self.ende_b = np.zeros((0, 3))
        self._n1 = np.zeros((0, 3))
        self._n2 = np.zeros((0, 3))
        self._mitte = np.zeros((0, 3))
        self.anzahl = 0

    def sichtbar(self, kamera: np.ndarray) -> np.ndarray:
        """Je Kante ``True``, wenn eine anliegende Fläche zur `kamera` (Punkt) zeigt."""
        zum_betrachter = np.asarray(kamera, dtype=np.float64) - self._mitte
        return self._zeigt_her(zum_betrachter)

    def sichtbar_parallel(self, richtung: np.ndarray) -> np.ndarray:
        """Wie `sichtbar` bei paralleler Projektion; `richtung` zeigt vom Körper zum Betrachter."""
        zum_betrachter = np.broadcast_to(np.asarray(richtung, dtype=np.float64), self._mitte.shape)
        return self._zeigt_her(zum_betrachter)

    def _zeigt_her(self, zum_betrachter: np.ndarray) -> np.ndarray:
        vorn1 = np.einsum("ij,ij->i", self._n1, zum_betrachter) > 0.0
        vorn2 = np.einsum("ij,ij->i", self._n2, zum_betrachter) > 0.0
        return vorn1 | vorn2
