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
    # Aufbau der Aufgabe (geometry_in, 27.11.2026)
    (
        "Das umsortierte Feld hat die Form {0}, das Zielgitter erwartet {1}. Das "
        "ist ein Fehler in der Abbildung, nicht in den Eingaben."
    ): (
        "The reordered field has the shape {0}, the target grid expects {1}. "
        "This is an error in the mapping, not in the inputs."
    ),
    (
        "Kraft '{0}': {1} von {2} Angriffsknoten ({3}) liegen am Lager (zum "
        "Beispiel am Rand einer Bohrung) und tragen nichts, ihre Last läuft ins "
        "Lager. Die übrigen Knoten übernehmen sie (rund {4} der Kraft); die "
        "Gesamtkraft bleibt wie angegeben."
    ): (
        "Force '{0}': {1} of {2} load nodes ({3}) lie at the support (for "
        "example at the edge of a hole) and carry nothing, their load goes into "
        "the support. The remaining nodes take it over (about {4} of the force); "
        "the total force stays as given."
    ),
    "Die Bettfläche '{0}' steht nicht in der Konfiguration. Angegeben sind: {1}.": (
        "The bed face '{0}' is not in the configuration. Given are: {1}."
    ),
    (
        "In der Konfiguration steht 'richtung_wahl: kurzsimulation'. Welche Lage "
        "das ist, rechnet die Kurzrechnung aus "
        "(`manufacturing.orientation.kurzrechnung`, auf der Kommandozeile der "
        "Befehl 'ausrichtung'). Ihr Ergebnis ist ein **Vorschlag**: Setze danach "
        "'richtung_wahl' auf einen der Namen ({0}) oder gib die Fläche beim "
        "Aufbau mit. Der Aufbau wählt nicht selbst -- das Konzept lässt die Wahl "
        "beim Nutzer."
    ): (
        "The configuration says 'richtung_wahl: kurzsimulation'. Which "
        "orientation that is, the short calculation works out "
        "(`manufacturing.orientation.kurzrechnung`, on the command line the "
        "command 'ausrichtung'). Its result is a **suggestion**: then set "
        "'richtung_wahl' to one of the names ({0}) or pass the face when "
        "building. The build does not choose by itself -- the concept leaves the "
        "choice to the user."
    ),
    (
        "Federn ({0}): {1} von {2} gefederten Freiheitsgraden liegen an "
        "gesperrten Knoten eines Lagers; dort fällt die Feder weg, das Lager hält fest."
    ): (
        "Springs ({0}): {1} of {2} sprung degrees of freedom lie at fixed nodes "
        "of a support; there the spring is dropped, the support holds."
    ),
    (
        "Kraft '{0}': Die Fläche liegt ganz am Lager. Dort läuft die Last "
        "unmittelbar ins Lager und wäre wirkungslos."
    ): (
        "Force '{0}': the face lies entirely at the support. There the load goes "
        "directly into the support and would have no effect."
    ),
    (
        "{0} '{1}' verwendet die Auswahlart '{2}'. Das ist eine Volumenauswahl; "
        "Lager und Kräfte brauchen eine Fläche (zylinder, kegel, ebene, "
        "flaechenstueck oder markerdatei), weil sie auf Knoten wirken."
    ): (
        "{0} '{1}' uses the selection type '{2}'. That is a volume selection; "
        "supports and forces need a face (zylinder, kegel, ebene, flaechenstueck "
        "or markerdatei), because they act on nodes."
    ),
    (
        "Der geschützte Bereich '{0}' verwendet die Auswahlart '{1}'. Das ist "
        "eine Flächenauswahl; geschützte Bereiche brauchen ein Volumen "
        "(hohlzylinder, hohlkegel, flaechenschale oder quader), weil sie "
        "Elemente festlegen."
    ): (
        "The protected region '{0}' uses the selection type '{1}'. That is a "
        "face selection; protected regions need a volume (hohlzylinder, "
        "hohlkegel, flaechenschale or quader), because they fix elements."
    ),
    (
        "Keine Lagerung sperrt die Druckrichtung {0}. Das Bauteil könnte in "
        "dieser Richtung wegrutschen, und das Gleichungssystem wäre nicht "
        "lösbar. Sperre die Richtung in einem Lager."
    ): (
        "No support fixes the print direction {0}. The part could slide away in "
        "this direction, and the system of equations could not be solved. Fix "
        "the direction in a support."
    ),
    (
        "Die Symmetrieebene '{0}' steht im Druckkoordinatensystem schräg. Sie "
        "braucht eine achsparallele Lage (die Normale in CAD muss auf eine Achse "
        "des gedrehten Bauteils fallen, nicht schräg dazu)."
    ): (
        "The symmetry plane '{0}' is oblique in the print coordinate system. It "
        "needs an axis-parallel position (the normal in CAD must fall on an axis "
        "of the rotated part, not at an angle to it)."
    ),
    (
        "Die Symmetrieebene '{0}' steht senkrecht zur Druckrichtung. Der "
        "Überhangfilter macht den Entwurf nach oben druckbar, ein nach oben und "
        "unten spiegelbildlicher Entwurf hätte auf einer Seite Überhänge: Beides "
        "zugleich geht nicht. Wähle eine Ebene in x oder y, eine andere "
        "Bauteillage oder schalte den Überhangfilter aus (Stützen im Druck)."
    ): (
        "The symmetry plane '{0}' is perpendicular to the print direction. The "
        "overhang filter makes the design printable upwards; a design mirrored "
        "up and down would have overhangs on one side: both at once is not "
        "possible. Choose a plane in x or y, another part orientation, or switch "
        "off the overhang filter (supports in the print)."
    ),
    (
        "Symmetrie '{0}': Die Ebene liegt nicht auf dem Voxelgitter und wurde in "
        "der {1}-Achse um {2} mm auf die nächste Gitterebene verschoben "
        "(höchstens eine Viertel-Voxelkante, hier {3} mm)."
    ): (
        "Symmetry '{0}': the plane does not lie on the voxel grid and was moved "
        "by {2} mm along the {1} axis to the nearest grid plane (at most a "
        "quarter voxel size, here {3} mm)."
    ),
    (
        "Symmetrie '{0}': {1} von {2} aktiven Elementen haben keinen aktiven "
        "Spiegelpartner (Rand des Gitters, feste oder leere Zone gegenüber); sie "
        "bleiben frei, der Entwurf ist dort nicht symmetrisch."
    ): (
        "Symmetry '{0}': {1} of {2} active elements have no active mirror "
        "partner (edge of the grid, fixed or empty zone opposite); they stay "
        "free, the design is not symmetric there."
    ),
    (
        "{0} '{1}': Die Ebene schneidet durch das Bauteil: Nur {2} der {3} "
        "Knoten liegen an der Oberfläche, der Rest im Inneren. Eine Ebene ohne "
        "Begrenzung wählt alle Knoten auf ihr, auch tief im Material; gemeint "
        "war vermutlich eine schräge oder gekrümmte Fläche (zum Beispiel die "
        "Senkung einer Bohrung). Klicke die Fläche im Fenster neu an (ebene "
        "Fläche oder die Wandung der Bohrung) oder lege die Auswahl von Hand fest."
    ): (
        "{0} '{1}': the plane cuts through the part: only {2} of the {3} nodes "
        "lie on the surface, the rest inside. A plane without a boundary selects "
        "all nodes on it, even deep in the material; probably an oblique or "
        "curved face was meant (for example the countersink of a hole). Click "
        "the face again in the window (flat face or the wall of the hole) or set "
        "the selection by hand."
    ),
    (
        "{0} '{1}': Die Ebene trifft {2} getrennte Flächenstücke (Knoten je "
        "Stück: {3}). Eine Ebene ohne Begrenzung gilt für jede Stelle des "
        "Bauteils, die auf ihr liegt; gemeint war vermutlich nur ein Stück. "
        "Klicke die Fläche im Fenster neu an: Die Auswahl wird dann auf das "
        "angeklickte Stück begrenzt. Sind alle Stücke gewollt, ist die Warnung ohne Folgen."
    ): (
        "{0} '{1}': the plane hits {2} separate patches (nodes per patch: {3}). "
        "A plane without a boundary applies to every point of the part that lies "
        "on it; probably only one patch was meant. Click the face again in the "
        "window: the selection is then limited to the clicked patch. If all "
        "patches are intended, the warning has no consequences."
    ),
    (
        "Kraft '{0}': Die Fläche liegt in Richtung {1} ganz am Lager. Dort läuft "
        "die Last unmittelbar ins Lager und wäre wirkungslos. Die Kraft braucht "
        "Knoten, die das Lager nicht sperrt."
    ): (
        "Force '{0}': in direction {1} the face lies entirely at the support. "
        "There the load goes directly into the support and would have no effect. "
        "The force needs nodes that the support does not fix."
    ),
    (
        "Das Bauteil liegt schräg im Druckkoordinatensystem; die CAD-Richtung "
        "'{0}' ist dort keine Achse. Lager mit gewählten Richtungen brauchen "
        "eine achsparallele Lage (das Bauteil wird nur um 90 Grad gekippt, nicht "
        "schräg gestellt). Wähle eine andere Bettfläche oder sperre alle drei Richtungen."
    ): (
        "The part lies obliquely in the print coordinate system; the CAD "
        "direction '{0}' is not an axis there. Supports with selected directions "
        "need an axis-parallel position (the part is only tilted by 90 degrees, "
        "not set at an angle). Choose another bed face or fix all three directions."
    ),
    "Die Referenzvoxelisierung ist für die Voxelkante {0} mm gerechnet, verlangt ist {1} mm.": (
        "The reference voxelisation was calculated for the voxel size {0} mm, {1} mm is required."
    ),
    (
        "Die Referenzvoxelisierung gehört zu einem Netz mit {0} mm^3, das "
        "Bauteil hat {1} mm^3. Sie gehört zu einem anderen Bauteil."
    ): (
        "The reference voxelisation belongs to a mesh with {0} mm^3, the part "
        "has {1} mm^3. It belongs to a different part."
    ),
    (
        "Der geschützte Bereich '{0}' liegt vollständig außerhalb des "
        "Entwurfsraums -- vermutlich in einer Aussparung des CAD-Modells. "
        "Geschützte Bereiche müssen den Entwurfsraum überlappen."
    ): (
        "The protected region '{0}' lies completely outside the design space -- "
        "probably in a recess of the CAD model. Protected regions must overlap "
        "the design space."
    ),
    (
        "Vom geschützten Bereich '{0}' liegen {1} von {2} Elementen außerhalb "
        "des Entwurfsraums und bleiben leer."
    ): (
        "Of the protected region '{0}', {1} of {2} elements lie outside the "
        "design space and stay empty."
    ),
    (
        "Die Zielvorgabe passt nicht zum Entwurfsraum: {0} Der Entwurfsraum "
        "wiegt gefüllt {1} g ({2} aktive Elemente)."
    ): (
        "The target does not fit the design space: {0} The filled design space "
        "weighs {1} g ({2} active elements)."
    ),
    (
        "Der geschützte Bereich '{0}' schwebt in der Lage '{1}': {2} von {3} "
        "Elementen können vom Bett aus nicht gestützt werden, auch wenn der "
        "ganze Entwurfsraum gefüllt wäre. Der Optimierer kann daran nichts "
        "ändern -- eine geschützte Zone ist eine Vorgabe. Entweder eine andere "
        "Bauteillage wählen oder im Druck Stützmaterial einplanen."
    ): (
        "The protected region '{0}' floats in the orientation '{1}': {2} of {3} "
        "elements cannot be supported from the bed, even if the whole design "
        "space were filled. The optimiser cannot change that -- a protected zone "
        "is a given. Either choose another part orientation or plan support "
        "material in the print."
    ),
    (
        "Die Auswahl '{0}' ({1}) trifft {2}. Prüfe Lage, Größe und Einheiten -- "
        "alle Angaben in mm und im CAD-Koordinatensystem."
    ): (
        "The selection '{0}' ({1}) hits {2}. Check position, size and units -- "
        "all values in mm and in the CAD coordinate system."
    ),
    "Zylinderfläche, Mitte {0}, Radius {1} mm, Länge {2} mm": (
        "cylindrical face, centre {0}, radius {1} mm, length {2} mm"
    ),
    "Kegelfläche, Mitte {0}, Radius {1} bis {2} mm, Länge {3} mm": (
        "conical face, centre {0}, radius {1} to {2} mm, length {3} mm"
    ),
    "Ebene durch {0} mit Normale {1}{2}": "plane through {0} with normal {1}{2}",
    "Markerflaeche aus einem Netz mit {0} Dreiecken": "marker face from a mesh with {0} triangles",
    "Flächenstück aus {0} Dreiecken, {1} mm²": "surface patch of {0} triangles, {1} mm²",
    "Schale {0} mm unter einem Flächenstück aus {1} Dreiecken": (
        "shell {0} mm below a surface patch of {1} triangles"
    ),
    "Hohlzylinder, Mitte {0}, Radien {1} bis {2} mm, Länge {3} mm": (
        "hollow cylinder, centre {0}, radii {1} to {2} mm, length {3} mm"
    ),
    "Hohlkegel, Mitte {0}, innen {1} bis {2} mm, außen {3} bis {4} mm, Länge {5} mm": (
        "hollow cone, centre {0}, inside {1} to {2} mm, outside {3} to {4} mm, length {5} mm"
    ),
    "Quader um {0} mit Kanten {1}": "box around {0} with edges {1}",
    "Die {0} enthält Werte, die keine Zahlen sind: {1}.": (
        "The {0} contains values that are not numbers: {1}."
    ),
    "Die {0} darf nicht der Nullvektor sein.": "The {0} must not be the zero vector.",
    "Der Punkt {0} enthält Werte, die keine Zahlen sind: {1}.": (
        "The point {0} contains values that are not numbers: {1}."
    ),
    "{0} muss eine positive Zahl sein, angegeben ist {1}.": (
        "{0} must be a positive number, given is {1}."
    ),
    ", begrenzt auf {0}": ", limited to {0}",
    (
        "Die Eckpunkte eines Flächenstücks brauchen je drei Werte, und es "
        "braucht mindestens drei Eckpunkte; angegeben ist ein Feld der Form {0}."
    ): (
        "The corner points of a surface patch need three values each, and at "
        "least three corner points are needed; given is a field of shape {0}."
    ),
    (
        "Ein Flächenstück braucht mindestens ein Dreieck aus je drei "
        "Eckpunktnummern; angegeben ist ein Feld der Form {0}."
    ): (
        "A surface patch needs at least one triangle of three corner point "
        "numbers each; given is a field of shape {0}."
    ),
    (
        "Ein Dreieck des Flächenstücks verweist auf Eckpunkt {0}, es gibt aber "
        "nur {1} Eckpunkte (gezählt ab 0)."
    ): (
        "A triangle of the surface patch refers to corner point {0}, but there "
        "are only {1} corner points (counted from 0)."
    ),
    (
        "Der Außenradius ({0} mm) muss größer sein als der Innenradius ({1} mm); "
        "sonst ist die Wandung leer."
    ): (
        "The outer radius ({0} mm) must be larger than the inner radius ({1} "
        "mm); otherwise the wall is empty."
    ),
    "Die Achsen müssen die Form (3, 3) haben, angegeben ist {0}.": (
        "The axes must have the shape (3, 3), given is {0}."
    ),
    "Die halben Kantenlängen müssen drei positive Zahlen sein, angegeben ist {0}.": (
        "The half edge lengths must be three positive numbers, given is {0}."
    ),
    "Der Quader hat keine positive Ausdehnung: unten {0}, oben {1}.": (
        "The box has no positive extent: bottom {0}, top {1}."
    ),
    (
        "Der Außenradius am {0} ({1} mm) muss größer sein als der Innenradius "
        "dort ({2} mm); sonst ist die Schale leer."
    ): (
        "The outer radius at the {0} ({1} mm) must be larger than the inner "
        "radius there ({2} mm); otherwise the shell is empty."
    ),
    "Bettfläche '{0}'": "Bed face '{0}'",
    "Die Richtung enthält Werte, die keine Zahlen sind: {0}.": (
        "The direction contains values that are not numbers: {0}."
    ),
    "Die Normale der Bettfläche darf nicht der Nullvektor sein, angegeben ist {0}.": (
        "The normal of the bed face must not be the zero vector, given is {0}."
    ),
    "Die Voxelgröße muss positiv sein, angegeben ist {0}.": (
        "The voxel size must be positive, given is {0}."
    ),
    (
        "{0}: Das Bauteil ragt {1} mm unter die Bettebene (erlaubt ist eine "
        "halbe Voxelkante, also {2} mm). Die häufigste Ursache ist eine Normale, "
        "die nach außen statt ins Bauteil zeigt -- dann steht das Bauteil nach "
        "der Drehung auf dem Kopf."
    ): (
        "{0}: the part extends {1} mm below the bed plane (allowed is half a "
        "voxel size, i.e. {2} mm). The most common cause is a normal that points "
        "outwards instead of into the part -- then the part stands upside down "
        "after the rotation."
    ),
    (
        "{0}: Das Bauteil schwebt {1} mm über der Bettebene (erlaubt ist eine "
        "halbe Voxelkante, also {2} mm). Die Bettfläche muss den Entwurfsraum berühren."
    ): (
        "{0}: the part floats {1} mm above the bed plane (allowed is half a "
        "voxel size, i.e. {2} mm). The bed face must touch the design space."
    ),
    "Die Drehmatrix muss 3x3 sein, angegeben ist {0}.": (
        "The rotation matrix must be 3x3, given is {0}."
    ),
    (
        "In '{0}' ließ sich keine Längeneinheit finden. Das Konzept verlangt "
        "hier den Abbruch: Ein falsch skaliertes Bauteil fällt sonst erst am "
        "Ergebnis auf. Gib die Einheit in der Konfigurationsdatei an, wenn du sie kennst."
    ): (
        "No length unit could be found in '{0}'. The concept requires stopping "
        "here: a wrongly scaled part would otherwise only show up in the result. "
        "Give the unit in the configuration file if you know it."
    ),
    "Unbekannte Längeneinheit '{0}'. Möglich sind: {1}.": (
        "Unknown length unit '{0}'. Possible are: {1}."
    ),
    (
        "Zu '{0}' fehlt die Längeneinheit. Dateien dieses Formats enthalten "
        "keine Einheitenangabe -- die Datei besteht nur aus Zahlen. Millimeter "
        "stillschweigend anzunehmen wäre genau die Art stiller Standardwert, die "
        "das Konzept ausschließt. Gib die Einheit an (zum Beispiel 'mm' oder 'inch')."
    ): (
        "The length unit is missing for '{0}'. Files of this format contain no "
        "unit -- the file consists only of numbers. Silently assuming "
        "millimetres would be exactly the kind of silent default the concept "
        "rules out. Please give the unit (for example 'mm' or 'inch')."
    ),
    "Aus '{0}' ließ sich kein Dreiecksnetz lesen.": "No triangle mesh could be read from '{0}'.",
    "Die Vernetzung von '{0}' ergab keine Dreiecke.": "Meshing '{0}' produced no triangles.",
    "Die Geometriedatei '{0}' gibt es nicht.": "The geometry file '{0}' does not exist.",
    (
        "Das Netz aus '{0}' ist nicht wasserdicht ({1} Dreiecke). Dann ist nicht "
        "festgelegt, was innen und was außen ist, und die Voxelisierung wäre "
        "Raten. Schließe das Netz im CAD oder mit pymeshfix."
    ): (
        "The mesh from '{0}' is not watertight ({1} triangles). Then it is not "
        "defined what is inside and what is outside, and the voxelisation would "
        "be guesswork. Close the mesh in CAD or with pymeshfix."
    ),
    "Das Netz aus '{0}' hat kein positives Volumen. Vermutlich zeigen die Flächen nach innen.": (
        "The mesh from '{0}' has no positive volume. Probably the faces point inwards."
    ),
    (
        "In der Konfiguration steht die Einheit '{0}', '{1}' gibt aber '{2}' an. "
        "Eine der beiden Angaben ist falsch -- weiterrechnen wäre gefährlich, "
        "weil das Bauteil dann um einen Faktor daneben liegt."
    ): (
        "The configuration states the unit '{0}', but '{1}' states '{2}'. One of "
        "the two is wrong -- continuing would be dangerous, because the part "
        "would then be off by a factor."
    ),
    "Unbekanntes Format '{0}' bei '{1}'. Möglich sind: {2}.": (
        "Unknown format '{0}' for '{1}'. Possible are: {2}."
    ),
    "Die Normale {0} braucht drei Werte und darf nicht null sein.": (
        "The normal {0} needs three values and must not be zero."
    ),
    (
        "Die beiden Flächen sind nicht parallel (Winkel {0} Grad, erlaubt {1}). "
        "Eine Mittelebene gibt es nur zwischen parallelen Flächen."
    ): (
        "The two faces are not parallel (angle {0} degrees, allowed {1}). A "
        "middle plane exists only between parallel faces."
    ),
    "Der Drehwinkel muss eine Zahl sein, angegeben ist {0}.": (
        "The rotation angle must be a number, given is {0}."
    ),
    "Die Randlagen dürfen nicht negativ sein, angegeben ist {0}.": (
        "The edge layers must not be negative, given is {0}."
    ),
    (
        "Das Gitter hätte {0} Elemente. Das sprengt den Arbeitsspeicher -- wähle "
        "eine größere Voxelgröße. (Gemessen in Spike A: bei 153.600 Elementen "
        "sind bereits 7,5 GB belegt.)"
    ): (
        "The grid would have {0} elements. That exceeds the memory -- choose a "
        "larger voxel size. (Measured in spike A: at 153,600 elements 7.5 GB are "
        "already used.)"
    ),
    "Es braucht mindestens eine Stützstelle, angegeben sind {0}.": (
        "At least one support point is needed, given are {0}."
    ),
    "Die Maske muss ein boolesches Feld der Form ({0},) sein, angegeben ist {1} mit Form {2}.": (
        "The mask must be a boolean field of shape ({0},), given is {1} with shape {2}."
    ),
    "Die Maske 'nur' muss die Form ({0},) haben, angegeben ist {1}.": (
        "The mask 'nur' must have the shape ({0},), given is {1}."
    ),
    # Konfiguration (config, 27.11.2026)
    "{0} '{1}' gibt es nicht; es gibt nichts zu löschen.": (
        "{0} '{1}' does not exist; there is nothing to delete."
    ),
    "Die Art '{0}' gibt es nicht. Möglich sind: {1}.": (
        "The type '{0}' does not exist. Possible are: {1}."
    ),
    "Der Name ist zu lang (höchstens {0} Zeichen).": (
        "The name is too long (at most {0} characters)."
    ),
    (
        "Der Name '{0}' ist als Dateiname nicht erlaubt (keine Zeichen aus < > : "
        '" / \\ | ? *, kein Punkt am Anfang oder Ende).'
    ): (
        "The name '{0}' is not allowed as a file name (no characters from < > : "
        '" / \\ | ? *, no dot at the start or end).'
    ),
    "Der Name '{0}' ist unter Windows für das System reserviert.": (
        "The name '{0}' is reserved for the system under Windows."
    ),
    "{0} '{1}' gibt es nicht in '{2}'. ": "{0} '{1}' does not exist in '{2}'. ",
    (
        "In {0} stehen Wandzahl und Wandbreite **und** der Mindestdurchmesser; "
        "es gilt nur eines von beiden."
    ): (
        "{0} contains wall count and wall width **and** the minimum diameter; "
        "only one of the two applies."
    ),
    "Das Feld 'ziel' in {0} braucht genau eine Angabe, zum Beispiel {prozent: 50}.": (
        "The field 'ziel' in {0} needs exactly one entry, for example {prozent: 50}."
    ),
    "Der Zielwert in {0} muss eine Zahl sein, angegeben ist {1}.": (
        "The target value in {0} must be a number, given is {1}."
    ),
    "Das Feld 'original_spannung' in {0} muss true oder false sein, angegeben ist {1}.": (
        "The field 'original_spannung' in {0} must be true or false, given is {1}."
    ),
    "Die Einheit des Ziels '{0}' gibt es nicht. Möglich sind: {1}.": (
        "The unit of the target '{0}' does not exist. Possible are: {1}."
    ),
    "Der Zielwert muss positiv sein, angegeben ist {0}.": (
        "The target value must be positive, given is {0}."
    ),
    "Die Iterationsgrenze muss eine ganze Zahl ab 1 sein, angegeben ist {0}.": (
        "The iteration limit must be an integer of 1 or more, given is {0}."
    ),
    "'original_spannung' muss true oder false sein, angegeben ist {0}.": (
        "'original_spannung' must be true or false, given is {0}."
    ),
    "Das Feld '{0}' in {1} muss true oder false sein, angegeben ist {2}.": (
        "The field '{0}' in {1} must be true or false, given is {2}."
    ),
    "Das Feld 'wandzahl' in {0} muss eine ganze Zahl sein, angegeben ist {1}.": (
        "The field 'wandzahl' in {0} must be an integer, given is {1}."
    ),
    "'{0}' muss true oder false sein, angegeben ist {1}.": (
        "'{0}' must be true or false, given is {1}."
    ),
    (
        "Die Auswahl '{0}' in {1} ist mehrdeutig: Sie trägt die Felder mehrerer "
        "Schreibweisen ({2}). Gib eine davon an."
    ): (
        "The selection '{0}' in {1} is ambiguous: it carries the fields of "
        "several notations ({2}). Give one of them."
    ),
    "{0}, geschützter Bereich {1}": "{0}, protected region {1}",
    "{0}, 'lager' und 'federn'": "{0}, 'lager' and 'federn'",
    (
        "Neben '{0}' und darüber wurde kein Ordner 'materials' gefunden. Gib ihn "
        "mit dem Argument `materialordner` an."
    ): (
        "No folder 'materials' was found next to '{0}' or above it. Give it with "
        "the argument `materialordner`."
    ),
    "Unbekannte Auswahlart '{0}'. Möglich sind: {1}.": (
        "Unknown selection type '{0}'. Possible are: {1}."
    ),
    "Die Auswahl '{0}' in {1} ist unvollständig. Möglich ist {2}, angegeben sind: {3}.": (
        "The selection '{0}' in {1} is incomplete. Possible is {2}, given are: {3}."
    ),
    "Das Feld '{0}' in {1} muss aus drei Vektoren bestehen, angegeben ist {2}.": (
        "The field '{0}' in {1} must consist of three vectors, given is {2}."
    ),
    "Die 'begrenzung' in {0} muss eine Zuordnung von Feldern sein ({1}), angegeben ist {2}.": (
        "The 'begrenzung' in {0} must be a mapping of fields ({1}), given is {2}."
    ),
    "Die 'begrenzung' in {0} ist unvollständig: Es fehlt {1}. Gebraucht werden {2}.": (
        "The 'begrenzung' in {0} is incomplete: {1} is missing. Needed are {2}."
    ),
    "Die 'kanten_mm' der 'begrenzung' in {0} müssen positiv sein, angegeben ist {1}.": (
        "The 'kanten_mm' of the 'begrenzung' in {0} must be positive, given is {1}."
    ),
    (
        "Der Abschnitt 'auswahl' in {0} muss genau eine Auswahlart enthalten "
        "({1}), angegeben ist {2}."
    ): (
        "The section 'auswahl' in {0} must contain exactly one selection type ({1}), given is {2}."
    ),
    "Unbekannte Auswahlart '{0}' in {1}. Möglich sind: {2}.": (
        "Unknown selection type '{0}' in {1}. Possible are: {2}."
    ),
    "Die Auswahl '{0}' in {1} muss eine Zuordnung von Feldern sein.": (
        "The selection '{0}' in {1} must be a mapping of fields."
    ),
    "Die Bettfläche '{0}' gibt es nicht.": "The bed face '{0}' does not exist.",
    (
        "In {0} ist nur eines der Felder 'wandzahl' und 'wandbreite_mm' "
        "angegeben. Beide gehören zusammen."
    ): (
        "In {0} only one of the fields 'wandzahl' and 'wandbreite_mm' is given. "
        "Both belong together."
    ),
    (
        "In {0} stehen 'min_durchmesser_xy_mm' und 'wandzahl' mit "
        "'wandbreite_mm' zugleich. Es gilt entweder 'min_durchmesser_xy_mm' oder "
        "das Paar 'wandzahl' und 'wandbreite_mm'."
    ): (
        "{0} contains 'min_durchmesser_xy_mm' and 'wandzahl' with "
        "'wandbreite_mm' at the same time. Either 'min_durchmesser_xy_mm' "
        "applies or the pair 'wandzahl' and 'wandbreite_mm'."
    ),
    (
        "In {0} fehlt die Mindestdicke. Angeben: entweder "
        "'min_durchmesser_xy_mm' oder 'wandzahl' mit 'wandbreite_mm'."
    ): (
        "The minimum thickness is missing in {0}. Give either "
        "'min_durchmesser_xy_mm' or 'wandzahl' with 'wandbreite_mm'."
    ),
    "Das Feld 'modus' fehlt in {0}. Ab 'version: 2' ist es Pflicht: {1}.": (
        "The field 'modus' is missing in {0}. From 'version: 2' on it is mandatory: {1}."
    ),
    "Das Feld 'modus' in {0} ist {1}. Möglich sind: {2}.": (
        "The field 'modus' in {0} is {1}. Possible are: {2}."
    ),
    (
        "'bruecken_laenge_mm' in {0} darf nicht negativ sein (0 heißt: keine "
        "Brücken), angegeben ist {1}."
    ): ("'bruecken_laenge_mm' in {0} must not be negative (0 means: no bridges), given is {1}."),
    "In {0} ist keine Druckrichtung angegeben. Mindestens eine Bettfläche ist nötig.": (
        "No print direction is given in {0}. At least one bed face is needed."
    ),
    (
        "Das Feld 'richtung_wahl' fehlt in {0}, 'druck'. Möglich sind '{1}' oder "
        "einer der Namen: {2}."
    ): (
        "The field 'richtung_wahl' is missing in {0}, 'druck'. Possible are "
        "'{1}' or one of the names: {2}."
    ),
    "'richtung_wahl' in {0} muss ein Text sein.": "'richtung_wahl' in {0} must be a text.",
    "'richtung_wahl' ist '{0}', das ist weder '{1}' noch einer der angegebenen Namen ({2}).": (
        "'richtung_wahl' is '{0}', which is neither '{1}' nor one of the given names ({2})."
    ),
    (
        "Die Kurzsimulation braucht mindestens zwei Kandidaten; angegeben ist "
        "nur '{0}'. Entweder einen zweiten hinzufügen oder 'richtung_wahl' auf "
        "'{1}' setzen."
    ): (
        "The short simulation needs at least two candidates; only '{0}' is "
        "given. Either add a second one or set 'richtung_wahl' to '{1}'."
    ),
    "Das Feld 'lastfall' in {0} muss eine ganze Zahl ab 1 sein, angegeben ist {1}.": (
        "The field 'lastfall' in {0} must be an integer of 1 or more, given is {1}."
    ),
    (
        "Die 'richtung' in {0} darf nicht null sein; sie sagt, wohin die "
        "Schwerkraft zeigt, zum Beispiel [0, 0, -1]."
    ): (
        "The 'richtung' in {0} must not be zero; it says where gravity points, "
        "for example [0, 0, -1]."
    ),
    (
        "Die Schwerkraft in {0} gehört zu Lastfall {1}, in dem keine Kraft "
        "angegeben ist. Lastfälle entstehen aus den Kräften; trage dort eine "
        "Kraft für diesen Lastfall ein."
    ): (
        "Gravity in {0} belongs to load case {1}, in which no force is given. "
        "Load cases arise from the forces; enter a force for this load case there."
    ),
    (
        "Die 'achse_richtung' in {0} darf nicht null sein; sie sagt, in welche "
        "Richtung die Drehachse läuft, zum Beispiel [0, 0, 1]."
    ): (
        "The 'achse_richtung' in {0} must not be zero; it says which way the "
        "rotation axis runs, for example [0, 0, 1]."
    ),
    "Die 'drehzahl_U_min' in {0} muss positiv sein (Umdrehungen je Minute), angegeben ist {1}.": (
        "The 'drehzahl_U_min' in {0} must be positive (revolutions per minute), given is {1}."
    ),
    (
        "Die Fliehkraft in {0} gehört zu Lastfall {1}, in dem keine Kraft "
        "angegeben ist. Lastfälle entstehen aus den Kräften; trage dort eine "
        "Kraft für diesen Lastfall ein."
    ): (
        "The centrifugal force in {0} belongs to load case {1}, in which no "
        "force is given. Load cases arise from the forces; enter a force for "
        "this load case there."
    ),
    (
        "Das Feld 'richtungen' in {0} ('{1}') muss eine Liste sein, zum Beispiel "
        "[x, z]; angegeben ist {2}."
    ): ("The field 'richtungen' in {0} ('{1}') must be a list, for example [x, z]; given is {2}."),
    (
        "Das Lager '{0}' in {1} sperrt keine Richtung. Es braucht mindestens "
        "eine ('x', 'y' oder 'z'); ohne die Angabe 'richtungen' gelten alle drei."
    ): (
        "The support '{0}' in {1} fixes no direction. It needs at least one "
        "('x', 'y' or 'z'); without the entry 'richtungen' all three apply."
    ),
    "Die Liste 'auswahl' in {0} ('{1}') ist leer. Sie braucht mindestens eine Auswahl.": (
        "The list 'auswahl' in {0} ('{1}') is empty. It needs at least one selection."
    ),
    "In {0} ist keine Kraft angegeben. Mindestens eine ist nötig.": (
        "No force is given in {0}. At least one is needed."
    ),
    "Die Lastfälle müssen fortlaufend ab 1 nummeriert sein, vorhanden sind {0}.": (
        "The load cases must be numbered consecutively from 1, present are {0}."
    ),
    (
        "Die Mindestdicke ist aus. Es gibt keine Forderung an die Wandstärke: "
        "Der Dichtefilter rechnet mit der Rechenuntergrenze {0} mm ({1} "
        "Voxelkanten), und dünne Stellen am Ergebnis werden nicht geprüft."
    ): (
        "The minimum thickness is off. There is no requirement on the wall "
        "thickness: the density filter uses the computational lower limit {0} mm "
        "({1} voxel sizes), and thin spots in the result are not checked."
    ),
    (
        "Der Überhangwinkel {0} Grad liegt unter 45 Grad. Auf einem Würfelgitter "
        "wirkt er wie 0 Grad -- es sind dann überhaupt keine Überhänge erlaubt, "
        "nur senkrechte Wände."
    ): (
        "The overhang angle {0} degrees is below 45 degrees. On a cubic grid it "
        "acts like 0 degrees -- then no overhangs at all are allowed, only vertical walls."
    ),
    (
        "Die Brückenlänge {0} mm ist kleiner als zwei Voxelkanten ({1} mm). "
        "Brücken sind damit nicht darstellbar und der Brückenterm bleibt wirkungslos."
    ): (
        "The bridge length {0} mm is smaller than two voxel sizes ({1} mm). "
        "Bridges therefore cannot be represented and the bridge term has no effect."
    ),
    (
        "Es ist nur eine Bettfläche angegeben ('{0}'). Die Kurzsimulation zur "
        "Druckausrichtung entfällt damit."
    ): (
        "Only one bed face is given ('{0}'). The short simulation for the print "
        "orientation is therefore dropped."
    ),
    "Das Feld 'bauraum.datei' in {0} muss ein Dateiname sein.": (
        "The field 'bauraum.datei' in {0} must be a file name."
    ),
    (
        "In {0} ist kein Lager angegeben. Ohne Lager ist das Gleichungssystem "
        "nicht lösbar (ein Federlager unter 'federn' genügt auch)."
    ): (
        "No support is given in {0}. Without a support the system of equations "
        "cannot be solved (a spring support under 'federn' is also enough)."
    ),
    "Das Feld 'material' in {0} muss der Name eines Profils sein.": (
        "The field 'material' in {0} must be the name of a profile."
    ),
    (
        "Das Material '{0}' in {1} ist kein isotropes Profil, der Modus ist aber "
        "'isotrop'. Ein isotropes Profil trägt 'typ: isotrop' mit E_MPa, nu und "
        "streckgrenze_MPa."
    ): (
        "The material '{0}' in {1} is not an isotropic profile, but the mode is "
        "'isotrop'. An isotropic profile carries 'typ: isotrop' with E_MPa, nu "
        "and streckgrenze_MPa."
    ),
    (
        "Das Material '{0}' in {1} ist ein isotropes Profil, der Modus ist aber "
        "'fdm'. Für isotrope Werkstoffe 'modus: isotrop' setzen (version 2)."
    ): (
        "The material '{0}' in {1} is an isotropic profile, but the mode is "
        "'fdm'. For isotropic materials set 'modus: isotrop' (version 2)."
    ),
    "Der Abschnitt 'experte' in {0} muss eine Zuordnung sein.": (
        "The section 'experte' in {0} must be a mapping."
    ),
    (
        "Im Abschnitt 'experte' in {0} steht {1}: Das liest kein Teil des "
        "Programms, die Angabe hat keine Wirkung. Gelesen werden nur: {2}."
    ): (
        "The section 'experte' in {0} contains {1}: no part of the program reads "
        "it, the entry has no effect. Only these are read: {2}."
    ),
    "Die Datei '{0}' gibt es nicht; daraus lässt sich keine Kennung bilden.": (
        "The file '{0}' does not exist; no identifier can be formed from it."
    ),
    "Die Markerdatei '{0}' ist relativ, aber der Ordner der Konfiguration ist unbekannt.": (
        "The marker file '{0}' is relative, but the folder of the configuration is unknown."
    ),
    (
        "Das Feld '{0}' in {1} muss eine Liste von Zahlenzeilen sein, etwa [[0, "
        "0, 0], [1, 0, 0], [0, 1, 0]]."
    ): (
        "The field '{0}' in {1} must be a list of number rows, for example [[0, "
        "0, 0], [1, 0, 0], [0, 1, 0]]."
    ),
    "Die Normale der Bettfläche '{0}' darf nicht der Nullvektor sein.": (
        "The normal of the bed face '{0}' must not be the zero vector."
    ),
    "Die Normale der Symmetrieebene '{0}' hat die Länge null; sie braucht eine Richtung.": (
        "The normal of the symmetry plane '{0}' has length zero; it needs a direction."
    ),
    (
        "Das Feld 'modus' in {0} gibt es erst ab 'version: 2'. Entweder "
        "'version' auf 2 setzen oder 'modus' entfernen (Version 1 ist immer FDM)."
    ): (
        "The field 'modus' in {0} only exists from 'version: 2' on. Either set "
        "'version' to 2 or remove 'modus' (version 1 is always FDM)."
    ),
    "{0} muss eine Zuordnung sein.": "{0} must be a mapping.",
    "Die 'beschleunigung_m_s2' in {0} muss positiv sein, angegeben ist {1}.": (
        "The 'beschleunigung_m_s2' in {0} must be positive, given is {1}."
    ),
    "Die Richtung '{0}' in {1} ('{2}') gibt es nicht. Möglich sind {3}.": (
        "The direction '{0}' in {1} ('{2}') does not exist. Possible are {3}."
    ),
    (
        "Die Federsteifigkeit in {0} ('{1}') darf nicht negativ sein, angegeben "
        "ist {2}. Null heißt: in dieser Richtung keine Feder."
    ): (
        "The spring stiffness in {0} ('{1}') must not be negative, given is {2}. "
        "Zero means: no spring in this direction."
    ),
    (
        "Die Feder '{0}' in {1} hat in keiner Richtung eine Steifigkeit. Sie "
        "braucht mindestens eine Richtung über null (N/mm)."
    ): (
        "The spring '{0}' in {1} has no stiffness in any direction. It needs at "
        "least one direction above zero (N/mm)."
    ),
    "{0} ('{1}') hat weder Kraft noch Moment. Eine Last ohne Betrag ergibt keine Rechnung.": (
        "{0} ('{1}') has neither force nor moment. A load without magnitude gives no calculation."
    ),
    "Das Feld 'verteilung' in {0} muss '{1}' oder '{2}' sein, angegeben ist {3}.": (
        "The field 'verteilung' in {0} must be '{1}' or '{2}', given is {3}."
    ),
    (
        "{0} ('{1}') nennt {2} Auswahlen und zugleich {3}. Beides gilt nur für "
        "eine einzelne Bohrung (Achse und Wandung); für mehrere Flächen verteilt "
        "sich die Last gleichmäßig nach Fläche."
    ): (
        "{0} ('{1}') names {2} selections and at the same time {3}. Both apply "
        "only to a single hole (axis and wall); for several faces the load is "
        "distributed evenly by area."
    ),
    (
        "{0} ('{1}') verlangt eine Bolzenpressung, die Auswahl ist aber '{2}'. "
        "Eine Bolzenpressung setzt eine Bohrungswandung voraus, also eine Zylinderauswahl."
    ): (
        "{0} ('{1}') requires a bolt bearing pressure, but the selection is "
        "'{2}'. A bolt bearing pressure requires a hole wall, i.e. a cylinder selection."
    ),
    (
        "{0} ('{1}') nennt 'torsion_Nmm', die Auswahl ist aber '{2}'. Die "
        "Torsion dreht um die Achse einer Bohrung oder Welle; sie braucht eine "
        "Zylinderauswahl. Für andere Flächen das Moment als Vektor in 'moment_Nmm' angeben."
    ): (
        "{0} ('{1}') names 'torsion_Nmm', but the selection is '{2}'. The "
        "torsion rotates about the axis of a hole or shaft; it needs a cylinder "
        "selection. For other faces give the moment as a vector in 'moment_Nmm'."
    ),
    (
        "{0} ('{1}') verbindet Druck mit einer Bolzenpressung. Die "
        "Bolzenpressung verteilt eine Kraft auf eine Bohrungswand; für einen "
        "Flächendruck gilt die gleichmäßige Verteilung."
    ): (
        "{0} ('{1}') combines pressure with a bolt bearing pressure. The bolt "
        "bearing pressure distributes a force onto a hole wall; for a surface "
        "pressure the uniform distribution applies."
    ),
    (
        "Die Brückenlänge {0} mm hat keine Wirkung, solange Support aus ist (der "
        "Brückenterm gehört zum Überhangfilter)."
    ): (
        "The bridge length {0} mm has no effect as long as support is off (the "
        "bridge term belongs to the overhang filter)."
    ),
    "Das Feld 'bauraum.einheit' in {0} muss ein Text sein.": (
        "The field 'bauraum.einheit' in {0} must be a text."
    ),
    (
        "In {0} steht der Abschnitt 'druck', aber 'modus' ist 'isotrop'. Im "
        "isotropen Modus gibt es kein Druckverfahren und keine Mindestdicke: Den "
        "Abschnitt 'druck' entfernen."
    ): (
        "{0} contains the section 'druck', but 'modus' is 'isotrop'. In "
        "isotropic mode there is no printing process and no minimum thickness: "
        "remove the section 'druck'."
    ),
    "Den Materialordner '{0}' gibt es nicht.": "The material folder '{0}' does not exist.",
    "Die Markerdatei '{0}' gibt es nicht.": "The marker file '{0}' does not exist.",
    (
        "Bei der Gewichtsreduktion muss genau eine Angabe stehen (prozent, gramm "
        "oder kilogramm), angegeben sind {0}"
    ): (
        "The weight reduction must have exactly one entry (prozent, gramm or "
        "kilogramm), given are {0}"
    ),
    (
        "{0} ('{1}') nennt 'kraft_N' und 'druck_MPa' zugleich. Es gilt entweder "
        "eine Kraft oder ein Druck; beides wäre doppelt gemeint."
    ): (
        "{0} ('{1}') names 'kraft_N' and 'druck_MPa' at the same time. Either a "
        "force or a pressure applies; both would be meant twice."
    ),
    (
        "{0} ('{1}') nennt 'angriffspunkt_mm', hat aber keine 'kraft_N'. Der "
        "Angriffspunkt gehört zu einer Kraft; bei einem Druck oder einem reinen "
        "Moment gibt es keinen."
    ): (
        "{0} ('{1}') names 'angriffspunkt_mm', but has no 'kraft_N'. The point "
        "of application belongs to a force; a pressure or a pure moment has none."
    ),
    (
        "Für die Markerdateien in {0} ist die Einheit des Bauraums nicht "
        "bestimmbar: {1} Bitte `bauraum.einheit` angeben (zum Beispiel 'mm' oder 'inch')."
    ): (
        "For the marker files in {0} the unit of the design space cannot be "
        "determined: {1} Please give `bauraum.einheit` (for example 'mm' or 'inch')."
    ),
    "geschützter Bereich '{0}'": "protected region '{0}'",
    "Das Feld 'datei' in {0} muss ein Dateiname sein.": (
        "The field 'datei' in {0} must be a file name."
    ),
    "Das Feld 'name' in {0} muss ein nicht leerer Text sein.": (
        "The field 'name' in {0} must be a non-empty text."
    ),
    (
        "Die Querkontraktion 'nu' in {0} muss zwischen -1 und 0,5 liegen "
        "(isotrop, positiv definit), angegeben ist {1}."
    ): (
        "Poisson's ratio 'nu' in {0} must lie between -1 and 0.5 (isotropic, "
        "positive definite), given is {1}."
    ),
    "Das Feld 'probenprofil' in {0} muss ein Text sein.": (
        "The field 'probenprofil' in {0} must be a text."
    ),
    "Das Feld 'datenqualitaet' in {0} muss 1, 2 oder 3 sein, angegeben ist {1}.": (
        "The field 'datenqualitaet' in {0} must be 1, 2 or 3, given is {1}."
    ),
    "Das Feld 'typ' in {0} ist {1}. Möglich sind: {2}.": (
        "The field 'typ' in {0} is {1}. Possible are: {2}."
    ),
    (
        "Der Sicherheitsfaktor muss mindestens 1 sein, angegeben ist {0}. Ein "
        "Wert darunter hieße, mehr Spannung zuzulassen als der Werkstoff trägt."
    ): (
        "The safety factor must be at least 1, given is {0}. A value below would "
        "mean allowing more stress than the material can carry."
    ),
    "Das Materialprofil '{0}' gibt es in '{1}' nicht. ": (
        "The material profile '{0}' does not exist in '{1}'. "
    ),
    "Das Feld '{0}' in {1} muss ein Text sein.": "The field '{0}' in {1} must be a text.",
    "Das Materialprofil '{0}' gibt es in keinem der durchsuchten Ordner: ": (
        "The material profile '{0}' exists in none of the searched folders: "
    ),
    "Den Druckerordner '{0}' gibt es nicht.": "The printer folder '{0}' does not exist.",
    "Das Druckerprofil '{0}' gibt es in '{1}' nicht. ": (
        "The printer profile '{0}' does not exist in '{1}'. "
    ),
    "Den Profilordner '{0}' gibt es nicht.": "The profile folder '{0}' does not exist.",
    "Das Bauteil '{0}' gibt es nicht; es lässt sich nicht einbetten.": (
        "The part '{0}' does not exist; it cannot be embedded."
    ),
    "Die Projektdatei '{0}' enthält einen unzulässigen Pfad ('{1}'). Sie wird nicht geöffnet.": (
        "The project file '{0}' contains an invalid path ('{1}'). It is not opened."
    ),
    "Die Projektdatei '{0}' gibt es nicht.": "The project file '{0}' does not exist.",
    "Der Ordner '{0}' ist nicht leer; es wird nichts hineinentpackt.": (
        "The folder '{0}' is not empty; nothing is unpacked into it."
    ),
    "Den Lauf '{0}' gibt es in '{1}' nicht.": "The run '{0}' does not exist in '{1}'.",
    "Den Laufordner '{0}' gibt es nicht.": "The run folder '{0}' does not exist.",
    "'{0}' in '{1}' ist nicht lesbar: {2}": "'{0}' in '{1}' cannot be read: {2}",
    "'{0}' ist keine gültige Projektdatei: {1}": "'{0}' is not a valid project file: {1}",
    "'{0}' ist entpackt zu groß (mehr als {1} GB).": (
        "'{0}' is too large when unpacked (more than {1} GB)."
    ),
    "In '{0}' fehlt 'meta.yaml'; es ist keine Projektdatei.": (
        "'meta.yaml' is missing in '{0}'; it is not a project file."
    ),
    "In '{0}' steht keine Format-Version.": "There is no format version in '{0}'.",
    (
        "'{0}' hat die Format-Version {1} und stammt von einer neueren "
        "Programmversion; dieses Programm kennt nur bis Version {2}."
    ): (
        "'{0}' has the format version {1} and comes from a newer program "
        "version; this program knows only up to version {2}."
    ),
    "In 'projekt.yaml' von '{0}' fehlt das Feld 'material'.": (
        "The field 'material' is missing in 'projekt.yaml' of '{0}'."
    ),
    "Der Arbeitsordner '{0}' stammt nicht von diesem Programm und bleibt unberührt.": (
        "The working folder '{0}' does not come from this program and stays untouched."
    ),
    (
        "Hinweis: {0} weicht von der Bibliothek ab ({1}; Projekt gegen "
        "Bibliothek). Es gelten die Werte des Projekts."
    ): (
        "Note: {0} differs from the library ({1}; project against library). The "
        "values of the project apply."
    ),
    "'einstellungen/{0}.yaml' in '{1}' hat keine Werte.": (
        "'einstellungen/{0}.yaml' in '{1}' has no values."
    ),
    "Der Pfad '{0}' bricht aus dem Arbeitsordner aus.": (
        "The path '{0}' breaks out of the working folder."
    ),
    "Hinweis: {0} gibt es in der Bibliothek nicht. Es gelten die Werte des Projekts.": (
        "Note: {0} does not exist in the library. The values of the project apply."
    ),
    "Die Markerdatei '{0}' gibt es nicht; sie lässt sich nicht einbetten.": (
        "The marker file '{0}' does not exist; it cannot be embedded."
    ),
    "'{0}' ist entpackt zu groß.": "'{0}' is too large when unpacked.",
    "Die Läufe in '{0}' sind entpackt zu groß.": "The runs in '{0}' are too large when unpacked.",
    "Die Datei '{0}' gibt es nicht.": "The file '{0}' does not exist.",
    "Die Datei '{0}' muss oben eine Zuordnung von Feldern enthalten, gelesen wurde {1}.": (
        "The file '{0}' must contain a mapping of fields at the top, read was {1}."
    ),
    "Das Feld 'experte.glaettungsschritte' muss eine ganze Zahl ab 0 sein, angegeben ist {0}.": (
        "The field 'experte.glaettungsschritte' must be an integer of 0 or more, given is {0}."
    ),
    "Das Feld 'experte.glaettungsschritte' darf höchstens {0} sein, angegeben ist {1}.": (
        "The field 'experte.glaettungsschritte' may be at most {0}, given is {1}."
    ),
    "Ungültiger 'stuetzmodus' in {0}: {1}. Erlaubt: {2}.": (
        "Invalid 'stuetzmodus' in {0}: {1}. Allowed: {2}."
    ),
    "Das Feld 'bruecke_aktiv' in {0} muss true oder false sein.": (
        "The field 'bruecke_aktiv' in {0} must be true or false."
    ),
    "'support_aktiv' widerspricht dem 'stuetzmodus' in {0}.": (
        "'support_aktiv' contradicts the 'stuetzmodus' in {0}."
    ),
    "Das Feld '{0}' in {1} muss eine Zahl sein, angegeben ist {2} ({3}).": (
        "The field '{0}' in {1} must be a number, given is {2} ({3})."
    ),
    "Das Feld '{0}' in {1} ist keine endliche Zahl.": (
        "The field '{0}' in {1} is not a finite number."
    ),
    "Das Feld '{0}' in {1} muss positiv sein, angegeben ist {2}.": (
        "The field '{0}' in {1} must be positive, given is {2}."
    ),
    "Das Feld '{0}' in {1} muss eine Liste aus drei Zahlen sein, angegeben ist {2}.": (
        "The field '{0}' in {1} must be a list of three numbers, given is {2}."
    ),
    "Das Feld '{0}' in {1} enthält Werte, die keine Zahlen sind.": (
        "The field '{0}' in {1} contains values that are not numbers."
    ),
    "Der Abschnitt '{0}' in {1} muss eine Zuordnung sein, angegeben ist {2}.": (
        "The section '{0}' in {1} must be a mapping, given is {2}."
    ),
    "'{0}' in {1} muss eine Liste sein, angegeben ist {2}.": (
        "'{0}' in {1} must be a list, given is {2}."
    ),
    (
        "Doppelte Namen in {0}: {1}. Namen müssen eindeutig sein, sonst sind "
        "Meldungen und Berichtszeilen nicht zuzuordnen."
    ): (
        "Duplicate names in {0}: {1}. Names must be unique, otherwise messages "
        "and report lines cannot be assigned."
    ),
    "Die Datei '{0}' ist kein gültiges YAML: {1}": "The file '{0}' is not valid YAML: {1}",
    (
        "Das Feld '{0}' fehlt in {1}. Die beiden Haken 'bruecke_aktiv' und "
        "'support_aktiv' stehen immer zusammen (true oder false)."
    ): (
        "The field '{0}' is missing in {1}. The two flags 'bruecke_aktiv' and "
        "'support_aktiv' always come together (true or false)."
    ),
    "Das Feld '{0}' in {1} enthält etwas, das keine Zahl ist.": (
        "The field '{0}' in {1} contains something that is not a number."
    ),
    (
        "Beim Schreiben blieben Felder übrig, für die es keine Reihenfolge gibt: "
        "{0}. Sie würden sonst still fehlen."
    ): (
        "When writing, fields were left over for which there is no order: {0}. "
        "Otherwise they would silently be missing."
    ),
    # core (27.11.2026)
    (
        "Die Druckbarkeit verlangt {0} mm, das Gitter löst erst {1} mm auf; es "
        "gilt {2} mm. Mit Voxelkante {3} mm gälte {4} mm."
    ): (
        "Printability requires {0} mm, the grid only resolves {1} mm; {2} mm "
        "applies. With voxel size {3} mm, {4} mm would apply."
    ),
    (
        "Der Mindestdurchmesser {0} mm umfasst nur {1} Voxel. Bei weniger als "
        "{2} Voxeln können einzelne Streben knapp unter dem Mindestdurchmesser "
        "ausfallen. Mit Voxelkante {3} mm oder feiner ist das selten. Der "
        "eingestellte Wert bleibt unverändert."
    ): (
        "The minimum diameter {0} mm covers only {1} voxels. With fewer than {2} "
        "voxels, individual struts may come out just below the minimum diameter. "
        "With voxel size {3} mm or finer this is rare. The set value stays unchanged."
    ),
    "{0} Wände je Seite x {1} mm Wandbreite": "{0} walls per side x {1} mm wall width",
    "Die Wandzahl muss eine ganze Zahl sein, angegeben ist {0}.": (
        "The wall count must be an integer, given is {0}."
    ),
    "Die Wandbreite muss positiv sein, angegeben ist {0}.": (
        "The wall width must be positive, given is {0}."
    ),
    "Der Mindestdurchmesser muss positiv sein, angegeben ist {0}.": (
        "The minimum diameter must be positive, given is {0}."
    ),
    "Die Voxelgröße h muss eine positive Zahl sein, angegeben ist {0}.": (
        "The voxel size h must be a positive number, given is {0}."
    ),
    "Der Ursprung muss aus drei endlichen Zahlen bestehen, angegeben ist {0}.": (
        "The origin must consist of three finite numbers, given is {0}."
    ),
    "Die Maske muss die Form ({0},) haben, angegeben ist {1}.": (
        "The mask must have the shape ({0},), given is {1}."
    ),
    "Die Zonenmasken haben verschiedene Längen: {0}.": (
        "The zone masks have different lengths: {0}."
    ),
    "{0} Elemente gehören zu mehr als einer Zone. Aktiv, fest und leer müssen sich ausschließen.": (
        "{0} elements belong to more than one zone. Active, fixed and empty must "
        "exclude each other."
    ),
    "{0} Elemente gehören zu keiner Zone. Jedes Element muss aktiv, fest oder leer sein.": (
        "{0} elements belong to no zone. Every element must be active, fixed or empty."
    ),
    "Es wurden {0} Entwurfsvariablen übergeben, erwartet werden {1} (eine je aktivem Element).": (
        "{0} design variables were passed, {1} are expected (one per active element)."
    ),
    "Die Lastfallnummer muss eine ganze Zahl ab 1 sein, angegeben ist {0}.": (
        "The load case number must be an integer of 1 or more, given is {0}."
    ),
    (
        "Der Kraftvektor muss eindimensional sein (ein Wert je Freiheitsgrad), "
        "angegeben ist die Form {0}."
    ): (
        "The force vector must be one-dimensional (one value per degree of "
        "freedom), given is the shape {0}."
    ),
    "Der Kraftvektor von Lastfall {0} enthält keine Zahlen.": (
        "The force vector of load case {0} contains no numbers."
    ),
    (
        "Lastfall {0} hat einen Kraftvektor aus lauter Nullen. Ein Lastfall ohne "
        "Last ergibt keine Rechnung."
    ): (
        "Load case {0} has a force vector of all zeros. A load case without a "
        "load gives no calculation."
    ),
    "Das Gewicht von Lastfall {0} muss positiv sein, angegeben ist {1}.": (
        "The weight of load case {0} must be positive, given is {1}."
    ),
    "Die Dichte braucht {0} Werte (ein Wert je Element), angegeben sind {1}.": (
        "The density needs {0} values (one value per element), given are {1}."
    ),
    "Die Wandzahl muss mindestens {0} sein, angegeben ist {1}": (
        "The wall count must be at least {0}, given is {1}"
    ),
    "Unbekannter Stützmodus {0}.": "Unknown support mode {0}.",
    (
        "Wandzahl und Wandbreite gehören zusammen: Es ist nur eines der beiden "
        "angegeben (wandzahl={0}, wandbreite_mm={1})."
    ): (
        "Wall count and wall width belong together: only one of the two is given "
        "(wandzahl={0}, wandbreite_mm={1})."
    ),
    "Der Haken mindestdicke_aktiv muss true oder false sein, angegeben ist {0}.": (
        "The flag mindestdicke_aktiv must be true or false, given is {0}."
    ),
    "Die Druckereingabe schichthoehe_mm muss eine positive Zahl sein, angegeben ist {0}.": (
        "The printer input schichthoehe_mm must be a positive number, given is {0}."
    ),
    "Die Druckereingabe min_durchmesser_xy_mm muss eine positive Zahl sein, angegeben ist {0}.": (
        "The printer input min_durchmesser_xy_mm must be a positive number, given is {0}."
    ),
    (
        "Die Druckereingabe min_durchmesser_xy_mm muss eine positive Zahl sein "
        "oder 0 (nicht angegeben, Haken Mindestdicke aus), angegeben ist {0}."
    ): (
        "The printer input min_durchmesser_xy_mm must be a positive number or 0 "
        "(not given, minimum thickness flag off), given is {0}."
    ),
    "Die Brückenlänge darf nicht negativ sein (0 heißt: keine Brücken), angegeben ist {0}.": (
        "The bridge length must not be negative (0 means: no bridges), given is {0}."
    ),
    (
        "Der Überhangwinkel muss zwischen 0 und 90 Grad liegen (gemessen von der "
        "Senkrechten), angegeben ist {0}."
    ): (
        "The overhang angle must lie between 0 and 90 degrees (measured from the "
        "vertical), given is {0}."
    ),
    "Die Gewichtsreduktion ist keine Zahl, angegeben ist {0}.": (
        "The weight reduction is not a number, given is {0}."
    ),
    " (umgerechnet aus der Angabe in {0})": " (converted from the value in {0})",
    (
        "Die Gewichtsreduktion muss zwischen {0} und {1} Prozent liegen, "
        "angegeben sind {2} Prozent{3}."
    ): ("The weight reduction must lie between {0} and {1} percent, given are {2} percent{3}."),
    "Die Masse des Entwurfsraums muss positiv sein, angegeben ist {0} t.": (
        "The mass of the design space must be positive, given is {0} t."
    ),
    "Die zu entfernende Masse muss positiv sein, angegeben ist {0} t.": (
        "The mass to be removed must be positive, given is {0} t."
    ),
    "Die Zonen beschreiben {0} Elemente, das Gitter hat aber {1}.": (
        "The zones describe {0} elements, but the grid has {1}."
    ),
    "Gesperrte Freiheitsgrade liegen außerhalb von 0 bis {0}: kleinster {1}, größter {2}.": (
        "Fixed degrees of freedom lie outside 0 to {0}: smallest {1}, largest {2}."
    ),
    "Die Federsteifigkeit hat {0} Werte für {1} Freiheitsgrade.": (
        "The spring stiffness has {0} values for {1} degrees of freedom."
    ),
    "Die Lastfälle müssen fortlaufend ab 1 nummeriert sein, angegeben sind {0}.": (
        "The load cases must be numbered consecutively from 1, given are {0}."
    ),
    (
        "Der Überhangwinkel {0} Grad liegt unter 45 Grad. Auf einem Würfelgitter "
        "wirkt er wie 0 Grad, es sind dann also überhaupt keine Überhänge "
        "erlaubt, nur senkrechte Wände."
    ): (
        "The overhang angle {0} degrees is below 45 degrees. On a cubic grid it "
        "acts like 0 degrees, so no overhangs at all are allowed, only vertical walls."
    ),
    (
        "Die Voxelgröße {0} mm ist kleiner als die Schichthöhe {1} mm. Eine "
        "Voxelschicht ist damit dünner als eine Druckschicht: Die Optimierung "
        "formt Gestalt in Druckrichtung, die der Drucker nicht erzeugen kann. "
        "Umgekehrt ist unbedenklich -- eine größere Voxelkante wird mit mehreren "
        "Druckschichten gefüllt."
    ): (
        "The voxel size {0} mm is smaller than the layer height {1} mm. A voxel "
        "layer is then thinner than a print layer: the optimisation forms shapes "
        "in the print direction that the printer cannot produce. The other way "
        "round is harmless -- a larger voxel size is filled with several print layers."
    ),
    "Die Elementzahl {0} muss eine ganze Zahl von mindestens 1 sein, angegeben ist {1}.": (
        "The element count {0} must be an integer of at least 1, given is {1}."
    ),
    "Die Zonenmaske '{0}' muss ein boolesches Feld sein, angegeben ist {1}.": (
        "The zone mask '{0}' must be a boolean field, given is {1}."
    ),
    (
        "Die Zonenmaske '{0}' muss eindimensional sein (ein Wert je Element), "
        "angegeben ist die Form {1}."
    ): (
        "The zone mask '{0}' must be one-dimensional (one value per element), "
        "given is the shape {1}."
    ),
    "Die Einleitung von Lastfall {0} hat die Form {1}, der Kraftvektor {2}.": (
        "The introduction of load case {0} has the shape {1}, the force vector {2}."
    ),
    (
        "Lastfall {0} hat eine Volumenlast, aber keine Einleitung "
        "(`einleitung_N`); die Last bei anderer Dichte ließe sich nicht bilden."
    ): (
        "Load case {0} has a body load, but no introduction (`einleitung_N`); "
        "the load at a different density could not be formed."
    ),
    "Die Volumenlast von Lastfall {0} hat {1} Zeilen, der Kraftvektor {2} Einträge.": (
        "The body load of load case {0} has {1} rows, the force vector {2} entries."
    ),
    (
        "Die Angaben sind widersprüchlich: Wandzahl {0} und Wandbreite {1} mm "
        "ergeben {2} mm, der Mindestdurchmesser ist aber {3} mm."
    ): (
        "The inputs contradict each other: wall count {0} and wall width {1} mm "
        "give {2} mm, but the minimum diameter is {3} mm."
    ),
    "Federn liegen außerhalb der Freiheitsgrade 0 bis {0}.": (
        "Springs lie outside the degrees of freedom 0 to {0}."
    ),
    (
        "Die Federsteifigkeit muss je Freiheitsgrad endlich und größer als null "
        "sein; angegeben sind Werte von {0} bis {1} N/mm."
    ): (
        "The spring stiffness must be finite and greater than zero for each "
        "degree of freedom; given are values from {0} to {1} N/mm."
    ),
    "Die Symmetrieebene '{0}' ist unbrauchbar: Achse {1} (möglich 0, 1, 2), Lage {2} mm.": (
        "The symmetry plane '{0}' is unusable: axis {1} (possible 0, 1, 2), position {2} mm."
    ),
    "Lastfall {0} hat {1} Freiheitsgrade, das Gitter hat {2}.": (
        "Load case {0} has {1} degrees of freedom, the grid has {2}."
    ),
    (
        "Lastfall {0} greift an gesperrten Freiheitsgraden an. Dort würde die "
        "Kraft unmittelbar ins Lager laufen und wäre wirkungslos."
    ): (
        "Load case {0} acts on fixed degrees of freedom. There the force would "
        "go directly into the support and would have no effect."
    ),
    # manufacturing (27.11.2026)
    "Numba {0} mit {1} Threads": "Numba {0} with {1} threads",
    "Der Rechenkern '{0}' ist unbekannt; erlaubt sind {1}.": (
        "The computing kernel '{0}' is unknown; allowed are {1}."
    ),
    "Die Schichthöhe muss positiv sein, angegeben ist {0}.": (
        "The layer height must be positive, given is {0}."
    ),
    "Der Überhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist {0}.": (
        "The overhang angle must lie between 0 and 90 degrees, given is {0}."
    ),
    "Die Brückenlänge darf nicht negativ sein, angegeben ist {0}.": (
        "The bridge length must not be negative, given is {0}."
    ),
    "Der Linienabstand muss positiv sein, angegeben ist {0}.": (
        "The line spacing must be positive, given is {0}."
    ),
    "Die Mindestfläche darf nicht negativ sein, angegeben ist {0}.": (
        "The minimum area must not be negative, given is {0}."
    ),
    "  {0} {1}Zwischenschicht {2}   über {3}: {4}   Stützbedarf {5}{6}   Bett {7} mm^2": (
        "  {0} {1}interlayer {2}   above {3}: {4}   support need {5}{6}   bed {7} mm^2"
    ),
    (
        "Die Kurzrechnung braucht mindestens zwei Ausrichtungen, angegeben sind "
        "{0}. Bei nur einer Richtung gibt es nichts zu vergleichen."
    ): (
        "The short calculation needs at least two orientations, given are {0}. "
        "With only one direction there is nothing to compare."
    ),
    (
        "Die Kurzrechnung braucht mindestens zwei Druckrichtungen, genannt ist "
        "{0}. Bei nur einer Richtung gibt es nichts zu vergleichen."
    ): (
        "The short calculation needs at least two print directions, named is "
        "{0}. With only one direction there is nothing to compare."
    ),
    "Der Grobfaktor muss positiv sein, angegeben ist {0}.": (
        "The coarsening factor must be positive, given is {0}."
    ),
    "Nur eine der genannten Lagen lässt sich aufbauen ({0})": (
        "Only one of the given orientations can be built ({0})"
    ),
    (
        "{0}, es gibt nichts zu vergleichen. Wähle die Lage ausdrücklich, oder "
        "ändere die Eingaben. Erster Grund -- {1}"
    ): (
        "{0}, there is nothing to compare. Choose the orientation explicitly, or "
        "change the inputs. First reason -- {1}"
    ),
    "{0}: {1} und wird nicht bewertet. {2}": "{0}: {1} and is not evaluated. {2}",
    "Der Winkel muss zwischen 0 und 90 Grad liegen, angegeben ist {0}.": (
        "The angle must lie between 0 and 90 degrees, given is {0}."
    ),
    "Die Maske muss die Form ({0},) oder {1} haben, angegeben ist {2}.": (
        "The mask must have the shape ({0},) or {1}, given is {2}."
    ),
    "Die Zonen beschreiben {0} Elemente, das Gitter hat {1}.": (
        "The zones describe {0} elements, the grid has {1}."
    ),
    (
        "Der Überhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist "
        "{0}. Ab 90 Grad wäre jede Lage gestützt und der Filter wirkungslos."
    ): (
        "The overhang angle must lie between 0 and 90 degrees, given is {0}. "
        "From 90 degrees on every position would be supported and the filter "
        "would have no effect."
    ),
    (
        "xi_0 muss zwischen 0 und 1 liegen, angegeben ist {0}. Bei 1 wäre "
        "log(xi_0) null und Q nicht definiert."
    ): (
        "xi_0 must lie between 0 and 1, given is {0}. At 1, log(xi_0) would be "
        "zero and Q not defined."
    ),
    "Der Strafexponent P muss größer als 1 sein, angegeben ist {0}.": (
        "The penalty exponent P must be greater than 1, given is {0}."
    ),
    (
        "Die Brückenlänge darf nicht negativ sein, angegeben ist {0}. Null "
        "heißt: keine Brücken, der Filter ist dann genau der von Langelaar."
    ): (
        "The bridge length must not be negative, given is {0}. Zero means: no "
        "bridges, the filter is then exactly that of Langelaar."
    ),
    (
        "Der Schutz der Lasteinleitung erwartet ganze Elementnummern, angegeben "
        "ist ein Feld vom Typ {0}."
    ): (
        "The protection of the load introduction expects integer element "
        "numbers, given is a field of type {0}."
    ),
    (
        "Elementnummern für den Schutz der Lasteinleitung liegen außerhalb des "
        "Gitters (kleinste {0}, größte {1}, {2} Elemente)."
    ): (
        "Element numbers for the protection of the load introduction lie outside "
        "the grid (smallest {0}, largest {1}, {2} elements)."
    ),
    (
        "{0} Elemente für den Schutz der Lasteinleitung sind nicht aktiv "
        "(erstes: {1}). Nur aktive Elemente werden gefiltert; feste sind ohnehin "
        "1, leere 0."
    ): (
        "{0} elements for the protection of the load introduction are not active "
        "(first: {1}). Only active elements are filtered; fixed ones are 1 "
        "anyway, empty ones 0."
    ),
    "Die Entwurfsvariablen müssen die Form ({0},) haben, angegeben ist {1}.": (
        "The design variables must have the shape ({0},), given is {1}."
    ),
    "Die Zahl der wirksamen Stützen muss eine ganze Zahl sein, angegeben ist {0}.": (
        "The number of effective supports must be an integer, given is {0}."
    ),
    "Die Ableitung muss die Form ({0},) haben, angegeben ist {1}.": (
        "The derivative must have the shape ({0},), given is {1}."
    ),
    (
        "Die Zahl der wirksamen Stützen muss mindestens eins sein, angegeben ist "
        "{0}. Bei null wäre log(0) nicht definiert."
    ): (
        "The number of effective supports must be at least one, given is {0}. At "
        "zero, log(0) would not be defined."
    ),
}
