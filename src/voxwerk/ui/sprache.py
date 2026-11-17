"""Deutsch oder Englisch -- für Oberfläche und Bericht.

## Warum ein eigener Katalog und nicht gettext

`gettext` ist der übliche Weg, bringt aber eine Werkzeugkette mit: `.po`
schreiben, `.mo` übersetzen, beim Bauen mitliefern. Für zwei Sprachen und
ein paar hundert Texte ist das mehr Gerüst als Nutzen -- und es wäre eine
neue Abhängigkeit im Bauprozess.

Hier steht stattdessen eine Zuordnung von deutschem Text auf englischen.
Der **deutsche Text ist der Schlüssel**: Was nicht im Katalog steht, bleibt
deutsch. Das ist die ehrlichere Voreinstellung als ein leerer Platzhalter
-- ein Nutzer sieht dann einen deutschen Satz unter englischen, und nicht
nichts.

## Übersetzt wird an der Anzeigegrenze

Nicht an den 784 Stellen, an denen Text entsteht, sondern dort, wo er
sichtbar wird: im HTML-Erzeuger des Berichts und beim Beschriften der
Bedienteile. Das spart nicht nur Arbeit -- es hält die Engine frei von
Sprachfragen. Eine Fehlermeldung aus der Rechnung bleibt, was sie ist.

## Was hier **nicht** übersetzt wird

Sätze, in denen Zahlen stecken, entstehen erst zur Laufzeit und haben
keinen festen Schlüssel. Sie bleiben vorerst deutsch; der Umschalter sagt
das. Dasselbe gilt für die Meldungen der Engine -- das Konzept verlangt
deutsche Fehlermeldungen, und eine halb übersetzte Meldung wäre schlechter
als eine ganze.
"""

from __future__ import annotations

SPRACHEN: tuple[str, ...] = ("de", "en")
"""Die Kürzel, die `setze_sprache` annimmt."""

NAMEN: dict[str, str] = {"de": "Deutsch", "en": "English"}

_aktuell = "de"

KATALOG: dict[str, str] = {
    "Mehrfach": "Several",
    "Stellen gesammelt.": "places collected.",
    "Stellen gewählt: Die Definition gilt für alle zugleich.": (
        "places selected: the definition applies to all of them at once."
    ),
    (
        "Weitere mit Strg anklicken; ein Klick ohne Strg oder der Knopf noch einmal "
        "legt es auf allen an."
    ): "Click more with Ctrl; a click without Ctrl or the button again applies it to all.",
    (
        "Fläche im Bauteil anklicken. Mit Strg+Klick lassen sich mehrere Flächen oder Bohrungen "
        "sammeln; ein Klick ohne Strg (oder der Knopf noch einmal) legt es auf allen zugleich an. "
        "Gedreht wird mit gedrücktem Mausrad, verschoben mit der rechten Maustaste. Beides geht "
        "auch, während Strg gehalten wird."
    ): (
        "Click a face in the part. Ctrl+click collects several faces or holes; a click without "
        "Ctrl (or the button again) applies it to all at once. Rotate with the pressed mouse "
        "wheel, pan with the right mouse button; both also work while Ctrl is held."
    ),
    "bearbeiten": "edit",
    "Bearbeiten": "Edit",
    "geändert": "changed",
    "Hier liegen mehrere Definitionen. Welche soll bearbeitet werden?": (
        "Several definitions are here. Which one should be edited?"
    ),
    "Das hat mehr Angaben als das Fenster zeigt; die Liste öffnet sich.": (
        "This has more settings than the window shows; the list opens."
    ),
    "Fest": "Fixed",
    "symmetrisch (beide Seiten)": "symmetric (both sides)",
    "Kehrt die Richtung um: ins Bauteil oder nach außen.": (
        "Reverses the direction: into the part or outwards."
    ),
    (
        "Mehrere Flächen oder Bohrungen zusammen markieren, etwa bei einer Auflage oder "
        "Verschraubung: für eine Kraft, einen Druck, ein Moment, ein Lager oder ein "
        "Federlager. Nacheinander anklicken, dann den Knopf erneut drücken."
    ): (
        "Mark several faces or holes together, for example for a support or a bolted "
        "joint: for a force, a pressure, a moment, a support or a spring support. Click "
        "them one after another, then press the button again."
    ),
    (
        "Nacheinander die Flächen und Bohrungen anklicken, die zusammengehören. Danach "
        "den Knopf erneut drücken: Ein Dialog fragt, ob daraus eine Kraft, ein Druck, ein "
        "Moment, ein Lager oder ein Federlager wird. Lasten verteilt das Programm nach "
        "Fläche."
    ): (
        "Click the faces and holes that belong together, one after another. Then press "
        "the button again: a dialog asks whether they become a force, a pressure, a "
        "moment, a support or a spring support. Loads are distributed by area."
    ),
    "Mehrere Stellen": "Several places",
    ("Was soll auf den gesammelten Stellen gelten?"): (
        "What should apply to the collected places?"
    ),
    "Federlager": "Spring support",
    ("Druck in MPa (positiv drückt ins Bauteil):"): (
        "Pressure in MPa (positive pushes into the part):"
    ),
    ("Moment Mx, My, Mz in N mm, durch Leerzeichen getrennt:"): (
        "Moment Mx, My, Mz in N mm, separated by spaces:"
    ),
    (
        "Steifigkeit kx, ky, kz in N/mm für alle Stellen zusammen, durch Leerzeichen "
        "getrennt (null heißt: in der Richtung keine Feder):"
    ): (
        "Stiffness kx, ky, kz in N/mm for all places together, separated by spaces (zero "
        "means: no spring in that direction):"
    ),
    "Es werden genau 1 Zahl(en) gebraucht.": "Exactly 1 number(s) are needed.",
    "Es werden genau 3 Zahl(en) gebraucht.": "Exactly 3 number(s) are needed.",
    "Die Werte dürfen nicht negativ sein.": "The values must not be negative.",
    ("Mindestens ein Wert muss von null verschieden sein."): (
        "At least one value must differ from zero."
    ),
    "Kraft mehrfach": "Force on several",
    (
        "Eine Kraft auf mehrere Flächen oder Bohrungen zugleich, etwa bei einer Auflage "
        "oder Verschraubung. Nacheinander anklicken, dann den Knopf erneut drücken; das "
        "Programm verteilt die Kraft nach Fläche."
    ): (
        "A force on several faces or holes at once, for example for a support or a bolted "
        "joint. Click them one after another, then press the button again; the program "
        "distributes the force by area."
    ),
    (
        "Nacheinander die Flächen und Bohrungen anklicken, auf die sich die Kraft "
        "verteilen soll. Danach den Knopf erneut drücken: Betrag und Richtung fragt der "
        "Dialog, das Programm verteilt die Kraft nach Fläche."
    ): (
        "Click the faces and holes the force is to be distributed over, one after "
        "another. Then press the button again: the dialog asks for magnitude and "
        "direction, and the program distributes the force by area."
    ),
    "Stellen für die Kraft gesammelt.": "places collected for the force.",
    ("Weitere anklicken oder den Knopf erneut drücken, um die Kraft festzulegen."): (
        "Click more, or press the button again to set the force."
    ),
    "Stellen": "places",
    "verteilt nach Fläche": "distributed by area",
    "Fliehkraft": "Centrifugal force",
    "Fliehkraft ... (aus)": "Centrifugal force ... (off)",
    "Fliehkraft berücksichtigen": "Include centrifugal force",
    "Punkt der Achse": "Point on axis",
    "Richtung der Achse": "Direction of axis",
    "Drehzahl": "Rotational speed",
    (
        "Der Körper dreht sich um die Achse. Näherung: Die Fliehkraft des vollen "
        "Entwurfsraums wirkt als feste Last, das überschätzt die des fertigen Teils. Der "
        "Nachweis am Netz rechnet mit dem tatsächlichen Teil. Punkt und Richtung der "
        "Achse stehen in CAD-Koordinaten."
    ): (
        "The body rotates about the axis. Approximation: the centrifugal force of the "
        "full design space acts as a fixed load, which overestimates that of the finished "
        "part. The check on the mesh uses the actual part. Point and direction of the "
        "axis are in CAD coordinates."
    ),
    "SYMMETRIE": "SYMMETRY",
    "Mitte": "Middle",
    "Senkrecht": "Perpendicular",
    "Durch Linie": "Through line",
    "Symmetrie": "Symmetry",
    "Ebene durch Linie": "Plane through line",
    (
        "Zwei Flächen anklicken: Die Symmetrieebene liegt genau in der Mitte dazwischen. "
        "Die Flächen müssen parallel sein."
    ): (
        "Click two faces: the plane of symmetry lies exactly midway between them. The "
        "faces must be parallel."
    ),
    (
        "Zwei Punkte auf dem Bauteil anklicken: Die Symmetrieebene steht in der Mitte der "
        "Verbindungslinie, senkrecht zu ihr."
    ): (
        "Click two points on the part: the plane of symmetry stands at the middle of the "
        "connecting line, perpendicular to it."
    ),
    (
        "Zwei Punkte anklicken: Die Symmetrieebene enthält die Verbindungslinie. Ein "
        "Dialog fragt den Drehwinkel um die Linie."
    ): (
        "Click two points: the plane of symmetry contains the connecting line. A dialog "
        "asks for the rotation angle about the line."
    ),
    ("Erste Fläche anklicken; danach die zweite. Die Symmetrieebene liegt genau dazwischen."): (
        "Click the first face, then the second. The plane of symmetry lies exactly between them."
    ),
    ("Erste Fläche gemerkt. Jetzt die zweite, parallele Fläche anklicken."): (
        "First face noted. Now click the second, parallel face."
    ),
    (
        "Ersten Punkt auf dem Bauteil anklicken; danach den zweiten. Die Ebene steht "
        "senkrecht in der Mitte der Linie."
    ): (
        "Click the first point on the part, then the second. The plane stands "
        "perpendicular at the middle of the line."
    ),
    ("Erster Punkt gemerkt. Jetzt den zweiten Punkt anklicken."): (
        "First point noted. Now click the second point."
    ),
    (
        "Ersten Punkt auf dem Bauteil anklicken; danach den zweiten. Die Ebene enthält "
        "die Linie, der Drehwinkel wird danach gefragt."
    ): (
        "Click the first point on the part, then the second. The plane contains the line; "
        "the rotation angle is asked afterwards."
    ),
    (
        "Drehwinkel um die Linie in Grad. Bei 0 enthält die Ebene zusätzlich die "
        "Hochrichtung z des CAD; 90 steht quer dazu."
    ): (
        "Rotation angle about the line in degrees. At 0 the plane also contains the CAD "
        "up direction z; 90 stands across it."
    ),
    (
        "Gesamtsteifigkeit der Feder in dieser Richtung (CAD-Koordinaten), gleichmäßig auf die "
        "Fläche verteilt; null heißt: keine Feder."
    ): (
        "Total stiffness of the spring in this direction (CAD coordinates), spread evenly over "
        "the surface; zero means: no spring."
    ),
    "Gesperrt in": "Locked in",
    ("Gesperrte Richtungen des Lagers (CAD-Koordinaten). Ohne Haken: frei."): (
        "Locked directions of the support (CAD coordinates). Unchecked: free."
    ),
    "Druck": "Pressure",
    "Torsion": "Torsion",
    "Moment": "Moment",
    "Fernkraft und Moment ...": "Remote force and moment ...",
    "Fernkraft und Moment": "Remote force and moment",
    "Fernkraft am Punkt": "Remote force at point",
    "Fernkraft (Angriffspunkt)": "Remote force (point of application)",
    "Zusätzliches Moment": "Additional moment",
    "Schwerkraft": "Gravity",
    "Schwerkraft ... (aus)": "Gravity ... (off)",
    "Schwerkraft (Eigengewicht) berücksichtigen": "Include gravity (self-weight)",
    "Richtung": "Direction",
    "Beschleunigung": "Acceleration",
    (
        "Für die gewählte Kraft: ein Angriffspunkt außerhalb der Auswahl (Fernkraft) und "
        "ein zusätzliches Moment."
    ): (
        "For the selected force: a point of application outside the selection (remote "
        "force) and an additional moment."
    ),
    (
        "Flächendruck statt Kraft; positiv drückt ins Bauteil, null heißt: kein Druck. "
        "Kraft und Druck zugleich gibt es nicht."
    ): (
        "Surface pressure instead of a force; positive pushes into the part, zero means "
        "no pressure. Force and pressure at the same time are not possible."
    ),
    (
        "Moment um die Achse des Zylinders (Rechte-Hand-Regel um die Achsrichtung der "
        "Auswahl); null heißt: keine Torsion."
    ): (
        "Moment about the axis of the cylinder (right-hand rule about the axis direction "
        "of the selection); zero means no torsion."
    ),
    (
        "Fernkraft: Die Kraft wirkt am Angriffspunkt (CAD-Koordinaten). Das Programm "
        "rechnet das Moment des Hebelarms zur Auswahl dazu. Nur mit einer Kraft, nicht "
        "mit einem Druck."
    ): (
        "Remote force: the force acts at the point of application (CAD coordinates). The "
        "program adds the moment of the lever arm to the selection. Only with a force, "
        "not with a pressure."
    ),
    (
        "Näherung: Das Eigengewicht des vollen Entwurfsraums wirkt als feste Last, das "
        "überschätzt das Gewicht des fertigen Teils. Der Nachweis am Netz rechnet mit dem "
        "tatsächlichen Gewicht. Die Richtung steht in CAD-Koordinaten."
    ): (
        "Approximation: the self-weight of the full design space acts as a fixed load, "
        "which overestimates the weight of the finished part. The check on the mesh uses "
        "the actual weight. The direction is in CAD coordinates."
    ),
    (
        "Beträge in N, im CAD-Koordinatensystem; ein Druck in MPa statt einer Kraft, eine "
        "Torsion in N mm um die Achse eines Zylinders. Die Auswahlgeometrie ändert sich "
        "hier nicht -- dafür wird neu markiert. Beim geschützten Bereich lässt sich der "
        "Offset verstellen: bei einer Bohrung die Wandstärke, beim Zapfen der Radius, bei "
        "einer Fläche die Dicke."
    ): (
        "Amounts in N, in the CAD coordinate system; a pressure in MPa instead of a "
        "force, a torsion in N mm about the axis of a cylinder. The selection geometry "
        "does not change here -- mark again for that. For a protected region the offset "
        "can be adjusted: the wall thickness for a bore, the radius for a pin, the "
        "thickness for a face."
    ),
    ("Experten-Modus (gemessene Werte eintragen)"): ("Expert mode (enter measured values)"),
    (
        "Aus: Nur die Datenblattwerte werden eingegeben; nu12, nu13, G13, Xc, Zc und S "
        "sind angenommen und folgen daraus. An: auch diese Werte (und die Streuungen) "
        "sind Eingaben, etwa aus eigenen Messungen."
    ): (
        "Off: only the datasheet values are entered; nu12, nu13, G13, Xc, Zc and S are "
        "assumed and follow from them. On: these values (and the scatter) are inputs too, "
        "for example from your own measurements."
    ),
    "Datenblattwerte": "Datasheet values",
    ("Weitere Datenblattwerte (ohne Rechenwirkung)"): (
        "Further datasheet values (not used in the calculation)"
    ),
    "Angenommene Werte": "Assumed values",
    "Werte aus Messung (Experten-Modus)": "Values from measurement (expert mode)",
    ("Angenommene Werte (aus den Datenblattwerten geschätzt)"): (
        "Assumed values (estimated from the datasheet values)"
    ),
    "Z-Verhältnisse aus Klasse": "Z ratios from class",
    (
        "Im normalen Modus sind nu12, nu13, G13, Xc, Zc, S und die Streuungen angenommen. "
        "Die Werte, die du im Experten-Modus eingetragen hast, gehen dabei verloren. "
        "Trotzdem wechseln?"
    ): (
        "In normal mode nu12, nu13, G13, Xc, Zc, S and the scatter are assumed. The "
        "values you entered in expert mode are lost. Switch anyway?"
    ),
    "Bruchdehnung (X-Y)": "Elongation at break (X-Y)",
    "Bruchdehnung (Z)": "Elongation at break (Z)",
    "Biegemodul (X-Y)": "Bending modulus (X-Y)",
    "Biegemodul (Z)": "Bending modulus (Z)",
    "Biegefestigkeit (X-Y)": "Bending strength (X-Y)",
    "Biegefestigkeit (Z)": "Bending strength (Z)",
    "Charpy gekerbt (X-Y)": "Charpy notched (X-Y)",
    "Charpy ungekerbt (X-Y)": "Charpy un-notched (X-Y)",
    "Charpy ungekerbt (Z)": "Charpy un-notched (Z)",
    ("Aus dem Datenblatt. Geht nicht in die Rechnung ein."): (
        "From the datasheet. Not used in the calculation."
    ),
    (
        "Aus dem Datenblatt. Geht nicht in die Rechnung ein: Sie folgt aus der "
        "Prüfmechanik und sagt nichts über Druck- oder Schubfestigkeit."
    ): (
        "From the datasheet. Not used in the calculation: it follows from the test "
        "mechanics and says nothing about compressive or shear strength."
    ),
    ("Schlagzähigkeit aus dem Datenblatt. Geht nicht in die Rechnung ein."): (
        "Impact strength from the datasheet. Not used in the calculation."
    ),
    "keine": "none",
    (
        "aus den Datenblattwerten geschätzt, nicht gemessen; damit ist das Ergebnis eine "
        "Entwurfsrechnung ohne messtechnisch abgesicherten Festigkeitsnachweis"
    ): (
        "estimated from the datasheet values, not measured; the result is therefore a "
        "design calculation without a measurement-backed strength verification"
    ),
    ("alle Werkstoffwerte sind gegeben (Datenblatt oder Messung)"): (
        "all material values are given (datasheet or measurement)"
    ),
    "&Einstellungen": "&Settings",
    "&Einstellungen ...": "&Settings ...",
    "&Speichern": "&Save",
    "&Öffnen ...": "&Open ...",
    "'Übernehmen' rechnet damit weiter.": "'Apply' continues with it.",
    "(alle)": "(all)",
    "(aus der Datei)": "(from the file)",
    "(keine)": "(none)",
    "(noch nicht gewählt)": "(not chosen yet)",
    "0 heißt: keine Brücken erlaubt": "0 means: no bridges allowed",
    ("1,7 * d_min, damit auch Wände den Mindestdurchmesser einhalten"): (
        "1.7 * d_min, so that walls keep the minimum diameter too"
    ),
    "Abbrechen": "Cancel",
    (
        "Alles hier folgt aus den Eingaben. Es wurde **nichts gerechnet** -- "
        "kein Gleichungssystem aufgestellt und keines gelöst."
    ): (
        "Everything here follows from the inputs. **Nothing was computed** -- "
        "no system of equations was set up and none was solved."
    ),
    "Ansicht": "View",
    ("Anteil der Ausgangsmasse, die stehen geblieben ist"): (
        "share of the starting mass that remains"
    ),
    ("Anzeige veraltet, 'Übernehmen' drückt neu durch"): (
        "display out of date, 'Apply' pushes it through again"
    ),
    "Art": "Kind",
    "Aufbau": "Build",
    "Aufbau fehlgeschlagen.": "Build failed.",
    "Aufgabe und Gitter": "Task and grid",
    "Aus X-Y abgeleitet": "Derived from X-Y",
    "Ausgangsmasse": "Starting mass",
    "Ausgangsmasse (Entwurfsraum)": "Starting mass (design space)",
    ("Auslastung, ab der das Ergebnis als nicht haltend gilt"): (
        "utilisation above which the result counts as not holding"
    ),
    "Auswahl": "Selection",
    (
        "Bahnen, Wände und Füllung sind nicht abgebildet (Konzept, Version "
        "1). Die Kennwerte gelten für die Druckeinstellungen, mit denen sie "
        "gemessen wurden -- das Probenprofil im Werkstoffabschnitt sagt, "
        "welche das sind."
    ): (
        "Paths, walls and infill are not modelled (concept, version 1). The "
        "values hold for the print settings they were measured with -- the "
        "specimen profile in the material section says which."
    ),
    "Bauteil wird voxelisiert ...": "Voxelising the part ...",
    "Bauteillage": "Part orientation",
    "Modus": "Mode",
    "Anisotrop (FDM-3D-Druck)": "Anisotropic (FDM 3D printing)",
    "Isotrop (kein Druckverfahren)": "Isotropic (no printing process)",
    "Im isotropen Modus gibt es keine Bauteillage und keine Bettfläche.": (
        "In isotropic mode there is no part orientation and no print bed."
    ),
    "Modus gewechselt. 'Übernehmen' rechnet damit weiter.": (
        "Mode changed. 'Apply' continues with it."
    ),
    "Bericht": "Report",
    "Betrag": "Magnitude",
    (
        "Beträge in N, im CAD-Koordinatensystem. Die Auswahlgeometrie ändert "
        "sich hier nicht -- dafür wird neu markiert."
    ): (
        "Magnitudes in N, in the CAD coordinate system. The selection "
        "geometry does not change here -- mark again for that."
    ),
    (
        "Beträge in N, im CAD-Koordinatensystem. Die Auswahlgeometrie ändert "
        "sich hier nicht -- dafür wird neu markiert. Beim geschützten Bereich "
        "lässt sich der Offset verstellen: bei einer Bohrung die Wandstärke, "
        "beim Zapfen der Radius, bei einer Fläche die Dicke."
    ): (
        "Magnitudes in N, in the CAD coordinate system. The selection "
        "geometry does not change here -- mark again for that. For a "
        "protected region the offset can be changed: the wall thickness at a "
        "bore, the radius at a boss, the thickness at a face."
    ),
    "Bettfläche": "Bed face",
    (
        "Bewertet wird die größte Auslastung unter den fünf Moden. Eine "
        "Wechselwirkung zwischen Normalspannung und Schub wird dabei nicht "
        "angesetzt; der Bericht weist sie getrennt aus."
    ): (
        "The largest utilisation among the five modes is decisive. An "
        "interaction between normal stress and shear is not assumed; the "
        "report states it separately."
    ),
    (
        "Bezug ist der **vollständig gefüllte Entwurfsraum ohne die leeren "
        "Zonen** -- das Bauteil, das ohne Optimierung entstanden wäre."
    ): (
        "The reference is the **completely solid design space without the "
        "empty zones** -- the part that would have been made without "
        "optimisation."
    ),
    "Brücken und Überhänge": "Bridges and overhangs",
    "Brückenlänge": "Bridge length",
    "Daneben -- es wurde keine Fläche getroffen.": "Missed -- no face was hit.",
    "Datenblatt oder Beispiel": "data sheet or example",
    "Datenqualität": "Data quality",
    "Der Lauf ist gescheitert.": "The run failed.",
    "Der Lauf rechnet ...": "The run is computing ...",
    "Dezimaltrennzeichen": "Decimal separator",
    "Dichte": "Density",
    "Dicke quer zur Fläche": "thickness across the face",
    ("Die Einstellungen gelten für jedes Projekt, nicht nur für dieses."): (
        "The settings apply to every project, not just this one."
    ),
    (
        "Die Gewichtsreduktion bezieht sich auf den **Entwurfsraum ohne die "
        "geschützten Bereiche**. Gedruckt wird mehr: Die geschützten Zonen "
        "bleiben stehen."
    ): (
        "The weight reduction refers to the **design space without the "
        "protected regions**. More is printed: the protected zones remain."
    ),
    (
        "Die Knoten der Lagerauswahl sind in x, y und z gesperrt. Gemessen an "
        "einem Testteil: Eine starre Wandung macht das Bauteil 36 % steifer "
        "als die nachgiebige Vergleichsrechnung und zeigt am Lager ein "
        "Fünftel der Beanspruchung. Eine Schraube oder ein Bolzen stützt in "
        "Wirklichkeit weicher ab."
    ): (
        "The nodes of the support selection are locked in x, y and z. "
        "Measured on a test part: a rigid bore wall makes the part 36 % "
        "stiffer than the compliant reference and shows a fifth of the stress "
        "at the support. A screw or a bolt supports more softly in reality."
    ),
    (
        "Die Last liegt gleichmäßig auf den Knoten der markierten Fläche, "
        "nicht als Punktlast. Für Zylinderauswahlen gibt es wahlweise die "
        "Bolzenpressung."
    ): (
        "The load is spread evenly over the nodes of the marked face, not as "
        "a point load. For cylinder selections there is bolt bearing pressure "
        "as an option."
    ),
    "Die Markierung braucht einen Namen.": "The marking needs a name.",
    ("Die Voxelisierung ist nicht auf dem Stand des Dialogs. Erst 'Übernehmen' drücken?"): (
        "The voxelisation is not up to date with the dialog. Press 'Apply' first?"
    ),
    "Drucker": "Printer",
    "Druckerprofil": "Printer profile",
    ("Dämpfung der adaptiven Normierung c_k nach Le et al. (2010)"): (
        "damping of the adaptive normalisation c_k after Le et al. (2010)"
    ),
    "E1 (Schichtebene)": "E1 (layer plane)",
    "E3 (quer)": "E3 (across)",
    "Eingaben": "Inputs",
    "Einstellungen": "Settings",
    "Spannung": "Stress",
    (
        "Wirkt nur auf Anzeige und Eingabe der Zahlenfelder. Die "
        "Konfigurationsdatei, der Bericht und die Konsole bleiben in "
        "mm, N und MPa."
    ): (
        "Affects only the display and input of the number fields. The "
        "configuration file, the report and the console stay in mm, N "
        "and MPa."
    ),
    "Elemente": "Elements",
    "Entwurfsraum": "Design space",
    "Original": "Original",
    "Spannung Original": "Stress original",
    "Glättung (Schritte)": "Smoothing (steps)",
    "Stärkere Glättung macht dünne Stege dünner und verschiebt Kanten.": (
        "Stronger smoothing thins thin webs and shifts edges."
    ),
    "von Mises [MPa]": "von Mises [MPa]",
    "Tetraedernetz": "tetrahedral mesh",
    "Spitze": "peak",
    "Voxelmodell": "voxel model",
    "Entschieden wird am binarisierten Voxelmodell. Daneben rechnet ein unabhängiges Tetraedernetz des geglätteten, geschnittenen Bauteils mit: andere Diskretisierung und andere Geometrie, aber dieselbe Festigkeitsformel und derselbe Werkstoff. Seine Auswertevorschrift ist nicht geeicht -- die Zahlen aus dem Nachweis tragen diesen Hinweis.": (  # noqa: E501
        "The decision is made on the binarized voxel model. Alongside it, an independent tetrahedral mesh of the smoothed, cut part is solved: different discretization, different geometry, but the same strength formula and the same material."  # noqa: E501
    ),
    "Voxelmodell, dazu das fertige Netz": ("voxel model, plus the finished mesh"),
    "der größere von beiden gilt; die Druckbarkeit bindet": (
        "the larger of the two applies; printability binds"
    ),
    "der größere von beiden gilt; die Rechenuntergrenze bindet": (
        "the larger of the two applies; the computation limit binds"
    ),
    "direkt eingegeben (min_durchmesser_xy_mm); Wandzahl und Wandbreite oder direkt, genau eine Quelle": (  # noqa: E501
        "entered directly (min_durchmesser_xy_mm); wall count and wall width or direct, exactly one source"  # noqa: E501
    ),
    "Haken Mindestdicke aus: keine Forderung, Messung und Hinweise entfallen": (
        "minimum thickness switched off: no requirement, measurement and notes are skipped"
    ),
    "ohne Forderung gilt die Rechenuntergrenze (kleinste Größe, die das Gitter trägt)": (
        "without a requirement the computation limit applies (smallest size the grid supports)"
    ),
    "umgeschaltet wird, sobald der Grauanteil der vorigen Iteration höchstens so groß ist [A]": (
        "switched as soon as the gray share of the previous iteration is at most this large [A]"
    ),
    "Spannung optimiert": "Stress optimized",
    "Ergebnis": "Result",
    "&Läufe ...": "&Runs ...",
    "Als &Archiv exportieren ...": "Export as &archive ...",
    "Läufe": "Runs",
    "Datum": "Date",
    "Urteil": "Verdict",
    "ohne Urteil": "no verdict",
    "Es gibt noch keinen Lauf.": "There is no run yet.",
    "Ergebnis öffnen": "Open result",
    "Bericht öffnen": "Open report",
    "Als STEP exportieren ...": "Export as STEP ...",
    "Ordner zeigen": "Show folder",
    "Schließen": "Close",
    "Projekt als Archiv exportieren": "Export project as archive",
    ("Die Ergebnisse der Läufe mit ins Archiv packen?"): (
        "Include the results of the runs in the archive?"
    ),
    "Archiv": "Archive",
    "Archiv geschrieben": "Archive written",
    ("Dieser Lauf hat keine Daten für den STEP-Export."): (
        "This run has no data for the STEP export."
    ),
    "&Bauteil ersetzen ...": "Replace &part ...",
    "Bauteil ersetzen": "Replace part",
    "Bauteil ersetzt": "Part replaced",
    "Einstellung": "Setting",
    "(aus dem Projekt)": "(from the project)",
    "Einstellung speichern ...": "Save setting ...",
    "Einstellung löschen": "Delete setting",
    "Einstellung speichern": "Save setting",
    "Einstellung gespeichert": "Setting saved",
    "Iterationsgrenze": "Iteration limit",
    "Voreinstellung": "Default",
    "Nachrechnen bei überschrittener Festigkeit": "Recalculate when strength is exceeded",
    "Nachweis am fertigen Netz": "Verification on the finished mesh",
    "Spannung am Original rechnen": "Calculate stress on the original",
    "Spannung am Original jetzt rechnen ...": "Calculate stress on the original now ...",
    "Spannung am Original": "Stress on the original",
    "Die Spannung am Original wird gerechnet ...": "Calculating the stress on the original ...",
    "Die Spannung am Original ist gerechnet.": "The stress on the original has been calculated.",
    "Die Spannung am Original ließ sich nicht rechnen.": (
        "The stress on the original could not be calculated."
    ),
    (
        "Wollen Sie die Spannung am Original-Teil berechnen lassen? Das Teil wird voll "
        "gefüllt mit den eingestellten Lagern und Lasten am Tetraedernetz gerechnet, ohne "
        "Optimierung. Das dauert etwa so lange wie der Nachweis am optimierten Teil, bei "
        "größeren Teilen mehrere Minuten."
    ): (
        "Do you want the stress on the original part calculated? The part is filled completely "
        "and calculated on the tetrahedral mesh with the current supports and loads, without "
        "optimisation. This takes about as long as the verification of the optimised part, "
        "several minutes for larger parts."
    ),
    (
        "Die Voxelisierung ist nicht auf dem Stand des Dialogs. Erst 'Übernehmen' drücken."
    ): "The voxelisation is not up to date with the dialog. Press 'Apply' first.",
    (
        "Rechnet das voll gefüllte Teil am Netz, für die Ansicht „Spannung Original“. "
        "Kostet etwa so viel Zeit wie der Nachweis selbst und ändert keine Zahl des "
        "Nachweises. Abgewählt fehlt die Ansicht „Spannung Original“, bis man sie mit dem "
        "Knopf darunter rechnen lässt."
    ): (
        "Calculates the fully filled part on the mesh, for the 'Original stress' view. "
        "Takes about as long as the verification itself and does not change any figure of it. "
        "When off, the 'Original stress' view is missing until you have it calculated with the "
        "button below."
    ),
    (
        "Rechnet das voll gefüllte Teil mit den eingestellten Lagern und Lasten am Netz, "
        "ohne Optimierung, vor oder nach dem Lauf. Danach gibt es die Ansicht "
        "„Spannung Original“."
    ): (
        "Calculates the fully filled part on the mesh with the current supports and loads, "
        "without optimisation, before or after the run. Afterwards the 'Original stress' view "
        "is available."
    ),
    "Maschine": "Machine",
    "Maschine speichern ...": "Save machine ...",
    "Maschine löschen": "Delete machine",
    "Maschine speichern": "Save machine",
    "Maschine gespeichert": "Machine saved",
    "gibt es schon. Ersetzen?": "already exists. Replace?",
    "aus der Bibliothek löschen?": "delete from the library?",
    "weicht von der Bibliothek ab": "differs from the library",
    "gibt es in der Bibliothek nicht.": "does not exist in the library.",
    "Welche Werte sollen gelten?": "Which values should apply?",
    "Projektwerte behalten": "Keep project values",
    "Werte der Bibliothek übernehmen": "Use the library values",
    "Als Eintrag speichern ...": "Save as entry ...",
    "Bibliothek": "Library",
    ("Das Ziel steht in Masse; es lässt sich erst nach dem Übernehmen umrechnen."): (
        "The target is a mass; it can only be converted after applying."
    ),
    ("Name des Eintrags (gilt für alle Projekte; ein vorhandener Name wird ersetzt):"): (
        "Name of the entry (applies to all projects; an existing name is replaced):"
    ),
    "&Zuletzt geöffnet": "&Recent",
    "Speichern &unter ...": "Save &as ...",
    "Projekt öffnen": "Open project",
    "Projekt": "Project",
    "Projekt speichern": "Save project",
    "Ungespeicherte Änderungen": "Unsaved changes",
    "Das Projekt hat Änderungen, die noch nicht gespeichert sind.": (
        "The project has changes that have not been saved yet."
    ),
    "Verwerfen": "Discard",
    "Gespeichert": "Saved",
    "(leer)": "(empty)",
    "Zuletzt geöffnet": "Recent",
    "Die Datei gibt es nicht mehr": "The file no longer exists",
    "Ergebnis &exportieren ...": "&Export result ...",
    "Ergebnis exportieren": "Export result",
    "Ergebnis als &STEP exportieren ...": "Export result as &STEP ...",
    "Ergebnis als STEP exportieren": "Export result as STEP",
    "STEP-Export läuft ...": "STEP export running ...",
    "Auflösung des STEP-Exports": "Resolution of the STEP export",
    (
        "Größte Abweichung der Netzvereinfachung in mm (0 = volle Auflösung, "
        "langsamer und größere Datei):"
    ): (
        "Largest deviation of the mesh simplification in mm (0 = full resolution, "
        "slower and larger file):"
    ),
    "Der STEP-Export ist gescheitert.": "The STEP export failed.",
    "Ergebnis geschrieben": "result written",
    "Erzeugt am": "Created on",
    (
        "Exponent der P-Norm, mit der die Spannungen je Lastfall zu einer "
        "Zahl zusammengefasst werden; höher heißt näher am Maximum"
    ): (
        "exponent of the P-norm that collects the stresses of a load case "
        "into one number; higher means closer to the maximum"
    ),
    "Fertigung": "Manufacturing",
    "Fertigung und Filter": "Manufacturing and filters",
    "Festigkeit": "Strength",
    "Filterradius R_xy": "Filter radius R_xy",
    "Filterradius R_z": "Filter radius R_z",
    "Freiheitsgrade": "Degrees of freedom",
    "G13": "G13",
    "Gefunden": "Found",
    "Generieren": "Generate",
    (
        "Geprüft wird das Voxelmodell, nicht das geglättete Netz. Am Zugstab "
        "lag die Auslastung auf dem Tetraedernetz 12,5 % höher; dieser "
        "Einzelwert ist keine obere Schranke."
    ): (
        "The voxel model is checked, not the smoothed mesh. On a tensile bar "
        "the utilisation on the tetrahedral mesh was 12.5 % higher; that "
        "single value is not an upper bound."
    ),
    "Geschützter Bereich": "Protected region",
    "Gewichtsreduktion": "Weight reduction",
    (
        "Geändert wird hier nur der Entwurf. Gerechnet wird weiter mit dem "
        "Profil aus der Datei, bis 'Profil speichern' die Werte dorthin "
        "schreibt -- ein Materialprofil gehört nicht in die Studie."
    ): (
        "This changes the draft only. The computation keeps using the profile "
        "from the file until 'Save profile' writes the values there -- a "
        "material profile is not part of the study."
    ),
    ("Gilt für Oberfläche und Bericht. Die Meldungen der Rechnung bleiben deutsch."): (
        "Applies to the interface and the report. Messages from the computation stay in German."
    ),
    "Gitter": "Grid",
    ("Glättung der Versagensmoden, als Anteil der jeweiligen Festigkeit"): (
        "smoothing of the failure modes, as a share of the respective strength"
    ),
    "Grad": "deg",
    "Hersteller": "Manufacturer",
    (
        "Hier steht **keine** geschätzte Dauer. Sie lässt sich nicht "
        "ausrechnen, nur messen -- und die Messung kostet ein paar "
        "Iterationen. Der Lauf selbst rechnet seine Restzeit ab der vierten "
        "Iteration hoch und führt sie nach."
    ): (
        "There is **no** estimated duration here. It cannot be computed, only "
        "measured -- and measuring costs a few iterations. The run itself "
        "extrapolates its remaining time from the fourth iteration on and "
        "keeps it up to date."
    ),
    "Hier steht, was der Lauf tut.": "This is where the run reports what it does.",
    "Hilfe": "Help",
    (
        "In Deutschland trennt ein Komma die Nachkommastellen, im englischen "
        "Sprachraum ein Punkt. Wer das verwechselt, liegt um den Faktor "
        "tausend daneben."
    ): (
        "In Germany a comma separates the decimals, in English-speaking "
        "countries a point. Confusing the two is a factor of a thousand."
    ),
    "Interne Konstanten": "Internal constants",
    "Iterationen": "iterations",
    "Kalibrieren": "Calibrate",
    "Kalibrieren gescheitert.": "Calibration failed.",
    "Kalibrieren läuft ...": "Calibrating ...",
    ("Keine Fläche erkannt -- markiert wird eine Ebene durch den Treffer."): (
        "No face recognised -- a plane through the hit point will be marked."
    ),
    "Keine Konfiguration geöffnet.": "No configuration opened.",
    "Komma: 1.234,56": "comma: 1.234,56",
    (
        "Kommentare in der Datei gehen beim Speichern verloren -- YAML "
        "verliert sie schon beim Lesen. Trotzdem speichern?"
    ): ("Comments in the file are lost on saving -- YAML drops them when reading. Save anyway?"),
    "Konfiguration": "Configuration",
    "Konfiguration (*.yaml *.yml)": "Configuration (*.yaml *.yml)",
    "Konfiguration (*.yaml)": "Configuration (*.yaml)",
    "Konfiguration speichern": "Save configuration",
    "Konfiguration öffnen": "Open configuration",
    "Kontraktion in z bei Zug in x": "contraction in z under tension in x",
    (
        'Konzept: "Interne Programmkonstanten sind im Konzept dokumentiert '
        'und stehen im Bericht." Wer eine davon ändert, ändert das Ergebnis.'
    ): (
        'Concept: "Internal program constants are documented in the concept '
        'and appear in the report." Changing one of them changes the result.'
    ),
    "Kraft": "Force",
    "Kräfte": "Forces",
    "Lager": "Support",
    "Lager und Kräfte": "Supports and forces",
    "Lager und Kräfte ...": "Supports and forces ...",
    "Lager, Kräfte und geschützte Bereiche": "Supports, forces and protected regions",
    "Lagerung": "Supports",
    "Lasteinleitung": "Load introduction",
    "Lastfall": "Load case",
    "Lastfälle": "Load cases",
    "Lauf": "Run",
    "Loch": "hole",
    "Länge": "length",
    "Markieren": "Mark",
    "Masse": "Mass",
    "Massen": "Masses",
    "Material": "Material",
    "Materialklasse": "Material class",
    "Materialprofil": "Material profile",
    "Matrixeinträge": "Matrix entries",
    "Meldungen der Rechnung bleiben deutsch.": "Messages from the computation stay in German.",
    ("Misst an zwei Voxelgrößen, damit der Schieber eine Rechenzeit zeigen kann."): (
        "Measures at two voxel sizes so the slider can show a computing time."
    ),
    "Modellannahmen": "Model assumptions",
    "Nachgiebigkeit": "Compliance",
    "Nachweis": "Verification",
    "Name": "Name",
    "Netz": "Mesh",
    ("feste Zahl der Iterationen; kein automatischer Konvergenzabbruch"): (
        "fixed number of iterations; no automatic convergence stop"
    ),
    "Offset": "Offset",
    "Optimierung": "Optimisation",
    "Probenprofil": "Specimen profile",
    "Profil": "Profile",
    "Profil speichern": "Save profile",
    "Profil speichern ...": "Save profile ...",
    "Prüfansicht": "Check view",
    "Prüfansicht -- vor dem Lauf": "Check view -- before the run",
    "Punkt: 1,234.56": "point: 1,234.56",
    ("R_z = R_Z_FAKTOR * Schichthöhe, der Filterradius in Baurichtung"): (
        "R_z = R_Z_FAKTOR * layer height, the filter radius in build direction"
    ),
    "Radius": "radius",
    "Rechenaufwand": "Computing effort",
    "Rechenzeit": "Computing time",
    "Rechenzeit gesamt": "Computing time in total",
    "Rechenzeit je Iteration": "Computing time per iteration",
    "Rechenzeit: noch nicht gemessen.": "Computing time: not measured yet.",
    "S (Zwischenschichtschub)": "S (interlayer shear)",
    "Schichthöhe": "Layer height",
    "Schlie&ssen": "&Close",
    "Schliessen": "Close",
    "Schubmodul und Querdehnzahlen": "shear modulus and Poisson's ratios",
    ("Schärfe am Ende; höher heißt binärer, aber schlechter zu optimieren"): (
        "sharpness at the end; higher means more binary but harder to optimise"
    ),
    ("Schärfe der Projektion zu Beginn; 1 ist fast linear"): (
        "sharpness of the projection at the start; 1 is almost linear"
    ),
    "Seite": "Side",
    "Sicherheitsfaktor": "Safety factor",
    "Speicher (Löser)": "Memory (solver)",
    "Speichern": "Save",
    "Sprache": "Language",
    "Steifigkeit": "Stiffness",
    "Streuung G13": "Scatter G13",
    "Streuung S": "Scatter S",
    "Streuung Zt": "Scatter Zt",
    "Streuung Zt / S / G13": "Scatter Zt / S / G13",
    "Voxwerk -- Bericht": "Voxwerk -- report",
    "Lauf löschen ...": "Delete run ...",
    "Lauf löschen": "Delete run",
    "endgültig aus dem Projekt löschen?": "delete permanently from the project?",
    "Das lässt sich nicht rückgängig machen.": "This cannot be undone.",
    "Ein dort gespeicherter STEP-Export wird ebenfalls gelöscht.": (
        "A STEP export saved there is deleted as well."
    ),
    "Gelöscht": "Deleted",
    (
        "Fläche im Bauteil anklicken. Gedreht wird mit gedrücktem Mausrad, "
        "verschoben mit der rechten Maustaste."
    ): (
        "Click a face of the part. Rotate with the right mouse button, pan with the pressed wheel."
    ),
    "Tasten und Maus in der 3D-Ansicht": "Keys and mouse in the 3D view",
    "Taste drücken, auch zwei zugleich (zum Beispiel Strg+L). Leer lassen: keine Taste.": (
        "Press a key, or two at once (for example Ctrl+L). Leave empty for no key."
    ),
    "Auf die Vorgaben zurücksetzen": "Reset to defaults",
    "Ansicht von vorn": "View from the front",
    "Ansicht von oben": "View from the top",
    "Ansicht von rechts": "View from the right",
    "Bauteil ins Bild (Home)": "Fit part to view (home)",
    "Kraft anlegen": "Create force",
    "Lager anlegen": "Create support",
    "Geschützten Bereich anlegen": "Create protected region",
    "Bauteil verschieben": "Pan part",
    "Bauteil drehen": "Rotate part",
    "nichts": "nothing",
    "Mausrad drücken und ziehen": "Press wheel and drag",
    "Mausrad doppelklicken": "Double-click wheel",
    "Rechte Taste drücken und ziehen": "Press right button and drag",
    "Rechte Taste doppelklicken": "Double-click right button",
    "Dieses Projekt ist schon in einem anderen Fenster geöffnet. Es wurde nach vorn geholt.": (
        "This project is already open in another window. It has been brought to the front."
    ),
    "Versagenskriterium": "Failure criterion",
    (
        "Viele Datenblätter nennen nur einen Zugmodul und eine Zugfestigkeit. "
        "Dieser Knopf macht daraus E3 und Zt, mit den an echten Filamenten "
        "gemessenen Verhältnissen der Klasse."
    ): (
        "Many data sheets give only one tensile modulus and one tensile "
        "strength. This button turns them into E3 and Zt, using the ratios "
        "measured on real filaments of that class."
    ),
    "Vorher und nachher": "Before and after",
    "Voxelgröße": "Voxel size",
    "Voxelkante": "voxel edge",
    "Voxelvolumen": "voxel volume",
    "Wandstärke: außen minus innen": "wall thickness: outer minus inner",
    "Warnungen": "Warnings",
    (
        "Was die Rechnung voraussetzt. Diese Annahmen wirken auf jedes "
        "Ergebnis und stehen deshalb bei jedem."
    ): (
        "What the computation presupposes. These assumptions affect every "
        "result and therefore appear with every one."
    ),
    ("Wer das Filament herstellt. Ordnet das Profil im Auswahlmenü ein."): (
        "Who makes the filament. Sorts the profile in the selection menu."
    ),
    "Werkstoff": "Material",
    "Werkstoffmodell": "Material model",
    "Werte ändern ...": "Change values ...",
    (
        "Wie weit die geschützte Zone über die Fläche hinausreicht. Material "
        "darin wird nicht optimiert."
    ): ("How far the protected zone reaches beyond the face. Material inside it is not optimised."),
    "Wähle zuerst eine Materialklasse.": "Choose a material class first.",
    "Xc (Druck, Ebene)": "Xc (compression, in plane)",
    "Xt (Zug, Ebene)": "Xt (tension, in plane)",
    "Xt / Xc (eben)": "Xt / Xc (in plane)",
    "Z aus X-Y": "Z from X-Y",
    "Zapfen": "boss",
    "Zc (Druck, quer)": "Zc (compression, across)",
    "Zeile löschen": "Delete row",
    "Zielmasse": "Target mass",
    "Zielmasse (Entwurfsraum)": "Target mass (design space)",
    ("Zielmasse plus geschützte Masse -- das kommt auf die Waage"): (
        "target mass plus protected mass -- this is what goes on the scales"
    ),
    "Zt (Zug, quer)": "Zt (tension, across)",
    "Zt / Zc (quer)": "Zt / Zc (across)",
    "Zug und Druck in der Schichtebene": "tension and compression in the layer plane",
    ("Zug und Druck quer zu den Schichten -- meist die schwache Richtung"): (
        "tension and compression across the layers -- usually the weak direction"
    ),
    "Zwischenschichtschub": "interlayer shear",
    ("ab der vierten Iteration, danach alle 25 nachgeführt"): (
        "from the fourth iteration, updated every 25 after that"
    ),
    ("ab dieser Auslastung zählt ein Element als hoch belastet"): (
        "from this utilisation an element counts as highly loaded"
    ),
    "alle so viele Iterationen steigt beta": "beta rises every this many iterations",
    "alle so viele Iterationen steigt p": "p rises every this many iterations",
    "allein für die Systemmatrix": "for the system matrix alone",
    "am binarisierten Voxelmodell": "on the binarised voxel model",
    "aus": "off",
    "aus dem Materialprofil": "from the material profile",
    "begrenzt die Voxelgröße": "limits the voxel size",
    "bei": "at",
    "beidseitig": "both sides",
    "bettflaeche": "bed face",
    ("bis so vielen Freiheitsgraden rechnet der direkte Löser, darüber AMG"): (
        "up to this many degrees of freedom the direct solver is used, above it AMG"
    ),
    "bleiben leer": "stay empty",
    "bleiben voll": "stay solid",
    ("daraus entstehen der niedrige und der hohe Materialwert"): (
        "the low and high material values follow from this"
    ),
    ("daraus folgen niedriger und hoher Materialwert der Auslastung"): (
        "the low and high material values of the utilisation follow from this"
    ),
    "das ganze Gitter": "the whole grid",
    "davon Entwurfsvariablen": "of which design variables",
    "davon frei": "of which free",
    ("die zulässige Spannung ist die Festigkeit geteilt durch diesen Wert"): (
        "the allowable stress is the strength divided by this value"
    ),
    "ebene Fläche": "flat face",
    "eingestellt sind": "currently set",
    "erreichte Masse": "mass achieved",
    "erwartete Bauteilmasse": "expected part mass",
    "erwartetes Bauteil": "expected part",
    "es gilt E2 = E1": "E2 equals E1",
    "fünf Moden, einzeln bewertet": "five modes, assessed separately",
    "für die Massenrechnung": "for the mass calculation",
    "gegen das CAD-Volumen": "against the CAD volume",
    "geht in R_z ein": "enters R_z",
    "gelagerte Knoten": "supported nodes",
    "gemessen": "measured",
    "gemessen auf diesem Rechner": "measured on this machine",
    "geschuetzt": "protected",
    "geschützte Bereiche": "protected regions",
    "geschützte Elemente": "protected elements",
    "geschützte Masse": "protected mass",
    ("geschützte und leere Zonen sind keine Variablen"): (
        "protected and empty zones are not variables"
    ),
    "geschützter Bereich": "protected region",
    ("gezählte Felder des Lösers, nicht der ganze Prozess"): (
        "counted arrays of the solver, not the whole process"
    ),
    "größte sinnvolle Voxelgröße": "largest sensible voxel size",
    "homogen, transversal isotrop": "homogeneous, transversely isotropic",
    "häufig die führende Versagensmode": "often the governing failure mode",
    "höchstens": "at most",
    "empfohlen höchstens": "recommended at most",
    "empfohlen": "recommended",
    "in Druckrichtung": "in build direction",
    "in der Schichtebene": "in the layer plane",
    "in der Schichtebene / quer zu den Schichten": "in the layer plane / across the layers",
    "ins Bauteil": "into the part",
    "intern t/mm^3; PLA liegt bei 1,24": "internally t/mm^3; PLA is 1.24",
    "je Lastfall eine Lösung je Iteration": "one solution per load case and iteration",
    "kein Nachweis gerechnet": "no validation computed",
    "kleinster Durchmesser XY": "smallest diameter in XY",
    "kraft": "force",
    "feder": "spring support",
    "symmetrie": "symmetry",
    "lager": "support",
    "leere Elemente": "empty elements",
    "meist die schwache Richtung": "usually the weak direction",
    "mit geschützten Zonen": "including protected zones",
    "nach außen": "outwards",
    "nach der Reduktion": "after the reduction",
    "nicht angegeben": "not stated",
    "nicht gespeichert": "not saved",
    "nicht reduzierbar": "cannot be reduced",
    "noch nicht gerechnet": "not computed yet",
    (
        "noch nicht gerechnet -- die Vergleichswerte des vollständig "
        "gefüllten Entwurfsraums wurden nicht übergeben."
    ): (
        "not computed yet -- the reference values of the completely solid "
        "design space were not passed."
    ),
    ("noch nicht gerechnet -- keine Festigkeitsprüfung übergeben"): (
        "not computed yet -- no strength check was passed"
    ),
    ("noch nicht gerechnet -- keine Konstanten übergeben"): (
        "not computed yet -- no constants were passed"
    ),
    ("noch nicht gerechnet -- keine Messung am Netz übergeben"): (
        "not computed yet -- no measurement on the mesh was passed"
    ),
    ("noch nicht gerechnet -- keine Netzprüfung übergeben"): (
        "not computed yet -- no mesh check was passed"
    ),
    "nu12": "nu12",
    "nu13": "nu13",
    ("nur für den OC-Optimierer aus M2; MMA nutzt ihn nicht"): (
        "only for the OC optimiser from M2; MMA does not use it"
    ),
    "obere Schranke der Entwurfsvariablen": "upper bound of the design variables",
    "p am Ende; 3 ist der übliche SIMP-Wert": "p at the end; 3 is the usual SIMP value",
    ("p zu Beginn; 1 heißt, Zwischendichten sind noch nicht bestraft"): (
        "p at the start; 1 means intermediate densities are not yet penalised"
    ),
    "positiv drückt in das Bauteil hinein": "positive pushes into the part",
    ("q in sigma = rho^q * C0 * B * u; entspannt die Spannung in grauen Gebieten"): (
        "q in sigma = rho^q * C0 * B * u; relaxes the stress in grey regions"
    ),
    (
        "so viele Elementlagen um Lager und Last werden von der "
        "Festigkeitsprüfung ausgenommen; dort ist die Spannungsspitze eine "
        "Folge der Modellierung"
    ): (
        "this many element layers around supports and loads are excluded from "
        "the strength check; the stress peak there follows from the modelling"
    ),
    "starr, alle drei Richtungen": "rigid, all three directions",
    "teilweise gemessen": "partly measured",
    "um diesen Faktor steigt beta je Stufe": "beta rises by this factor per step",
    "um so viel steigt p je Stufe": "p rises by this much per step",
    "unbekannt": "unknown",
    ("untere Schranke der Entwurfsvariablen; nicht dasselbe wie E_min"): (
        "lower bound of the design variables; not the same as E_min"
    ),
    "verteilte Knotenkräfte": "distributed nodal forces",
    ("vollständig gefüllt, ohne die geschützten Bereiche"): (
        "completely solid, without the protected regions"
    ),
    ("von der Senkrechten gemessen: 0 = senkrechte Wand, 90 = waagerecht"): (
        "measured from the vertical: 0 = vertical wall, 90 = horizontal"
    ),
    "vorher": "before",
    (
        "weniger ist steifer -- das Bauteil wird durch die Reduktion "
        "zwangsläufig weicher; die Frage ist, um wie viel"
    ): (
        "less is stiffer -- the reduction necessarily makes the part softer; "
        "the question is by how much"
    ),
    ("wie die Proben gedruckt wurden, aus denen die Kennwerte stammen"): (
        "how the specimens behind these values were printed"
    ),
    ("wie die Sprache (Deutsch: Komma, Englisch: Punkt)"): (
        "follow the language (German: comma, English: point)"
    ),
    "wie eingegeben": "as entered",
    "wie weit den Kennwerten zu trauen ist": "how far the values can be trusted",
    "wie weit eine Dichte je Iteration springen darf": "how far a density may move per iteration",
    "wird im Lauf gemessen": "measured during the run",
    "zum Sortieren, etwa Bambu": "for sorting, e.g. Bambu",
    "Überhangwinkel": "Overhang angle",
    "Übernehmen": "Apply",
}


def sprache() -> str:
    """Das Kürzel der eingestellten Sprache."""
    return _aktuell


def setze_sprache(kuerzel: str) -> None:
    """Stellt die Sprache um.

    Raises:
        ValueError: bei einem unbekannten Kürzel -- lieber eine Meldung als
            still Deutsch, wenn jemand "fr" einstellt.
    """
    global _aktuell
    if kuerzel not in SPRACHEN:
        raise ValueError(f"Unbekannte Sprache '{kuerzel}'. Möglich sind: {', '.join(SPRACHEN)}.")
    _aktuell = kuerzel


def uebersetze(text: str) -> str:
    """Den Text in der eingestellten Sprache.

    **Ohne Eintrag bleibt der deutsche Text stehen.** Ein Platzhalter oder
    eine leere Zeichenkette wäre schlimmer: Der Leser sähe dann gar nichts
    statt wenigstens etwas, das er nachschlagen kann.
    """
    if _aktuell == "de":
        return text
    return KATALOG.get(text, text)
