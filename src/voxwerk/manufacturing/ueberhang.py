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

from collections.abc import Sequence
from fractions import Fraction
from typing import NamedTuple

import numpy as np

from voxwerk.core import Gitter, Zonen
from voxwerk.core.rechenkern import waehle_kern
from voxwerk.design.stufen import Entwurfsstufe
from voxwerk.manufacturing import ueberhang_kern

# Zahlen, mit denen ein Abstand noch als "auf dem Kegelrand" gilt. Ohne das
# faellt tan(45 Grad) = 0,9999999999999999 knapp unter 1 und der Filter haette
# bei genau 45 Grad nur das Element darunter als Stuetze.
TOLERANZ = 1e-9

# Vorgabewerte der Arbeit, Abschnitt 3: "As default parameters for the smooth
# min/max operators, eps = 1e-4, P = 40 and xi_0 = 0,5 are used."
STRAFEXPONENT = 40.0
XI_0 = 0.5
EPSILON = 1e-4


Q_MAX = 6
"""Groesster Nenner q des Steigungsbruchs p/q, also hoechstens so viele Schichten je Fenster.

Konzept, Ueberhangfilter, "Winkel auf dem Würfelgitter" (Nutzerentscheidung 30.11.2026) [A]:
eine Rechen- und Winkelaufloesungsentscheidung, kein physikalischer Kennwert. Mit 6 liegt der
wirksame Winkel zwischen 10 und 80 Grad hoechstens rund 4 Grad unter dem eingegebenen; der
Filter kostet bei 60 Grad am Prototyp 115 statt 96 ms vorwärts je 500.000 Elemente
(docs/vorschlag_ueberhangwinkel.md)."""


def _pruefe_winkel(winkel_grad: float) -> float:
    if not 0.0 <= winkel_grad < 90.0:
        raise ValueError(
            f"Der Winkel muss zwischen 0 und 90 Grad liegen, angegeben ist {winkel_grad}."
        )
    return float(winkel_grad)


def steigungsbruch(winkel_grad: float) -> Fraction:
    """Der groesste Bruch p/q mit q <= `Q_MAX`, der tan(winkel) nicht ueberschreitet.

    Konzept (30.11.2026): Die Steigung wird auf diesen Bruch nach unten gerundet -- sichere
    Seite, denn ein zu kleiner Winkel laesst hoechstens zu viel Material stehen, ein zu grosser
    einen Ueberhang durch, den der Drucker nicht schafft. `TOLERANZ` faengt die Rundung von
    tan(45 Grad) = 0,9999999999999999 ab; ohne sie wuerde 45 Grad zu 5/6.
    """
    t = float(np.tan(np.radians(_pruefe_winkel(winkel_grad))))
    besser = Fraction(0, 1)
    for q in range(1, Q_MAX + 1):
        kandidat = Fraction(int(np.floor(q * t + TOLERANZ)), q)
        besser = max(besser, kandidat)
    return besser


def fensterradien(winkel_grad: float) -> tuple[int, ...]:
    """Der erlaubte Versatz ueber j Schichten, r_j = ceil(j * p/q) fuer j = 1 ... q.

    **Ganzzahlig, nicht j*p/q + (q-1)/q.** Auf einer Achse ist das dasselbe, in der Ebene nicht:
    Bei 30 Grad liesse der Radius 1,5 eine Treppe zu, die abwechselnd einen Schritt nach Osten
    und nach Norden geht (je zwei Schichten Wurzel 2), und die steht unter 35,26 Grad
    (Gegenbeispiel aus der Pruefung durch Codex, docs/vorschlag_ueberhangwinkel.md).
    """
    bruch = steigungsbruch(winkel_grad)
    p, q = bruch.numerator, bruch.denominator
    return tuple(-(-j * p // q) for j in range(1, q + 1))


def fensterversaetze(winkel_grad: float) -> list[np.ndarray]:
    """Je Fenster j die Versaetze (dy, dx) der Kreisscheibe dy^2 + dx^2 <= r_j^2, sortiert.

    Das erste Fenster bei 45 Grad sind das Element darunter und seine vier Seitennachbarn --
    Langelaar: "the element directly below the element, and the direct neighbours thereof", in
    3D "a support region of 5 or 9 elements". Die Sortierung ist dieselbe wie bis zum
    30.11.2026 (`stuetzversaetze`), damit der Filter bei einem Fenster bitgleich rechnet.
    """
    fenster = []
    for r in fensterradien(winkel_grad):
        versaetze = [
            (dy, dx)
            for dy in range(-r, r + 1)
            for dx in range(-r, r + 1)
            if dy * dy + dx * dx <= r * r
        ]
        fenster.append(np.array(sorted(versaetze), dtype=np.int64))
    return fenster


def stuetzversaetze(winkel_grad: float) -> np.ndarray:
    """Die Versaetze (dy, dx) des ersten Fensters, also in der Schicht direkt darunter."""
    return fensterversaetze(winkel_grad)[0]


def wirksamer_winkel(winkel_grad: float) -> float:
    """Der wirksame Winkel in Achsrichtung: atan(p/q) (`steigungsbruch`).

    Bis zum 30.11.2026 war das der groesste Winkel atan(|d|) eines ganzzahligen Nachbarabstands
    d in der Schicht darunter, und jeder Winkel unter 45 Grad wirkte wie 0 Grad. Diagonal ist die
    Regel strenger, siehe `diagonaler_winkel`.
    """
    bruch = steigungsbruch(winkel_grad)
    return float(np.degrees(np.arctan(bruch.numerator / bruch.denominator)))


def diagonaler_winkel(winkel_grad: float) -> float:
    """Der wirksame Winkel einer Wand unter 45 Grad zu den Achsen.

    Eine gerade Wand mit Normale n = (1, 1) kommt je Fenster j um hoechstens M_j = max(dx + dy)
    ueber die Scheibe S_j voran; die Steigung in Normalenrichtung ist min_j(M_j / j) / Wurzel 2
    (Herleitung in der Pruefung durch Codex). 45 Grad ergibt 35,26 Grad -- wie der Filter nach
    Langelaar es immer tat --, 30 Grad ergibt 19,47 Grad.
    """
    steigung = min(
        int((v[:, 0] + v[:, 1]).max()) / j
        for j, v in enumerate(fensterversaetze(winkel_grad), start=1)
    )
    return float(np.degrees(np.arctan(steigung / np.sqrt(2.0))))


def ueberhangregel(winkel_grad: float) -> str:
    """Die Filterregel als Text fuer die Kennung eines Laufs, z. B. 'Schichten 2, Steigung 1/2'.

    Konzept (30.11.2026): Gespeicherte Ergebnisse behalten ihre Filterregel; ein Fortsetzen oder
    Neufertigstellen mit anderer Regel wird gemeldet. Deshalb steht die Regel in der Kennung.
    """
    bruch = steigungsbruch(winkel_grad)
    return f"Schichten {bruch.denominator}, Steigung {bruch.numerator}/{bruch.denominator}"


def regel_wie_vor_dem_30_11(winkel_grad: float) -> bool:
    """Ob die Regel bei diesem Winkel dieselben Stuetzen nimmt wie bis zum 30.11.2026.

    Bis dahin war der Stuetzbereich die Schicht darunter mit allen Versaetzen bis zum groessten
    ganzzahligen Nachbarabstand d <= tan(winkel). Gleich ist das nur bei einem Fenster mit
    derselben Scheibe -- etwa 0 und 45 Grad und atan 2, nicht aber 54,7 Grad (atan Wurzel 2).
    Gebraucht fuer Checkpoints aelterer Laeufe, die noch keine Regel in der Kennung tragen.
    """
    fenster = fensterversaetze(winkel_grad)
    if len(fenster) != 1:
        return False
    grenze = float(np.tan(np.radians(winkel_grad))) + TOLERANZ
    weite = int(np.ceil(grenze))
    alt = {
        (dy, dx)
        for dy in range(-weite, weite + 1)
        for dx in range(-weite, weite + 1)
        if np.hypot(dx, dy) <= grenze
    }
    return alt == {(int(dy), int(dx)) for dy, dx in fenster[0]}


def anzeigewinkel(winkel_grad: float) -> float:
    """Der Winkel fuer die Anzeige: von der Waagerechten statt von der Senkrechten.

    Nutzer, 05.12.2026: Bambu Studio, OrcaSlicer und PrusaSlicer messen den Schwellwinkel fuer
    Stuetzen von der Waagerechten (Cura von der Senkrechten); Voxwerk zeigt ihn wie die
    verbreiteten. Intern und in den Dateien bleibt er von der Senkrechten, alte Projekte gelten
    also unveraendert. Die Umrechnung 90 - w ist ihre eigene Umkehrung (Anzeige -> intern ebenso).
    Anzeige 0 Grad = kein Filter, 90 Grad = nur senkrechte Waende.
    """
    return 90.0 - winkel_grad


def winkelhinweis(winkel_grad: float) -> str | None:
    """Der Satz fuer Pruefansicht und Konfiguration: eingestellt, axial und diagonal wirksam.

    Konzept (30.11.2026): Die Regel ist nicht richtungsgleich; der Nutzer soll vor dem Lauf
    sehen, was sie an seinem Bauteil zulaesst. Bei 0 Grad (intern) gibt es nichts zu sagen.
    Der Text nennt die Winkel von der Waagerechten (`anzeigewinkel`).
    """
    if _pruefe_winkel(winkel_grad) == 0.0:
        return None
    return (
        f"Überhangwinkel {anzeigewinkel(winkel_grad):.3g} Grad (von der Waagerechten): auf dem "
        f"Voxelraster wirksam axial {anzeigewinkel(wirksamer_winkel(winkel_grad)):.1f} Grad, "
        f"diagonal {anzeigewinkel(diagonaler_winkel(winkel_grad)):.1f} Grad (Schichten im "
        f"Stützbereich: {steigungsbruch(winkel_grad).denominator})."
    )


def darstellbare_winkel(bis_grad: float = 80.0) -> list[float]:
    """Die wirksamen Winkel (Achsrichtung), die die Regel bis `bis_grad` annehmen kann.

    Das sind die atan(p/q) mit q <= `Q_MAX`. Bis zum 30.11.2026 waren es nur die Nachbarabstaende
    0, 1, Wurzel 2, 2 ... in der Schicht darunter -- Langelaar: "The overhang angle is fixed at
    45 degrees, although this can be adjusted by changing the element aspect ratios."
    """
    t = float(np.tan(np.radians(_pruefe_winkel(bis_grad)))) + TOLERANZ
    brueche = {
        Fraction(p, q) for q in range(1, Q_MAX + 1) for p in range(0, int(np.floor(q * t)) + 1)
    }
    return [float(np.degrees(np.arctan(b.numerator / b.denominator))) for b in sorted(brueche)]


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

    **Warum.** Der Rueckwaertsweg bildet je Schicht Potenzen mit Exponent 39
    -- ueber Feldern von nur 4.131 Zellen (eine Schicht des Bauteils aus
    `examples` bei 1 mm). Gemessen (03.11.2026, damals mit Brueckenterm):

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

    **Warum.** Entstanden fuer den Brueckenterm (bis 30.11.2026), der je Term
    `u^P` und `u^(P-1)` brauchte. Heute rechnet hier nur noch je ein Exponent;
    die Funktion bleibt, weil `_hoch` und die Normierung bitgleich zu ihr sind.

    **Nicht** `u^P = u^(P-1) * u`: mathematisch gleich, aber eine andere
    Rundung.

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

    fenster = fensterversaetze(winkel_grad)
    erreichbar = np.zeros(form, dtype=bool)

    # Die unterste Schicht mit Material liegt auf dem Bett und ist getragen --
    # dieselbe Festlegung wie `Ueberhangfilter.bettschicht`.
    mit_material = koerper.reshape(form[0], -1).any(axis=1)
    if not mit_material.any():
        return np.zeros(gitter.nel, dtype=bool)
    bett = int(np.argmax(mit_material))
    erreichbar[bett] = koerper[bett]

    # Je Fenster j: getragen, wenn in Schicht i-j erreichbares Material in der Scheibe S_j liegt
    # (ODER ueber die Versaetze); alle Fenster muessen tragen (UND). Fenster unter dem Bett
    # entfallen, das Bett traegt.
    for schicht in range(bett + 1, form[0]):
        getragen = np.ones(form[1:], dtype=bool)
        for j, versaetze in enumerate(fenster, start=1):
            if schicht - j < bett:
                break
            im_fenster = np.zeros(form[1:], dtype=bool)
            for dy, dx in versaetze:
                im_fenster |= _versetzt(erreichbar[schicht - j], int(dy), int(dx))
            getragen &= im_fenster
        erreichbar[schicht] = koerper[schicht] & getragen

    return (koerper & ~erreichbar).reshape(gitter.nel)


class Durchlauf(NamedTuple):
    """Was ein Schichtdurchlauf hinterlaesst.

    Die Rueckwaertsrechnung braucht dieselben Zwischenwerte, die der
    Vorwaertslauf erzeugt hat; ein zweites Mal rechnen waere Verschwendung und
    eine Fehlerquelle.
    """

    xi: np.ndarray
    gross_xis: list[np.ndarray | None]
    """Je Schicht die Tragfaehigkeit C (bei einem Fenster Xi aus Gleichung (5))."""
    fensterwerte: list[list[np.ndarray] | None]
    """Je Schicht die glatten Maxima Xi^(j) der Fenster, die nicht unter das Bett reichen."""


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
        n_stuetzen: int | None = None,
        lastschutz: np.ndarray | Sequence[int] | None = None,
        kern: str = "automatisch",
    ):
        # Rechenkern des Rueckwegs (Gleichung 14): "numba" (`ueberhang_kern`), "numpy" oder
        # "automatisch" (Numba, wenn installiert). Unbekannt oder "numba" ohne Numba: Fehler.
        self.kern = waehle_kern(kern)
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

        self.gitter = gitter
        self.zonen = zonen
        self.winkel_grad = float(winkel_grad)
        self.wirksamer_winkel_grad = wirksamer_winkel(winkel_grad)
        self.diagonaler_winkel_grad = diagonaler_winkel(winkel_grad)
        self.steigungsbruch = steigungsbruch(winkel_grad)
        self.fenster = fensterversaetze(winkel_grad)
        """Je Fenster j = 1 ... q die Versaetze in Schicht i-j (Konzept, 30.11.2026)."""
        self.stuetzversaetze = self.fenster[0]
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
        elif len(self.fenster) > 1:
            raise ValueError(
                "Eine abweichende Zahl der wirksamen Stützen gibt es nur bei einem Fenster "
                f"(Winkel 0 Grad, 45 Grad oder atan einer ganzen Zahl); bei {winkel_grad} Grad "
                f"sind es {len(self.fenster)} Fenster."
            )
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
        # Je Fenster sein eigenes Q aus der Zahl seiner Versaetze, Gleichung (6).
        zahlen = [n_s] + [len(v) for v in self.fenster[1:]]
        self.qs = [self.p + np.log(n) / np.log(self.xi_0) for n in zahlen]
        self.backshifts = [
            n ** (1.0 / q) * self.shift ** (self.p / q) * 0.95 if self.shift > 0.0 else 0.0
            for n, q in zip(zahlen, self.qs, strict=True)
        ]
        self.q = self.qs[0]
        self.backshift = self.backshifts[0]
        # Versaetze, die ganz aus dem Gitter fuehren, tragen bei shift = 0 nur 0^P = 0 bei -- in
        # der Summe ein exaktes Nichts. Sie zu ueberspringen aendert kein Bit und spart bei
        # grossen Winkeln auf schmalen Gittern viel. Mit shift > 0 tragen sie shift^P bei.
        if self.shift > 0.0:
            self._wirksame_fenster = list(self.fenster)
        else:
            self._wirksame_fenster = [
                v[(np.abs(v[:, 0]) < gitter.nely) & (np.abs(v[:, 1]) < gitter.nelx)]
                for v in self.fenster
            ]

        # Der letzte Durchlauf samt der Stelle, an der er gilt. Siehe
        # `_lauf_zu`.
        self._gemerkt: tuple[np.ndarray, np.ndarray, Durchlauf] | None = None
        self._zonenbezug_gemerkt: tuple[np.ndarray, np.ndarray] | None = None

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

    def _stuetzterme(self, unten: np.ndarray, fenster: int = 0) -> list[np.ndarray]:
        """Die Terme `xi + shift` ueber den Stuetzbereich eines Fensters, einer je Versatz."""
        return [
            _versetzt(unten, int(dy), int(dx)) + self.shift
            for dy, dx in self._wirksame_fenster[fenster]
        ]

    def _smax(
        self, unten: np.ndarray, fenster: int = 0, hoch: np.ndarray | None = None
    ) -> np.ndarray:
        """Glattes Maximum ueber den Stuetzbereich, Gleichung (5).

        Die Summe wird **nicht** mit zurueckgegeben, obwohl Gleichung (14) sie
        braucht: Dort wird nicht die rohe Summe gebraucht, sondern ihre auf den
        groessten Term normierte Fassung (siehe `_normierter_anteil`). Die
        Rueckwaertsrechnung bildet sie aus `_stuetzterme` neu -- fuenf
        Verschiebungen je Schicht, und dafuer eine Stelle weniger, an der zwei
        Groessen auseinanderlaufen koennen.
        """
        summe = np.zeros_like(unten)
        if self.shift > 0.0:
            for term in self._stuetzterme(unten, fenster):
                summe += term**self.p
        else:
            # **Die Potenz je Quellschicht einmal**, dann nur verschoben aufaddiert (Vorschlag aus
            # der Pruefung durch Codex). Bitgleich zu `_versetzt(unten) ** P` je Versatz: jedes
            # Element bekommt dieselbe Potenz derselben Zahl, und ausserhalb des Gitters kaeme
            # 0^P = 0 dazu, also nichts. Mit shift > 0 waere es dort shift^P; dann der alte Weg.
            if hoch is None:
                hoch = unten**self.p
            ny, nx = unten.shape
            for dy, dx in self._wirksame_fenster[fenster]:
                bereich = _ausschnitt(ny, nx, int(dy), int(dx))
                if bereich is not None:
                    y, x, y_v, x_v = bereich
                    summe[y, x] += hoch[y_v, x_v]
        return summe ** (1.0 / self.qs[fenster]) - self.backshifts[fenster]

    def _traeger(
        self, quellen: np.ndarray, schicht: int, hoch: dict[int, np.ndarray] | None = None
    ) -> tuple[np.ndarray, list[np.ndarray]]:
        """Tragfaehigkeit C einer Schicht und die glatten Maxima der Fenster.

        Konzept (30.11.2026): Fenster j sieht die Schicht `schicht - j` mit der Scheibe S_j;
        C ist das glatte Minimum der Fenster **in der Reihenfolge j = 1 ... q** (das glatte
        Minimum ist nicht assoziativ: smin(smin(1, 0), 1) = 0,00995, smin(smin(1, 1), 0) =
        0,00498). Fenster, die unter die Bettschicht reichen, entfallen. Bei einem Fenster ist C
        das glatte Maximum aus Gleichung (5), genau wie bis zum 30.11.2026.
        """
        werte = []
        for j in range(1, len(self.fenster) + 1):
            if schicht - j < self.bettschicht:
                break
            quelle = schicht - j
            potenz = None
            if hoch is not None and self.shift == 0.0:
                # Je Quellschicht einmal: sie dient bis zu q Schichten darueber als Stuetze.
                potenz = hoch.get(quelle)
                if potenz is None:
                    potenz = hoch[quelle] = quellen[quelle] ** self.p
            werte.append(self._smax(quellen[quelle], j - 1, potenz))
        traeger = werte[0]
        for wert in werte[1:]:
            traeger = self._smin(traeger, wert)
        return traeger, werte

    def _traeger_rueckwaerts(
        self,
        quellen: np.ndarray,
        schicht: int,
        fensterwerte: list[np.ndarray],
        ableitungen: Sequence[np.ndarray],
    ) -> list[tuple[int, list[np.ndarray]]]:
        """Die Ableitungen nach C zurueck auf die Quellschichten der Fenster.

        Rueckwaerts durch die Faltung C_1 = Xi^(1), C_k = smin(C_(k-1), Xi^(k)): fuer
        k = q ... 2 geht der Anteil 1/2 (1 + r/w) an Xi^(k), der Rest 1/2 (1 - r/w) weiter an
        C_(k-1), mit r = C_(k-1) - Xi^(k) und w = sqrt(r^2 + eps). Jedes Xi^(k) dann ueber
        Gleichung (14) auf die Schicht `schicht - k`. Zurueck kommen (Quellschicht, je Ableitung
        ein Feld).
        """
        weiter = list(ableitungen)
        je_fenster: list[list[np.ndarray]] = [[] for _ in fensterwerte]
        if len(fensterwerte) > 1:
            stufen = [fensterwerte[0]]
            for wert in fensterwerte[1:-1]:
                stufen.append(self._smin(stufen[-1], wert))
            for k in range(len(fensterwerte) - 1, 0, -1):
                rest = stufen[k - 1] - fensterwerte[k]
                anteil = rest / np.sqrt(rest * rest + self.eps)
                je_fenster[k] = [a * 0.5 * (1.0 + anteil) for a in weiter]
                weiter = [a * 0.5 * (1.0 - anteil) for a in weiter]
        je_fenster[0] = weiter
        return [
            (schicht - k - 1, self._smax_rueckwaerts(quellen[schicht - k - 1], je_fenster[k], k))
            for k in range(len(fensterwerte))
        ]

    def _smin(self, x: np.ndarray, gross_xi: np.ndarray) -> np.ndarray:
        """Glattes Minimum aus gewuenschter und maximal druckbarer Dichte, Gl. (3)."""
        r = x - gross_xi
        return (x + gross_xi - np.sqrt(r * r + self.eps) + np.sqrt(self.eps)) / 2.0

    def _normierter_anteil(
        self, terme: list[np.ndarray], q: float
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Der beschraenkte Teil von `t_i^(P-1) * (Summe t^P)^(1/q - 1)`.

        Dieser Ausdruck steht in Gleichung (14). Die beiden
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
        """
        stapel = np.stack(terme)
        # Der groesste **Betrag**, nicht der groesste Wert: Die gedruckte
        # Dichte darf 1 um bis zu sqrt(eps)/2 ueberschiessen, also wird
        # `1 - rho` negativ. Waere das Maximum dann ein winziger positiver
        # Term, blaehte die Division die negativen auf, bis ihre vierzigste
        # Potenz ueberlaeuft -- einmal mehr ein Nenner, der nicht null ist und
        # trotzdem nicht traegt. Mit dem Betrag bleibt jedes `t_j/M` in
        # [-1, 1]. Die Identitaet gilt unveraendert: P ist gerade, die Summe
        # also vorzeichenfrei, und P-1 ist ungerade, das Vorzeichen von `t_i`
        # bleibt damit in `(t_i/M)^(P-1)` erhalten.
        arbeit = np.empty_like(stapel)
        groesster = np.abs(stapel, out=arbeit).max(axis=0)
        if not np.any(groesster):
            return np.zeros_like(groesster), np.ones_like(groesster), np.zeros_like(stapel)
        gilt = groesster > 0.0
        teiler = np.where(gilt, groesster, 1.0)
        normiert_je_term = np.divide(stapel, teiler, out=arbeit)
        # (t/M)^P fuer die Summe und (t/M)^(P-1) fuer Gleichung (14) aus **einer** Quadratkette
        # und demselben Quotienten t/M -- bitgleich zu zwei getrennten Aufrufen (`_hoch_mehrere`),
        # bei grossen Fenstern (60 Grad: 143 Versaetze) aber ein Quotient und eine Kette weniger.
        hoch_p, hoch_p_1 = _hoch_mehrere(normiert_je_term, (self.p, self.p - 1.0), ())
        # Die Summe als Schleife in Termreihenfolge: Gleitkomma-Addition ist nicht assoziativ.
        normiert = np.zeros_like(groesster)
        for zeile in hoch_p:
            np.add(normiert, zeile, out=normiert)
        # Wo alle Terme null sind, ist auch die normierte Summe null; der
        # negative Exponent darf sie dort nicht sehen.
        sicher = np.where(gilt, normiert, 1.0)
        vorfaktor = np.where(gilt, teiler ** (self.p / q - 1.0) * sicher ** (1.0 / q - 1.0), 0.0)
        return vorfaktor, teiler, hoch_p_1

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
        fensterwerte: list[list[np.ndarray] | None] = [None] * schichten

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

        hoch: dict[int, np.ndarray] = {}
        for schicht in range(bett + 1, self._form[0]):
            # Potenzen von Schichten, die kein Fenster mehr erreicht, werden frei.
            hoch.pop(schicht - len(self.fenster) - 1, None)
            gross_xi, werte = self._traeger(xi, schicht, hoch)
            if not mit_stuetzmaterial:
                xi[schicht] = self._zonen_setzen(self._smin(feld[schicht], gross_xi), schicht)
            gross_xis[schicht] = gross_xi
            fensterwerte[schicht] = werte

        return Durchlauf(xi, gross_xis, fensterwerte)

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
                bezug[z] = self._traeger(voll, z)[0]
                eigen = self._traeger(nur_zone, z)[0]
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
        Stütze wie im Filter das glatte Maximum über die Lage darunter.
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
            stuetze, werte = self._traeger(feld, z)
            defizit = np.where(unterseite[z], np.maximum(bezug[z] - stuetze, 0.0), 0.0)
            if not defizit.any():
                continue
            summe += float(np.sum(defizit**2))
            for quelle, (beitrag,) in self._traeger_rueckwaerts(feld, z, werte, [-2.0 * defizit]):
                nach[quelle] += beitrag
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
            defizit = np.maximum(feld[z] - lauf.gross_xis[z], 0.0)
            if not defizit.any():
                continue
            summe += float(np.sum(defizit**2))
            nach_x[z] += 2.0 * defizit
            nach_traeger = [-2.0 * defizit]
            if len(self.fenster) == 1 and len(self.stuetzversaetze) == 1 and self.q == self.p:
                # Mit ausschließlich senkrechtem Kontakt ist smax(rho) = rho
                # auch bei rho = 0 (einseitige Ableitung am unteren Rand).
                nach_x[z - 1] += nach_traeger[0]
            else:
                for quelle, (beitrag,) in self._traeger_rueckwaerts(
                    feld, z, lauf.fensterwerte[z], nach_traeger
                ):
                    nach_x[quelle] += beitrag
        grundriss = max(1, np.count_nonzero(np.any(~self._leer, axis=0)))
        return summe / grundriss, nach_x.ravel()[self.zonen.aktiv] / grundriss

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Gedruckte Dichte der aktiven Elemente, Form (n_aktiv,)."""
        return self.gedruckte_dichte(x)[self.zonen.aktiv]

    # ----------------------------------------------------------------- #
    # Rueckwaerts
    # ----------------------------------------------------------------- #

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

        **Warum mehrere auf einmal:** Die Potenzen der Stuetzterme haengen nicht
        an der Adjungierten und werden je Schicht einmal fuer alle gerechnet.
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
        # Was aus den Schichten darueber schon angekommen ist, je Schicht und Ableitung. Mit
        # mehreren Fenstern traegt eine Schicht zu bis zu q Schichten darunter bei. Der erste
        # Beitrag wird uebernommen, weitere addiert -- bei einem Fenster rechnet das bitgleich
        # wie der Multiplikator aus der einen Schicht darueber bis zum 30.11.2026.
        zufluss: list[list[np.ndarray | None]] = [[None] * self._form[0] for _ in ableitungen]

        for schicht in range(self._form[0] - 1, -1, -1):
            # Feste und leere Elemente sind vorgegeben, nicht gerechnet: Ihre
            # gedruckte Dichte haengt von nichts ab, also endet der Weg hier.
            gesetzt = self._fest[schicht] | self._leer[schicht]
            lams = []
            for nummer, gradient_xi in enumerate(gradient_xis):
                angekommen = zufluss[nummer][schicht]
                if angekommen is None:
                    angekommen = np.zeros_like(feld[0])
                lams.append(np.where(gesetzt, 0.0, angekommen + gradient_xi[schicht]))
                zufluss[nummer][schicht] = None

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

            # 1) xi = smin(rho, Xi)
            r = feld[schicht] - gross_xis[schicht]
            wurzel = np.sqrt(r * r + self.eps)
            nach_gross_xi_liste = []
            for nummer, lam in enumerate(lams):
                nach_x_liste[nummer][schicht] = lam * 0.5 * (1.0 - r / wurzel)
                nach_gross_xi_liste.append(lam * 0.5 * (1.0 + r / wurzel))

            # 2) Durch die Faltung der Fenster und Gleichung (14) zurueck auf die
            # Stuetzelemente der Quellschichten. Die Potenzen haengen nicht vom
            # Adjungiertenvektor ab.
            for quelle, beitraege in self._traeger_rueckwaerts(
                xi, schicht, lauf.fensterwerte[schicht], nach_gross_xi_liste
            ):
                for nummer, beitrag in enumerate(beitraege):
                    alt = zufluss[nummer][quelle]
                    zufluss[nummer][quelle] = beitrag if alt is None else alt + beitrag

        ergebnisse = [nach_x.ravel()[self.zonen.aktiv] for nach_x in nach_x_liste]
        if self.lastschutz.size:
            stellen = self._lastschutz_aktiv
            for ergebnis, ableitung in zip(ergebnisse, ableitungen, strict=True):
                ergebnis[stellen] += ableitung[stellen]
        return ergebnisse

    def _smax_rueckwaerts(
        self, unten: np.ndarray, ableitungen: Sequence[np.ndarray], fenster: int = 0
    ) -> list[np.ndarray]:
        """Gleichung (14) für die Stützung eines Fensters aus seiner Quellschicht."""
        q = self.qs[fenster]
        if self.kern == "numba":
            return ueberhang_kern.smax_rueckwaerts(
                unten,
                self._wirksame_fenster[fenster],
                self.shift,
                self.p,
                q,
                list(ableitungen),
                GROESSTE_GANZE_POTENZ,
            )
        terme = self._stuetzterme(unten, fenster)
        vorfaktor, teiler, anteile = self._normierter_anteil(terme, q)
        ergebnisse = []
        for ableitung in ableitungen:
            gewicht = ableitung * self.p / q * vorfaktor
            lam = np.zeros_like(unten)
            for (dy, dx), anteil in zip(self._wirksame_fenster[fenster], anteile, strict=True):
                lam += _versetzt_zurueck(gewicht * anteil, int(dy), int(dx))
            ergebnisse.append(lam)
        return ergebnisse
