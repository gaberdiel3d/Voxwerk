# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Ein Zahlenfeld, das intern in mm, N, MPa oder t bleibt und anders anzeigt.

Die Einheiten-Einstellung (`ui/einheiten.py`) wirkt auf Anzeige und Eingabe.
Ein gewöhnliches `QDoubleSpinBox` hielte nur die angezeigte, auf seine
Stellen gerundete Zahl; wer mm auf Zoll und zurück schaltet, bekäme bei jedem
Schritt eine kleine Abweichung. Dieses Feld **merkt sich den internen Wert**
und rechnet nur zur Anzeige um. Umschalten ändert dadurch den Wert nicht.

Lesen und Schreiben von außen geschieht in der internen Einheit
(`intern`, `setze_intern`); `value()` und `setValue()` sind die Anzeige.
"""

from __future__ import annotations

import math

from PySide6 import QtWidgets

from voxwerk.ui import einheiten as eh


def _pfeilschritt(einheit: eh.Einheit, stellen: int) -> float:
    """Ein Pfeilklick: ein Schritt der metrischen Grundeinheit (1 mm, 1 N, 1 MPa, 1 g), in der
    gewählten Einheit auf eine Zehnerpotenz gerundet, nie feiner als die Anzeige.

    Fest 1 der gewählten Einheit sprang in Zoll um 25,4 mm (Audit B32, 04.12.2026).
    """
    grund = eh.METRISCH.einheit(einheit.groesse)
    schritt = eh.nach_anzeige(eh.nach_intern(1.0, grund), einheit)
    return max(10.0 ** round(math.log10(schritt)), 10.0**-stellen)


class EinheitenFeld(QtWidgets.QDoubleSpinBox):
    """Ein Drehfeld in einer wählbaren Einheit, mit internem Wert dahinter."""

    def __init__(
        self,
        groesse: str,
        einheit: eh.Einheit,
        aufloesung_intern: float,
        klein_intern: float,
        gross_intern: float,
        eltern=None,
    ) -> None:
        super().__init__(eltern)
        if einheit.groesse != groesse:
            raise ValueError(f"Die Einheit '{einheit.name}' gehört nicht zur Größe '{groesse}'.")
        self.groesse = groesse
        self._einheit = einheit
        self._aufloesung = aufloesung_intern
        self._klein = klein_intern
        self._gross = gross_intern
        self._intern = klein_intern
        self._setzt = False
        self.setKeyboardTracking(False)
        self.valueChanged.connect(self._angezeigt_geaendert)
        self._darstellen()

    # ----------------------------------------------------------------- #
    # Von außen
    # ----------------------------------------------------------------- #

    @property
    def einheit(self) -> eh.Einheit:
        return self._einheit

    @property
    def klein_intern(self) -> float:
        return self._klein

    @property
    def gross_intern(self) -> float:
        return self._gross

    def intern(self) -> float:
        """Der Wert in der internen Einheit (mm, N, MPa oder t)."""
        return self._intern

    def setze_intern(self, wert: float) -> None:
        """Setzt den Wert in der internen Einheit.

        Der Wert bleibt **unverändert** gemerkt, auch wenn die Anzeige ihn
        auf ihre Stellen rundet. `valueChanged` kommt wie bei `setValue`,
        wenn sich die angezeigte Zahl ändert.
        """
        self._intern = float(wert)
        self._zeige()

    def setze_bereich_intern(self, klein: float, gross: float) -> None:
        """Die Grenzen in der internen Einheit.

        Ein gemerkter Wert außerhalb wird **nicht** zurechtgeschnitten;
        nur die Anzeige bleibt im Bereich (siehe `test_ui_fenster.py`).
        """
        self._klein = float(klein)
        self._gross = float(gross)
        self._darstellen()

    def setze_einheit(self, einheit: eh.Einheit) -> None:
        """Zeigt in einer anderen Einheit -- der interne Wert bleibt."""
        if einheit.groesse != self.groesse:
            raise ValueError(
                f"Die Einheit '{einheit.name}' gehört nicht zur Größe '{self.groesse}'."
            )
        self._einheit = einheit
        self._darstellen()

    # ----------------------------------------------------------------- #
    # Innen
    # ----------------------------------------------------------------- #

    def _darstellen(self) -> None:
        """Suffix, Stellen, Grenzen und Wert in der gewählten Einheit."""
        vorher = self.blockSignals(True)
        try:
            self.setSuffix(eh.suffix(self._einheit))
            self.setDecimals(eh.stellen(self._einheit, self._aufloesung))
            self.setSingleStep(_pfeilschritt(self._einheit, self.decimals()))
            self.setRange(
                eh.nach_anzeige(self._klein, self._einheit),
                eh.nach_anzeige(self._gross, self._einheit),
            )
        finally:
            self.blockSignals(vorher)
        self._zeige(still=True)

    def _zeige(self, still: bool = False) -> None:
        """Schreibt den internen Wert angezeigt ins Feld, ohne ihn zu ändern."""
        self._setzt = True
        vorher = self.blockSignals(still) if still else self.signalsBlocked()
        try:
            self.setValue(eh.nach_anzeige(self._intern, self._einheit))
        finally:
            self._setzt = False
            if still:
                self.blockSignals(vorher)

    def _angezeigt_geaendert(self, wert: float) -> None:
        """Der Nutzer hat getippt: Die Eingabe ist der neue interne Wert."""
        if self._setzt:
            return
        self._intern = eh.nach_intern(wert, self._einheit)
