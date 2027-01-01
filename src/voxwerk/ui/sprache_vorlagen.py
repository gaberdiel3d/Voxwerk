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
    ("'{0}' darf nicht negativ sein, angegeben ist {1}."): (
        "'{0}' must not be negative, but {1} is given."
    ),
    ("Der Bereich '{0}' ist zu dünn für die Einrückung von {1} mm (Offset {2} mm)."): (
        "The region '{0}' is too thin for the inset of {1} mm (offset {2} mm)."
    ),
    ("gemeinsamer Bereich, Offset {0} mm, {1} Abschnitte"): (
        "combined region, offset {0} mm, {1} sections"
    ),
    "Das Format '{0}' gibt es nicht.": "The format '{0}' does not exist.",
    "'{0}' ist für {1} schon eingetragen.": "'{0}' is already listed for {1}.",
    "Das Programm '{0}' gibt es nicht mehr.": "The program '{0}' no longer exists.",
    "Geöffnet in {0}: {1}": "Opened in {0}: {1}",
    "Download unvollständig: {0} von {1} Bytes.": "Download incomplete: {0} of {1} bytes.",
    "Kein gültiger Name für das Setup: {0}": "Not a valid name for the setup: {0}",
    "Die Feder '{0}' braucht drei Steifigkeiten (x, y, z) in N/mm.": (
        "The spring '{0}' needs three stiffnesses (x, y, z) in N/mm."
    ),
    "Es ist kein {0}Werkstoffprofil zu finden. Durchsucht wurden: {1}.": (
        "No {0}material profile can be found. Searched were: {1}."
    ),
    "gewölbte Fläche {0}": "curved face {0}",
    "Mit dem mittleren Materialwert überschreitet die Auslastung ({0}) die Grenze von 1,0.": (
        "With the nominal material properties, the utilisation ({0}) exceeds the limit of 1.0."
    ),
    "Mit dem mittleren Materialwert hält die Auslastung ({0}) die Grenze von 1,0 ein.": (
        "With the nominal material properties, the utilisation ({0}) is within the limit of 1.0."
    ),
    "Auch mit dem niedrigen Materialwert hält die Auslastung ({0}) die Grenze von 1,0 ein.": (
        "Even with the lower material properties, the utilisation ({0}) is within the limit of 1.0."
    ),
    (
        "Mit dem mittleren Materialwert liegt die Auslastung bei {0}, mit dem niedrigen bei {1}. "
        "Nur mit dem niedrigen Wert wird die Grenze von 1,0 überschritten."
    ): (
        "Utilisation is {0} with the nominal material properties and {1} with the lower "
        "properties. Only the latter exceeds the limit of 1.0."
    ),
    "Für das fertige Netz liegt kein Nachweis vor. Grund: {0}": (
        "No verification result is available for the finished mesh. Reason: {0}"
    ),
    (
        "{0} gegenüber dem binarisierten Voxelmodell. Ein positiver Wert bedeutet, dass das "
        "fertige Netz unter denselben Lasten stärker nachgibt."
    ): (
        "{0} relative to the binary voxel model. A positive value means that the finished "
        "mesh is more compliant under the same loads."
    ),
    "Grenze 1,0; Sicherheitsfaktor {0} eingerechnet; am fertigen Netz": (
        "limit 1.0; safety factor {0} included; on the finished mesh"
    ),
    "Grenze 1,0; Sicherheitsfaktor {0} eingerechnet; am Voxelmodell": (
        "limit 1.0; safety factor {0} included; on the voxel model"
    ),
    "{0} g bzw. {1} % eingespart, mit geschützten Zonen": (
        "{0} g or {1} % saved, including protected regions"
    ),
    "{0} Stellen": "{0} places",
    "{0} Stellen, zusammen {1} mm2": "{0} places, {1} mm2 in total",
    "unter {0} mm": "below {0} mm",
    "Sicherheitsfaktor {0}": "safety factor {0}",
    "{0} (Lastfall {1}): {2}": "{0} (load case {1}): {2}",
    "{0}, in Gegenrichtung {1} %": "{0}, {1} % in the opposite direction",
    ("Das Feld 'lastfall' in {0} muss eine ganze Zahl ab 1 oder 'alle' sein, angegeben ist {1}."): (
        "The field 'lastfall' in {0} must be an integer from 1 or 'alle' (all), given is {1}."
    ),
    (
        "Die 'richtung' in {0} darf nicht null sein; sie sagt, wohin die Massen gedrückt "
        "werden, zum Beispiel [0, 0, -1]."
    ): (
        "The 'richtung' (direction) in {0} must not be zero; it says where the masses are "
        "pushed, for example [0, 0, -1]."
    ),
    (
        "Die Punktmasse '{0}' hat keine Wirkung: Es gibt weder Beschleunigung noch "
        "Schwerkraft noch Fliehkraft. Lege eine Beschleunigung oder die Schwerkraft an."
    ): (
        "The point mass '{0}' has no effect: there is no acceleration, gravity or "
        "centrifugal force. Add an acceleration or gravity."
    ),
    (
        "Die Schwerkraft wirkt nur im Lastfall {0}, in den anderen fehlen das Gewicht des "
        "Bauteils und der Punktmassen."
    ): (
        "Gravity acts only in load case {0}; in the others the weight of the part and of "
        "the point masses is missing."
    ),
    (
        "Im Lastfall {0} heben sich Schwerkraft und Beschleunigungen auf; an den "
        "Punktmassen wirkt keine Kraft. Ändere eine Beschleunigung oder entferne sie."
    ): (
        "In load case {0} gravity and the accelerations cancel out; no force acts on the "
        "point masses. Change an acceleration or remove it."
    ),
    (
        "Im Lastfall {0} steht weder eine Kraft noch eine Punktmasse. Das Gewicht des "
        "Bauteils allein genügt nicht: Es verschwindet mit dem Material, und die "
        "Optimierung hätte keine Aufgabe. Lege eine Kraft oder eine Punktmasse an."
    ): (
        "Load case {0} has neither a force nor a point mass. The weight of the part alone "
        "is not enough: it disappears with the material, and the optimization would have "
        "nothing to do. Add a force or a point mass."
    ),
    "Der Schwerpunkt der Punktmasse '{0}' braucht drei endliche Zahlen.": (
        "The centre of mass of the point mass '{0}' needs three finite numbers."
    ),
    "Die Punktmasse '{0}' braucht eine Masse größer als null.": (
        "The point mass '{0}' needs a mass greater than zero."
    ),
    "{0}: Punktmasse {1} g": "{0}: point mass {1} g",
    "Beschleunigung {0} g": "acceleration {0} g",
    "Schwerkraft ({0})": "Gravity ({0})",
    "Schwerkraft (Lastfall {0})": "Gravity (load case {0})",
    "Ein Motor mit {0} U/min rüttelt mit dieser Frequenz.": (
        "A motor running at {0} rpm shakes at this frequency."
    ),
    "Fliehkraft (Lastfall {0}): {1} U/min": "Centrifugal force (load case {0}): {1} rpm",
    "{0} (Gegenrichtung)": "{0} (opposite direction)",
    "Auslastung im Lastfall {0}": "Utilisation in load case {0}",
    (
        "Die Anzahl der Resonanzfrequenzen ('resonanzfrequenzen') muss eine ganze Zahl von 0 "
        "bis {0} sein, angegeben ist {1}."
    ): (
        "The number of resonance frequencies ('resonanzfrequenzen') must be a whole number "
        "from 0 to {0} (received {1})."
    ),
    "Die Schwingungen ließen sich nicht ablegen: {0}": "The vibrations could not be saved: {0}",
    "Die Datei der Resonanzfrequenzen '{0}' gibt es nicht.": (
        "The resonance frequency file '{0}' does not exist."
    ),
    "Die Datei der Resonanzfrequenzen '{0}' ist nicht lesbar: {1}": (
        "The resonance frequency file '{0}' cannot be read: {1}"
    ),
    "  Niedrigste Resonanzfrequenz {0} Hz ({1} Lösungen, {2} s)": (
        "  Lowest resonance frequency {0} Hz ({1} solutions, {2} s)"
    ),
    "  Resonanzfrequenzen nicht gerechnet: {0}": "  Resonance frequencies not calculated: {0}",
    "  Resonanzfrequenzen ({0}) ...": "  Resonance frequencies ({0}) ...",
    "Die Resonanzfrequenzen standen nach {0} Lösungen noch nicht fest.": (
        "The resonance frequencies had not settled after {0} solutions."
    ),
    "Schwingung {0}": "Vibration {0}",
    "Massenanteil x {0} %, y {1} %, z {2} %": "Mass share x {0} %, y {1} %, z {2} %",
    "Bauteil {0} g, Punktmassen {1} g": "Part {0} g, point masses {1} g",
    "Größte Verformung im Lastfall {0}": "Largest deformation in load case {0}",
    "ab {0} Grad": "from {0} degrees",
    "Schiefstellung der Bohrung '{0}' im Lastfall {1}": "Tilt of hole '{0}' in load case {1}",
    "Die Enden verschieben sich um {0} gegeneinander, bei {1} Länge": (
        "The ends shift by {0} relative to each other, over a length of {1}"
    ),
    "Die Enden verschieben sich um {0} gegeneinander, bei {1} Länge. {2}": (
        "The ends shift by {0} relative to each other, over a length of {1}. {2}"
    ),
    "an der Bohrung '{0}' im Lastfall {1}. {2}": "at hole '{0}' in load case {1}. {2}",
    (
        "  Lastfall {0}: Die Bohrung '{1}' stellt sich um {2} Grad schief, ihre Enden verschieben "
        "sich um {3} mm gegeneinander."
    ): (
        "  Load case {0}: Hole '{1}' tilts by {2} degrees, its ends shift by {3} mm relative to "
        "each other."
    ),
    "Ort x {0}, y {1}, z {2} mm": "Position x {0}, y {1}, z {2} mm",
    "im Lastfall {0}; {1}": "in load case {0}; {1}",
    "Kraft auf das Lager '{0}' im Lastfall {1}": "Force on fixture '{0}' in load case {1}",
    "am Lager '{0}' im Lastfall {1}": "at fixture '{0}' in load case {1}",
    "{0}; längs der Bohrung {1}, quer dazu {2}": "{0}; along the hole {1}, across it {2}",
    "  Lastfall {0}: Verformung {1} mm": "  Load case {0}: deformation {1} mm",
    "Verformung [mm], {0}-fach überhöht gezeichnet": "Deformation [mm], drawn {0} times enlarged",
    "Die Verformung ließ sich nicht ablegen: {0}": "The deformation could not be saved: {0}",
    "Die Datei der Verformung '{0}' gibt es nicht.": "The deformation file '{0}' does not exist.",
    "Die Datei der Verformung '{0}' ist nicht lesbar: {1}": (
        "The deformation file '{0}' cannot be read: {1}"
    ),
    (
        "Das Feld 'gegenanteil' in {0} muss größer als null sein, angegeben ist {1}. Es nennt die "
        "Größe der Last in Gegenrichtung als Anteil (1 heißt gleich groß); wirkt sie nur in eine "
        "Richtung, das Feld weglassen."
    ): (
        "The field 'gegenanteil' in {0} must be greater than zero (received {1}). It gives the "
        "size of the load in the opposite direction as a share (1 means equally large); if it "
        "acts in one direction only, leave the field out."
    ),
    "{0}: {1} gesperrt": "{0}: {1} fixed",
    "  Kurzfassung des Berichts nicht geschrieben: {0}": "  Summary report not written: {0}",
    # Oberfläche (27.11.2026)
    "Die Stelle der Bauteillage muss ab 0 sein, angegeben ist {0}.": (
        "The part orientation index must be zero or greater (received {0})."
    ),
    "{0} muss zwischen {1} und 1 liegen, angegeben ist {2}.": (
        "{0} must lie between {1} and 1 (received {2})."
    ),
    "Der kleinste Durchmesser in XY muss positiv sein, angegeben ist {0} mm.": (
        "The smallest diameter in XY must be positive (received {0} mm)."
    ),
    (
        "Die Masse des Entwurfsraums muss positiv sein, angegeben ist {0} t. "
        "Ohne Entwurfsraum gibt es nichts zu reduzieren."
    ): (
        "The mass of the design space must be positive (received {0} t). Without "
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
        "The protected mass must not be negative (received {0} t)."
    ),
    "Die Auflösung muss positiv sein, nicht {0}.": "The resolution must be positive, not {0}.",
    "In den Einheiten fehlt: {0}.": "Missing from the units: {0}.",
    "Unbekannte Einheit '{0}'. Möglich sind: {1}.": "Unknown unit '{0}'. Available options: {1}.",
    "Unbekannte Größe '{0}'. Möglich sind: {1}.": "Unknown quantity '{0}'. Available options: {1}.",
    "'{0}' ist weder STEP noch STL. Lesbar sind: {1}.": (
        "'{0}' is neither STEP nor STL. Supported formats: {1}."
    ),
    (
        "Das Profil '{0}' ist {1} Profil, der Modus ist aber '{2}'. Im isotropen "
        "Modus gelten nur isotrope Profile ('typ: isotrop'), im FDM-Modus nur FDM-Profile."
    ): (
        "The profile '{0}' is {1} profile, but the mode is '{2}'. In isotropic "
        "mode only isotropic profiles apply ('typ: isotrop'), in FDM mode only "
        "FDM profiles."
    ),
    "Der Modus ist {0}. Möglich sind: {1}.": "The mode is {0}. Available options: {1}.",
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
        "Zu '{0}' fehlt die Längeneinheit. Gib für den Netzimport die Einheit "
        "des Modells an, zum Beispiel 'mm' oder 'inch'."
    ): (
        "The length unit for '{0}' is missing. Specify the model's length unit for mesh import, "
        "for example 'mm' or 'inch'."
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
    "Es werden Dreiecke erwartet, übergeben ist {0}.": "Triangles are expected (received {0}).",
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
        "The gap must not be negative (received {0})."
    ),
    "Die Strichlänge muss positiv sein, angegeben ist {0}.": (
        "The dash length must be positive (received {0})."
    ),
    (
        "Aus einem einzelnen Klick lässt sich keine Auswahl der Art '{0}' "
        "ableiten. Ein Zylinder braucht Achse und Radius, ein Quader seine "
        "Kantenlängen -- beides wäre geraten. Möglich sind: {1}."
    ): (
        "A selection of type '{0}' cannot be derived from a single click. A "
        "cylinder needs an axis and radius, a box its edge lengths -- both would "
        "be guesses. Available options: {1}."
    ),
    (
        "Der Offset muss größer als null sein, angegeben ist {0}. Eine Zone ohne "
        "Dicke umschließt kein einziges Element."
    ): (
        "The offset must be greater than zero (received {0}). A zone without "
        "thickness does not enclose a single element."
    ),
    (
        "Die Wandstärke muss größer als null sein, angegeben ist {0}. Ein "
        "Hohlzylinder ohne Wand umschließt kein einziges Element -- die "
        "Markierung wäre wirkungslos, ohne dass man es sieht."
    ): (
        "The wall thickness must be greater than zero (received {0}). A hollow "
        "cylinder without a wall does not enclose a single element -- the "
        "marking would have no effect without anyone noticing."
    ),
    "Unbekannte Seite '{0}'. Möglich sind: {1}.": "Unknown side '{0}'. Available options: {1}.",
    "Das Lager '{0}' sperrt keine Richtung. Es braucht mindestens eine: x, y oder z.": (
        "The fixture '{0}' fixes no direction. It needs at least one: x, y or z."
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
        "The gravitational acceleration must be positive (received {0})."
    ),
    "Die Drehzahl der Fliehkraft muss positiv sein (Umdrehungen je Minute), angegeben ist {0}.": (
        "The rotational speed of the centrifugal force must be positive "
        "(revolutions per minute) (received {0})."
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
        "The force '{0}' needs a load case of 1 or more (received {1})."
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
        "The load cases must be numbered consecutively from 1 (received {0}). At "
        "least one number in between is missing."
    ),
    "Die Richtung '{0}' im Lager '{1}' gibt es nicht (x, y, z).": (
        "The direction '{0}' in the fixture '{1}' does not exist (x, y, z)."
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
    "Unbekannte Art '{0}'. Möglich sind: {1}.": "Unknown type '{0}'. Available options: {1}.",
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
        "The largest edge length must be positive (received {0})."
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
    "Berechnung fehlgeschlagen: {0}": "Calculation failed: {0}",
    "Die Einheit '{0}' gehört nicht zur Größe '{1}'.": (
        "The unit '{0}' does not belong to the quantity '{1}'."
    ),
    " -- dazu '{0}' mit {1}": " -- plus '{0}' with {1}",
    " -- dazu {0} Schutzbereiche mit {1}": " -- plus {0} protected regions with {1}",
    "Beschriftung nicht darstellbar: {0}": "Labels cannot be displayed: {0}",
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
    (
        "Der Name ließ sich nicht in die Projektdatei übernehmen: {0}. Er kommt beim nächsten "
        "Speichern hinein."
    ): "The name could not be added to the project file: {0}. It is added at the next save.",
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
        "Fixtures and forces changed: {0} fixtures, {1} forces."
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
        "The length for the grid must be positive (received {0})."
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
        "Unknown decimal separator '{0}'. Available options: {1}."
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
        "Force '{0}': {1} of {2} load nodes ({3}) lie at the fixture (for "
        "example at the edge of a hole) and carry nothing, their load goes into "
        "the fixture. The remaining nodes take it over (about {4} of the force); "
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
        "of a fixture; there the spring is dropped, the fixture holds."
    ),
    (
        "Kraft '{0}': Die Fläche liegt ganz am Lager. Dort läuft die Last "
        "unmittelbar ins Lager und wäre wirkungslos."
    ): (
        "Force '{0}': the face lies entirely at the fixture. There the load goes "
        "directly into the fixture and would have no effect."
    ),
    (
        "{0} '{1}' verwendet die Auswahlart '{2}'. Das ist eine Volumenauswahl; "
        "Lager und Kräfte brauchen eine Fläche (zylinder, kegel, ebene, "
        "flaechenstueck oder markerdatei), weil sie auf Knoten wirken."
    ): (
        "{0} '{1}' uses the selection type '{2}'. That is a volume selection; "
        "fixtures and forces need a face (zylinder, kegel, ebene, flaechenstueck "
        "or markerdatei), because they act on nodes."
    ),
    (
        "Der geschützte Bereich '{0}' verwendet die Auswahlart '{1}'. Das ist "
        "eine Flächenauswahl; geschützte Bereiche brauchen ein Volumen "
        "(hohlzylinder, hohlkegel, flaechenschale, vertiefung oder quader), weil sie "
        "Elemente festlegen."
    ): (
        "The protected region '{0}' uses the selection type '{1}'. That is a "
        "face selection; protected regions need a volume (hohlzylinder, "
        "hohlkegel, flaechenschale, vertiefung or quader), because they fix elements."
    ),
    (
        "Keine Lagerung sperrt die Druckrichtung {0}. Das Bauteil könnte in "
        "dieser Richtung wegrutschen, und das Gleichungssystem wäre nicht "
        "lösbar. Sperre die Richtung in einem Lager."
    ): (
        "No fixture fixes the print direction {0}. The part could slide away in "
        "this direction, and the system of equations could not be solved. Fix "
        "the direction in a fixture."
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
        "Force '{0}': in direction {1} the face lies entirely at the fixture. "
        "There the load goes directly into the fixture and would have no effect. "
        "The force needs nodes that the fixture does not fix."
    ),
    (
        "Das Bauteil liegt schräg im Druckkoordinatensystem; die CAD-Richtung "
        "'{0}' ist dort keine Achse. Lager mit gewählten Richtungen brauchen "
        "eine achsparallele Lage (das Bauteil wird nur um 90 Grad gekippt, nicht "
        "schräg gestellt). Wähle eine andere Bettfläche oder sperre alle drei Richtungen."
    ): (
        "The part lies obliquely in the print coordinate system; the CAD "
        "direction '{0}' is not an axis there. Fixtures with selected directions "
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
        "space were filled. The optimiser cannot change that -- a protected region "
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
    "Quader um {0} mit Kanten {1} mm": "box around {0} with edges {1} mm",
    (
        " Sie berührt Elemente, aber kein Elementmittelpunkt liegt in ihr: Sie ist dort dünner "
        "als eine Voxelkante ({0} mm) oder reicht weniger als eine halbe Voxelkante ({1} mm) ins "
        "Bauteil. Abhilfe: die Auswahl dicker machen (Offset mindestens {2} mm) oder eine "
        "kleinere Voxelkante wählen."
    ): (
        " It touches elements, but no element centre lies inside it: there it is thinner than "
        "one voxel edge ({0} mm) or reaches less than half a voxel edge ({1} mm) into the part. "
        "Fix: make the selection thicker (offset at least {2} mm) or choose a smaller voxel size."
    ),
    "Die Drehung muss eine Zahl sein, angegeben ist {0}.": (
        "The rotation must be a number (received {0})."
    ),
    "Eine Auswahl der Art '{0}' hat keine Drehung, die sich in der Liste ändern ließe.": (
        "A selection of type '{0}' has no rotation that could be changed in the list."
    ),
    "Die {0} enthält einen nicht endlichen Wert: {1}.": (
        "The {0} contains a non-finite value: {1}."
    ),
    "Die {0} darf nicht der Nullvektor sein.": "The {0} must not be the zero vector.",
    "Der Punkt {0} enthält einen nicht endlichen Wert: {1}.": (
        "The point {0} contains a non-finite value: {1}."
    ),
    "{0} muss eine positive Zahl sein, angegeben ist {1}.": (
        "{0} must be a positive number (received {1})."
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
        "The axes must have the shape (3, 3) (received {0})."
    ),
    "Die halben Kantenlängen müssen drei positive Zahlen sein, angegeben ist {0}.": (
        "The half edge lengths must be three positive numbers (received {0})."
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
    "Die Richtung enthält einen nicht endlichen Wert: {0}.": (
        "The direction contains a non-finite value: {0}."
    ),
    "Die Normale der Bettfläche darf nicht der Nullvektor sein, angegeben ist {0}.": (
        "The normal of the bed face must not be the zero vector (received {0})."
    ),
    "Die Voxelgröße muss positiv sein, angegeben ist {0}.": (
        "The voxel size must be positive (received {0})."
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
        "The rotation matrix must be 3x3 (received {0})."
    ),
    (
        "In '{0}' wurde keine unterstützte Längeneinheit gefunden. "
        "Exportiere die STEP-Datei mit einer Längeneinheit wie Millimeter oder Zoll."
    ): (
        "No supported length unit was found in '{0}'. Export the STEP file with a length unit "
        "such as millimetres or inches."
    ),
    "Unbekannte Längeneinheit '{0}'. Möglich sind: {1}.": (
        "Unknown length unit '{0}'. Available options: {1}."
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
        "Das Netz aus '{0}' ist nicht wasserdicht ({1} Dreiecke). Schließe die Oberfläche im CAD "
        "oder mit einem Netzreparaturwerkzeug und importiere das Bauteil erneut."
    ): (
        "The mesh in '{0}' is not watertight ({1} triangles). Close the surface in CAD or with a "
        "mesh repair tool, then import the part again."
    ),
    "Das Netz aus '{0}' hat kein positives Volumen. Vermutlich zeigen die Flächen nach innen.": (
        "The mesh from '{0}' has no positive volume. Probably the faces point inwards."
    ),
    (
        "Die Längeneinheiten stimmen nicht überein. In der Konfiguration steht '{0}', "
        "in der STEP-Datei '{1}' steht '{2}'. Prüfe beide Angaben."
    ): (
        "The length units do not match. The configuration specifies '{0}' and the STEP file "
        "'{1}' specifies '{2}'. Check both settings."
    ),
    "Unbekanntes Format '{0}' bei '{1}'. Möglich sind: {2}.": (
        "Unknown format '{0}' for '{1}'. Available options: {2}."
    ),
    "Die Normale {0} braucht drei Werte und darf nicht null sein.": (
        "The normal {0} needs three values and must not be zero."
    ),
    (
        "Die beiden Flächen sind nicht parallel (Winkel {0} Grad, erlaubt {1}). "
        "Eine Mittelebene gibt es nur zwischen parallelen Flächen."
    ): (
        "The two faces are not parallel (angle {0} degrees, allowed {1}). A "
        "midplane requires two parallel faces."
    ),
    "Der Drehwinkel muss eine Zahl sein, angegeben ist {0}.": (
        "The rotation angle must be a number (received {0})."
    ),
    "Die Randlagen dürfen nicht negativ sein, angegeben ist {0}.": (
        "The edge layers must not be negative (received {0})."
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
        "At least one support point is needed (received {0})."
    ),
    "Die Maske muss ein boolesches Feld der Form ({0},) sein, angegeben ist {1} mit Form {2}.": (
        "The mask must be a boolean field of shape ({0},), given is {1} with shape {2}."
    ),
    "Die Maske 'nur' muss die Form ({0},) haben, angegeben ist {1}.": (
        "The mask 'nur' must have the shape ({0},) (received {1})."
    ),
    # Konfiguration (config, 27.11.2026)
    "{0} '{1}' gibt es nicht; es gibt nichts zu löschen.": (
        "{0} '{1}' does not exist; there is nothing to delete."
    ),
    "Die Art '{0}' gibt es nicht. Möglich sind: {1}.": (
        "The type '{0}' does not exist. Available options: {1}."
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
        "The target value in {0} must be a number (received {1})."
    ),
    "'knicken' muss true oder false sein, angegeben ist {0}.": (
        "'knicken' must be true or false (received {0})."
    ),
    (
        "Die Frequenzgrenze der Resonanzfrequenzen ('resonanz_bis_Hz') muss eine Zahl von 0"
        " bis {0} sein, angegeben ist {1}."
    ): (
        "The frequency limit of the resonance frequencies ('resonanz_bis_Hz') must be a "
        "number from 0 to {0} (received {1})."
    ),
    "Die Knickformen ließen sich nicht ablegen: {0}": "The buckling shapes could not be saved: {0}",
    "Knickfaktor {0} im Lastfall {1}: Das Bauteil knickt schon unter der angegebenen Last.": (
        "Buckling factor {0} in load case {1}: the part already buckles under the given load."
    ),
    "Knickfaktor im Lastfall {0}": "Buckling factor in load case {0}",
    "im Lastfall {0}; so viel Mal die Last bis zum Knicken": (
        "in load case {0}; this many times the load until buckling"
    ),
    "Rechnerischer Sicherheitsfaktor: {0} (Ziel: ≥ {1})": (
        "Calculated safety factor: {0} (target: ≥ {1})"
    ),
    "Die Bruchgefahr ließ sich nicht ablegen: {0}": "The failure risk could not be saved: {0}",
    "Die Datei der Bruchgefahr '{0}' gibt es nicht.": (
        "The file of the failure risk '{0}' does not exist."
    ),
    "Die Datei der Bruchgefahr '{0}' ist nicht lesbar: {1}": (
        "The file of the failure risk '{0}' cannot be read: {1}"
    ),
    "Die Datei der Knickformen '{0}' gibt es nicht.": (
        "The file of the buckling shapes '{0}' does not exist."
    ),
    "Die Datei der Knickformen '{0}' ist nicht lesbar: {1}": (
        "The file of the buckling shapes '{0}' cannot be read: {1}"
    ),
    "Das Bauteil knickt beim {0}-Fachen der Last.": "The part buckles at {0} times the load.",
    "  Knicken im Lastfall {0} ...": "  Buckling in load case {0} ...",
    "  Knicken nicht gerechnet: {0}": "  Buckling not calculated: {0}",
    "  Lastfall {0}: Knickfaktor {1} ({2} Lösungen)": (
        "  Load case {0}: buckling factor {1} ({2} solutions)"
    ),
    "Der Knickfaktor stand nach {0} Lösungen noch nicht fest.": (
        "The buckling factor was still not settled after {0} solutions."
    ),
    "Frequenzen bis {0}": "Frequencies up to {0}",
    "  Resonanzfrequenzen bis {0} Hz ...": "  Resonance frequencies up to {0} Hz ...",
    "Das Feld 'verbindet_starr' in {0} muss true oder false sein, angegeben ist {1}.": (
        "The field 'verbindet_starr' in {0} must be true or false (received {1})."
    ),
    "Das Feld 'original_spannung' in {0} muss true oder false sein, angegeben ist {1}.": (
        "The field 'original_spannung' in {0} must be true or false (received {1})."
    ),
    "Die Einheit des Ziels '{0}' gibt es nicht. Möglich sind: {1}.": (
        "The unit of the target '{0}' does not exist. Available options: {1}."
    ),
    "Der Zielwert muss positiv sein, angegeben ist {0}.": (
        "The target value must be positive (received {0})."
    ),
    "Die Iterationsgrenze muss eine ganze Zahl ab 1 sein, angegeben ist {0}.": (
        "The iteration limit must be an integer of 1 or more (received {0})."
    ),
    "'original_spannung' muss true oder false sein, angegeben ist {0}.": (
        "'original_spannung' must be true or false (received {0})."
    ),
    "Das Feld '{0}' in {1} muss true oder false sein, angegeben ist {2}.": (
        "The field '{0}' in {1} must be true or false (received {2})."
    ),
    "Das Feld 'wandzahl' in {0} muss eine ganze Zahl sein, angegeben ist {1}.": (
        "The field 'wandzahl' in {0} must be an integer (received {1})."
    ),
    "'{0}' muss true oder false sein, angegeben ist {1}.": (
        "'{0}' must be true or false (received {1})."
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
        "Unknown selection type '{0}'. Available options: {1}."
    ),
    "Die Auswahl '{0}' in {1} ist unvollständig. Möglich ist {2}, angegeben sind: {3}.": (
        "The selection '{0}' in {1} is incomplete. Possible is {2}, given are: {3}."
    ),
    "Das Feld '{0}' in {1} muss aus drei Vektoren bestehen, angegeben ist {2}.": (
        "The field '{0}' in {1} must consist of three vectors (received {2})."
    ),
    "Die 'begrenzung' in {0} muss eine Zuordnung von Feldern sein ({1}), angegeben ist {2}.": (
        "The 'begrenzung' in {0} must be a mapping of fields ({1}) (received {2})."
    ),
    "Die 'begrenzung' in {0} ist unvollständig: Es fehlt {1}. Gebraucht werden {2}.": (
        "The 'begrenzung' in {0} is incomplete: {1} is missing. Needed are {2}."
    ),
    "Die 'kanten_mm' der 'begrenzung' in {0} müssen positiv sein, angegeben ist {1}.": (
        "The 'kanten_mm' of the 'begrenzung' in {0} must be positive (received {1})."
    ),
    (
        "Der Abschnitt 'auswahl' in {0} muss genau eine Auswahlart enthalten "
        "({1}), angegeben ist {2}."
    ): (
        "The section 'auswahl' in {0} must contain exactly one selection type ({1}) (received {2})."
    ),
    "Unbekannte Auswahlart '{0}' in {1}. Möglich sind: {2}.": (
        "Unknown selection type '{0}' in {1}. Available options: {2}."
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
        "The field 'modus' in {0} is {1}. Available options: {2}."
    ),
    (
        "'bruecken_laenge_mm' in {0} darf nicht negativ sein (0 heißt: keine "
        "Brücken), angegeben ist {1}."
    ): ("'bruecken_laenge_mm' in {0} must not be negative (0 means: no bridges) (received {1})."),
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
        "The field 'lastfall' in {0} must be an integer of 1 or more (received {1})."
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
        "The 'drehzahl_U_min' in {0} must be positive (revolutions per minute) (received {1})."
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
        "The fixture '{0}' in {1} fixes no direction. It needs at least one "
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
        "Überhangregel: der Lauf stammt von vor dem 30.11.2026 (Stütze nur aus der "
        "Schicht darunter), jetzt Schichten {0}, Steigung {1}"
    ): (
        "Overhang rule: the run dates from before 30.11.2026 (support only from the "
        "layer below), now layers {0}, slope {1}"
    ),
    (
        "Überhangwinkel {0} Grad (von der Waagerechten): auf dem Voxelraster wirksam axial "
        "{1} Grad, diagonal {2} Grad (Schichten im Stützbereich: {3})."
    ): (
        "Overhang angle {0} degrees (from the horizontal): effective on the voxel grid "
        "{1} degrees along the axes, {2} degrees diagonally (layers in the support region: {3})."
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
        "No fixture is given in {0}. Without a fixture the system of equations "
        "cannot be solved (a spring fixture under 'federn' is also enough)."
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
        "The 'beschleunigung_m_s2' in {0} must be positive (received {1})."
    ),
    "Die Richtung '{0}' in {1} ('{2}') gibt es nicht. Möglich sind {3}.": (
        "The direction '{0}' in {1} ('{2}') does not exist. Available options: {3}."
    ),
    (
        "Die Federsteifigkeit in {0} ('{1}') darf nicht negativ sein, angegeben "
        "ist {2}. Null heißt: in dieser Richtung keine Feder."
    ): (
        "The spring stiffness in {0} ('{1}') must not be negative (received {2}). "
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
        "The field 'verteilung' in {0} must be '{1}' or '{2}' (received {3})."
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
        "Die Brückenlänge {0} mm hat keine Wirkung, solange Support aus ist (sie gilt "
        "nur für die Brückenprüfung am Netz)."
    ): (
        "The bridge length {0} mm has no effect as long as support is off (it only "
        "applies to the bridge check on the mesh)."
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
        "positive definite) (received {1})."
    ),
    "Das Feld 'probenprofil' in {0} muss ein Text sein.": (
        "The field 'probenprofil' in {0} must be a text."
    ),
    "Das Feld 'datenqualitaet' in {0} muss 1, 2 oder 3 sein, angegeben ist {1}.": (
        "The field 'datenqualitaet' in {0} must be 1, 2 or 3 (received {1})."
    ),
    "Das Feld 'typ' in {0} ist {1}. Möglich sind: {2}.": (
        "The field 'typ' in {0} is {1}. Available options: {2}."
    ),
    (
        "Der Sicherheitsfaktor muss mindestens 1 sein, angegeben ist {0}. Ein "
        "Wert darunter hieße, mehr Spannung zuzulassen als der Werkstoff trägt."
    ): (
        "The safety factor must be at least 1 (received {0}). A value below would "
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
        "The field 'experte.glaettungsschritte' must be an integer of 0 or more (received {0})."
    ),
    "Das Feld 'experte.glaettungsschritte' darf höchstens {0} sein, angegeben ist {1}.": (
        "The field 'experte.glaettungsschritte' may be at most {0} (received {1})."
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
        "The field '{0}' in {1} must be positive (received {2})."
    ),
    "Das Feld '{0}' in {1} muss eine Liste aus drei Zahlen sein, angegeben ist {2}.": (
        "The field '{0}' in {1} must be a list of three numbers (received {2})."
    ),
    "Das Feld '{0}' in {1} enthält Werte, die keine Zahlen sind.": (
        "The field '{0}' in {1} contains values that are not numbers."
    ),
    "Der Abschnitt '{0}' in {1} muss eine Zuordnung sein, angegeben ist {2}.": (
        "The section '{0}' in {1} must be a mapping (received {2})."
    ),
    "'{0}' in {1} muss eine Liste sein, angegeben ist {2}.": (
        "'{0}' in {1} must be a list (received {2})."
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
        "The wall count must be an integer (received {0})."
    ),
    "Die Wandbreite muss positiv sein, angegeben ist {0}.": (
        "The wall width must be positive (received {0})."
    ),
    "Der Mindestdurchmesser muss positiv sein, angegeben ist {0}.": (
        "The minimum diameter must be positive (received {0})."
    ),
    "Die Voxelgröße h muss eine positive Zahl sein, angegeben ist {0}.": (
        "The voxel size h must be a positive number (received {0})."
    ),
    "Der Ursprung muss aus drei endlichen Zahlen bestehen, angegeben ist {0}.": (
        "The origin must consist of three finite numbers (received {0})."
    ),
    "Die Maske muss die Form ({0},) haben, angegeben ist {1}.": (
        "The mask must have the shape ({0},) (received {1})."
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
        "The load case number must be an integer of 1 or more (received {0})."
    ),
    (
        "Der Kraftvektor muss eindimensional sein (ein Wert je Freiheitsgrad), "
        "angegeben ist die Form {0}."
    ): (
        "The force vector must be one-dimensional (one value per degree of "
        "freedom), given is the shape {0}."
    ),
    "Der Kraftvektor von Lastfall {0} enthält einen nicht endlichen Wert.": (
        "The force vector of load case {0} contains a non-finite value."
    ),
    (
        "Lastfall {0} hat einen Kraftvektor aus lauter Nullen. Ein Lastfall ohne "
        "Last ergibt keine Rechnung."
    ): (
        "Load case {0} has a force vector of all zeros. A load case without a "
        "load gives no calculation."
    ),
    "Das Gewicht von Lastfall {0} muss positiv sein, angegeben ist {1}.": (
        "The weight of load case {0} must be positive (received {1})."
    ),
    "Die Dichte braucht {0} Werte (ein Wert je Element), angegeben sind {1}.": (
        "The density needs {0} values (one value per element) (received {1})."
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
        "The flag mindestdicke_aktiv must be true or false (received {0})."
    ),
    "Die Druckereingabe schichthoehe_mm muss eine positive Zahl sein, angegeben ist {0}.": (
        "The printer input schichthoehe_mm must be a positive number (received {0})."
    ),
    "Die Druckereingabe min_durchmesser_xy_mm muss eine positive Zahl sein, angegeben ist {0}.": (
        "The printer input min_durchmesser_xy_mm must be a positive number (received {0})."
    ),
    (
        "Die Druckereingabe min_durchmesser_xy_mm muss eine positive Zahl sein "
        "oder 0 (nicht angegeben, Haken Mindestdicke aus), angegeben ist {0}."
    ): (
        "The printer input min_durchmesser_xy_mm must be a positive number or 0 "
        "(not given, minimum thickness flag off) (received {0})."
    ),
    "Die Brückenlänge darf nicht negativ sein (0 heißt: keine Brücken), angegeben ist {0}.": (
        "The bridge length must not be negative (0 means: no bridges) (received {0})."
    ),
    (
        "Der Überhangwinkel muss zwischen 0 und 90 Grad liegen (gemessen von der "
        "Senkrechten), angegeben ist {0}."
    ): (
        "The overhang angle must lie between 0 and 90 degrees (measured from the "
        "vertical) (received {0})."
    ),
    "Die Gewichtsreduktion ist keine Zahl, angegeben ist {0}.": (
        "The weight reduction is not a number (received {0})."
    ),
    " (umgerechnet aus der Angabe in {0})": " (converted from the value in {0})",
    (
        "Die Gewichtsreduktion muss zwischen {0} und {1} Prozent liegen, "
        "angegeben sind {2} Prozent{3}."
    ): ("The weight reduction must lie between {0} and {1} percent, given are {2} percent{3}."),
    "Die Masse des Entwurfsraums muss positiv sein, angegeben ist {0} t.": (
        "The mass of the design space must be positive (received {0} t)."
    ),
    "Die zu entfernende Masse muss positiv sein, angegeben ist {0} t.": (
        "The mass to be removed must be positive (received {0} t)."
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
        "The load cases must be numbered consecutively from 1 (received {0})."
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
        "The element count {0} must be an integer of at least 1 (received {1})."
    ),
    "Die Zonenmaske '{0}' muss ein boolesches Feld sein, angegeben ist {1}.": (
        "The zone mask '{0}' must be a boolean field (received {1})."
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
        "go directly into the fixture and would have no effect."
    ),
    # manufacturing (27.11.2026)
    "Numba {0} mit {1} Threads": "Numba {0} with {1} threads",
    "Der Rechenkern '{0}' ist unbekannt; erlaubt sind {1}.": (
        "The computing kernel '{0}' is unknown; allowed are {1}."
    ),
    "Die Schichthöhe muss positiv sein, angegeben ist {0}.": (
        "The layer height must be positive (received {0})."
    ),
    "Der Überhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist {0}.": (
        "The overhang angle must lie between 0 and 90 degrees (received {0})."
    ),
    "Die Brückenlänge darf nicht negativ sein, angegeben ist {0}.": (
        "The bridge length must not be negative (received {0})."
    ),
    "Der Linienabstand muss positiv sein, angegeben ist {0}.": (
        "The line spacing must be positive (received {0})."
    ),
    "Die Mindestfläche darf nicht negativ sein, angegeben ist {0}.": (
        "The minimum area must not be negative (received {0})."
    ),
    "  {0} {1}Zwischenschicht {2}   über {3}: {4}   Stützbedarf {5}{6}   Bett {7} mm^2": (
        "  {0} {1}interlayer {2}   above {3}: {4}   support need {5}{6}   bed {7} mm^2"
    ),
    (
        "Die Kurzrechnung braucht mindestens zwei Ausrichtungen, angegeben sind "
        "{0}. Bei nur einer Richtung gibt es nichts zu vergleichen."
    ): (
        "The short calculation needs at least two orientations (received {0}). "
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
        "The coarsening factor must be positive (received {0})."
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
        "The angle must lie between 0 and 90 degrees (received {0})."
    ),
    "Die Maske muss die Form ({0},) oder {1} haben, angegeben ist {2}.": (
        "The mask must have the shape ({0},) or {1} (received {2})."
    ),
    "Die Zonen beschreiben {0} Elemente, das Gitter hat {1}.": (
        "The zones describe {0} elements, the grid has {1}."
    ),
    (
        "Der Überhangwinkel muss zwischen 0 und 90 Grad liegen, angegeben ist "
        "{0}. Ab 90 Grad wäre jede Lage gestützt und der Filter wirkungslos."
    ): (
        "The overhang angle must lie between 0 and 90 degrees (received {0}). "
        "From 90 degrees on every position would be supported and the filter "
        "would have no effect."
    ),
    (
        "xi_0 muss zwischen 0 und 1 liegen, angegeben ist {0}. Bei 1 wäre "
        "log(xi_0) null und Q nicht definiert."
    ): (
        "xi_0 must lie between 0 and 1 (received {0}). At 1, log(xi_0) would be "
        "zero and Q not defined."
    ),
    "Der Strafexponent P muss größer als 1 sein, angegeben ist {0}.": (
        "The penalty exponent P must be greater than 1 (received {0})."
    ),
    (
        "Die Brückenlänge darf nicht negativ sein, angegeben ist {0}. Null "
        "heißt: keine Brücken, der Filter ist dann genau der von Langelaar."
    ): (
        "The bridge length must not be negative (received {0}). Zero means: no "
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
        "The design variables must have the shape ({0},) (received {1})."
    ),
    (
        "Eine abweichende Zahl der wirksamen Stützen gibt es nur bei einem Fenster "
        "(Winkel 0 Grad, 45 Grad oder atan einer ganzen Zahl); bei {0} Grad sind es "
        "{1} Fenster."
    ): (
        "A different number of effective supports exists only with a single window "
        "(angle 0 degrees, 45 degrees or atan of an integer); at {0} degrees there "
        "are {1} windows."
    ),
    "Die Eckwerte müssen die Form ({0}, 4, k) haben, angegeben ist {1}.": (
        "The corner values must have the shape ({0}, 4, k) (received {1})."
    ),
    "Die Zahl der wirksamen Stützen muss eine ganze Zahl sein, angegeben ist {0}.": (
        "The number of effective supports must be an integer (received {0})."
    ),
    "Die Ableitung muss die Form ({0},) haben, angegeben ist {1}.": (
        "The derivative must have the shape ({0},) (received {1})."
    ),
    (
        "Die Zahl der wirksamen Stützen muss mindestens eins sein, angegeben ist "
        "{0}. Bei null wäre log(0) nicht definiert."
    ): (
        "The number of effective supports must be at least one (received {0}). At "
        "zero, log(0) would not be defined."
    ),
    # optimize (27.11.2026)
    (
        "Der größte Bedingungswert ist keine brauchbare Zahl: {0}. Ohne ihn "
        "lässt sich nicht entscheiden, ob der Lauf verworfen wird."
    ): (
        "The largest constraint value is not a usable number: {0}. Without it, "
        "it cannot be decided whether the run is discarded."
    ),
    "Die Toleranz kann nicht negativ sein, angegeben ist {0}.": (
        "The tolerance cannot be negative (received {0})."
    ),
    "Die Zonen beschreiben {0} Elemente, der FE-Operator {1}.": (
        "The zones describe {0} elements, the FE operator {1}."
    ),
    (
        "hierarchie_halten gilt für die AMG-Hierarchie und passt nicht zum "
        "Mehrgitter (Verfahren '{0}', {1} Freiheitsgrade; oberhalb von {2} ist "
        "das Mehrgitter der Standard). Für das Halten verfahren='amg' angeben "
        "oder hierarchie_halten abwählen."
    ): (
        "hierarchie_halten applies to the AMG hierarchy and does not fit the "
        "multigrid (method '{0}', {1} degrees of freedom; above {2} the "
        "multigrid is the default). For keeping it, give verfahren='amg' or "
        "deselect hierarchie_halten."
    ),
    (
        "Es gibt {0} Lastfälle, aber {1} Festigkeitsbedingungen -- je Lastfall "
        "gehört genau eine dazu."
    ): (
        "There are {0} load cases, but {1} strength constraints -- exactly one "
        "belongs to each load case."
    ),
    "Lastfall {0} hat {1} Freiheitsgrade, das Modell hat {2}.": (
        "Load case {0} has {1} degrees of freedom, the model has {2}."
    ),
    "Die Dichteschwelle muss in (0, 1) liegen, angegeben ist {0}.": (
        "The density threshold must lie in (0, 1) (received {0})."
    ),
    "Die Kette liefert {0}, erwartet wird ({1},).": "The chain delivers {0}, ({1},) is expected.",
    (
        "Im Volldesign hängen {0} Lastknoten in Lastfall {1} trotz Schutz der "
        "Lasteinleitung nur an Elementen mit Dichte < 0,1. Dort ist die Last von "
        "tragendem Material getrennt; die Aufgabe kann entarten. Lastflächen und "
        "Zonen prüfen oder eine andere Voxelkante wählen."
    ): (
        "In the full design, {0} load nodes in load case {1} hang only on "
        "elements with density < 0.1 despite the protection of the load "
        "introduction. There the load is separated from load-bearing material; "
        "the task can degenerate. Check load faces and zones or choose another voxel size."
    ),
    (
        "Der Lauf war ab Iteration {0} auf die reduziert robuste Formulierung "
        "(b1n) umgeschaltet; ohne sie fortzusetzen hieße, still zurückzuschalten."
    ): (
        "The run had switched to the reduced robust formulation (b1n) from "
        "iteration {0}; continuing without it would mean silently switching back."
    ),
    (
        "Die Form von P {0}, Q {1} und der Schranken passt nicht zu n = {2} "
        "Variablen und m = {3} Bedingungen."
    ): (
        "The shape of P {0}, Q {1} and the bounds does not fit n = {2} variables "
        "and m = {3} constraints."
    ),
    "Die Form von b {0}, c {1} und d {2} muss ({3},) sein.": (
        "The shape of b {0}, c {1} and d {2} must be ({3},)."
    ),
    (
        "Die Auslastung des Nachweises ist keine brauchbare Zahl: {0}. Ohne sie "
        "lässt sich nicht entscheiden, ob nachgerechnet werden muss."
    ): (
        "The utilisation of the verification is not a usable number: {0}. "
        "Without it, it cannot be decided whether a recalculation is needed."
    ),
    "Der Volumenanteil muss zwischen 0 und 1 liegen, angegeben ist {0}.": (
        "The volume fraction must lie between 0 and 1 (received {0})."
    ),
    "Nachgerechnet wird nur bei einer Überschreitung, also r > 1; angegeben ist r = {0}.": (
        "A recalculation only happens when the limit is exceeded, i.e. r > 1; given is r = {0}."
    ),
    (
        "Das Intervall ist leer: Es hält nichts unter {0} und nichts über {1}. "
        "Ohne ein Intervall lässt sich nicht einschachteln."
    ): (
        "The interval is empty: nothing holds below {0} and nothing above {1}. "
        "Without an interval no bracketing is possible."
    ),
    (
        "Die Festigkeitsbedingung in der Schleife war nicht erfüllbar (G = {0} "
        "bei einer Grenze von 1). Der Nachweis hält ({1}), aber der Entwurf kann "
        "deutlich schlechter sein als der beste erreichbare -- der Optimierer "
        "hat Steifigkeit gegen eine Bedingung getauscht, die er nicht einhalten konnte."
    ): (
        "The strength constraint in the loop could not be met (G = {0} with a "
        "limit of 1). The verification check passes ({1}), but the design can be "
        "considerably worse than the best achievable -- the optimiser traded "
        "stiffness against a constraint it could not meet."
    ),
    "Der Bedingungswert G ist keine brauchbare Zahl: {0}.": (
        "The constraint value G is not a usable number: {0}."
    ),
    "Die Bewegungsgrenze muss positiv sein, angegeben ist {0}.": (
        "The move limit must be positive (received {0})."
    ),
    (
        "Die Schranken müssen 0 <= x_min < x_max <= 1 erfüllen, angegeben sind "
        "x_min = {0} und x_max = {1}."
    ): ("The bounds must satisfy 0 <= x_min < x_max <= 1, given are x_min = {0} and x_max = {1}."),
    "{0} kennt keinen Zustand, übergeben wurden aber {1}.": "{0} has no state, but {1} was passed.",
    "Der Zielvolumenanteil muss zwischen 0 und 1 liegen, angegeben ist {0}.": (
        "The target volume fraction must lie between 0 and 1 (received {0})."
    ),
    "Die Dämpfung muss positiv sein, angegeben ist {0}.": (
        "The damping must be positive (received {0})."
    ),
    "Der Zielgradient muss die Form {0} haben, angegeben ist {1}.": (
        "The objective gradient must have the shape {0} (received {1})."
    ),
    "Es braucht mindestens eine Entwurfsvariable, angegeben sind {0}.": (
        "At least one design variable is needed (received {0})."
    ),
    "MMA braucht mindestens eine Bedingung, angegeben sind {0}.": (
        "MMA needs at least one constraint (received {0})."
    ),
    "Es wurden {0} Bedingungen übergeben, erwartet werden {1}.": (
        "{0} constraints were passed, {1} are expected."
    ),
    (
        "Das Zielvolumen {0} ist nicht erreichbar: Selbst mit der höchsten "
        "zulässigen Dichte {1} bleibt der Entwurfsraum darunter. Prüfe die "
        "Gewichtsreduktion."
    ): (
        "The target volume {0} cannot be reached: even with the highest allowed "
        "density {1} the design space stays below it. Check the weight reduction."
    ),
    (
        "Das Zielvolumen {0} ist nicht erreichbar: Selbst mit der niedrigsten "
        "zulässigen Dichte {1} bleibt der Entwurfsraum darüber. Prüfe die "
        "Gewichtsreduktion."
    ): (
        "The target volume {0} cannot be reached: even with the lowest allowed "
        "density {1} the design space stays above it. Check the weight reduction."
    ),
    "Der Optimiererzustand kennt das Feld '{0}' nicht. Erwartet werden {1}.": (
        "The optimiser state does not know the field '{0}'. Expected are {1}."
    ),
    (
        "Das Feld '{0}' des Optimiererzustands hat {1} Werte, das Problem hat "
        "aber {2} Entwurfsvariablen. Gehört der Checkpoint zu dieser Aufgabe?"
    ): (
        "The field '{0}' of the optimiser state has {1} values, but the problem "
        "has {2} design variables. Does the checkpoint belong to this task?"
    ),
    "Die Voxelkante muss positiv sein, angegeben ist {0}.": (
        "The voxel size must be positive (received {0})."
    ),
    (
        "Es liegen {0} Iterationszeiten vor, gebraucht werden mindestens zwei. "
        "Die erste trägt den einmaligen Aufbau und sagt nichts über die Dauer "
        "der folgenden."
    ): (
        "There are {0} iteration times, at least two are needed. The first "
        "carries the one-off setup and says nothing about the duration of the "
        "following ones."
    ),
    (
        "Der Kalibrierlauf braucht mindestens zwei Iterationen, angegeben sind "
        "{0}. Die erste trägt den einmaligen Aufbau und sagt nichts über die "
        "Dauer der folgenden."
    ): (
        "The calibration run needs at least two iterations (received {0}). The "
        "first carries the one-off setup and says nothing about the duration of "
        "the following ones."
    ),
    (
        "Die Schleife hat nur {0} Iterationen gefahren, verlangt waren {1}. Ohne "
        "eine zweite Iteration lässt sich die Dauer nicht vom einmaligen Aufbau trennen."
    ): (
        "The loop ran only {0} iterations, {1} were required. Without a second "
        "iteration the duration cannot be separated from the one-off setup."
    ),
    "Es wurden {0} Größen und {1} Werte übergeben; zu jeder Größe gehört genau ein Wert.": (
        "{0} sizes and {1} values were passed; exactly one value belongs to each size."
    ),
    "  Elemente:          {0} (davon {1} im Entwurfsraum)": (
        "  Elements:          {0} (of which {1} in the design space)"
    ),
    "  Matrixeinträge:   {0} ({1} MB)": "  Matrix entries:   {0} ({1} MB)",
    "  Lastfälle:        {0}": "  Load cases:        {0}",
    "  Speicher (Löser): {0} MB": "  Memory (solver): {0} MB",
    "Ein Lauf hat mindestens eine Iteration, angegeben sind {0}.": (
        "A run has at least one iteration (received {0})."
    ),
    (
        "Das Ziel liegt mit {0} Elementen **unter** dem kleinsten Messpunkt "
        "({1}). Das Potenzgesetz wird nach unten verlängert; der Aufwand je "
        "Element ist dort erfahrungsgemäß günstiger, die Schaetzung also eher zu "
        "hoch. Das ist die harmlose Richtung, aber gemessen ist es nicht."
    ): (
        "With {0} elements the target lies **below** the smallest measuring "
        "point ({1}). The power law is extended downwards; experience shows the "
        "effort per element is more favourable there, so the estimate is rather "
        "too high. That is the harmless direction, but it is not measured."
    ),
    (
        "Gemessen wurden {0} Iterationen vom **Anfang** des Laufs, hochgerechnet "
        "wird auf {1}. Der Anlauf ist billiger als der Lauf: Hohlräume und der "
        "steigende Schärfeparameter verschlechtern die Kondition erst mit der "
        "Zeit. Einmal gemessen (Kragarm, 9.920 Elemente) lag der Anlauf {2} "
        "Prozent unter dem Median des ganzen Laufs. Die Zahl ist also eine untere Schranke."
    ): (
        "{0} iterations from the **start** of the run were measured, the "
        "extrapolation is to {1}. The start-up is cheaper than the run: voids "
        "and the rising sharpness parameter only worsen the conditioning over "
        "time. Measured once (cantilever, 9,920 elements), the start-up was {2} "
        "percent below the median of the whole run. The number is therefore a lower bound."
    ),
    (
        "Das Ziel liegt {0}x über dem größten Messpunkt ({1} Elemente). Die "
        "Schaetzung ist eine **untere** Schranke: Gemessen wurde einmal (Fehler "
        "40), dass der Aufwand je Element bei fünffacher Streckung um 35 bis 100 "
        "Prozent höher lag als angepasst. Wer die Zahl braucht, misst bei der "
        "Zielgröße nach."
    ): (
        "The target lies {0}x above the largest measuring point ({1} elements). "
        "The estimate is a **lower** bound: it was measured once (error 40) that "
        "the effort per element at fivefold stretching was 35 to 100 percent "
        "higher than fitted. Whoever needs the number measures again at the target size."
    ),
    (
        "Die einzelne Messung stammt von {0} Elementen, geschätzt werden sollen "
        "{1}. Eine einzelne Messung lässt sich nicht auf eine andere Größe "
        "übertragen; dafür braucht es mindestens zwei Messpunkte, aus denen ein "
        "Exponent folgt."
    ): (
        "The single measurement comes from {0} elements, {1} are to be "
        "estimated. A single measurement cannot be transferred to another size; "
        "that needs at least two measuring points, from which an exponent follows."
    ),
    (
        "b1n: eta {0}/{1}, Umschaltung ab p >= {2} und beta >= {3} bei "
        "Grauanteil <= {4}, V*_dil alle {5} Iterationen"
    ): (
        "b1n: eta {0}/{1}, switch from p >= {2} and beta >= {3} at measure of non-discreteness <= "
        "{4}, V*_dil every {5} iterations"
    ),
    "p >= {0} und beta >= {1}": "p >= {0} and beta >= {1}",
    (
        "Die reduziert robuste Formulierung (b1n) wurde nicht eingeschaltet: In "
        "{0} Iterationen ab {1} lag der Grauanteil nie bei höchstens {2} "
        "(kleinster Wert {3}). Der Entwurf stammt aus der Kette ohne b1n; dünne "
        "Stellen unter dem Mindestdurchmesser sind damit wahrscheinlicher."
    ): (
        "The reduced robust formulation (b1n) was not switched on: in {0} "
        "iterations from {1} on, the measure of non-discreteness was never at most {2} (smallest "
        "value {3}). The design comes from the chain without b1n; thin spots "
        "below the minimum diameter are therefore more likely."
    ),
    "Der Zielvolumenanteil muss in (0, 1] liegen, angegeben ist {0}.": (
        "The target volume fraction must lie in (0, 1] (received {0})."
    ),
    (
        "Das Volumen des mittleren Entwurfs ist {0}; die Schranke V*_dil nach "
        "Gl. 13 ist dann nicht definiert. Der Entwurf ist leer."
    ): (
        "The volume of the intermediate design is {0}; the bound V*_dil "
        "according to Eq. 13 is then not defined. The design is empty."
    ),
    "Das dilatierte Volumen ist negativ ({0}); das kann nicht sein.": (
        "The dilated volume is negative ({0}); that cannot be."
    ),
    "ab p >= {0} und beta >= {1}, Grauanteil <= {2}": (
        "from p >= {0} and beta >= {1}, measure of non-discreteness <= {2}"
    ),
    "Dichte über {0}": "density above {0}",
    "höchstens {0} der belasteten Knoten": "at most {0} of the loaded nodes",
    "Die Schwelle muss in (0, 1) liegen, angegeben ist {0}.": (
        "The threshold must lie in (0, 1) (received {0})."
    ),
    "Das Dichtefeld hat {0} Elemente, das Gitter {1}.": (
        "The density field has {0} elements, the grid {1}."
    ),
    (
        "Die reduziert robuste Formulierung (b1n) galt ab Iteration {0} und "
        "wurde in Iteration {1} zurückgenommen: Im erodierten Entwurf (Dichte "
        "über {2}) hing die Last an keinem Lager; das System wäre nicht lösbar. "
        "Der Lauf rechnet seitdem ohne b1n weiter, und der Entwurf stammt aus "
        "der Kette ohne b1n; dünne Stellen unter dem Mindestdurchmesser sind "
        "damit wahrscheinlicher. Eine kleinere Voxelkante löst die Stege auf."
    ): (
        "The reduced robust formulation (b1n) applied from iteration {0} and was "
        "withdrawn in iteration {1}: in the eroded design (density above {2}) "
        "the load was not attached to any fixture; the system could not be "
        "solved. Since then the run continues without b1n, and the design comes "
        "from the chain without b1n; thin spots below the minimum diameter are "
        "therefore more likely. A smaller voxel size resolves the webs."
    ),
    (
        "Reduziert robuste Formulierung (b1n) ab Iteration {0}: Grauanteil der "
        "Iteration davor {1}, Schwelle {2}."
    ): (
        "Reduced robust formulation (b1n) from iteration {0}: measure of non-discreteness of the "
        "previous iteration {1}, threshold {2}."
    ),
    (
        "Die reduziert robuste Formulierung (b1n) wurde nicht eingeschaltet: In "
        "{0} Iterationen war der Grauanteil klein genug, aber im erodierten "
        "Entwurf hing die Last (Dichte über {1}) an keinem Lager; das System "
        "wäre nicht lösbar. Der Entwurf stammt aus der Kette ohne b1n; dünne "
        "Stellen unter dem Mindestdurchmesser sind damit wahrscheinlicher. Eine "
        "kleinere Voxelkante löst die Stege auf."
    ): (
        "The reduced robust formulation (b1n) was not switched on: in {0} "
        "iterations the measure of non-discreteness was small enough, but in the eroded design "
        "the load (density above {1}) was not attached to any fixture; the "
        "system could not be solved. The design comes from the chain without "
        "b1n; thin spots below the minimum diameter are therefore more likely. A "
        "smaller voxel size resolves the webs."
    ),
    (
        "Die reduziert robuste Formulierung (b1n) wurde nicht eingeschaltet: Der "
        "Lauf hat die Stufe {0} nicht erreicht. Der Entwurf stammt aus der Kette "
        "ohne b1n; dünne Stellen unter dem Mindestdurchmesser sind damit wahrscheinlicher."
    ): (
        "The reduced robust formulation (b1n) was not switched on: the run did "
        "not reach the stage {0}. The design comes from the chain without b1n; "
        "thin spots below the minimum diameter are therefore more likely."
    ),
    (
        "Die robuste Formulierung braucht genau eine Heaviside-Projektion in der "
        "Entwurfskette, gefunden sind {0}."
    ): (
        "The robust formulation needs exactly one Heaviside projection in the "
        "design chain, found are {0}."
    ),
    (
        "{0} Wahrscheinliche Ursache: Im erodierten Entwurf (Dichte über {1}) "
        "hängen {2} Knoten, an denen die Last angreift, an keinem Lager; das "
        "System ist nicht lösbar. Die Stege sind dünner als die Mindestdicke, "
        "die das Gitter auflöst. Abhilfe: eine kleinere Voxelkante wählen (löst "
        "die Stege auf) oder die Mindestdicke ausschalten (dann gilt keine "
        "Mindestdicke nach b1n)."
    ): (
        "{0} Probable cause: in the eroded design (density above {1}), {2} nodes "
        "on which the load acts are not attached to any fixture; the system "
        "cannot be solved. The webs are thinner than the minimum thickness the "
        "grid resolves. Remedy: choose a smaller voxel size (resolves the webs) "
        "or switch off the minimum thickness (then no minimum thickness applies under b1n)."
    ),
    "{0} ist keine endliche Zahl: {1}.": "{0} is not a finite number: {1}.",
    "Ein Lastvektor hat die Form {0}, das Modell braucht ({1},).": (
        "A load vector has the shape {0}, the model needs ({1},)."
    ),
    (
        " Die Umschaltung musste {0} Iterationen warten, weil im erodierten "
        "Entwurf die Last an keinem Lager hing."
    ): (
        " The switch had to wait {0} iterations, because in the eroded design "
        "the load was not attached to any fixture."
    ),
    (
        " In {0} Iterationen nach der Umschaltung rechnete der Lauf ohne b1n, "
        "weil im erodierten Entwurf die Last an keinem Lager hing; danach wurde "
        "es jeweils wieder versucht."
    ): (
        " In {0} iterations after the switch the run calculated without b1n, "
        "because in the eroded design the load was not attached to any fixture; "
        "afterwards it was tried again each time."
    ),
    "Unbekannter Optimierer '{0}'. Zur Wahl stehen 'mma' und 'oc'.": (
        "Unknown optimiser '{0}'. Available are 'mma' and 'oc'."
    ),
    (
        "Die bisherigen Rückfälle des Lösers müssen zwei ganze Zahlen ab 0 sein "
        "(Zustand, Adjungierte), angegeben ist {0}."
    ): (
        "The previous fallbacks of the solver must be two integers of 0 or more "
        "(state, adjoint) (received {0})."
    ),
    (
        "Ein Lauf ab Iteration 0 hat keine bisherigen Rückfälle, angegeben sind "
        "{0}. Die Angabe gehört zu einer Fortsetzung."
    ): (
        "A run from iteration 0 has no previous fallbacks (received {0}). The "
        "entry belongs to a continuation."
    ),
    "{0}: im Checkpoint '{1}', jetzt '{2}'": "{0}: in the checkpoint '{1}', now '{2}'",
    "Der Checkpoint {0} ist nicht vorhanden.": "The checkpoint {0} does not exist.",
    (
        "Der Checkpoint trägt {0} Normierungen, die Aufgabe hat aber {1} "
        "Bedingungen. Der Checkpoint gehört zu einer anderen Aufgabe "
        "-- oder die Bedingung war damals abgeschaltet."
    ): (
        "The checkpoint carries {0} normalisations, but the task has {1} "
        "constraints. The checkpoint belongs to a different task -- or "
        "the constraint was switched off at the time."
    ),
    "Die Normierungen im Checkpoint sind unbrauchbar: {0}. Jede muss eine positive Zahl sein.": (
        "The normalisations in the checkpoint are unusable: {0}. Each must be a positive number."
    ),
    (
        "Der Lauf hat die Iterationsgrenze erreicht und pendelt noch: Die "
        "Nachgiebigkeit schwankt über die letzten {0} Iterationen um {1}. Das "
        "Ergebnis ist nicht auskonvergiert. Häufigste Ursache ist ein "
        "Mindestdurchmesser, der gegenüber dem Entwurfsraum zu groß ist; sonst "
        "hilft eine höhere Iterationsgrenze."
    ): (
        "The run has reached the iteration limit and is still oscillating: the "
        "compliance varies by {1} over the last {0} iterations. The result has "
        "not fully converged. The most common cause is a minimum diameter that "
        "is too large compared with the design space; otherwise a higher "
        "iteration limit helps."
    ),
    (
        "Der Lauf hat als konvergiert abgebrochen, obwohl eine Nebenbedingung "
        "verletzt ist. {0} Das Abbruchkriterium sieht nach dem Konzept nur auf "
        "Änderung und Grauanteil, nicht auf die Zulässigkeit -- das Ergebnis ist "
        "deshalb kein zulässiger Entwurf."
    ): (
        "The run stopped as converged although a constraint is violated. {0} "
        "According to the concept the stopping criterion only looks at change "
        "and measure of non-discreteness, not at feasibility -- the result is therefore not a "
        "feasible design."
    ),
    (
        "Der Lauf setzt bei Iteration {0} ein, die Grenze liegt aber bei {1}. Es "
        "bliebe nichts zu rechnen."
    ): (
        "The run starts at iteration {0}, but the limit is {1}. Nothing would be left to calculate."
    ),
    "Die robuste Formulierung rechnet mit dem Ziel {0}, der Lauf mit {1}.": (
        "The robust formulation calculates with the target {0}, the run with {1}."
    ),
    "Die Konvergenzschwellen müssen positiv sein, angegeben sind {0} und {1}.": (
        "The convergence thresholds must be positive, given are {0} and {1}."
    ),
    (
        "Die Schwellen der adaptiven beta-Fortsetzung müssen positiv sein, angegeben sind {0} "
        "und {1}."
    ): (
        "The thresholds of the adaptive beta continuation must be positive, given are {0} and {1}."
    ),
    (
        "Die adaptive beta-Fortsetzung braucht mindestens eine Iteration je Stufe und ein Fenster "
        "von mindestens zwei, angegeben sind {0} und {1}."
    ): (
        "The adaptive beta continuation needs at least one iteration per step and a window of at "
        "least two, given are {0} and {1}."
    ),
    (
        "adaptiv: Stufe endet nach mindestens {0} Iterationen, wenn {1} Iterationen lang die "
        "Dichteänderung (RMS) höchstens {2} und die Zieländerung höchstens {3} betragen"
    ): (
        "adaptive: a step ends after at least {0} iterations once, for {1} iterations, the density "
        "change (RMS) is at most {2} and the objective change at most {3}"
    ),
    "fest: Verdopplung alle {0} Iterationen": "fixed: doubling every {0} iterations",
    "Es braucht mindestens eine Iteration, angegeben sind {0}.": (
        "At least one iteration is needed (received {0})."
    ),
    "Der Strafexponent muss von klein nach groß laufen, angegeben sind {0} bis {1}.": (
        "The penalty exponent must run from small to large, given are {0} to {1}."
    ),
    "beta muss von klein nach groß laufen, angegeben sind {0} bis {1}.": (
        "beta must run from small to large, given are {0} to {1}."
    ),
    "Die Grauanteilsschwelle der Umschaltung muss in (0, 1] liegen, angegeben ist {0}.": (
        "The measure of non-discreteness threshold of the switch must lie in (0, 1] (received {0})."
    ),
    (
        "Die Dichteschwelle des Zusammenhangs vor der Umschaltung muss in (0, 1) "
        "liegen, angegeben ist {0}."
    ): (
        "The density threshold of the connectivity before the switch must lie in "
        "(0, 1) (received {0})."
    ),
    (
        "Der erlaubte Anteil loser Lastknoten vor der Umschaltung muss in [0, 1) "
        "liegen, angegeben ist {0}."
    ): (
        "The allowed share of loose load nodes before the switch must lie in [0, 1) (received {0})."
    ),
    "Strafexponent und beta der Umschaltung müssen positiv sein, angegeben sind {0} und {1}.": (
        "Penalty exponent and beta of the switch must be positive, given are {0} and {1}."
    ),
    (
        "Für die robuste Formulierung muss 0 < eta_dilatiert < 0,5 < "
        "eta_erodiert < 1 gelten, angegeben sind {0} und {1}."
    ): (
        "For the robust formulation 0 < eta_dilatiert < 0.5 < eta_erodiert < 1 "
        "must hold, given are {0} and {1}."
    ),
    (
        "Die Schranke V*_dil muss mindestens jede Iteration nachgeführt werden, "
        "angegeben ist alle {0}."
    ): ("The bound V*_dil must be updated at least every iteration, given is every {0}."),
    "Die Volumenschranke muss positiv sein, angegeben ist {0}.": (
        "The volume bound must be positive (received {0})."
    ),
    (
        "OC kann nur die Volumenbedingung. Es wurden aber {0} "
        "Festigkeitsbedingungen gestellt -- das Konzept sieht dafür MMA vor "
        "('Optimierer ist MMA mit Volumen- und Festigkeitsbedingungen'). OC "
        "bleibt der Vergleichsoptimierer für die reine Volumenaufgabe."
    ): (
        "OC can only handle the volume constraint. But {0} strength constraints "
        "were set -- the concept provides MMA for that ('the optimiser is MMA "
        "with volume and strength constraints'). OC remains the comparison "
        "optimiser for the pure volume task."
    ),
    "Masse {0} gegen das Ziel": "mass {0} against the target",
    "Der Startentwurf muss die Form ({0},) haben, angegeben ist {1}.": (
        "The starting design must have the shape ({0},) (received {1})."
    ),
    (
        "Speicher: Optimierung {0} GB, Spitze des ganzen Laufs {1} GB (Schätzung "
        "aus Messungen an einem Bauteil)"
    ): (
        "Memory: optimisation {0} GB, peak of the whole run {1} GB (estimate "
        "from measurements on one part)"
    ),
    (
        "Speicher: Optimierung {0} GB, Nachweis {1} GB (rund {2} Tetraeder), "
        "Spitze des ganzen Laufs {3} GB (Schätzung aus Messungen an vier Bauteilen)"
    ): (
        "Memory: optimisation {0} GB, verification {1} GB (about {2} "
        "tetrahedra), peak of the whole run {3} GB (estimate from measurements "
        "on four parts)"
    ),
    "Die Elementzahlen müssen ab 0 sein, angegeben sind {0} aktive und {1} feste.": (
        "The element numbers must be 0 or more, given are {0} active and {1} fixed."
    ),
    "Der verbleibende Anteil muss in (0, 1] liegen, angegeben ist {0}.": (
        "The remaining share must lie in (0, 1] (received {0})."
    ),
    "Die Voxelkante muss positiv sein, angegeben ist {0} mm.": (
        "The voxel size must be positive (received {0} mm)."
    ),
    "Das Volumen des Bauteils muss positiv und endlich sein, angegeben ist {0}.": (
        "The volume of the part must be positive and finite (received {0})."
    ),
    "Die Tetraederzahl muss positiv und endlich sein, angegeben ist {0}.": (
        "The tetrahedron count must be positive and finite (received {0})."
    ),
    "Die Elementzahl muss positiv sein, angegeben ist {0}.": (
        "The element count must be positive (received {0})."
    ),
    (
        "Für die Schätzung des Nachweises gehören das Volumen und die Voxelkante "
        "zusammen; angegeben ist nur {0}."
    ): (
        "For the estimate of the verification, the volume and the voxel size "
        "belong together; only {0} is given."
    ),
    "Der verfügbare Speicher muss ab 0 GB sein, angegeben ist {0}.": (
        "The available memory must be 0 GB or more (received {0})."
    ),
    "{0}; der freie Speicher wurde nicht ermittelt, keine Prüfung.": (
        "{0}; the free memory was not determined, no check."
    ),
    (
        "{0}, {1}. Die Optimierung passt nicht in den freien Speicher. Mit einer "
        "größeren Voxelkante oder nach dem Schließen anderer Programme läuft "
        "sie; '--speicher-ignorieren' rechnet trotzdem (der Rechner lagert dann aus)."
    ): (
        "{0}, {1}. The optimisation does not fit into the free memory. With a "
        "larger voxel size or after closing other programs it runs; "
        "'--speicher-ignorieren' calculates anyway (the computer then swaps to disk)."
    ),
    (
        "{0}, {1}. Die Optimierung passt, der Nachweis am Ende womöglich nicht; "
        "mit '--kein-nachweis' entfällt er, oder andere Programme vorher schließen."
    ): (
        "{0}, {1}. The optimisation fits, the verification at the end possibly "
        "not; with '--kein-nachweis' it is dropped, or close other programs beforehand."
    ),
    # projekt.py (27.11.2026)
    "d_druck {0} mm ({1}), d_rechnen {2} mm, es bindet die {3}; R_xy {4} mm": (
        "d_druck {0} mm ({1}), d_rechnen {2} mm, {3} governs; R_xy {4} mm"
    ),
    (
        "aus (keine Forderung); der Filter rechnet mit der Rechenuntergrenze "
        "d_rechnen {0} mm; R_xy {1} mm"
    ): (
        "off (no requirement); the filter uses the computational lower limit "
        "d_rechnen {0} mm; R_xy {1} mm"
    ),
    "  Zonen:         {0} aktiv, {1} geschützt, {2} leer": (
        "  Zones:         {0} active, {1} protected, {2} empty"
    ),
    "  Gleichungen:   {0} freie Freiheitsgrade von {1}, Matrix {2} Einträge ({3} MB)": (
        "  Equations:     {0} free degrees of freedom of {1}, matrix {2} entries ({3} MB)"
    ),
    "  Voxelvolumen:  {0} gegen das CAD-Volumen": "  Voxel volume:  {0} against the CAD volume",
    (
        "Der geschützte Bereich '{0}' kommt aus den Voxeln zurück "
        "(Treppenkanten): Einen exakten CAD-Körper gibt es nur für Hohlzylinder, "
        "Hohlkegel und Quader."
    ): (
        "The protected region '{0}' comes back from the voxels (stair-step "
        "edges): an exact CAD body exists only for hollow cylinders, hollow "
        "cones and boxes."
    ),
    (
        "Im Ordner '{0}' liegt schon ein Lauf ({1}). Ein neuer Lauf würde ihn "
        "überschreiben. Entweder einen anderen Ordner mit --ausgabe angeben oder "
        "das Überschreiben mit --ueberschreiben ausdrücklich erlauben."
    ): (
        "There is already a run in the folder '{0}' ({1}). A new run would "
        "overwrite it. Either give another folder with --ausgabe or explicitly "
        "allow overwriting with --ueberschreiben."
    ),
    "Konfiguration '{0}' gelesen und geprüft.": "Configuration '{0}' read and checked.",
    "  Prüfansicht:  {0}": "  Check view:   {0}",
    (
        "  Vorher und nachher: Masse {0} g -> {1} g, Nachgiebigkeit {2} -> {3} N*mm (das {4}-fache)"
    ): (
        "  Before and after: mass {0} g -> {1} g, compliance {2} -> {3} N*mm "
        "({4} times the original)"
    ),
    "  Nachgiebigkeit {0} N*mm, Grauanteil {1}, Masse {2} g ({3} gegen das Ziel)": (
        "  Compliance {0} N*mm, measure of non-discreteness {1}, mass {2} g ({3} "
        "against the target)"
    ),
    "Die Konfigurationsdatei '{0}' gibt es nicht.": "The configuration file '{0}' does not exist.",
    (
        "In der Konfiguration steht 'richtung_wahl: kurzsimulation'. Welche Lage "
        "das ist, sagt der Befehl 'ausrichtung' -- er rechnet die Kandidaten "
        "durch und legt die Zahlen vor. Danach die Lage mit --lage angeben ({0}) "
        "oder 'richtung_wahl' auf einen dieser Namen setzen. Die Wahl bleibt "
        "beim Nutzer; das Programm setzt sie nicht selbst ein."
    ): (
        "The configuration says 'richtung_wahl: kurzsimulation'. Which "
        "orientation that is, the command 'ausrichtung' tells -- it calculates "
        "the candidates and presents the numbers. Then give the orientation with "
        "--lage ({0}) or set 'richtung_wahl' to one of these names. The choice "
        "stays with the user; the program does not set it by itself."
    ),
    "Profil '{0}' (Datei nicht gefunden)": "Profile '{0}' (file not found)",
    (
        " Die erste Iteration kostete das {0}-fache (einmaliger Aufbau); der "
        "Anlauf ist billiger als der Lauf, die Zahl ist also eine untere Schranke."
    ): (
        " The first iteration cost {0} times as much (one-off setup); the "
        "start-up is cheaper than the run, so the number is a lower bound."
    ),
    (
        "    Hochrechnung nach {0} Iterationen: {1} s je Iteration, noch rund "
        "{2} für {3} Iterationen.{4}"
    ): (
        "    Extrapolation after {0} iterations: {1} s per iteration, about {2} "
        "remaining for {3} iterations.{4}"
    ),
    "  Stützmodus:     {0}": "  Support mode:   {0}",
    "  Rechenkern:     {0}": "  Computing kernel: {0}",
    "  Feinkern:       {0}": "  Fine kernel:    {0}",
    "Prozessor: {0} ({1}), AVX2/FMA: {2}, {3} Threads": (
        "Processor: {0} ({1}), AVX2/FMA: {2}, {3} threads"
    ),
    "Feinkern: {0}": "Fine kernel: {0}",
    "Gitter {0} x {1} x {2}, {3} lebende Knoten": "Grid {0} x {1} x {2}, {3} live nodes",
    "Abweichung zu Numba: {0} (float64), {1} (float32)": (
        "Deviation from Numba: {0} (float64), {1} (float32)"
    ),
    "Ergebnis: {0} | {1} | {2} Threads | C {3}x (float64), {4}x (float32)": (
        "Result: {0} | {1} | {2} threads | C {3}x (float64), {4}x (float32)"
    ),
    "Ergebnis: {0} | {1} | {2} Threads | {3}": "Result: {0} | {1} | {2} threads | {3}",
    "Wiederholungen müssen mindestens 1 sein, angegeben {0}.": (
        "Repetitions must be at least 1, given {0}."
    ),
    "Der C-Feinkern ist nicht geladen: {0}.": "The C fine kernel is not loaded: {0}.",
    "Der C-Feinkern rechnet in float64 oder float32, nicht in {0}.": (
        "The C fine kernel computes in float64 or float32, not in {0}."
    ),
    "Die Elementmatrix muss 24 x 24 sein, ist {0}.": (
        "The element matrix must be 24 x 24, it is {0}."
    ),
    "Feld {0}: verlangt zusammenhängend in {1}.": "Array {0}: must be contiguous {1}.",
    "eingestellt mit {0}=numba": "set with {0}=numba",
    "x, y und fm müssen {0} Werte haben (Gitter {1} x {2} x {3}).": (
        "x, y and fm must have {0} values (grid {1} x {2} x {3})."
    ),
    "Die Skalierung muss {0} Werte haben, hat {1}.": (
        "The scaling must have {0} values, it has {1}."
    ),
    "{0}={1} ist unbekannt; erlaubt sind {2} oder nicht gesetzt (automatisch).": (
        "{0}={1} is unknown; allowed are {2} or unset (automatic)."
    ),
    "{0}=c verlangt den C-Feinkern, er geht hier nicht: {1}.": (
        "{0}=c requires the C fine kernel, it does not work here: {1}."
    ),
    (
        "Der Checkpoint steht bei Iteration {0}, die Obergrenze ist {1}. Es ist "
        "nichts mehr zu rechnen -- setze die Obergrenze mit --iterationen höher; "
        "sie zählt vom Anfang, nicht ab hier."
    ): (
        "The checkpoint is at iteration {0}, the upper limit is {1}. There is "
        "nothing left to calculate -- set the upper limit higher with "
        "--iterationen; it counts from the start, not from here."
    ),
    "\nLauf, Iteration {0} bis höchstens {1}:": "\nRun, iteration {0} to at most {1}:",
    "\nLauf, höchstens {0} Iterationen:": "\nRun, at most {0} iterations:",
    (
        "  Die Festigkeitsbedingung war beim bestellten Volumen nicht "
        "einzuhalten (G = {0}, Grenze 1,0). Abgeliefert ist der Entwurf ohne Bedingung."
    ): (
        "  The strength constraint could not be met at the target volume (G = "
        "{0}, limit 1.0). The design without the constraint is delivered."
    ),
    "  b1n am Ende: V_dil {0} ohne, {1} mit Überhangfilter ({2}), V*_dil {3}": (
        "  b1n at the end: V_dil {0} without, {1} with overhang filter ({2}), V*_dil {3}"
    ),
    "  Auslastung {0} ({1}), Bereich {2} bis {3} über die drei Materialwerte": (
        "  Utilisation {0} ({1}), range {2} to {3} over the three material values"
    ),
    "  höchste Auslastung im Lastfall {0}, {1}: {2}": (
        "  highest utilisation in load case {0}, {1}: {2}"
    ),
    (
        "Stützen im Slicer einplanen: {0} Stelle(n) liegen außerhalb der "
        "Überhang- oder Brückenvorgaben. Orte stehen im Bericht."
    ): (
        "Plan supports in the slicer: {0} spot(s) lie outside the overhang or "
        "bridge requirements. Locations are in the report."
    ),
    (
        "{0} der geschnittenen Fläche ist dünner als die geforderten {1} mm ({2} "
        "Stellen in {3} Schichten) -- Einzelheiten im Bericht."
    ): (
        "{0} of the cut area is thinner than the required {1} mm ({2} spots in "
        "{3} layers) -- details in the report."
    ),
    (
        "{0} Streben unter Startinseln (Länge {1} bis {2} mm) in {3} Runden "
        "eingesetzt und insgesamt {4} Iterationen nachoptimiert; die Masse bleibt im Ziel."
    ): (
        "{0} struts under start islands (length {1} to {2} mm) inserted in {3} rounds "
        "and re-optimised for {4} iterations in total; the mass stays on target."
    ),
    ("\nStreben, Runde {0}: {1} Streben mit festem Kern, Nachoptimierung Iteration {2} bis {3}:"): (
        "\nStruts, round {0}: {1} struts with fixed core, re-optimisation iteration {2} to {3}:"
    ),
    (
        "Die Streben ({0} Zellen) brauchen zu viel Material: Für die übrigen "
        "Entwurfszellen bliebe ein Anteil von {1}. {2}"
    ): (
        "The struts ({0} cells) need too much material: the remaining design cells "
        "would keep a share of {1}. {2}"
    ),
    "Die Strebenmaske hat {0} Werte, das Gitter {1} Elemente.": (
        "The strut mask has {0} values, the grid has {1} elements."
    ),
    "  Streben nicht eingesetzt: {0}": "  Struts not inserted: {0}",
    (
        "Am fertigen Netz beginnen {0} Gebiete in der Luft (Startinseln, Höhe etwa "
        "{1} mm); sie brauchen eine Stütze im Slicer."
    ): (
        "On the finished mesh {0} regions start in mid-air (start islands, height about "
        "{1} mm); they need a support in the slicer."
    ),
    "    ohne Strebe ({0}) bei {1}, {2}, {3} mm": "    without strut ({0}) at {1}, {2}, {3} mm",
    "Davon {0} nach der letzten Runde ohne Nachoptimierung eingesetzt.": (
        "Of these, {0} inserted after the last round without re-optimisation."
    ),
    "  In geschützten Bohrungen (überbrückt der Slicer, ignoriert): {0}": (
        "  In protected holes (bridged by the slicer, ignored): {0}"
    ),
    "  Startinseln am Netz: {0}, davon mit Strebe {1}, für den Slicer {2}": (
        "  Start islands on the mesh: {0}, with strut {1}, for the slicer {2}"
    ),
    (
        "{0} Startinseln ohne Material darunter (oder mit einem leeren Bereich im "
        "Weg) brauchen eine Stütze im Slicer."
    ): (
        "{0} start islands without material below (or with an empty region in the "
        "way) need a support in the slicer."
    ),
    (
        "Der Überhangwinkel für die Streben muss zwischen 0 und 90 Grad liegen "
        "(ausschließlich), angegeben ist {0}."
    ): (
        "The overhang angle for the struts must lie between 0 and 90 degrees "
        "(exclusive) (received {0})."
    ),
    "Die Mindestdicke für die Streben muss positiv sein, angegeben ist {0}.": (
        "The minimum thickness for the struts must be positive (received {0})."
    ),
    (
        "Dazu {0} dünne Stellen an Anfangs- und Endkanten (erste Schichten einer "
        "Unterseite, letzte einer Oberseite; Hinweis, kein Mangel)."
    ): (
        "Also {0} thin spots at start and end edges (first layers of an underside, "
        "last layers of a top side; note, not a defect)."
    ),
    (
        "{0}: erste Schichten einer Unterseite unter dem Überhangwinkel oder letzte "
        "einer Oberseite, innerhalb d_min / tan(Winkel) breit; Hinweis, kein Mangel"
    ): (
        "{0}: first layers of an underside within the overhang angle or last layers "
        "of a top side, wide within d_min / tan(angle); note, not a defect"
    ),
    (
        "Der Winkel der Kantenregel muss zwischen 0 und 90 Grad liegen "
        "(ausschließlich), angegeben ist {0}."
    ): ("The angle of the edge rule must lie between 0 and 90 degrees (exclusive) (received {0})."),
    (
        "Zusätzlich {0} dünne Stellen in geschützten Zonen (von dir so gewählt, "
        "zählen nicht als Mangel)."
    ): (
        "In addition {0} thin spots in protected regions (chosen by you, they do "
        "not count as defects)."
    ),
    "Die Bauteillage '{0}' steht nicht in der Konfiguration. Angegeben sind: {1}.": (
        "The part orientation '{0}' is not in the configuration. Given are: {1}."
    ),
    "Die Spannung am Netz ließ sich nicht ablegen: {0}": (
        "The stress on the mesh could not be stored: {0}"
    ),
    (
        "Die Spannung am Original ließ sich am Netz nicht berechnen; die Ansicht "
        "„Spannung Original“ fehlt. Grund: {0}"
    ): (
        "The stress on the original could not be calculated on the mesh; the "
        "view “Stress original” is missing. Reason: {0}"
    ),
    "Das Spannungsbild konnte nicht berechnet werden: {0}": (
        "The stress image could not be calculated: {0}"
    ),
    "  Spannungsbild nicht berechnet: {0}": "  Stress image not calculated: {0}",
    "Die Abdeckung von Lager und Kraft ließ sich nicht berechnen: {0}": (
        "The coverage of fixture and force could not be calculated: {0}"
    ),
    (
        "Die Festigkeitsprüfung ist gescheitert; das Ergebnis ist weder als "
        "haltend noch als nicht haltend nachgewiesen. Grund: {0}"
    ): (
        "The strength check failed; the result is proven neither as holding nor "
        "as not holding. Reason: {0}"
    ),
    "  Auslastung des vollen Entwurfsraums: {0} (zum Vergleich: {1} nach der Optimierung)": (
        "  Utilisation of the full design space: {0} (for comparison: {1} after the optimisation)"
    ),
    (
        "  Vorschlag: {0} % Gewichtsreduktion statt der bestellten {1} %. Das "
        "Ziel der Konfiguration bleibt unverändert."
    ): (
        "  Suggestion: {0} % weight reduction instead of the ordered {1} %. The "
        "target of the configuration stays unchanged."
    ),
    (
        "Der Nachweis am fertigen Netz liegt in der Auslastung {0} über dem "
        "Voxelmodell ({1} gegen {2}). {3}"
    ): (
        "The verification on the finished mesh is {0} above the voxel model in "
        "utilisation ({1} against {2}). {3}"
    ),
    "Dazu {0} Überhänge, die schon das Originalteil hat (Hinweis, kein Mangel).": (
        "In addition {0} overhangs that the original part already has (note, not a defect)."
    ),
    (
        "Überhänge, die das Bauteil in dieser Lage vorgibt; Hinweis, kein Mangel. Höhen in mm: {0}"
    ): "overhangs given by the part in this orientation; note, not a defect. Heights in mm: {0}",
    "Die Netzprüfung beanstandet {0} Stelle(n) -- Einzelheiten im Bericht.": (
        "The mesh check reports {0} spot(s) -- details in the report."
    ),
    (
        "Die geschützten Bereiche konnten nicht als exakte CAD-Körper eingesetzt "
        "werden; sie kommen aus den Voxeln zurück. Grund: {0}"
    ): (
        "The protected regions could not be inserted as exact CAD bodies; they "
        "come back from the voxels. Reason: {0}"
    ),
    "  Auslastung 'vorher' nicht bestimmbar: {0}": (
        "  Utilisation 'before' cannot be determined: {0}"
    ),
    (
        "Der Nachweis am fertigen Netz ergibt eine Auslastung von {0}. **Ein "
        "Vergleich mit dem Voxelmodell ist nicht möglich**, weil dessen "
        "Festigkeitsprüfung keinen Wert geliefert hat. {1}"
    ): (
        "The verification on the finished mesh gives a utilisation of {0}. **A "
        "comparison with the voxel model is not possible**, because its strength "
        "check delivered no value. {1}"
    ),
    "Auslastung {0} über der Grenze 1,0": "utilisation {0} above the limit 1.0",
    # Wortlaut bis 02.12.2026: Alte Läufe tragen ihn in `status.json`.
    "{0}% der geschnittenen Fläche ist zu dünn ({1} Stellen)": (
        "{0}% of the cut area is too thin ({1} places)"
    ),
    "{0} Stellen, zusammen {1} mm2 zu dünn": "{0} places, {1} mm2 in total too thin",
    (
        "Auslastung {0} über der Grenze 1,0. Die Auswertevorschrift am Netz ist "
        "nicht geeicht -- siehe Bericht."
    ): (
        "Utilisation {0} above the limit 1.0. The evaluation rule on the mesh is "
        "not calibrated -- see report."
    ),
    "mittleres Defizit² höchstens {0}": "mean deficit² at most {0}",
    # report (27.11.2026)
    "Das Dichtefeld hat {0} Werte, das Gitter {1} Elemente.": (
        "The density field has {0} values, the grid {1} elements."
    ),
    "Die Datei '{0}' ist nicht vorhanden.": "The file '{0}' does not exist.",
    "Die Konfigurationsdatei '{0}' ist nicht vorhanden.": (
        "The configuration file '{0}' does not exist."
    ),
    "In '{0}' fehlen die Angaben {1}. Stammt die Datei aus diesem Programm?": (
        "The entries {1} are missing in '{0}'. Does the file come from this program?"
    ),
    "Am Zielpfad '{0}' im Ergebnisordner liegt schon eine andere Datei.": (
        "There is already another file at the target path '{0}' in the result folder."
    ),
    (
        "Die Markerdatei '{0}' kann nicht an ihrem Pfad in den Ergebnisordner "
        "kopiert werden. {1} Sie liegt zur Dokumentation unter '{2}/{3}'; die "
        "Kopie der Konfiguration verweist aber weiter auf den ursprünglichen "
        "Pfad und ist deshalb nicht allein lauffähig."
    ): (
        "The marker file '{0}' cannot be copied to its path in the result "
        "folder. {1} It is stored for documentation under '{2}/{3}'; but the "
        "copy of the configuration still refers to the original path and is "
        "therefore not runnable on its own."
    ),
    "Zeile {0} von '{1}' ist kein gültiges JSON: {2}": "Line {0} of '{1}' is not valid JSON: {2}",
    "Die Markerdatei '{0}' ist nicht vorhanden.": "The marker file '{0}' does not exist.",
    (
        "**{0}.** Das sagt, was die Prüfungen dieses Programms gefunden haben -- "
        "nicht, ob das Bauteil hält. Die Modellannahmen weiter unten gelten für "
        "jede Zahl in diesem Bericht."
    ): (
        "**{0}.** This says what the checks of this program found -- not whether "
        "the part holds. The model assumptions further below apply to every "
        "number in this report."
    ),
    "{0} -- es wurde kein fertiges Netz geprüft.": "{0} -- no finished mesh was checked.",
    "{0} -- es wurde keine Abdeckung berechnet.": "{0} -- no coverage was calculated.",
    "{0} von {1} Knoten": "{0} of {1} nodes",
    "{0} -- es wurde kein Nachweis übergeben.": "{0} -- no verification result was provided.",
    (
        "Nicht gerechnet: {0} Geprüft ist damit nur das Voxelmodell, mit "
        "demselben Verfahren, mit dem optimiert wurde."
    ): (
        "Not calculated: {0} Only the voxel model is checked, with the same "
        "method that was used for the optimisation."
    ),
    "{0} -- die Vergleichswerte des vollständig gefüllten Entwurfsraums wurden nicht übergeben.": (
        "{0} -- the comparison values of the completely filled design space are unavailable."
    ),
    "{0} -- kein Urteil übergeben": "{0} -- no overall assessment is available",
    "{0} -- kein Befund übergeben": "{0} -- no result is available",
    "Die Schnellanalyse konnte nicht gelesen werden: {0}": (
        "The quick analysis could not be read: {0}"
    ),
    "{0} -- keine Konstanten übergeben": "{0} -- no constants were provided",
    "{0} -- keine Messung am Netz übergeben": "{0} -- no mesh measurement is available",
    "{0} -- keine Netzprüfung übergeben": "{0} -- no mesh check result is available",
    (
        "Die Festigkeitsprüfung ist **gescheitert**, der Lauf selbst ist in "
        "Ordnung. Grund: {0} -- Ob das Ergebnis hält, ist damit **unbekannt**; "
        "es ist nicht geprüft und nicht widerlegt."
    ): (
        "The strength check **failed**, the run itself is fine. Reason: {0} -- "
        "Whether the result holds is therefore **unknown**; it is neither "
        "checked nor refuted."
    ),
    (
        "{0} gegen das **binarisierte** Voxelmodell -- dieselbe Geometrie, "
        "andere Diskretisierung; positiv heißt weicher"
    ): (
        "{0} against the **binarised** voxel model -- the same geometry, a "
        "different discretisation; positive means softer"
    ),
    "{0} gegen das Voxelmodell; **entschieden wird am Netz** -- das ist, was gefertigt wird": (
        "{0} against the voxel model; **the decision is made on the mesh** -- "
        "that is what is manufactured"
    ),
    "{0} Freiheitsgrade, Elementgröße {1}, {2}": "{0} degrees of freedom, element size {1}, {2}",
    (
        "Der Werkstoff bringt den Faktor {0} schon in der Auslastung mit; er "
        "wird nicht noch einmal aufgeschlagen."
    ): ("The material already brings the factor {0} into the utilisation; it is not added again."),
    "{0} -- keine Festigkeitsprüfung übergeben": "{0} -- no strength check result is available",
    (
        "Der Lauf mit Festigkeitsbedingung wurde verworfen (G = {0} bei einer "
        "Grenze von 1,0): Beim bestellten Volumen war die Bedingung nicht "
        "einzuhalten. Abgeliefert ist ein Entwurf ohne Bedingung; die "
        "vorgeschlagene Reduktion steht im Abschnitt Festigkeit."
    ): (
        "The run with strength constraint was discarded (G = {0} with a limit of "
        "1.0): at the target volume the constraint could not be met. A design "
        "without the constraint is delivered; the suggested reduction is in the "
        "Strength section."
    ),
    "Iteration {0}, zurückgenommen in Iteration {1}": "iteration {0}, withdrawn in iteration {1}",
    (
        "Die Netzprüfung beanstandet {0} Stelle(n): {1}. Das Bauteil braucht "
        "dort Stützmaterial, oder es wird anders herum gedruckt."
    ): (
        "The mesh check reports {0} spot(s): {1}. The part needs support "
        "material there, or it is printed the other way round."
    ),
    (
        "Die Festigkeitsbedingung war beim bestellten Volumen nicht einzuhalten "
        "(G = {0}, Grenze 1,0). Der Entwurf eines solchen Laufs ist unbrauchbar "
        "-- gemessen bis zum Zehnfachen der Auslastung --, deshalb wurde einmal "
        "ohne Bedingung nachgerechnet und dieser Entwurf abgeliefert."
    ): (
        "The strength constraint could not be met at the target volume (G = "
        "{0}, limit 1.0). The design of such a run is unusable -- measured up to "
        "ten times the utilisation --, therefore it was recalculated once "
        "without the constraint and this design was delivered."
    ),
    "{0} von {1} geschnitten": "{0} of {1} cut",
    "über die morphologische Öffnung in {0} Schichten; die Anzahl hängt an der Schichthöhe": (
        "via the morphological opening in {0} layers; the number depends on the layer height"
    ),
    "{0} lagen in der Lasteinleitungszone oder in einer geschützten Zone": (
        "{0} lay in the load introduction zone or in a protected region"
    ),
    "{0} in geschützten Zonen (vom Nutzer gewählt); zählen nicht als Mangel": (
        "{0} in protected regions (chosen by the user); they do not count as defects"
    ),
    # strength (27.11.2026)
    (
        "Höchster geglätteter Wert {0} in Element {1} bei ({2}, {3}, {4}) mm; "
        "bewertet wurden {5} Elemente, {6} lagen in der Lasteinleitungszone"
    ): (
        "Highest smoothed value {0} in element {1} at ({2}, {3}, {4}) mm; {5} "
        "elements were evaluated, {6} lay in the load introduction zone"
    ),
    "Die Zahl der Lagen darf nicht negativ sein, angegeben ist {0}.": (
        "The number of layers must not be negative (received {0})."
    ),
    "Knotennummern liegen außerhalb des Gitters (größte {0} bei {1} Knoten).": (
        "Node numbers lie outside the grid (largest {0} with {1} nodes)."
    ),
    "Die Werte müssen die Form ({0},) haben, angegeben ist {1}.": (
        "The values must have the shape ({0},) (received {1})."
    ),
    "Die Materialmaske muss die Form ({0},) haben, angegeben ist {1}.": (
        "The material mask must have the shape ({0},) (received {1})."
    ),
    "Die Ausnahmemaske muss die Form ({0},) haben, angegeben ist {1}.": (
        "The exclusion mask must have the shape ({0},) (received {1})."
    ),
    "Der Exponent P muss eine ganze Zahl von mindestens 2 sein (Konzept: 8), angegeben ist {0}.": (
        "The exponent P must be an integer of at least 2 (concept: 8) (received {0})."
    ),
    "Die Dämpfung muss zwischen 0 und 1 liegen (Konzept: 0,5), angegeben ist {0}.": (
        "The damping must lie between 0 and 1 (concept: 0.5) (received {0})."
    ),
    "Die Spannungen brauchen die Form (n, 6), angegeben ist {0}.": (
        "The stresses need the shape (n, 6) (received {0})."
    ),
    "Der eps-Anteil muss zwischen 0 und 1 liegen (Konzept: 1e-3), angegeben ist {0}.": (
        "The eps share must lie between 0 and 1 (concept: 1e-3) (received {0})."
    ),
    "Das Quantil muss in (0, 1] liegen, angegeben ist {0}.": (
        "The quantile must lie in (0, 1] (received {0})."
    ),
    "Die Zahl der Nachbarn muss positiv sein, angegeben ist {0}.": (
        "The number of neighbours must be positive (received {0})."
    ),
    "Die Spannungsdatei am Netz '{0}' gibt es nicht.": (
        "The stress file on the mesh '{0}' does not exist."
    ),
    "Die Spannungsdatei am Netz '{0}' enthält kein Feld.": (
        "The stress file on the mesh '{0}' contains no field."
    ),
    "Unbekannte Seite '{0}'; möglich sind {1}.": "Unknown side '{0}'; available options: {1}.",
    "Für die Seite '{0}' gibt es kein Spannungsfeld am Netz.": (
        "There is no stress field on the mesh for the side '{0}'."
    ),
    "Die Spannungsdatei am Netz '{0}' ist nicht lesbar: {1}": (
        "The stress file on the mesh '{0}' cannot be read: {1}"
    ),
    "Die Schwelle muss zwischen 0 und 1 liegen, angegeben ist {0}.": (
        "The threshold must lie between 0 and 1 (received {0})."
    ),
    "Nach der Binarisierung bei {0} ist kein Material übrig. Da ist nichts zu prüfen.": (
        "After binarisation at {0} no material is left. There is nothing to check."
    ),
    "Die Stufe muss eine von {0} sein, angegeben ist '{1}'.": (
        "The stage must be one of {0}, given is '{1}'."
    ),
    "Die Stufe '{0}' wurde nicht gerechnet, nur {1}.": (
        "The stage '{0}' was not computed, only {1}."
    ),
    "Die Stufen müssen aus {0} sein und '{1}' enthalten, angegeben ist {2}.": (
        "The stages must be from {0} and include '{1}', given is {2}."
    ),
    (
        "Die Festigkeit ist überschritten: Auslastung {0} im Lastfall {1} bei "
        "({2}, {3}, {4}) mm, führende Mode {5}. Die Grenze ist 1,0 "
        "(Sicherheitsfaktor bereits eingerechnet)."
    ): (
        "The strength is exceeded: utilisation {0} in load case {1} at ({2}, "
        "{3}, {4}) mm, governing failure mode {5}. The limit is 1.0 (safety factor "
        "already included)."
    ),
    (
        "Mit dem niedrigen Materialwert liegt die Auslastung bei {0} und damit "
        "über der Grenze; mit dem mittleren hält sie. Entschieden wird nach dem "
        "Konzept mit dem mittleren Wert -- die Streuung des Werkstoffs ist hier "
        "aber entscheidend, und die Festigkeitswerte sollten gemessen sein."
    ): (
        "With the low material value the utilisation is {0} and thus above the "
        "limit; with the middle one it holds. According to the concept the "
        "decision is made with the middle value -- but the scatter of the "
        "material is decisive here, and the strength values should be measured."
    ),
    (
        "In einer geschützten Zone liegt die Auslastung bei {0} (Lastfall {1}). "
        "Das löst keine Nachbesserung aus -- geschützte Zonen sind eine Vorgabe, "
        "und die Spannung dort hängt an der Lasteinleitung. Ein Hinweis ist es "
        "trotzdem: Die Wandung könnte zu dünn sein."
    ): (
        "In a protected region the utilisation is {0} (load case {1}). This "
        "triggers no rework -- protected regions are a given, and the stress there "
        "depends on the load introduction. It is still a hint: the wall could be too thin."
    ),
    "`nur` muss eines von {0} sein, angegeben ist '{1}'.": (
        "`nur` must be one of {0}, given is '{1}'."
    ),
    (
        "Es gibt {0} Lastfälle, aber {1} Bedingungen -- je Lastfall gehört genau "
        "eine dazu, weil jede ihre eigene Normierung trägt."
    ): (
        "There are {0} load cases, but {1} constraints -- exactly one belongs to "
        "each load case, because each carries its own normalisation."
    ),
    "Es gibt {0} Lastfälle, aber {1} Volumenlasten.": (
        "There are {0} load cases, but {1} body loads."
    ),
    "Es gibt {0} Lastfälle, aber {1} Lösungen.": "There are {0} load cases, but {1} solutions.",
    (
        "Der Spannungsexponent q muss zwischen 0 und {0} liegen (Konzept: q < p, "
        "Startwert 0,5), angegeben ist {1}."
    ): (
        "The stress exponent q must lie between 0 and {0} (concept: q < p, "
        "starting value 0.5) (received {1})."
    ),
    "Die Dichte muss zwischen 0 und 1 liegen, angegeben ist {0} bis {1}.": (
        "The density must lie between 0 and 1, given is {0} to {1}."
    ),
    "Die Spannungen brauchen sechs Spalten, angegeben ist die Form {0}.": (
        "The stresses need six columns, given is the shape {0}."
    ),
    "Die Spannungsdatei '{0}' gibt es nicht.": "The stress file '{0}' does not exist.",
    "Die Spannungsdatei '{0}' ist nicht lesbar: {1}": "The stress file '{0}' cannot be read: {1}",
    (
        "Mit dem mittleren Materialwert hält es ({0}), mit dem niedrigen nicht "
        "mehr ({1}). Ob das Bauteil hält, entscheidet damit die Streuung des "
        "Werkstoffs -- nicht die Rechnung."
    ): (
        "With the middle material value it holds ({0}), with the low one no "
        "longer ({1}). Whether the part holds is therefore decided by the "
        "scatter of the material -- not by the calculation."
    ),
    "Die Auslastung {0} liegt über der Grenze 1,0, entschieden mit dem mittleren Materialwert.": (
        "The utilisation {0} is above the limit 1.0, decided with the middle material value."
    ),
    "Die Auslastung {0} liegt unter der Grenze 1,0.": "The utilisation {0} is below the limit 1.0.",
    (
        "Auch mit dem niedrigen Materialwert bleibt die Auslastung bei {0} unter "
        "der Grenze 1,0. Die Streuung trägt das Urteil damit nicht."
    ): (
        "Even with the low material value the utilisation stays at {0}, below "
        "the limit 1.0. The scatter therefore does not carry the verdict."
    ),
    "Unbekannte datenqualitaet {0}. Erlaubt sind 1 (angesetzt), 2 (abgeleitet) und 3 (gemessen).": (
        "Unknown datenqualitaet {0}. Allowed are 1 (assumed), 2 (derived) and 3 (measured)."
    ),
    "Im Lastfall {0} haben {1} von {2} Lastknoten keinen Kontakt zu einem Materialelement": (
        "In load case {0}, {1} of {2} load nodes have no contact with a material element"
    ),
    (
        "{0} und es liegt kein tragendes Material in Reichweite ({1} "
        "Elementkanten). Bitte die Lastauswahl und die geschützte Zone an der "
        "Lasteinleitung prüfen."
    ): (
        "{0} and there is no load-bearing material within reach ({1} element "
        "edges). Please check the load selection and the protected region at the "
        "load introduction."
    ),
    (
        "{0}. Kraft und Moment lassen sich auf dem tragenden Material in "
        "Reichweite nicht erhalten (Moment ohne Hebelarm). Bitte die Lastauswahl prüfen."
    ): (
        "{0}. Force and moment cannot be preserved on the load-bearing material "
        "within reach (moment without lever arm). Please check the load selection."
    ),
    (
        "Im Lastfall {0} haben {1} von {2} Lastknoten keinen Kontakt zu einem "
        "Materialelement. Bitte die Lastauswahl und die geschützte Zone an der "
        "Lasteinleitung prüfen."
    ): (
        "In load case {0}, {1} of {2} load nodes have no contact with a material "
        "element. Please check the load selection and the protected region at the "
        "load introduction."
    ),
    (
        "Lastfall {0} greift an einem losen Teil an, das nicht am Lager hängt. "
        "Bitte den Lastweg zum Lager prüfen."
    ): (
        "Load case {0} acts on a loose part that is not attached to the fixture. "
        "Please check the load path to the fixture."
    ),
    # postprocess (27.11.2026)
    (
        "{0} '{1}': Nur {2} der Angriffsknoten ({3} von {4}) hängen im Ergebnis "
        "an Material. Die Fläche liegt zum Teil frei -- ein geschützter Bereich "
        "um sie hält sie."
    ): (
        "{0} '{1}': only {2} of the load nodes ({3} of {4}) are attached to "
        "material in the result. The face is partly exposed -- a protected "
        "region around it holds it."
    ),
    (
        "{0} ist nicht wasserdicht. Eine boolesche Rechnung darauf liefert kein "
        "verlässliches Ergebnis -- sie wird deshalb gar nicht erst versucht."
    ): (
        "{0} is not watertight. A boolean operation on it gives no reliable "
        "result -- it is therefore not even attempted."
    ),
    (
        "Für {0} wird eine boolesche Maschine gebraucht, es ist aber keine "
        "verfügbar. Erwartet wird manifold3d; prüfe die Umgebung mit 'python "
        "spikes/umgebung_pruefen.py'."
    ): (
        "{0} needs a boolean engine, but none is available. manifold3d is "
        "expected; check the environment with 'python spikes/umgebung_pruefen.py'."
    ),
    (
        "Der Bereich '{0}' hat die Auswahlart '{1}'. Ein exakter CAD-Körper "
        "entsteht nur aus einem Hohlzylinder, einem Hohlkegel, einer Vertiefung oder einem Quader."
    ): (
        "The region '{0}' has the selection type '{1}'. An exact CAD body is "
        "only made from a hollow cylinder, a hollow cone, a recess or a box."
    ),
    "das Volumen {0} mm^3 liegt unter {1} des erwarteten {2} mm^3": (
        "the volume {0} mm^3 is below {1} of the expected {2} mm^3"
    ),
    "das Volumen {0} mm^3 liegt über {1} des erwarteten {2} mm^3": (
        "the volume {0} mm^3 is above {1} of the expected {2} mm^3"
    ),
    "Der Bereich '{0}' ist zu dünn für die Einrückung von {1} mm (Kanten {2} mm).": (
        "The region '{0}' is too thin for the inset of {1} mm (edges {2} mm)."
    ),
    "OpenCASCADE kann '{0}' nicht lesen.": "OpenCASCADE cannot read '{0}'.",
    "OpenCASCADE konnte '{0}' nicht schreiben.": "OpenCASCADE could not write '{0}'.",
    "  exakter Körper '{0}': {1} mm^3": "  exact body '{0}': {1} mm^3",
    "  Netz vereinfacht: {0} auf {1} Dreiecke, größte Abweichung {2} mm ({3} s)": (
        "  Mesh simplified: {0} to {1} triangles, largest deviation {2} mm ({3} s)"
    ),
    "  Ebenen: {0} Gebiete mit {1} Dreiecken werden je eine Fläche ({2} s)": (
        "  Planes: {0} regions with {1} triangles each become one face ({2} s)"
    ),
    "  facettierter Körper{0}{1} ({2} s)": "  faceted body{0}{1} ({2} s)",
    "  Vereinigen und Schneiden ({0} s)": "  Union and cut ({0} s)",
    "  Ergebnis abgelehnt: {0}; noch ein Versuch ...": (
        "  Result rejected: {0}; one more attempt ..."
    ),
    (
        "Aus dem Netz und den exakten Bereichen entstand kein gültiger "
        "STEP-Körper (zuletzt: {0}); das STL (ergebnis.stl) ist davon nicht betroffen."
    ): (
        "No valid STEP body was created from the mesh and the exact regions "
        "(last: {0}); the STL (ergebnis.stl) is not affected by this."
    ),
    "Der Bereich '{0}' ist zu dünn für die Einrückung von {1} mm (Wand {2} mm, Länge {3} mm).": (
        "The region '{0}' is too thin for the inset of {1} mm (wall {2} mm, length {3} mm)."
    ),
    (
        "Der geschützte Bereich '{0}' trifft den CAD-Körper nicht; er bleibt im "
        "Ergebnis ohne exakten Körper."
    ): (
        "The protected region '{0}' does not hit the CAD body; it stays in the "
        "result without an exact body."
    ),
    "  '{0}' trifft den CAD-Körper nicht, übersprungen.": (
        "  '{0}' does not hit the CAD body, skipped."
    ),
    (
        "{0} lose Splitter unter {1} mm^3 (vier Voxelvolumina) wurden aus dem "
        "Netz entfernt, zusammen {2} mm^3 von {3} mm^3 ({4} %). Sie hingen "
        "nirgends am Bauteil und trugen nichts; meist ist eine sehr dünne Rippe "
        "beim Glätten zerrissen."
    ): (
        "{0} loose fragments below {1} mm^3 (four voxel volumes) were removed "
        "from the mesh, together {2} mm^3 of {3} mm^3 ({4} %). They were not "
        "attached to the part anywhere and carried nothing; usually a very thin "
        "rib tore during smoothing."
    ),
    (
        "{0} Elemente eines geschlossenen Hohlraums wurden aufgefüllt: Ein "
        "Hohlraum im Druckteil lässt sich nicht stützen."
    ): (
        "{0} elements of a closed void were filled: a void in the printed part cannot be supported."
    ),
    "  Schwelle {0} für {1} mm^3 Zielvolumen": "  Threshold {0} for {1} mm^3 target volume",
    (
        "Die Schwelle ließ sich nicht auf das Zielvolumen einstellen; gerechnet "
        "wurde mit {0}. Die Masse des Netzes weicht deshalb von der Zielmasse "
        "ab. Grund: {1}"
    ): (
        "The threshold could not be set to the target volume; {0} was used. The "
        "mass of the mesh therefore deviates from the target mass. Reason: {1}"
    ),
    "  Schwellenkorrektur gescheitert, weiter mit {0}: {1}": (
        "  Threshold correction failed, continuing with {0}: {1}"
    ),
    "  Nachgestellt auf das fertige Netz: Schwelle {0}, Netzvolumen {1} mm^3 ({2} %)": (
        "  Readjusted to the finished mesh: threshold {0}, mesh volume {1} mm^3 ({2} %)"
    ),
    "  {0} Nahtrest(e) ohne Dicke aus dem Wiedereinsetzen entfernt": (
        "  {0} seam residue(s) without thickness removed from the reinsertion"
    ),
    (
        "Die CAD-Geometrie ließ sich nicht wieder einsetzen; das STL stammt aus "
        "dem geglätteten Voxelmodell, Bohrungen und Außenkanten können "
        "abweichen. Grund: {0}"
    ): (
        "The CAD geometry could not be inserted again; the STL comes from the "
        "smoothed voxel model, holes and outer edges can deviate. Reason: {0}"
    ),
    "  Nachstellen auf das fertige Netz nicht möglich: {0}": (
        "  Readjusting to the finished mesh not possible: {0}"
    ),
    "Das Dichtefeld hat die Form {0}, erwartet wird {1}.": (
        "The density field has the shape {0}, {1} is expected."
    ),
    (
        "Die Bettebene {0} mm liegt nicht unter dem Bauteil, dessen Oberkante "
        "bei {1} mm liegt. Abgeschnitten bliebe nichts übrig."
    ): (
        "The bed plane {0} mm does not lie below the part, whose top edge is at "
        "{1} mm. After cutting nothing would remain."
    ),
    (
        "Das Abschneiden an der Bettebene {0} mm hat kein Netz übrig gelassen. "
        "Prüfe Dichtefeld und Schwelle."
    ): ("Cutting at the bed plane {0} mm left no mesh. Check the density field and threshold."),
    (
        "Das Netz ist nach dem Abschneiden an der Bettebene {0} mm nicht "
        "geschlossen. Ohne geschlossenes Netz sind Volumen und Fertigungsausgabe "
        "nicht brauchbar."
    ): (
        "The mesh is not closed after cutting at the bed plane {0} mm. Without a "
        "closed mesh, volume and manufacturing output are not usable."
    ),
    "Die Zahl der Glättungsschritte darf nicht negativ sein, angegeben ist {0}.": (
        "The number of smoothing steps must not be negative (received {0})."
    ),
    (
        "Bei der Schwelle {0} bleibt kein Material übrig. Prüfe das Ergebnis der "
        "Optimierung und die Zielmasse."
    ): (
        "At the threshold {0} no material is left. Check the result of the "
        "optimisation and the target mass."
    ),
    "Das Zielvolumen muss positiv sein, angegeben ist {0}.": (
        "The target volume must be positive (received {0})."
    ),
    (
        "Das Dichtefeld hat nur Werte bis {0}; dazwischen lässt sich keine "
        "Schwelle suchen. Das deutet auf einen Lauf hin, der kaum Material gesetzt hat."
    ): (
        "The density field only has values up to {0}; no threshold can be "
        "searched in between. This points to a run that set hardly any material."
    ),
    (
        "Das Zielvolumen {0} mm^3 ist nicht erreichbar: Selbst bei der "
        "niedrigsten Schwelle hat das Netz nur {1} mm^3. Prüfe die "
        "Gewichtsreduktion und die Größe des Entwurfsraums."
    ): (
        "The target volume {0} mm^3 cannot be reached: even at the lowest "
        "threshold the mesh has only {1} mm^3. Check the weight reduction and "
        "the size of the design space."
    ),
    (
        "Das Zielvolumen {0} mm^3 ist nicht erreichbar: Selbst bei der höchsten "
        "brauchbaren Schwelle ({1}) hat das Netz noch {2} mm^3. Das deutet auf "
        "feste Zonen hin, die mehr Material binden als das Ziel vorsieht."
    ): (
        "The target volume {0} mm^3 cannot be reached: even at the highest "
        "usable threshold ({1}) the mesh still has {2} mm^3. This points to "
        "fixed zones that bind more material than the target provides."
    ),
    "Die Grenze für Splitter muss >= 0 sein, ist aber {0}.": (
        "The limit for fragments must be >= 0, but is {0}."
    ),
    (
        "Das Netz besteht aus {0} losen Teilen. Ein druckbares Bauteil ist "
        "zusammenhängend. Hängt an einem losen Teil weder Lager noch Last, deutet das "
        "auf eine zu hohe Gewichtsreduktion hin."
    ): (
        "The mesh consists of {0} loose parts. A printable part is connected. If a loose "
        "part carries neither a fixture nor a load, that points to too high a weight reduction."
    ),
    (
        "Ein loses Teil ({0} mm^3) enthält {1}. Es ist nicht mit dem Bauteil verbunden. "
        "Weniger Gewichtsreduktion oder eine kleinere Voxelkante kann die Verbindung erhalten."
    ): (
        "A loose piece ({0} mm^3) contains {1}. It is not connected to the part. Less weight "
        "reduction or a smaller voxel size can keep the connection."
    ),
    (
        "Bei diesen Kräften nicht gebraucht und deshalb weggelassen: {0} ({1} mm^3). Das "
        "Programm rechnet ein festes Lager wie angeklebt. Kann sich das Bauteil in Wirklichkeit "
        "um eine einzelne Schraube drehen, wird das Lager doch gebraucht: Dann eine Kraft "
        "anlegen, die das Bauteil dreht."
    ): (
        "Not needed under these forces and therefore left out: {0} ({1} mm^3). The program "
        "treats a fixed fixture as if it were glued. If the real part can turn about a single "
        "screw, the fixture is needed after all: then apply a force that turns the part."
    ),
    (
        "Lose Stücke einer Lagerfläche tragen bei diesen Kräften nichts und wurden weggelassen "
        "({0} mm^3). Das Programm rechnet ein festes Lager wie angeklebt. Kann sich das Bauteil "
        "in Wirklichkeit um eine einzelne Schraube drehen, wird das Lager doch gebraucht: Dann "
        "eine Kraft anlegen, die das Bauteil dreht."
    ): (
        "Loose pieces of a fixture face carry nothing under these forces and were left out "
        "({0} mm^3). The program treats a fixed fixture as if it were glued. If the real part "
        "can turn about a single screw, the fixture is needed after all: then apply a force "
        "that turns the part."
    ),
    (
        "Das Bauteil enthält {0} geschlossene Hohlräume mit zusammen {1} mm^3. "
        "Eingeschlossene Überhänge lassen sich nicht stützen."
    ): (
        "The part contains {0} closed voids with a total of {1} mm^3. Enclosed "
        "overhangs cannot be supported."
    ),
    "Die größte zulässige Abweichung muss ab 0 mm sein, angegeben ist {0}.": (
        "The largest allowed deviation must be 0 mm or more (received {0})."
    ),
    # validation (27.11.2026)
    (
        "{0} '{1}' liegt {2} mm vom fertigen Netz entfernt (Grenze {3} mm). Das "
        "fertige Bauteil reicht dort nicht hin: Die Binarisierung hat das graue "
        "Material an der Einleitung weggeschnitten, die Glättung die Fläche "
        "weiter eingezogen. **Die Rechnung gilt damit für ein anderes Bauteil "
        "als das fertige.** {4}"
    ): (
        "{0} '{1}' lies {2} mm from the finished mesh (limit {3} mm). The "
        "finished part does not reach there: the binarisation cut away the grey "
        "material at the introduction, the smoothing drew the face in further. "
        "**The calculation therefore applies to a different part than the "
        "finished one.** {4}"
    ),
    "{0} (CG mit AMG, {1} Iterationen, Restresiduum {2})": (
        "{0} (CG with AMG, {1} iterations, residual {2})"
    ),
    "Die Voxelkante muss positiv und endlich sein, angegeben ist {0} mm.": (
        "The voxel size must be positive and finite (received {0} mm)."
    ),
    (
        "Nachgiebigkeit {0} N*mm {1}; Auslastung {2} {3}; {4} Tetraeder, {5} "
        "Freiheitsgrade, {6} s; Löser {7}"
    ): (
        "Compliance {0} N*mm {1}; utilisation {2} {3}; {4} tetrahedra, {5} "
        "degrees of freedom, {6} s; solver {7}"
    ),
    "'{0}' enthält kein Dreiecksnetz.": "'{0}' contains no triangle mesh.",
    "{0} relativ (echtes Residuum höchstens {1})": "{0} relative (true residual at most {1})",
    (
        "ITERATIV_TOLERANZ: CG mit p-Mehrgitter (quadratische auf lineare "
        "Ansätze, darunter AMG aus pyamg, smoothed aggregation mit "
        "Starrkörpermoden als Nahnullraum, Keim {0}) bricht "
        "ab, wenn das Residuum so weit unter der Last liegt; gilt, wenn ohne "
        "PARDISO iterativ gerechnet wird."
    ): (
        "ITERATIV_TOLERANZ: CG with p-multigrid (quadratic to linear shape "
        "functions, below that AMG from pyamg, smoothed aggregation with rigid "
        "body modes as near null space, seed {0}) "
        "stops when the residual is this far below the load; applies when "
        "calculating iteratively without PARDISO."
    ),
    "fTetWild ist nicht benutzbar ({0})": "fTetWild is not usable ({0})",
    (
        "Die Übertragung des p-Mehrgitters muss {0} Zeilen und weniger Spalten als Zeilen "
        "haben, angegeben ist {1}."
    ): "The p-multigrid transfer must have {0} rows and fewer columns than rows; {1} was given.",
    "Die Drehung braucht je Punkt ein 3x3-System: {0} Punkte, Systeme der Form {1}.": (
        "The rotation needs one 3x3 system per point: {0} points, systems of shape {1}."
    ),
    "  Lastfall {0}: Löser {1}{2}": "  Load case {0}: solver {1}{2}",
    (
        "Das Lager '{0}' trifft das fertige Netz nicht: Kein Knoten liegt näher "
        "als {1} mm (Toleranz) an der Auswahl. {2}"
    ): (
        "The fixture '{0}' does not hit the finished mesh: no node lies closer "
        "than {1} mm (tolerance) to the selection. {2}"
    ),
    (
        "Das Lager '{0}' trifft keine Randfläche des fertigen Netzes: Kein "
        "Mittelpunkt einer Randfacette liegt näher als {1} mm (Toleranz) an der "
        "Auswahl. Entweder liegt die Auswahl im Inneren des Bauteils, oder die "
        "Haut weicht dort weiter von ihr ab als die Toleranz (Hautfehler, zu "
        "grobe Facettierung). Im zweiten Fall: {2}"
    ): (
        "The fixture '{0}' hits no boundary face of the finished mesh: no centre "
        "of a boundary facet lies closer than {1} mm (tolerance) to the "
        "selection. Either the selection lies inside the part, or the skin "
        "deviates from it further than the tolerance there (skin error, too "
        "coarse faceting). In the second case: {2}"
    ),
    (
        "Die Kraft '{0}' trifft das fertige Netz nicht: Kein Knoten liegt näher "
        "als {1} mm (Toleranz) an der Auswahl. {2}"
    ): (
        "The force '{0}' does not hit the finished mesh: no node lies closer "
        "than {1} mm (tolerance) to the selection. {2}"
    ),
    (
        "Die Kraft '{0}' trifft keine Randfläche des fertigen Netzes: Kein "
        "Mittelpunkt einer Randfacette liegt näher als {1} mm (Toleranz) an der "
        "Auswahl. Eine Flächenlast braucht eine Fläche, auf der sie angreift. {2}"
    ): (
        "The force '{0}' hits no boundary face of the finished mesh: no centre "
        "of a boundary facet lies closer than {1} mm (tolerance) to the "
        "selection. A surface load needs a face to act on. {2}"
    ),
    (
        "Die Feder '{0}' trifft keine Randfläche des fertigen Netzes: Kein "
        "Mittelpunkt einer Randfacette liegt näher als {1} mm (Toleranz) an der "
        "Auswahl. {2}"
    ): (
        "The spring '{0}' hits no boundary face of the finished mesh: no centre "
        "of a boundary facet lies closer than {1} mm (tolerance) to the selection. {2}"
    ),
    "Das Tetraedernetz entstand nicht: {0}": "The tetrahedral mesh was not created: {0}",
    (
        "CalculiX antwortet nicht (Rückgabewert {0}). Auf diesem Rechner ist das "
        "das Muster einer Blockade durch Smart App Control; siehe docs/umgebung.md"
    ): (
        "CalculiX does not respond (return value {0}). On this computer that is "
        "the pattern of a block by Smart App Control; see docs/umgebung.md"
    ),
    "CalculiX ließ sich nicht aufrufen: {0}: {1}": "CalculiX could not be called: {0}: {1}",
    "CalculiX hat keine Ergebnisdatei geschrieben: {0}": "CalculiX wrote no result file: {0}",
    "In {0} wurde kein Block zu '{1}' gefunden.": "No block for '{1}' was found in {0}.",
    "CalculiX ist nicht benutzbar: {0}": "CalculiX is not usable: {0}",
    "CalculiX brach ab (Rückgabe {0}).\nLetzte Ausgabe:\n{1}": (
        "CalculiX stopped (return {0}).\nLast output:\n{1}"
    ),
    (
        "Auslastung Voxelmodell {0}, fertiges Netz {1} ({2}); höchste Stelle am "
        "Netz bei ({3}, {4}, {5}) mm; bewertet {6} gegen {7} Elemente (Zone {8} "
        "mm, Glättung im Radius {9} mm)"
    ): (
        "Utilisation voxel model {0}, finished mesh {1} ({2}); highest point on "
        "the mesh at ({3}, {4}, {5}) mm; evaluated {6} against {7} elements "
        "(zone {8} mm, smoothing within radius {9} mm)"
    ),
    "Der Radius muss mindestens 0 sein, angegeben ist {0}.": (
        "The radius must be at least 0 (received {0})."
    ),
    "Werte ({0}), Mittelpunkte ({1}) und Volumen ({2}) müssen gleich viele Elemente beschreiben.": (
        "Values ({0}), centres ({1}) and volumes ({2}) must describe the same number of elements."
    ),
    (
        "Die Zone muss positiv sein, angegeben ist {0}. Ohne Abstand zur "
        "Lasteinleitung bewertet der Nachweis die Spitze der Einspannung."
    ): (
        "The zone must be positive (received {0}). Without distance from the load "
        "introduction the verification evaluates the peak at the clamping."
    ),
    (
        "Nach dem Ausnehmen der Lasteinleitungszonen bleibt kein Tetraeder "
        "übrig. Die Zone reicht {0} mm von **jeder** der beiden Ebenen -- das "
        "Bauteil muss in der Lastachse länger sein als das Doppelte davon."
    ): (
        "After excluding the load introduction zones no tetrahedron is left. The "
        "zone reaches {0} mm from **each** of the two planes -- the part must be "
        "longer than twice that along the load axis."
    ),
    "Das Voxelmodell liefert keine brauchbare Auslastung ({0}). Prüfe Lagerung und Last.": (
        "The voxel model delivers no usable utilisation ({0}). Check fixtures and load."
    ),
    "Die Achse muss 0, 1 oder 2 sein, angegeben ist {0}.": (
        "The axis must be 0, 1 or 2 (received {0})."
    ),
    (
        "Das Paket pytetwild lässt sich nicht laden, weil das Paket {0} fehlt, "
        "das es beim Import braucht (pip install {1})"
    ): (
        "The package pytetwild cannot be loaded because the package {0}, which "
        "it needs on import, is missing (pip install {1})"
    ),
    (
        "Das Paket pytetwild lässt sich nicht laden: {0}: {1}. Wird eine DLL "
        "blockiert (Smart App Control), siehe docs/umgebung.md"
    ): (
        "The package pytetwild cannot be loaded: {0}: {1}. If a DLL is blocked "
        "(Smart App Control), see docs/umgebung.md"
    ),
    "Die Elementgröße muss positiv und endlich sein, angegeben ist {0}.": (
        "The element size must be positive and finite (received {0})."
    ),
    "Die Knoten müssen die Form (n, 3) haben, angegeben ist {0}.": (
        "The nodes must have the shape (n, 3) (received {0})."
    ),
    "Die Dreiecke müssen die Form (m, 3) haben, angegeben ist {0}.": (
        "The triangles must have the shape (m, 3) (received {0})."
    ),
    "Die Dreiecke müssen Knotennummern sein, angegeben ist {0}.": (
        "The triangles must be node numbers (received {0})."
    ),
    (
        "Die Dreiecke verweisen auf Knoten, die es nicht gibt (Nummern {0} bis "
        "{1}, vorhanden 0 bis {2})."
    ): ("The triangles refer to nodes that do not exist (numbers {0} to {1}, present 0 to {2})."),
    (
        "Die Oberfläche ist nicht dicht: {0} Kanten gehören nicht zu genau zwei "
        "Dreiecken. Ein Tetraedernetz lässt sich nur in eine geschlossene "
        "Oberfläche füllen."
    ): (
        "The surface is not closed: {0} edges do not belong to exactly two "
        "triangles. A tetrahedral mesh can only fill a closed surface."
    ),
    "Die Oberfläche hat zu viele Knoten für fTetWild ({0}).": (
        "The surface has too many nodes for fTetWild ({0})."
    ),
    "fTetWild ist nicht benutzbar ({0}). Es vernetzt den Nachweis am fertigen Netz.": (
        "fTetWild is not usable ({0}). It meshes the verification on the finished mesh."
    ),
    "fTetWild hat keine Tetraeder erzeugt (Form {0}). Umschließt die Oberfläche einen Körper?": (
        "fTetWild produced no tetrahedra (shape {0}). Does the surface enclose a body?"
    ),
    "Das Dichtefeld muss die Form ({0},) haben, angegeben ist {1}.": (
        "The density field must have the shape ({0},) (received {1})."
    ),
    "Auf der Lagerebene {0} = {1} liegt kein Knoten.": (
        "No node lies on the fixture plane {0} = {1}."
    ),
    (
        "Auf der Lagerebene {0} = {1} liegt kein Freiheitsgrad des "
        "Tetraedernetzes. Häufigste Ursache: Das Netz ist geglättet, und die "
        "Glättung hat die ebene Stirnfläche abgerundet -- dann liegt dort nichts "
        "mehr genau auf der Ebene. Das Konzept sieht dafür den Boolean mit dem "
        "CAD-Körper vor (`postprocess.setze_cad_wieder_ein`), der die ebenen "
        "Flächen zurückholt. Er gehört vor den Nachweis."
    ): (
        "No degree of freedom of the tetrahedral mesh lies on the fixture plane "
        "{0} = {1}. Most common cause: the mesh is smoothed, and the smoothing "
        "rounded the flat end face -- then nothing lies exactly on the plane any "
        "more. The concept provides the boolean with the CAD body for that "
        "(`postprocess.setze_cad_wieder_ein`), which brings back the flat faces. "
        "It belongs before the verification."
    ),
    "Das Voxelmodell liefert keine brauchbare Nachgiebigkeit ({0}). Prüfe Lagerung und Last.": (
        "The voxel model delivers no usable compliance ({0}). Check fixtures and load."
    ),
    "Die Kraft braucht drei Zahlen, angegeben ist {0}.": (
        "The force needs three numbers (received {0})."
    ),
    (
        "Die {0} muss 0, 1 oder 2 sein, angegeben ist {1}."
    ): "The {0} must be 0, 1 or 2 (received {1}).",
    "Netz für den Nachweis vergröbert: {0} auf {1} Dreiecke, Volumen {2} %.": (
        "Mesh for the verification coarsened: {0} to {1} triangles, volume {2} %."
    ),
    "Die Fläche muss positiv und endlich sein, angegeben ist {0} mm^2.": (
        "The area must be positive and finite (received {0} mm^2)."
    ),
    "Die Kante muss positiv und endlich sein, angegeben ist {0} mm.": (
        "The edge must be positive and finite (received {0} mm)."
    ),
    "Netz für den Nachweis unverändert: {0} Dreiecke{1}.": (
        "Mesh for the verification unchanged: {0} triangles{1}."
    ),
    (
        "Das Netz '{0}' ist nicht wasserdicht. Ein Tetraedernetz lässt sich nur "
        "in eine geschlossene Oberfläche füllen."
    ): ("The mesh '{0}' is not watertight. A tetrahedral mesh can only fill a closed surface."),
    "die Vergröberung hat das Volumen um {0} % verändert (erlaubt sind {1} %)": (
        "the coarsening changed the volume by {0} % (allowed are {1} %)"
    ),
    "Reduktion auf das {0}fache abgeschwächt, weil sie sonst das Netz öffnete": (
        "reduction weakened to {0} times, because it otherwise opened the mesh"
    ),
    "OCP kann '{0}' nicht lesen (Status {1}).": "OCP cannot read '{0}' (status {1}).",
    "Die Abmessungen müssen drei positive Zahlen sein: {0}": (
        "The dimensions must be three positive numbers: {0}"
    ),
    (
        "Die Ordnung muss 1 oder 2 sein, angegeben ist {0}."
    ): "The order must be 1 or 2 (received {0}).",
    "Die Tetraeder müssen die Form (m, 4) haben, angegeben ist {0}.": (
        "The tetrahedra must have the shape (m, 4) (received {0})."
    ),
    "Der Quadraturgrad muss eine ganze Zahl ab 1 sein, angegeben ist {0}.": (
        "The quadrature degree must be an integer of 1 or more (received {0})."
    ),
    "Die Spannung muss drei Werte haben, angegeben ist {0}.": (
        "The stress must have three values (received {0})."
    ),
    "Die Konstitutivmatrix muss 6x6 sein, angegeben ist {0}.": (
        "The constitutive matrix must be 6x6 (received {0})."
    ),
    "Unbekannter Löser '{0}'. Möglich sind {1}.": "Unknown solver '{0}'. Available options: {1}.",
    (
        "Der iterative Löser des Netznachweises (CG mit AMG) hat nicht "
        "konvergiert: nach {0} von höchstens {1} Schritten ein Residuum von {2} "
        "statt höchstens {3}. Es wird nicht auf SuperLU ausgewichen. Abhilfe: "
        "PARDISO installieren, ausdrücklich loeser='superlu' wählen (braucht bei "
        "feinem Netz sehr viel Speicher) oder mit größerer mindestkante_mm "
        "nachweisen. Ein schlecht angebundener Netzteil (Insel, nur über eine "
        "Kante hängend) kann ebenfalls die Ursache sein. Die Matrix hat {4} "
        "Zusammenhangskomponenten, davon {5} ohne Lager"
    ): (
        "The iterative solver of the mesh verification (CG with AMG) did not "
        "converge: after {0} of at most {1} steps a residual of {2} instead of "
        "at most {3}. It does not fall back to SuperLU. Remedy: install PARDISO, "
        "explicitly choose loeser='superlu' (needs a lot of memory for a fine "
        "mesh) or verify with a larger mindestkante_mm. A poorly connected part "
        "of the mesh (island, attached only by one edge) can also be the cause. "
        "The matrix has {4} connected components, of which {5} without fixture"
    ),
    "Die Federsteifigkeit braucht drei endliche Werte ab null, angegeben ist {0}.": (
        "The spring stiffness needs three finite values of zero or more (received {0})."
    ),
    "Die Toleranz darf nicht negativ sein, angegeben ist {0}.": (
        "The tolerance must not be negative (received {0})."
    ),
    (
        "Die Summe der Flächenlast stimmt nicht mit der Vorgabe überein: {0} "
        "statt {1} N (relative Abweichung {2})."
    ): (
        "The sum of the surface load does not match the requirement: {0} instead "
        "of {1} N (relative deviation {2})."
    ),
    (
        "Das Moment der Flächenlast stimmt nicht mit der Vorgabe überein: {0} "
        "statt {1} Nmm (relative Abweichung {2}). Die Momentenformel ist exakt, "
        "solange die Fläche eben ist oder entlang der Momentenachse symmetrisch "
        "liegt. Hier ist beides nicht der Fall -- prüfe, ob die Auswahl die "
        "Fläche ringsum und über die ganze Länge trifft."
    ): (
        "The moment of the surface load does not match the requirement: {0} "
        "instead of {1} Nmm (relative deviation {2}). The moment formula is "
        "exact as long as the face is flat or lies symmetrically along the "
        "moment axis. Neither is the case here -- check whether the selection "
        "hits the face all around and over the whole length."
    ),
    "Für die Schwerkraftrichtung sind drei endliche Komponenten erforderlich, "
    "davon mindestens eine ungleich null. Eingabe: {0}.": (
        "The gravity direction must have three finite components, at least one of "
        "which must be nonzero. Received: {0}."
    ),
    "Die Beschleunigung muss positiv sein, angegeben ist {0}.": (
        "The acceleration must be positive (received {0})."
    ),
    "Die Drehzahl muss positiv und endlich sein (Umdrehungen je Minute), angegeben ist {0}.": (
        "The rotational speed must be positive and finite (revolutions per minute) (received {0})."
    ),
    "Die Dichte darf nicht negativ sein, angegeben ist {0}.": (
        "The density must not be negative (received {0})."
    ),
    "Der Kraftvektor muss die Form ({0},) haben, angegeben ist {1}.": (
        "The force vector must have the shape ({0},) (received {1})."
    ),
    " (zwischen {0} und {1} Freiheitsgrade; sie schweben, die Matrix ist dort singulär).": (
        " (between {0} and {1} degrees of freedom; they float, the matrix is singular there)."
    ),
    "Unbekannte Verteilung '{0}'. Möglich sind 'gleichmaessig' und 'bolzenpressung'.": (
        "Unknown distribution '{0}'. Available options: 'gleichmaessig' and 'bolzenpressung'."
    ),
    # fem (27.11.2026)
    "Die Kantenlänge h muss eine positive Zahl sein, angegeben ist {0}.": (
        "The edge length h must be a positive number (received {0})."
    ),
    "Die Konstitutivmatrix muss 6x6 sein (Voigt), angegeben ist {0}.": (
        "The constitutive matrix must be 6x6 (Voigt) (received {0})."
    ),
    "Die Knotenkoordinaten müssen die Form (n, 3) haben, angegeben ist {0}.": (
        "The node coordinates must have the shape (n, 3) (received {0})."
    ),
    "Die Elementlasten müssen die Form ({0}, {1}, 3) haben, angegeben ist {2}.": (
        "The element loads must have the shape ({0}, {1}, 3) (received {2})."
    ),
    "Der Druck muss eine Zahl sein, angegeben ist {0}.": (
        "The pressure must be a number (received {0})."
    ),
    (
        "Die Auswahl enthält Flächen verschiedener Richtung (die Vektorfläche "
        "hebt sich auf, {0} von {1} mm^2). Druck braucht eine ebene oder "
        "einheitlich ausgerichtete Fläche; für eine Bohrung die Bolzenpressung "
        "mit einer Kraft verwenden."
    ): (
        "The selection contains faces of different directions (the vector area "
        "cancels out, {0} of {1} mm^2). Pressure needs a flat or uniformly "
        "oriented face; for a hole use the bolt bearing pressure with a force."
    ),
    "Die Kraft enthält einen nicht endlichen Wert: {0}.": (
        "The force contains a non-finite value: {0}."
    ),
    "Das Moment enthält einen nicht endlichen Wert: {0}.": (
        "The moment contains a non-finite value: {0}."
    ),
    "Es gibt {0} Knoten, aber {1} Kräfte.": "There are {0} nodes, but {1} forces.",
    (
        "Die Summe der Knotenkräfte stimmt nicht mit der Vorgabe überein: {0} "
        "statt {1} N (relative Abweichung {2})."
    ): (
        "The sum of the nodal forces does not match the requirement: {0} instead "
        "of {1} N (relative deviation {2})."
    ),
    (
        "Das Moment der Knotenkräfte stimmt nicht mit der Vorgabe überein: {0} "
        "statt {1} Nmm (relative Abweichung {2}). Die Momentenformel ist exakt, "
        "solange die Knoten in einer Ebene liegen oder entlang der Momentenachse "
        "symmetrisch verteilt sind. Hier ist beides nicht der Fall -- prüfe, ob "
        "die Auswahl die Fläche ringsum und über die ganze Länge trifft."
    ): (
        "The moment of the nodal forces does not match the requirement: {0} "
        "instead of {1} Nmm (relative deviation {2}). The moment formula is "
        "exact as long as the nodes lie in a plane or are distributed "
        "symmetrically along the moment axis. Neither is the case here -- check "
        "whether the selection hits the face all around and over the whole length."
    ),
    "Der Kraftvektor muss die Form ({0},) haben.": "The force vector must have the shape ({0},).",
    "Es gibt {0} Knoten, aber Kräfte der Form {1}.": (
        "There are {0} nodes, but forces of shape {1}."
    ),
    "Die Spannung braucht drei Zahlen, angegeben ist {0}.": (
        "The stress needs three numbers (received {0})."
    ),
    (
        "Auf der Ebene {0} = {1} liegt keine Fläche eines materiellen Elements. "
        "Prüfe die Lage der Lastfläche."
    ): (
        "No face of a material element lies on the plane {0} = {1}. Check the "
        "position of the load face."
    ),
    (
        "Die Gewichte müssen je Punkt eine nicht negative Zahl sein; angegeben "
        "sind {0} Gewichte für {1} Punkte, oder sie sind negativ."
    ): (
        "The weights must be a non-negative number per point; given are {0} "
        "weights for {1} points, or they are negative."
    ),
    "Die Knotenkoordinaten müssen die Form (nknoten, 3) haben, angegeben ist {0}.": (
        "The node coordinates must have shape (number of nodes, 3) (received {0})."
    ),
    (
        "Unbekanntes Löserverfahren '{0}'. Möglich sind 'automatisch', 'direkt', "
        "'amg' und 'mehrgitter'."
    ): (
        "Unknown solver method '{0}'. Available options: 'automatisch', 'direkt', "
        "'amg' and 'mehrgitter'."
    ),
    "Die Starrkörpermoden müssen die Form ({0}, 6) haben, angegeben ist {1}.": (
        "The rigid body modes must have the shape ({0}, 6) (received {1})."
    ),
    "Die Toleranz des Lösers muss positiv und endlich sein, angegeben ist {0}.": (
        "The tolerance of the solver must be positive and finite (received {0})."
    ),
    "Die Zahl der Grobzyklen muss mindestens 1 sein, angegeben ist {0}.": (
        "The number of coarse cycles must be at least 1 (received {0})."
    ),
    (
        "Der AMG-Löser hat nach {0} Iterationen ein Residuum von {1} statt der "
        "geforderten {2}. Die Lösung ist unbrauchbar und wird nicht "
        "zurückgegeben. Häufige Ursachen: freischwebende Materialinseln ohne "
        "Anbindung an ein Lager, eine zu niedrige Iterationsgrenze, oder ein "
        "E_min, das zu klein für die Kondition der Aufgabe ist."
    ): (
        "After {0} iterations the AMG solver has a residual of {1} instead of "
        "the required {2}. The solution is unusable and is not returned. Common "
        "causes: free-floating material islands without connection to a fixture, "
        "too low an iteration limit, or an E_min that is too small for the "
        "conditioning of the task."
    ),
    "Der Startvektor muss die Form {0} haben, angegeben ist {1}.": (
        "The starting vector must have the shape {0} (received {1})."
    ),
    "Es braucht je Lastfall einen Startvektor oder None: {0} Lastfälle, {1} Startvektoren.": (
        "Each load case needs a starting vector or None: {0} load cases, {1} starting vectors."
    ),
    (
        "Der AMG-Löser hat nach {0} Iterationen ein Residuum von {1} statt der "
        "geforderten {2} (Abbruch: {3}). Die Lösung ist unbrauchbar und wird "
        "nicht zurückgegeben. Häufige Ursachen: freischwebende Materialinseln "
        "ohne Anbindung an ein Lager oder eine zu niedrige Iterationsgrenze."
    ): (
        "After {0} iterations the AMG solver has a residual of {1} instead of "
        "the required {2} (stop: {3}). The solution is unusable and is not "
        "returned. Common causes: free-floating material islands without "
        "connection to a fixture or too low an iteration limit."
    ),
    "Unbekannte Art der Lösung '{0}'. Möglich sind {1}.": (
        "Unknown kind of solution '{0}'. Available options: {1}."
    ),
    (
        "Der AMG-Löser ist nach {0} Iterationen nicht mehr vorangekommen: Das "
        "beste Residuum {1} (bei Iteration {2}) wurde seit mehr als {3} "
        "Iterationen nicht unterboten, die Lösung wird nicht zurückgegeben. "
        "Häufige Ursachen: freischwebende Materialinseln oder Gelenke ohne "
        "Anbindung an ein Lager (das System ist dann praktisch singulär), oder "
        "ein E_min, das zu klein für die Kondition der Aufgabe ist."
    ): (
        "The AMG solver made no more progress after {0} iterations: the best "
        "residual {1} (at iteration {2}) has not been beaten for more than {3} "
        "iterations, the solution is not returned. Common causes: free-floating "
        "material islands or hinges without connection to a fixture (the system "
        "is then practically singular), or an E_min that is too small for the "
        "conditioning of the task."
    ),
    "Der Vektor muss die Form ({0},) haben, angegeben ist {1}.": (
        "The vector must have the shape ({0},) (received {1})."
    ),
    "Das Gitter braucht drei Elementzahlen von mindestens 1, angegeben ist {0}.": (
        "The grid needs three element counts of at least 1 (received {0})."
    ),
    "Die Elementfreiheitsgrade müssen die Form ({0}, 24) haben, angegeben ist {1}.": (
        "The element degrees of freedom must have the shape ({0}, 24) (received {1})."
    ),
    "Die Elementfreiheitsgrade müssen ganzzahlig sein, angegeben ist {0}.": (
        "The element degrees of freedom must be integers (received {0})."
    ),
    "Die Sperrmaske muss die Form ({0},) haben, angegeben ist {1}.": (
        "The fixing mask must have the shape ({0},) (received {1})."
    ),
    "Die Elementmatrix muss die Form (24, 24) haben, angegeben ist {0}.": (
        "The element matrix must have the shape (24, 24) (received {0})."
    ),
    "Die Grenze der gröbsten Stufe muss mindestens 1 sein, angegeben ist {0}.": (
        "The limit of the coarsest level must be at least 1 (received {0})."
    ),
    (
        "Die Maske der aktiven Elemente muss ein boolesches Feld der Form ({0},) "
        "sein, angegeben ist {1} {2}."
    ): (
        "The mask of the active elements must be a boolean field of shape ({0},), given is {1} {2}."
    ),
    "Die Diagonalplätze müssen die Form ({0},) haben, angegeben ist {1}.": (
        "The diagonal slots must have the shape ({0},) (received {1})."
    ),
    "Die Federdiagonale muss die Form ({0},) und nur Werte ab null haben.": (
        "The spring diagonal must have the shape ({0},) and only values of zero or more."
    ),
    (
        "Stufe {0} des Mehrgitters hat Diagonalwerte, die nicht positiv sind. "
        "Die Steifigkeitsmatrix ist dann nicht positiv definit; prüfe Skalierung und Lager."
    ): (
        "Level {0} of the multigrid has diagonal values that are not positive. "
        "The stiffness matrix is then not positive definite; check scaling and fixtures."
    ),
    "Die gröbste Stufe des Mehrgitters lässt sich nicht zerlegen: {0}": (
        "The coarsest level of the multigrid cannot be factorised: {0}"
    ),
    "Die Matrix hat die Form {0}, das Gitter des Mehrgitters {1} Freiheitsgrade.": (
        "The matrix has the shape {0}, the grid of the multigrid {1} degrees of freedom."
    ),
    "Die Skalierung muss die Form ({0},) haben, angegeben ist {1}.": (
        "The scaling must have the shape ({0},) (received {1})."
    ),
    "Die Iterationsgrenze muss mindestens 1 sein, angegeben ist {0}.": (
        "The iteration limit must be at least 1 (received {0})."
    ),
    "Die Dichte muss zwischen 0 und {0} liegen, angegeben ist der Bereich {1} bis {2}.": (
        "The density must lie between 0 and {0}, given is the range {1} to {2}."
    ),
    "E_min muss zwischen 0 und 1 liegen, angegeben ist {0}.": (
        "E_min must lie between 0 and 1 (received {0})."
    ),
    "Die Dichte muss die Form ({0},) haben, angegeben ist {1}.": (
        "The density must have the shape ({0},) (received {1})."
    ),
    "Es gibt {0} Lastfälle, aber {1} Gewichte.": "There are {0} load cases, but {1} weights.",
    "Gesperrte Freiheitsgrade liegen außerhalb von 0 bis {0}.": (
        "Fixed degrees of freedom lie outside 0 to {0}."
    ),
    "Das Gitter von pyMOTO passt nicht zu unserem: {0} gegen {1} Elemente.": (
        "The grid of pyMOTO does not fit ours: {0} against {1} elements."
    ),
    "Der Verschiebungsvektor muss die Form ({0},) haben, angegeben ist {1}.": (
        "The displacement vector must have the shape ({0},) (received {1})."
    ),
    "Der zweite Vektor muss die Form ({0},) haben, angegeben ist {1}.": (
        "The second vector must have the shape ({0},) (received {1})."
    ),
    "Die Zahl der Teile muss mindestens 1 sein, angegeben ist {0}.": (
        "The number of parts must be at least 1 (received {0})."
    ),
    "Die Gitterabmessungen müssen mindestens 1 sein, angegeben {0}.": (
        "The grid dimensions must be at least 1, given {0}."
    ),
    (
        "Die Zuordnung der Freiheitsgrade muss ganzzahlig mit Form ({0}, 24) "
        "sein, angegeben ist {1} {2}."
    ): (
        "The mapping of the degrees of freedom must be integer with shape ({0}, "
        "24), given is {1} {2}."
    ),
    "Die Zahl der Nichtnullen kann nicht negativ sein, angegeben {0}.": (
        "The number of non-zeros cannot be negative, given {0}."
    ),
    "Die Zuordnung der Freiheitsgrade enthält Werte außerhalb von 0 bis {0}.": (
        "The mapping of the degrees of freedom contains values outside 0 to {0}."
    ),
    "Der Block des Zusammenbaus muss mindestens ein Element haben, angegeben sind {0}.": (
        "The assembly block must have at least one element (received {0})."
    ),
    # analyse, material, design, Kommandozeile und Einzeldateien (27.11.2026)
    (
        "  Auslastung des vollen Entwurfsraums: {0} (mit dem Sicherheitsfaktor "
        "{1} des Werkstoffs), ohne ihn {2}"
    ): (
        "  Utilisation of the full design space: {0} (with the safety factor {1} "
        "of the material), without it {2}"
    ),
    "Das Volumen des Bauteils muss positiv sein, angegeben ist {0}.": (
        "The volume of the part must be positive (received {0})."
    ),
    "Die Elementzahl muss mindestens 1 sein, angegeben ist {0}.": (
        "The element count must be at least 1 (received {0})."
    ),
    "Der Sicherheitsfaktor muss mindestens 1 sein, angegeben ist {0}.": (
        "The safety factor must be at least 1 (received {0})."
    ),
    "Eine Reduktion muss zwischen 0 und 100 Prozent liegen (ausschließlich), angegeben ist {0}.": (
        "A reduction must lie between 0 and 100 percent (exclusive) (received {0})."
    ),
    (
        "  ACHTUNG: Das Gitter des Nutzers ({0} mm) passt nicht in den freien "
        "Speicher; die Auslastung des vollen Entwurfsraums gilt am groben Gitter "
        "und unterschätzt Spannungsspitzen."
    ): (
        "  ATTENTION: the user's grid ({0} mm) does not fit into the free "
        "memory; the utilisation of the full design space applies to the coarse "
        "grid and underestimates stress peaks."
    ),
    (
        "Keine Schätzung der Haltegrenze möglich. Bei {0} % Reduktion fehlt die "
        "Lastanbindung im Voxelmodell. {1}"
    ): (
        "No estimate of the holding limit possible. At {0} % reduction the load "
        "connection is missing in the voxel model. {1}"
    ),
    "  Reduktion {0} %: Der Entwurf zerfällt ({1})": (
        "  Reduction {0} %: the design falls apart ({1})"
    ),
    "Das Ergebnis hat keine Linie je Sicherheitsfaktor; es gibt nichts zu zeichnen ({0})": (
        "The result has no line per safety factor; there is nothing to draw ({0})"
    ),
    "Gestrichelt: höher als {0} % Reduktion wurde nicht untersucht.": (
        "Dashed: reductions higher than {0} % were not examined."
    ),
    "Das Teil hält bis etwa {0} % Reduktion (Spanne {1} bis {2} %). ": (
        "The part holds up to about {0} % reduction (range {1} to {2} %). "
    ),
    (
        "Das Teil hält auch ohne Reduktion nicht: Die Auslastung des vollen "
        "Entwurfsraums ({0}) liegt über der Grenze {1}."
    ): (
        "The part does not hold even without reduction: the utilisation of the "
        "full design space ({0}) is above the limit {1}."
    ),
    (
        "Schätzung: Das Teil hält bis etwa {0} % Gewichtsreduktion (Spanne {1} "
        "bis {2} %). Grundlage sind Kurzläufe auf grobem Gitter ohne "
        "Festigkeitsbedingung; die Festigkeitskennwerte sind angesetzt."
    ): (
        "Estimate: the part holds up to about {0} % weight reduction (range {1} "
        "to {2} %). The basis is short runs on a coarse grid without strength "
        "constraint; the strength values are assumed."
    ),
    "Dein Ziel von {0} % liegt darüber.": "Your target of {0} % lies above it.",
    "Die Auslastung des vollen Entwurfsraums muss positiv und endlich sein, angegeben ist {0}.": (
        "The utilisation of the full design space must be positive and finite (received {0})."
    ),
    "Die Reduktion muss zwischen 0 und 100 Prozent liegen (ausschließlich), angegeben ist {0}.": (
        "The reduction must lie between 0 and 100 percent (exclusive) (received {0})."
    ),
    "Für die Kurve werden mindestens zwei gültige Stützpunkte gebraucht; es gibt {0}.": (
        "The curve needs at least two valid support points; there are {0}."
    ),
    (
        "Für die Kurve werden mindestens zwei gültige Stützpunkte gebraucht; es "
        "gibt {0} (zerfallene Entwürfe zählen nicht)."
    ): (
        "The curve needs at least two valid support points; there are {0} "
        "(designs that fall apart do not count)."
    ),
    (
        "Schätzung: Bis {0} % Reduktion (höchste untersuchte) hält das Teil "
        "mindestens; darüber ist nichts untersucht."
    ): (
        "Estimate: up to {0} % reduction (the highest examined) the part holds "
        "at least; nothing above that was examined."
    ),
    "Das Ziel muss zwischen 0 und 100 Prozent liegen (ausschließlich), angegeben ist {0}.": (
        "The target must lie between 0 and 100 percent (exclusive) (received {0})."
    ),
    "Dein Ziel von {0} % liegt im oberen Teil der Spanne: Es kann halten, ist aber nicht sicher.": (
        "Your target of {0} % lies in the upper part of the range: it may hold, "
        "but it is not certain."
    ),
    (
        "Die Reduktion eines Stützpunkts muss zwischen 0 und 100 Prozent liegen "
        "(ausschließlich), angegeben ist {0}."
    ): (
        "The reduction of a support point must lie between 0 and 100 percent "
        "(exclusive) (received {0})."
    ),
    "R muss positiv und endlich sein (Reduktion {0} Prozent), angegeben ist {1}.": (
        "R must be positive and finite (reduction {0} percent) (received {1})."
    ),
    (
        "Schätzung: Eine schlanke Stelle bestimmt die Festigkeit. Die Auslastung "
        "des Ergebnisses ist schon bei {0} % Reduktion {1}-mal so hoch wie im "
        "vollen Entwurfsraum und bleibt es bei allen untersuchten Reduktionen; "
        "weniger Reduktion hilft nicht. Das Teil braucht an dieser Stelle mehr "
        "Material oder eine andere Geometrie."
    ): (
        "Estimate: a slender spot determines the strength. Already at {0} % "
        "reduction the utilisation of the result is {1} times as high as in the "
        "full design space and stays so for all examined reductions; less "
        "reduction does not help. The part needs more material or a different "
        "geometry at this spot."
    ),
    (
        "Schätzung: Bis etwa {0} % Reduktion hält das Teil mindestens; darüber "
        "zerfällt der Entwurf in lose Teile. Dort endet die Machbarkeit."
    ): (
        "Estimate: up to about {0} % reduction the part holds at least; above "
        "that the design falls apart into loose parts. That is where feasibility ends."
    ),
    (
        "Bis etwa {0} % Reduktion hält das Teil mindestens; darüber zerfällt der "
        "Entwurf in lose Teile. Dein Ziel von {1} % liegt darüber."
    ): (
        "Up to about {0} % reduction the part holds at least; above that the "
        "design falls apart into loose parts. Your target of {1} % lies above that."
    ),
    "Die Schnellanalyse '{0}' gibt es nicht.": "The quick analysis '{0}' does not exist.",
    (
        "Die Schnellanalyse '{0}' stammt aus Version 1 ohne Prüfung der "
        "Lastanbindung im binarisierten Modell. Bitte die Schnellanalyse erneut rechnen."
    ): (
        "The quick analysis '{0}' comes from version 1 without checking the load "
        "connection in the binarised model. Please calculate the quick analysis again."
    ),
    "Die Schnellanalyse '{0}' hat die Version {1}, erwartet wird {2}.": (
        "The quick analysis '{0}' has the version {1}, {2} is expected."
    ),
    "Die Schnellanalyse '{0}' ist kein gültiges JSON: {1}": (
        "The quick analysis '{0}' is not valid JSON: {1}"
    ),
    "In der Schnellanalyse '{0}' fehlt das Feld {1}.": (
        "The field {1} is missing in the quick analysis '{0}'."
    ),
    (
        "Generisches Profil {0}: Dichte, E1 und Xt sind der Median der "
        "{1}-Einträge aus filamentdb.app (Herstellerdatenblätter; n = {2} / {3} "
        "/ {4}), ebenso die weiteren Datenblattwerte (nur Werte mit mindestens "
        "drei Einträgen). E3 und Zt folgen aus den Z/XY-Verhältnissen der Klasse. "
    ): (
        "Generic profile {0}: density, E1 and Xt are the median of the {1} "
        "entries from filamentdb.app (manufacturer data sheets; n = {2} / {3} / "
        "{4}), as are the other data sheet values (only values with at least "
        "three entries). E3 and Zt follow from the Z/XY ratios of the class. "
    ),
    (
        "Nicht gemessen und nach Klasse {0} angesetzt: nu12 = {1}, nu13 = {2}, "
        "G13 = E3 / (2 (1 + nu13)) (isotrope Schätzung), Xc = {3} * Xt, Zc = {4} "
        "* Zt, S = {5} * Zt. {6}."
    ): (
        "Not measured and set according to class {0}: nu12 = {1}, nu13 = {2}, "
        "G13 = E3 / (2 (1 + nu13)) (isotropic estimate), Xc = {3} * Xt, Zc = {4} "
        "* Zt, S = {5} * Zt. {6}."
    ),
    "Dichte, E1, E3, Xt und Zt aus {0}. {1}": "Density, E1, E3, Xt and Zt from {0}. {1}",
    "Die Materialklasse '{0}' ist nicht bekannt. Bekannt sind: {1}.": (
        "The material class '{0}' is not known. Known are: {1}."
    ),
    "Für '{0}' gibt es keine generischen Werte. Es gibt sie für: {1}.": (
        "There are no generic values for '{0}'. They exist for: {1}."
    ),
    (
        "Für die Ableitung fehlt ein brauchbarer Wert für {0} (angegeben: {1}). "
        "Die abgeleiteten Größen hängen an den gemessenen."
    ): (
        "A usable value for {0} is missing for the derivation (given: {1}). The "
        "derived quantities depend on the measured ones."
    ),
    (
        "Die Nachgiebigkeitsmatrix ist nicht positiv definit (kleinster "
        "Eigenwert {0}). Beteiligte Kennwerte: E1 = {1} MPa, E3 = {2} MPa, nu12 "
        "= {3}, nu13 = {4}, G13 = {5} MPa. Die Querkontraktionszahlen sind zu "
        "groß für das Verhältnis der Moduln."
    ): (
        "The compliance matrix is not positive definite (smallest eigenvalue "
        "{0}). Values involved: E1 = {1} MPa, E3 = {2} MPa, nu12 = {3}, nu13 = "
        "{4}, G13 = {5} MPa. The Poisson's ratios are too large for the ratio of "
        "the moduli."
    ),
    "E(alpha) ist bei alpha = {0} Grad nicht positiv. Die Kennwerte sind nicht widerspruchsfrei.": (
        "E(alpha) is not positive at alpha = {0} degrees. The values are not consistent."
    ),
    (
        "Materialkennwert nu12 muss zwischen -1 und 0,5 liegen (Isotropie in der "
        "Schichtebene), angegeben ist {0}."
    ): (
        "Material value nu12 must lie between -1 and 0.5 (isotropy in the layer "
        "plane) (received {0})."
    ),
    "Materialkennwert {0} muss eine positive Zahl sein, angegeben ist {1}.": (
        "Material value {0} must be a positive number (received {1})."
    ),
    "Materialkennwert {0} ist keine Zahl, angegeben ist {1}.": (
        "Material value {0} is not a number (received {1})."
    ),
    "Die Streckgrenze muss eine positive Zahl in MPa sein, angegeben ist {0}.": (
        "The yield strength must be a positive number in MPa (received {0})."
    ),
    (
        "Die Dichte muss eine positive Zahl in t/mm^3 sein, angegeben ist {0}. "
        "Zum Vergleich: PLA liegt bei etwa 1,24e-9 t/mm^3."
    ): (
        "The density must be a positive number in t/mm^3 (received {0}). For "
        "comparison: PLA is about 1.24e-9 t/mm^3."
    ),
    (
        "Die Datenqualität muss 1 (Datenblatt oder Beispiel), 2 (teilweise "
        "gemessen) oder 3 (gemessen) sein, angegeben ist {0}."
    ): (
        "The data quality must be 1 (data sheet or example), 2 (partly measured) "
        "or 3 (measured) (received {0})."
    ),
    "Das Volumen darf nicht negativ sein, angegeben ist {0}.": (
        "The volume must not be negative (received {0})."
    ),
    "Die Stufe muss 'niedrig', 'mittel' oder 'hoch' sein, angegeben ist '{0}'.": (
        "The level must be 'niedrig', 'mittel' or 'hoch', given is '{0}'."
    ),
    "Die Festigkeit {0} muss eine positive Zahl sein, angegeben ist {1}.": (
        "The strength {0} must be a positive number (received {1})."
    ),
    "Die Streuung {0} muss zwischen 0 und 1 liegen (als Anteil), angegeben ist {1}.": (
        "The scatter {0} must lie between 0 and 1 (as a fraction) (received {1})."
    ),
    "Der Datenblattwert {0} muss eine positive Zahl sein, angegeben ist {1}.": (
        "The data sheet value {0} must be a positive number (received {1})."
    ),
    (
        "Für die Schätzung fehlt ein brauchbarer Wert für {0} (angegeben: {1}). "
        "Der Wert muss positiv sein; die Schätzung hängt an den Datenblattwerten."
    ): (
        "A usable value for {0} is missing for the estimate (given: {1}). The "
        "value must be positive; the estimate depends on the data sheet values."
    ),
    (
        "Für E = {0} MPa gibt die Quelle (DuPont, Zytel/Minlon Design "
        "Information) keine Querkontraktion an; sie gilt bis {1} MPa. Bitte nu12 "
        "und nu13 selbst eintragen."
    ): (
        "For E = {0} MPa the source (DuPont, Zytel/Minlon Design Information) "
        "gives no Poisson's ratio; it applies up to {1} MPa. Please enter nu12 "
        "and nu13 yourself."
    ),
    "R_xy muss positiv sein, angegeben ist {0}.": "R_xy must be positive (received {0}).",
    "R_z muss positiv sein, angegeben ist {0}.": "R_z must be positive (received {0}).",
    "eta muss zwischen 0 und 1 liegen, angegeben ist {0}.": (
        "eta must lie between 0 and 1 (received {0})."
    ),
    "beta darf nicht negativ sein, angegeben ist {0}.": "beta must not be negative (received {0}).",
    "Die Kette hat {0} Stufen, angegeben ist Stufe {1}.": (
        "The chain has {0} stages, stage {1} is given."
    ),
    "Die Achse der Symmetrieebene muss 0, 1 oder 2 sein, angegeben ist {0}.": (
        "The axis of the symmetry plane must be 0, 1 or 2 (received {0})."
    ),
    (
        "Die Symmetrieebene bei {0} mm ({1}-Achse) schneidet das Gitter nicht: "
        "Es reicht dort von {2} bis {3} mm, und kein Element hätte ein Spiegelbild darin."
    ): (
        "The symmetry plane at {0} mm ({1} axis) does not cut the grid: it "
        "extends there from {2} to {3} mm, and no element would have a mirror image in it."
    ),
    "{0} muss die Form ({1},) haben (eine je Entwurfsvariable), angegeben ist {2}.": (
        "{0} must have the shape ({1},) (one per design variable) (received {2})."
    ),
    (
        "{0} ist eingetragen (nur dieses Benutzerkonto). Doppelklick öffnet das "
        "Projekt mit {1}, ohne Konsolenfenster. Wieder wegnehmen: voxwerk "
        "dateizuordnung --entfernen"
    ): (
        "{0} is registered (only this user account). Double-clicking opens the "
        "project with {1}, without a console window. Remove it again: voxwerk "
        "dateizuordnung --entfernen"
    ),
    "  Voxelkante:    {0} mm, für die Kurzrechnung {1} mm": (
        "  Voxel size:    {0} mm, for the short calculation {1} mm"
    ),
    (
        "\nUm damit zu rechnen: 'richtung_wahl: {0}' in '{1}' eintragen, oder 'rech"
        "ne ... --lage {2}'. Geändert wurde nichts -- die Wahl bleibt bei dir."
    ): (
        "\nTo calculate with it: enter 'richtung_wahl: {0}' in '{1}', or 'rechne .."
        ". --lage {2}'. Nothing was changed -- the choice stays with you."
    ),
    (
        "  Sicherheitsfaktor des Werkstoffs: {0} (gilt im Lauf; hier ersetzt ihn "
        "der Faktor oben, er kommt nicht dazu)"
    ): (
        "  Safety factor of the material: {0} (applies in the run; here the "
        "factor above replaces it, it is not added)"
    ),
    "  Auslastung des vollen Entwurfsraums (ohne den Werkstofffaktor): {0} (am Gitter {1} mm)": (
        "  Utilisation of the full design space (without the material factor): "
        "{0} (on the grid {1} mm)"
    ),
    "  Läufe: {0} in der Projektdatei": "  Runs: {0} in the project file",
    "  Arbeitsordner der Läufe: {0}": "  Working folder of the runs: {0}",
    "Läufe in '{0}' (Arbeitsordner: {1}):": "Runs in '{0}' (working folder: {1}):",
    "Projekt '{0}' geöffnet.": "Project '{0}' opened.",
    (
        "Im Ordner '{0}' liegt kein '{1}'. Entweder ist dort kein Lauf gerechnet "
        "worden, oder der Ordner stimmt nicht -- er lässt sich mit --ausgabe angeben."
    ): (
        "There is no '{1}' in the folder '{0}'. Either no run was calculated "
        "there, or the folder is wrong -- it can be given with --ausgabe."
    ),
    "größte Abweichung der Netzvereinfachung in mm (0 = volle Auflösung, Voreinstellung {0} mm)": (
        "largest deviation of the mesh simplification in mm (0 = full resolution, default {0} mm)"
    ),
    "Sicherheitsfaktor auf die Last (mindestens 1; Standard {0})": (
        "safety factor on the load (at least 1; default {0})"
    ),
    "{0} gehört zu diesem Programm; Öffnen-Befehl:\n  {1}": (
        "{0} belongs to this program; open command:\n  {1}"
    ),
    "Die Zuordnung für {0} wurde entfernt.": "The association for {0} was removed.",
    "Für {0} war keine Zuordnung dieses Programms eingetragen.": (
        "No association of this program was registered for {0}."
    ),
    "{0} gehört zu '{1}', nicht zu diesem Programm.": "{0} belongs to '{1}', not to this program.",
    "{0} ist nicht eingetragen (Doppelklick öffnet nichts).": (
        "{0} is not registered (double-clicking opens nothing)."
    ),
    "Im Projekt '{0}' gibt es noch keinen Lauf zum Fortsetzen.": (
        "There is no run to continue in the project '{0}' yet."
    ),
    (
        "Alle {0} verlangten Prüfungen bestanden. Das heißt: Keine der "
        "Prüfungen, die dieses Programm kennt, hat etwas gefunden -- nicht, dass "
        "das Bauteil hält."
    ): (
        "All {0} required checks passed. That means: none of the checks this "
        "program knows found anything -- not that the part holds."
    ),
    "Unbekannter Zustand '{0}' für den Schritt '{1}'. Möglich sind: {2}.": (
        "Unknown state '{0}' for the step '{1}'. Available options: {2}."
    ),
    (
        "Der Schritt '{0}' steht auf '{1}' und nennt keinen Grund. Ohne Grund "
        "ist das keine Auskunft -- wer es liest, weiß nicht, was zu tun ist."
    ): (
        "The step '{0}' is at '{1}' and gives no reason. Without a reason this "
        "is no information -- whoever reads it does not know what to do."
    ),
    (
        "\n\nNicht angefordert und damit ungeprüft: {0}. Dazu sagt dieser Lauf nicht"
        "s -- weder gut noch schlecht."
    ): (
        "\n\nNot requested and therefore unchecked: {0}. This run says nothing about"
        " it -- neither good nor bad."
    ),
    (
        "Diese Schritte stehen zweimal im Urteil: {0}. In der Datei überschriebe "
        "der zweite den ersten."
    ): (
        "These steps appear twice in the verdict: {0}. In the file the second "
        "would overwrite the first."
    ),
    "  fertig in {0} s: {1} Flächen, {2} MB, Volumen {3} mm^3": (
        "  done in {0} s: {1} faces, {2} MB, volume {3} mm^3"
    ),
    "Die Bauteildatei '{0}' gibt es nicht mehr.": "The part file '{0}' no longer exists.",
    (
        "Das Bauteil '{0}' ist kein STEP. Der STEP-Export braucht den exakten "
        "Körper aus einer STEP-Datei."
    ): ("The part '{0}' is not a STEP. The STEP export needs the exact body from a STEP file."),
    (
        "Im Ordner '{0}' fehlt {1} ('{2}'). Der STEP-Export braucht ein Ergebnis "
        "eines Laufs mit CAD-Einsetzen (STEP-Bauteil); ältere Ergebnisse haben "
        "die Datei nicht und lassen sich nur neu rechnen."
    ): (
        "{1} ('{2}') is missing in the folder '{0}'. The STEP export needs a "
        "result of a run with CAD insertion (STEP part); older results do not "
        "have the file and can only be recalculated."
    ),
    (
        "Neben '{0}' gibt es kein pythonw.exe. Ohne es öffnete jeder Doppelklick "
        "ein Konsolenfenster; die Zuordnung wird deshalb nicht eingetragen."
    ): (
        "There is no pythonw.exe next to '{0}'. Without it every double click "
        "would open a console window; the association is therefore not registered."
    ),
    "Mit {0} öffnen": "Open with {0}",
    (
        "Die Endung {0} gehört schon zu '{1}'. Es wurde nichts geändert; wer sie "
        "wirklich übernehmen will, entfernt die andere Zuordnung zuerst."
    ): (
        "The extension {0} already belongs to '{1}'. Nothing was changed; "
        "whoever really wants to take it over removes the other association first."
    ),
    "Übernommen aus {0}\n": "Taken over from {0}\n",
    (
        "Der alte Datenordner '{0}' konnte nicht nach '{1}' kopiert werden: {2}. "
        "Kopiere ihn von Hand oder lege '{3}' neu an."
    ): (
        "The old data folder '{0}' could not be copied to '{1}': {2}. Copy it by "
        "hand or create '{3}' anew."
    ),
    (
        "Die Bilddatei '{0}' fehlt im Programm ({1}). Sie entsteht mit `python "
        "scripts/logo_erzeugen.py` aus dem Ordner `logo`."
    ): (
        "The image file '{0}' is missing in the program ({1}). It is created "
        "with `python scripts/logo_erzeugen.py` from the folder `logo`."
    ),
    # Kurze Sätze und Zeilen mit Wert (breitere Suche, 27.11.2026)
    "Schnellanalyse: Voxelkante {0} mm, {1} Elemente (grobes Gitter).": (
        "Quick analysis: voxel size {0} mm, {1} elements (coarse grid)."
    ),
    "  Reduktion {0} %: Auslastung {1}, R = {2}": "  Reduction {0} %: utilisation {1}, R = {2}",
    "  Auslastung des vollen Entwurfsraums am Gitter des Nutzers ({0} mm).": (
        "  Utilisation of the full design space on the user's grid ({0} mm)."
    ),
    "Faktor {0}: {1} %": "Factor {0}: {1} %",
    "Die Schnellanalyse (Sicherheitsfaktor {0}) sagt: ": (
        "The quick analysis (safety factor {0}) says: "
    ),
    "Das Raster braucht mindestens zwei Punkte, angegeben sind {0}.": (
        "The grid needs at least two points (received {0})."
    ),
    "Die Reduktion {0} Prozent kommt doppelt vor.": "The reduction {0} percent occurs twice.",
    "  Kandidaten:    {0}": "  Candidates:    {0}",
    "\nACHTUNG: {0}": "\nATTENTION: {0}",
    "Checkpoint aus Iteration {0} gelesen.": "Checkpoint from iteration {0} read.",
    "\nSchnellanalyse nach {0} s (Sicherheitsfaktor {1}, Voxelkante {2} mm, {3} Elemente):": (
        "\nQuick analysis after {0} s (safety factor {1}, voxel size {2} mm, {3} elements):"
    ),
    "Projekt geschrieben: {0} ({1} MB)": "Project written: {0} ({1} MB)",
    "Projekt '{0}' ({1})": "Project '{0}' ({1})",
    "  Format {0}, angelegt {1}, Programmversion {2}": (
        "  Format {0}, created {1}, program version {2}"
    ),
    "Archiv geschrieben: {0} ({1} MB)": "Archive written: {0} ({1} MB)",
    "  Reduktion {0} %: {1}": "  Reduction {0} %: {1}",
    "Elementzahl des groben Gitters (Voreinstellung {0})": (
        "Element count of the coarse grid (default {0})"
    ),
    "Iterationen je Kurzlauf (Voreinstellung {0})": "Iterations per short run (default {0})",
    "    Faktor {0}: {1}{2}": "    Factor {0}: {1}{2}",
    "  Diagramm: {0}": "  Chart: {0}",
    "Fehler: {0}": "Error: {0}",
    "Vorhanden sind: {0}.": "Available are: {0}.",
    "Das Feld '{0}' fehlt in {1}.": "The field '{0}' is missing in {1}.",
    "{0}, Abschnitt 'schwerkraft'": "{0}, section 'schwerkraft'",
    "{0}, Abschnitt 'fliehkraft'": "{0}, section 'fliehkraft'",
    "{0}, Auswahl '{1}'": "{0}, selection '{1}'",
    "{0}, Abschnitt 'druck'": "{0}, section 'druck'",
    "{0}, Druckrichtung {1}": "{0}, print direction {1}",
    "{0}, Abschnitt 'ziel'": "{0}, section 'ziel'",
    "{0}, Feder {1}": "{0}, spring {1}",
    "{0}, Symmetrie {1}": "{0}, symmetry {1}",
    "{0}, Lager {1}": "{0}, fixture {1}",
    "{0}, Kraft {1}": "{0}, force {1}",
    "{0}, Abschnitt 'bauraum'": "{0}, section 'bauraum'",
    "{0}, Auswahl 'ebene'": "{0}, selection 'ebene'",
    "Probe ({0})": "Specimen ({0})",
    "Eine Richtung steht in {0} ('{1}') doppelt: {2}.": (
        "A direction appears twice in {0} ('{1}'): {2}."
    ),
    "Das Feld 'version' fehlt in {0}.": "The field 'version' is missing in {0}.",
    "Unbekannte Version {0} in {1}. Bekannt sind: {2}.": (
        "Unknown version {0} in {1}. Known are: {2}."
    ),
    "Das Feld 'wandzahl' in {0}: {1}": "The field 'wandzahl' in {0}: {1}",
    "{0} '{1}', Auswahl {2}": "{0} '{1}', selection {2}",
    "{0} (Begrenzung)": "{0} (boundary)",
    "{0}, Abschnitt 'steifigkeit'": "{0}, section 'steifigkeit'",
    "{0}, Abschnitt 'festigkeit'": "{0}, section 'festigkeit'",
    "{0}, Abschnitt 'streuung'": "{0}, section 'streuung'",
    "{0}, Abschnitt 'datenblatt'": "{0}, section 'datenblatt'",
    "Das Feld '{0}' fehlt in {1} (typ: isotrop).": (
        "The field '{0}' is missing in {1} (typ: isotrop)."
    ),
    "In {0} (typ: isotrop): {1}": "In {0} (typ: isotrop): {1}",
    "In '{0}' fehlt '{1}'.": "'{1}' is missing in '{0}'.",
    "{0} {1} gegen {2}": "{0} {1} against {2}",
    "Unbekannte Felder in {0}: {1}. Erlaubt sind: {2}.": (
        "Unknown fields in {0}: {1}. Allowed are: {2}."
    ),
    "Der Abschnitt '{0}' fehlt in {1}.": "The section '{0}' is missing in {1}.",
    "Die Liste '{0}' fehlt in {1}.": "The list '{0}' is missing in {1}.",
    "Das Feld 'name' fehlt in {0}. Namen stehen in Fehlermeldungen.": (
        "The field 'name' is missing in {0}. Names appear in error messages."
    ),
    "Die Kraft braucht drei Werte, angegeben sind {0}.": (
        "The force needs three values (received {0})."
    ),
    "Das Moment braucht drei Werte, angegeben sind {0}.": (
        "The moment needs three values (received {0})."
    ),
    "Es gibt {0} Kraftvektoren, aber {1} Startwerte.": (
        "There are {0} force vectors, but {1} starting values."
    ),
    "{0} (Auswahl {1})": "{0} (selection {1})",
    "Symmetrieebene '{0}': {1}": "Symmetry plane '{0}': {1}",
    "Kraft '{0}': {1}": "Force '{0}': {1}",
    "Die {0} braucht drei Werte, angegeben sind {1}.": "The {0} needs three values (received {1}).",
    "Der Punkt {0} braucht drei Werte, angegeben sind {1}.": (
        "The point {0} needs three values (received {1})."
    ),
    "Eine Richtung braucht drei Werte, angegeben sind {0}.": (
        "A direction needs three values (received {0})."
    ),
    "Druckausrichtung -- Vorschlag: '{0}', Abstand zur zweiten Wahl {1}": (
        "Print orientation -- suggestion: '{0}', distance to the second choice {1}"
    ),
    "nu13 muss mindestens 0 sein (angegeben: {0}).": "nu13 must be at least 0 (given: {0}).",
    "  Freiheitsgrade:    {0} (frei: {1})": "  Degrees of freedom: {0} (free: {1})",
    "  Zeit je Iteration: {0} s": "  Time per iteration: {0} s",
    "  Zeit gesamt:       {0} bei {1} Iterationen": "  Total time:         {0} for {1} iterations",
    "  Messbereich:       {0} bis {1} Elemente, Streckung {2}x": (
        "  Measuring range:    {0} to {1} elements, stretch {2}x"
    ),
    "  Exponent:          {0}": "  Exponent:          {0}",
    "  Warnung: {0}": "  Warning: {0}",
    "alle {0} Iterationen": "every {0} iterations",
    "Es gibt {0} Festigkeitswerte, aber {1} Ableitungen.": (
        "There are {0} strength values, but {1} derivatives."
    ),
    "Das Konvergenzfenster braucht mindestens zwei Iterationen, angegeben sind {0}.": (
        "The convergence window needs at least two iterations (received {0})."
    ),
    "Festigkeitsbedingung {0} (Grenze {1})": "Strength constraint {0} (limit {1})",
    "  Vernetzen im eigenen Prozess gescheitert ({0}); hier vernetzt.": (
        "  Meshing in a separate process failed ({0}); meshed here instead."
    ),
    "{0} relativ": "{0} relative",
    "Stütze unter geschützten Zonen {0} (Grenze {1})": (
        "Support under protected regions {0} (limit {1})"
    ),
    "frei {0} GB": "free {0} GB",
    "Das Dichtefeld braucht {0} Elemente, angegeben sind {1}.": (
        "The density field needs {0} elements (received {1})."
    ),
    "  Zonen vorbereitet ({0} s)": "  Zones prepared ({0} s)",
    "  CAD-Geometrie eingesetzt, Netzvolumen {0} mm^3": (
        "  CAD geometry inserted, mesh volume {0} mm^3"
    ),
    "  ACHTUNG: {0}": "  ATTENTION: {0}",
    "  CAD-Boolean gescheitert: {0}": "  CAD boolean failed: {0}",
    "Profil '{0}' (Quelle unbekannt)": "Profile '{0}' (source unknown)",
    "  Gitter:        {0} x {1} x {2} = {3} Elemente, Voxelkante {4} mm": (
        "  Grid:          {0} x {1} x {2} = {3} elements, voxel size {4} mm"
    ),
    "  Zielmasse:     {0} g": "  Target mass:   {0} g",
    "  {0} nach {1} Iterationen, {2} min{3}": "  {0} after {1} iterations, {2} min{3}",
    "  Netz: {0} mm^3 gegen {1} mm^3 Ziel, Masse {2} g": (
        "  Mesh: {0} mm^3 against {1} mm^3 target, mass {2} g"
    ),
    "\nGeschrieben nach '{0}':": "\nWritten to '{0}':",
    "\nUrteil: {0}\n{1}": "\nVerdict: {0}\n{1}",
    "  Bauteillage:   {0}": "  Orientation:   {0}",
    "  Mindestdicke:  {0}": "  Min. thickness: {0}",
    "  Warnung:       {0}": "  Warning:       {0}",
    "  Markerdateien: Einheit {0} ({1})": "  Marker files: unit {0} ({1})",
    "  GESCHEITERT: {0}": "  FAILED: {0}",
    "{0} ({1} aktiv)": "{0} ({1} active)",
    "{0} beanstandete Stelle(n)": "{0} spot(s) with findings",
    "{0} Tetraeder": "{0} tetrahedra",
    "Voxelkante {0}, {1} Elemente": "voxel size {0}, {1} elements",
    "{0} Rechenzeit, erstellt {1}": "{0} computing time, created {1}",
    "Iteration {0}": "Iteration {0}",
    "{0} Iterationen": "{0} iterations",
    "  Schicht {0}": "  Layer {0}",
    "{0}, Spanne {1}": "{0}, span {1}",
    "{0} bei ({1}, {2}) mm, z = {3} mm": "{0} at ({1}, {2}) mm, z = {3} mm",
    "{0} weitere": "{0} more",
    "Bereich {0} (niedriger Materialwert) bis {1} (hoher); Sicherheitsfaktor eingerechnet": (
        "range {0} (low material value) to {1} (high); safety factor included"
    ),
    "Lastfall {0}, Element {1}": "load case {0}, element {1}",
    "bei ({0}, {1}, {2}) mm": "at ({0}, {1}, {2}) mm",
    "{0} % Reduktion": "{0} % reduction",
    "Auslastung {0} -- {1}": "utilisation {0} -- {1}",
    "{0} -> {1} ({2}-fach)": "{0} -> {1} ({2} times)",
    "Vorhergesagt bei {0}": "predicted at {0}",
    "{0} Merkmale": "{0} features",
    "STEP-Export nach '{0}' ...": "STEP export to '{0}' ...",
    "Die Ausnahmemaske braucht einen Wert je Element ({0}), angegeben sind {1}.": (
        "The exclusion mask needs one value per element ({0}) (received {1})."
    ),
    "Die Spannungen brauchen einen Wert je Element ({0}), angegeben sind {1}.": (
        "The stresses need one value per element ({0}) (received {1})."
    ),
    "Es braucht einen Wert je Tetraeder ({0}), angegeben sind {1}.": (
        "One value per tetrahedron ({0}) is needed (received {1})."
    ),
    "Die Dichte braucht einen Wert je Element ({0}), angegeben sind {1}.": (
        "The density needs one value per element ({0}) (received {1})."
    ),
    "Das Verschiebungsfeld braucht {0} Freiheitsgrade, angegeben sind {1}.": (
        "The displacement field needs {0} degrees of freedom (received {1})."
    ),
    "Die Skalierung braucht einen Wert je Element ({0}), angegeben sind {1}.": (
        "The scaling needs one value per element ({0}) (received {1})."
    ),
    "Die Maske braucht {0} Elemente, angegeben sind {1}.": (
        "The mask needs {0} elements (received {1})."
    ),
    "Der Kraftvektor braucht {0} Freiheitsgrade, angegeben sind {1}.": (
        "The force vector needs {0} degrees of freedom (received {1})."
    ),
    "Die {0} muss positiv sein, angegeben sind {1} g.": (
        "The {0} must be positive, given are {1} g."
    ),
    "Die Ausdehnung muss drei positive Zahlen sein: {0}.": (
        "The extent must be three positive numbers: {0}."
    ),
    "Ebene {0} x {1} mm, Normale {2}, Mitte {3}, Abweichung {4} mm aus {5} Dreiecken": (
        "Plane {0} x {1} mm, normal {2}, centre {3}, deviation {4} mm from {5} triangles"
    ),
    "Zylinder r = {0} mm um {1}": "Cylinder r = {0} mm around {1}",
    "Hohlzylinder {0} bis {1} mm um {2}": "Hollow cylinder {0} to {1} mm around {2}",
    "Senkung {0}°, r = {1} bis {2} mm um {3}": "Countersink {0}°, r = {1} to {2} mm around {3}",
    "Senkung {0}°, Schale {1} mm um {2}": "Countersink {0}°, shell {1} mm around {2}",
    "Quader {0} bis {1}": "Box {0} to {1}",
    "Ebene durch {0}, Normale {1}": "Plane through {0}, normal {1}",
    "Markerdatei {0}": "Marker file {0}",
    "Quader {0} mm um {1}": "Box {0} mm around {1}",
    "Die Kraft '{0}' braucht drei endliche Zahlen in N.": (
        "The force '{0}' needs three finite numbers in N."
    ),
    "{0} * Voxelkante {1} mm (Faustregel [A])": "{0} * voxel size {1} mm (rule of thumb [A])",
    "{0} mm (ohne Wirkung)": "{0} mm (no effect)",
    "Ich empfehle {0} (geringste Beanspruchung zwischen den Schichten).": (
        "I recommend {0} (lowest interlayer loading)."
    ),
    "Berechne {0}": "Calculating {0}",
    "3D-Modell ({0})": "3D model ({0})",
    "FEHLER: {0}": "ERROR: {0}",
    "Markiert: {0} -- {1}": "Marked: {0} -- {1}",
    "Bearbeitet: {0} '{1}'.": "Edited: {0} '{1}'.",
    "{0} Ergebnisse in '{1}'.": "{0} Results in '{1}'.",
    "Ergebnis exportiert: {0}": "Result exported: {0}",
    "\n\nProtokoll: {0}": "\n\nLog: {0}",
    "Gespeichert: {0}": "Saved: {0}",
    "Nicht messbar: {0}": "Not measurable: {0}",
    "Markiert: symmetrie -- {0}": "Marked: symmetry -- {0}",
    "Senkung {0}°, r = {1} bis {2}": "Countersink {0}°, r = {1} to {2}",
    "Ebene durch {0}": "Plane through {0}",
    "  Kalibrieren bei {0} mm ...": "  Calibrating at {0} mm ...",
    "Unbekannte Spannungsseite '{0}'.": "Unknown stress side '{0}'.",
    "{0} '{1}': am Netz ({2} mm)": "{0} '{1}': on the mesh ({2} mm)",
    "Nicht gerechnet: {0}": "Not calculated: {0}",
    "{0} x Voxelkante (hier {1} mm)": "{0} x voxel size (here {1} mm)",
    "{0} mm (hier {1} mm)": "{0} mm (here {1} mm)",
    "(NACHBARLAGEN + 2) x Voxelkante (hier {0} mm)": (
        "(NACHBARLAGEN + 2) x voxel size (here {0} mm)"
    ),
    "{0} x Diagonale": "{0} x diagonal",
    "bis {0} x Tetraederkante": "up to {0} x tetrahedron edge",
    "Das Nachweisnetz hat auch im {0}. Versuch einen Mangel: {1}.": (
        "The verification mesh still has a defect after attempt {0}: {1}."
    ),
    "Winzige lose Teile im Nachweisnetz: {0}. Sie tragen nichts und wurden weggelassen.": (
        "Tiny loose pieces in the verification mesh: {0}. They carry no load and were left out."
    ),
    "Größere lose Teile im Nachweisnetz: {0}. Ohne eigenes Lager sind Verformung und Knicken "
    "dort nicht verlässlich.": (
        "Larger loose pieces in the verification mesh: {0}. Without a fixture of their own, "
        "deformation and buckling are not reliable there."
    ),
    "{0} entartete Tetraeder": "{0} degenerate tetrahedra",
    "es liegt an einer Stelle {0} mm neben der Oberfläche des Bauteils": (
        "in one place it lies {0} mm off the surface of the part"
    ),
    "Tschebyschow Grad {0}": "Chebyshev degree {0}",
    ", {0} Iterationen, Restresiduum {1}": ", {0} iterations, residual {1}",
    "  Lastfall {0}: Auslastung {1} am Netz": "  Load case {0}: utilisation {1} on the mesh",
    "Die Rechnung am Netz scheiterte: {0}": "The calculation on the mesh failed: {0}",
    (
        "Nachgiebigkeit Voxelmodell {0} N*mm, fertiges Netz {1} N*mm ({2}); "
        "Volumen {3}; {4} gegen {5} Freiheitsgrade, {6} Tetraeder"
    ): (
        "Compliance voxel model {0} N*mm, finished mesh {1} N*mm ({2}); volume "
        "{3}; {4} against {5} degrees of freedom, {6} tetrahedra"
    ),
    "Nicht ablegbar: {0}": "Cannot be stored: {0}",
    "Die Teilung muss je Richtung mindestens 1 sein: {0}": (
        "The division must be at least 1 per direction: {0}"
    ),
    "Die Verschiebung braucht einen Wert je Freiheitsgrad ({0}), angegeben sind {1}.": (
        "The displacement needs one value per degree of freedom ({0}) (received {1})."
    ),
    # Nachtrag aus dem Protokoll (27.11.2026)
    "{0}, frei {1} GB.": "{0}, {1} GB free.",
    "Beim Abbruch eingehalten: {0}": "Met at termination: {0}",
    "Beim Abbruch: {0}": "At termination: {0}",
    # Lose Körper ohne Anker (28.11.2026)
    (
        "{0} lose Splitter oder Körper wurden aus dem Netz entfernt (unter {1} "
        "mm^3, vier Voxelvolumina, oder ohne Lager, Last oder geschützte Zone), "
        "zusammen {2} mm^3 von {3} mm^3 ({4} %). Sie hingen nirgends am Bauteil "
        "und trugen nichts; meist ist eine sehr dünne Rippe beim Glätten zerrissen."
    ): (
        "{0} loose fragments or bodies were removed from the mesh (below {1} "
        "mm^3, four voxel volumes, or without fixture, load or protected region), "
        "together {2} mm^3 of {3} mm^3 ({4} %). They were not attached to the "
        "part anywhere and carried nothing; usually a very thin rib tore during smoothing."
    ),
    # Riss beim Glätten (31.12.2026)
    (
        "Beim Glätten wäre eine dünne Verbindung gerissen. Das Bauteil wurde deshalb "
        "schwächer geglättet (Breite {0} Voxelkanten)."
    ): (
        "Smoothing would have torn a thin connection. The part was therefore smoothed "
        "less (width {0} voxel edges)."
    ),
    (
        "{0} dünne Verbindung(en) des Entwurfs sind beim Glätten gerissen und fehlen im "
        "Netz. Der Nachweis rechnet ohne sie. Eine kleinere Glättung oder eine kleinere "
        "Voxelkante hilft."
    ): (
        "{0} thin connection(s) of the design tore during smoothing and are missing from "
        "the mesh. The verification calculates without them. Less smoothing or a smaller "
        "voxel edge helps."
    ),
    "über {0} Voxelkanten": "above {0} voxel edges",
    # Feldglättung (28.11.2026)
    (
        "Die Glättung des Dichtefelds muss eine Breite von null oder mehr "
        "Voxelkanten haben, angegeben ist {0}."
    ): (
        "The smoothing of the density field must have a width of zero or more "
        "voxel edges (received {0})."
    ),
    # Feldglättung, Auflage (28.11.2026)
    "{0} Filterbreiten": "{0} filter widths",
    # Rundung einstellbar (28.11.2026)
    "Das Feld 'experte.feldglaettung_voxel' darf höchstens {0} sein, angegeben ist {1}.": (
        "The field 'experte.feldglaettung_voxel' may be at most {0} (received {1})."
    ),
    "Das Feld 'experte.feldglaettung_voxel' muss eine Zahl ab 0 sein, angegeben ist {0}.": (
        "The field 'experte.feldglaettung_voxel' must be a number of 0 or more (received {0})."
    ),
    "Gauß, sigma {0} Voxelkanten ({1} mm, {2})": "Gaussian, sigma {0} voxel edges ({1} mm, {2})",
    "{0} Voxelkanten (etwa {1} mm)": "{0} voxel edges (about {1} mm)",
    # Neu fertigstellen (28.11.2026)
    (
        "Der Verlauf passt nicht zum Entwurf: Der Entwurf steht nach {0} "
        "Iterationen, die letzte Zeile des Verlaufs ist Iteration {1}."
    ): (
        "The history does not match the design: the design stands after {0} "
        "iterations, the last line of the history is iteration {1}."
    ),
    "Der Verlauf {0} ist nicht vorhanden.": "The history {0} does not exist.",
    "Zeile {0} im Verlauf {1} ist keine Protokollzeile: {2}": (
        "Line {0} in the history {1} is not a log line: {2}"
    ),
    (
        "\nNeu fertigstellen aus '{0}': keine neue Iteration, Entwurf nach {1} Iter"
        "ationen; nur Abschluss, Netz, Prüfungen und Bericht."
    ): (
        "\nFinishing again from '{0}': no new iteration, design after {1} iteration"
        "s; only completion, mesh, checks and report."
    ),
    (
        "Der Lauf '{0}' gehört nicht zu dieser Aufgabe: {1}. Neu fertigstellen "
        "geht nur, wenn sich außer Rundung und Glättungsschritten nichts "
        "geändert hat; sonst neu rechnen."
    ): (
        "The run '{0}' does not belong to this task: {1}. Finishing again only "
        "works if nothing but rounding and smoothing steps has changed; "
        "otherwise recalculate."
    ),
    (
        "Der Lauf '{0}' lässt sich nicht neu fertigstellen: Ihm fehlt der "
        "gespeicherte Entwurf ({1}) oder der Verlauf. Läufe von vor dem "
        "28.11.2026 tragen ihn nicht; dann hilft nur neu rechnen."
    ): (
        "The run '{0}' cannot be finished again: it lacks the saved design ({1}) "
        "or the history. Runs from before 28.11.2026 do not carry it; then only "
        "recalculating helps."
    ),
    # Bolzenlager (12.12.2026)
    (
        "Das Lager '{0}' mischt x, y, z mit radial, axial, tangential. Ein Lager sperrt entweder "
        "Achsen des Bauteils oder Richtungen zur Bohrungsachse."
    ): (
        "The fixture '{0}' mixes x, y, z with radial, axial, tangential. A fixture fixes "
        "either axes of the part or directions relative to the hole axis."
    ),
    (
        "Das Lager '{0}' sperrt '{1}'. Radial, axial und tangential gibt es nur bei einem Lager, "
        "das ausschließlich Bohrungen hält."
    ): (
        "The fixture '{0}' fixes '{1}'. Radial, axial and tangential exist only for a "
        "fixture that holds nothing but holes."
    ),
    (
        "Das Bolzenlager '{0}' in {1} braucht Bohrungen (Auswahl 'zylinder'); radial, axial und "
        "tangential beziehen sich auf deren Achse."
    ): (
        "The pin fixture '{0}' in {1} needs holes (selection 'zylinder'); radial, axial and "
        "tangential refer to their axis."
    ),
    (
        "Das Lager '{0}' in {1} mischt x, y, z mit Richtungen eines Bolzenlagers ({2}). Ein "
        "Lager sperrt entweder Achsen des Bauteils oder Richtungen zur Bohrungsachse; für beides "
        "zwei Lager anlegen."
    ): (
        "The fixture '{0}' in {1} mixes x, y, z with directions of a pin fixture ({2}). A "
        "fixture fixes either axes of the part or directions relative to the hole axis; for "
        "both, create two fixtures."
    ),
    (
        "Die Richtung '{0}' in {1} ('{2}') gibt es nicht. Möglich sind {3} oder für ein "
        "Bolzenlager {4}."
    ): (
        "The direction '{0}' in {1} ('{2}') does not exist. Possible are {3} or, for a pin "
        "fixture, {4}."
    ),
    (
        "Lastfall {0} greift an einem Bolzenlager in gesperrter Richtung an. Dort würde die "
        "Kraft unmittelbar in den Bolzen laufen und wäre wirkungslos."
    ): (
        "Load case {0} acts on a pin fixture in a fixed direction. There the force would go "
        "straight into the pin and have no effect."
    ),
    (
        "Ein Bolzenlager sperrt eine oder mehrere der Richtungen {0}, jede höchstens einmal; "
        "angegeben ist {1}."
    ): ("A pin fixture fixes one or more of the directions {0}, each at most once; given is {1}."),
    "Schräge Sperren brauchen je Knoten eine 3x3-Matrix: {0} Knoten, Blöcke der Form {1}.": (
        "Oblique constraints need a 3x3 matrix per node: {0} nodes, blocks of shape {1}."
    ),
    "Schräge Sperren liegen außerhalb der Knoten 0 bis {0}.": (
        "Oblique constraints lie outside nodes 0 to {0}."
    ),
    (
        "Bolzenlager ({0}): {1} von {2} Knoten liegen auch in einem festen Lager; dort hält das "
        "feste Lager."
    ): (
        "Pin fixtures ({0}): {1} of {2} nodes also lie in a fixed fixture; the fixed fixture "
        "holds there."
    ),
    (
        "Das Bauteil kann sich mit diesen Lagern frei bewegen: {0} ({1}, {2}, {3}) "
        "(CAD-Koordinaten) hält nichts. Ein Bolzenlager lässt die Drehung um den Bolzen frei "
        "(und ohne 'axial' auch das Gleiten entlang); dafür braucht das Bauteil ein zweites "
        "Lager, etwa eine zweite Bohrung oder eine feste Fläche."
    ): (
        "The part can move freely with these fixtures: nothing holds it {0} ({1}, {2}, {3}) "
        "(CAD coordinates). A pin fixture leaves the rotation about the pin free (and "
        "without 'axial' also the sliding along it); the part then needs a second fixture, "
        "for example a second hole or a fixed face."
    ),
    (
        "Kraft '{0}': {1} Knoten der Fläche liegen am Bolzenlager; ihre Last in gesperrter "
        "Richtung trägt der Bolzen ({2} der Knotenkräfte)."
    ): (
        "Force '{0}': {1} nodes of the face lie on the pin fixture; the pin carries their "
        "load in the fixed direction ({2} of the nodal forces)."
    ),
    (
        "Die Bolzenlager brauchen je Knoten eine radiale Richtung (oder eine Nullzeile): {0} "
        "Knoten, Richtungen der Form {1}."
    ): (
        "The pin fixtures need a radial direction (or a zero row) per node: {0} nodes, "
        "directions of shape {1}."
    ),
    (
        "Der Bolzenkontakt braucht je Knoten einen 3x3-Projektor und eine Richtung: {0} Knoten, "
        "Projektoren {1}, Richtungen {2}."
    ): (
        "The pin contact needs a 3x3 projector and a direction per node: {0} nodes, "
        "projectors {1}, directions {2}."
    ),
    (
        "Der Kontakt am Bolzenlager kommt nicht zur Ruhe: Die Menge der anliegenden Wandknoten "
        "pendelt (nach {0} Lösungen). Bitte die Lager prüfen."
    ): (
        "The contact at the pin fixture does not settle: the set of wall nodes in contact "
        "oscillates (after {0} solves). Please check the fixtures."
    ),
    (
        "Der Kontakt am Bolzenlager steht nach {0} Lösungen noch nicht still. Bitte die Lager "
        "prüfen."
    ): (
        "The contact at the pin fixture has not settled after {0} solves. Please check the "
        "fixtures."
    ),
    "Die Kontaktmenge hat {0} Einträge für {1} Knoten.": (
        "The contact set has {0} entries for {1} nodes."
    ),
    (
        "Am Bolzenlager bleiben {0} N Zug stehen: Ohne sie wäre das Bauteil frei beweglich. Die "
        "Lagerung hängt an einem Bolzen, der zieht; bitte die Lager prüfen."
    ): (
        "{0} N of tension remain at the pin fixture: without them the part could move freely."
        " The fixture relies on a pin that pulls; please check the fixtures."
    ),
    (
        "Mit einem Operator je Lastfall gehört auch je Lastfall ein Löser dazu: {0} Lastfälle, "
        "{1} Operatoren."
    ): (
        "With one operator per load case, one solver per load case is needed as well: {0} "
        "load cases, {1} operators."
    ),
    (
        "  Lastfall {0}: Am Bolzen bleiben {1} N Zug stehen; ohne sie wäre das Bauteil frei "
        "beweglich (Lager prüfen)."
    ): (
        "  Load case {0}: {1} N of tension remain at the pin; without them the part could "
        "move freely (check the fixtures)."
    ),
    "  Lastfall {0}: Bolzenkontakt nach {1} Lösungen in Ruhe": (
        "  Load case {0}: pin contact settled after {1} solves"
    ),
    "Bindungen: {0} Knoten, aber Richtungen der Form {1}.": (
        "Constraints: {0} nodes, but directions of shape {1}."
    ),
    "CalculiX brach in Lastfall {0} ab (Rückgabe {1}).\nLetzte Ausgabe:\n{2}": (
        "CalculiX aborted in load case {0} (return code {1}).\nLast output:\n{2}"
    ),
    (
        "Die Bindungen am Knoten {0} sind linear abhängig ({1} Richtungen, Rang {2}); fasse sie "
        "vorher zusammen."
    ): (
        "The constraints at node {0} are linearly dependent ({1} directions, rank {2}); "
        "combine them first."
    ),
    "Die Feder am Knoten {0} hängt an keinem Element.": (
        "The spring at node {0} is not attached to any element."
    ),
    "Eine Kantenmitte trifft keinen Knoten der Basis ({0} mm).": (
        "An edge midpoint does not hit any node of the basis ({0} mm)."
    ),
    "Elemente der Form {0}: erwartet sind 8 (C3D8) oder 10 (C3D10) Knoten je Element.": (
        "Elements of shape {0}: 8 (C3D8) or 10 (C3D10) nodes per element are expected."
    ),
    "Die Auslastung ist keine brauchbare Zahl: {0}.": (
        "The utilisation is not a usable number: {0}."
    ),
    "Die Festigkeit hält nicht: Auslastung {0} bei {1} % Gewichtsreduktion (Grenze 1,0).": (
        "The strength is not sufficient: utilisation {0} at {1} % weight reduction (limit 1.0)."
    ),
    (
        "Weniger Gewichtsreduktion geht nicht: Die Reduktion steht schon an der Untergrenze von "
        "{0} %. Ändern müssen sich Last, Werkstoff, Lagerung, Druckausrichtung oder Entwurfsraum."
    ): (
        "A lower weight reduction is not possible: the reduction is already at the lower limit "
        "of {0} %. Load, material, fixtures, print orientation or design space must change."
    ),
    "{0} Empfohlen sind {1} % Gewichtsreduktion. Das ist eine Schätzung: {2}": (
        "{0} Recommended: {1} % weight reduction. This is an estimate: {2}"
    ),
    "\nWeiter ab '{0}' mit {1} % Gewichtsreduktion, Iteration {2} bis höchstens {3}:": (
        "\nContinuing from '{0}' with {1} % weight reduction, iteration {2} to at most {3}:"
    ),
    (
        "Ab dem Lauf '{0}' lässt sich nicht weiterrechnen: Ihm fehlt der gespeicherte "
        "Optimiererstand ({1}). Bitte neu rechnen."
    ): (
        "Cannot continue from run '{0}': its saved optimiser state ({1}) is missing. Please "
        "calculate again."
    ),
    "Der Lauf '{0}' gehört nicht zu dieser Aufgabe: ": "Run '{0}' does not belong to this task: ",
    (
        "Der Lauf '{0}' ist älter als das Weiterrechnen mit neuem Ziel; ob sich außer der "
        "Gewichtsreduktion nichts geändert hat, lässt sich an ihm nicht prüfen. Bitte neu rechnen."
    ): (
        "Run '{0}' is older than continuing with a new target; whether nothing but the weight "
        "reduction has changed cannot be checked on it. Please calculate again."
    ),
    (
        "Der Lauf mit Festigkeitsbedingung wurde verworfen (G = {0} bei einer Grenze von 1,0): "
        "Beim bestellten Volumen war die Bedingung nicht einzuhalten. Abgeliefert ist ein Entwurf "
        "ohne Bedingung."
    ): (
        "The run with strength constraint was discarded (G = {0} at a limit of 1.0): the "
        "constraint could not be met at the requested volume. Delivered is a design without "
        "the constraint."
    ),
    "statt der bestellten {0} %. {1} Das Ziel der Konfiguration bleibt unverändert.": (
        "instead of the requested {0} %. {1} The target of the configuration stays unchanged."
    ),
    "Die Empfehlung des Laufs ließ sich nicht lesen: {0}": (
        "The recommendation of the run could not be read: {0}"
    ),
    "Die Verformungsgrenze muss eine positive Zahl in mm sein, angegeben ist {0}.": (
        "The deformation limit must be a positive number in mm (received {0})."
    ),
    "Es gibt {0} Lastfälle, aber {1} Verformungsbedingungen.": (
        "There are {0} load cases but {1} deformation constraints."
    ),
    (
        "Es gibt {0} Lastfälle, aber {1} Verformungsbedingungen -- je Lastfall gehört genau eine "
        "dazu."
    ): (
        "There are {0} load cases but {1} deformation constraints -- each load case needs exactly "
        "one."
    ),
    "  Verformung:     höchstens {0} mm an den Lastflächen": (
        "  Deformation:    at most {0} mm at the loaded faces"
    ),
    "                  im Lauf {0} mm": "                  in the run {0} mm",
    "Schon das voll gefüllte Bauteil verformt sich um {0} mm, erlaubt sind {1} mm.": (
        "Even the completely filled part deforms by {0} mm; {1} mm are allowed."
    ),
    "{0} Die Verformungsgrenze ist wahrscheinlich nicht erreichbar.": (
        "{0} The deformation limit can probably not be reached."
    ),
    (
        "{0} Die Verformungsgrenze ist damit nicht erreichbar: Erhöhe sie, oder ändere Last, "
        "Werkstoff, Lager oder Entwurfsraum."
    ): (
        "{0} The deformation limit can therefore not be reached: increase it, or change the load, "
        "material, fixtures or design space."
    ),
    "Das fertige Bauteil verformt sich um {0} mm, erlaubt sind {1} mm.": (
        "The finished part deforms by {0} mm; {1} mm are allowed."
    ),
    (
        "{0} In der Optimierung war die Grenze eingehalten, das fertige Bauteil ist "
        "nachgiebiger. Ein weiterer Lauf rechnet deshalb strenger (mit {1})."
    ): (
        "{0} The limit was met in the optimization, but the finished part is more flexible. "
        "Another run therefore uses a stricter limit ({1})."
    ),
    (
        "{0} Mit so wenig Material war die Grenze nicht zu erreichen. Empfohlen sind {1} % "
        "Gewichtsreduktion, das ist eine Schätzung. Ein weiterer Lauf rechnet mit der Grenze {2}."
    ): (
        "{0} The limit could not be reached with so little material. A weight reduction of {1} % "
        "is recommended; this is an estimate. Another run uses the limit {2}."
    ),
    "{0} Grad": "{0} degrees",
    "{0} im Lastfall {1}, erlaubt sind {2}": "{0} in load case {1}, {2} allowed",
    "Grenze {0}: {1}": "Limit {0}: {1}",
    "{0}; im Lastfall {1}, {2}": "{0}; in load case {1}, {2}",
    "Verformung im Lauf {0} mm (Grenze {1} mm)": "Deformation in the run {0} mm (limit {1} mm)",
    (
        "Die Blockmatrix braucht eine quadratische Matrix mit drei Freiheitsgraden je Knoten, "
        "angegeben ist {0}."
    ): (
        "The block matrix needs a square matrix with three degrees of freedom per node, "
        "but {0} was given."
    ),
    "Vektor und Ergebnisfeld müssen {0} Werte haben, angegeben sind {1} und {2}.": (
        "Vector and result array must have {0} values, but {1} and {2} were given."
    ),
    "Vektor und Ergebnisfeld müssen {0} und {1} Werte haben, angegeben sind {2} und {3}.": (
        "Vector and result array must have {0} and {1} values, but {2} and {3} were given."
    ),
    (
        "Vektor und Ergebnisfeld brauchen denselben Zahlentyp float32 oder float64, angegeben "
        "sind {0} und {1}."
    ): (
        "Vector and result array need the same number type, float32 or float64, but {0} and {1} "
        "were given."
    ),
    "'so_leicht_wie_moeglich' muss true oder false sein, angegeben ist {0}.": (
        "'so_leicht_wie_moeglich' must be true or false, but {0} was given."
    ),
    "\nRunde {0} von höchstens {1}: {2} % Gewichtsreduktion": (
        "\nRound {0} of at most {1}: {2} % weight reduction"
    ),
    "Das Bauteil zerfällt in {0} lose Teile.": "The part falls apart into {0} loose pieces.",
    "Das leichteste Ergebnis, das hält, hat {0} % Gewichtsreduktion.": (
        "The lightest result that holds has {0} % weight reduction."
    ),
    "Der Lauf '{0}' trägt keine Messwerte für die Suche.": (
        "The run '{0}' contains no measured values for the search."
    ),
    "Die Kennzahl '{0}' ist keine brauchbare Zahl: {1}.": (
        "The ratio '{0}' is not a usable number: {1}."
    ),
    "Der Lauf ließ sich nicht benennen: {0}": "The run could not be named: {0}",
    "Die Verformung des voll gefüllten Bauteils ließ sich nicht rechnen: {0}": (
        "The deformation of the completely filled part could not be calculated: {0}"
    ),
    "  Die Schnellanalyse liefert keinen Startwert: {0}": (
        "  The quick analysis provides no starting value: {0}"
    ),
    (
        "Die Festigkeit mit deinem Sicherheitsfaktor ist zu {0} % ausgenutzt. Mit weniger Material "
        "wird es nicht fester."
    ): (
        "The strength with your safety factor is {0} % used. Less material does not make it "
        "stronger."
    ),
    "  Das volle Bauteil ließ sich nicht prüfen: {0}": (
        "  The completely filled part could not be checked: {0}"
    ),
    "  Ja, die Festigkeit ist zu {0} % ausgenutzt.": "  Yes, the strength is {0} % used.",
    "Die nächste Runde ließ sich nicht rechnen: {0}": "The next round could not be calculated: {0}",
    "{0} % Gewichtsreduktion: hält.": "{0} % weight reduction: holds.",
    "{0} % Gewichtsreduktion: hält nicht.": "{0} % weight reduction: does not hold.",
    "{0} % Gewichtsreduktion: nicht geprüft.": "{0} % weight reduction: not checked.",
    "Ausgenutzt: Festigkeit {0} %, Verformung {1} %.": "Used: strength {0} %, deformation {1} %.",
    "Ausgenutzt: Festigkeit {0} %, Verformung {1} %, Knicken {2} %.": (
        "Used: strength {0} %, deformation {1} %, buckling {2} %."
    ),
    (
        "{0} nennt 'verschiebung_richtung' ohne 'verschiebung_mm'. Die Richtung gehört zu "
        "einer Grenze für die Verschiebung."
    ): (
        "{0} gives 'verschiebung_richtung' without 'verschiebung_mm'. The direction "
        "belongs to a limit for the displacement."
    ),
    "{0}: Das Feld 'verschiebung_richtung' muss eines von {1} sein, angegeben ist {2}.": (
        "{0}: the field 'verschiebung_richtung' must be one of {1}; given is {2}."
    ),
    (
        "{0}: Die Verschiebung soll in Kraftrichtung zählen, die Last ist aber ein reines "
        "Moment und hat keine. Wähle alle Richtungen oder eine Achse."
    ): (
        "{0}: the displacement is to be counted along the force, but the load is a pure "
        "moment and has no direction. Choose all directions or an axis."
    ),
    "Kraft '{0}': Die Richtung '{1}' der Verschiebungsgrenze passt nicht zu ihren Vektoren.": (
        "Force '{0}': the direction '{1}' of the displacement limit does not match its vectors."
    ),
    "Unbekannte Richtung '{0}' für die Verschiebung.": (
        "Unknown direction '{0}' for the displacement."
    ),
    "{0}: Die Grenze muss eine positive Zahl in {1} sein, angegeben ist {2}.": (
        "{0}: the limit must be a positive number in {1}; given is {2}."
    ),
    (
        "Der Faktor auf die Grenzen für den Lauf ('grenzen_im_lauf') muss größer als 0 und "
        "höchstens 1 sein, angegeben ist {0}."
    ): (
        "The factor on the limits for the run ('grenzen_im_lauf') must be greater than 0 "
        "and at most 1; given is {0}."
    ),
    "Kraft '{0}', Grenze für die Verdrehung: {1}": "Force '{0}', rotation limit: {1}",
    "'{0}' verdreht sich am fertigen Bauteil um {1} Grad, erlaubt sind {2} Grad.": (
        "'{0}' rotates by {1} degrees on the finished part; {2} degrees are allowed."
    ),
    "'{0}' verschiebt sich am fertigen Bauteil um {1} mm, erlaubt sind {2} mm.": (
        "'{0}' moves by {1} mm on the finished part; {2} mm are allowed."
    ),
    "Schon am voll gefüllten Bauteil verdreht sich '{0}' um {1} Grad, erlaubt sind {2} Grad.": (
        "Even on the completely filled part, '{0}' rotates by {1} degrees; {2} degrees are allowed."
    ),
    "Schon am voll gefüllten Bauteil verschiebt sich '{0}' um {1} mm, erlaubt sind {2} mm.": (
        "Even on the completely filled part, '{0}' moves by {1} mm; {2} mm are allowed."
    ),
    "Grenzen an den Kräften im Lauf zu {0} % ausgenutzt": (
        "limits at the forces used to {0} % in the run"
    ),
    "                  im Lauf alle Grenzen mal {0}": (
        "                  in the run all limits times {0}"
    ),
    "  Grenze:         '{0}' verdreht sich höchstens {1} Grad": (
        "  Limit:          '{0}' rotates by at most {1} degrees"
    ),
    "  Grenze:         '{0}' verschiebt sich höchstens {1} mm": (
        "  Limit:          '{0}' moves by at most {1} mm"
    ),
    "'{0}' verdreht sich um {1}": "'{0}' rotates by {1}",
    "'{0}' verschiebt sich um {1}": "'{0}' moves by {1}",
    "Grenze {0}: {1}; im Lastfall {2}": "Limit {0}: {1}; in load case {2}",
    "Verdrehung von '{0}'": "Rotation of '{0}'",
    "Verschiebung von '{0}'": "Displacement of '{0}'",
    "höchstens {0} mm verschieben, {1}": "move by at most {0} mm, {1}",
    "höchstens {0}° verdrehen": "rotate by at most {0}°",
    "  Lastfall {0}: '{1}' verdreht sich um {2} Grad, erlaubt sind {3} Grad.": (
        "  Load case {0}: '{1}' rotates by {2} degrees; {3} degrees are allowed."
    ),
    "  Lastfall {0}: '{1}' verschiebt sich um {2} mm, erlaubt sind {3} mm.": (
        "  Load case {0}: '{1}' moves by {2} mm; {3} mm are allowed."
    ),
    (
        "Die Kräfte '{0}' und '{1}' im Lastfall {2} haben verschiedene Drehbereiche. "
        "Kräfte im selben Lastfall drehen sich gemeinsam: Gib beiden dieselben Winkel oder "
        "einer einen eigenen Lastfall."
    ): (
        "The forces '{0}' and '{1}' in load case {2} have different rotation ranges. "
        "Forces in the same load case rotate together: give both the same angles, or give "
        "one its own load case."
    ),
    (
        "Im Lastfall {0} wirkt die Kraft '{1}' in einem Winkelbereich und eine andere Last "
        "in beide Richtungen. Beides zusammen geht nicht: Lass eine davon nur in eine "
        "Richtung wirken oder gib ihr einen eigenen Lastfall."
    ): (
        "In load case {0}, the force '{1}' acts over an angle and another load acts in both "
        "directions. The two cannot be combined: let one of them act in one direction only, or "
        "give it its own load case."
    ),
    (
        "Der Angriffspunkt der Kraft '{0}' lässt sich nicht mitdrehen, weil die Auswahl "
        "keine Mitte hat. Lege die Kraft auf eine Bohrung oder eine ebene Fläche."
    ): (
        "The point of application of the force '{0}' cannot rotate with it because the "
        "selection has no center. Place the force on a hole or a flat face."
    ),
    (
        "Der Drehbereich darf höchstens eine ganze Umdrehung (360 Grad) umfassen, "
        "angegeben sind {0} Grad."
    ): ("The rotation range may cover at most one full turn (360 degrees); given are {0} degrees."),
    (
        "Der Drehbereich muss von einem kleineren zu einem größeren Winkel gehen, "
        "angegeben ist {0} bis {1} Grad."
    ): (
        "The rotation range must go from a smaller to a larger angle; given is {0} to {1} degrees."
    ),
    "Die Drehachse muss eine von {0} sein, angegeben ist {1}.": (
        "The rotation axis must be one of {0}; given is {1}."
    ),
    (
        "Die Kraft '{0}' liegt genau auf ihrer Drehachse; eine Drehung ändert nichts an "
        "ihr. Wähle eine andere Drehachse oder eine andere Kraftrichtung."
    ): (
        "The force '{0}' lies exactly on its rotation axis; a rotation does not change it. "
        "Choose another rotation axis or another force direction."
    ),
    (
        "Die Kraft '{0}' soll sich um die Achse ihrer Auswahl drehen, die Auswahl hat aber "
        "keine. Wähle X, Y oder Z als Drehachse."
    ): (
        "The force '{0}' is to rotate about the axis of its selection, but the selection "
        "has none. Choose X, Y or Z as the rotation axis."
    ),
    (
        "Die Last '{0}' hat einen Drehbereich, aber keine Kraft. Drehen lässt sich nur "
        "eine Kraft, kein Druck und kein reines Moment."
    ): (
        "The load '{0}' has a rotation range but no force. Only a force can rotate, not a "
        "pressure and not a pure moment."
    ),
    "dreht sich von {0}° bis {1}°": "rotates from {0}° to {1}°",
    "beide Richtungen, zurück {0} %": "both directions, back {0} %",
    "Winkel {0}° bis {1}°": "angle {0}° to {1}°",
    "je Abschnitt {0}°": "{0}° per sector",
    "Das Feld 'anzahl' in {0} muss eine ganze Zahl sein, angegeben ist {1}.": (
        "The field 'anzahl' in {0} must be an integer, given is {1}."
    ),
    "Das Feld 'gespiegelt' in {0} muss true oder false sein, angegeben ist {1}.": (
        "The field 'gespiegelt' in {0} must be true or false, given is {1}."
    ),
    "{0} Teilungen": "{0} sectors",
    "Die Drehsymmetrie braucht 2 bis {0} Teilungen, angegeben sind {1}.": (
        "The cyclic symmetry needs 2 to {0} sectors, {1} given."
    ),
    (
        "Die Drehsymmetrie ist unbrauchbar: Achse {0} (möglich 0, 1, 2), Mitte {1} mm, Winkel {2}."
    ): "The cyclic symmetry is unusable: axis {0} (possible 0, 1, 2), center {1} mm, angle {2}.",
    (
        "Drehsymmetrie: An {0} % des Bauteils fehlt in mindestens einem der {1} Abschnitte das "
        "Gegenstück, zum Beispiel weil dort eine Bohrung oder ein geschützter Bereich liegt. An "
        "diesen Stellen können die Abschnitte verschieden werden."
    ): (
        "Cyclic symmetry: for {0} % of the part the counterpart is missing in at least one of "
        "the {1} sectors, for example because a hole or a protected region lies there. The "
        "sectors may differ at these places."
    ),
    (
        "Der Frequenzbereich '{0}' geht von {1} bis {2} Hz. Das Ende muss über dem Anfang "
        "liegen, der Anfang bei 0 oder darüber und das Ende höchstens bei {3} Hz."
    ): (
        "The frequency range '{0}' goes from {1} to {2} Hz. The end must be above the start, the "
        "start at 0 or above and the end at {3} Hz at most."
    ),
    "Die verlangte Frequenz muss positiv sein, angegeben ist {0}.": (
        "The required frequency must be positive; given is {0}."
    ),
    "niedrigste Resonanzfrequenz im Lauf {0} Hz (verlangt über {1} Hz)": (
        "lowest resonance frequency in the run {0} Hz (required above {1} Hz)"
    ),
    "  Frei halten:    '{0}' von {1} bis {2} Hz": "  Keep free:      '{0}' from {1} to {2} Hz",
    "Das Bauteil schwingt bei {0} Hz mit; '{1}' soll von {2} bis {3} Hz frei bleiben": (
        "The part resonates at {0} Hz; '{1}' should stay free from {2} to {3} Hz"
    ),
    (
        "Darunter liegt eine Resonanzfrequenz bei {0}. Ein Motor läuft beim Hochdrehen kurz "
        "durch sie hindurch."
    ): (
        "There is a resonance frequency below it at {0}. A motor briefly passes through it while "
        "speeding up."
    ),
    "Sie liegt in '{0}' und sollte dort nicht liegen.": (
        "It lies within '{0}' and should not be there."
    ),
    "Darin schwingt das Bauteil mit: {0}": "The part resonates in it at: {0}",
    "{0}: {1} bis {2} Hz": "{0}: {1} to {2} Hz",
    "Das sind {0} bis {1} U/min.": "That is {0} to {1} rpm.",
    "P-Norm {0} über {1} Schwingungen, Gewicht {2}": (
        "P-norm {0} over {1} vibration modes, weight {2}"
    ),
}
