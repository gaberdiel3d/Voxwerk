# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Die Optimierer: MMA aus pyMOTO und OC als Vergleich.

Konzept, "Code-Architektur": "`Optimizer`: `update(x, Werte, Gradienten,
Bedingungen)`. OC und MMA teilen sich die Schnittstelle."

Konzept, "Optimierer": "Engine: MMA (pyMOTO) mit Volumenbedingung und je
Lastfall einer Festigkeitsbedingung. OC nur in M2 als Vergleich fuer den Fall
ohne Festigkeitsbedingung. Zielfunktion auf den Startwert normiert (c/c0);
Bedingungen als V/V* - 1 <= 0 und G_k - 1 <= 0; Bewegungsgrenze 0,2."

Konzept, M2, Schritt 8: "OC-Update mit Bisektion auf V (Bewegungsgrenze 0,2,
Daempfung 0,5) als Vergleich."
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Callable

import numpy as np

from voxwerk.core.rechenkern import waehle_kern

# Interne Konstanten (Konzept: "Interne Programmkonstanten sind im Konzept
# dokumentiert und stehen im Bericht").
BEWEGUNGSGRENZE = 0.2
OC_DAEMPFUNG = 0.5
X_MIN = 1e-3
X_MAX = 1.0

# Schranken der OC-Bisektion. Der Multiplikator laeuft ueber viele
# Groessenordnungen; die Schranken sind weit genug, um das immer einzuschliessen.
_LAMBDA_MIN = 1e-12
_LAMBDA_MAX = 1e12
_BISEKTION_SCHRITTE = 200


class Optimierer(ABC):
    """Gemeinsame Schnittstelle von OC und MMA.

    Alle Groessen sind so normiert, wie das Konzept es vorgibt: die
    Zielfunktion auf ihren Startwert, die Bedingungen in Negativ-Null-Form
    (erfuellt heisst <= 0).
    """

    @abstractmethod
    def schritt(
        self,
        x: np.ndarray,
        ziel: float,
        d_ziel: np.ndarray,
        bedingungen: np.ndarray,
        d_bedingungen: np.ndarray,
    ) -> np.ndarray:
        """Ein Entwurfsschritt.

        Args:
            x: Die aktuellen Entwurfsvariablen, Form (n,).
            ziel: Der Zielwert, auf den Startwert normiert.
            d_ziel: Seine Ableitung nach x, Form (n,).
            bedingungen: Die Bedingungen in Negativ-Null-Form, Form (m,).
            d_bedingungen: Ihre Ableitungen, Form (m, n).

        Returns:
            Die neuen Entwurfsvariablen, Form (n,).
        """

    def zustand(self) -> dict[str, np.ndarray]:
        """Was der Optimierer sich zwischen zwei Schritten merkt.

        Nur damit laesst sich ein Lauf **bitgenau** fortsetzen. Ohne ihn
        beginnt der Optimierer wieder wie beim ersten Schritt, und das ist
        keine Fortsetzung, sondern ein neuer Lauf vom gegebenen Entwurf aus.

        OC merkt sich nichts und gibt deshalb ein leeres Verzeichnis zurueck.
        """
        return {}

    def zustand_setzen(self, zustand: dict[str, np.ndarray]) -> None:
        """Legt einen Zustand aus `zustand()` zurueck. Leer heisst: nichts tun."""
        if zustand:
            raise ValueError(
                f"{type(self).__name__} kennt keinen Zustand, übergeben wurden aber "
                f"{sorted(zustand)}."
            )


def _pruefe_grenzen(bewegungsgrenze: float, x_min: float, x_max: float) -> None:
    if not math.isfinite(bewegungsgrenze) or bewegungsgrenze <= 0.0:
        raise ValueError(f"Die Bewegungsgrenze muss positiv sein, angegeben ist {bewegungsgrenze}.")
    if not (0.0 <= x_min < x_max <= 1.0):
        raise ValueError(
            f"Die Schranken müssen 0 <= x_min < x_max <= 1 erfüllen, angegeben sind "
            f"x_min = {x_min} und x_max = {x_max}."
        )


class OcOptimierer(Optimierer):
    """Optimalitaetskriterium mit Bisektion auf das Volumen.

    Die Aktualisierung ist die uebliche:

        B_e = -(dc/dx_e) / (lambda * dV/dx_e)
        x_neu = x * B_e^eta, begrenzt durch Bewegungsgrenze und Schranken

    `lambda` wird so bestimmt, dass das Volumen getroffen wird. Das Konzept
    verlangt ausdruecklich die "Bisektion auf V", nicht auf eine Naeherung --
    deshalb wird je Bisektionsschritt das **echte** Volumen ausgewertet, also
    die Entwurfskette vorwaerts gerechnet. Das ist bezahlbar: Die Kette kostet
    einen Bruchteil einer FE-Loesung.

    OC taugt nur fuer die eine Volumenbedingung. Mit der Festigkeitsbedingung
    aus M6 ist es nicht mehr brauchbar; dort bleibt MMA.
    """

    def __init__(
        self,
        *,
        ziel_volumenanteil: float,
        volumen: Callable[[np.ndarray], float],
        bewegungsgrenze: float = BEWEGUNGSGRENZE,
        daempfung: float = OC_DAEMPFUNG,
        x_min: float = X_MIN,
        x_max: float = X_MAX,
    ):
        _pruefe_grenzen(bewegungsgrenze, x_min, x_max)
        if not (0.0 < ziel_volumenanteil <= 1.0):
            raise ValueError(
                f"Der Zielvolumenanteil muss zwischen 0 und 1 liegen, angegeben ist "
                f"{ziel_volumenanteil}."
            )
        if not math.isfinite(daempfung) or daempfung <= 0.0:
            raise ValueError(f"Die Dämpfung muss positiv sein, angegeben ist {daempfung}.")
        self.ziel_volumenanteil = float(ziel_volumenanteil)
        self.volumen = volumen
        self.bewegungsgrenze = float(bewegungsgrenze)
        self.daempfung = float(daempfung)
        self.x_min = float(x_min)
        self.x_max = float(x_max)

    def _entwurf(self, x: np.ndarray, verhaeltnis: np.ndarray, lam: float) -> np.ndarray:
        """Der Entwurf zu einem Multiplikator, begrenzt und beschnitten."""
        b = np.power(verhaeltnis / lam, self.daempfung)
        neu = x * b
        neu = np.clip(neu, x - self.bewegungsgrenze, x + self.bewegungsgrenze)
        return np.clip(neu, self.x_min, self.x_max)

    def schritt(
        self,
        x: np.ndarray,
        ziel: float,
        d_ziel: np.ndarray,
        bedingungen: np.ndarray,
        d_bedingungen: np.ndarray,
    ) -> np.ndarray:
        werte = np.asarray(x, dtype=np.float64)
        dc = np.asarray(d_ziel, dtype=np.float64)
        dv = np.asarray(d_bedingungen, dtype=np.float64).reshape(-1, werte.size)[0]
        if dc.shape != werte.shape:
            raise ValueError(
                f"Der Zielgradient muss die Form {werte.shape} haben, angegeben ist {dc.shape}."
            )

        # Mehr Material macht steifer, also ist dc/dx <= 0 und dV/dx >= 0.
        # Beides muss positiv in das Verhaeltnis gehen; die winzige untere
        # Schranke faengt Elemente ab, deren Projektionsableitung bei grossem
        # beta praktisch null ist. Ohne sie wuerden sie schlagartig auf x_min
        # fallen.
        zaehler = np.maximum(-dc, 1e-30)
        nenner = np.maximum(dv, 1e-30)
        verhaeltnis = zaehler / nenner

        # Ein grosses lambda macht den Entwurf duenn, ein kleines dick. Die
        # beiden Enden spannen auf, was dieser Schritt erreichen kann.
        unten, oben = _LAMBDA_MIN, _LAMBDA_MAX
        dickster = self._entwurf(werte, verhaeltnis, unten)
        duennster = self._entwurf(werte, verhaeltnis, oben)

        # Liegt das Ziel ausserhalb, sind zwei Faelle zu trennen. Verhindert es
        # nur die Bewegungsgrenze, ist das kein Fehler: Der Schritt geht so
        # weit, wie er darf, und die naechste Iteration holt den Rest. Liegt es
        # dagegen ausserhalb der Schranken x_min und x_max, ist es ueberhaupt
        # nicht erreichbar -- das meldet die Engine, statt es stillschweigend
        # zu verfehlen.
        if self.volumen(dickster) < self.ziel_volumenanteil:
            if self.ziel_volumenanteil > self.volumen(np.full(werte.size, self.x_max)):
                raise ValueError(
                    f"Das Zielvolumen {self.ziel_volumenanteil:.4f} ist nicht erreichbar: "
                    f"Selbst mit der höchsten zulässigen Dichte {self.x_max} bleibt der "
                    "Entwurfsraum darunter. Prüfe die Gewichtsreduktion."
                )
            return dickster
        if self.volumen(duennster) > self.ziel_volumenanteil:
            if self.ziel_volumenanteil < self.volumen(np.full(werte.size, self.x_min)):
                raise ValueError(
                    f"Das Zielvolumen {self.ziel_volumenanteil:.4f} ist nicht erreichbar: "
                    f"Selbst mit der niedrigsten zulässigen Dichte {self.x_min} bleibt der "
                    "Entwurfsraum darüber. Prüfe die Gewichtsreduktion."
                )
            return duennster

        for _ in range(_BISEKTION_SCHRITTE):
            mitte = math.sqrt(unten * oben)  # geometrisch, lambda spannt Dekaden
            if self.volumen(self._entwurf(werte, verhaeltnis, mitte)) > self.ziel_volumenanteil:
                unten = mitte
            else:
                oben = mitte
            if oben / unten < 1.0 + 1e-12:
                break
        return self._entwurf(werte, verhaeltnis, math.sqrt(unten * oben))


class MmaOptimierer(Optimierer):
    """Die Methode der beweglichen Asymptoten, aus pyMOTO.

    pyMOTO fuehrt MMA normalerweise ueber sein eigenes Netzwerk aus. Hier wird
    nur `step(x, g, dg)` benutzt, dem Werte und Gradienten direkt uebergeben
    werden -- die Engine behaelt ihre eigene Schleife mit Fortsetzung,
    Protokoll und Checkpoints. Die Signale beim Erzeugen dienen pyMOTO nur
    dazu, die Zahl der Variablen und die Schranken abzulesen.
    """

    def __init__(
        self,
        anzahl_variablen: int,
        anzahl_bedingungen: int = 1,
        bewegungsgrenze: float = BEWEGUNGSGRENZE,
        x_min: float = X_MIN,
        x_max: float = X_MAX,
        kern: str = "automatisch",
    ):
        _pruefe_grenzen(bewegungsgrenze, x_min, x_max)
        if anzahl_variablen < 1:
            raise ValueError(
                f"Es braucht mindestens eine Entwurfsvariable, angegeben sind {anzahl_variablen}."
            )
        if anzahl_bedingungen < 1:
            raise ValueError(
                f"MMA braucht mindestens eine Bedingung, angegeben sind {anzahl_bedingungen}."
            )
        # Rechenkern des Teilproblems: "numba" (`mma_kern`) oder "numpy" (der Loeser aus pyMOTO);
        # "automatisch" nimmt Numba, wenn es installiert ist (Testliste T4).
        self.kern = waehle_kern(kern)
        from voxwerk.pymoto_laden import lade  # noqa: PLC0415

        pymoto = lade()
        from pymoto.routines import MMA  # noqa: PLC0415

        self.anzahl_variablen = int(anzahl_variablen)
        self.anzahl_bedingungen = int(anzahl_bedingungen)
        self.x_min = float(x_min)
        self.x_max = float(x_max)
        antworten = [pymoto.Signal("ziel", 0.0)]
        antworten += [
            pymoto.Signal(f"bedingung{i + 1}", 0.0) for i in range(self.anzahl_bedingungen)
        ]
        self._mma = MMA(
            [pymoto.Signal("x", np.full(self.anzahl_variablen, 0.5))],
            antworten,
            function=pymoto.Network(),
            move=float(bewegungsgrenze),
            xmin=float(x_min),
            xmax=float(x_max),
            verbosity=0,
        )
        if self.kern == "numba":
            from voxwerk.optimize.mma_kern import subsolv_dual  # noqa: PLC0415

            # Eine Instanzeigenschaft ersetzt die statische Methode `MMA.subsolv`. Seit 10.12.2026
            # ueber das duale Problem (`mma_kern`, Begruendung dort): am Fontblock 0,06 statt bis
            # 24 s je Teilproblem, und naeher am exakten Optimum; wo es nicht gilt, rechnet das
            # Innere-Punkte-Verfahren (`subsolv_numba`).
            self._mma.subsolv = subsolv_dual

    def schritt(
        self,
        x: np.ndarray,
        ziel: float,
        d_ziel: np.ndarray,
        bedingungen: np.ndarray,
        d_bedingungen: np.ndarray,
    ) -> np.ndarray:
        werte = np.asarray(x, dtype=np.float64)
        if werte.shape != (self.anzahl_variablen,):
            raise ValueError(
                f"Die Entwurfsvariablen müssen die Form ({self.anzahl_variablen},) haben, "
                f"angegeben ist {werte.shape}."
            )
        g = np.asarray(bedingungen, dtype=np.float64).ravel()
        dg = np.asarray(d_bedingungen, dtype=np.float64).reshape(g.size, werte.size)
        if g.size != self.anzahl_bedingungen:
            raise ValueError(
                f"Es wurden {g.size} Bedingungen übergeben, erwartet werden "
                f"{self.anzahl_bedingungen}."
            )
        antworten = np.concatenate([[float(ziel)], g])
        ableitungen = np.vstack([np.asarray(d_ziel, dtype=np.float64).ravel(), dg])
        neu, _, _ = self._mma.step(werte, antworten, ableitungen)
        return np.clip(np.asarray(neu, dtype=np.float64).ravel(), self.x_min, self.x_max)

    # **Welche Felder das sind, ist gemessen und nicht geraten.** Geprueft am
    # Optimierer allein: zehn Schritte durchgehend gegen fuenf Schritte,
    # Zustand sichern, neuen Optimierer bauen, Zustand zuruecklegen, fuenf
    # weitere Schritte. Maximale Abweichung im Entwurf:
    #
    #   xold1, xold2                      1,78e-02
    #   xold1, xold2, low, upp            1,78e-02
    #   xold1, xold2, offset              0,00e+00   <- bitgenau
    #
    # `offset` war das entscheidende Feld, und es stand auf keiner Liste: Die
    # Notiz im Arbeitsstand nannte `xold1`, `xold2` und den Bezugswert c0.
    # `offset` ist der Asymptoten-Faktor je Variable (`shift = offset * dx`,
    # `low/upp = x -+ shift`); er waechst um 1,2, wo eine Variable nicht
    # schwingt, und faellt um 0,7, wo sie schwingt. Das ist die
    # Vorgeschichte, die MMA "beweglich" macht. `low` und `upp` werden daraus
    # in jedem Schritt neu gebildet und sind deshalb kein Zustand -- genau
    # das zeigt die zweite Zeile der Messung.
    ZUSTANDSFELDER = ("xold1", "xold2", "offset")

    def zustand(self) -> dict[str, np.ndarray]:
        """Die Vorgeschichte, mit der ein Lauf bitgenau fortsetzt.

        Vor dem zweiten Schritt gibt es `xold2` noch nicht; dann fehlt der
        Schluessel. Ein Checkpoint aus der ersten Iteration traegt also
        weniger -- das ist richtig so und kein Mangel.
        """
        heraus: dict[str, np.ndarray] = {}
        for name in self.ZUSTANDSFELDER:
            wert = getattr(self._mma, name, None)
            if wert is not None:
                heraus[name] = np.array(wert, dtype=np.float64)
        return heraus

    def zustand_setzen(self, zustand: dict[str, np.ndarray]) -> None:
        """Legt einen Zustand aus `zustand()` zurueck.

        Raises:
            ValueError: bei unbekanntem Schluessel oder falscher Laenge. Ein
                Zustand aus einem Lauf mit anderer Elementzahl waere der
                sicherste Weg zu einem stillen, falschen Ergebnis.
        """
        for name, wert in zustand.items():
            if name not in self.ZUSTANDSFELDER:
                raise ValueError(
                    f"Der Optimiererzustand kennt das Feld '{name}' nicht. Erwartet werden "
                    f"{', '.join(self.ZUSTANDSFELDER)}."
                )
            feld = np.asarray(wert, dtype=np.float64).ravel()
            if feld.shape != (self.anzahl_variablen,):
                raise ValueError(
                    f"Das Feld '{name}' des Optimiererzustands hat {feld.size} Werte, das "
                    f"Problem hat aber {self.anzahl_variablen} Entwurfsvariablen. Gehört der "
                    "Checkpoint zu dieser Aufgabe?"
                )
            setattr(self._mma, name, feld)
