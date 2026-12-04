# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Das Diagramm der Schnellanalyse: größte Reduktion je Sicherheitsfaktor.

Eine Linie über dem Sicherheitsfaktor (waagerecht) und der größten Gewichtsreduktion, bei der das
Teil noch hält (senkrecht). Das Band um die Linie ist die Spanne der Schätzung
(`analyse/schnell.py`). Gestrichelt ist, was nur eine **Untergrenze** ist (die Grenze wurde im
untersuchten Bereich nicht erreicht). Ein Punkt markiert den gewählten Sicherheitsfaktor.

Gezeichnet wird ohne `pyplot` (keine Fensterabhängigkeit, kein globaler Zustand), damit es in der
Kommandozeile, im Bericht und im Fenster gleich läuft.
"""

from __future__ import annotations

import io
from pathlib import Path

from voxwerk.analyse.ablauf import Analyseergebnis

FARBE_LINIE = "#1f5fa8"
FARBE_BAND = "#9db8dc"
FARBE_MARKE = "#c4492f"


def baue_figur(ergebnis: Analyseergebnis):
    """Baut das Diagramm als matplotlib-Figur.

    Raises:
        ValueError: wenn das Ergebnis keine Linie hat (zum Beispiel weil schon der volle
            Entwurfsraum die Grenze nicht einhält und nichts gerechnet wurde).
    """
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    from voxwerk.ui.sprache import uebersetze

    if not ergebnis.sicherheiten or not ergebnis.grenzen:
        raise ValueError(
            "Das Ergebnis hat keine Linie je Sicherheitsfaktor; es gibt nichts zu zeichnen "
            f"({ergebnis.haltegrenze.text})"
        )
    bild = Figure(figsize=(7.0, 4.2), dpi=120)
    FigureCanvasAgg(bild)
    achse = bild.add_subplot(1, 1, 1)
    achse.set_xlabel(uebersetze("Sicherheitsfaktor [–]"))
    achse.set_ylabel(uebersetze("Maximale Gewichtsreduktion (%)"))
    achse.set_ylim(0, 100)
    achse.grid(True, color="#d8d8d8", linewidth=0.6)

    s = list(ergebnis.sicherheiten)
    grenzen = ergebnis.grenzen
    if all(g.reduktion_prozent is None for g in grenzen):
        achse.text(
            0.5,
            0.5,
            uebersetze(ergebnis.haltegrenze.text),
            transform=achse.transAxes,
            ha="center",
            va="center",
            wrap=True,
            fontsize=9,
        )
        achse.set_xticks([])
    else:
        werte = [g.reduktion_prozent if g.reduktion_prozent is not None else 0.0 for g in grenzen]
        untergrenze = [g.urteil in {"mindestens", "zerfall"} for g in grenzen]
        achse.set_xlim(min(s), max(max(s), min(s) + 1e-9))
        # Band der Spanne, wo es eine Schätzung gibt
        unten = [
            g.spanne_prozent[0] if g.spanne_prozent else w
            for g, w in zip(grenzen, werte, strict=True)
        ]
        oben = [
            g.spanne_prozent[1] if g.spanne_prozent else w
            for g, w in zip(grenzen, werte, strict=True)
        ]
        achse.fill_between(
            s,
            unten,
            oben,
            color=FARBE_BAND,
            alpha=0.6,
            linewidth=0,
            label=uebersetze("Spanne der Schätzung"),
        )
        # Linie: durchgezogen, wo geschätzt; gestrichelt, wo nur eine Untergrenze
        for i in range(len(s) - 1):
            stil = "--" if untergrenze[i] or untergrenze[i + 1] else "-"
            achse.plot(s[i : i + 2], werte[i : i + 2], stil, color=FARBE_LINIE, linewidth=2.0)
        achse.plot(
            [], [], "-", color=FARBE_LINIE, linewidth=2.0, label=uebersetze("geschätzte Grenze")
        )
        if any(untergrenze):
            achse.plot(
                [], [], "--", color=FARBE_LINIE, linewidth=2.0, label=uebersetze("Untergrenze")
            )
        gewaehlt = ergebnis.haltegrenze
        if gewaehlt.reduktion_prozent is not None:
            achse.plot(
                [ergebnis.sicherheit],
                [gewaehlt.reduktion_prozent],
                "o",
                color=FARBE_MARKE,
                markersize=8,
                zorder=5,
            )
            achse.annotate(
                uebersetze(f"Faktor {ergebnis.sicherheit:g}: {gewaehlt.reduktion_prozent:.0f} %"),
                (ergebnis.sicherheit, gewaehlt.reduktion_prozent),
                textcoords="offset points",
                xytext=(10, 10),
                fontsize=9,
                color=FARBE_MARKE,
            )
        if any(untergrenze):
            achse.text(
                0.01,
                0.02,
                uebersetze(
                    "Gestrichelt ist die höchste untersuchte Reduktion mit tragfähigem Entwurf."
                ),
                transform=achse.transAxes,
                fontsize=8,
                color="#555555",
            )
        # Unter der Zeichenfläche: Im Diagramm lag die Legende über der Linie.
        achse.legend(
            loc="upper center",
            bbox_to_anchor=(0.5, -0.16),
            ncol=3,
            fontsize=8,
            frameon=False,
        )
    achse.set_title(uebersetze("Schnellanalyse zur Gewichtsreduktion"), fontsize=11)
    bild.tight_layout()
    return bild


def zeichne_diagramm(ergebnis: Analyseergebnis, pfad: str | Path | io.BytesIO) -> None:
    """Schreibt das Diagramm als PNG.

    Raises:
        ValueError: wie `baue_figur`.
    """
    bild = baue_figur(ergebnis)
    bild.savefig(pfad if hasattr(pfad, "write") else str(pfad), format="png")


def diagramm_png(ergebnis: Analyseergebnis) -> bytes:
    """Das Diagramm als PNG-Bytes (für den Bericht); Fehler wie `zeichne_diagramm`."""
    puffer = io.BytesIO()
    zeichne_diagramm(ergebnis, puffer)
    return puffer.getvalue()
