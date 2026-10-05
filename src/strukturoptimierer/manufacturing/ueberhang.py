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

import numpy as np

from strukturoptimierer.core import Gitter, Zonen
from strukturoptimierer.design.stufen import Entwurfsstufe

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


def _versetzt(feld: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """`aus[y, x] = feld[y + dy, x + dx]`, ausserhalb des Gitters null.

    Null ausserhalb ist richtig und nicht nur bequem: Dort liegt kein Material,
    das stuetzen koennte. Langelaar laesst am Rand die fehlenden Elemente aus
    der Maximumsbildung weg -- und ein Beitrag 0^P ist genau das.
    """
    aus = np.zeros_like(feld)
    ny, nx = feld.shape
    ya, yb = max(0, -dy), min(ny, ny - dy)
    xa, xb = max(0, -dx), min(nx, nx - dx)
    if ya < yb and xa < xb:
        aus[ya:yb, xa:xb] = feld[ya + dy : yb + dy, xa + dx : xb + dx]
    return aus


def _versetzt_zurueck(wert: np.ndarray, dy: int, dx: int) -> np.ndarray:
    """Die Adjungierte von `_versetzt`: streut zurueck, wo eingesammelt wurde."""
    aus = np.zeros_like(wert)
    ny, nx = wert.shape
    ya, yb = max(0, -dy), min(ny, ny - dy)
    xa, xb = max(0, -dx), min(nx, nx - dx)
    if ya < yb and xa < xb:
        aus[ya + dy : yb + dy, xa + dx : xb + dx] = wert[ya:yb, xa:xb]
    return aus


class Ueberhangfilter(Entwurfsstufe):
    """Macht aus der gewuenschten Dichte die gedruckte.

    Die Stufe arbeitet wie die anderen auf dem Vektor der aktiven Elemente und
    streut intern in das Gitter `(nelz, nely, nelx)`. Die Druckrichtung ist z,
    also die erste Achse dieses Feldes; Schicht 0 liegt auf dem Bett.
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
    ):
        if zonen.nel != gitter.nel:
            raise ValueError(
                f"Die Zonen beschreiben {zonen.nel} Elemente, das Gitter hat {gitter.nel}."
            )
        if not 0.0 <= winkel_grad < 90.0:
            raise ValueError(
                f"Der Ueberhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist "
                f"{winkel_grad}. Ab 90 Grad waere jede Lage gestuetzt und der Filter wirkungslos."
            )
        if not 0.0 < xi_0 < 1.0:
            raise ValueError(
                f"xi_0 muss zwischen 0 und 1 liegen, angegeben ist {xi_0}. Bei 1 waere "
                "log(xi_0) null und Q nicht definiert."
            )
        if p <= 1.0:
            raise ValueError(f"Der Strafexponent P muss groesser als 1 sein, angegeben ist {p}.")
        if eps < 0.0 or shift < 0.0:
            raise ValueError("eps und shift duerfen nicht negativ sein.")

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
        n_s = len(self.stuetzversaetze)
        self.q = self.p + np.log(n_s) / np.log(self.xi_0)
        self.backshift = (
            n_s ** (1.0 / self.q) * self.shift ** (self.p / self.q) * 0.95
            if self.shift > 0.0
            else 0.0
        )

        self._form = (gitter.nelz, gitter.nely, gitter.nelx)
        self._fest = zonen.fest.reshape(self._form)
        self._leer = zonen.leer.reshape(self._form)

    @property
    def n_aktiv(self) -> int:
        """Zahl der Entwurfsvariablen."""
        return self.zonen.n_aktiv

    # ----------------------------------------------------------------- #
    # Die beiden glatten Operatoren
    # ----------------------------------------------------------------- #

    def _smax(self, unten: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Glattes Maximum ueber den Stuetzbereich, Gleichung (5).

        Gibt ausser dem Ergebnis auch die Summe zurueck -- die Ableitung
        (Gleichung 14) braucht sie, und zweimal rechnen waere Verschwendung.
        """
        summe = np.zeros_like(unten)
        for dy, dx in self.stuetzversaetze:
            summe += (_versetzt(unten, int(dy), int(dx)) + self.shift) ** self.p
        return summe ** (1.0 / self.q) - self.backshift, summe

    def _smin(self, x: np.ndarray, gross_xi: np.ndarray) -> np.ndarray:
        """Glattes Minimum aus gewuenschter und maximal druckbarer Dichte, Gl. (3)."""
        r = x - gross_xi
        return (x + gross_xi - np.sqrt(r * r + self.eps) + np.sqrt(self.eps)) / 2.0

    # ----------------------------------------------------------------- #
    # Vorwaerts
    # ----------------------------------------------------------------- #

    def _volles_feld(self, x: np.ndarray) -> np.ndarray:
        """Die gewuenschte Dichte als Gitterfeld, mit Zonen eingetragen."""
        werte = np.asarray(x, dtype=np.float64)
        if werte.shape != (self.n_aktiv,):
            raise ValueError(
                f"Die Entwurfsvariablen muessen die Form ({self.n_aktiv},) haben, angegeben "
                f"ist {werte.shape}."
            )
        voll = np.zeros(self.gitter.nel, dtype=np.float64)
        voll[self.zonen.aktiv] = werte
        feld = voll.reshape(self._form)
        feld[self._fest] = 1.0
        feld[self._leer] = 0.0
        return feld

    def gedruckte_dichte(self, x: np.ndarray) -> np.ndarray:
        """Das volle Feld der gedruckten Dichte, Form (nel,).

        Feste Elemente stehen darin mit 1 und leere mit 0 -- deshalb aendert
        die Zonenmaske danach nichts mehr. Langelaar verlangt, dass der
        AM-Filter die letzte Stufe ist ("otherwise subsequent filtering
        operations could result in unprintable geometries"); dass das Setzen
        danach wirkungslos bleibt, ist genau die Bedingung dafuer.
        """
        return self._durchlauf(self._volles_feld(x))[0].ravel()

    def _zonen_setzen(self, schicht: np.ndarray, nummer: int) -> np.ndarray:
        """Feste Elemente auf 1, leere auf 0 -- **in** der Schicht, nicht danach.

        Das muss waehrend des Durchlaufs geschehen, nicht am Ende: Eine
        geschuetzte Zone soll die Schicht ueber sich stuetzen, und dafuer muss
        ihre 1 schon dastehen, wenn die naechste Schicht gerechnet wird.
        """
        schicht = np.where(self._fest[nummer], 1.0, schicht)
        return np.where(self._leer[nummer], 0.0, schicht)

    def _durchlauf(
        self, feld: np.ndarray
    ) -> tuple[np.ndarray, list[np.ndarray | None], list[np.ndarray | None]]:
        """Schicht fuer Schicht nach oben.

        Gibt die gedruckte Dichte zurueck und, je Schicht, die maximal
        druckbare Dichte Xi und die Summe aus Gleichung (5). Beides braucht die
        Rueckwaertsrechnung; ein zweites Mal rechnen waere Verschwendung und
        eine Fehlerquelle, weil es genau dieselben Werte sein muessen.
        """
        xi = np.zeros_like(feld)
        gross_xis: list[np.ndarray | None] = [None]
        summen: list[np.ndarray | None] = [None]

        # Schicht 0 liegt auf dem Bett. Langelaar: "all elements supported by
        # the base plate (i = 1) can be printed", also xi_1 = x_1 -- nicht
        # ueber das glatte Minimum, das hier einen Rest hinterlassen wuerde.
        if self.bett_als_schicht:
            # Das Bett ist ueberall 1, auch neben dem Bauteil -- die
            # Druckplatte endet nicht an der Grundflaeche. Randelemente haben
            # damit genauso viele Stuetzen wie innere, und das glatte Maximum
            # ist fuer jedes Element dieselbe Zahl.
            n_s = len(self.stuetzversaetze)
            summe = np.full_like(feld[0], n_s * (1.0 + self.shift) ** self.p)
            gross_xi = summe ** (1.0 / self.q) - self.backshift
            xi[0] = self._zonen_setzen(self._smin(feld[0], gross_xi), 0)
            gross_xis[0], summen[0] = gross_xi, summe
        else:
            xi[0] = self._zonen_setzen(feld[0], 0)

        for schicht in range(1, self._form[0]):
            gross_xi, summe = self._smax(xi[schicht - 1])
            xi[schicht] = self._zonen_setzen(self._smin(feld[schicht], gross_xi), schicht)
            gross_xis.append(gross_xi)
            summen.append(summe)

        return xi, gross_xis, summen

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Gedruckte Dichte der aktiven Elemente, Form (n_aktiv,)."""
        return self.gedruckte_dichte(x)[self.zonen.aktiv]

    # ----------------------------------------------------------------- #
    # Rueckwaerts
    # ----------------------------------------------------------------- #

    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray:
        """Rueckwaertsableitung, Gleichung (13): von der obersten Schicht nach unten.

        Die gedruckte Dichte einer Schicht haengt an allen Schichten darunter.
        Statt die volle Dreiecksmatrix aufzustellen -- Langelaar: "the
        computational cost and required memory become prohibitive" -- laeuft
        ein Multiplikator von oben nach unten durch, wie bei einem
        Zeitschrittproblem.
        """
        ableitung = np.asarray(g, dtype=np.float64)
        if ableitung.shape != (self.n_aktiv,):
            raise ValueError(
                f"Die Ableitung muss die Form ({self.n_aktiv},) haben, angegeben ist "
                f"{ableitung.shape}."
            )
        feld = self._volles_feld(x)
        xi, gross_xis, summen = self._durchlauf(feld)

        voll = np.zeros(self.gitter.nel, dtype=np.float64)
        voll[self.zonen.aktiv] = ableitung
        gradient_xi = voll.reshape(self._form)

        nach_x = np.zeros_like(feld)
        lam = np.zeros_like(feld[0])

        for schicht in range(self._form[0] - 1, -1, -1):
            lam = lam + gradient_xi[schicht]
            # Feste und leere Elemente sind vorgegeben, nicht gerechnet: Ihre
            # gedruckte Dichte haengt von nichts ab, also endet der Weg hier.
            lam = np.where(self._fest[schicht] | self._leer[schicht], 0.0, lam)

            if schicht == 0:
                if self.bett_als_schicht:
                    # Das Bett ist eine Vorgabe, keine Entwurfsvariable: Es
                    # bleibt nur die Ableitung des glatten Minimums nach x.
                    r = feld[0] - gross_xis[0]
                    nach_x[0] = lam * 0.5 * (1.0 - r / np.sqrt(r * r + self.eps))
                else:
                    # xi_0 = x_0, die Ableitung ist die Eins.
                    nach_x[0] = lam
                break

            gross_xi, summe = gross_xis[schicht], summen[schicht]
            r = feld[schicht] - gross_xi
            wurzel = np.sqrt(r * r + self.eps)

            nach_x[schicht] = lam * 0.5 * (1.0 - r / wurzel)
            nach_gross_xi = lam * 0.5 * (1.0 + r / wurzel)

            # Gleichung (14), zurueck auf die Stuetzelemente verteilt.
            vorfaktor = np.zeros_like(summe)
            np.divide(
                self.p * summe ** (1.0 / self.q - 1.0),
                self.q,
                out=vorfaktor,
                where=summe > 0.0,
            )
            unten = xi[schicht - 1]
            lam = np.zeros_like(lam)
            for dy, dx in self.stuetzversaetze:
                anteil = (_versetzt(unten, int(dy), int(dx)) + self.shift) ** (self.p - 1.0)
                lam += _versetzt_zurueck(nach_gross_xi * vorfaktor * anteil, int(dy), int(dx))

        return nach_x.ravel()[self.zonen.aktiv]
