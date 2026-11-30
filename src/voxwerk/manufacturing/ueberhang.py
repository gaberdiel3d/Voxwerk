# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ueberhangfilter: aus dem Entwurf wird das, was der Drucker daraus macht.

Konzept, M5: "Stufe zwischen Projektion und Setzen der festen und leeren
Elemente; feste Elemente gehen als gedruckt und stuetzend (xi = 1), leere als
nicht stuetzend (xi = 0) in die Stuetzung ein; Schicht fuer Schicht entlang z;
glattes Maximum der Stuetzelemente, glattes Minimum mit der gewuenschten
Dichte; Bett gilt als gestuetzt; Sensitivitaet rueckwaerts durch die
Schichten."

Die Formulierung ist die von Langelaar (2017), Gleichungen (3), (5) und (6):

    xi_i = smin(x_i, Xi_i)                      je Element der Schicht
    Xi_i = smax(xi_k, k im Stuetzbereich)       aus der Schicht darunter

    smin(x, Xi) = (x + Xi - sqrt((x - Xi)^2 + eps) + sqrt(eps)) / 2
    smax(xi_1..xi_n) = (Summe xi_k^P)^(1/Q),  Q = P + log(n_S) / log(xi_0)

**Die gedruckte Dichte der Schicht darunter geht ein, nicht die gewuenschte.**
Das ist der Kern des Verfahrens: Was nicht gedruckt werden konnte, stuetzt auch
nichts. Daraus folgt die Rekursion ueber die Schichten und die
Rueckwaertsrechnung von oben nach unten.

Drei Entscheidungen, die von der Referenzimplementierung (pyMOTO) abweichen und
in `befunde.md` begruendet sind:

* **Q wird aus der wirklichen Zahl der Stuetzelemente gebildet**, wie es
  Gleichung (6) verlangt. pyMOTO setzt dort `nsampling` ein und summiert ueber
  eine andere Zahl von Beitraegen.
* **Kein Abtasten des Kegelrands.** Die Arbeit kennt es nicht; es zaehlt bei
  45 Grad vier Seitennachbarn doppelt. Der Stuetzbereich besteht aus ganzen
  Elementen, und der Winkel wird dafuer nach unten gerundet -- so steht es auch
  im Konzept.
* **`shift` ist vorgabemaessig null**, die Rechnung also papiergenau. pyMOTO
  braucht ihn als Schutz gegen die Division durch null in Gleichung (14); hier
  wird dieser Fall direkt abgefangen. Der Parameter bleibt einstellbar, damit
  sich die Referenz im Test nachbilden laesst.
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

import numpy as np

from voxwerk.core import Gitter, Zonen
from voxwerk.design.stufen import Entwurfsstufe
from voxwerk.fem.parallel import THREAD_SCHWELLE, THREADS
from voxwerk.manufacturing import bruecke_kerne

# Zahlen, mit denen ein Abstand noch als "auf dem Kegelrand" gilt. Ohne das
# faellt tan(45 Grad) = 0,9999999999999999 knapp unter 1 und der Filter haette
# bei genau 45 Grad nur das Element darunter als Stuetze.
TOLERANZ = 1e-9

# Vorgabewerte der Arbeit, Abschnitt 3: "As default parameters for the smooth
# min/max operators, eps = 1e-4, P = 40 and xi_0 = 0,5 are used."
STRAFEXPONENT = 40.0
XI_0 = 0.5
EPSILON = 1e-4


def darstellbare_winkel(bis_grad: float = 80.0) -> list[float]:
    """Die auf einem Wuerfelgitter ueberhaupt darstellbaren Ueberhangwinkel.

    Eine Stuetze liegt genau eine Schicht tiefer und um ganzzahlige Elemente
    versetzt. Der Winkel zur Druckrichtung ist damit `atan(d)` mit
    `d = sqrt(dx^2 + dy^2)`, und d nimmt nur die Werte 0, 1, sqrt(2), 2,
    sqrt(5), 2*sqrt(2), 3, ... an. Dazwischen gibt es nichts -- das ist die
    Einschraenkung, die Langelaar so beschreibt: "The overhang angle is fixed
    at 45 degrees, although this can be adjusted by changing the element aspect
    ratios."
    """
    if not 0.0 <= bis_grad < 90.0:
        raise ValueError(
            f"Der Winkel muss zwischen 0 und 90 Grad liegen, angegeben ist {bis_grad}."
        )
    grenze = np.tan(np.radians(bis_grad)) + TOLERANZ
    weite = int(np.ceil(grenze))
    abstaende = {
        float(np.hypot(dx, dy))
        for dx in range(-weite, weite + 1)
        for dy in range(-weite, weite + 1)
        if np.hypot(dx, dy) <= grenze
    }
    return [float(np.degrees(np.arctan(d))) for d in sorted(abstaende)]


def wirksamer_winkel(winkel_grad: float) -> float:
    """Der groesste darstellbare Winkel, der den angegebenen nicht ueberschreitet.

    Das Konzept: "Die Engine rundet den eingegebenen Winkel auf den naechsten
    darstellbaren Wert nach unten (sichere Seite)." Nach unten, weil ein zu
    kleiner Winkel hoechstens zu viel Material stehen laesst, ein zu grosser
    aber einen Ueberhang durchliesse, den der Drucker nicht schafft.

    Winkel unter 45 Grad ergeben deshalb 0 Grad: Dann stuetzt nur noch das
    Element direkt darunter, es bleiben nur senkrechte Waende.
    """
    return darstellbare_winkel(winkel_grad)[-1]


def stuetzversaetze(winkel_grad: float) -> np.ndarray:
    """Die Versaetze (dy, dx) des Stuetzbereichs in der Schicht darunter.

    Bei 45 Grad sind das das Element darunter und seine vier Seitennachbarn --
    Langelaar: "the element directly below the element, and the direct
    neighbours thereof", in 3D "a support region of 5 or 9 elements".
    """
    grenze = np.tan(np.radians(wirksamer_winkel(winkel_grad))) + TOLERANZ
    weite = int(np.ceil(grenze))
    versaetze = [
        (dy, dx)
        for dy in range(-weite, weite + 1)
        for dx in range(-weite, weite + 1)
        if np.hypot(dx, dy) <= grenze
    ]
    return np.array(sorted(versaetze), dtype=np.int64)


# Die vier Richtungen in der Schicht, in denen das Konzept Bruecken zulaesst:
# x, y und die beiden Diagonalen. Als (dy, dx), weil die Schicht so indiziert
# ist. Die Gegenrichtungen fehlen mit Absicht -- eine Bruecke hat zwei Enden,
# und (a, b) laeuft ohnehin ueber beide Seiten.
BRUECKENRICHTUNGEN = ((0, 1), (1, 0), (1, 1), (1, -1))

# **Eine Richtung je Brueckenflaeche** (Nutzer, 29.11.2026). Der Slicer legt alle Linien einer
# zusammenhaengenden Brueckenflaeche parallel. Ohne diese Bedingung nimmt jedes Element die
# Richtung, die ihm passt: Die Mitte ist in x ueberbrueckt, die Flanken diagonal, und von unten
# entsteht Schicht fuer Schicht ein Pfeil- oder Trapezabsatz (Fontblock, 28.11.2026). Ein Element
# gilt deshalb nur dann als in d ueberbrueckt, wenn jeder Nachbar quer zu d selbst in d
# ueberbrueckt, von unten gestuetzt (Anker) oder leer ist. Quer heisst: die Nachbarn auf den
# beiden benachbarten parallelen Linien -- bei x und y die zwei seitlichen, bei den Diagonalen
# alle vier Kantennachbarn (die Diagonalen y - x = c +- 1 laufen durch sie).
QUERNACHBARN = {
    (0, 1): ((1, 0), (-1, 0)),
    (1, 0): ((0, 1), (0, -1)),
    (1, 1): ((0, 1), (0, -1), (1, 0), (-1, 0)),
    (1, -1): ((0, 1), (0, -1), (1, 0), (-1, 0)),
}

RICHTUNG_BETA = 16.0
"""Steilheit der Schärfung in der Erosion "eine Richtung je Brückenfläche" (`_quer`). [A] --
gewählt; am Fontblock (29.11.2026) bleiben damit saubere Brücken in x und y stehen, die
Flanken um die Ecke fallen weg."""

RICHTUNG_RUNDEN_JE_LAENGE = 2.0
"""Runden der Erosion je Brückenlänge in Voxeln. Eine Fläche, die quer breiter ist als
Runden, wird nicht ganz durchlaufen. [A] -- am Fontblock: 16 Runden 1.924, 32 Runden 1.973
direkt wegfallende Zellen; der Rest ändert sich kaum."""

RICHTUNG_STAERKE = 1.0
"""Wie stark ein störender Quernachbar die Richtung nimmt (`_quer`): D = Stärke * (1 - H(E)) *
H(1 - Anker) * H(Brücke). 1 ist die volle Bedingung (eine gemischte Fläche fällt ganz aus);
kleiner lässt einer gemischten Fläche einen Teil. Eingeführt am 30.11.2026 als Messgröße, weil
die volle Bedingung am Fontblock je nach Rundung bei 60 bis 127 N*mm endete. [A]"""

EINE_RICHTUNG = True
"""Ob die Läufe die Bedingung "eine Richtung je Brückenfläche" verwenden (`QUERNACHBARN`).
`Ueberhangfilter` selbst setzt sie nur auf ausdrueckliche Angabe (`eine_richtung`)."""


def _brueckenpaare(laenge_mm: float, h_mm: float) -> tuple[tuple[int, int, int, int], ...]:
    """Alle (dy, dx, a, b), die in die Brueckenlaenge passen.

    Konzept: "Fuer jede der vier Richtungen d in der Schicht und alle
    Abstandspaare a, b >= 1 mit (a + b) * |d| * h <= L". Gemessen wird also von
    **Ankermitte zu Ankermitte**; frei haengen a + b - 1 Elemente.

    Bei `laenge_mm = 0` kommt eine leere Liste heraus, und der Brueckenterm
    entfaellt damit vollstaendig -- so verlangt es das Konzept, und so bleibt
    der Filter genau der von Langelaar.
    """
    if laenge_mm <= 0.0:
        return ()
    paare: list[tuple[int, int, int, int]] = []
    for dy, dx in BRUECKENRICHTUNGEN:
        je_schritt = math.hypot(dy, dx) * h_mm
        schritte = int(laenge_mm / je_schritt + 1e-9)
        for ganz in range(2, schritte + 1):
            paare.extend((dy, dx, a, ganz - a) for a in range(1, ganz))
    return tuple(paare)


ZONENSTUETZE_TOLERANZ = 1e-3
"""Wie groß das mittlere quadrierte Stützdefizit der Zonen-Unterseiten im Modus „Ohne Stützen“
höchstens sein darf (Nebenbedingung für MMA, `Ueberhangfilter.zonenstuetze`). 1e-3 entspricht
einem mittleren Defizit von etwa 3 % der Stütze, die der volle Entwurfsraum gäbe. [A] -- gewählt,
am Fontblock geprüft (siehe Arbeitsstand vom 27.11.2026)."""

ZONENSTUETZE_UNTERSEITE = 0.5
"""Ein Zonenelement ist Unterseite, wenn die Zone allein es mit weniger als 0,5 stützt. Gemessen
(27.11.2026, 45°, fünf Stützversätze): Das glatte Maximum gibt 1,0, sobald **eine** Stütze voll da
ist, 1,044 bei allen fünf, und nahe 0 ohne. Liegt unter einem Zonenelement irgendwo Zone, trägt
die Zone es selbst (ihr Inneres, ihre Ränder); nur wo gar keine liegt, ist es Unterseite."""


GROESSTE_GANZE_POTENZ = 64
"""Bis zu welchem Exponenten `_hoch` durch Multiplikation rechnet."""


def _hoch(basis: np.ndarray, exponent: float) -> np.ndarray:
    """`basis ** exponent`, bei kleinen ganzzahligen Exponenten durch Multiplikation.

    **Warum.** Der Rueckwaertsweg ist bei feinem Netz der groesste Posten
    einer Iteration. Er bildet je Schicht und je Ankerpaar Potenzen mit
    Exponent 39 -- ueber Feldern von nur 4.131 Zellen (eine Schicht des Bauteils
    aus `examples` bei 1 mm). Gemessen:

        Zellen    x**39.0     binaere Exponentiation
         4.131     68,7 us         18,0 us   (3,8x)
       400.000   6983,6 us       5770,0 us   (1,2x)

    Bei Schicht-grossen Feldern entscheidet die Rechenzeit von `pow`, bei
    grossen die Speicherbandbreite -- und der Filter arbeitet schichtweise.

    **Nicht bitgleich zu `pow`**: hoechstens 3e-15 relativ, ein paar
    Einheiten der letzten Stelle. Anders als bei der verworfenen Praefixsumme
    gibt es keine Ausloeschung; ein Produkt wachsender Zweierpotenzen
    verstaerkt Rundungsfehler nur linear in der Zahl der Multiplikationen.
    **Deshalb wird es nur in den Ableitungen benutzt.** Die Vorwaertsrechnung
    bleibt bei `**`, weil ihre Werte alle anderen sehen.

    Vorzeichen und Unterlauf verhalten sich wie bei `pow`: Eine ungerade
    Potenz behaelt das Vorzeichen der Basis, und `1e-10 ** 39` wird null,
    nicht NaN. Die Eingabe wird nie veraendert, und das Ergebnis ist immer
    ein neues Feld.

    Ausserhalb von 2 bis `GROESSTE_GANZE_POTENZ` und bei nicht ganzen
    Exponenten rechnet `pow`. Der Algorithmus steht in `_hoch_mehrere`.
    """
    return _hoch_mehrere(basis, (exponent,))[0]


def _hoch_mehrere(
    basis: np.ndarray, exponenten: Sequence[float], puffer: Sequence[np.ndarray] = ()
) -> list[np.ndarray]:
    """`[_hoch(basis, e) for e in exponenten]`, die Quadratkette nur einmal.

    Binaere Exponentiation: Quadrate `u, u^2, u^4, ...`, dann die gesetzten
    Bits des Exponenten **von unten nach oben** aufmultipliziert. Die Quadrate
    haengen nicht vom Exponenten ab; sie entstehen hier einmal fuer alle, die
    Aufmultiplikation laeuft je Exponent in derselben Reihenfolge wie bisher in
    `_hoch`. Jedes Ergebnis ist damit **bitgleich** zum einzelnen Aufruf
    (gleiche Operanden, gleiche Reihenfolge, IEEE-Rundung je Multiplikation).

    **Warum.** Der Rueckwaertsweg der Bruecke braucht je Term `u^P` (fuer die
    Normierung) und `u^(P-1)` (als Gewicht). Bei P = 40 teilen sich beide die
    Quadrate bis `u^32`; getrennt gerechnet waren das 24,5 % der Brueckenzeit
    (Profil vom 03.11.2026, `docs/arbeitsstand.md`).

    **Nicht** `u^P = u^(P-1) * u`: mathematisch gleich, aber eine andere
    Rundung (Fassung B im Spike `bruecke_buendeln`, nicht bitgleich).

    Exponenten ausserhalb von 2 bis `GROESSTE_GANZE_POTENZ` oder nicht ganze
    gehen je fuer sich ueber `pow`. Jedes Ergebnis ist ein eigenes Feld, nie die
    Eingabe, und auch gleiche Exponenten geben getrennte Felder.

    **Puffer** (seit 14.11.2026). Ohne `puffer` ist jedes Ergebnis ein neu
    angelegtes Feld. Mit `puffer` -- Felder von der Form der Basis, die die
    aufrufende Stelle wiederverwendet -- landen erst die Quadrate, dann die
    Ergebnisse der ganzen Exponenten der Reihe nach darin; fehlen welche,
    werden sie angelegt. Die Ergebnisse sind dann diese Puffer und gelten nur
    bis zu deren naechster Benutzung. Nicht ganze Exponenten (`pow`) geben
    immer ein neues Feld. Gerechnet wird mit `out=` an Ort und Stelle: dieselben
    Operanden in derselben Reihenfolge, also **bitgleich** zur Fassung ohne.
    Warum: Im Rueckwaertsweg der Bruecke kostet das Anlegen der vielen
    mittelgrossen Zwischenfelder viel (Mikromessung 14.11.2026, Stapel
    11 x 22 x 62: 76 bis 195 us gegen 31 us mit Puffern). Im Filter selbst
    brachten die Puffer allein am Winkel bei 1 mm nur etwa 6 %; der Anteil
    bei grossen Schichten ist nicht getrennt gemessen (siehe
    `docs/arbeitsstand.md`).
    """
    ganze: list[int | None] = []
    for exponent in exponenten:
        n = int(exponent)
        ganze.append(n if n == exponent and 2 <= n <= GROESSTE_GANZE_POTENZ else None)
    hoechster = max((n for n in ganze if n is not None), default=1)
    zahl_quadrate = hoechster.bit_length() - 1
    felder = [
        puffer[i] if i < len(puffer) else np.empty_like(basis)
        for i in range(zahl_quadrate + len(exponenten))
    ]

    quadrate = [basis]
    for i in range(zahl_quadrate):
        quadrate.append(np.multiply(quadrate[-1], quadrate[-1], out=felder[i]))

    aus: list[np.ndarray] = []
    for exponent, n, ziel in zip(exponenten, ganze, felder[zahl_quadrate:], strict=True):
        if n is None:
            # `**` und nicht `np.power(..., out=)`: NumPy rechnet einige
            # Exponenten (etwa 0,5 und 2) in `**` ueber eigene Wege.
            aus.append(basis**exponent)
            continue
        erster = None
        ergebnis = None
        stelle = 0
        while n:
            if n & 1:
                if erster is None:
                    erster = quadrate[stelle]
                elif ergebnis is None:
                    ergebnis = np.multiply(erster, quadrate[stelle], out=ziel)
                else:
                    np.multiply(ergebnis, quadrate[stelle], out=ergebnis)
            n >>= 1
            stelle += 1
        # Eine reine Zweierpotenz ist ein Quadrat der Kette; sie bekommt ihr
        # eigenes Feld, damit kein Ergebnis ein anderes oder die Kette teilt.
        if ergebnis is None:
            ergebnis = ziel
            np.copyto(ergebnis, erster)
        aus.append(ergebnis)
    return aus


def _ausschnitt(ny: int, nx: int, dy: int, dx: int) -> tuple[slice, slice, slice, slice] | None:
    """Die Bereiche, in denen `aus[y, x] = feld[y + dy, x + dx]` im Gitter liegt.

    Zurueck kommen `(y, x)` auf der Seite von `aus` und `(y + dy, x + dx)` auf
    der Seite von `feld`; `None`, wenn die Verschiebung ganz hinausfuehrt.
    """
    ya, yb = max(0, -dy), min(ny, ny - dy)
    xa, xb = max(0, -dx), min(nx, nx - dx)
    if ya >= yb or xa >= xb:
        return None
    return slice(ya, yb), slice(xa, xb), slice(ya + dy, yb + dy), slice(xa + dx, xb + dx)


def _versetzt(feld: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """`aus[y, x] = feld[y + dy, x + dx]`, ausserhalb des Gitters null.

    Null ausserhalb ist richtig und nicht nur bequem: Dort liegt kein Material,
    das stuetzen koennte. Langelaar laesst am Rand die fehlenden Elemente aus
    der Maximumsbildung weg -- und ein Beitrag 0^P ist genau das.
    """
    aus = np.zeros_like(feld)
    bereich = _ausschnitt(*feld.shape, dy, dx)
    if bereich is not None:
        y, x, y_v, x_v = bereich
        aus[y, x] = feld[y_v, x_v]
    return aus


def _versetzt_zurueck(wert: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """Die Adjungierte von `_versetzt`: streut zurueck, wo eingesammelt wurde."""
    aus = np.zeros_like(wert)
    bereich = _ausschnitt(*wert.shape, dy, dx)
    if bereich is not None:
        y, x, y_v, x_v = bereich
        aus[y_v, x_v] = wert[y, x]
    return aus


def _produkt_zurueck_dazu(
    ziel: np.ndarray, faktor: np.ndarray, gewicht: np.ndarray, dy: int, dx: int
) -> None:
    """`ziel += _versetzt_zurueck(faktor * gewicht, dy, dx)` auf den letzten zwei Achsen.

    `ziel` und `faktor` duerfen vorn eine Achse der Adjungierten tragen,
    `gewicht` ist ein Schichtfeld. Gerechnet wird nur auf dem Ausschnitt:
    Ausserhalb kaeme `+ 0.0` dazu, das hoechstens `-0.0` zu `+0.0` macht
    (`np.array_equal` wertet beide gleich). Innen sind Produkt und Summe
    elementweise dieselben wie mit vollem Feld, also bitgleich.
    """
    bereich = _ausschnitt(*gewicht.shape, dy, dx)
    if bereich is not None:
        y, x, y_v, x_v = bereich
        ziel[..., y_v, x_v] += faktor[..., y, x] * gewicht[y, x]


def _produkt(felder: Sequence[np.ndarray]) -> np.ndarray | float:
    """Das elementweise Produkt einer Liste von Feldern (leere Liste: 1)."""
    ergebnis: np.ndarray | float = 1.0
    for feld in felder:
        ergebnis = ergebnis * feld
    return ergebnis


def _rahmen_von(maske: np.ndarray) -> tuple[slice, slice] | None:
    """Das kleinste Rechteck, das alle wahren Zellen einer Schichtmaske enthaelt.

    `None`, wenn keine Zelle wahr ist.
    """
    zeilen = np.flatnonzero(maske.any(axis=1))
    if zeilen.size == 0:
        return None
    spalten = np.flatnonzero(maske.any(axis=0))
    return slice(int(zeilen[0]), int(zeilen[-1]) + 1), slice(int(spalten[0]), int(spalten[-1]) + 1)


def unerreichbare_elemente(
    gitter: Gitter, im_koerper: np.ndarray, winkel_grad: float
) -> np.ndarray:
    """Welche Elemente des Bauteils vom Bett aus **nie** gestuetzt werden koennen.

    Gerechnet wird auf dem **vollen** Entwurfsraum, also auf dem Bauteil, wie es
    aus dem CAD kommt. Was schon dann keine Stuetze unter sich hat, kann auch
    keine bekommen: Mehr Material als den ganzen Entwurfsraum kann die
    Optimierung nicht aufbringen. Das Ergebnis ist damit eine Eigenschaft von
    Geometrie und Bauteillage -- es steht vor dem Lauf fest und braucht keinen.

    **Wozu das gut ist.** Eine geschuetzte Zone ist eine Vorgabe des Nutzers,
    und der Optimierer kann daran nichts aendern. Schwebt sie in der gewaehlten
    Lage, dann ist die Aufgabe in diesem Punkt unerfuellbar -- und das soll der
    Nutzer vorher erfahren und nicht nach einer halben Stunde Rechnen. Am
    Testteil war genau das der Fall: In der Lage "hochkant" schwebt der untere
    Rand des oberen Schraubenlochs, und gemerkt hat es erst die Netzpruefung
    nach 27 Minuten (siehe `befunde.md`, "Eine schwebende geschuetzte Zone
    verankerte eine Bruecke").

    Der Stuetzbereich kommt aus `stuetzversaetze` und ist damit derselbe, mit
    dem der Filter rechnet -- einschliesslich der Rundung des Winkels auf einen
    darstellbaren Wert. Eine eigene Nachbildung waere eine zweite Wahrheit.

    Args:
        gitter: Das Voxelgitter.
        im_koerper: Boolesche Maske der Elemente im Entwurfsraum, Form (nel,)
            oder (nelz, nely, nelx).
        winkel_grad: Der Ueberhangwinkel, von der Druckrichtung gemessen.

    Returns:
        Boolesche Maske der Form (nel,): `True` fuer Elemente, die im Koerper
        liegen und vom Bett aus nicht gestuetzt werden koennen. Leere Elemente
        sind immer `False` -- dort ist nichts zu stuetzen.
    """
    form = (gitter.nelz, gitter.nely, gitter.nelx)
    koerper = np.asarray(im_koerper, dtype=bool)
    if koerper.shape == (gitter.nel,):
        koerper = koerper.reshape(form)
    elif koerper.shape != form:
        raise ValueError(
            f"Die Maske muss die Form ({gitter.nel},) oder {form} haben, "
            f"angegeben ist {koerper.shape}."
        )

    versaetze = stuetzversaetze(winkel_grad)
    erreichbar = np.zeros(form, dtype=bool)

    # Die unterste Schicht mit Material liegt auf dem Bett und ist getragen --
    # dieselbe Festlegung wie `Ueberhangfilter.bettschicht`.
    mit_material = koerper.reshape(form[0], -1).any(axis=1)
    if not mit_material.any():
        return np.zeros(gitter.nel, dtype=bool)
    bett = int(np.argmax(mit_material))
    erreichbar[bett] = koerper[bett]

    for schicht in range(bett + 1, form[0]):
        getragen = np.zeros(form[1:], dtype=bool)
        for dy, dx in versaetze:
            getragen |= _versetzt(erreichbar[schicht - 1], int(dy), int(dx))
        erreichbar[schicht] = koerper[schicht] & getragen

    return (koerper & ~erreichbar).reshape(gitter.nel)


class Kandidat(NamedTuple):
    """Ein Ankerpaar und was die Rueckwaertsrechnung davon braucht.

    `terme` sind die `1 - Wert` der ganzen Spanne, in der Reihenfolge, in der
    die Summe gebildet wurde. Die Rueckwaertsrechnung braucht sie, weil ihr
    groesster die Normierung festlegt -- siehe `_normierter_anteil`. Gespeichert
    wird ein Kandidat trotzdem nicht: Er lebt nur innerhalb einer
    Schleifenrunde.
    """

    wert: np.ndarray
    q: float
    terme: list[np.ndarray]
    wurzel: np.ndarray
    """`(Summe der (1 - Wert)^P)^(1/q)`, also `1 - wert` vor dem Abschneiden."""


class Brueckenvorrat(NamedTuple):
    """Die verschobenen Felder **einer** Brueckenrichtung, je einmal gerechnet.

    `_brueckenkandidat` baute sie bis zum 25.10.2026 fuer jedes Ankerpaar
    neu auf: `2 + (a + b - 1)` Verschiebungen, jede mit der Potenz `**P`.
    Ueber alle Paare sind das rund `S^3 / 6` Feldoperationen je Richtung und
    Schicht, mit `S = L / h`. Verschiedene Felder gibt es aber nur `2S - 1`.

    Bei 1 mm Voxelkante und 10 mm Brueckenlaenge kostete eine Schicht
    deshalb 93,12 ms; mit dem Vorrat sind es 46,79 ms, und das Ergebnis ist
    **bitgleich** -- die Summen entstehen in derselben Reihenfolge wie
    vorher, es wird nur nicht mehr hundertfach dasselbe gerechnet.

    Gehalten werden beide Formen: `1 - Wert` braucht die
    Rueckwaertsrechnung fuer die Normierung, `(1 - Wert)^P` der
    Vorwaertslauf fuer die Summe.
    """

    anker: dict[int, np.ndarray]
    anker_p: dict[int, np.ndarray]
    rho: dict[int, np.ndarray]
    rho_p: dict[int, np.ndarray]
    rho_stapel: np.ndarray
    """Dieselben Felder wie `rho`, als Stapel ab dem kleinsten Versatz `-(a_max - 1)`;
    `rho[v]` ist eine Ansicht darauf. Die Spanne eines Paares ist darin ein Block."""


class Durchlauf(NamedTuple):
    """Was ein Schichtdurchlauf hinterlaesst.

    Die Rueckwaertsrechnung braucht dieselben Zwischenwerte, die der
    Vorwaertslauf erzeugt hat; ein zweites Mal rechnen waere Verschwendung und
    eine Fehlerquelle. Die Brueckenkandidaten selbst stehen bewusst **nicht**
    darin: Bei vier Richtungen und (L/h)^2 Paaren waeren das Hunderte Felder je
    Schicht. Sie werden rueckwaerts aus `anker` und der Dichte neu gerechnet.
    """

    xi: np.ndarray
    gross_xis: list[np.ndarray | None]
    anker: list[np.ndarray | None]
    bruecken: list[np.ndarray | None]
    traeger: list[np.ndarray | None]
    richtungen: list[np.ndarray | None] | None = None
    """Nur mit `eine_richtung`: je Schicht der Brückenterm je Richtung, Form (G, ny, nx), vor
    der Bedingung an die Quernachbarn."""
    quer: list[Quer | None] | None = None
    """Nur mit `eine_richtung`: je Schicht die Erosion (`_quer`), damit der Rueckwaertsgang sie
    nicht neu rechnet (Durchsicht 29.11.2026: 1,0 s je Rueckwaertsgang am Fontblock)."""


class Brueckengewichte(NamedTuple):
    """Was die Rueckwaertsrechnung einer Schicht vom Brueckenterm braucht, ohne die Adjungierten.

    `vor` und `gemeinsam_gross` gehoeren zum aeusseren glatten Minimum; `anker` und `x` sind die
    Gewichte je Verschiebung `(sy, sx)` (Ziel: Anker bzw. Dichte), in der Reihenfolge des
    Zurueckstreuens. Sie haengen nur am Vorwaertslauf, je Schicht unabhaengig von den anderen.
    """

    vor: np.ndarray
    gemeinsam_gross: np.ndarray
    anker: dict[tuple[int, ...], np.ndarray]
    x: dict[tuple[int, ...], np.ndarray]
    """Mit `eine_richtung` ist der Schluessel `(g, sy, sx)` und das Gewicht die Ableitung des
    Brueckenterms der Richtung g (nicht des Traegers) nach dem Term."""
    richtung_vor: np.ndarray | None = None
    """Nur mit `eine_richtung`: `d traeger / d B'_g` ohne die Adjungierte, Form (G, ny, nx)."""
    quer: Quer | None = None
    """Nur mit `eine_richtung`: die Erosion der Schicht, einmal gerechnet (`_quer`)."""


class Quer(NamedTuple):
    """Zwischenwerte der Bedingung "eine Richtung je Brueckenflaeche" (`Ueberhangfilter._quer`)."""

    gesamt: np.ndarray
    """`(Summe_g B_g^P)^(1/P)` -- ob eine Zelle in irgendeiner Richtung ueberbrueckt ist."""
    frei: np.ndarray
    """`H(1 - Anker) * H(gesamt)`: ueberbrueckt und nicht von unten gestuetzt."""
    stufen: list[np.ndarray] | np.ndarray
    """`E^0 = B` bis zum Fixpunkt, je Form (G, ny, nx). Runde k rechnet mit `stufe(k)`."""
    faktoren: list[list[list[np.ndarray]]] | None
    """Nur NumPy-Weg: je Runde k und Richtung g die Faktoren `c_o = 1 - D_g(p + o)`."""

    @property
    def fixpunkt(self) -> int:
        """Ab dieser Stufe wiederholt sich die Erosion bitgleich (sonst die Rundenzahl K)."""
        return len(self.stufen) - 1

    def stufe(self, k: int) -> int:
        """Der Index der Stufe, mit der Runde k rechnet: k, ab dem Fixpunkt der Fixpunkt."""
        return min(k, self.fixpunkt)


class Ueberhangfilter(Entwurfsstufe):
    """Macht aus der gewuenschten Dichte die gedruckte.

    Die Stufe arbeitet wie die anderen auf dem Vektor der aktiven Elemente und
    streut intern in das Gitter `(nelz, nely, nelx)`. Die Druckrichtung ist z,
    also die erste Achse dieses Feldes.

    Auf dem Bett liegt `bettschicht` -- die unterste Schicht mit
    Entwurfsraum, nicht zwangslaeufig die Nullte. Warum das zu unterscheiden
    ist, steht im Konstruktor.
    """

    def __init__(
        self,
        gitter: Gitter,
        zonen: Zonen,
        winkel_grad: float = 45.0,
        p: float = STRAFEXPONENT,
        xi_0: float = XI_0,
        eps: float = EPSILON,
        shift: float = 0.0,
        bett_als_schicht: bool = False,
        bruecken_laenge_mm: float = 0.0,
        n_stuetzen: int | None = None,
        lastschutz: np.ndarray | Sequence[int] | None = None,
        kern: str = "automatisch",
        eine_richtung: bool = False,
        richtung_staerke: float | None = None,
    ):
        staerke = RICHTUNG_STAERKE if richtung_staerke is None else float(richtung_staerke)
        if not 0.0 < staerke <= 1.0:
            raise ValueError(
                f"Die Stärke der Bedingung 'eine Richtung je Brückenfläche' muss größer als 0 "
                f"und höchstens 1 sein, angegeben ist {staerke}. 1 ist die volle Bedingung; "
                "wer sie nicht will, schaltet 'eine_richtung' ab."
            )
        if zonen.nel != gitter.nel:
            raise ValueError(
                f"Die Zonen beschreiben {zonen.nel} Elemente, das Gitter hat {gitter.nel}."
            )
        if not 0.0 <= winkel_grad < 90.0:
            raise ValueError(
                f"Der Überhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist "
                f"{winkel_grad}. Ab 90 Grad wäre jede Lage gestützt und der Filter wirkungslos."
            )
        if not 0.0 < xi_0 < 1.0:
            raise ValueError(
                f"xi_0 muss zwischen 0 und 1 liegen, angegeben ist {xi_0}. Bei 1 wäre "
                "log(xi_0) null und Q nicht definiert."
            )
        if p <= 1.0:
            raise ValueError(f"Der Strafexponent P muss größer als 1 sein, angegeben ist {p}.")
        if eps < 0.0 or shift < 0.0:
            raise ValueError("eps und shift dürfen nicht negativ sein.")
        if bruecken_laenge_mm < 0.0:
            raise ValueError(
                f"Die Brückenlänge darf nicht negativ sein, angegeben ist "
                f"{bruecken_laenge_mm}. Null heißt: keine Brücken, der Filter ist dann "
                "genau der von Langelaar."
            )

        self.gitter = gitter
        self.zonen = zonen
        self.winkel_grad = float(winkel_grad)
        self.wirksamer_winkel_grad = wirksamer_winkel(winkel_grad)
        self.stuetzversaetze = stuetzversaetze(winkel_grad)
        self.p = float(p)
        self.xi_0 = float(xi_0)
        self.eps = float(eps)
        self.shift = float(shift)
        # Nur fuer den Vergleich mit der Referenz. Die Arbeit ist hier
        # eindeutig: "At the first layer, we define xi_1 = s_1 = x_1", die
        # unterste Schicht geht also unveraendert durch. pyMOTO legt
        # stattdessen eine gedachte Schicht der Dichte 1 unter das Bauteil und
        # wendet auch dort das glatte Minimum an -- was genau den
        # Ueberschwinger sqrt(eps)/2 erzeugt, den die Arbeit an dieser Stelle
        # vermeidet.
        self.bett_als_schicht = bool(bett_als_schicht)

        # Gleichung (6): Q so, dass das glatte Maximum bei xi_0 exakt ist.
        #
        # "Exakt" gilt aber nur, wenn wirklich `n_s` Stuetzen beitragen. In
        # einer Scheibe von **einem** Element Dicke liegen nur drei der fuenf
        # Versaetze im Gebiet, und dann bricht ein graues Feld zusammen:
        # gemessen 0,108 nach 60 Schichten und 0,029 nach 180, statt 0,5 zu
        # bleiben. Langelaar nennt den Randeffekt und laesst ihn liegen -- in
        # seinen Gebieten ist der Rand ein kleiner Anteil, in einer Scheibe
        # ist **jedes** Element Rand. pyMOTO rechnet Q genauso aus einer
        # nominellen Zahl; es ist also eine Eigenschaft des veroeffentlichten
        # Verfahrens und keine Abweichung von uns.
        #
        # `n_stuetzen` sagt der Eichung, wie viele Stuetzen wirklich
        # beitragen. Es aendert die **Schablone nicht** -- nur die Zahl, mit
        # der Q gerechnet wird. Gebraucht wird es, um Langelaars ebene
        # Rechnungen nachzustellen (dort sind es drei).
        if n_stuetzen is None:
            n_s = len(self.stuetzversaetze)
        elif isinstance(n_stuetzen, bool) or not isinstance(n_stuetzen, int | np.integer):
            raise ValueError(
                f"Die Zahl der wirksamen Stützen muss eine ganze Zahl sein, angegeben ist "
                f"{n_stuetzen!r}."
            )
        elif n_stuetzen < 1:
            raise ValueError(
                f"Die Zahl der wirksamen Stützen muss mindestens eins sein, angegeben ist "
                f"{n_stuetzen}. Bei null wäre log(0) nicht definiert."
            )
        else:
            n_s = int(n_stuetzen)
        self.n_stuetzen = n_s
        """Zahl der Stützen, auf die Q geeicht ist -- nicht zwangsläufig die Schablone."""
        self.q = self.p + np.log(n_s) / np.log(self.xi_0)
        self.backshift = (
            n_s ** (1.0 / self.q) * self.shift ** (self.p / self.q) * 0.95
            if self.shift > 0.0
            else 0.0
        )

        self.bruecken_laenge_mm = float(bruecken_laenge_mm)
        # Der letzte Durchlauf samt der Stelle, an der er gilt. Siehe
        # `_lauf_zu`.
        self._gemerkt: tuple[np.ndarray, np.ndarray, Durchlauf] | None = None
        self._zonenbezug_gemerkt: tuple[np.ndarray, np.ndarray] | None = None
        # Welcher Kern den Brueckenterm rechnet (`bruecke_kerne`): "numba" oder "numpy".
        # "automatisch" nimmt Numba, wenn es installiert ist. Danach nur noch aenderbar, um
        # beide Wege zu vergleichen (Tests, Messungen).
        self.kern = bruecke_kerne.waehle_kern(kern)
        self._kerndaten_cache: dict | None = None
        self.brueckenpaare = _brueckenpaare(self.bruecken_laenge_mm, gitter.h_mm)
        self._q_paare = {
            (a, b): self.p + np.log(a + b + 1) / np.log(self.xi_0)
            for _, _, a, b in self.brueckenpaare
        }
        # Nach Richtung gruppiert, damit sich die Paare einer Richtung einen
        # Vorrat verschobener Felder teilen koennen (siehe `Brueckenvorrat`).
        # Je Eintrag: die Richtung, die groesste Ankerweite nach links und
        # nach rechts, und die Paare selbst.
        gruppen: dict[tuple[int, int], list[tuple[int, int]]] = {}
        for dy, dx, a, b in self.brueckenpaare:
            gruppen.setdefault((dy, dx), []).append((a, b))
        self._brueckengruppen = tuple(
            (
                richtung,
                max(a for a, _ in paare),
                max(b for _, b in paare),
                tuple(paare),
            )
            for richtung, paare in gruppen.items()
        )
        # Eine Richtung je Brueckenflaeche (`QUERNACHBARN`). Ohne Brueckenpaare wirkungslos.
        self.eine_richtung = bool(eine_richtung)
        self.richtung_staerke = staerke
        """Anteil, den ein störender Quernachbar nimmt (`RICHTUNG_STAERKE`)."""
        # Runden der Erosion (`_quer`): so viele, wie eine Brueckenflaeche quer breit sein kann,
        # gemessen in Brueckenlaengen (`RICHTUNG_RUNDEN_JE_LAENGE`), mindestens eine.
        self.richtung_runden = max(
            1, math.ceil(RICHTUNG_RUNDEN_JE_LAENGE * self.bruecken_laenge_mm / gitter.h_mm)
        )
        # Fuer den Numba-Kern: Versaetze der Quernachbarn je Richtung, (G, 4, 2), und ihre Zahl.
        self._quer_versatz = np.zeros((max(len(self._brueckengruppen), 1), 4, 2), dtype=np.int64)
        self._quer_zahl = np.zeros(max(len(self._brueckengruppen), 1), dtype=np.int64)
        for g, (richtung, *_rest) in enumerate(self._brueckengruppen):
            versaetze = QUERNACHBARN[richtung]
            self._quer_versatz[g, : len(versaetze)] = versaetze
            self._quer_zahl[g] = len(versaetze)

        self._form = (gitter.nelz, gitter.nely, gitter.nelx)
        self._fest = zonen.fest.reshape(self._form)
        self._leer = zonen.leer.reshape(self._form)

        # Welche Gitterschicht auf dem Bett liegt -- **nicht** zwangslaeufig
        # Schicht 0. `baue_gitter` legt rings um das Bauteil eine Randlage,
        # auch darunter, und die ist vollstaendig leer. Schicht 0 als Bett zu
        # nehmen hiesse dann, das Bauteil schwebe eine Voxellage ueber der
        # Druckplatte: Die unterste echte Schicht bekaeme eine Stuetzschicht
        # aus Nullen, `smin(rho, 0)` ergaebe sqrt(eps)/2, und alles darueber
        # erbte diesen Rest. Genau so hat der Filter es behandelt, und
        # gemessen am Testteil des Nutzers blieben von 40 Prozent
        # Zielvolumen 7 uebrig (siehe `befunde.md`, 11.10.2026).
        #
        # Gesucht ist die unterste Schicht, die **Entwurfsraum** enthaelt.
        # Nicht "die unterste Schicht mit Material": Eine ganz leere Schicht
        # **innerhalb** des Bauteils ist eine echte Luecke, und was darueber
        # liegt, schwebt wirklich -- das soll der Filter weiter sehen.
        entwurfsraum = ~self._leer.reshape(self._form[0], -1).all(axis=1)
        self.bettschicht = int(np.argmax(entwurfsraum)) if entwurfsraum.any() else 0

        self.lastschutz = self._pruefe_lastschutz(lastschutz)
        """Elemente (Gitternummern), deren Ausgang die Eingangsdichte ist -- siehe dort."""
        # Dieselben Elemente als Stelle im Vektor der aktiven Elemente.
        self._lastschutz_aktiv = np.searchsorted(np.flatnonzero(zonen.aktiv), self.lastschutz)

    def _pruefe_lastschutz(self, lastschutz: np.ndarray | Sequence[int] | None) -> np.ndarray:
        """Die Elemente, die vom Filter ausgenommen sind (Schutz der Lasteinleitung).

        **Warum.** Am Beispielbauteil setzte der Filter bei h = 1,5 und 1,75 mm
        die unterste Elementzeile ueber einem Hohlraum neben den Lastknoten auf
        den Rest 0,004975; die Last lief dann ueber Elemente mit Steifigkeit
        rund 1e-7, c des Volldesigns 2.732 statt rund 5,3 (`arbeitsstand.md`,
        04.11.2026). Entscheidung des Nutzers vom 06.11.2026: Die Elemente an
        den Lastknoten werden ausgenommen.

        **Was das heisst.** Fuer ein Element e dieser Menge gilt am Ausgang
        `xi_aus[e] = rho[e]`, also kein Ueberhangabzug; die Ableitung ist dort
        die Eins. Der Schichtdurchlauf bleibt **unveraendert**: Die Elemente
        darueber und daneben sehen weiter die gefilterte Dichte von e als
        Stuetze und als Anker. Geschuetzt wird nur die Lasteinleitung selbst,
        nicht das, was auf ihr gedruckt wuerde -- ein schwebendes geschuetztes
        Element stuetzt nichts. Leere Menge: bitgleich zum Filter ohne Schutz.

        Zugelassen sind nur aktive Elemente; feste sind ohnehin 1, leere 0.
        """
        if lastschutz is None:
            return np.zeros(0, dtype=np.int64)
        roh = np.asarray(lastschutz)
        if roh.size == 0:
            return np.zeros(0, dtype=np.int64)
        if roh.dtype == bool or not np.issubdtype(roh.dtype, np.integer):
            raise ValueError(
                "Der Schutz der Lasteinleitung erwartet ganze Elementnummern, angegeben ist "
                f"ein Feld vom Typ {roh.dtype}."
            )
        nummern = np.unique(roh.astype(np.int64).ravel())
        if nummern[0] < 0 or nummern[-1] >= self.gitter.nel:
            raise ValueError(
                "Elementnummern für den Schutz der Lasteinleitung liegen außerhalb des "
                f"Gitters (kleinste {int(nummern[0])}, größte {int(nummern[-1])}, "
                f"{self.gitter.nel} Elemente)."
            )
        nicht_aktiv = nummern[~self.zonen.aktiv[nummern]]
        if nicht_aktiv.size:
            raise ValueError(
                f"{nicht_aktiv.size} Elemente für den Schutz der Lasteinleitung sind nicht "
                f"aktiv (erstes: {int(nicht_aktiv[0])}). Nur aktive Elemente werden gefiltert; "
                "feste sind ohnehin 1, leere 0."
            )
        return nummern

    @property
    def n_aktiv(self) -> int:
        """Zahl der Entwurfsvariablen."""
        return self.zonen.n_aktiv

    # ----------------------------------------------------------------- #
    # Die beiden glatten Operatoren
    # ----------------------------------------------------------------- #

    def _stuetzterme(self, unten: np.ndarray) -> list[np.ndarray]:
        """Die Terme `xi + shift` ueber den Stuetzbereich, einer je Versatz."""
        return [_versetzt(unten, int(dy), int(dx)) + self.shift for dy, dx in self.stuetzversaetze]

    def _smax(self, unten: np.ndarray) -> np.ndarray:
        """Glattes Maximum ueber den Stuetzbereich, Gleichung (5).

        Die Summe wird **nicht** mit zurueckgegeben, obwohl Gleichung (14) sie
        braucht: Dort wird nicht die rohe Summe gebraucht, sondern ihre auf den
        groessten Term normierte Fassung (siehe `_normierter_anteil`). Die
        Rueckwaertsrechnung bildet sie aus `_stuetzterme` neu -- fuenf
        Verschiebungen je Schicht, und dafuer eine Stelle weniger, an der zwei
        Groessen auseinanderlaufen koennen.
        """
        summe = np.zeros_like(unten)
        for term in self._stuetzterme(unten):
            summe += term**self.p
        return summe ** (1.0 / self.q) - self.backshift

    def _smin(self, x: np.ndarray, gross_xi: np.ndarray) -> np.ndarray:
        """Glattes Minimum aus gewuenschter und maximal druckbarer Dichte, Gl. (3)."""
        r = x - gross_xi
        return (x + gross_xi - np.sqrt(r * r + self.eps) + np.sqrt(self.eps)) / 2.0

    def _normierter_anteil(
        self, terme: list[np.ndarray], q: float
    ) -> tuple[np.ndarray, np.ndarray]:
        """Der beschraenkte Teil von `t_i^(P-1) * (Summe t^P)^(1/q - 1)`.

        Dieser Ausdruck kommt im Rueckwaertsgang dreimal vor: in Gleichung
        (14), im Brueckenterm und in jedem Brueckenkandidaten. Die beiden
        Faktoren **einzeln** zu rechnen ist nicht tragfaehig, auch wenn das
        Ergebnis harmlos aussieht: `Summe t^P` wird subnormal, sobald alle
        Terme klein sind -- `1e-8` hoch 40 ist `1e-320` --, und ein negativer
        Exponent darauf laeuft ueber. Die naheliegende Bedingung `Summe > 0`
        schuetzt nicht, denn subnormal ist nicht null. Aus dem entstandenen
        Unendlich und der untergelaufenen Null daneben wurde NaN mitten im
        Gradienten (Fehler 46 und 48).

        Auf den groessten Term `M` normiert ist derselbe Ausdruck beschraenkt:

            t_i^(P-1) * (Summe t^P)^(1/q - 1)
                = M^(P/q - 1) * (t_i/M)^(P-1) * S^(1/q - 1)

        mit `S = Summe (t_j/M)^P`. `S` ist mindestens eins, weil ein Term
        genau `M` ist, und `P/q` ist mindestens eins, weil
        `q = P + ln(n)/ln(xi_0)` mit `xi_0 < 1` nicht ueber `P` liegt. Beide
        Potenzen bleiben damit in Groessen, die ein `float64` traegt -- und
        zwar unabhaengig davon, wie klein die Terme sind.

        Zurueck kommen der Vorfaktor ohne `i` und der Teiler `M`, mit dem die
        aufrufende Stelle ihren eigenen Term normiert. Sind alle Terme null,
        ist der Vorfaktor null; das ist auch der Grenzwert der Ableitung.
        Gerechnet wird in `_normierung`.
        """
        vorfaktor, teiler, _ = self._normierung(np.stack(terme), q, mit_gewichten=False)
        return vorfaktor, teiler

    def _normierung(
        self,
        terme: np.ndarray,
        q: float,
        mit_gewichten: bool,
        puffer: Sequence[np.ndarray] = (),
        wurzel: np.ndarray | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
        """`_normierter_anteil` auf einem Stapel von Termen (Achse 0), wahlweise mit Gewichten.

        Mit `mit_gewichten` kommen zusaetzlich die `(t_i/M)^(P-1)` aller Terme
        zurueck, als Stapel in derselben Reihenfolge. Der Brueckenkandidat
        braucht genau diese als Gewichte; sie teilen sich die Division und die
        Quadratkette mit den `(t_i/M)^P` der Summe (`_hoch_mehrere`), bitgleich
        zu getrennter Rechnung. Sind alle Terme null, sind die Gewichte `None`
        -- der Vorfaktor ist dann ueberall null.

        Gestapelt ist nur, was elementweise unabhaengig ist: Betrag, exaktes
        Maximum, Division und Potenzen. Die Summe laeuft als Schleife in
        Termreihenfolge, denn Gleitkomma-Addition ist nicht assoziativ.

        `puffer` sind wiederverwendbare Felder von der Form von `terme`: der
        erste nimmt Betrag und normierte Terme auf, die uebrigen gehen an
        `_hoch_mehrere`. Die Gewichte liegen dann in einem dieser Puffer und
        gelten nur bis zum naechsten Aufruf mit denselben. Bitgleich zur
        Rechnung ohne Puffer (siehe `_hoch_mehrere`).
        """
        # Der groesste **Betrag**, nicht der groesste Wert: Die gedruckte
        # Dichte darf 1 um bis zu sqrt(eps)/2 ueberschiessen, also wird
        # `1 - rho` negativ. Waere das Maximum dann ein winziger positiver
        # Term, blaehte die Division die negativen auf, bis ihre vierzigste
        # Potenz ueberlaeuft -- einmal mehr ein Nenner, der nicht null ist und
        # trotzdem nicht traegt. Mit dem Betrag bleibt jedes `t_j/M` in
        # [-1, 1]. Die Identitaet gilt unveraendert: P ist gerade, die Summe
        # also vorzeichenfrei, und P-1 ist ungerade, das Vorzeichen von `t_i`
        # bleibt damit in `(t_i/M)^(P-1)` erhalten.
        arbeit = puffer[0] if puffer else np.empty_like(terme)
        groesster = np.abs(terme, out=arbeit).max(axis=0)

        if not np.any(groesster):
            return np.zeros_like(groesster), np.ones_like(groesster), None
        gilt = groesster > 0.0
        teiler = np.where(gilt, groesster, 1.0)
        normiert_je_term = np.divide(terme, teiler, out=arbeit)
        if mit_gewichten:
            hoch_p, gewichte = _hoch_mehrere(normiert_je_term, (self.p, self.p - 1.0), puffer[1:])
        else:
            (hoch_p,), gewichte = _hoch_mehrere(normiert_je_term, (self.p,), puffer[1:]), None
        normiert = np.zeros_like(groesster)
        for zeile in hoch_p:
            np.add(normiert, zeile, out=normiert)

        # Kurzer Weg ohne die beiden Potenzen, wenn die aufrufende Stelle
        # `wurzel = (Summe t^P)^(1/q)` aus der rohen Summe schon hat (der
        # Brueckenkandidat rechnet sie ohnehin). Mit `Summe t^P = M^P * S` ist
        #
        #     M^(P/q - 1) * S^(1/q - 1) = wurzel / (M * S).
        #
        # Das traegt nur, solange die rohe Summe nicht subnormal ist -- genau
        # daran scheiterte sie ohne Normierung (Fehler 46 und 48). Verlangt wird
        # deshalb `M^P >= 1e-290` in jeder Zelle mit `M > 0`: Die rohe Summe ist
        # mindestens `M^P` (P gerade, alle `t^P >= 0`) und liegt damit im
        # normalen Bereich; Terme, deren `t^P` unterlaeuft, tragen relativ
        # weniger als 1e-18 bei. Sonst, und fuer ungerades oder nicht ganzes P
        # und q <= 0, rechnet der Stapel wie bisher. Kein Ausloeschen: nur
        # Produkt und Quotient. Gemessen 14.11.2026 gegen die Fassung mit den
        # Potenzen: Gradient bis 4e-16 relativ zum groessten Eintrag (an den
        # drei Messfaellen und den Faellen der Tests), Rueckwaertsweg 19 bis
        # 27 % schneller zusammen mit den Puffern und dem Rahmen (siehe
        # `docs/arbeitsstand.md`).
        if wurzel is not None and q > 0.0 and self.p % 2.0 == 0.0:
            if not np.any(gilt & (groesster < 1e-290 ** (1.0 / self.p))):
                vorfaktor = np.zeros_like(groesster)
                np.divide(wurzel, teiler * normiert, out=vorfaktor, where=gilt)
                return vorfaktor, teiler, gewichte

        # Wo alle Terme null sind, ist auch die normierte Summe null; der
        # negative Exponent darf sie dort nicht sehen.
        sicher = np.where(gilt, normiert, 1.0)
        vorfaktor = np.where(gilt, teiler ** (self.p / q - 1.0) * sicher ** (1.0 / q - 1.0), 0.0)
        return vorfaktor, teiler, gewichte

    def smin_ueber_viele(self, werte: np.ndarray, achse: int = 0) -> np.ndarray:
        """Glattes Minimum ueber **viele** Werte: `1 - smax(1 - werte)`.

        Langelaar erklaert `smin` nur fuer zwei Argumente. Eine Brueckenspanne
        braucht das Minimum ueber die beiden Anker und alles dazwischen.

        Den Zweierfall zu verschachteln waere naheliegend und falsch: Das
        Ergebnis haengt dann von der **Reihenfolge** ab. Nachgemessen streuen
        dieselben acht Werte ueber 2,9e-2, je nachdem wie man sie anordnet --
        fuer das schwaechste Glied einer Bruecke offensichtlich unbrauchbar.

        Deshalb hier das Komplement des glatten Maximums, das in der Stufe
        ohnehin steckt. Es ist in allen Argumenten gleichberechtigt, liefert
        fuer lauter Einsen exakt 1 und fuer eine einzige Null exakt 0 -- genau
        die beiden Faelle, auf die es bei einer Bruecke ankommt.
        """
        werte = np.asarray(werte, dtype=np.float64)
        n = werte.shape[achse]
        q = self.p + np.log(n) / np.log(self.xi_0)
        summe = ((1.0 - werte) ** self.p).sum(axis=achse)
        return 1.0 - summe ** (1.0 / q)

    def _brueckenvorrat(
        self,
        anker: np.ndarray,
        rho: np.ndarray,
        dy: int,
        dx: int,
        a_max: int,
        b_max: int,
    ) -> Brueckenvorrat:
        """Alle Verschiebungen einer Richtung, je einmal -- siehe `Brueckenvorrat`.

        Die Anker werden bei `-a` und `+b` gebraucht, die Dichte dazwischen
        bei `-(a-1)` bis `b-1`. Mehr Verschiebungen als diese gibt es nicht,
        wie gross die Zahl der Paare auch wird.

        Die Potenzen `^P` bleiben bei `pow`, auch fuer den Rueckwaertsweg: Mit
        `_hoch` weichen die Kandidaten in der letzten Stelle von denen des
        Vorwaertslaufs ab, und `1 - Summe^(1/q)` verstaerkt das dort, wo der
        Kandidat klein ist -- gemessen bis 1,6e-11 relativ im Gradienten, ueber
        der Testgrenze (verworfen 14.11.2026, siehe `docs/arbeitsstand.md`).
        """
        versaetze_anker = [*range(-a_max, 0), *range(1, b_max + 1)]
        anker_stapel = 1.0 - np.stack([_versetzt(anker, v * dy, v * dx) for v in versaetze_anker])
        versaetze_rho = range(-(a_max - 1), b_max)
        rho_stapel = 1.0 - np.stack([_versetzt(rho, v * dy, v * dx) for v in versaetze_rho])
        anker_p_stapel, rho_p_stapel = anker_stapel**self.p, rho_stapel**self.p
        return Brueckenvorrat(
            anker={v: anker_stapel[i] for i, v in enumerate(versaetze_anker)},
            anker_p={v: anker_p_stapel[i] for i, v in enumerate(versaetze_anker)},
            rho={v: rho_stapel[i] for i, v in enumerate(versaetze_rho)},
            rho_p={v: rho_p_stapel[i] for i, v in enumerate(versaetze_rho)},
            rho_stapel=rho_stapel,
        )

    def _brueckenkandidat(self, vorrat: Brueckenvorrat, a: int, b: int) -> Kandidat:
        """Wie gut ein einzelnes Ankerpaar (a, b) in Richtung (dy, dx) traegt.

        Konzept: `smin(Anker(p - a d), Anker(p + b d), rho aller Elemente
        dazwischen)`. Gerechnet als Komplement des glatten Maximums, also ueber
        die Summe der `(1 - Wert)^P`. Zurueck kommen ausser dem Wert auch die
        Terme selbst und ihr Exponent -- die Rueckwaertsrechnung braucht beide,
        und zweimal rechnen waere eine Fehlerquelle.

        Reicht eine Spanne aus dem Gebiet heraus, liefert `_versetzt` dort
        null; der Beitrag `(1 - 0)^P = 1` macht die Summe gross und den
        Kandidaten null. Solche Spannen fallen damit von selbst aus.
        """
        terme = [vorrat.anker[-a], vorrat.anker[b]]
        terme += [vorrat.rho[v] for v in range(-(a - 1), b)]

        # Vorwaerts ist der Exponent 1/q positiv -- eine subnormale Summe gibt
        # hier eine kleine Zahl, keinen Ueberlauf. Die Summe darf deshalb roh
        # stehen bleiben; nur rueckwaerts braucht es die Normierung.
        #
        # **Die Reihenfolge ist dieselbe wie vorher**, und das ist kein
        # Zierrat: Die Terme spannen bei P = 40 vierzig Zehnerpotenzen, und
        # eine andere Anordnung aendert das Ergebnis in der letzten Stelle.
        # Ein Versuch mit Praefixsummen -- Teilsummen voneinander abziehen --
        # ist genau daran gescheitert: 60 von 583 Zellen waren falsch, bis
        # 0,195 daneben, weil sich die kleinen Beitraege wegloeschten.
        # An Ort und Stelle aufsummiert: dieselben Additionen in derselben
        # Reihenfolge, nur ohne ein neues Feld je Schritt (14.11.2026).
        summe = vorrat.anker_p[-a] + vorrat.anker_p[b]
        for v in range(-(a - 1), b):
            np.add(summe, vorrat.rho_p[v], out=summe)

        q = self._q_paare[(a, b)]
        wurzel = summe ** (1.0 / q)
        return Kandidat(np.clip(1.0 - wurzel, 0.0, None), q, terme, wurzel)

    def _bruecke(self, anker: np.ndarray, rho: np.ndarray) -> np.ndarray:
        """Glattes Maximum ueber alle Ankerpaare und alle vier Richtungen.

        Hier **ohne** die xi_0-Eichung, also mit Q = P. Der uebliche Fall ist
        "ein Paar traegt, alle anderen nicht", und fuer `smax(a, 0, ..., 0)`
        ist die reine P-Norm exakt -- Langelaar hebt genau das hervor. Mit der
        geeichten Fassung wuerde stattdessen jeder einzelne Beitrag
        geschrumpft, und ein Element ohne jede Bruecke bekaeme am Ende weniger
        Stuetzung als ohne Brueckenterm. Das waere offensichtlich falsch.
        """
        if self.kern == "numba":
            return self._bruecke_numba(anker, rho)
        summe = np.zeros_like(rho)
        for (dy, dx), a_max, b_max, paare in self._brueckengruppen:
            vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
            for a, b in paare:
                summe = summe + self._brueckenkandidat(vorrat, a, b).wert ** self.p
        return summe ** (1.0 / self.p)

    def _bruecke_je_richtung(self, anker: np.ndarray, rho: np.ndarray) -> np.ndarray:
        """Der Brueckenterm getrennt je Richtung, Form (G, ny, nx): `B_g = (Summe_k k^P)^(1/P)`.

        Dieselben Kandidaten wie `_bruecke`, nur je Richtung einzeln zusammengefasst. Die
        Bedingung an die Quernachbarn (`_quer`) braucht die Richtungen getrennt.
        """
        if self.kern == "numba":
            return self._bruecke_numba(anker, rho, je_richtung=True)[1]
        aus = np.empty((len(self._brueckengruppen), *rho.shape))
        for g, ((dy, dx), a_max, b_max, paare) in enumerate(self._brueckengruppen):
            vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
            summe = np.zeros_like(rho)
            for a, b in paare:
                summe = summe + self._brueckenkandidat(vorrat, a, b).wert ** self.p
            aus[g] = summe ** (1.0 / self.p)
        return aus

    def _schaerfe(self, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """`H(v)` (Heaviside-Projektion um 0,5, Steilheit `RICHTUNG_BETA`) und `H'(v)`."""
        beta, eta = RICHTUNG_BETA, 0.5
        nenner = np.tanh(beta * eta) + np.tanh(beta * (1.0 - eta))
        t = np.tanh(beta * (v - eta))
        return (np.tanh(beta * eta) + t) / nenner, beta * (1.0 - t * t) / nenner

    def _quer(self, je: np.ndarray, anker: np.ndarray) -> Quer:
        """Die Bedingung "eine Richtung je Brueckenflaeche" (`QUERNACHBARN`), vorwaerts.

        Eine Zelle q **stoert** die Richtung g, wenn sie in irgendeiner Richtung ueberbrueckt ist
        (`m = H(Bruecke gesamt)`), nicht von unten gestuetzt ist (`H(1 - Anker)`) und in g nicht
        (mehr) traegt: `D_g(q) = (1 - H(E_g(q))) * H(1 - Anker(q)) * m(q)`. Eine Zelle p traegt in
        g nur, soweit kein Quernachbar stoert:

            E^0 = B,   E^(k+1)_g(p) = B_g(p) * Produkt_o (1 - D^k_g(p + o)),   k < K

        Das ist eine Erosion bis zum Fixpunkt: Was in g nicht traegt, nimmt seinen Quernachbarn
        die Richtung g, und das laeuft durch die ganze Flaeche. Uebrig bleibt in g nur, was mit
        Nachbarn zusammenhaengt, die ebenfalls in g ueberbrueckt sind -- eine Brueckenflaeche,
        eine Richtung. Lose Reste, die in keiner Richtung ueberbrueckt sind (`m` klein), stoeren
        nicht: Sie werden ohnehin nicht gedruckt.

        **Warum geschaerft (H):** Ungeschaerft frisst sich die Erosion an grauen Raendern durch
        alles; ein Rand mit B = 0,33 nimmt je Runde ein Fuenftel, und nach 16 Runden war am
        Fontblock auch eine saubere Bruecke in y weg (Spike vom 29.11.2026). Mit H zaehlt ein
        halber Rand fast nicht und ein voller ganz. Runden: `richtung_runden`.

        **Abbruch am Fixpunkt** (Durchsicht 29.11.2026): Ist eine Stufe bitgleich mit der vorigen,
        rechnet jede weitere Runde dasselbe -- die Funktion haengt nur an der vorigen Stufe. Die
        Stufen enden dort; das Ergebnis ist bitgleich mit K Runden. Am Fontblock wiederholt sich
        eine Schicht im Median nach 3 Runden (Mittel 4,7, hoechstens 31 von 31). Der
        Rueckwaertsgang laeuft weiter alle K Runden, mit der Fixpunktstufe fuer die spaeten
        (`Quer.stufe`); die Ableitung bleibt so die der K Runden.
        """
        gesamt = ((je**self.p).sum(axis=0)) ** (1.0 / self.p)
        m, _ = self._schaerfe(gesamt)
        luft, _ = self._schaerfe(1.0 - anker)
        frei = luft * m
        if self.richtung_staerke != 1.0:  # bei 1 bitgleich mit dem Stand vor der Stärke
            frei = self.richtung_staerke * frei
        if self.kern == "numba":
            stufen_feld = np.empty((self.richtung_runden + 1, *je.shape))
            fix = bruecke_kerne.quer_vor_kern(
                np.ascontiguousarray(je),
                frei,
                self._quer_versatz,
                self._quer_zahl,
                self.richtung_runden,
                RICHTUNG_BETA,
                stufen_feld,
            )
            return Quer(gesamt, frei, stufen_feld[: fix + 1].copy(), None)
        stufen = [je]
        faktoren = []
        for _ in range(self.richtung_runden):
            b, _ = self._schaerfe(stufen[-1])
            neu = np.empty_like(je)
            runde = []
            for g, ((dy, dx), *_rest) in enumerate(self._brueckengruppen):
                stoerung = (1.0 - b[g]) * frei
                c = [1.0 - _versetzt(stoerung, oy, ox) for oy, ox in QUERNACHBARN[(dy, dx)]]
                neu[g] = je[g] * _produkt(c)
                runde.append(c)
            faktoren.append(runde)
            if np.array_equal(neu, stufen[-1]):
                break  # Fixpunkt: stufen[-1] und faktoren[-1] gelten fuer alle weiteren Runden
            stufen.append(neu)
        return Quer(gesamt, frei, stufen, faktoren)

    def _bruecke_einheitlich(self, je: np.ndarray, quer: Quer) -> np.ndarray:
        """`Bruecke = (Summe_g (E^K_g)^P)^(1/P)` -- siehe `_quer`."""
        return ((quer.stufen[-1] ** self.p).sum(axis=0)) ** (1.0 / self.p)

    # ----------------------------------------------------------------- #
    # Vorwaerts
    # ----------------------------------------------------------------- #

    def _volles_feld(self, x: np.ndarray) -> np.ndarray:
        """Die gewuenschte Dichte als Gitterfeld, mit Zonen eingetragen."""
        werte = np.asarray(x, dtype=np.float64)
        if werte.shape != (self.n_aktiv,):
            raise ValueError(
                f"Die Entwurfsvariablen müssen die Form ({self.n_aktiv},) haben, angegeben "
                f"ist {werte.shape}."
            )
        voll = np.zeros(self.gitter.nel, dtype=np.float64)
        voll[self.zonen.aktiv] = werte
        feld = voll.reshape(self._form)
        feld[self._fest] = 1.0
        feld[self._leer] = 0.0
        return feld

    def _lauf_zu(self, x: np.ndarray) -> tuple[np.ndarray, Durchlauf]:
        """Feld und Durchlauf zu `x` -- gemerkt, solange `x` dasselbe bleibt.

        **Warum das noetig ist.** `backward` bildete den Durchlauf jedes
        Mal neu, obwohl `forward` ihn gerade erst gebildet hatte. Eine
        Iteration mit Festigkeitsbedingung geht einmal vorwaerts und
        **dreimal** rueckwaerts durch die Kette -- Nachgiebigkeit,
        Festigkeit und Volumen, denn das Volumen endet bei der vorletzten
        Stufe, und das ist diese hier. Gemessen am Bauteil aus `examples`
        bei 1 mm Voxelkante: vier Durchlaeufe, zusammen 9.321 ms, davon
        **6.991 ms doppelt** -- bei 43.121 ms, die die ganze Kette je
        Iteration kostet.

        Das ist die Memoisierung einer reinen Funktion: Zu gleichem `x`
        gehoert derselbe Durchlauf, und `_fest` wie `_leer` liegen fest.
        Die Kette haelt mit `_zwischenwerte` ohnehin schon den Zustand
        ihres letzten Vorwaertslaufs.

        **Verglichen wird auf Gleichheit, nicht auf Naehe.** Ein `x`, das
        sich in der letzten Stelle unterscheidet, ist ein anderes `x`; mit
        einer Toleranz waere die Ableitung an der falschen Stelle gebildet,
        und ein Differenzenquotient mit Schrittweite 1e-6 bekaeme zweimal
        dasselbe Ergebnis zurueck. Gemerkt wird eine **Kopie**, damit der
        Aufrufer sein Feld weiterbenutzen darf.
        """
        werte = np.asarray(x, dtype=np.float64)
        if self._gemerkt is not None:
            gemerkt_x, feld, lauf = self._gemerkt
            if gemerkt_x.shape == werte.shape and np.array_equal(gemerkt_x, werte):
                return feld, lauf
        feld = self._volles_feld(werte)
        lauf = self._durchlauf(feld)
        self._gemerkt = (np.array(werte, copy=True), feld, lauf)
        return feld, lauf

    def gedruckte_dichte(self, x: np.ndarray) -> np.ndarray:
        """Das volle Feld der gedruckten Dichte, Form (nel,).

        Feste Elemente stehen darin mit 1 und leere mit 0 -- deshalb aendert
        die Zonenmaske danach nichts mehr. Langelaar verlangt, dass der
        AM-Filter die letzte Stufe ist ("otherwise subsequent filtering
        operations could result in unprintable geometries"); dass das Setzen
        danach wirkungslos bleibt, ist genau die Bedingung dafuer.

        Die Elemente aus `lastschutz` stehen darin mit ihrer Eingangsdichte.
        """
        feld, lauf = self._lauf_zu(x)
        dichte = lauf.xi.ravel()
        if self.lastschutz.size:
            dichte = dichte.copy()
            dichte[self.lastschutz] = feld.ravel()[self.lastschutz]
        return dichte

    def _zonen_setzen(self, schicht: np.ndarray, nummer: int) -> np.ndarray:
        """Feste Elemente auf 1, leere auf 0 -- **in** der Schicht, nicht danach.

        Das muss waehrend des Durchlaufs geschehen, nicht am Ende: Eine
        geschuetzte Zone soll die Schicht ueber sich stuetzen, und dafuer muss
        ihre 1 schon dastehen, wenn die naechste Schicht gerechnet wird.
        """
        schicht = np.where(self._fest[nummer], 1.0, schicht)
        return np.where(self._leer[nummer], 0.0, schicht)

    def _ankerzonen(self, schicht: np.ndarray, nummer: int) -> np.ndarray:
        """Leere Elemente auf 0 -- feste **nicht** auf 1.

        Das Konzept definiert `Anker = smin(rho, Stuetz)`: Der Anker **ist**
        die stuetzungsbegrenzte Dichte. Hier stand `_zonen_setzen`, und damit
        wurde ein geschuetztes Element zum Anker, auch wenn es selbst schwebt.

        Das ist nicht gleichgueltig, denn Anker und Bruecke liegen in
        **derselben** Schicht und werden im selben Zug gedruckt. Woran die
        Bruecke haengt, muss zu diesem Zeitpunkt schon tragen. Eine
        geschuetzte Zone, die schwebt, traegt nichts -- sie braucht selbst
        Stuetzmaterial.

        Am Testteil des Nutzers hat das zugeschlagen: Der untere Rand des
        oberen Schraubenlochs liegt in der Lage "hochkant" in einer Schicht,
        unter der nichts steht; daran hing eine Bruecke von genau 10 mm, 60
        Elemente und 217,7 mm^2. Die Gegenprobe ohne Schutz liess von den 60
        nur 12 uebrig (siehe `befunde.md`, 11.10.2026).

        Dass die geschuetzte Zone die Schicht **ueber** sich weiter stuetzt,
        bleibt richtig und bleibt so -- dort wird das Material stehen,
        notfalls auf Stuetzmaterial gedruckt. Deshalb aendert sich nur der
        Anker, nicht `xi`.
        """
        return np.where(self._leer[nummer], 0.0, schicht)

    def _durchlauf(self, feld: np.ndarray, *, mit_stuetzmaterial: bool = False) -> Durchlauf:
        """Schicht fuer Schicht nach oben.

        Gibt die gedruckte Dichte zurueck und, je Schicht, die maximal
        druckbare Dichte Xi und die Summe aus Gleichung (5). Beides braucht die
        Rueckwaertsrechnung; ein zweites Mal rechnen waere Verschwendung und
        eine Fehlerquelle, weil es genau dieselben Werte sein muessen.
        """
        # Im Modus „möglichst wenig Stützen“ kann auch die Lage über einer
        # gestützten Unterseite Material tragen. Die geplante Dichte bleibt
        # deshalb in jeder Lage stehen. Die Trägerberechnung bleibt dieselbe.
        xi = feld if mit_stuetzmaterial else np.zeros_like(feld)
        # Nach Schichtnummer angelegt, nicht angehaengt: Die Bettschicht ist
        # nicht immer die Nullte, und ein Versatz zwischen Liste und
        # Schichtnummer waere ein Fehler, den niemand mehr findet.
        schichten = self._form[0]
        gross_xis: list[np.ndarray | None] = [None] * schichten
        anker_liste: list[np.ndarray | None] = [None] * schichten
        bruecken_liste: list[np.ndarray | None] = [None] * schichten
        traeger_liste: list[np.ndarray | None] = [None] * schichten
        richtungen_liste: list[np.ndarray | None] = [None] * schichten
        quer_liste: list[Quer | None] = [None] * schichten

        # Die Bettschicht liegt auf der Druckplatte. Langelaar: "all elements
        # supported by the base plate (i = 1) can be printed", also xi = x --
        # nicht ueber das glatte Minimum, das hier einen Rest liesse.
        bett = self.bettschicht
        if not mit_stuetzmaterial and self.bett_als_schicht:
            # Das Bett ist ueberall 1, auch neben dem Bauteil -- die
            # Druckplatte endet nicht an der Grundflaeche. Randelemente haben
            # damit genauso viele Stuetzen wie innere, und das glatte Maximum
            # ist fuer jedes Element dieselbe Zahl.
            n_s = len(self.stuetzversaetze)
            summe = np.full_like(feld[bett], n_s * (1.0 + self.shift) ** self.p)
            gross_xi = summe ** (1.0 / self.q) - self.backshift
            xi[bett] = self._zonen_setzen(self._smin(feld[bett], gross_xi), bett)
            gross_xis[bett] = gross_xi
        elif not mit_stuetzmaterial:
            xi[bett] = self._zonen_setzen(feld[bett], bett)

        for schicht in range(bett + 1, self._form[0]):
            gross_xi = self._smax(xi[schicht - 1])
            if self.brueckenpaare:
                # Anker: Material, das von unten gestuetzt druckbar waere. Das
                # ist genau die gedruckte Dichte ohne Brueckenterm -- deshalb
                # kommt der Brueckenterm obendrauf und ersetzt nichts.
                anker = self._ankerzonen(self._smin(feld[schicht], gross_xi), schicht)
                if self.eine_richtung:
                    je = self._bruecke_je_richtung(anker, feld[schicht])
                    quer_liste[schicht] = self._quer(je, anker)
                    bruecke = self._bruecke_einheitlich(je, quer_liste[schicht])
                    richtungen_liste[schicht] = je
                else:
                    bruecke = self._bruecke(anker, feld[schicht])
                traeger = (gross_xi**self.p + bruecke**self.p) ** (1.0 / self.p)
            else:
                anker, bruecke, traeger = None, None, gross_xi
            if not mit_stuetzmaterial:
                xi[schicht] = self._zonen_setzen(self._smin(feld[schicht], traeger), schicht)
            gross_xis[schicht] = gross_xi
            anker_liste[schicht] = anker
            bruecken_liste[schicht] = bruecke
            traeger_liste[schicht] = traeger

        return Durchlauf(
            xi,
            gross_xis,
            anker_liste,
            bruecken_liste,
            traeger_liste,
            richtungen_liste if self.eine_richtung and self.brueckenpaare else None,
            quer_liste if self.eine_richtung and self.brueckenpaare else None,
        )

    def _zonenbezug(self) -> tuple[np.ndarray, np.ndarray]:
        """Einmal je Filter: die Stütze bei vollem Entwurfsraum und die Maske der Unterseiten.

        Unterseite ist ein festes Element oberhalb der Bettschicht, das die Zone allein (ohne jedes
        andere Material) nicht trägt (`ZONENSTUETZE_UNTERSEITE`) und das bei vollem Entwurfsraum
        überhaupt stützbar ist (`unerreichbare_elemente`). Der Bezug ist die Stütze bei vollem
        Entwurfsraum, höchstens 1,0: Eine volle Stütze reicht zum Drucken.
        """
        if self._zonenbezug_gemerkt is None:
            voll = self.gedruckte_dichte(np.ones(self.n_aktiv)).reshape(self._form)
            nur_zone = np.where(self._fest, 1.0, 0.0)
            bezug = np.zeros(self._form)
            unterseite = np.zeros(self._form, dtype=bool)
            nie = unerreichbare_elemente(self.gitter, ~self._leer, self.winkel_grad).reshape(
                self._form
            )
            for z in range(self.bettschicht + 1, self._form[0]):
                if not self._fest[z].any():
                    continue
                bezug[z] = self._smax(voll[z - 1])
                eigen = self._smax(nur_zone[z - 1])
                unterseite[z] = self._fest[z] & ~nie[z] & (eigen < ZONENSTUETZE_UNTERSEITE)
            # Ziel ist eine volle Stütze (1,0), höchstens so viel wie der volle Entwurfsraum gibt.
            self._zonenbezug_gemerkt = (np.minimum(bezug, 1.0), unterseite)
        return self._zonenbezug_gemerkt

    @property
    def zonenstuetze_noetig(self) -> bool:
        """Ob es Zonen-Unterseiten gibt, die eine Stütze von unten brauchen."""
        return bool(self._zonenbezug()[1].any())

    def zonenstuetze(self, rho: np.ndarray) -> tuple[float, np.ndarray]:
        """Mittleres quadriertes Stützdefizit der Zonen-Unterseiten und Ableitung nach `rho`.

        `rho` ist die **gedruckte** Dichte der aktiven Elemente (Ausgang dieses Filters). Je
        Unterseitenelement zählt `max(Bezug - Stütze jetzt, 0)²` (Bezug siehe `_zonenbezug`), die
        Stütze wie im Filter das glatte Maximum über die Lage darunter (ohne Brückenterm [A]:
        eine Zone, die sich als Brücke tragen könnte, bekommt trotzdem eine Stütze -- strenger,
        nie lockerer).
        Gemittelt über die Unterseitenelemente. Die Ableitung gibt es nur für aktive Elemente;
        feste und leere sind vorgegeben.
        """
        bezug, unterseite = self._zonenbezug()
        anzahl = int(np.count_nonzero(unterseite))
        if anzahl == 0:
            return 0.0, np.zeros(self.n_aktiv)
        feld = self._volles_feld(rho)
        nach = np.zeros_like(feld)
        summe = 0.0
        for z in np.flatnonzero(unterseite.reshape(self._form[0], -1).any(axis=1)):
            stuetze = self._smax(feld[z - 1])
            defizit = np.where(unterseite[z], np.maximum(bezug[z] - stuetze, 0.0), 0.0)
            if not defizit.any():
                continue
            summe += float(np.sum(defizit**2))
            nach[z - 1] += self._smax_rueckwaerts(feld[z - 1], [-2.0 * defizit])[0]
        return summe / anzahl, nach.ravel()[self.zonen.aktiv] / anzahl

    def stuetzbedarf(self, x: np.ndarray) -> tuple[float, np.ndarray]:
        """Geschätzte Stützkontaktfläche / Grundrissfläche und Ableitung nach x.

        Je Lage oberhalb des Betts zählt max(rho - Träger, 0)². Die Ableitung
        an der Grenze ist null. Für binäre Dichten entspricht ein vollständig
        ungestütztes Voxel einer Kontaktfläche h². Der feste Bezugsgrundriss
        umfasst jede nichtleere XY-Spalte einmal; h² kürzt sich heraus.
        Geschützte Zonen und Lastflächen brauchen dieselbe Unterstützung wie
        alle anderen. Die Ableitung wird nur für aktive Elemente ausgegeben.
        """
        feld = self._volles_feld(x)
        lauf = self._durchlauf(feld, mit_stuetzmaterial=True)
        nach_x = np.zeros_like(feld)
        summe = 0.0
        for z in range(self.bettschicht + 1, feld.shape[0]):
            defizit = np.maximum(feld[z] - lauf.traeger[z], 0.0)
            if not defizit.any():
                continue
            summe += float(np.sum(defizit**2))
            nach_x[z] += 2.0 * defizit
            nach_traeger = [-2.0 * defizit]
            if self.brueckenpaare:
                nach_traeger = self._bruecken_rueckwaerts(z, feld, lauf, nach_traeger, [nach_x])
            if len(self.stuetzversaetze) == 1 and self.q == self.p:
                # Mit ausschließlich senkrechtem Kontakt ist smax(rho) = rho
                # auch bei rho = 0 (einseitige Ableitung am unteren Rand).
                nach_x[z - 1] += nach_traeger[0]
            else:
                nach_x[z - 1] += self._smax_rueckwaerts(feld[z - 1], nach_traeger)[0]
        grundriss = max(1, np.count_nonzero(np.any(~self._leer, axis=0)))
        return summe / grundriss, nach_x.ravel()[self.zonen.aktiv] / grundriss

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Gedruckte Dichte der aktiven Elemente, Form (n_aktiv,)."""
        return self.gedruckte_dichte(x)[self.zonen.aktiv]

    # ----------------------------------------------------------------- #
    # Rueckwaerts
    # ----------------------------------------------------------------- #

    def _bruecken_rueckwaerts(
        self,
        schicht: int,
        feld: np.ndarray,
        lauf: Durchlauf,
        nach_traeger_liste: Sequence[np.ndarray],
        nach_x_liste: Sequence[np.ndarray],
        gewichte: Brueckengewichte | None = None,
    ) -> list[np.ndarray]:
        """Die Ableitung durch den Brueckenterm, zurueck bis auf Stuetz und rho.

        Innerhalb einer Schicht geht die Dichte auf **drei** Wegen in die
        gedruckte Dichte ein: unmittelbar ueber das aeussere glatte Minimum,
        ueber die Anker an den Brueckenenden und ueber die Spanne dazwischen.
        Alle drei werden hier aufgesammelt; `nach_x` waechst dabei weiter, und
        zurueckgegeben wird nur der Anteil, der auf die Schicht darunter
        weiterlaeuft.

        **Mehrere Adjungierte zugleich, und das ist der Sinn der Liste.**
        Vom Adjungiertenvektor haengen hier nur zwei Dinge ab: eine
        Multiplikation und das Aufaddieren. Die Brueckenkandidaten, ihre
        Normierungen und saemtliche Potenzen `(t / teiler)**(P-1)` sind fuer
        alle dieselben -- und sie sind das Teure. Eine Iteration mit
        Festigkeitsbedingung geht dreimal rueckwaerts durch die Kette und
        rechnete das bisher dreimal.

        **Gewichte je Verschiebung gebuendelt** (seit 13.11.2026). Je Ankerpaar
        haengt nur `nach_traeger * vor` von der Adjungierten ab; Kandidat,
        Normierung und die Gewichte `(t_i/M)^(P-1)` sind fuer alle Adjungierten
        gleich. Weil `Summe_k verschiebe_v(m * W_k) = verschiebe_v(m * Summe_k W_k)`
        gilt (das Zurueckstreuen ist linear), werden die Gewichte aller Paare
        je Verschiebung `(sy, sx)` und Ziel (`nach_anker`, `nach_x`) vorweg
        summiert; danach kostet jede Adjungierte, alle zusammen als Achse 0, nur
        noch eine Multiplikation und ein Zurueckstreuen je Verschiebung. Gemessen
        im Spike `bruecke_buendeln` (Fassung A): etwa 2,3 s von 27 s je Iteration
        bei 1 mm; vorher (Fassung D, 03.11.2026) 9,29 s -> 6,62 s Brueckenzeit je
        `backward_many` durch Stapeln von Termen und Adjungierten.

        **Nicht mehr bitgleich, und das ist beschlossen** (Nutzer, 13.11.2026).
        Die Summe ueber die Paare laeuft in anderer Reihenfolge als vorher; das
        Ergebnis weicht um etwa 1e-15 relativ von der eingefrorenen Referenz in
        `tests/test_bruecke_rueckwaerts_bitgleich.py` ab und wird dort mit
        Toleranz verglichen (`tests/test_bruecke_rueckwaerts_buendeln.py`). Der
        Vorwaertsweg bleibt bitgleich. Die Elementrechnung je Paar (Division,
        Quadratkette fuer `u^P` und `u^(P-1)`, siehe `_normierung`) ist dieselbe.

        **Schneller ohne neue Abweichung bis auf eine Stelle** (14.11.2026):
        Arbeitsfelder einmal je Schicht statt je Paar (bitgleich), Rechnung nur
        im Rahmen der Zellen mit Beitrag (bitgleich), Gewichte je Richtung als
        Stapel ueber den Versatz (bitgleich, dieselbe Reihenfolge der Summen und
        des Zurueckstreuens). Nicht bitgleich ist allein der Vorfaktor der
        Normierung aus der Wurzel des Kandidaten (siehe `_normierung`, bis
        4e-16 relativ). Rueckwaertsweg gemessen 19 bis 27 % schneller, siehe
        `docs/arbeitsstand.md`.

        Die Kandidaten werden neu gerechnet statt gespeichert -- bei vier
        Richtungen und (L/h)^2 Paaren waeren das Hunderte Felder je Schicht.
        """
        gross_xi = lauf.gross_xis[schicht]
        rho = feld[schicht]
        if gewichte is None:
            gewichte = self._brueckengewichte(schicht, feld, lauf)
        vor, gemeinsam_gross = gewichte.vor, gewichte.gemeinsam_gross
        gewichte_anker, gewichte_x = gewichte.anker, gewichte.x
        # Adjungierte als Achse 0. `nt * vor` einmal je Schicht; die Klammer
        # `(nt * vor) * gemeinsam_k` bleibt (siehe oben).
        nach_traeger = np.stack(nach_traeger_liste)
        nach_gross_xi = nach_traeger * gemeinsam_gross * vor
        nt_vor = nach_traeger * vor

        # --- und nur das hier haengt an den Adjungierten (Achse 0): je Verschiebung
        # einmal multiplizieren und zurueckstreuen.
        nach_anker = np.zeros_like(nach_traeger)
        ziel_x = np.stack([nach_x[schicht] for nach_x in nach_x_liste])
        if gewichte.richtung_vor is None:
            for (sy, sx), gewicht in gewichte_anker.items():
                _produkt_zurueck_dazu(nach_anker, nt_vor, gewicht, sy, sx)
            for (sy, sx), gewicht in gewichte_x.items():
                _produkt_zurueck_dazu(ziel_x, nt_vor, gewicht, sy, sx)
        else:
            nach_je = self._quer_rueckwaerts(
                schicht, lauf, nach_traeger, gewichte.richtung_vor, nach_anker, gewichte.quer
            )
            for (g, sy, sx), gewicht in gewichte_anker.items():
                _produkt_zurueck_dazu(nach_anker, nach_je[:, g], gewicht, sy, sx)
            for (g, sy, sx), gewicht in gewichte_x.items():
                _produkt_zurueck_dazu(ziel_x, nach_je[:, g], gewicht, sy, sx)

        # Anker = smin(rho, Stuetz), nur die leeren Elemente gesetzt. An einem
        # **leeren** Element ist der Anker die feste Null, der Weg endet dort.
        # An einem **festen** nicht: Sein Anker haengt seit der Korrektur von
        # der Stuetzung darunter ab (siehe `_ankerzonen`), und dieser Weg muss
        # offen bleiben. Der Beitrag zu `nach_x` an festen und leeren Stellen
        # wird ohnehin verworfen -- `backward` gibt nur die aktiven zurueck.
        r_a = rho - gross_xi
        wurzel_a = np.sqrt(r_a * r_a + self.eps)
        gesetzt = np.where(self._leer[schicht], 0.0, nach_anker)
        ziel_x += gesetzt * 0.5 * (1.0 - r_a / wurzel_a)
        for nach_x, zeile in zip(nach_x_liste, ziel_x, strict=True):
            nach_x[schicht] = zeile
        return list(nach_gross_xi + gesetzt * 0.5 * (1.0 + r_a / wurzel_a))

    def _quer_rueckwaerts(
        self,
        schicht: int,
        lauf: Durchlauf,
        nach_traeger: np.ndarray,
        richtung_vor: np.ndarray,
        nach_anker: np.ndarray,
        quer: Quer,
    ) -> np.ndarray:
        """Die Ableitung durch `_quer`: zurueck bis auf B_g und den Anker.

        `nach_traeger` traegt vorn die Achse der Adjungierten (A, ny, nx). Zurueck kommt die
        Adjungierte nach B_g, Form (A, G, ny, nx); der Anteil nach dem Anker kommt in
        `nach_anker` dazu. Die Dichte geht nur ueber B_g ein. Die Runden laufen rueckwaerts; die
        Zwischenstufen hat `_brueckengewichte` schon gerechnet (`quer`).
        """
        je = lauf.richtungen[schicht]
        anker = lauf.anker[schicht]
        luft, luft_ab = self._schaerfe(1.0 - anker)
        m, m_ab = self._schaerfe(quer.gesamt)
        frei = quer.frei
        nach_e = nach_traeger[:, None] * richtung_vor[None]  # nach E^K
        nach_je = np.zeros_like(nach_e)
        nach_frei = np.zeros_like(nach_traeger)
        runden = range(self.richtung_runden - 1, -1, -1)
        if self.kern == "numba":
            nach_e = np.ascontiguousarray(nach_e)
            bruecke_kerne.quer_rueck_kern(
                np.ascontiguousarray(je),
                frei,
                self._quer_versatz,
                self._quer_zahl,
                self.richtung_runden,
                RICHTUNG_BETA,
                np.ascontiguousarray(quer.stufen),
                quer.fixpunkt,
                nach_e,
                nach_je,
                nach_frei,
            )
            runden = range(0)
        for k in runden:
            i = quer.stufe(k)
            b, b_ab = self._schaerfe(quer.stufen[i])
            nach_stoerung = np.zeros_like(nach_e)
            for g, ((dy, dx), *_rest) in enumerate(self._brueckengruppen):
                c = quer.faktoren[i][g]
                nach_je[:, g] += nach_e[:, g] * _produkt(c)
                for j, (oy, ox) in enumerate(QUERNACHBARN[(dy, dx)]):
                    andere = je[g] * _produkt([w for i, w in enumerate(c) if i != j])
                    # c_j = 1 - D(p + o): Ableitung -1, eingesammelt bei p + o.
                    _produkt_zurueck_dazu(nach_stoerung[:, g], nach_e[:, g], -andere, oy, ox)
            # D_g = (1 - b_g) * frei mit b_g = H(E^k_g)
            nach_frei += (nach_stoerung * (1.0 - b)[None]).sum(axis=1)
            nach_e = -nach_stoerung * (frei[None] * b_ab)[None]
        if self.kern != "numba":
            nach_je += nach_e  # E^0 = B (im Kern schon dazugezaehlt)
        # frei = Stärke * H(1 - Anker) * H(gesamt), gesamt = (Summe_g B_g^P)^(1/P)
        if self.richtung_staerke != 1.0:
            nach_frei = self.richtung_staerke * nach_frei
        nach_anker -= nach_frei * m * luft_ab
        nach_gesamt = nach_frei * luft * m_ab
        teiler = np.where(quer.gesamt > 0.0, quer.gesamt, 1.0)
        nach_je += nach_gesamt[:, None] * _hoch(je / teiler, self.p - 1.0)[None]
        return nach_je

    def _brueckengewichte(
        self, schicht: int, feld: np.ndarray, lauf: Durchlauf
    ) -> Brueckengewichte:
        """Der Teil von `_bruecken_rueckwaerts`, der **nicht** an den Adjungierten haengt.

        Kandidaten, Normierungen und Gewichte je Verschiebung brauchen nur den Vorwaertslauf
        (`feld`,
        `lauf`), nicht die Adjungierten von oben. Deshalb lassen sich die Schichten **unabhaengig
        voneinander und nebeneinander** rechnen (`backward_many`); nur das Anwenden auf die
        Adjungierten (`_bruecken_rueckwaerts`) muss von oben nach unten laufen. Die Rechnung ist
        dieselbe wie vorher, Zeile fuer Zeile (bitgleich).

        Mit dem Kern "numba" rechnet `_brueckengewichte_numba` dasselbe in einem Zug je Zelle.
        """
        if self.kern == "numba":
            return self._brueckengewichte_numba(schicht, feld, lauf)
        gross_xi = lauf.gross_xis[schicht]
        anker = lauf.anker[schicht]
        bruecke = lauf.bruecken[schicht]
        rho = feld[schicht]
        p = self.p

        # traeger = (Stuetz^P + Bruecke^P)^(1/P), hier mit q = P. Die
        # Ableitung nach einem Kandidaten laeuft ueber zwei Stufen:
        #   d traeger / d Bruecke  = Bruecke^(P-1)  * basis^(1/P - 1)
        #   d Bruecke / d Kandidat = Kandidat^(P-1) / Bruecke^(P-1)
        # Bruecke^(P-1) kuerzt sich dabei exakt heraus und steht deshalb gar
        # nicht erst da -- einzeln gerechnet war es die erste Haelfte von
        # Fehler 46. Was bleibt, ist genau die Form aus
        # `_normierter_anteil`, einmal mit dem Stuetzterm und einmal mit dem
        # jeweiligen Kandidaten als `t_i`.
        vor, teiler = self._normierter_anteil([gross_xi, bruecke], p)
        gemeinsam_gross = _hoch(gross_xi / teiler, p - 1.0)
        richtung_vor, teiler_je, quer = self._richtung_vor(schicht, feld, lauf, vor, teiler)
        # Gewichte je Verschiebung, getrennt nach Ziel, als Woerterbuch von
        # Verschiebung auf Feld. Die Reihenfolge der Eintraege ist die der ersten
        # Beruehrung, denn in dieser Reihenfolge wird unten zurueckgestreut.
        gewichte_anker: dict[tuple[int, int], np.ndarray] = {}
        gewichte_x: dict[tuple[int, int], np.ndarray] = {}
        # Arbeitsfelder fuer alle Paare der Schicht, einmal angelegt: der
        # Termstapel, die Puffer von `_normierung` (Betrag und Division,
        # Quadratkette, `u^P`, `u^(P-1)`) und die von `gemeinsam_k`. Je Paar neu
        # angelegt kostete das Anlegen mehr als das Rechnen (siehe
        # `_hoch_mehrere`). Flach angelegt, damit jeder Rahmen (siehe unten)
        # einen zusammenhaengenden Ausschnitt `(n, hoehe, breite)` bekommt.
        terme_max = max(a + b + 1 for _, _, _, paare in self._brueckengruppen for a, b in paare)
        groesse = terme_max * rho.size
        stapel_flach = np.empty(groesse)
        zahl_puffer = 2 + int(p).bit_length()
        puffer_flach = [np.empty(groesse) for _ in range(zahl_puffer)]
        puffer_schicht = [np.empty_like(rho) for _ in range(zahl_puffer)]
        geteilt = np.empty_like(rho)
        # Die Spanne v = 0 liegt in allen Richtungen auf derselben Verschiebung
        # (0, 0); ihre Summe laeuft ueber die Richtungen weiter (siehe unten).
        mitte: np.ndarray | None = None
        # Derselbe Vorrat wie vorwaerts -- hier wiegt er noch schwerer,
        # weil die Rueckwaertsrechnung jeden Term ein zweites Mal
        # braucht und bisher jede Verschiebung dreimal rechnete: einmal
        # fuer den Kandidaten, einmal fuer `links`/`rechts` und einmal
        # fuer die Spanne.
        for g, ((dy, dx), a_max, b_max, paare) in enumerate(self._brueckengruppen):
            vorrat = self._brueckenvorrat(anker, rho, dy, dx, a_max, b_max)
            # Mit `eine_richtung` hat jede Richtung ihre eigene Adjungierte: Gewichte nach B_g
            # statt nach dem Traeger, eigene Schluessel `(g, sy, sx)`, kein gemeinsames v = 0.
            if teiler_je is None:
                teiler_g, vorne = teiler, ()
            else:
                teiler_g, vorne, mitte = teiler_je[g], (g,), None
            # Gewichte dieser Richtung als Stapel ueber den Versatz v: Anker an
            # Zeile `v + a_max`, Spanne an Zeile `v + a_max - 1` (wie
            # `vorrat.rho_stapel`). So ist die Spanne eines Paares ein Block und
            # kostet ein Aufaddieren statt eines je Term.
            stapel_anker = np.zeros((a_max + b_max + 1, *rho.shape))
            stapel_x = np.zeros((a_max + b_max - 1, *rho.shape))
            mitte_zeile = a_max - 1
            if mitte is not None:
                # Weiterlaufen statt neu beginnen: dieselben Additionen in
                # derselben Reihenfolge wie mit einem Feld je Verschiebung.
                stapel_x[mitte_zeile] = mitte
                gewichte_x[(*vorne, 0, 0)] = stapel_x[mitte_zeile]
            beruehrt_anker = [False] * stapel_anker.shape[0]
            beruehrt_x = [False] * stapel_x.shape[0]
            beruehrt_x[mitte_zeile] = mitte is not None
            for a, b in paare:
                k = self._brueckenkandidat(vorrat, a, b)
                # --- fuer alle Adjungierten dasselbe, und das ist das Teure
                (gemeinsam_k,) = _hoch_mehrere(
                    np.divide(k.wert, teiler_g, out=geteilt), (p - 1.0,), puffer_schicht
                )
                # Nur im Rahmen um die Zellen mit `gemeinsam_k != 0` rechnen:
                # Ausserhalb ist `c` unten exakt null (`gemeinsam_k` ist ein
                # Faktor, `vor_k` endlich), und ein Beitrag `0 * Gewicht`
                # aenderte die Summen nicht. Wo eine Spanne Leere trifft oder
                # das Gebiet verlaesst, ist der Kandidat null -- am Winkel bei
                # 1 mm ist der Rahmen im Mittel 41 % der Schicht (14.11.2026).
                # Ganz null: Das Paar faellt weg, wie bisher auch aus der
                # Reihenfolge der Verschiebungen unten.
                rahmen = _rahmen_von(gemeinsam_k != 0.0)
                if rahmen is None:
                    continue
                fy, fx = rahmen
                gemeinsam_k = gemeinsam_k[fy, fx]

                # kandidat = 1 - s^(1/q) mit s = Summe (1 - u)^P, also
                #   d kandidat / d u = (P/q) * s^(1/q - 1) * (1 - u)^(P-1).
                # Dieselbe Form, diesmal mit den Termen der Spanne; die
                # `(1 - u)^(P-1)` kommen als Gewichte aus der Normierung.
                # Reihenfolge der Terme wie `k.terme`: Anker -a, Anker b, Spanne.
                form = (a + b + 1, fy.stop - fy.start, fx.stop - fx.start)
                anzahl = form[0] * form[1] * form[2]
                stapel = stapel_flach[:anzahl].reshape(form)
                stapel[0] = vorrat.anker[-a][fy, fx]
                stapel[1] = vorrat.anker[b][fy, fx]
                stapel[2:] = vorrat.rho_stapel[a_max - a : a_max + b - 1, fy, fx]
                vor_k, _, gewichte = self._normierung(
                    stapel,
                    k.q,
                    mit_gewichten=True,
                    puffer=[f[:anzahl].reshape(form) for f in puffer_flach],
                    wurzel=k.wurzel[fy, fx],
                )
                if gewichte is None:
                    continue  # alle Terme null: vor_k ist null, es kaemen nur Nullen dazu

                c = gemeinsam_k * (p / k.q) * vor_k
                # `c * gewicht` je Term, auf dem ganzen Stapel in einem Zug (der
                # Puffer der Gewichte wird dabei ueberschrieben).
                np.multiply(c, gewichte, out=gewichte)
                stapel_anker[a_max - a, fy, fx] += gewichte[0]
                stapel_anker[a_max + b, fy, fx] += gewichte[1]
                stapel_x[a_max - a : a_max + b - 1, fy, fx] += gewichte[2:]
                # Neu beruehrte Verschiebungen eintragen, in der Reihenfolge der
                # Terme -- das ist die Reihenfolge des Zurueckstreuens.
                for zeile, v, ziel, beruehrt, stapel_ziel in (
                    (a_max - a, -a, gewichte_anker, beruehrt_anker, stapel_anker),
                    (a_max + b, b, gewichte_anker, beruehrt_anker, stapel_anker),
                ):
                    if not beruehrt[zeile]:
                        beruehrt[zeile] = True
                        ziel[(*vorne, v * dy, v * dx)] = stapel_ziel[zeile]
                for v in range(-(a - 1), b):
                    zeile = v + a_max - 1
                    if not beruehrt_x[zeile]:
                        beruehrt_x[zeile] = True
                        gewichte_x[(*vorne, v * dy, v * dx)] = stapel_x[zeile]
            if beruehrt_x[mitte_zeile]:
                mitte = stapel_x[mitte_zeile]

        return Brueckengewichte(
            vor, gemeinsam_gross, gewichte_anker, gewichte_x, richtung_vor, quer
        )

    def _richtung_vor(
        self,
        schicht: int,
        feld: np.ndarray,
        lauf: Durchlauf,
        vor: np.ndarray,
        teiler: np.ndarray,
    ) -> tuple[np.ndarray | None, np.ndarray | None, Quer | None]:
        """Mit `eine_richtung`: `d traeger / d B'_g` und die Teiler `B_g` der Kandidatengewichte.

        `traeger = (Stuetz^P + Summe_g B'_g^P)^(1/P)`, also `d traeger / d B'_g =
        vor * (B'_g / teiler)^(P-1)` in derselben normierten Form wie fuer den Stuetzterm.
        Der Kandidat k der Richtung g geht mit `(k / B_g)^(P-1)` in B_g ein; wo B_g null ist,
        sind auch alle Kandidaten null, und der Teiler 1 laesst sie dort null.
        Ohne `eine_richtung` beides `None`.
        """
        if not self.eine_richtung:
            return None, None, None
        quer = lauf.quer[schicht] if lauf.quer is not None else None
        if quer is None:
            quer = self._quer(lauf.richtungen[schicht], lauf.anker[schicht])
        richtung_vor = vor * _hoch(quer.stufen[-1] / teiler, self.p - 1.0)
        je = lauf.richtungen[schicht]
        return richtung_vor, np.where(je > 0.0, je, 1.0), quer

    def _kerndaten(self) -> dict:
        """Die Paare und Richtungen als Felder fuer die Numba-Kerne, einmal gebaut."""
        if self._kerndaten_cache is not None:
            return self._kerndaten_cache
        gruppen = self._brueckengruppen
        amax = np.array([a for _, a, _, _ in gruppen], dtype=np.int64)
        bmax = np.array([b for _, _, b, _ in gruppen], dtype=np.int64)
        paare = [
            (gi, a, b, self._q_paare[(a, b)])
            for gi, (_, _, _, ps) in enumerate(gruppen)
            for a, b in ps
        ]
        spanne_x = np.maximum(amax + bmax - 1, 1)
        daten = {
            "g_dy": np.array([r[0] for r, *_ in gruppen], dtype=np.int64),
            "g_dx": np.array([r[1] for r, *_ in gruppen], dtype=np.int64),
            "amax": amax,
            "off_a": np.concatenate([[0], np.cumsum(amax + bmax + 1)[:-1]]).astype(np.int64),
            "off_x": np.concatenate([[0], np.cumsum(spanne_x)[:-1]]).astype(np.int64),
            "p_g": np.array([g for g, _, _, _ in paare], dtype=np.int64),
            "p_a": np.array([a for _, a, _, _ in paare], dtype=np.int64),
            "p_b": np.array([b for _, _, b, _ in paare], dtype=np.int64),
            "p_q": np.array([q for _, _, _, q in paare], dtype=np.float64),
            "zeilen_a": int((amax + bmax + 1).sum()),
            "zeilen_x": int(spanne_x.sum()),
            "terme_max": int(max(a + b + 1 for _, a, b, _ in paare)),
            "gerade": self.p % 2.0 == 0.0,
            "p_ganz": bruecke_kerne.ganze_potenz(self.p),
        }
        daten["p_inv"] = 1.0 / daten["p_q"]
        self._kerndaten_cache = daten
        return daten

    def _bruecke_numba(
        self, anker: np.ndarray, rho: np.ndarray, je_richtung: bool = False
    ) -> np.ndarray | tuple[np.ndarray, np.ndarray]:
        """`_bruecke` mit dem Numba-Kern: bitgleich, ohne die Zwischenfelder je Verschiebung.

        Mit `je_richtung` kommt zusaetzlich der Term je Richtung zurueck (`_bruecke_je_richtung`).
        """
        d = self._kerndaten()
        aus = np.empty_like(rho)
        n_g = len(self._brueckengruppen) if je_richtung else 0
        je_aus = np.empty((n_g, *rho.shape))
        bruecke_kerne.vor_kern(
            (1.0 - anker) ** self.p,
            (1.0 - rho) ** self.p,
            d["g_dy"],
            d["g_dx"],
            d["p_g"],
            d["p_a"],
            d["p_b"],
            d["p_inv"],
            self.p,
            d["gerade"],
            aus,
            je_aus,
        )
        return (aus, je_aus) if je_richtung else aus

    def _brueckengewichte_numba(
        self, schicht: int, feld: np.ndarray, lauf: Durchlauf
    ) -> Brueckengewichte:
        """`_brueckengewichte` mit dem Numba-Kern; Abweichung gemessen 1e-15 relativ.

        Das aeussere glatte Minimum (`vor`, `gemeinsam_gross`) bleibt in NumPy, die Gewichte je
        Verschiebung kommen aus dem Kern. In den Woerterbuechern stehen alle Verschiebungen der
        Richtungen, auch solche ohne Beitrag (ein Feld aus Nullen).
        """
        d = self._kerndaten()
        gross_xi = lauf.gross_xis[schicht]
        anker = lauf.anker[schicht]
        bruecke = lauf.bruecken[schicht]
        rho = feld[schicht]
        p = self.p
        vor, teiler = self._normierter_anteil([gross_xi, bruecke], p)
        gemeinsam_gross = _hoch(gross_xi / teiler, p - 1.0)
        richtung_vor, teiler_je, quer = self._richtung_vor(schicht, feld, lauf, vor, teiler)
        n_g = len(self._brueckengruppen)
        ny, nx = rho.shape
        wa = np.zeros((d["zeilen_a"], ny, nx))
        wx = np.zeros((d["zeilen_x"], ny, nx))
        w0 = np.zeros((n_g, ny, nx))
        # Wo der Vorwaertslauf keinen Kandidaten ueber null fand, gibt es kein Gewicht.
        if teiler_je is None:
            traegt = np.repeat((bruecke > 0.0)[None], n_g, axis=0)
        else:
            traegt = lauf.richtungen[schicht] > 0.0
        bruecke_kerne.rueck_kern(
            1.0 - anker,
            1.0 - rho,
            np.repeat(teiler[None], n_g, axis=0) if teiler_je is None else teiler_je,
            d["g_dy"],
            d["g_dx"],
            d["amax"],
            d["off_a"],
            d["off_x"],
            d["p_g"],
            d["p_a"],
            d["p_b"],
            d["p_q"],
            p,
            d["p_ganz"],
            d["gerade"],
            d["gerade"],
            np.empty((ny, d["terme_max"])),
            np.empty((ny, d["terme_max"])),
            traegt,
            wa,
            wx,
            w0,
        )
        gewichte_anker: dict[tuple[int, ...], np.ndarray] = {}
        gewichte_x: dict[tuple[int, ...], np.ndarray] = {}
        if teiler_je is None:
            # Ein Traeger fuer alle Richtungen: v = 0 ist dieselbe Verschiebung, also eine Summe.
            gewichte_x[(0, 0)] = w0.sum(axis=0)
        for g, ((dy, dx), a_max, b_max, _) in enumerate(self._brueckengruppen):
            vorne = () if teiler_je is None else (g,)
            if teiler_je is not None:
                gewichte_x[(g, 0, 0)] = w0[g]
            zeile_a, zeile_x = int(d["off_a"][g]), int(d["off_x"][g])
            for v in [*range(-a_max, 0), *range(1, b_max + 1)]:
                gewichte_anker[(*vorne, v * dy, v * dx)] = wa[zeile_a + a_max + v]
            for v in range(-(a_max - 1), b_max):
                if v != 0:
                    gewichte_x[(*vorne, v * dy, v * dx)] = wx[zeile_x + v + a_max - 1]
        return Brueckengewichte(
            vor, gemeinsam_gross, gewichte_anker, gewichte_x, richtung_vor, quer
        )

    def _gewichte_voraus(
        self, feld: np.ndarray, lauf: Durchlauf, schichten: Sequence[int]
    ) -> Iterator[Brueckengewichte | None]:
        """Die Brueckengewichte der Schichten, in der Reihenfolge von `schichten`.

        Sie haengen nicht an den Adjungierten (`_brueckengewichte`) und sind das Teure der
        Rueckwaertsrechnung; die Schichten werden deshalb auf `THREADS` Threads vorweg gerechnet,
        hoechstens `2 * THREADS` Schichten voraus (Speicher). Unter `THREAD_SCHWELLE` Elementen
        liefert der Iterator `None` und `_bruecken_rueckwaerts` rechnet selbst, wie ohne Threads.
        Das Ergebnis ist in beiden Faellen **bitgleich**: dieselbe Rechnung je Schicht.
        """
        if self.kern == "numba" or self.gitter.nel < THREAD_SCHWELLE or len(schichten) < 2:
            for _ in schichten:
                yield None
            return
        with ThreadPoolExecutor(max_workers=THREADS, thread_name_prefix="ueberhang") as pool:
            offen: deque = deque()
            ankommende = iter(schichten)
            try:
                for _ in range(2 * THREADS):
                    schicht = next(ankommende, None)
                    if schicht is None:
                        break
                    offen.append(pool.submit(self._brueckengewichte, schicht, feld, lauf))
                while offen:
                    ergebnis = offen.popleft().result()
                    schicht = next(ankommende, None)
                    if schicht is not None:
                        offen.append(pool.submit(self._brueckengewichte, schicht, feld, lauf))
                    yield ergebnis
            finally:
                for zukunft in offen:
                    zukunft.cancel()

    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray:
        """Rueckwaertsableitung, Gleichung (13): von der obersten Schicht nach unten.

        Eine einzelne Ableitung ist der Sonderfall von `backward_many` mit
        einem Eintrag. Die Herleitung steht dort und nur dort.
        """
        return self.backward_many(x, [g])[0]

    def backward_many(self, x: np.ndarray, gs: Sequence[np.ndarray]) -> list[np.ndarray]:
        """Mehrere Ableitungen in **einem** Durchgang durch die Schichten.

        Die gedruckte Dichte einer Schicht haengt an allen Schichten darunter.
        Statt die volle Dreiecksmatrix aufzustellen -- Langelaar: "the
        computational cost and required memory become prohibitive" -- laeuft
        ein Multiplikator von oben nach unten durch, wie bei einem
        Zeitschrittproblem.

        **Warum mehrere auf einmal:** Siehe `_bruecken_rueckwaerts`. Gemessen
        am Bauteil aus `examples` bei 1 mm und drei Adjungierten: 44.121 ms
        einzeln gegen 16.804 ms in einem Gang, und bitgleich.
        """
        ableitungen = []
        for g in gs:
            ableitung = np.asarray(g, dtype=np.float64)
            if ableitung.shape != (self.n_aktiv,):
                raise ValueError(
                    f"Die Ableitung muss die Form ({self.n_aktiv},) haben, angegeben ist "
                    f"{ableitung.shape}."
                )
            ableitungen.append(ableitung)
        if not ableitungen:
            return []

        feld, lauf = self._lauf_zu(x)
        xi, gross_xis = lauf.xi, lauf.gross_xis

        gradient_xis = []
        for ableitung in ableitungen:
            voll = np.zeros(self.gitter.nel, dtype=np.float64)
            voll[self.zonen.aktiv] = ableitung
            # Geschuetzte Elemente: Ihr Ausgang ist rho, nicht xi -- der
            # unmittelbare Weg ueber xi entfaellt und kommt am Ende als Eins
            # auf rho dazu. Ueber die Stuetzung der Schichten darueber bleibt
            # xi dort trotzdem wirksam, und dieser Weg laeuft unveraendert.
            voll[self.lastschutz] = 0.0
            gradient_xis.append(voll.reshape(self._form))

        nach_x_liste = [np.zeros_like(feld) for _ in ableitungen]
        lams = [np.zeros_like(feld[0]) for _ in ableitungen]

        schichten = range(self._form[0] - 1, -1, -1)
        voraus = self._gewichte_voraus(
            feld, lauf, [s for s in schichten if s > self.bettschicht] if self.brueckenpaare else []
        )
        for schicht in schichten:
            # Feste und leere Elemente sind vorgegeben, nicht gerechnet: Ihre
            # gedruckte Dichte haengt von nichts ab, also endet der Weg hier.
            gesetzt = self._fest[schicht] | self._leer[schicht]
            lams = [
                np.where(gesetzt, 0.0, lam + gradient_xi[schicht])
                for lam, gradient_xi in zip(lams, gradient_xis, strict=True)
            ]

            if schicht == self.bettschicht:
                for nummer, lam in enumerate(lams):
                    if self.bett_als_schicht:
                        # Das Bett ist eine Vorgabe, keine Entwurfsvariable: Es
                        # bleibt nur die Ableitung des glatten Minimums nach x.
                        r = feld[schicht] - gross_xis[schicht]
                        nach_x_liste[nummer][schicht] = (
                            lam * 0.5 * (1.0 - r / np.sqrt(r * r + self.eps))
                        )
                    else:
                        # xi = x auf dem Bett, die Ableitung ist die Eins.
                        nach_x_liste[nummer][schicht] = lam
                break

            traeger = lauf.traeger[schicht]

            # 1) xi = smin(rho, traeger)
            r = feld[schicht] - traeger
            wurzel = np.sqrt(r * r + self.eps)
            nach_traeger_liste = []
            for nummer, lam in enumerate(lams):
                nach_x_liste[nummer][schicht] = lam * 0.5 * (1.0 - r / wurzel)
                nach_traeger_liste.append(lam * 0.5 * (1.0 + r / wurzel))

            if not self.brueckenpaare:
                nach_gross_xi_liste = nach_traeger_liste
            else:
                nach_gross_xi_liste = self._bruecken_rueckwaerts(
                    schicht, feld, lauf, nach_traeger_liste, nach_x_liste, next(voraus)
                )

            # Gleichung (14), zurueck auf die Stuetzelemente verteilt --
            # dieselbe Form wie im Brueckenterm, nur mit q statt P und den
            # Stuetztermen als `t_i`. Auch hier haengen die Potenzen nicht
            # vom Adjungiertenvektor ab.
            lams = self._smax_rueckwaerts(xi[schicht - 1], nach_gross_xi_liste)

        ergebnisse = [nach_x.ravel()[self.zonen.aktiv] for nach_x in nach_x_liste]
        if self.lastschutz.size:
            stellen = self._lastschutz_aktiv
            for ergebnis, ableitung in zip(ergebnisse, ableitungen, strict=True):
                ergebnis[stellen] += ableitung[stellen]
        return ergebnisse

    def _smax_rueckwaerts(
        self, unten: np.ndarray, ableitungen: Sequence[np.ndarray]
    ) -> list[np.ndarray]:
        """Gleichung (14) für die Stützung aus der Lage darunter."""
        terme = self._stuetzterme(unten)
        vorfaktor, teiler = self._normierter_anteil(terme, self.q)
        anteile = [_hoch(term / teiler, self.p - 1.0) for term in terme]
        ergebnisse = []
        for ableitung in ableitungen:
            gewicht = ableitung * self.p / self.q * vorfaktor
            lam = np.zeros_like(unten)
            for (dy, dx), anteil in zip(self.stuetzversaetze, anteile, strict=True):
                lam += _versetzt_zurueck(gewicht * anteil, int(dy), int(dx))
            ergebnisse.append(lam)
        return ergebnisse
