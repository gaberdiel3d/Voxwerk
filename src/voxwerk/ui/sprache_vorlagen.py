# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
"""Englische Fassungen der Sätze mit Werten (Vorlagen mit Lücken `{0}`, `{1}` ...).

Jede deutsche Vorlage entspricht einem f-String im Quelltext: Wo dort ein Wert eingesetzt wird,
steht hier eine nummerierte Lücke. `ui.sprache.uebersetze` erkennt einen fertigen deutschen Satz an
seiner Vorlage und setzt die Werte in die englische ein. Erzeugt und geprüft wird die Liste mit
`tests/test_uebersetzung_vollstaendig.py`; die Übersetzungen sind von Hand.
"""

from __future__ import annotations

VORLAGEN: dict[str, str] = {
    # Oberfläche (27.11.2026)
    "Die Bauteillage heißt doppelt: {0}.": "The part orientation name appears twice: {0}.",
    "Die Stelle der Bauteillage muss ab 0 sein, angegeben ist {0}.": (
        "The position of the part orientation must be 0 or more, given is {0}."
    ),
    "{0} muss zwischen {1} und 1 liegen, angegeben ist {2}.": (
        "{0} must lie between {1} and 1, given is {2}."
    ),
    "Der kleinste Durchmesser in XY muss positiv sein, angegeben ist {0} mm.": (
        "The smallest diameter in XY must be positive, given is {0} mm."
    ),
    (
        "Die Masse des Entwurfsraums muss positiv sein, angegeben ist {0} t. "
        "Ohne Entwurfsraum gibt es nichts zu reduzieren."
    ): (
        "The mass of the design space must be positive, given is {0} t. Without "
        "a design space there is nothing to reduce."
    ),
    (
        "Die Zielmasse {0} g ist größer als die Ausgangsmasse {1} g. Es lässt "
        "sich nur Material entfernen, keines hinzufügen."
    ): (
        "The target mass {0} g is larger than the starting mass {1} g. Material "
        "can only be removed, not added."
    ),
    "Die geschützte Masse darf nicht negativ sein, angegeben ist {0} t.": (
        "The protected mass must not be negative, given is {0} t."
    ),
    "Die Auflösung muss positiv sein, nicht {0}.": "The resolution must be positive, not {0}.",
    "In den Einheiten fehlt: {0}.": "Missing from the units: {0}.",
    "Unbekannte Einheit '{0}'. Möglich sind: {1}.": "Unknown unit '{0}'. Possible are: {1}.",
    "Unbekannte Größe '{0}'. Möglich sind: {1}.": "Unknown quantity '{0}'. Possible are: {1}.",
    "'{0}' ist weder STEP noch STL. Lesbar sind: {1}.": (
        "'{0}' is neither STEP nor STL. Readable are: {1}."
    ),
    (
        "Das Profil '{0}' ist {1} Profil, der Modus ist aber '{2}'. Im isotropen "
        "Modus gelten nur isotrope Profile ('typ: isotrop'), im FDM-Modus nur FDM-Profile."
    ): (
        "The profile '{0}' is {1} profile, but the mode is '{2}'. In isotropic "
        "mode only isotropic profiles apply ('typ: isotrop'), in FDM mode only "
        "FDM profiles."
    ),
    "Der Modus ist {0}. Möglich sind: {1}.": "The mode is {0}. Possible are: {1}.",
    "Die Modelldatei '{0}' gibt es nicht.": "The model file '{0}' does not exist.",
    (
        "Die Voxelkante startet bei {0} mm statt der empfohlenen {1} mm: Mit {2} "
        "mm bräuchte die Optimierung rund {3} GB, frei sind {4} GB (Schätzung "
        "aus Messungen an einem Bauteil). Feiner stellen geht, wenn der Speicher reicht."
    ): (
        "The voxel size starts at {0} mm instead of the recommended {1} mm: with "
        "{2} mm the optimisation would need about {3} GB, {4} GB are free "
        "(estimate from measurements on one part). A finer setting is possible "
        "if the memory suffices."
    ),
    "Es ist kein {0}Werkstoffprofil zu finden. Durchsucht wurden: ": (
        "No {0}material profile can be found. Searched were: "
    ),
    (
        "Zu '{0}' fehlt die Längeneinheit. STL trägt keine -- die Datei besteht "
        "nur aus Zahlen, und Millimeter anzunehmen wäre geraten. Gib sie an (zum "
        "Beispiel 'mm' oder 'inch')."
    ): (
        "The length unit is missing for '{0}'. STL carries none -- the file "
        "consists only of numbers, and assuming millimetres would be a guess. "
        "Please state it (for example 'mm' or 'inch')."
    ),
    "Das Dreieck {0} gibt es in diesem Netz nicht.": "Triangle {0} does not exist in this mesh.",
    "Die angeklickte CAD-Fläche ist eine Fläche der Art '{0}', nicht '{1}'.": (
        "The clicked CAD face is a face of type '{0}', not '{1}'."
    ),
    "Die angeklickte CAD-Fläche ist nicht eben, sie ist um {0} mm gewölbt.": (
        "The clicked CAD face is not flat, it is curved by {0} mm."
    ),
    (
        "Die angeklickte Fläche besteht nur aus {0} Dreieck(en). Daraus lässt "
        "sich keine Ausdehnung bestimmen."
    ): ("The clicked face consists of only {0} triangle(s). No extent can be determined from it."),
    (
        "Die angeklickte Fläche besteht nur aus {0} Dreiecken. Daraus lässt sich "
        "kein Kegel bestimmen -- entweder ist das keine Senkung, oder das Netz "
        "ist dort zu grob."
    ): (
        "The clicked face consists of only {0} triangles. No cone can be "
        "determined from it -- either this is not a countersink, or the mesh is "
        "too coarse there."
    ),
    (
        "Die angeklickte Fläche besteht nur aus {0} Dreiecken. Daraus lässt sich "
        "kein Radius bestimmen -- entweder ist das keine Bohrung, oder das Netz "
        "ist dort zu grob."
    ): (
        "The clicked face consists of only {0} triangles. No radius can be "
        "determined from it -- either this is not a hole, or the mesh is too coarse there."
    ),
    (
        "Die angeklickte Fläche ist gekrümmt, aber kein Kegel (Abweichung {0} "
        "gegen die Grenze {1}). Eine Kugel oder Verrundung hat keine Achse; so "
        "ein Bereich lässt sich nur in der Konfigurationsdatei angeben."
    ): (
        "The clicked face is curved, but not a cone (deviation {0} against the "
        "limit {1}). A sphere or fillet has no axis; such a region can only be "
        "given in the configuration file."
    ),
    (
        "Die angeklickte Fläche ist gekrümmt, aber kein Kegel: Der Winkel aus "
        "den Normalen ({0} Grad) passt nicht zur Neigung der Fläche ({1} Grad)."
    ): (
        "The clicked face is curved, but not a cone: the angle from the normals "
        "({0} degrees) does not match the inclination of the face ({1} degrees)."
    ),
    (
        "Die angeklickte Fläche ist gekrümmt, aber kein Zylinder (Abweichung {0} "
        "gegen die Grenze {1}). Eine Kugel oder eine Verrundung hat keine Achse; "
        "so ein Bereich lässt sich nur in der Konfigurationsdatei angeben."
    ): (
        "The clicked face is curved, but not a cylinder (deviation {0} against "
        "the limit {1}). A sphere or fillet has no axis; such a region can only "
        "be given in the configuration file."
    ),
    (
        "Die angeklickte Fläche ist kein Kreiskegel: Die Punkte streuen um {0} "
        "mm um die angepasste Mantellinie."
    ): (
        "The clicked face is not a circular cone: the points scatter by {0} mm "
        "around the fitted generatrix."
    ),
    (
        "Die angeklickte Fläche ist kein Kreiszylinder: Die Punkte streuen um "
        "{0} mm um einen Radius von {1} mm."
    ): (
        "The clicked face is not a circular cylinder: the points scatter by {0} "
        "mm around a radius of {1} mm."
    ),
    (
        "Die angeklickte Fläche ist nicht eben, sie ist gekrümmt: Ihre Normalen "
        "zeigen in mehrere Richtungen (Anteil {0}). Für die Wandung einer "
        "Bohrung gibt es den geschützten Bereich als Hohlzylinder; eine Kiste "
        "wäre dort das Falsche."
    ): (
        "The clicked face is not flat, it is curved: its normals point in "
        "several directions (share {0}). For the wall of a hole there is the "
        "protected region as a hollow cylinder; a box would be wrong there."
    ),
    "Es gibt {0} Dreiecke, aber {1} Flächennummern.": (
        "There are {0} triangles, but {1} face numbers."
    ),
    "Es gibt {0} Flächennummern, aber {1} Flächenarten.": (
        "There are {0} face numbers, but {1} face types."
    ),
    "Es werden Dreiecke erwartet, übergeben ist {0}.": "Triangles are expected, given is {0}.",
    "gewölbte Fläche, {0} mm², Stich {1} mm, {2} Dreiecke": (
        "curved face, {0} mm², sag {1} mm, {2} triangles"
    ),
    (
        "{0}, r = {1} bis {2} mm, {3} Grad, Länge {4} mm, Achse {5}, Mitte {6}, "
        "Abweichung {7} mm aus {8} Dreiecken"
    ): (
        "{0}, r = {1} to {2} mm, {3} degrees, length {4} mm, axis {5}, centre "
        "{6}, deviation {7} mm from {8} triangles"
    ),
    "{0}, r = {1} mm, Länge {2} mm, Achse {3}, Mitte {4}, Abweichung {5} mm aus {6} Dreiecken": (
        "{0}, r = {1} mm, length {2} mm, axis {3}, centre {4}, deviation {5} mm from {6} triangles"
    ),
    "Die Flächennummern passen nicht zum Netz: {0} Nummern für {1} Dreiecke.": (
        "The face numbers do not match the mesh: {0} numbers for {1} triangles."
    ),
    "Die Lücke darf nicht negativ sein, angegeben ist {0}.": (
        "The gap must not be negative, given is {0}."
    ),
    "Die Strichlänge muss positiv sein, angegeben ist {0}.": (
        "The dash length must be positive, given is {0}."
    ),
    (
        "Aus einem einzelnen Klick lässt sich keine Auswahl der Art '{0}' "
        "ableiten. Ein Zylinder braucht Achse und Radius, ein Quader seine "
        "Kantenlängen -- beides wäre geraten. Möglich sind: {1}."
    ): (
        "A selection of type '{0}' cannot be derived from a single click. A "
        "cylinder needs an axis and radius, a box its edge lengths -- both would "
        "be guesses. Possible are: {1}."
    ),
    (
        "Der Offset muss größer als null sein, angegeben ist {0}. Eine Zone ohne "
        "Dicke umschließt kein einziges Element."
    ): (
        "The offset must be greater than zero, given is {0}. A zone without "
        "thickness does not enclose a single element."
    ),
    (
        "Die Wandstärke muss größer als null sein, angegeben ist {0}. Ein "
        "Hohlzylinder ohne Wand umschließt kein einziges Element -- die "
        "Markierung wäre wirkungslos, ohne dass man es sieht."
    ): (
        "The wall thickness must be greater than zero, given is {0}. A hollow "
        "cylinder without a wall does not enclose a single element -- the "
        "marking would have no effect without anyone noticing."
    ),
    "Unbekannte Seite '{0}'. Möglich sind: {1}.": "Unknown side '{0}'. Possible are: {1}.",
    "Das Lager '{0}' sperrt keine Richtung. Es braucht mindestens eine: x, y oder z.": (
        "The support '{0}' fixes no direction. It needs at least one: x, y or z."
    ),
    "Das Moment der Kraft '{0}' braucht drei endliche Zahlen in N mm.": (
        "The moment of the force '{0}' needs three finite numbers in N mm."
    ),
    "Der Angriffspunkt der Kraft '{0}' braucht drei endliche Zahlen in mm.": (
        "The point of application of the force '{0}' needs three finite numbers in mm."
    ),
    "Der Druck der Kraft '{0}' muss eine endliche Zahl in MPa sein.": (
        "The pressure of the force '{0}' must be a finite number in MPa."
    ),
    "Die Beschleunigung der Schwerkraft muss positiv sein, angegeben ist {0}.": (
        "The gravitational acceleration must be positive, given is {0}."
    ),
    "Die Drehzahl der Fliehkraft muss positiv sein (Umdrehungen je Minute), angegeben ist {0}.": (
        "The rotational speed of the centrifugal force must be positive "
        "(revolutions per minute), given is {0}."
    ),
    (
        "Die Feder '{0}' hat in keiner Richtung eine Steifigkeit. Sie braucht "
        "mindestens eine Richtung über null (N/mm); sonst die Zeile löschen."
    ): (
        "The spring '{0}' has no stiffness in any direction. It needs at least "
        "one direction above zero (N/mm); otherwise delete the row."
    ),
    (
        "Die Federsteifigkeit der Feder '{0}' darf nicht negativ sein. Null "
        "heißt: in dieser Richtung keine Feder."
    ): (
        "The stiffness of the spring '{0}' must not be negative. Zero means: no "
        "spring in this direction."
    ),
    (
        "Die Fliehkraft gehört zu Lastfall {0}, in dem keine Kraft angegeben "
        "ist. Lastfälle entstehen aus den Kräften; lege dort zuerst eine Kraft an."
    ): (
        "The centrifugal force belongs to load case {0}, in which no force is "
        "given. Load cases arise from the forces; create a force there first."
    ),
    (
        "Die Fliehkraft gehört zu Lastfall {0}, in dem nach dieser Änderung "
        "keine Kraft mehr steht. Ändere zuerst die Fliehkraft (anderer Lastfall "
        "oder entfernen)."
    ): (
        "The centrifugal force belongs to load case {0}, which no longer "
        "contains a force after this change. Change the centrifugal force first "
        "(other load case or remove)."
    ),
    "Die Kraft '{0}' braucht einen Lastfall ab 1, angegeben ist {1}.": (
        "The force '{0}' needs a load case of 1 or more, given is {1}."
    ),
    (
        "Die Last '{0}' hat Kraft und Druck zugleich. Es gilt entweder eine "
        "Kraft oder ein Druck; beides wäre doppelt gemeint."
    ): (
        "The load '{0}' has force and pressure at the same time. Either a force "
        "or a pressure applies; both would be meant twice."
    ),
    (
        "Die Last '{0}' hat eine Torsion, die Auswahl ist aber '{1}'. Die "
        "Torsion dreht um die Achse einer Bohrung oder Welle und braucht eine "
        "Zylinderauswahl."
    ): (
        "The load '{0}' has a torsion, but the selection is '{1}'. The torsion "
        "rotates about the axis of a hole or shaft and needs a cylinder selection."
    ),
    (
        "Die Last '{0}' hat einen Angriffspunkt ohne Kraft. Der Angriffspunkt "
        "gehört zu einer Kraft; bei einem Druck oder einem reinen Moment gibt es keinen."
    ): (
        "The load '{0}' has a point of application without a force. The point of "
        "application belongs to a force; a pressure or a pure moment has none."
    ),
    (
        "Die Last '{0}' hat {1} Auswahlen und zugleich eine {2}. Beides gilt nur "
        "für eine einzelne Bohrung; für mehrere Flächen verteilt sich die Last "
        "gleichmäßig nach Fläche."
    ): (
        "The load '{0}' has {1} selections and at the same time a {2}. Both "
        "apply only to a single hole; for several faces the load is distributed "
        "evenly by area."
    ),
    (
        "Die Last '{0}' ist null. Ein Lastfall ohne Last verschiebt nichts und "
        "macht den Festigkeitsnachweis wertlos -- lösche die Zeile, wenn sie "
        "nicht mehr gebraucht wird."
    ): (
        "The load '{0}' is zero. A load case without a load displaces nothing "
        "and makes the strength verification worthless -- delete the row if it "
        "is no longer needed."
    ),
    (
        "Die Last '{0}' verbindet Druck mit einer Bolzenpressung. Für einen "
        "Flächendruck gilt die gleichmäßige Verteilung."
    ): (
        "The load '{0}' combines pressure with a bolt bearing pressure. For a "
        "surface pressure the uniform distribution applies."
    ),
    (
        "Die Lastfälle müssen fortlaufend ab 1 nummeriert sein, angegeben sind "
        "{0}. Es fehlt mindestens eine Nummer dazwischen."
    ): (
        "The load cases must be numbered consecutively from 1, given are {0}. At "
        "least one number in between is missing."
    ),
    "Die Richtung '{0}' im Lager '{1}' gibt es nicht (x, y, z).": (
        "The direction '{0}' in the support '{1}' does not exist (x, y, z)."
    ),
    (
        "Die Schwerkraft gehört zu Lastfall {0}, in dem keine Kraft angegeben "
        "ist. Lastfälle entstehen aus den Kräften; lege dort zuerst eine Kraft an."
    ): (
        "Gravity belongs to load case {0}, in which no force is given. Load "
        "cases arise from the forces; create a force there first."
    ),
    (
        "Die Schwerkraft gehört zu Lastfall {0}, in dem nach dieser Änderung "
        "keine Kraft mehr steht. Ändere zuerst die Schwerkraft (anderer Lastfall "
        "oder entfernen)."
    ): (
        "Gravity belongs to load case {0}, which no longer contains a force "
        "after this change. Change gravity first (other load case or remove)."
    ),
    "Die Torsion der Kraft '{0}' muss eine endliche Zahl sein.": (
        "The torsion of the force '{0}' must be a finite number."
    ),
    (
        "Eine Auswahl der Art '{0}' hat keinen Offset, der sich in der Liste "
        "ändern ließe. Lösche sie und markiere neu."
    ): (
        "A selection of type '{0}' has no offset that could be changed in the "
        "list. Delete it and mark it again."
    ),
    "Unbekannte Art '{0}'. Möglich sind: {1}.": "Unknown type '{0}'. Possible are: {1}.",
    (
        "Zwei {0} tragen denselben Namen: {1}. Die Namen stehen in der Datei und "
        "im Bericht; doppelt wäre nicht zu unterscheiden, welcher gemeint ist."
    ): (
        "Two {0} have the same name: {1}. The names appear in the file and in "
        "the report; with duplicates it could not be told which one is meant."
    ),
    "gewölbte Fläche {0} mm², Schale {1} mm": "curved face {0} mm², shell {1} mm",
    "gewölbte Fläche {0} mm², {1} Dreiecke": "curved face {0} mm², {1} triangles",
    "{0} Auswahlen, verteilt nach Fläche: ": "{0} selections, distributed by area: ",
    "Es fehlen Werte für: {0}.": "Values are missing for: {0}.",
    "Die größte Kantenlänge muss positiv sein, angegeben ist {0}.": (
        "The largest edge length must be positive, given is {0}."
    ),
    "umgerechnet aus der Angabe in {0}": "converted from the value in {0}",
    "{0} -- vor dem Lauf": "{0} -- before the run",
    "\nF = {0} am Gitter {1} mm; Kurzläufe auf {2} mm ({3} Elemente), {4} s.": (
        "\nF = {0} on the grid {1} mm; short runs on {2} mm ({3} elements), {4} s."
    ),
    (
        "Der Werkstoff hat den Sicherheitsfaktor {0}; er gilt im Lauf. Hier wird "
        "er nicht noch einmal aufgeschlagen: Der Faktor oben ersetzt ihn. Bei "
        "gleichem Wert ({1}) gilt dasselbe Kriterium wie im Lauf."
    ): (
        "The material has the safety factor {0}; it applies in the run. Here it "
        "is not added again: the factor above replaces it. With the same value "
        "({1}) the same criterion applies as in the run."
    ),
    "Die Analyse ist gescheitert: {0}": "The analysis failed: {0}",
    "Die Analyse konnte nicht gespeichert werden: {0}": "The analysis could not be saved: {0}",
    "Die Berechnung ging nicht: {0}": "The calculation did not work: {0}",
    "Die Einheit '{0}' gehört nicht zur Größe '{1}'.": (
        "The unit '{0}' does not belong to the quantity '{1}'."
    ),
    " -- dazu die geschützte Zone '{0}_zone' mit {1}": (
        " -- plus the protected zone '{0}_zone' with {1}"
    ),
    " -- dazu {0} geschützte Zonen mit {1}": " -- plus {0} protected zones with {1}",
    "Beschriftung nicht darstellbar: {0}": "Labels cannot be displayed: {0}",
    "Bettfläche '{0}' vorgemerkt: Punkt {1}, Normale {2} (im CAD-System).": (
        "Bed face '{0}' noted: point {1}, normal {2} (in the CAD system)."
    ),
    "Das Ergebnis ließ sich nicht nach '{0}' schreiben: {1}": (
        "The result could not be written to '{0}': {1}"
    ),
    "Das letzte Ergebnis ließ sich nicht zeigen: {0}": "The last result could not be shown: {0}",
    (
        "Dateiname des Profils. Gespeichert wird nach\n"
        "{0}\nund gilt damit für alle Projekte; ein vorhandener Name wird ersetzt:"
    ): (
        "File name of the profile. It is saved to\n"
        "{0}\nand thus applies to all projects; an existing name is replaced:"
    ),
    (
        "Der Lauf ließ sich nicht in die Projektdatei übernehmen: {0}. Er bleibt "
        "im Arbeitsordner und kommt beim nächsten Speichern hinein."
    ): (
        "The run could not be added to the project file: {0}. It stays in the "
        "working folder and is added at the next save."
    ),
    "Die Werte ließen sich nicht in den Lauf kopieren: {0}": (
        "The values could not be copied into the run: {0}"
    ),
    "Ergebnis als STEP exportiert: {0}": "Result exported as STEP: {0}",
    "Für '{0}' ist keine Adresse hinterlegt.": "No address is stored for '{0}'.",
    "Geschützter Bereich '{0}' vorgemerkt: {1}, Offset {2}.": (
        "Protected region '{0}' noted: {1}, offset {2}."
    ),
    "Kalibriert über {0} bis {1} Elemente.": "Calibrated over {0} to {1} elements.",
    "Lager und Kräfte geändert: {0} Lager, {1} Kräfte.": (
        "Supports and forces changed: {0} supports, {1} forces."
    ),
    "Markierung nicht darstellbar: {0}": "Marking cannot be displayed: {0}",
    "Markierung nicht eingefärbt: {0}": "Marking not coloured: {0}",
    "Materialprofil '{0}' geladen. 'Übernehmen' rechnet damit weiter.": (
        "Material profile '{0}' loaded. 'Apply' continues the calculation with it."
    ),
    "Name für diese {0}:": "Name for this {0}:",
    "Profil geschrieben: {0}. 'Übernehmen' rechnet damit weiter.": (
        "Profile written: {0}. 'Apply' continues the calculation with it."
    ),
    "Symmetrieebene '{0}' vorgemerkt: Punkt {1}, Normale {2} (im CAD-System).": (
        "Symmetry plane '{0}' noted: point {1}, normal {2} (in the CAD system)."
    ),
    "Warnung: {0} Das Feld steht auf der Voreinstellung.": (
        "Warning: {0} The field is set to the default."
    ),
    "gewölbte Fläche {0} mm²": "curved face {0} mm²",
    "{0}  (davon {1} geschützt)": "{0}  (of which {1} protected)",
    "{0} '{1}' vorgemerkt: {2} (im CAD-System){3}.": "{0} '{1}' noted: {2} (in the CAD system){3}.",
    "    {0} Elemente, {1} s je Iteration, {2} MB Löser": (
        "    {0} elements, {1} s per iteration, {2} MB solver"
    ),
    "    {0} mm geht nicht: {1}": "    {0} mm does not work: {1}",
    "Rechenzeit: nicht schätzbar -- {0}": "Computing time: cannot be estimated -- {0}",
    "{0} Elemente, Rechenzeit rund {1} ({2} s je Iteration, {3} Iterationen), Löser {4} MB": (
        "{0} elements, computing time about {1} ({2} s per iteration, {3} "
        "iterations), solver {4} MB"
    ),
    "Der Befehl '{0}' nennt die Methode '{1}', die es am Fenster nicht gibt.": (
        "The command '{0}' names the method '{1}', which does not exist on the window."
    ),
    "Die Leiste nennt die Gruppe '{0}', die es nicht gibt.": (
        "The toolbar names the group '{0}', which does not exist."
    ),
    "Es gibt kein Symbol '{0}'.": "There is no symbol '{0}'.",
    "Die Länge für das Raster muss positiv sein, angegeben ist {0}.": (
        "The length for the grid must be positive, given is {0}."
    ),
    (
        "'{0}' ist für '{1}' nicht möglich: Ziehen bewegt das Bauteil, ein "
        "Doppelklick löst eine einmalige Aktion aus."
    ): (
        "'{0}' is not possible for '{1}': dragging moves the part, a double "
        "click triggers a one-off action."
    ),
    "Der Mausplatz '{0}' ist unbekannt.": "The mouse slot '{0}' is unknown.",
    "Die Aktion '{0}' ist unbekannt.": "The action '{0}' is unknown.",
    (
        "Die Taste {0} ist doppelt belegt: '{1}' und '{2}'. Eine Taste kann nur "
        "eine Aktion auslösen."
    ): ("The key {0} is assigned twice: '{1}' and '{2}'. A key can trigger only one action."),
    "Unbekanntes Dezimaltrennzeichen '{0}'. Möglich sind: {1}.": (
        "Unknown decimal separator '{0}'. Possible are: {1}."
    ),
}
