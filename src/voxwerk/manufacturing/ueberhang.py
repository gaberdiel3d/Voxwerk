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
from typing import NamedTuple

import numpy as np

from voxwerk.core import Gitter, Zonen
from voxwerk.design.stufen import Entwurfsstufe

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


class Durchlauf(NamedTuple):
    """Was ein Schichtdurchlauf hinterlaesst.

    Die Rueckwaertsrechnung braucht dieselben Zwischenwerte, die der
    Vorwaertslauf erzeugt hat; ein zweites Mal rechnen waere Verschwendung und
    eine Fehlerquelle.
    """

    xi: np.ndarray
    gross_xis: list[np.ndarray | None]
    """Je Schicht die maximal druckbare Dichte Xi (Stuetzung von unten), Gleichung (5)."""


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
    ):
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
            return np.zeros_like(groesster), np.ones_like(groesster)
        gilt = groesster > 0.0
        teiler = np.where(gilt, groesster, 1.0)
        normiert_je_term = np.divide(stapel, teiler, out=arbeit)
        (hoch_p,) = _hoch_mehrere(normiert_je_term, (self.p,), ())
        # Die Summe als Schleife in Termreihenfolge: Gleitkomma-Addition ist nicht assoziativ.
        normiert = np.zeros_like(groesster)
        for zeile in hoch_p:
            np.add(normiert, zeile, out=normiert)
        # Wo alle Terme null sind, ist auch die normierte Summe null; der
        # negative Exponent darf sie dort nicht sehen.
        sicher = np.where(gilt, normiert, 1.0)
        vorfaktor = np.where(gilt, teiler ** (self.p / q - 1.0) * sicher ** (1.0 / q - 1.0), 0.0)
        return vorfaktor, teiler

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
            if not mit_stuetzmaterial:
                xi[schicht] = self._zonen_setzen(self._smin(feld[schicht], gross_xi), schicht)
            gross_xis[schicht] = gross_xi

        return Durchlauf(xi, gross_xis)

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
            defizit = np.maximum(feld[z] - lauf.gross_xis[z], 0.0)
            if not defizit.any():
                continue
            summe += float(np.sum(defizit**2))
            nach_x[z] += 2.0 * defizit
            nach_traeger = [-2.0 * defizit]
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
        lams = [np.zeros_like(feld[0]) for _ in ableitungen]

        for schicht in range(self._form[0] - 1, -1, -1):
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

            # 1) xi = smin(rho, Xi)
            r = feld[schicht] - gross_xis[schicht]
            wurzel = np.sqrt(r * r + self.eps)
            nach_gross_xi_liste = []
            for nummer, lam in enumerate(lams):
                nach_x_liste[nummer][schicht] = lam * 0.5 * (1.0 - r / wurzel)
                nach_gross_xi_liste.append(lam * 0.5 * (1.0 + r / wurzel))

            # 2) Gleichung (14), zurueck auf die Stuetzelemente verteilt. Die
            # Potenzen haengen nicht vom Adjungiertenvektor ab.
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
