# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

from PySide6 import QtCore, QtWidgets

from voxwerk.material.klassen import KLASSEN, NICHT_IM_DATENBLATT, klasse_von
from voxwerk.material.profil import Werkstoffprofil
from voxwerk.material.schaetzung import schaetzung_herkunft
from voxwerk.ui import einheiten as eh
from voxwerk.ui.materialwerte import (
    DATENBLATT_FELDER,
    DATENQUALITAET,
    DICHTE_G_CM3,
    EXPERTENFELDER,
    FELDER,
    datenblattwerte_aus_profil,
    profil_aus_werten,
    werte_aus_profil,
)
from voxwerk.ui.qt.bausteine import RadSchutz
from voxwerk.ui.qt.einheitenfeld import EinheitenFeld
from voxwerk.ui.sprache import uebersetze, vorlage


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

        # Der Inhalt scrollt, die Knöpfe bleiben unten: Der Dialog war 1.200 Pixel hoch, höher als
        # mancher Bildschirm, und "OK" lag außerhalb (21.11.2026).
        aussen = QtWidgets.QVBoxLayout(self)
        inhalt = QtWidgets.QWidget()
        anordnung = QtWidgets.QVBoxLayout(inhalt)
        anordnung.addWidget(self._kopfzeile())

        # **Datenblatt-Modus.** Normal: Dichte, E1, E3, Xt, Zt (und weitere Datenblattwerte) werden
        # eingegeben; die sechs Werte, die kein Datenblatt nennt, sind angenommen und folgen daraus.
        # Experten-Modus: auch sie sind Eingaben (gemessene Werte). Siehe `material/schaetzung.py`.
        self._experte = QtWidgets.QCheckBox(
            uebersetze("Experten-Modus (gemessene Werte eintragen)")
        )
        self._experte.setToolTip(
            uebersetze(
                "Aus: Nur die Datenblattwerte werden eingegeben; nu12, nu13, G13, Xc, Zc und S "
                "sind angenommen und folgen daraus. An: auch diese Werte (und die Streuungen) "
                "sind Eingaben, etwa aus eigenen Messungen."
            )
        )
        self._experte.setChecked(len(profil.angenommen) < len(NICHT_IM_DATENBLATT))
        anordnung.addWidget(self._experte)

        maske = QtWidgets.QFormLayout()
        experten_maske = QtWidgets.QFormLayout()
        self._felder: dict[str, QtWidgets.QDoubleSpinBox | EinheitenFeld] = {}
        werte = werte_aus_profil(profil)
        for feld in FELDER:
            ziel = experten_maske if feld.schluessel in EXPERTENFELDER else maske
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
                ziel.addRow(uebersetze(feld.name), kasten)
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
            ziel.addRow(uebersetze(feld.name), kasten)

        # Die weiteren Datenblattwerte: freiwillig, ohne Rechenwirkung; null heißt "nicht
        # angegeben".
        datenblatt_maske = QtWidgets.QFormLayout()
        self._datenblatt: dict[str, QtWidgets.QDoubleSpinBox | EinheitenFeld] = {}
        vorhanden = datenblattwerte_aus_profil(profil)
        for feld in DATENBLATT_FELDER:
            wert = vorhanden[feld.schluessel] or 0.0
            if feld.einheit == " MPa":
                kasten = EinheitenFeld(
                    "spannung",
                    einheiten.einheit("spannung"),
                    10.0**-feld.stellen,
                    0.0,
                    max(feld.gross, wert),
                )
                kasten.setze_intern(wert)
            else:
                kasten = QtWidgets.QDoubleSpinBox()
                kasten.setSuffix(feld.einheit)
                kasten.setDecimals(feld.stellen)
                kasten.setKeyboardTracking(False)
                kasten.setRange(0.0, max(feld.gross, wert))
                kasten.setValue(wert)
            kasten.setSpecialValueText("–")
            if feld.hinweis:
                kasten.setToolTip(uebersetze(feld.hinweis))
            self._datenblatt[feld.schluessel] = kasten
            datenblatt_maske.addRow(uebersetze(feld.name), kasten)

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
        maske.addRow(uebersetze("Z-Verhältnisse aus Klasse"), waehler)

        self._probenprofil = QtWidgets.QLineEdit(profil.probenprofil)
        # Ein langer Text scrollt sonst ans Ende und zeigt seinen Schluss.
        self._probenprofil.setCursorPosition(0)
        self._probenprofil.setPlaceholderText(
            uebersetze("wie die Proben gedruckt wurden, aus denen die Kennwerte stammen")
        )
        maske.addRow(uebersetze("Probenprofil"), self._probenprofil)

        gruppe_daten = QtWidgets.QGroupBox(uebersetze("Datenblattwerte"))
        gruppe_daten.setLayout(maske)
        anordnung.addWidget(gruppe_daten)
        gruppe_weitere = QtWidgets.QGroupBox(
            uebersetze("Weitere Datenblattwerte (ohne Rechenwirkung)")
        )
        gruppe_weitere.setLayout(datenblatt_maske)
        anordnung.addWidget(gruppe_weitere)
        self._gruppe_experte = QtWidgets.QGroupBox(uebersetze("Angenommene Werte"))
        self._gruppe_experte.setLayout(experten_maske)
        anordnung.addWidget(self._gruppe_experte)

        self._experte.toggled.connect(self._experte_umgeschaltet)
        for schluessel in ("E1_MPa", "E3_MPa", "Xt_MPa", "Zt_MPa"):
            self._felder[schluessel].valueChanged.connect(self._schaetzung_nachziehen)
        self._experten_bedienbar()

        self._hinweis = QtWidgets.QLabel("")
        self._hinweis.setWordWrap(True)
        self._hinweis.setProperty("rolle", "warnung")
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
        rolle = QtWidgets.QScrollArea()
        rolle.setWidgetResizable(True)
        rolle.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        rolle.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolle.setWidget(inhalt)
        aussen.addWidget(rolle, 1)
        aussen.addWidget(knoepfe)
        RadSchutz(rolle).schuetze(inhalt)
        hoehe = inhalt.sizeHint().height() + 80
        verfuegbar = self.screen().availableGeometry().height() if self.screen() else 800
        self.resize(inhalt.sizeHint().width() + 40, min(hoehe, int(0.9 * verfuegbar)))

    def _kopfzeile(self) -> QtWidgets.QLabel:
        text = QtWidgets.QLabel(
            uebersetze(
                "Geändert wird hier nur der Entwurf. Gerechnet wird weiter mit dem "
                "Profil aus der Datei, bis 'Profil speichern' die Werte dorthin "
                "schreibt -- ein Materialprofil gehört nicht in die Studie."
            )
        )
        text.setWordWrap(True)
        text.setProperty("rolle", "hinweis")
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

    # ------------------------------------------------------------------ #
    # Normaler Modus und Experten-Modus
    # ------------------------------------------------------------------ #

    def _experten_bedienbar(self) -> None:
        """Im Experten-Modus sind die angenommenen Werte Eingaben, sonst nur Anzeige."""
        an = self._experte.isChecked()
        for schluessel in EXPERTENFELDER:
            self._felder[schluessel].setEnabled(an)
        self._gruppe_experte.setTitle(
            uebersetze("Werte aus Messung (Experten-Modus)")
            if an
            else uebersetze("Angenommene Werte (aus den Datenblattwerten geschätzt)")
        )

    def _normale_werte(self) -> dict[str, float] | None:
        """Die Werte der Maske, wie der normale Modus sie ergibt; `None`, wenn nicht schätzbar."""
        return self._normale_werte_oder_grund()[0]

    def _normale_werte_oder_grund(self) -> tuple[dict[str, float] | None, str | None]:
        """Wie `_normale_werte`, dazu der Grund, wenn die Schätzung nicht geht."""
        try:
            normal = profil_aus_werten(self._vorlage, self.werte(), experte=False)
        except (KeyError, ValueError) as fehler:
            return None, str(fehler)
        return werte_aus_profil(normal), None

    def _schaetzung_nachziehen(self, *_args) -> None:
        """Im normalen Modus zeigen die angenommenen Felder, was aus den Datenblattwerten folgt."""
        if self._experte.isChecked():
            return
        self._expertenfelder_setzen(self._normale_werte())

    def _expertenfelder_setzen(self, werte: dict[str, float] | None) -> None:
        if werte is None:
            return
        for schluessel in EXPERTENFELDER:
            self._setze(schluessel, werte[schluessel])

    def _expertenwerte_weichen_ab(self) -> bool:
        """Stehen im Experten-Feld Werte, die der normale Modus anders hätte?"""
        normal = self._normale_werte()
        if normal is None:
            return False
        jetzt = self.werte()
        stellen = {f.schluessel: f.stellen for f in FELDER}
        return any(
            round(jetzt[k], stellen[k]) != round(normal[k], stellen[k]) for k in EXPERTENFELDER
        )

    def _experte_umgeschaltet(self, an: bool) -> None:
        if not an and self._expertenwerte_weichen_ab():
            antwort = QtWidgets.QMessageBox.question(
                self,
                uebersetze("Material"),
                uebersetze(
                    "Im normalen Modus sind nu12, nu13, G13, Xc, Zc, S und die Streuungen "
                    "angenommen. Die Werte, die du im Experten-Modus eingetragen hast, gehen "
                    "dabei verloren. Trotzdem wechseln?"
                ),
            )
            if antwort != QtWidgets.QMessageBox.StandardButton.Yes:
                self._experte.blockSignals(True)
                self._experte.setChecked(True)
                self._experte.blockSignals(False)
                return
        if not an:
            normal, grund = self._normale_werte_oder_grund()
            if normal is None:
                # Ohne Schätzung blieben die Werte still stehen, und erst OK meldete den Fehler
                # (Audit B21, 04.12.2026). Jetzt gleich der Grund, und der Experten-Modus bleibt.
                QtWidgets.QMessageBox.warning(
                    self,
                    uebersetze("Material"),
                    vorlage(
                        "Der normale Modus kann die Werte dieses Materials nicht schätzen: "
                        "{grund} Der Experten-Modus bleibt an.",
                        grund=uebersetze(grund or ""),
                    ),
                )
                self._experte.blockSignals(True)
                self._experte.setChecked(True)
                self._experte.blockSignals(False)
                return
            self._expertenfelder_setzen(normal)
        self._experten_bedienbar()

    def datenblattwerte(self) -> dict[str, float | None]:
        """Die weiteren Datenblattwerte der Maske; `None`, wo das Feld leer (null) ist."""
        ergebnis: dict[str, float | None] = {}
        for schluessel, kasten in self._datenblatt.items():
            wert = kasten.intern() if isinstance(kasten, EinheitenFeld) else kasten.value()
            ergebnis[schluessel] = None if wert == 0.0 else float(wert)
        return ergebnis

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
            probenprofil = self._probenprofil.text()
            if not self._experte.isChecked() and not probenprofil.strip():
                # Die Herkunft gehört dazu: Sonst stünden im Bericht elf Zahlen, von denen sechs
                # angenommen sind, und keine sagte es.
                probenprofil = schaetzung_herkunft("dem Datenblatt")
            self.profil = profil_aus_werten(
                self._vorlage,
                self.werte(),
                datenqualitaet=self._qualitaet.currentData(),
                probenprofil=probenprofil,
                hersteller=self._hersteller.text(),
                klasse=self._klasse.currentData() or "",
                datenblatt=self.datenblattwerte(),
                experte=self._experte.isChecked(),
            )
        except (KeyError, ValueError) as fehler:
            QtWidgets.QMessageBox.critical(self, "Material", str(fehler))
            return
        self.accept()


class IsotropMaterialDialog(QtWidgets.QDialog):
    """Die Werte eines **isotropen** Werkstoffs ändern (isotroper Modus, 15.11.2026).

    Fünf Zahlen statt fünfzehn: Elastizitätsmodul, Querkontraktion, Streckgrenze, Dichte und
    Sicherheitsfaktor. Das neue Profil entsteht über dieselbe Prüfung wie beim Lesen einer Datei
    (`profil_aus_daten`, `typ: isotrop`); der Dialog entscheidet nichts. Wie `MaterialDialog`
    arbeitet er auf einer Kopie: `profil` trägt nach dem Annehmen das neue Profil.
    """

    def __init__(
        self, profil: Werkstoffprofil, eltern=None, einheiten: eh.Einheitenwahl = eh.METRISCH
    ) -> None:
        super().__init__(eltern)
        if not profil.ist_isotrop:
            raise ValueError("Der Dialog gilt nur für isotrope Profile.")
        self.setWindowTitle(f"{uebersetze('Material')}: {profil.name}")
        self._vorlage = profil
        self.profil = profil
        anordnung = QtWidgets.QVBoxLayout(self)
        anordnung.addWidget(QtWidgets.QLabel(f"<b>{profil.name}</b>"))
        maske = QtWidgets.QFormLayout()
        self._felder: dict[str, QtWidgets.QDoubleSpinBox] = {}
        # Was ein Feld beim Öffnen zeigte, und der genaue Wert dahinter: Bleibt die Anzeige, gilt
        # der genaue Wert. OK ohne Änderung rundete sonst E auf ganze MPa und die Dichte auf drei
        # Stellen (Audit B20, 04.12.2026).
        self._start: dict[str, tuple[float, float]] = {}
        werte = {
            "E_MPa": profil.steifigkeit.E1_MPa,
            "nu": profil.steifigkeit.nu12,
            "streckgrenze_MPa": float(profil.streckgrenze_MPa),
            "dichte_g_cm3": profil.dichte_t_mm3 * DICHTE_G_CM3,
            "sicherheitsfaktor": profil.sicherheitsfaktor,
        }
        for schluessel, name, einheit, stellen, klein, gross in (
            ("E_MPa", "Elastizitätsmodul E", " MPa", 0, 1.0, 1.0e6),
            ("nu", "Querkontraktion nu", "", 3, -0.99, 0.499),
            ("streckgrenze_MPa", "Streckgrenze Re", " MPa", 1, 1.0, 5000.0),
            ("dichte_g_cm3", "Dichte", " g/cm³", 3, 0.01, 30.0),
            ("sicherheitsfaktor", "Sicherheitsfaktor", "", 2, 1.0, 20.0),
        ):
            wert = werte[schluessel]
            if einheit == " MPa":
                # Spannungen in der eingestellten Einheit wie im FDM-Dialog (Audit B20); das
                # Feld merkt sich den genauen Wert selbst.
                kasten = EinheitenFeld(
                    "spannung",
                    einheiten.einheit("spannung"),
                    10.0**-stellen,
                    min(klein, wert),
                    max(gross, wert),
                )
                kasten.setze_intern(wert)
            else:
                kasten = QtWidgets.QDoubleSpinBox()
                kasten.setSuffix(einheit)
                kasten.setDecimals(stellen)
                kasten.setKeyboardTracking(False)
                # Erst die Spanne, dann der Wert; die Spanne umfasst, was in der Datei steht.
                kasten.setRange(min(klein, wert), max(gross, wert))
                kasten.setValue(wert)
                self._start[schluessel] = (kasten.value(), wert)
            self._felder[schluessel] = kasten
            maske.addRow(uebersetze(name), kasten)
        anordnung.addLayout(maske)
        knoepfe = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        knoepfe.button(QtWidgets.QDialogButtonBox.StandardButton.Cancel).setText(
            uebersetze("Abbrechen")
        )
        knoepfe.accepted.connect(self._annehmen)
        knoepfe.rejected.connect(self.reject)
        anordnung.addWidget(knoepfe)

    def werte(self) -> dict[str, float]:
        """Die Zahlen, wie sie im Dialog stehen (Spannungen in MPa, Dichte in g/cm³)."""
        ergebnis = {}
        for k, f in self._felder.items():
            if isinstance(f, EinheitenFeld):
                ergebnis[k] = f.intern()
                continue
            gezeigt, genau = self._start[k]
            ergebnis[k] = genau if f.value() == gezeigt else float(f.value())
        return ergebnis

    def _annehmen(self) -> None:
        from voxwerk.config.material import profil_aus_daten

        w = self.werte()
        v = self._vorlage
        try:
            self.profil = profil_aus_daten(
                {
                    "typ": "isotrop",
                    "name": v.name,
                    "E_MPa": w["E_MPa"],
                    "nu": w["nu"],
                    "streckgrenze_MPa": w["streckgrenze_MPa"],
                    "dichte_t_mm3": w["dichte_g_cm3"] / DICHTE_G_CM3,
                    "sicherheitsfaktor": w["sicherheitsfaktor"],
                    "datenqualitaet": v.datenqualitaet,
                    "probenprofil": v.probenprofil,
                    "hersteller": v.hersteller,
                    "klasse": v.klasse,
                },
                "dem Material im Dialog",
            )
        except ValueError as fehler:
            QtWidgets.QMessageBox.warning(self, uebersetze("Material"), str(fehler))
            return
        self.accept()
