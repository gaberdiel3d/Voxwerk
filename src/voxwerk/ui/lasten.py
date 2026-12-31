# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Lager, Kräfte und geschützte Bereiche als Liste.

Markieren konnte die Oberfläche; was einmal markiert war, blieb aber
stehen. Wer einen Betrag korrigieren oder eine Kraft wieder loswerden
wollte, musste die Konfigurationsdatei öffnen. Das war die Lücke: Die
GUI legte an und nahm nie etwas zurück.

**Was hier qt-frei entschieden wird:** welche Angaben eine Zeile trägt,
was beim Übernehmen geprüft wird und was dabei **erhalten** bleiben
muss. Die Tabelle darüber zeichnet das nur ab.

## Was sich ändern lässt und was nicht

Bei einer Kraft die Richtung, der Betrag und der Lastfall; bei allem
der Name. **Die Auswahlgeometrie nicht** -- wer das Loch wechseln will,
markiert neu; eine Mitte in Zahlen zu verstellen, ohne sie zu sehen,
wäre Raten. Bei einem geschützten Bereich ist deshalb nur der
**Offset** änderbar (siehe `OFFSET_BEDEUTUNG`): Er ist die eine Zahl,
die nicht aus der Geometrie kommt, sondern vom Nutzer.

## Was eine Zeile nicht zeigt und trotzdem behält

Eine Kraft trägt mehr, als in der Liste steht: ein Moment, eine
Verteilung (`gleichmaessig` oder `bolzenpressung`) und ihre
Auswahlgeometrie. Nichts davon lässt sich in der Liste ändern -- aber
alles davon **bleibt**. Eine Oberfläche, die beim Ändern des Betrags
stillschweigend ein Moment auf null setzt, wäre schlimmer als eine, die
das Ändern gar nicht erst anbietet.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from voxwerk.config.lesen import (
    ALLE_LASTFAELLE,
    BeschleunigungAngabe,
    DrehsymmetrieAngabe,
    FederAngabe,
    FliehkraftAngabe,
    GeschuetztAngabe,
    Konfiguration,
    KraftAngabe,
    LagerAngabe,
    SchwerkraftAngabe,
    SymmetrieAngabe,
    auswahlen_von,
    pruefe_verschiebungsrichtung,
)
from voxwerk.core.drehbereich import pruefe_drehbereich
from voxwerk.core.frequenz import Frequenzbereich
from voxwerk.core.problem import DREH_ODER_EBENE
from voxwerk.fem.schraeg import BOLZEN_RICHTUNGEN
from voxwerk.report.bericht import RICHTUNGSTEXT
from voxwerk.ui.zahlen import kurz
from voxwerk.ui.zahlen import zahl as _zahl

ARTEN: tuple[str, ...] = ("lager", "feder", "symmetrie", "kraft", "geschuetzt")

ART_NAMEN: dict[str, str] = {
    "lager": "Lager",
    "feder": "Federlager",
    "kraft": "Kraft",
    "geschuetzt": "Geschützt",
    "symmetrie": "Symmetrie",
}
"""Wie eine Art in der Oberfläche heißt; `ARTEN` sind die Schlüssel der Konfiguration."""

OFFSET_BEDEUTUNG: dict[str, str] = {
    "hohlzylinder": "Wandstärke: außen minus innen",
    "hohlkegel": "Offset radial an beiden Kreisen der Senkung",
    "flaechenschale": "Dicke unter der gewölbten Fläche, ins Material",
    "vertiefung": "Offset rundherum und unter dem Boden",
    "zylinder": "Radius",
    "quader": "Dicke quer zur Fläche",
}
"""Was der **Offset** je Auswahlart bedeutet.

Ein geschützter Bereich entsteht aus einer Fläche plus einer Zahl, und
in der Liste soll genau diese Zahl zu ändern sein. Welche Größe sie
betrifft, hängt an der Form: Beim Loch wächst der äußere Radius, beim
Zapfen der Radius selbst, bei einer Fläche die Dicke quer dazu. Die
Geometrie darunter -- Mitte, Achse, Ausdehnung -- bleibt, wie sie
angeklickt wurde; wer die ändern will, markiert neu.
"""


@dataclass
class Zeile:
    """Ein Lager oder eine Kraft, wie die Liste sie zeigt.

    `quelle` ist der ursprüngliche Eintrag. Er wird beim Übernehmen
    abgewandelt und nicht neu gebaut -- so bleibt erhalten, was die
    Liste nicht zeigt (Auswahl, Moment, Verteilung).
    """

    art: str
    name: str
    beschreibung: str
    quelle: LagerAngabe | FederAngabe | SymmetrieAngabe | KraftAngabe | GeschuetztAngabe
    lastfall: int | None = None
    kraft_N: np.ndarray | None = None
    moment_Nmm: np.ndarray | None = None
    druck_MPa: float | None = None
    """Flächendruck statt Kraft; `None` heißt: keiner."""
    torsion_Nmm: float | None = None
    """Torsion um die Achse einer Zylinderauswahl; `None` heißt: keine."""
    angriffspunkt_mm: np.ndarray | None = None
    """Fernkraft: der Punkt (CAD-Koordinaten), an dem die Kraft wirkt; `None` heißt: keiner."""
    gegenanteil: float | None = None
    """Nur bei Kräften: wirkt auch umgekehrt, mit diesem Anteil (`KraftAngabe.gegenanteil`)."""
    masse_g: float | None = None
    """Eine Punktmasse statt einer Kraft; ihr Schwerpunkt ist `angriffspunkt_mm`."""
    verbindet_starr: bool = False
    """Nur bei einer Punktmasse (`KraftAngabe.verbindet_starr`)."""
    richtungen: tuple[str, ...] = ("x", "y", "z")
    """Nur bei Lagern: die gesperrten Richtungen (CAD)."""
    steifigkeit_N_mm: np.ndarray | None = None
    """Nur bei Federlagern: die Gesamtsteifigkeit je Richtung x, y, z (CAD) in N/mm."""
    offset_mm: float | None = None
    """Nur bei geschützten Bereichen, und nur bei den Formen aus
    `OFFSET_BEDEUTUNG`. `None` heißt: nicht aenderbar."""
    drehung_grad: float | None = None
    """Nur bei einem Quader mit Achsen: die Drehung um seine Dickenrichtung (`drehung_von`)."""

    @property
    def ist_kraft(self) -> bool:
        return self.art == "kraft"

    @property
    def ist_symmetrie(self) -> bool:
        return self.art == "symmetrie"

    @property
    def ist_feder(self) -> bool:
        return self.art == "feder"

    @property
    def ist_zone(self) -> bool:
        return self.art == "geschuetzt"

    @property
    def ist_bohrungslager(self) -> bool:
        """Ein Lager nur auf Bohrungen: Es kann auch radial, axial, tangential sperren."""
        return self.art == "lager" and all(a.art == "zylinder" for a in self.quelle.auswahlen)


def beschreibe_auswahl(angabe) -> str:
    """Die Auswahlgeometrie in einem kurzen Satz.

    Sie steht in der Liste nur zum Wiedererkennen: Welches Loch, welche
    Fläche. Geändert wird sie dort nicht -- dafür klickt man neu.
    """
    w = angabe.werte

    def punkt(schluessel: str) -> str:
        p = np.asarray(w[schluessel], dtype=float)
        return "(" + ", ".join(_zahl(x, 1) for x in p) + ")"

    if angabe.art == "zylinder":
        return f"Zylinder r = {_zahl(w['radius_mm'])} mm um {punkt('mittelpunkt_mm')}"
    if angabe.art == "hohlzylinder":
        return (
            f"Hohlzylinder {_zahl(w['innen_radius_mm'])} bis {_zahl(w['aussen_radius_mm'])} mm "
            f"um {punkt('mittelpunkt_mm')}"
        )
    if angabe.art == "kegel":
        return (
            f"Senkung {_winkel(w)}°, r = {_zahl(w['radius_anfang_mm'])} bis "
            f"{_zahl(w['radius_ende_mm'])} mm um {punkt('mittelpunkt_mm')}"
        )
    if angabe.art == "hohlkegel":
        return (
            f"Senkung {_winkel(w, 'innen_')}°, Schale "
            f"{_zahl(float(w['aussen_radius_anfang_mm']) - float(w['innen_radius_anfang_mm']))} mm "
            f"um {punkt('mittelpunkt_mm')}"
        )
    if angabe.art == "quader":
        if "kanten_mm" in w:
            kanten = np.asarray(w["kanten_mm"], dtype=float)
            masse = " x ".join(_zahl(k, 1) for k in kanten)
            return f"Quader {masse} mm um {punkt('mittelpunkt_mm')}"
        return f"Quader {punkt('unten_mm')} bis {punkt('oben_mm')}"
    if angabe.art == "ebene":
        return f"Ebene durch {punkt('punkt_mm')}, Normale {punkt('normale')}"
    if angabe.art == "markerdatei":
        return f"Markerdatei {w['datei']}"
    if angabe.art == "flaechenstueck":
        return f"gewölbte Fläche {_netzflaeche(w)} mm², {len(w['dreiecke'])} Dreiecke"
    if angabe.art == "vertiefung":
        flaechen = len(np.atleast_1d(w["boden"]))
        return f"gemeinsamer Bereich, Offset {_zahl(w['offset_mm'])} mm, {flaechen} Abschnitte"
    if angabe.art == "flaechenschale":
        return f"gewölbte Fläche {_netzflaeche(w)} mm², Schale {_zahl(float(w['dicke_mm']))} mm"
    return angabe.art


def _netzflaeche(w: dict) -> str:
    """Die Fläche eines Flächenstücks aus seinen Dreiecken, gerundet."""
    e = np.asarray(w["eckpunkte_mm"], dtype=float)[np.asarray(w["dreiecke"], dtype=np.int64)]
    flaeche = 0.5 * np.linalg.norm(np.cross(e[:, 1] - e[:, 0], e[:, 2] - e[:, 0]), axis=1).sum()
    return _zahl(float(flaeche), 1)


def _winkel(w: dict, vorsilbe: str = "") -> str:
    """Der volle Öffnungswinkel einer Senkung aus den Radien an beiden Enden, ganzzahlig."""
    unterschied = abs(
        float(w[f"{vorsilbe}radius_ende_mm"]) - float(w[f"{vorsilbe}radius_anfang_mm"])
    )
    return f"{2.0 * math.degrees(math.atan(unterschied / float(w['laenge_mm']))):.0f}"


def beschreibe_kraft(kraft: KraftAngabe | LagerAngabe | FederAngabe) -> str:
    """Die Auswahl einer Kraft (oder eines Lagers, einer Feder); bei mehreren: Zahl und alle."""
    if not kraft.weitere_auswahlen:
        return beschreibe_auswahl(kraft.auswahl)
    return f"{len(kraft.auswahlen)} Auswahlen, verteilt nach Fläche: " + "; ".join(
        beschreibe_auswahl(a) for a in kraft.auswahlen
    )


def bewegungstext(kraft: KraftAngabe) -> str:
    """Wohin eine Last wirkt: eine Richtung, beide oder ein Winkelbereich, in einem kurzen Text."""
    if kraft.drehbereich is not None:
        von, bis = kraft.drehbereich.von_grad, kraft.drehbereich.bis_grad
        return f"Winkel {kurz(von)}° bis {kurz(bis)}°"
    if kraft.gegenanteil is not None:
        return f"beide Richtungen, zurück {kurz(round(100.0 * kraft.gegenanteil, 1))} %"
    return "eine Richtung"


def zusatztexte(kraft: KraftAngabe) -> list[str]:
    """Drehbereich und eigene Grenzen einer Kraft, je eine Zeile."""
    texte = []
    if kraft.drehbereich is not None:
        von, bis = kraft.drehbereich.von_grad, kraft.drehbereich.bis_grad
        texte.append(f"dreht sich von {_zahl(von, 1)}° bis {_zahl(bis, 1)}°")
    if kraft.verschiebung_mm is not None:
        texte.append(
            f"höchstens {_zahl(kraft.verschiebung_mm, 3)} mm verschieben, "
            f"{RICHTUNGSTEXT[kraft.verschiebung_richtung]}"
        )
    if kraft.verdrehung_grad is not None:
        texte.append(f"höchstens {_zahl(kraft.verdrehung_grad, 2)}° verdrehen")
    return texte


def offset_von(angabe) -> float | None:
    """Die Zahl, die beim Anlegen der Offset war -- oder None.

    Siehe `OFFSET_BEDEUTUNG`. Formen ohne eine solche Zahl (eine
    Markerdatei etwa) geben None zurück; sie lassen sich löschen, aber
    nicht verstellen.
    """
    if angabe.art == "hohlzylinder":
        return float(angabe.werte["aussen_radius_mm"]) - float(angabe.werte["innen_radius_mm"])
    if angabe.art == "hohlkegel":
        w = angabe.werte
        return float(w["aussen_radius_anfang_mm"]) - float(w["innen_radius_anfang_mm"])
    if angabe.art == "zylinder":
        return float(angabe.werte["radius_mm"])
    if angabe.art == "flaechenschale":
        return float(angabe.werte["dicke_mm"])
    if angabe.art == "vertiefung":
        return float(angabe.werte["offset_mm"])
    if angabe.art == "quader" and "kanten_mm" in angabe.werte:
        return float(np.asarray(angabe.werte["kanten_mm"], dtype=float)[2])
    return None


def mit_offset(angabe, offset_mm: float):
    """Dieselbe Auswahl mit geändertem Offset.

    Geändert wird **genau eine** Zahl; Mitte, Achse und Ausdehnung
    bleiben. Ein neuer Wert, der die Form unmöglich machte (ein äußerer
    Radius unter dem inneren), wird abgelehnt statt stillschweigend
    gerade gebogen.

    Raises:
        ValueError: bei einem Offset, der keiner ist, oder einer Form
            ohne Offset.
    """
    if not math.isfinite(offset_mm) or offset_mm <= 0.0:
        raise ValueError(
            f"Der Offset muss größer als null sein, angegeben ist {offset_mm}. "
            "Eine Zone ohne Dicke umschließt kein einziges Element."
        )
    werte = dict(angabe.werte)
    if angabe.art == "hohlzylinder":
        werte["aussen_radius_mm"] = float(werte["innen_radius_mm"]) + float(offset_mm)
    elif angabe.art == "hohlkegel":
        # Wie beim Anlegen: beide Kreise um den Offset größer (Loft), die Senkung bleibt.
        for ende in ("anfang", "ende"):
            werte[f"aussen_radius_{ende}_mm"] = float(werte[f"innen_radius_{ende}_mm"]) + float(
                offset_mm
            )
    elif angabe.art == "zylinder":
        werte["radius_mm"] = float(offset_mm)
    elif angabe.art == "flaechenschale":
        werte["dicke_mm"] = float(offset_mm)
    elif angabe.art == "vertiefung":
        werte["offset_mm"] = float(offset_mm)
    elif angabe.art == "quader" and "kanten_mm" in werte:
        kanten = np.asarray(werte["kanten_mm"], dtype=float).copy()
        kanten[2] = float(offset_mm)
        werte["kanten_mm"] = kanten
    else:
        raise ValueError(
            f"Eine Auswahl der Art '{angabe.art}' hat keinen Offset, der sich in der "
            "Liste ändern ließe. Lösche sie und markiere neu."
        )
    return replace(angabe, werte=werte)


def _bezug_in_der_ebene(normale: np.ndarray) -> np.ndarray:
    """Die Nullrichtung der Drehung: die x-Achse in der Ebene, bei Dicke fast in x die y-Achse."""
    bezug = np.array([1.0, 0.0, 0.0]) if abs(normale[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    bezug = bezug - (bezug @ normale) * normale
    return bezug / np.linalg.norm(bezug)


def drehung_von(angabe) -> float | None:
    """Die Drehung eines Quaders um seine Dickenrichtung in Grad, in (-90, 90] -- oder None.

    Gemessen wird die erste Kantenrichtung gegen die CAD-x-Achse in der Ebene des Quaders (steht
    die Dicke fast in x: gegen die y-Achse), rechtsdrehend um die Dickenrichtung. Eine Drehung um
    180 Grad gibt denselben Quader; deshalb der halbe Kreis. Nur für Quader mit Achsen (aus einem
    Klick); einer aus zwei Ecken liegt immer achsparallel.
    """
    if angabe.art != "quader" or "achsen" not in angabe.werte:
        return None
    achsen = np.asarray(angabe.werte["achsen"], dtype=float)
    n = achsen[2] / np.linalg.norm(achsen[2])
    bezug = _bezug_in_der_ebene(n)
    a1 = achsen[0]
    grad = math.degrees(math.atan2(float(np.cross(bezug, a1) @ n), float(bezug @ a1)))
    grad = (grad + 90.0) % 180.0 - 90.0
    return 90.0 if grad == -90.0 else round(grad, 9)


def mit_drehung(angabe, drehung_grad: float):
    """Derselbe Quader, um seine Dickenrichtung auf `drehung_grad` gedreht (siehe `drehung_von`).

    Mitte, Kantenlängen und Dickenrichtung bleiben.

    Raises:
        ValueError: bei einer Form ohne Drehung oder einem nicht endlichen Winkel.
    """
    alt = drehung_von(angabe)
    if alt is None:
        raise ValueError(
            f"Eine Auswahl der Art '{angabe.art}' hat keine Drehung, die sich in der Liste "
            "ändern ließe."
        )
    if not math.isfinite(drehung_grad):
        raise ValueError(f"Die Drehung muss eine Zahl sein, angegeben ist {drehung_grad}.")
    achsen = np.asarray(angabe.werte["achsen"], dtype=float)
    n = achsen[2] / np.linalg.norm(achsen[2])
    w = math.radians(float(drehung_grad) - alt)
    k = np.array([[0.0, -n[2], n[1]], [n[2], 0.0, -n[0]], [-n[1], n[0], 0.0]])
    dreh = np.eye(3) + math.sin(w) * k + (1.0 - math.cos(w)) * (k @ k)  # Rodrigues
    neu = np.vstack([dreh @ achsen[0], dreh @ achsen[1], achsen[2]])
    return replace(angabe, werte={**angabe.werte, "achsen": neu})


def zeilen_aus(konfiguration: Konfiguration) -> list[Zeile]:
    """Alle Lager und Kräfte, in der Reihenfolge der Datei."""
    liste = [
        Zeile(
            art="lager",
            name=lager.name,
            beschreibung=beschreibe_kraft(lager),
            quelle=lager,
            richtungen=tuple(lager.richtungen),
        )
        for lager in konfiguration.lager
    ]
    liste.extend(
        Zeile(
            art="feder",
            name=feder.name,
            beschreibung=beschreibe_kraft(feder),
            quelle=feder,
            steifigkeit_N_mm=np.asarray(feder.steifigkeit_N_mm, dtype=float).copy(),
        )
        for feder in konfiguration.federn
    )
    liste.extend(
        Zeile(
            art="symmetrie",
            name=ebene.name,
            beschreibung=(
                "Ebene durch "
                + "("
                + ", ".join(_zahl(x, 1) for x in ebene.punkt_mm)
                + "), Normale ("
                + ", ".join(_zahl(x, 3) for x in ebene.normale)
                + ")"
            ),
            quelle=ebene,
        )
        for ebene in konfiguration.symmetrie
    )
    liste.extend(
        Zeile(
            art="kraft",
            name=kraft.name,
            beschreibung=beschreibe_kraft(kraft),
            quelle=kraft,
            lastfall=kraft.lastfall,
            kraft_N=np.asarray(kraft.kraft_N, dtype=float).copy(),
            moment_Nmm=np.asarray(kraft.moment_Nmm, dtype=float).copy(),
            druck_MPa=kraft.druck_MPa,
            torsion_Nmm=kraft.torsion_Nmm,
            gegenanteil=kraft.gegenanteil,
            masse_g=kraft.masse_g,
            verbindet_starr=kraft.verbindet_starr,
            angriffspunkt_mm=(
                None
                if kraft.angriffspunkt_mm is None
                else np.asarray(kraft.angriffspunkt_mm, dtype=float).copy()
            ),
        )
        for kraft in konfiguration.kraefte
    )
    liste.extend(
        Zeile(
            art="geschuetzt",
            name=zone.name,
            beschreibung=beschreibe_auswahl(zone.auswahl),
            quelle=zone,
            offset_mm=offset_von(zone.auswahl),
            drehung_grad=drehung_von(zone.auswahl),
        )
        for zone in konfiguration.geschuetzt
    )
    return liste


def unterart_von(zeile: Zeile) -> str | None:
    """Welcher Knopf der Leiste zu einer Zeile gehört; `None`, wenn sie mehrere Lasten vereint.

    Eine Kraft darf ein zusätzliches Moment tragen (Fernkraft, `KraftDetailDialog`); es bleibt beim
    Bearbeiten stehen.
    """
    if not zeile.ist_kraft:
        return zeile.art
    if zeile.masse_g is not None:
        return "punktmasse"
    kraft = zeile.kraft_N is not None and bool(np.any(zeile.kraft_N))
    moment = zeile.moment_Nmm is not None and bool(np.any(zeile.moment_Nmm))
    druck, torsion = bool(zeile.druck_MPa), bool(zeile.torsion_Nmm)
    if kraft:
        return None if druck or torsion else "kraft"
    vorhanden = [n for n, da in (("druck", druck), ("moment", moment), ("torsion", torsion)) if da]
    return vorhanden[0] if len(vorhanden) == 1 else None


def bohrungsachsen(konfiguration: Konfiguration) -> list[tuple[str, np.ndarray, np.ndarray]]:
    """Name, Punkt und Richtung (CAD) der Achse jeder markierten Bohrung oder Welle."""
    achsen = []
    for eintrag in (*konfiguration.lager, *konfiguration.federn, *konfiguration.kraefte):
        for auswahl in auswahlen_von(eintrag):
            if auswahl.art == "zylinder":
                achsen.append(
                    (
                        eintrag.name,
                        np.asarray(auswahl.werte["mittelpunkt_mm"], dtype=float),
                        np.asarray(auswahl.werte["achse"], dtype=float),
                    )
                )
    return achsen


def uebernimm(konfiguration: Konfiguration, zeilen: list[Zeile]) -> Konfiguration:
    """Baut die Konfiguration aus den Zeilen neu.

    Was nicht in der Liste steht, ist gelöscht. Alles andere behält,
    was die Liste nicht zeigt.

    Raises:
        ValueError: bei einem leeren oder doppelten Namen, einem
            Lastfall unter 1, einer Lücke in der Nummerierung oder einer
            Kraft ohne Betrag. Die Prüfung läuft **hier** und nicht erst
            beim Schreiben der Datei: Eine Oberfläche, die eine
            unlesbare Datei erzeugt, wäre die unangenehmste Art,
            Eingaben abzulehnen.
    """
    lager: list[LagerAngabe] = []
    federn: list[FederAngabe] = []
    ebenen: list[SymmetrieAngabe] = []
    kraefte: list[KraftAngabe] = []
    zonen: list[GeschuetztAngabe] = []

    for zeile in zeilen:
        name = zeile.name.strip()
        if not name:
            raise ValueError("Jede Zeile braucht einen Namen; eine ist leer.")
        if zeile.art not in ARTEN:
            raise ValueError(f"Unbekannte Art '{zeile.art}'. Möglich sind: {', '.join(ARTEN)}.")

        if zeile.ist_zone:
            auswahl = zeile.quelle.auswahl
            alt = offset_von(auswahl)
            if zeile.offset_mm is not None and alt is not None and zeile.offset_mm != alt:
                auswahl = mit_offset(auswahl, zeile.offset_mm)
            alte_drehung = drehung_von(auswahl)
            if (
                zeile.drehung_grad is not None
                and alte_drehung is not None
                and abs(zeile.drehung_grad - alte_drehung) > 1e-9
            ):
                auswahl = mit_drehung(auswahl, zeile.drehung_grad)
            zonen.append(replace(zeile.quelle, name=name, auswahl=auswahl))
            continue

        if zeile.ist_symmetrie:
            ebenen.append(replace(zeile.quelle, name=name))
            continue

        if zeile.ist_feder:
            federn.append(
                replace(zeile.quelle, name=name, steifigkeit_N_mm=_federwerte(zeile, name))
            )
            continue

        if not zeile.ist_kraft:
            lager.append(
                replace(zeile.quelle, name=name, richtungen=_richtungen_aus_zeile(zeile, name))
            )
            continue

        kraefte.append(_kraft_aus_zeile(zeile, name))

    _pruefe_namen([x.name for x in lager] + [x.name for x in federn], "Lager und Federn")
    _pruefe_namen([x.name for x in ebenen], "Symmetrieebenen")
    _pruefe_namen([x.name for x in kraefte], "Kräfte")
    _pruefe_namen([x.name for x in zonen], "geschützte Bereiche")

    # Konzept: "Lastfaelle sind fortlaufend nummeriert". Der Leser lehnt
    # eine Luecke ab; sie hier durchzulassen hiesse, eine Datei zu
    # schreiben, die das eigene Programm nicht mehr oeffnet.
    neu = replace(
        konfiguration,
        lager=tuple(lager),
        federn=tuple(federn),
        symmetrie=tuple(ebenen),
        kraefte=tuple(kraefte),
        geschuetzt=tuple(zonen),
    )
    nummern = _pruefe_nummern(neu)
    # Die Schwerkraft gehört zu einem Lastfall mit Kraft; fällt er weg, ist die Datei nicht mehr
    # lesbar. Lieber hier melden als beim Schreiben.
    sw = konfiguration.schwerkraft
    if sw is not None and sw.lastfall not in (ALLE_LASTFAELLE, *nummern):
        raise ValueError(
            f"Die Schwerkraft gehört zu Lastfall {sw.lastfall}, in dem nach dieser Änderung keine "
            "Kraft mehr steht. Ändere zuerst die Schwerkraft (anderer Lastfall oder entfernen)."
        )
    fl = konfiguration.fliehkraft
    if fl is not None and fl.lastfall not in nummern:
        raise ValueError(
            f"Die Fliehkraft gehört zu Lastfall {fl.lastfall}, in dem nach dieser Änderung keine "
            "Kraft mehr steht. Ändere zuerst die Fliehkraft (anderer Lastfall oder entfernen)."
        )
    return neu


def _pruefe_nummern(konfiguration: Konfiguration) -> list[int]:
    """Die Lastfälle; eine Lücke in ihrer Nummerierung lehnt auch der Leser ab."""
    nummern = list(konfiguration.lastfaelle)
    if nummern != list(range(1, len(nummern) + 1)):
        raise ValueError(
            f"Die Lastfälle müssen fortlaufend ab 1 nummeriert sein, angegeben sind "
            f"{nummern}. Es fehlt mindestens eine Nummer dazwischen."
        )
    return nummern


def _federwerte(zeile: Zeile, name: str) -> np.ndarray:
    """Die Steifigkeit einer Federzeile; dieselben Regeln wie im Leser der Konfiguration.

    Raises:
        ValueError: bei etwas, das nicht drei endliche Zahlen sind, bei negativen Werten und bei
            lauter Nullen.
    """
    werte = np.asarray(
        [] if zeile.steifigkeit_N_mm is None else zeile.steifigkeit_N_mm, dtype=float
    ).ravel()
    if werte.shape != (3,) or not np.all(np.isfinite(werte)):
        raise ValueError(f"Die Feder '{name}' braucht drei Steifigkeiten (x, y, z) in N/mm.")
    if np.any(werte < 0.0):
        raise ValueError(
            f"Die Federsteifigkeit der Feder '{name}' darf nicht negativ sein. Null heißt: in "
            "dieser Richtung keine Feder."
        )
    if not np.any(werte > 0.0):
        raise ValueError(
            f"Die Feder '{name}' hat in keiner Richtung eine Steifigkeit. Sie braucht "
            "mindestens eine Richtung über null (N/mm); sonst die Zeile löschen."
        )
    return werte


def _richtungen_aus_zeile(zeile: Zeile, name: str) -> tuple[str, ...]:
    """Die gesperrten Richtungen eines Lagers in der Reihenfolge x, y, z.

    Ein Lager nur auf Bohrungen darf stattdessen radial, axial, tangential sperren
    (Bolzenlager); dann in dieser Reihenfolge.

    Raises:
        ValueError: bei einer unbekannten Richtung, keiner einzigen oder beiden Arten gemischt.
    """
    erlaubt = ("x", "y", "z", *BOLZEN_RICHTUNGEN) if zeile.ist_bohrungslager else ("x", "y", "z")
    for r in zeile.richtungen:
        if r in BOLZEN_RICHTUNGEN and r not in erlaubt:
            raise ValueError(
                f"Das Lager '{name}' sperrt '{r}'. Radial, axial und tangential gibt es nur bei "
                "einem Lager, das ausschließlich Bohrungen hält."
            )
        if r not in erlaubt:
            raise ValueError(f"Die Richtung '{r}' im Lager '{name}' gibt es nicht (x, y, z).")
    if not zeile.richtungen:
        raise ValueError(
            f"Das Lager '{name}' sperrt keine Richtung. Es braucht mindestens eine: x, y oder z."
        )
    bolzen = tuple(r for r in BOLZEN_RICHTUNGEN if r in zeile.richtungen)
    if bolzen and len(bolzen) != len(zeile.richtungen):
        raise ValueError(
            f"Das Lager '{name}' mischt x, y, z mit radial, axial, tangential. Ein Lager sperrt "
            "entweder Achsen des Bauteils oder Richtungen zur Bohrungsachse."
        )
    return bolzen or tuple(r for r in ("x", "y", "z") if r in zeile.richtungen)


def _kraft_aus_zeile(zeile: Zeile, name: str) -> KraftAngabe:
    """Eine Kraftzeile in eine `KraftAngabe`; dieselben Regeln wie im Leser der Konfiguration."""
    if zeile.masse_g is not None:
        return _masse_aus_zeile(zeile, name)
    if zeile.lastfall is None or zeile.lastfall < 1:
        raise ValueError(
            f"Die Kraft '{name}' braucht einen Lastfall ab 1, angegeben ist {zeile.lastfall}."
        )
    kraft = np.asarray(zeile.kraft_N, dtype=float)
    if kraft.shape != (3,) or not np.all(np.isfinite(kraft)):
        raise ValueError(f"Die Kraft '{name}' braucht drei endliche Zahlen in N.")
    moment = (
        np.asarray(zeile.quelle.moment_Nmm, dtype=float)
        if zeile.moment_Nmm is None
        else np.asarray(zeile.moment_Nmm, dtype=float)
    )
    if moment.shape != (3,) or not np.all(np.isfinite(moment)):
        raise ValueError(f"Das Moment der Kraft '{name}' braucht drei endliche Zahlen in N mm.")

    druck = zeile.druck_MPa
    if druck is not None:
        if not math.isfinite(druck):
            raise ValueError(f"Der Druck der Kraft '{name}' muss eine endliche Zahl in MPa sein.")
        if druck == 0.0:
            druck = None  # null heißt: kein Druck
    torsion = zeile.torsion_Nmm
    if torsion is not None:
        if not math.isfinite(torsion):
            raise ValueError(f"Die Torsion der Kraft '{name}' muss eine endliche Zahl sein.")
        if torsion == 0.0:
            torsion = None
    angriffspunkt = zeile.angriffspunkt_mm
    if angriffspunkt is not None:
        angriffspunkt = np.asarray(angriffspunkt, dtype=float)
        if angriffspunkt.shape != (3,) or not np.all(np.isfinite(angriffspunkt)):
            raise ValueError(
                f"Der Angriffspunkt der Kraft '{name}' braucht drei endliche Zahlen in mm."
            )

    if druck is not None and np.any(kraft):
        raise ValueError(
            f"Die Last '{name}' hat Kraft und Druck zugleich. Es gilt entweder eine Kraft oder ein "
            "Druck; beides wäre doppelt gemeint."
        )
    if druck is not None and zeile.quelle.verteilung == "bolzenpressung":
        raise ValueError(
            f"Die Last '{name}' verbindet Druck mit einer Bolzenpressung. Für einen "
            "Flächendruck gilt die gleichmäßige Verteilung."
        )
    if len(zeile.quelle.auswahlen) > 1 and (
        torsion is not None or zeile.quelle.verteilung == "bolzenpressung"
    ):
        raise ValueError(
            f"Die Last '{name}' hat {len(zeile.quelle.auswahlen)} Auswahlen und zugleich eine "
            f"{'Torsion' if torsion is not None else 'Bolzenpressung'}. Beides gilt nur für eine "
            "einzelne Bohrung; für mehrere Flächen verteilt sich die Last gleichmäßig nach Fläche."
        )
    if torsion is not None and zeile.quelle.auswahl.art != "zylinder":
        raise ValueError(
            f"Die Last '{name}' hat eine Torsion, die Auswahl ist aber "
            f"'{zeile.quelle.auswahl.art}'. Die Torsion dreht um die Achse einer Bohrung "
            "oder Welle und braucht eine Zylinderauswahl."
        )
    if angriffspunkt is not None and (druck is not None or not np.any(kraft)):
        raise ValueError(
            f"Die Last '{name}' hat einen Angriffspunkt ohne Kraft. Der Angriffspunkt gehört zu "
            "einer Kraft; bei einem Druck oder einem reinen Moment gibt es keinen."
        )
    if not np.any(kraft) and not np.any(moment) and druck is None and torsion is None:
        raise ValueError(
            f"Die Last '{name}' ist null. Ein Lastfall ohne Last verschiebt nichts "
            "und macht den Festigkeitsnachweis wertlos -- lösche die Zeile, wenn sie "
            "nicht mehr gebraucht wird."
        )
    pruefe_verschiebungsrichtung(
        zeile.quelle.verschiebung_richtung,
        zeile.quelle.verschiebung_mm,
        bool(np.any(kraft)) or druck is not None,
        f"Die Last '{name}'",
    )
    neu = replace(
        zeile.quelle,
        name=name,
        lastfall=int(zeile.lastfall),
        kraft_N=kraft,
        moment_Nmm=moment,
        druck_MPa=druck,
        torsion_Nmm=torsion,
        angriffspunkt_mm=angriffspunkt,
        gegenanteil=zeile.gegenanteil,
    )
    pruefe_drehbereich(neu)
    return neu


def _masse_aus_zeile(zeile: Zeile, name: str) -> KraftAngabe:
    masse = float(zeile.masse_g or 0.0)
    if not (math.isfinite(masse) and masse > 0.0):
        raise ValueError(f"Die Punktmasse '{name}' braucht eine Masse größer als null.")
    punkt = np.asarray(
        [] if zeile.angriffspunkt_mm is None else zeile.angriffspunkt_mm, dtype=float
    )
    if punkt.shape != (3,) or not np.all(np.isfinite(punkt)):
        raise ValueError(f"Der Schwerpunkt der Punktmasse '{name}' braucht drei endliche Zahlen.")
    return replace(
        zeile.quelle,
        name=name,
        masse_g=masse,
        angriffspunkt_mm=punkt,
        verbindet_starr=zeile.verbindet_starr,
    )


def _lastfall_ohne_last(konfiguration: Konfiguration, nummer: int) -> bool:
    """Ob in diesem Lastfall nichts wirkt und es auch keine Punktmasse gibt, die er belastet."""
    return nummer not in konfiguration.lastfaelle and not any(
        k.masse_g is not None for k in konfiguration.kraefte
    )


def mit_beschleunigung(
    konfiguration: Konfiguration, alt: str | None, neu: BeschleunigungAngabe | None
) -> Konfiguration:
    """Dieselbe Konfiguration mit einer neuen, geänderten oder entfernten Beschleunigung.

    Args:
        alt: Name der Beschleunigung, die ersetzt oder entfernt wird; `None`: eine neue.
        neu: Die Angabe; `None`: entfernen.

    Raises:
        ValueError: bei einer Angabe, die der Leser ablehnen würde.
    """
    if neu is not None:
        richtung = np.asarray(neu.richtung, dtype=float)
        laenge = float(np.linalg.norm(richtung)) if richtung.shape == (3,) else 0.0
        if not neu.name.strip():
            raise ValueError("Die Beschleunigung braucht einen Namen.")
        if not (math.isfinite(laenge) and laenge > 0.0):
            raise ValueError("Die Richtung der Beschleunigung darf nicht null sein.")
        if not (math.isfinite(neu.wert_g) and neu.wert_g > 0.0):
            raise ValueError("Die Beschleunigung muss größer als null sein.")
        if neu.gegenanteil is not None and not neu.gegenanteil > 0.0:
            raise ValueError("Die Größe in Gegenrichtung muss größer als null sein.")
        neu = replace(neu, name=neu.name.strip(), richtung=richtung / laenge)
    liste = []
    for b in konfiguration.beschleunigungen:
        if b.name != alt:
            liste.append(b)
        elif neu is not None:
            liste.append(neu)
    if alt is None and neu is not None:
        liste.append(neu)
    _pruefe_namen([b.name for b in liste], "Beschleunigungen")
    ergebnis = replace(konfiguration, beschleunigungen=tuple(liste))
    _pruefe_nummern(ergebnis)
    return ergebnis


def mit_frequenzbereich(
    konfiguration: Konfiguration, alt: str | None, neu: Frequenzbereich | None
) -> Konfiguration:
    """Dieselbe Konfiguration mit einem neuen, geänderten oder entfernten Frequenzbereich.

    Raises:
        ValueError: wenn ein anderer Bereich schon so heißt.
    """
    liste = [neu if b.name == alt else b for b in konfiguration.frequenzbereiche]
    if alt is None:
        liste.append(neu)
    fertig = tuple(b for b in liste if b is not None)
    _pruefe_namen([b.name for b in fertig], "Frequenzbereiche")
    return replace(konfiguration, frequenzbereiche=fertig)


def mit_schwerkraft(
    konfiguration: Konfiguration, schwerkraft: SchwerkraftAngabe | None
) -> Konfiguration:
    """Dieselbe Konfiguration mit gesetzter, geänderter oder entfernter Schwerkraft.

    Dieselben Regeln wie im Leser (`_lies_schwerkraft` in `config/lesen.py`): Die Richtung ist
    nicht null und wird normiert, die Beschleunigung ist positiv, der Lastfall hat eine Kraft.

    Raises:
        ValueError: bei einer Angabe, die der Leser ablehnen würde.
    """
    if schwerkraft is None:
        return replace(konfiguration, schwerkraft=None)
    richtung = np.asarray(schwerkraft.richtung, dtype=float)
    laenge = float(np.linalg.norm(richtung)) if richtung.shape == (3,) else 0.0
    if richtung.shape != (3,) or not np.all(np.isfinite(richtung)) or not laenge > 0.0:
        raise ValueError(
            "Die Richtung der Schwerkraft braucht drei endliche Zahlen und darf nicht null sein; "
            "sie sagt, wohin die Schwerkraft zeigt, zum Beispiel (0, 0, -1)."
        )
    g = schwerkraft.beschleunigung_m_s2
    if not (math.isfinite(g) and g > 0.0):
        raise ValueError(
            f"Die Beschleunigung der Schwerkraft muss positiv sein, angegeben ist {g}."
        )
    if schwerkraft.lastfall != ALLE_LASTFAELLE and _lastfall_ohne_last(
        konfiguration, schwerkraft.lastfall
    ):
        raise ValueError(
            f"Die Schwerkraft gehört zu Lastfall {schwerkraft.lastfall}, in dem keine Kraft "
            "angegeben ist. Lastfälle entstehen aus den Kräften; lege dort zuerst eine Kraft an."
        )
    return replace(
        konfiguration,
        schwerkraft=SchwerkraftAngabe(
            lastfall=int(schwerkraft.lastfall),
            richtung=richtung / laenge,
            beschleunigung_m_s2=float(g),
        ),
    )


def mit_drehsymmetrie(
    konfiguration: Konfiguration, angabe: DrehsymmetrieAngabe | None
) -> Konfiguration:
    """Dieselbe Konfiguration mit gesetzter, geänderter oder entfernter Drehsymmetrie.

    Raises:
        ValueError: neben einer Symmetrieebene, wie im Leser.
    """
    if angabe is not None and konfiguration.symmetrie:
        raise ValueError(DREH_ODER_EBENE)
    return replace(konfiguration, drehsymmetrie=angabe)


def mit_fliehkraft(
    konfiguration: Konfiguration, fliehkraft: FliehkraftAngabe | None
) -> Konfiguration:
    """Dieselbe Konfiguration mit gesetzter, geänderter oder entfernter Fliehkraft.

    Dieselben Regeln wie im Leser (`_lies_fliehkraft` in `config/lesen.py`): Die Achse hat einen
    Punkt und eine Richtung ungleich null (wird normiert), die Drehzahl ist positiv, der Lastfall
    hat eine Kraft.

    Raises:
        ValueError: bei einer Angabe, die der Leser ablehnen würde.
    """
    if fliehkraft is None:
        return replace(konfiguration, fliehkraft=None)
    punkt = np.asarray(fliehkraft.achse_punkt_mm, dtype=float)
    richtung = np.asarray(fliehkraft.achse_richtung, dtype=float)
    if punkt.shape != (3,) or not np.all(np.isfinite(punkt)):
        raise ValueError("Der Punkt der Drehachse braucht drei endliche Zahlen (CAD-Koordinaten).")
    laenge = float(np.linalg.norm(richtung)) if richtung.shape == (3,) else 0.0
    if richtung.shape != (3,) or not np.all(np.isfinite(richtung)) or not laenge > 0.0:
        raise ValueError(
            "Die Richtung der Achse braucht drei endliche Zahlen und darf nicht null sein; sie "
            "sagt, in welche Richtung die Drehachse läuft, zum Beispiel (0, 0, 1)."
        )
    n = fliehkraft.drehzahl_U_min
    if not (math.isfinite(n) and n > 0.0):
        raise ValueError(
            f"Die Drehzahl der Fliehkraft muss positiv sein (Umdrehungen je Minute), "
            f"angegeben ist {n}."
        )
    if _lastfall_ohne_last(konfiguration, fliehkraft.lastfall):
        raise ValueError(
            f"Die Fliehkraft gehört zu Lastfall {fliehkraft.lastfall}, in dem keine Kraft "
            "angegeben ist. Lastfälle entstehen aus den Kräften; lege dort zuerst eine Kraft an."
        )
    return replace(
        konfiguration,
        fliehkraft=FliehkraftAngabe(
            lastfall=int(fliehkraft.lastfall),
            achse_punkt_mm=punkt,
            achse_richtung=richtung / laenge,
            drehzahl_U_min=float(n),
        ),
    )


def _pruefe_namen(namen: list[str], was: str) -> None:
    doppelt = sorted({name for name in namen if namen.count(name) > 1})
    if doppelt:
        raise ValueError(
            f"Zwei {was} tragen denselben Namen: {', '.join(doppelt)}. "
            "Die Namen stehen in der Datei und im Bericht; doppelt wäre nicht "
            "zu unterscheiden, welcher gemeint ist."
        )
