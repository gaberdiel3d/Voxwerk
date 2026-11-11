"""Der Material-Dialog der Oberflaeche.

Konzept, "Oberflaeche": Material und Druckerprofil sind Dropdowns mit
gespeicherten Profilen, "deren Werte sich **ueberschreiben lassen** (beim
Material auch der Sicherheitsfaktor)". Und zum Sicherheitsfaktor
ausdruecklich: Er "wird im Materialprofil eingestellt (Profildatei **oder
Material-Dialog der GUI**)".

**Warum ein eigener Dialog und nicht Felder im Hauptfenster.** Ein
Materialprofil hat fuenfzehn Zahlen, eine Auswahl und ein Textfeld. Im
schmalen Dialog nach dem Vorbild "Generate Study" waere davon nichts mehr
schmal. Das Konzept nennt den Dialog selbst als Ort.

**Dieses Modul entscheidet nichts.** Welche Felder es gibt, in welcher
Einheit sie stehen und wie daraus wieder ein Profil wird, steht qt-frei in
`ui/materialwerte.py` und ist dort geprueft. Hier wird die Liste nur
abgezeichnet.
"""

from __future__ import annotations

from PySide6 import QtWidgets

from strukturoptimierer.material.klassen import KLASSEN, ergaenze, herkunft, klasse_von
from strukturoptimierer.material.profil import Werkstoffprofil
from strukturoptimierer.material.schaetzung import schaetze_fehlende, schaetzung_herkunft
from strukturoptimierer.ui import einheiten as eh
from strukturoptimierer.ui.materialwerte import (
    DATENQUALITAET,
    FELDER,
    profil_aus_werten,
    werte_aus_profil,
)
from strukturoptimierer.ui.qt.einheitenfeld import EinheitenFeld
from strukturoptimierer.ui.sprache import uebersetze


class MaterialDialog(QtWidgets.QDialog):
    """Die Werte eines Materialprofils aendern.

    Der Dialog arbeitet auf einer **Kopie**: `profil` traegt nach einem
    angenommenen Dialog das neue Profil, das uebergebene bleibt, wie es
    war. Geschrieben wird hier nichts -- das tut der Knopf "Profil
    speichern" im Hauptfenster, und zwar in die Profildatei, wo der Wert
    nach dem Konzept hingehoert.
    """

    def __init__(
        self, profil: Werkstoffprofil, eltern=None, einheiten: eh.Einheitenwahl = eh.METRISCH
    ) -> None:
        super().__init__(eltern)
        self.setWindowTitle(f"{uebersetze('Material')}: {profil.name}")
        self._vorlage = profil
        self.profil = profil

        anordnung = QtWidgets.QVBoxLayout(self)
        anordnung.addWidget(self._kopfzeile())

        maske = QtWidgets.QFormLayout()
        self._felder: dict[str, QtWidgets.QDoubleSpinBox | EinheitenFeld] = {}
        werte = werte_aus_profil(profil)
        for feld in FELDER:
            if feld.einheit == " MPa":
                # **Nur die Felder in MPa werden umgestellt.** Dichte (g/cm^3),
                # Prozent und dimensionslose Zahlen bleiben, wie sie sind: Die
                # Einheiteneinstellung kennt dafür keine Größe. Die Grenzen der
                # Maske sind keine des Werkstoffs; ein Wert aus der Datei darf
                # sie überschreiten und wird nicht zurechtgeschnitten.
                wert = werte[feld.schluessel]
                kasten = EinheitenFeld(
                    "spannung",
                    einheiten.einheit("spannung"),
                    10.0**-feld.stellen,
                    min(feld.klein, wert),
                    max(feld.gross, wert),
                )
                kasten.setze_intern(wert)
                if feld.hinweis:
                    kasten.setToolTip(uebersetze(feld.hinweis))
                self._felder[feld.schluessel] = kasten
                maske.addRow(uebersetze(feld.name), kasten)
                continue
            kasten = QtWidgets.QDoubleSpinBox()
            kasten.setSuffix(feld.einheit)
            kasten.setDecimals(feld.stellen)
            kasten.setKeyboardTracking(False)
            # **Erst die Spanne, dann der Wert** -- und die Spanne weit
            # genug fuer das, was in der Datei steht. Ein Feld, das einen
            # gelesenen Wert zurechtschneidet, war der schlimmste Fehler
            # der Oberflaeche (siehe `test_ui_fenster.py`): Der
            # Voxelschieber machte aus 2,0 mm stillschweigend 1,0 mm.
            wert = werte[feld.schluessel]
            kasten.setRange(min(feld.klein, wert), max(feld.gross, wert))
            kasten.setValue(wert)
            if feld.hinweis:
                kasten.setToolTip(uebersetze(feld.hinweis))
            self._felder[feld.schluessel] = kasten
            maske.addRow(uebersetze(feld.name), kasten)

        self._qualitaet = QtWidgets.QComboBox()
        for stufe, text in sorted(DATENQUALITAET.items()):
            self._qualitaet.addItem(f"{stufe} -- {uebersetze(text)}", stufe)
        self._qualitaet.setCurrentIndex(self._qualitaet.findData(profil.datenqualitaet))
        maske.addRow(uebersetze("Datenqualität"), self._qualitaet)

        # **Die Materialklasse.** Technische Datenblaetter nennen
        # typisch fuenf der elf Zahlen; nu12, nu13, G13, Xc, Zc und S
        # fehlen. Ausrechnen lassen sie sich nicht (G13 ist eine eigene
        # Konstante, nicht aus E und nu zu gewinnen), also setzt die
        # Klasse sie konservativ an -- sichtbar, in den Feldern, zum
        # Weiterbearbeiten. Siehe `material/klassen.py`.
        self._hersteller = QtWidgets.QLineEdit(profil.hersteller)
        self._hersteller.setPlaceholderText(uebersetze("zum Sortieren, etwa Bambu"))
        self._hersteller.setToolTip(
            uebersetze("Wer das Filament herstellt. Ordnet das Profil im Auswahlmenü ein.")
        )
        maske.addRow(uebersetze("Hersteller"), self._hersteller)

        waehler = QtWidgets.QHBoxLayout()
        self._klasse = QtWidgets.QComboBox()
        self._klasse.addItem(uebersetze("(keine)"), None)
        for name in sorted(KLASSEN):
            self._klasse.addItem(name, name)
        # Die Klasse des Profils ist vorgewaehlt -- sie steht in der Datei
        # und soll beim Speichern nicht verloren gehen.
        if profil.klasse:
            stand = self._klasse.findData(profil.klasse)
            if stand >= 0:
                self._klasse.setCurrentIndex(stand)
        waehler.addWidget(self._klasse)
        self._knopf_z = QtWidgets.QPushButton(uebersetze("Z aus X-Y"))
        self._knopf_z.setToolTip(
            uebersetze(
                "Viele Datenblätter nennen nur einen Zugmodul und eine "
                "Zugfestigkeit. Dieser Knopf macht daraus E3 und Zt, mit den "
                "an echten Filamenten gemessenen Verhältnissen der Klasse."
            )
        )
        self._knopf_z.clicked.connect(self._z_ableiten)
        waehler.addWidget(self._knopf_z)
        self._knopf_ansetzen = QtWidgets.QPushButton(uebersetze("Fehlende ansetzen"))
        self._knopf_ansetzen.setToolTip(
            uebersetze(
                "Setzt nu12, nu13, G13, Xc, Zc und S aus der Klasse an -- "
                "aus den eingetragenen Werten für E3, Xt und Zt."
            )
        )
        self._knopf_ansetzen.clicked.connect(self._fehlende_ansetzen)
        waehler.addWidget(self._knopf_ansetzen)
        maske.addRow(uebersetze("Materialklasse"), waehler)

        self._probenprofil = QtWidgets.QLineEdit(profil.probenprofil)
        # Ein langer Text scrollt sonst ans Ende und zeigt seinen Schluss.
        self._probenprofil.setCursorPosition(0)
        self._probenprofil.setPlaceholderText(
            uebersetze("wie die Proben gedruckt wurden, aus denen die Kennwerte stammen")
        )
        maske.addRow(uebersetze("Probenprofil"), self._probenprofil)

        anordnung.addLayout(maske)

        self._hinweis = QtWidgets.QLabel("")
        self._hinweis.setWordWrap(True)
        self._hinweis.setStyleSheet("QLabel { color: #b06000; }")
        anordnung.addWidget(self._hinweis)

        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        # **Qt beschriftet seine Standardknoepfe selbst**, und ohne die
        # passende Qt-Uebersetzung steht dort "Cancel" -- auf Deutsch das
        # einzige englische Wort im Fenster. Beschriftet wird deshalb
        # hier, aus demselben Katalog wie alles andere.
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self._annehmen)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    def _kopfzeile(self) -> QtWidgets.QLabel:
        text = QtWidgets.QLabel(
            uebersetze(
                "Geändert wird hier nur der Entwurf. Gerechnet wird weiter mit dem "
                "Profil aus der Datei, bis 'Profil speichern' die Werte dorthin "
                "schreibt -- ein Materialprofil gehört nicht in die Studie."
            )
        )
        text.setWordWrap(True)
        text.setStyleSheet("QLabel { color: #666; }")
        return text

    def _klasse_oder_meldung(self):
        """Die gewählte Klasse, oder None nach einer Meldung."""
        name = self._klasse.currentData()
        if name is None:
            QtWidgets.QMessageBox.information(
                self,
                uebersetze("Material"),
                uebersetze("Wähle zuerst eine Materialklasse."),
            )
            return None
        return klasse_von(name)

    def _z_ableiten(self) -> None:
        """Aus E1 und Xt die Werte quer zu den Schichten machen.

        **Der eine Wert eines Datenblatts gilt als X-Y-Wert.** Zugproben
        werden flach gedruckt, und flach gedruckt liegen die Bahnen in
        Zugrichtung. Wer einen echten Z-Wert hat, trägt ihn ein und
        drückt diesen Knopf nicht.
        """
        klasse = self._klasse_oder_meldung()
        if klasse is None:
            return
        werte = self.werte()
        abgeleitet = klasse.z_werte_aus(werte["E1_MPa"], werte["Xt_MPa"])
        for schluessel in ("E3_MPa", "Zt_MPa"):
            self._setze(schluessel, abgeleitet[schluessel])
        self._hinweis.setText(
            f"{uebersetze('Aus X-Y abgeleitet')} ({klasse.name}): E3 = "
            f"{klasse.modul_z_zu_xy:g} * E1, Zt = {klasse.festigkeit_z_zu_xy:g} * Xt"
        )

    def _setze(self, schluessel: str, wert: float) -> None:
        """Einen Wert ins Feld schreiben, notfalls die Spanne weiten."""
        feld = self._felder[schluessel]
        if isinstance(feld, EinheitenFeld):
            feld.setze_bereich_intern(min(feld.klein_intern, wert), max(feld.gross_intern, wert))
            feld.setze_intern(float(wert))
            return
        feld.setRange(min(feld.minimum(), wert), max(feld.maximum(), wert))
        feld.setValue(float(wert))

    def _fehlende_ansetzen(self) -> None:
        """Die sechs Werte aus der Klasse in die Felder schreiben.

        **In die Felder, nicht an ihnen vorbei.** Der Nutzer sieht
        danach, was angesetzt wurde, und kann jede Zahl noch ändern --
        ein Wert, der erst beim Rechnen entsteht, wäre der stille
        Vorgabewert, den die Projektregeln verbieten.
        """
        if self._klasse.currentData() is None:
            self._ansetzen_ohne_klasse()
            return
        klasse = self._klasse_oder_meldung()
        if klasse is None:
            return
        werte = self.werte()
        try:
            angesetzt = ergaenze(
                klasse,
                E3_MPa=werte["E3_MPa"],
                Xt_MPa=werte["Xt_MPa"],
                Zt_MPa=werte["Zt_MPa"],
            )
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Material"), str(fehler))
            return

        for schluessel, wert in angesetzt.items():
            self._setze(schluessel, wert)

        # Die Herkunft gehoert dazu -- aber ein vorhandener Text des
        # Nutzers wird nicht ueberschrieben.
        if not self._probenprofil.text().strip():
            self._probenprofil.setText(herkunft(klasse, "dem Datenblatt"))
        self._hinweis.setText(
            uebersetze("Angesetzt aus der Klasse")
            + f" {klasse.name}: "
            + ", ".join(sorted(angesetzt))
        )

    def _ansetzen_ohne_klasse(self) -> None:
        """Ohne Klasse (Fasertypen, eigene Werkstoffe): Schaetzung aus E1, E3, Xt, Zt.

        Es gibt fuer Faserwerkstoffe keine Klasse -- Glas und Carbon unterscheiden sich, und die
        Matrix wechselt. Die Werte sind Annahmen und nicht als konservativ belegt; deshalb fragt
        der Dialog **vorher** und schreibt sie danach sichtbar in die Felder.
        """
        QMB = QtWidgets.QMessageBox
        werte = self.werte()
        try:
            geschaetzt = schaetze_fehlende(
                E1_MPa=werte["E1_MPa"],
                E3_MPa=werte["E3_MPa"],
                Xt_MPa=werte["Xt_MPa"],
                Zt_MPa=werte["Zt_MPa"],
            )
        except ValueError as fehler:
            QMB.warning(self, uebersetze("Material"), str(fehler))
            return
        antwort = QMB.question(
            self,
            uebersetze("Material"),
            uebersetze(
                "Ohne Materialklasse werden nu12, nu13, G13, Xc, Zc und S aus E1, E3, Xt und Zt "
                "geschätzt (Quellen im Probenprofil). Das sind Annahmen, keine Messwerte und nicht "
                "als konservativ belegt; das Ergebnis ist eine Entwurfsrechnung ohne messtechnisch "
                "abgesicherten Festigkeitsnachweis. Ansetzen?"
            ),
        )
        if antwort != QMB.StandardButton.Yes:
            return
        for schluessel, wert in geschaetzt.items():
            self._setze(schluessel, wert)
        if not self._probenprofil.text().strip():
            self._probenprofil.setText(schaetzung_herkunft("dem Datenblatt"))
        self._hinweis.setText(
            uebersetze("Als Annahme geschätzt, ohne Klasse") + ": " + ", ".join(sorted(geschaetzt))
        )

    def werte(self) -> dict[str, float]:
        """Was gerade in den Feldern steht."""
        return {
            s: kasten.intern() if isinstance(kasten, EinheitenFeld) else kasten.value()
            for s, kasten in self._felder.items()
        }

    def _annehmen(self) -> None:
        """Aus den Feldern ein Profil bauen -- oder sagen, warum nicht.

        Geprueft wird in den Datenklassen (positive Definitheit,
        Sicherheitsfaktor, Datenqualitaet). Eine unmoegliche Eingabe
        schliesst den Dialog **nicht**: Sonst waere die Arbeit weg, und
        der Nutzer muesste raten, welcher Wert gemeint war.
        """
        try:
            self.profil = profil_aus_werten(
                self._vorlage,
                self.werte(),
                datenqualitaet=self._qualitaet.currentData(),
                probenprofil=self._probenprofil.text(),
                hersteller=self._hersteller.text(),
                klasse=self._klasse.currentData() or "",
            )
        except (KeyError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, "Material", str(fehler))
            return
        self.accept()
