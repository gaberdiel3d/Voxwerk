# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Stufen der Entwurfskette: Filter, Projektion, Zonenmaske.

Konzept, "Code-Architektur": "`DesignChain`: Liste von Stufen (Dichtefilter,
Projektion, Ueberhang- und Brueckenfilter, Maske fuer feste und leere
Elemente), jede mit `forward(x)` und `backward(y, g)`."

Konzept, "Dichtekette und Sensitivitaeten": "Die Kette laeuft: Dichtefilter,
Heaviside-Projektion, Ueberhang- und Brueckenfilter (ab M5 ...), Setzen der
festen Elemente (geschuetzte Zonen, Dichte 1) und der leeren Elemente
(Dichte 0), die keine Entwurfsvariablen sind, SIMP-Interpolation."

Der Ueberhang- und Brueckenfilter kommt mit M5; bis dahin hat die Kette drei
Stufen.
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Sequence

import numpy as np

from voxwerk.core.problem import (
    DruckerVorgaben,
    Gitter,
    Zonen,
    wirksamer_mindestdurchmesser,
)

# Konzept, "Mindestgroesse": "R_z ist eine interne Konstante (1,5-fache
# Voxelgroesse [A])."
R_Z_FAKTOR = 1.5

# Konzept: "Fuer den Kegelfilter heisst das b >= (2 - sqrt(2)) * R ~ 0,59 * R
# ... Damit auch Waende den Mindestdurchmesser einhalten, ist
# R_xy = d_min / 0,59 ~ 1,7 * d_min."
WAND_FAKTOR = 2.0 - math.sqrt(2.0)

# Konzept, "Dichtekette": Heaviside-Projektion mit eta = 0,5.
ETA = 0.5


class Entwurfsstufe(ABC):
    """Eine Stufe der Entwurfskette.

    `backward` liefert die Ableitung an der Stelle, an der `forward`
    ausgewertet wurde. Beide werden einzeln gegen einen Differenzenquotienten
    geprueft -- das verlangt das Konzept fuer jede Stufe.
    """

    @abstractmethod
    def forward(self, x: np.ndarray) -> np.ndarray:
        """Wertet die Stufe aus."""

    @abstractmethod
    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray:
        """Rueckwaertsableitung: aus dL/dy wird dL/dx, ausgewertet bei x."""

    def backward_many(self, x: np.ndarray, gs: Sequence[np.ndarray]) -> list[np.ndarray]:
        """Mehrere Ableitungen an **derselben** Stelle.

        Die Vorgabe ruft `backward` der Reihe nach auf -- fuer die meisten
        Stufen ist das richtig, weil dort nichts zwischen den Ableitungen
        geteilt werden kann: Eine Faltung und eine Projektion rechnen je
        Vektor ohnehin nur ihre eigene Multiplikation.

        **Der Ueberhangfilter ueberschreibt das**, und dort liegt der
        Grund fuer diese Schnittstelle: Seine Brueckenkandidaten, deren
        Normierungen und alle Potenzen `(t / teiler)**(P-1)` haengen
        **nicht** vom Adjungiertenvektor ab. Eine Iteration mit
        Festigkeitsbedingung geht dreimal rueckwaerts durch die Kette und
        rechnete das bisher dreimal.
        """
        stelle = np.asarray(x, dtype=np.float64)
        return [self.backward(stelle, g) for g in gs]


# --------------------------------------------------------------------------- #
# Dichtefilter
# --------------------------------------------------------------------------- #


def kegelgewichte(gitter: Gitter, r_xy_mm: float, r_z_mm: float) -> np.ndarray:
    """Der anisotrope Kegelkern als Feld (nz, ny, nx).

    Konzept, "Mindestgroesse": "das Gewicht ist
    w = max(0, 1 - sqrt((dx^2 + dy^2)/R_xy^2 + dz^2/R_z^2))".

    Der Kern ist punktsymmetrisch. Das ist nicht nur schoen, sondern der Grund,
    warum die Rueckwaertsableitung wieder eine Faltung ist: Aus w_ij = w_ji
    folgt, dass die zu W gehoerende adjungierte Abbildung derselbe Kern ist.
    """
    if not math.isfinite(r_xy_mm) or r_xy_mm <= 0.0:
        raise ValueError(f"R_xy muss positiv sein, angegeben ist {r_xy_mm}.")
    if not math.isfinite(r_z_mm) or r_z_mm <= 0.0:
        raise ValueError(f"R_z muss positiv sein, angegeben ist {r_z_mm}.")

    h = gitter.h_mm
    reichweite_xy = int(math.ceil(r_xy_mm / h)) - 1
    reichweite_z = int(math.ceil(r_z_mm / h)) - 1
    reichweite_xy = max(reichweite_xy, 0)
    reichweite_z = max(reichweite_z, 0)

    dz, dy, dx = np.meshgrid(
        np.arange(-reichweite_z, reichweite_z + 1) * h,
        np.arange(-reichweite_xy, reichweite_xy + 1) * h,
        np.arange(-reichweite_xy, reichweite_xy + 1) * h,
        indexing="ij",
    )
    abstand = np.sqrt((dx**2 + dy**2) / r_xy_mm**2 + dz**2 / r_z_mm**2)
    kern = np.maximum(0.0, 1.0 - abstand)
    if kern.sum() <= 0.0:  # pragma: no cover - kann durch die Reichweite nicht auftreten
        raise ValueError("Der Filterkern ist leer.")
    return kern


def radius_aus_mindestdurchmesser(min_durchmesser_xy_mm: float) -> float:
    """R_xy aus dem kleinsten Durchmesser in der Schichtebene.

    Konzept: "Bei Projektion mit eta = 0,5 ueberlebt eine isolierte Wand der
    Breite b nur, wenn der gefilterte Wert in ihrer Mitte mindestens 0,5
    betraegt. Fuer den Kegelfilter heisst das b >= (2 - sqrt(2)) * R ~ 0,59 * R
    ... Damit auch Waende den Mindestdurchmesser einhalten, ist
    R_xy = d_min / 0,59 ~ 1,7 * d_min."

    Das ist eine Herleitung fuer den stetigen Fall und mit `[A]` gekennzeichnet.
    M2 prueft sie am umgesetzten Filter nach.
    """
    if not math.isfinite(min_durchmesser_xy_mm) or min_durchmesser_xy_mm <= 0.0:
        raise ValueError(
            f"Der Mindestdurchmesser muss positiv sein, angegeben ist {min_durchmesser_xy_mm}."
        )
    return min_durchmesser_xy_mm / WAND_FAKTOR


def r_xy_der_aufgabe(drucker: DruckerVorgaben, h_mm: float) -> float:
    """R_xy aus dem **wirksamen** Mindestdurchmesser (groesser von d_druck und 3 h).

    Die eine Stelle, an der der Filterradius einer Aufgabe entsteht; Lauf,
    Kette und Pruefansicht rufen sie auf. Bei Haken Mindestdicke aus gilt 3 h
    (Regel in `wirksamer_mindestdurchmesser`).
    """
    return radius_aus_mindestdurchmesser(
        wirksamer_mindestdurchmesser(drucker.geforderter_mindestdurchmesser_mm, h_mm).wert
    )


def filterradien(drucker: DruckerVorgaben, h_mm: float) -> tuple[float, float]:
    """(R_xy, R_z) des Dichtefilters einer Aufgabe.

    FDM: R_xy aus dem Mindestdurchmesser, R_z = `R_Z_FAKTOR` Voxelkanten (die Schichten sind
    bei Voxelkante und Schicht nicht fein aufgelöst, in z reicht ein kurzer Radius). Isotroper
    Modus: **R_z = R_xy**, der Radius folgt allein aus der Voxelkante (Rechenuntergrenze 3
    Voxelkanten). Dort ist der Filter **keine Fertigungsregel, sondern Numerik**: Ohne ihn
    zerfällt das Ergebnis in Schachbrettmuster und Voxelsäulen (gemessen am 22.11.2026 an
    `isotrop_kragarm`: 36 lose Teile am Netz). Er hat dort keine Einstellung und keine Anzeige.
    """
    r_xy = r_xy_der_aufgabe(drucker, h_mm)
    return (r_xy, r_xy) if drucker.isotrop else (r_xy, R_Z_FAKTOR * h_mm)


class Dichtefilter(Entwurfsstufe):
    """Anisotroper Kegelfilter ueber die aktiven Elemente.

    Umgesetzt als **Faltung**, nicht als Matrix. Das ist nicht nur schneller,
    sondern loest OP-3: Bei 150.000 Elementen haette die Matrix rund 26
    Millionen Eintraege und damit etwa 300 MB belegt. Die Faltung braucht nur
    Felder in der Groesse des Gitters.

    Die Rechnung dahinter. Gesucht ist

        rho~_i = Summe_j (w_ij a_j x_j) / Summe_j (w_ij a_j)

    mit der Maske a der aktiven Elemente. Zaehler und Nenner sind beides
    Faltungen mit demselben Kern -- der Zaehler von `a*x`, der Nenner von `a`
    allein. Der Nenner ist die Zeilennormierung, und weil er nur ueber aktive
    Elemente laeuft, sind feste und leere Elemente automatisch nicht Teil des
    Filters und der Rand ist richtig normiert. Beides verlangt das Konzept
    ausdruecklich.

    Rueckwaerts gilt wegen der Symmetrie des Kerns

        dL/dx_k = a_k * Summe_i w_ki (g_i / s_i)

    also wieder eine Faltung, diesmal von `g/s`.
    """

    def __init__(self, gitter: Gitter, zonen: Zonen, r_xy_mm: float, r_z_mm: float | None = None):
        if zonen.nel != gitter.nel:
            raise ValueError(
                f"Die Zonen beschreiben {zonen.nel} Elemente, das Gitter hat {gitter.nel}."
            )
        self.gitter = gitter
        self.zonen = zonen
        self.r_xy_mm = float(r_xy_mm)
        self.r_z_mm = float(r_z_mm) if r_z_mm is not None else R_Z_FAKTOR * gitter.h_mm
        self.kern = kegelgewichte(gitter, self.r_xy_mm, self.r_z_mm)

        self._form = (gitter.nelz, gitter.nely, gitter.nelx)
        self._aktiv = zonen.aktiv.reshape(self._form)
        import scipy.fft as sfft  # noqa: PLC0415

        # Der Kern einmal transformiert (10.12.2026), genau wie `fftconvolve(..., mode="same")`
        # rechnet: volle Faltung auf `next_fast_len`, dann mittig ausschneiden. Bitgleich zu
        # `fftconvolve`, eine FFT je Faltung weniger: Kragarm 1 mm 17,3 -> 12,1 ms, Fontblock
        # 0,65 mm 44,1 -> 29,4 ms je Faltung. Mehr Threads (`workers`) brachten nichts.
        voll = [n + k - 1 for n, k in zip(self._form, self.kern.shape, strict=True)]
        self._fft_form = [sfft.next_fast_len(n, real=True) for n in voll]
        self._kern_fft = sfft.rfftn(self.kern, self._fft_form)
        self._ausschnitt = tuple(
            slice((k - 1) // 2, (k - 1) // 2 + n)
            for n, k in zip(self._form, self.kern.shape, strict=True)
        )
        # Der Nenner haengt nur an der Zonenmaske und wird einmal berechnet.
        self._normierung = self._falte(self._aktiv.astype(np.float64))
        # Wo kein aktiver Nachbar liegt, ist der Filter nicht definiert; dort
        # steht ohnehin keine Entwurfsvariable.
        self._normierung = np.where(self._normierung > 0.0, self._normierung, 1.0)

    def _falte(self, feld: np.ndarray) -> np.ndarray:
        import scipy.fft as sfft  # noqa: PLC0415

        # Ausserhalb des Gitters liegt nichts -- weder Material noch
        # Entwurfsvariablen. `fftconvolve` mit "same" fuellt mit Nullen auf und bildet genau das
        # ab; die Normierung am Rand entsteht dadurch von selbst.
        #
        # **FFT statt `ndimage.convolve`** (17.11.2026, Optimierungsdurchsicht F3). Gemessen,
        # synthetisch von 216 bis 318.087 Elementen und Kernen von 1x3x3 bis 21x21x21: Ab etwa 75
        # Abgriffen ist die FFT schneller, bei den Kernen der Laeufe (179 bis 703 Abgriffe) 5- bis
        # 11-mal (1 mm: 178 -> 17 ms). Darunter ist die direkte Faltung schneller, aber nur um
        # wenige Millisekunden; deshalb keine Schwelle. **Nicht bitgleich:** die Summen laufen in
        # anderer Reihenfolge, gemessen hoechstens 1e-14 relativ. Die FFT liefert Rauschen um 1e-17
        # statt exakter Nullen; das trifft nur Stellen ohne aktives Element im Kern, dort steht
        # keine Entwurfsvariable (Nenner der aktiven Elemente enthaelt immer das eigene Gewicht).
        spektrum = sfft.rfftn(feld, self._fft_form)
        return sfft.irfftn(spektrum * self._kern_fft, self._fft_form)[self._ausschnitt]

    @property
    def n_aktiv(self) -> int:
        """Zahl der Entwurfsvariablen."""
        return self.zonen.n_aktiv

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Gefilterte Dichte der aktiven Elemente, Form (n_aktiv,)."""
        werte = np.asarray(x, dtype=np.float64)
        if werte.shape != (self.n_aktiv,):
            raise ValueError(
                f"Die Entwurfsvariablen müssen die Form ({self.n_aktiv},) haben, angegeben "
                f"ist {werte.shape}."
            )
        voll = np.zeros(self.gitter.nel, dtype=np.float64)
        voll[self.zonen.aktiv] = werte
        gefiltert = self._falte(voll.reshape(self._form)) / self._normierung
        return gefiltert.ravel()[self.zonen.aktiv]

    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray:
        """Rueckwaertsableitung. Haengt nicht von x ab, der Filter ist linear."""
        ableitung = np.asarray(g, dtype=np.float64)
        if ableitung.shape != (self.n_aktiv,):
            raise ValueError(
                f"Die Ableitung muss die Form ({self.n_aktiv},) haben, angegeben ist "
                f"{ableitung.shape}."
            )
        voll = np.zeros(self.gitter.nel, dtype=np.float64)
        voll[self.zonen.aktiv] = ableitung
        skaliert = voll.reshape(self._form) / self._normierung
        zurueck = self._falte(skaliert)
        return zurueck.ravel()[self.zonen.aktiv]


# --------------------------------------------------------------------------- #
# Heaviside-Projektion
# --------------------------------------------------------------------------- #


class HeavisideProjektion(Entwurfsstufe):
    """Glatte Schwelle, die den Graubereich zusammendrueckt.

    Konzept, "Dichtekette und Sensitivitaeten":

        rho_quer = (tanh(beta*eta) + tanh(beta*(rho~ - eta)))
                 / (tanh(beta*eta) + tanh(beta*(1 - eta)))

    `beta` wird im Lauf schrittweise erhoeht (Fortsetzung). Deshalb ist es
    veraenderlich und nicht im Erzeugen festgelegt; das Konzept warnt
    ausdruecklich vor Spruengen ("Sprunge bei der Fortsetzung von p und beta:
    Optimierer verklemmt; schrittweise erhoehen").

    Fuer sehr kleines beta geht die Formel in die Identitaet ueber; dort wird
    sie auch so gerechnet, weil Zaehler und Nenner sonst beide gegen null
    laufen.
    """

    # Unterhalb dieser Schwelle wird die Identitaet gerechnet.
    KLEIN = 1e-8

    def __init__(self, beta: float = 1.0, eta: float = ETA):
        if not (0.0 < eta < 1.0):
            raise ValueError(f"eta muss zwischen 0 und 1 liegen, angegeben ist {eta}.")
        self.eta = float(eta)
        self.beta = beta

    @property
    def beta(self) -> float:
        """Die Schaerfe der Schwelle."""
        return self._beta

    @beta.setter
    def beta(self, wert: float) -> None:
        if not math.isfinite(wert) or wert < 0.0:
            raise ValueError(f"beta darf nicht negativ sein, angegeben ist {wert}.")
        self._beta = float(wert)

    def _nenner(self) -> float:
        return math.tanh(self._beta * self.eta) + math.tanh(self._beta * (1.0 - self.eta))

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Projizierte Dichte."""
        werte = np.asarray(x, dtype=np.float64)
        if self._beta < self.KLEIN:
            return werte.copy()
        zaehler = math.tanh(self._beta * self.eta) + np.tanh(self._beta * (werte - self.eta))
        return zaehler / self._nenner()

    def ableitung(self, x: np.ndarray) -> np.ndarray:
        """d rho_quer / d rho~, elementweise."""
        werte = np.asarray(x, dtype=np.float64)
        if self._beta < self.KLEIN:
            return np.ones_like(werte)
        inneres = np.tanh(self._beta * (werte - self.eta))
        return self._beta * (1.0 - inneres**2) / self._nenner()

    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray:
        """Rueckwaertsableitung."""
        return np.asarray(g, dtype=np.float64) * self.ableitung(x)

    def umkehrung(self, y: np.ndarray) -> np.ndarray:
        """Welches rho~ ergibt das angegebene rho_quer?

        Die Projektion ist streng monoton und laesst sich geschlossen
        umkehren:

            rho~ = eta + artanh(rho_quer * N - tanh(beta*eta)) / beta

        mit N = tanh(beta*eta) + tanh(beta*(1 - eta)).

        Gebraucht fuer den Startentwurf: Soll die Optimierung beim
        Zielvolumenanteil beginnen, muss **rho_quer** diesen Wert haben, nicht
        x. Bei grossem beta liegen die beiden weit auseinander -- aus x = 0,35
        wird bei beta = 8 ein rho_quer von rund 0,12.
        """
        werte = np.asarray(y, dtype=np.float64)
        if np.any(werte < 0.0) or np.any(werte > 1.0):
            raise ValueError("Die Umkehrung ist nur für Werte zwischen 0 und 1 definiert.")
        if self._beta < self.KLEIN:
            return werte.copy()
        inneres = werte * self._nenner() - math.tanh(self._beta * self.eta)
        return self.eta + np.arctanh(np.clip(inneres, -1.0 + 1e-15, 1.0 - 1e-15)) / self._beta


# --------------------------------------------------------------------------- #
# Zonenmaske
# --------------------------------------------------------------------------- #


class Zonenmaske(Entwurfsstufe):
    """Streut die Entwurfsvariablen in das volle Dichtefeld.

    Konzept, "Konventionen (verbindlich)": "aktiv = Entwurfsvariable. fest
    (geschuetzt) = bleibt im FE-Modell mit Dichte 1, ist keine Variable, zaehlt
    nicht zum Volumen und nicht zum Filter. leer = Dichte 0, keine Variable."

    In Spike E war das der Beleg dafuer, dass sich eigene Stufen in pyMOTOs
    Kette einhaengen lassen. Hier ist es Teil der Engine.
    """

    def __init__(self, zonen: Zonen):
        self.zonen = zonen

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Volles Dichtefeld, Form (nel,)."""
        return self.zonen.volle_dichte(x)

    def backward(self, x: np.ndarray, g: np.ndarray) -> np.ndarray:
        """Nimmt nur den Anteil der aktiven Elemente mit."""
        ableitung = np.asarray(g, dtype=np.float64)
        if ableitung.shape != (self.zonen.nel,):
            raise ValueError(
                f"Die Ableitung muss die Form ({self.zonen.nel},) haben, angegeben ist "
                f"{ableitung.shape}."
            )
        return ableitung[self.zonen.aktiv]


# --------------------------------------------------------------------------- #
# Die Kette
# --------------------------------------------------------------------------- #


class Entwurfskette:
    """Die Stufen hintereinander, vorwaerts und rueckwaerts.

    Rueckwaerts wird in umgekehrter Reihenfolge durchlaufen, jede Stufe an der
    Stelle, an der sie vorwaerts ausgewertet wurde. Dafuer merkt sich die Kette
    die Zwischenwerte des letzten Vorwaertslaufs.
    """

    def __init__(self, *stufen: Entwurfsstufe):
        if not stufen:
            raise ValueError("Eine Entwurfskette braucht mindestens eine Stufe.")
        self.stufen = list(stufen)
        self._zwischenwerte: list[np.ndarray] = []

    def forward(self, x: np.ndarray) -> np.ndarray:
        """Wertet die ganze Kette aus und merkt sich die Zwischenwerte."""
        wert = np.asarray(x, dtype=np.float64)
        self._zwischenwerte = [wert]
        for stufe in self.stufen:
            wert = stufe.forward(wert)
            self._zwischenwerte.append(wert)
        return wert

    def backward(self, g: np.ndarray, von_stufe: int | None = None) -> np.ndarray:
        """Fuehrt eine Ableitung rueckwaerts durch die Kette.

        Args:
            g: Die Ableitung nach der Ausgabe der Stufe `von_stufe`.
            von_stufe: Bei welcher Stufe die Ableitung einsteigt. Ohne Angabe
                am Ende der Kette. Gebraucht fuer das Volumen: Es haengt laut
                Konzept an der Dichte "vor dem Setzen der festen und leeren
                Elemente", also nicht am Ende der Kette.

        Raises:
            RuntimeError: wenn vorher kein `forward` gelaufen ist. Die
                Rueckwaertsableitung ist nur an einer ausgewerteten Stelle
                definiert.
        """
        if not self._zwischenwerte:
            raise RuntimeError(
                "Vor `backward` muss `forward` gelaufen sein -- die Ableitung gilt an der "
                "Stelle, an der vorwärts ausgewertet wurde."
            )
        letzte = len(self.stufen) - 1 if von_stufe is None else int(von_stufe)
        if not 0 <= letzte < len(self.stufen):
            raise ValueError(
                f"Die Kette hat {len(self.stufen)} Stufen, angegeben ist Stufe {letzte}."
            )
        ableitung = np.asarray(g, dtype=np.float64)
        for i in range(letzte, -1, -1):
            ableitung = self.stufen[i].backward(self._zwischenwerte[i], ableitung)
        return ableitung

    def backward_many(self, auftraege: Sequence[tuple[np.ndarray, int | None]]) -> list[np.ndarray]:
        """Mehrere Ableitungen in **einem** Rueckwaertsgang.

        Jeder Auftrag ist `(g, von_stufe)` wie bei `backward`. Die Kette
        laeuft die Stufen einmal von hinten nach vorn und gibt jeder Stufe
        alle Ableitungen auf einmal, die dort schon eingestiegen sind.

        **Warum nicht einfach `backward` mehrfach:** Der Ueberhangfilter
        teilt zwischen den Ableitungen fast seine ganze Arbeit (siehe
        `Entwurfsstufe.backward_many`). Gemessen am Bauteil aus
        `examples` bei 1 mm und drei Adjungierten: 44.121 ms einzeln
        gegen 16.804 ms in einem Gang, und bitgleich.

        Die Reihenfolge der Rueckgabe ist die der Auftraege.

        Raises:
            RuntimeError: wenn vorher kein `forward` gelaufen ist.
            ValueError: bei einer Stufennummer ausserhalb der Kette.
        """
        if not self._zwischenwerte:
            raise RuntimeError(
                "Vor `backward_many` muss `forward` gelaufen sein -- die Ableitung gilt "
                "an der Stelle, an der vorwärts ausgewertet wurde."
            )
        letzte_stufe = len(self.stufen) - 1
        einstiege: list[int] = []
        for _, von_stufe in auftraege:
            stufe = letzte_stufe if von_stufe is None else int(von_stufe)
            if not 0 <= stufe <= letzte_stufe:
                raise ValueError(
                    f"Die Kette hat {len(self.stufen)} Stufen, angegeben ist Stufe {stufe}."
                )
            einstiege.append(stufe)

        # Je Auftrag der aktuelle Stand; `None`, solange er noch nicht
        # eingestiegen ist.
        stand: list[np.ndarray | None] = [None] * len(auftraege)
        for i, (g, _) in enumerate(auftraege):
            if einstiege[i] == letzte_stufe:
                stand[i] = np.asarray(g, dtype=np.float64)

        for nummer in range(letzte_stufe, -1, -1):
            for i, (g, _) in enumerate(auftraege):
                if einstiege[i] == nummer and stand[i] is None:
                    stand[i] = np.asarray(g, dtype=np.float64)
            dran = [i for i in range(len(auftraege)) if stand[i] is not None]
            if not dran:
                continue
            ergebnisse = self.stufen[nummer].backward_many(
                self._zwischenwerte[nummer], [stand[i] for i in dran]
            )
            for i, ergebnis in zip(dran, ergebnisse, strict=True):
                stand[i] = ergebnis

        return [np.asarray(s, dtype=np.float64) for s in stand]

    def zwischenwert(self, nach_stufe: int) -> np.ndarray:
        """Das Ergebnis nach der angegebenen Stufe des letzten Vorwaertslaufs.

        Gebraucht fuer das Volumen: Es wird laut Konzept "auf der letzten
        Dichte der Kette vor dem Setzen der festen und leeren Elemente"
        gebildet.
        """
        if not self._zwischenwerte:
            raise RuntimeError("Es ist noch kein `forward` gelaufen.")
        return self._zwischenwerte[nach_stufe + 1]
