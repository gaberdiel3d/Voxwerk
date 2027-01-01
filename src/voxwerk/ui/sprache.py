# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Voxwerk contributors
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

## Sätze mit Werten und Meldungen der Rechnung (seit 27.11.2026)

Entscheidung des Nutzers: Alles, was das Programm zeigt, gibt es auch auf
Englisch -- auch die Meldungen der Rechnung (Konzept, „Sprache der
Anzeige“). Im Quelltext bleiben sie deutsche f-Strings (CONTRIBUTING.md). Zu jedem
gibt es in `sprache_vorlagen.VORLAGEN` eine Vorlage mit Lücken; `uebersetze`
erkennt den fertigen Satz daran, nimmt die Werte heraus und setzt sie in die
englische Fassung. `tests/test_uebersetzung_vollstaendig.py` verlangt für
jeden festen Text und jede Vorlage im ganzen Programm einen Eintrag.
"""

from __future__ import annotations

import functools
import re

from voxwerk.ui.sprache_vorlagen import VORLAGEN as _VORLAGEN_DATEI

SPRACHEN: tuple[str, ...] = ("de", "en")
"""Die Kürzel, die `setze_sprache` annimmt."""

NAMEN: dict[str, str] = {"de": "Deutsch", "en": "English"}

_aktuell = "de"

KATALOG: dict[str, str] = {
    "Offset rundherum und unter dem Boden": "Offset all around and below the floor",
    (
        "So weit geht der geschützte Bereich auf dieser Seite über die gewählten Flächen "
        "hinaus. Seite 1 und Seite 2 sind im Bild beschriftet. Wo kein Material ist, zählt er "
        "nicht."
    ): (
        "How far the protected region extends past the selected faces on this side. Side 1 and "
        "side 2 are labelled in the view. Where there is no material, it does not count."
    ),
    "Verlängern": "Extend",
    ("Die Eckpunkte einer Vertiefung brauchen je drei endliche Zahlen."): (
        "The vertices of a recess need three finite numbers each."
    ),
    ("'boden' einer Vertiefung kennt nur die Werte -1, 0 und 1."): (
        "'boden' of a recess only takes the values -1, 0 and 1."
    ),
    (
        "Bei einer Vertiefung braucht jeder Eckpunkt die Nummer seines Abschnitts "
        "(ab 0, ohne Lücke), und 'boden' je Abschnitt eine Zahl."
    ): (
        "For a recess, every vertex needs the number of its section (from 0, without"
        " gaps), and 'boden' needs one number per section."
    ),
    ("Ein Abschnitt der Vertiefung hat keine Ausdehnung."): (
        "One section of the recess has no extent."
    ),
    "Der Boden reicht über die Seitenflächen hinaus.": "The floor extends beyond the side faces.",
    ("Der Umriss der Flächen ist nicht überall nach außen gewölbt."): (
        "The outline of the faces is not convex everywhere."
    ),
    ("Die Flächen liegen nicht rundherum um eine gemeinsame Achse."): (
        "The faces do not surround a common axis."
    ),
    ("Unter den Flächen ist eine Außenseite, keine Wand einer Vertiefung."): (
        "One of the faces is an outer side, not a wall of a recess."
    ),
    ("Eine Fläche hat von der Achse aus gesehen keine Ausdehnung."): (
        "One face has no extent when seen along the axis."
    ),
    "Die Seitenflächen umschließen keinen Raum.": "The side faces do not enclose any space.",
    "1 Kraft": "1 force",
    "{n} Kräfte": "{n} forces",
    "1 Lager": "1 fixture",
    "{n} Lager": "{n} fixtures",
    "wie im Modell": "as in the model",
    "(vorläufig – ν angenommen)": "(preliminary – ν assumed)",
    "Lager bearbeiten": "Edit fixture",
    "Kraft bearbeiten": "Edit force",
    "Geschützten Bereich bearbeiten": "Edit protected region",
    "Darstellung": "Display",
    "Rang": "Rank",
    "Empfehlung": "Recommendation",
    "Brücken": "Bridges",
    "Wandbreite": "Wall width",
    "Querkontraktion nu": "Poisson's ratio nu",
    "Streckgrenze Re": "Yield strength Re",
    "bis": "to",
    "ja": "yes",
    "\n\nTrotzdem generieren?": "\n\nGenerate anyway?",
    "Exportieren": "Export",
    "ÖFFNEN IN": "OPEN IN",
    "Öffnen in": "Open in",
    "Programm hinzufügen": "Add program",
    "Programm ändern": "Change program",
    "Programm ändern ...": "Change program ...",
    "Programm entfernen": "Remove program",
    "Programm auswählen": "Select program",
    "Programm": "Program",
    "Programme": "Programs",
    "Auswählen ...": "Select ...",
    "Format": "Format",
    "Steht unter dem Knopf.": "Shown below the button.",
    "Trägt einen Slicer oder ein CAD-Programm ein. Jedes bekommt hier einen eigenen Knopf, der das "
    "Ergebnis direkt darin öffnet.": "Adds a slicer or CAD program. Each one gets its own button "
    "here that opens the result directly in it.",
    "Wähle deinen Slicer oder dein CAD-Programm. Danach gibt es dafür einen Knopf, der das "
    "Ergebnis direkt darin öffnet.": "Select your slicer or CAD program. After that there is a "
    "button that opens the result directly in it.",
    "STL für Slicer. STEP für CAD-Programme; der erste Klick rechnet die Datei und kann einige "
    "Minuten dauern.": "STL for slicers. STEP for CAD programs; the first click computes the file "
    "and can take a few minutes.",
    "Öffnet das gezeigte Ergebnis als {format} in {name}. Rechtsklick: ändern oder entfernen.": (
        "Opens the result shown as {format} in {name}. Right-click: change or remove."
    ),
    "{name} ließ sich nicht starten.": "{name} could not be started.",
    "Ergebnis an {name} übergeben.": "Result handed over to {name}.",
    "Das Programm braucht einen Namen.": "The program needs a name.",
    "Es ist kein Programm gewählt.": "No program is selected.",
    "STEP-Export": "STEP export",
    " U/min": " rpm",
    " Voxel": " voxels",
    "U/min": "rpm",
    "Ich messe stattdessen feiner.": "Measuring on a finer grid instead.",
    "aus (Support)": "off (supports)",
    "Rechenuntergrenze d_rechnen": "Computational lower limit d_rechnen",
    "Mindestdicke Druck d_druck": "Minimum thickness for printing d_druck",
    "wirksamer Mindestdurchmesser": "Effective minimum thickness",
    "Symmetrieebenen": "symmetry planes",
    "Bolzenpressung": "bolt bearing pressure",
    "Die Deckkraft": "The opacity",
    "isotropes ": "isotropic ",
    "Generisch": "Generic",
    "Baustahl S235": "Structural steel S235",
    "(trocken)": "(dry)",
    "3D-Modell": "3D model",
    "\nF = {f} am Gitter {gitter}; Kurzläufe auf {kante} ({n} Elemente), {s} s.": (
        "\nF = {f} on the grid {gitter}; short runs at {kante} ({n} elements), {s} s."
    ),
    "etwa {laenge}": "about {laenge}",
    (
        "Der normale Modus kann die Werte dieses Materials nicht schätzen: {grund} Der "
        "Experten-Modus bleibt an."
    ): ("Normal mode cannot estimate the values of this material: {grund} Expert mode stays on."),
    "Berechnung läuft": "Calculation running",
    (
        "Eine Berechnung läuft noch. Sie lässt sich nicht sauber abbrechen. Beim sofortigen "
        "Beenden geht sie verloren."
    ): (
        "A calculation is still running. It cannot be cancelled cleanly. If you quit now, it "
        "will be lost."
    ),
    (
        "Eine Berechnung läuft noch. Warte, bis sie fertig ist, bevor du ein anderes Projekt "
        "öffnest oder ein neues anlegst."
    ): (
        "A calculation is still running. Wait until it has finished before you open another "
        "project or create a new one."
    ),
    "Sofort beenden": "Quit now",
    "Warten": "Wait",
    "Diese Tastenkombination ist bereits einem Programmbefehl zugeordnet.": (
        "This key combination is already assigned to an application command."
    ),
    "Tasten und Maus zurücksetzen": ("Reset keyboard and mouse"),
    "Seite auf Standardwerte zurücksetzen": ("Restore defaults for this page"),
    "Bedienung": ("Controls"),
    "Allgemein": ("General"),
    "Zahlenbeispiel": ("Number format preview"),
    "Gilt für Oberfläche, Berichte und Meldungen der Rechnung.": (
        "Applies to the interface, reports and calculation messages."
    ),
    "Material hinzufügen ...": "Add material ...",
    "Material hinzufügen, ändern oder speichern": "Add, change or save material",
    "Maschine speichern oder löschen": "Save or delete machine",
    "Einstellung speichern oder löschen": "Save or delete setting",
    "Materialprofil importieren ...": "Import material profile ...",
    "Aktives Profil exportieren ...": "Export active profile ...",
    "Materialprofil (*.yaml *.yml)": "Material profile (*.yaml *.yml)",
    "Materialprofil exportiert": "Material profile exported",
    "Materialprofil importiert": "Material profile imported",
    (
        "Name des neuen Materials. Als Vorlage dienen die aktuell angezeigten "
        "Materialwerte; diese lassen sich im nächsten Schritt bearbeiten."
    ): (
        "Name of the new material. The currently displayed material properties are used "
        "as a template and can be edited in the next step."
    ),
    "Dieser Profilname ist bereits vergeben. Wähle einen anderen Namen.": (
        "This profile name is already in use. Choose another name."
    ),
    "Kräfte in der eingestellten Krafteinheit; Federsteifigkeiten in N/mm.": (
        "Forces use the selected force unit. Spring stiffnesses are in N/mm."
    ),
    (
        "Doppelklick auf eine Zeile öffnet ihr Fenster mit allen Angaben. Name und Zahlen "
        "kannst du auch direkt in der Tabelle ändern. "
        "OK übernimmt alle Änderungen; Abbrechen verwirft sie."
    ): (
        "Double-click a row to open its window with all details. You can also change the name "
        "and the numbers directly in the table. "
        "OK applies all changes. Cancel discards them."
    ),
    "Nach Name oder Auswahl suchen": ("Search by name or selection"),
    "Hinweise zu Lasten und Auswahl": ("Load and selection details"),
    "Alle": ("All"),
    "Auswahl löschen": ("Delete selection"),
    "Ohne Hersteller": ("No manufacturer"),
    "Profil wählen": ("Select a profile"),
    "Aktives Profil": ("Active profile"),
    "Material auswählen ...": ("Select material ..."),
    "Projektübersicht": "Project overview",
    "Klicke einen Eintrag an, um ihn zu ändern.": "Click an item to change it.",
    (
        "Hier nicht änderbar: Die Schutzbereiche sind verschieden groß oder passen zu keiner "
        "Fläche. Klicke sie in der Projektübersicht einzeln an."
    ): (
        "Cannot be changed here: the protected regions differ in size or match no face. "
        "Click them one by one in the project overview."
    ),
    "Berechnung": "Calculation",
    "Ergebnisauswertung": "Result evaluation",
    "Optimierungsziel": "Optimisation target",
    "Auflösung": "Resolution",
    "Prüfungen": "Checks",
    "Erweitert": "Advanced",
    "Noch kein Ergebnis. Im Reiter Rechnen startest du einen Lauf.": (
        "No result yet. Start a run in the Calculate tab."
    ),
    "Bestanden": "Passed",
    "Beanstandet": "Failed",
    "Nicht vollständig geprüft": "Not fully checked",
    "Kein Urteil vorhanden": "No verdict available",
    "Masse des fertigen Bauteils samt geschützter Bereiche.": (
        "Mass of the finished part including protected regions."
    ),
    "Ab 1,0 hält das Bauteil nicht mehr; der Sicherheitsfaktor ist eingerechnet.": (
        "From 1.0 the part no longer holds; the safety factor is included."
    ),
    "Die größte Verformung über alle Lastfälle.": "The largest deformation over all load cases.",
    "Stellen, an denen der Druck in der Luft beginnt.": "Places where printing starts in mid-air.",
    "Sagt, was die Prüfungen gefunden haben. Das ersetzt keinen eigenen Test.": (
        "States what the checks found. It does not replace a test of your own."
    ),
    "leichter": "lighter",
    "Leichter": "Lighter",
    "am Voxelmodell": "on the voxel model",
    "im Slicer stützen": "support in the slicer",
    "ohne Ergebnis": "no result",
    "Warnung": "Warning",
    "Umbenennen ...": "Rename ...",
    "Lauf umbenennen": "Rename run",
    "Name (leer: Datum und Uhrzeit)": "Name (empty: date and time)",
    "Auslastung": "Utilisation",
    "Optimierung starten": "Start optimisation",
    "Originalspannung beim nächsten Lauf prüfen": "Check stress in the original on the next run",
    "Alle Definitionen bearbeiten ...": "Edit all definitions ...",
    "Läufe ...": "Runs ...",
    "Ergebnis als STL exportieren ...": "Export result as STL ...",
    "Ergebnis als STEP exportieren ...": "Export result as STEP ...",
    "Protokoll anzeigen": "Show log",
    "Änderungen noch nicht angewendet": "Changes have not been applied",
    "Aufbau aktuell": "Model setup is up to date",
    "Bauteil vorbereiten": "Prepare the part",
    "Geschützte Bereiche": "Protected regions",
    "Vorbereiten": "Prepare",
    "Maßgebende Versagensart": "Governing failure mode",
    "Die Auslastung stammt aus der Prüfung am Voxelmodell.": (
        "Utilisation was calculated on the voxel model."
    ),
    "Auch für das Voxelmodell liegt kein Ergebnis der Festigkeitsprüfung vor.": (
        "No strength check result is available for the voxel model either."
    ),
    "Bei gleichen Lasten bedeutet eine geringere Nachgiebigkeit ein steiferes Bauteil.": (
        "Under the same loads, lower compliance means a stiffer part."
    ),
    (
        "Die Grenze ist 1,0. Der erste Wert gilt für den vollständig gefüllten "
        "Entwurfsraum, der zweite für das optimierte Bauteil."
    ): (
        "The limit is 1.0. The first value is for the solid design space, the second"
        " for the optimised part."
    ),  # noqa: E501
    (
        "Die Tabelle zeigt, welche Nebenbedingungen bei der letzten Iteration eingehalten waren."
    ): "The table shows which constraints were satisfied at the final iteration.",
    (
        "Mindestens ein Kennwert ist angesetzt. Ohne Messwerte für den verwendeten "
        "Werkstoff unter den vorgesehenen Herstellbedingungen ist die Festigkeitsaussage "
        "nicht belastbar."
    ): (
        "At least one material property is assumed. A reliable strength assessment requires "
        "measurements for the material under the intended manufacturing conditions."
    ),
    "den technischen Datenblättern der Hersteller": "the manufacturers’ technical data sheets",
    (
        "Richtwerte für Baustahl S235 (Normwerte der Streckgrenze, E = 210 GPa, nu = 0,3, Dichte "
        "7,85 g/cm^3)."
    ): (
        "Reference values for S235 structural steel (standard yield strength, E = 210 GPa, "
        "ν = 0.3, density 7.85 g/cm³)."
    ),
    (
        "Richtwerte für EN AW-6061 T6 (Streckgrenze Rp0,2 mindestens 240 MPa, E = 68,9 GPa, "
        "nu = 0,33, Dichte 2,70 g/cm^3)."
    ): (
        "Reference values for EN AW-6061 T6 (0.2% proof stress at least 240 MPa, E = 68.9 GPa, "
        "ν = 0.33, density 2.70 g/cm³)."
    ),
    (
        "Nicht am eigenen Werkstoff gemessen; der Sicherheitsfaktor 1,5 ist eine Annahme, "
        "keine Vorschrift. Entwurfsrechnung, kein Festigkeitsnachweis."
    ): (
        "These values have not been measured for your material. The safety factor of 1.5 is an "
        "assumption. This profile is intended for preliminary design calculations."
    ),
    "nicht ausführbar": "could not be run",
    "nicht angefordert": "not requested",
    "bestanden": "passed",
    "beanstandet": "failed",
    "nicht_ausfuehrbar": "could not be run",
    "nicht_angefordert": "not requested",
    "unvollständig": "incomplete",
    "Nachbearbeitung": "Post-processing",
    "Netzprüfung": "Mesh check",
    "Mindestdicke": "Minimum thickness",
    "Festigkeit am Voxelmodell": "Strength on the voxel model",
    "Festigkeit am fertigen Netz": "Strength on the finished mesh",
    "Voxwerk -- Kurzbericht": "Voxwerk -- Summary report",
    "Druckbarkeit": "Printability",
    "Berechnungsgrundlage": "Basis of calculation",
    "Last": "Load",
    "Dauer": "Duration",
    "Kennung": "ID",
    "in Ordnung": "OK",
    "nicht gerechnet": "not computed",
    "Startinseln": "Unsupported print islands",
    "Druckausrichtung": "Print orientation",
    "angesetzt": "assumed",
    "abgeleitet": "derived",
    "Werkstoffkennwerte": "Material properties",
    "nicht gemessen -- eine Festigkeitsaussage ist damit nicht belastbar": (
        "not measured -- a strength statement is therefore not reliable"
    ),
    "teils gemessen, teils ergänzt": "partly measured, partly supplemented",
    "geprüft ist nur das Voxelmodell, mit dem Verfahren der Optimierung": (
        "only the voxel model was checked, with the method of the optimisation"
    ),
    "keine Festigkeitsprüfung": "no strength check",
    "vorher -> fertiges Netz": "before -> finished mesh",
    "gegenüber dem voll gefüllten Entwurfsraum bei denselben Lasten; positiv "
    "heißt, das Bauteil gibt entsprechend mehr nach": (  # noqa: E501
        "compared with the completely filled design space under the same loads; positive means "
        "the part deflects correspondingly more"
    ),
    "Stellen, an denen der Druck in der Luft beginnt": "places where printing starts in mid-air",
    "Stellen, an denen der Druck in der Luft beginnt -- im Slicer stützen": (
        "places where printing starts in mid-air -- support them in the slicer"
    ),
    "Überhänge und Brücken": "Overhangs and bridges",
    "Stützen im Slicer einplanen": "plan supports in the slicer",
    "außerhalb der Vorgaben": "outside the limits",
    "Stütze prüfen": "check support",
    "vom Bett aus nicht stützbar, auch nicht mit vollem Entwurfsraum": (
        "cannot be supported from the bed, not even with the full design space"
    ),
    "Vollständiger Bericht": "Full report",
    "Kurzfassung": "Summary",
    "alle Abschnitte, Annahmen und internen Konstanten": (
        "all sections, assumptions and internal constants"
    ),
    "fertiges Netz, dazu das Voxelmodell": "finished mesh, plus the voxel model",
    "Entschieden wird am fertigen Netz, denn das wird gedruckt: ein unabhängiges"
    " Tetraedernetz des geglätteten, geschnittenen Bauteils -- andere "
    "Diskretisierung und andere Geometrie als die Optimierung, aber dieselbe "
    "Festigkeitsformel und derselbe Werkstoff. Seine Auswertevorschrift ist "
    "nicht geeicht -- die Zahlen aus dem Nachweis tragen diesen Hinweis. Ohne "
    "Nachweis am Netz entscheidet das binarisierte Voxelmodell; sonst ist es ein"
    " Zwischenwert.": (  # noqa: E501
        "The decision is made on the finished mesh, because that is what gets printed: an "
        "independent tetrahedral mesh of the smoothed, trimmed part -- different "
        "discretisation and different geometry than the optimisation, but the same strength "
        "formula and the same material. Its evaluation rule is not calibrated -- the numbers "
        "from the check carry this note. Without a check on the mesh, the binarised voxel "
        "model decides; otherwise it is an intermediate value."
    ),
    "Die Festigkeitsbedingung war **nicht Teil der Optimierung**. Gerechnet ist "
    "die Prüfung am binarisierten Voxelmodell; sie prüft die Auslastung, hat sie"
    " aber nicht herbeigeführt. Entschieden wird am fertigen Netz (Nachweis am "
    "fertigen Netz).": (
        "The strength condition was **not part of the optimisation**. The check was computed "
        "on the binarised voxel model; it checks the utilisation but did not bring it about. "
        "The decision is made on the finished mesh (check on the finished mesh)."
    ),
    "kein gesonderter Steifigkeitsvergleich gerechnet -- die Nachgiebigkeit am "
    "fertigen Netz steht unter „Nachweis am fertigen Netz“": (  # noqa: E501
        "no separate stiffness comparison computed -- the compliance on the finished mesh is "
        "listed under “Check on the finished mesh”"
    ),
    "Mehrfach": "Several",
    "Berechne {lage}": "Calculating {lage}",
    "Ich empfehle {lage} (geringste Beanspruchung zwischen den Schichten).": (
        "Recommended orientation: {lage} (lowest interlayer loading)."
    ),
    "Strg loslassen, um die Auswahl gemeinsam zu bearbeiten.": (
        "Release Ctrl to edit the selected locations together."
    ),
    "Stellen gewählt: Die Masse verteilt sich auf alle zusammen.": (
        "locations selected. The mass is shared between all of them."
    ),
    "Stellen gewählt: Die Definition gilt für alle zugleich.": (
        "locations selected. The settings apply to all of them."
    ),
    "Fläche oder Bohrung anklicken. Weitere Flächen lassen sich danach im Fenster dazuwählen.": (
        "Click a face or hole. You can add more faces in the window afterwards."
    ),
    "Mindestens eine Fläche muss gewählt bleiben.": "At least one face must stay selected.",
    "Fläche oder Bohrung im Bild anklicken.": "Click a face or hole in the view.",
    "Weitere Flächen anklicken. Noch einmal anklicken nimmt eine wieder weg.": (
        "Click more faces to add them. Click a face again to remove it."
    ),
    "Eine andere Bohrung anklicken ersetzt diese.": "Click another hole to replace this one.",
    "Auf das Feld drücken, um Flächen hinzuzufügen oder wegzunehmen.": (
        "Press the field to add or remove faces."
    ),
    "Diese Fläche wegnehmen": "Remove this face",
    "Flächen": "Faces",
    (
        "Umrandet heißt: Ein Klick im Bild wählt hier eine Fläche aus. Drücken schaltet das "
        "Auswählen aus und wieder ein."
    ): (
        "When outlined, a click in the view selects a face here. Press to turn selecting off "
        "and on again."
    ),
    (
        "Hier nicht änderbar: Die geschützten Bereiche dieser Flächen sind verschieden groß. "
        "Lösche sie zuerst oder gleiche ihren Offset an."
    ): (
        "Cannot be changed here: the protected regions of these faces differ in size. Delete "
        "them first or give them the same offset."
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
    "symmetrisch (beide Seiten)": "symmetric (both sides)",
    "Kehrt die Richtung um: ins Bauteil oder nach außen.": (
        "Reverses the direction: into the part or outwards."
    ),
    "Mehrere Stellen": "Several places",
    "Federlager": "Spring fixture",
    "Am orangen Ring im Bild ziehen dreht den Bereich.": (
        "Drag the orange ring in the view to rotate the zone."
    ),
    "An den Ringen um den Pfeil ziehen dreht die Kraft.": (
        "Drag the rings around the arrow to rotate the force."
    ),
    "Mit Strg in 15°-Schritten, Doppelklick zum Eintippen.": (
        "With Ctrl in 15° steps, double-click to type the angle."
    ),
    "Die Kraft muss von null verschieden sein.": "The force must not be zero.",
    (
        "Anteil der Kraft in dieser Richtung, im CAD-Koordinatensystem. Der Betrag oben rechnet "
        "sich daraus; änderst du ihn, bleibt die Richtung."
    ): (
        "Component of the force in this direction, in the CAD coordinate system. The magnitude "
        "above follows from it; if you change the magnitude, the direction stays."
    ),
    "Der Druck muss von null verschieden sein.": "The pressure must not be zero.",
    "Die Torsion muss von null verschieden sein.": "The torque must not be zero.",
    "Flächendruck statt Kraft; positiv drückt ins Bauteil. Er wirkt auf jede gewählte Fläche.": (
        "Surface pressure instead of a force; positive pushes into the part. It acts on every "
        "selected face."
    ),
    (
        "Moment Mx, My, Mz im CAD-Koordinatensystem, für alle gewählten Stellen zusammen; "
        "Drehsinn nach der Rechte-Hand-Regel um die jeweilige Achse."
    ): (
        "Moment Mx, My, Mz in the CAD coordinate system, for all selected locations together; "
        "direction of rotation by the right-hand rule about each axis."
    ),
    (
        "Steifigkeit kx, ky, kz in N/mm für alle Stellen zusammen (CAD-Koordinaten); null heißt: "
        "in der Richtung keine Feder."
    ): (
        "Stiffness kx, ky, kz in N/mm for all locations together (CAD coordinates); zero means: "
        "no spring in that direction."
    ),
    ("Mindestens ein Wert muss von null verschieden sein."): (
        "At least one value must differ from zero."
    ),
    "Stellen": "places",
    "verteilt nach Fläche": "distributed by area",
    "Fliehkraft": "Centrifugal force",
    "Frequenzbereich": "Frequency range",
    "Frequenzbereiche": "Frequency ranges",
    "Frequenzbereich freihalten": "Keep frequency range free",
    (
        "FREQUENZ_GEWICHT: Ist die Frequenz mit der bestellten Gewichtsreduktion nicht "
        "erreichbar, geht die Reduktion vor"
    ): (
        "FREQUENZ_GEWICHT: if the frequency cannot be reached with the requested weight "
        "reduction, the reduction takes priority"
    ),
    "Frequenzbereich bearbeiten": "Edit frequency range",
    "Von": "From",
    "Bis": "To",
    "frei halten": "keep free",
    "Hier soll das Bauteil nicht mitschwingen.": "The part should not resonate here.",
    (
        "In diesem Bereich soll das Bauteil nicht mitschwingen, zum Beispiel weil ein "
        "Motor oder die Maschine, an der es hängt, dort rüttelt."
    ): (
        "The part should not resonate in this range, for example because a motor or the machine "
        "it is attached to vibrates there."
    ),
    (
        "In diesem Bereich soll das Bauteil nicht mitschwingen, zum Beispiel weil dort ein "
        "Motor rüttelt. Ohne Eintrag wird nichts davon gerechnet."
    ): (
        "The part should not resonate in this range, for example because a motor vibrates there. "
        "Without an entry, nothing of this is calculated."
    ),
    "Wo der Bereich anfängt. Mit 0 darf das Bauteil erst über dem Ende mitschwingen.": (
        "Where the range starts. With 0, the part may only resonate above the end."
    ),
    (
        "Wo der Bereich endet. Lass Abstand: Das Bauteil schwingt auch knapp neben seiner "
        "Resonanzfrequenz mit. Rüttelt ein Motor bis 120 Hz, trage hier etwa 150 Hz ein."
    ): (
        "Where the range ends. Leave a margin: the part also resonates close to its resonance "
        "frequency. If a motor vibrates up to 120 Hz, enter about 150 Hz here."
    ),
    "Im Frequenzbereich, der frei bleiben soll, schwingt das Bauteil mit.": (
        "The part resonates within the frequency range that should stay free."
    ),
    "Der Frequenzbereich ist eine eigene Bedingung und braucht MMA.": (
        "The frequency range is a separate constraint and needs MMA."
    ),
    "Der Frequenzbereich lässt sich nur mit dem Nachweis am fertigen Netz prüfen.": (
        "The frequency range can only be checked with the verification on the finished mesh."
    ),
    (
        "Unter dem Ende des Frequenzbereichs liegen mehr Resonanzfrequenzen, als das "
        "Programm rechnet. Wähle ein niedrigeres Ende."
    ): (
        "There are more resonance frequencies below the end of the frequency range than the "
        "program calculates. Choose a lower end."
    ),
    "Bis zur gewählten Grenze gibt es keine; gezeigt sind die nächsten.": (
        "There are none up to the chosen limit; the next ones are shown."
    ),
    "Darin schwingt das Bauteil mit: ": "The part resonates in it at: ",
    "Darunter liegen mehr Resonanzfrequenzen, als das Programm rechnet.": (
        "There are more resonance frequencies below it than the program calculates."
    ),
    "nicht frei": "not free",
    "nicht geprüft": "not checked",
    "Fliehkraft ... (aus)": "Centrifugal force ... (off)",
    "Fliehkraft berücksichtigen": "Include centrifugal force",
    "Punkt der Achse": "Point on axis",
    "Richtung der Achse": "Direction of axis",
    "Drehzahl": "Rotational speed",
    (
        "Der Körper dreht sich um die Achse. Die Fliehkraft hängt von Drehzahl, "
        "Abstand zur Drehachse und Materialverteilung im Entwurf ab."
    ): (
        "The body rotates about the axis. The centrifugal load depends on rotational "
        "speed, distance from the rotation axis and the material distribution of the "
        "design."
    ),
    "WERKZEUGE": "TOOLS",
    "Anleitung": "Guide",
    (
        "Der Entwurf wird auf beiden Seiten einer Ebene gleich oder wiederholt sich rund um "
        "eine Achse. Das Menü zeigt die Wege dorthin."
    ): (
        "The design becomes the same on both sides of a plane or repeats around an axis. "
        "The menu shows the ways to set it."
    ),
    "Drehsymmetrie": "Cyclic symmetry",
    (
        "Für runde Teile: Bohrung oder etwas anderes Rundes anklicken, danach den 0°-Punkt. "
        "Der Entwurf wiederholt sich so oft um die Achse, wie du angibst."
    ): (
        "For round parts: click the hole or another round feature, then the 0° point. "
        "The design repeats around the axis as many times as you set."
    ),
    (
        "Hier ist nichts Rundes. Die Drehachse geben eine Bohrung, eine runde Außenfläche, ein "
        "Kegel oder eine runde Kante."
    ): (
        "There is nothing round here. The axis comes from a hole, a round outer face, a cone or a "
        "round edge."
    ),
    (
        "In so viele gleiche Abschnitte wird geteilt. Am besten so oft, wie sich die Bohrungen im "
        "Bauteil wiederholen."
    ): ("The number of equal sectors. Best use the number of times the holes repeat in the part."),
    "Anzahl Teilungen": "Number of sectors",
    (
        "Hier beginnt die Teilung. Der Wert kommt vom angeklickten 0°-Punkt; gemessen wird um "
        "die Drehachse, von der Achse x des CAD an."
    ): (
        "The first sector starts here. The value comes from the 0° point you clicked; it is "
        "measured around the axis, starting from the x axis of the CAD model."
    ),
    "0° liegt bei": "0° is at",
    "Jeder Abschnitt in sich gespiegelt": "Mirror each sector",
    (
        "Die linke und die rechte Hälfte jedes Abschnitts werden gleich. Die erste Spiegellinie "
        "liegt bei 0°."
    ): ("The left and right half of each sector become the same. The first mirror line is at 0°."),
    (
        "Drehsymmetrie und Symmetrieebene gehen nicht zusammen. Entferne eine von beiden; soll "
        "jeder Abschnitt in sich gespiegelt sein, gibt es dafür einen Haken bei der "
        "Drehsymmetrie."
    ): (
        "Cyclic symmetry and a symmetry plane cannot be combined. Remove one of them; to mirror "
        "each sector, use the checkbox of the cyclic symmetry."
    ),
    (
        "Die Richtung der Drehachse darf nicht null sein; sie sagt, in welche Richtung die Achse "
        "läuft, zum Beispiel (0, 0, 1)."
    ): (
        "The direction of the axis must not be zero; it tells which way the axis runs, for "
        "example (0, 0, 1)."
    ),
    (
        "Der 0°-Punkt der Drehsymmetrie liegt auf der Drehachse. Er muss daneben liegen, sonst "
        "gibt er keine Richtung an."
    ): (
        "The 0° point of the cyclic symmetry lies on the axis. It must be away from it, "
        "otherwise it gives no direction."
    ),
    (
        "Die Drehachse der Drehsymmetrie steht schräg. Sie muss entlang einer der Achsen x, y "
        "oder z des Bauteils laufen."
    ): (
        "The axis of the cyclic symmetry is tilted. It must run along one of the axes x, y or z "
        "of the part."
    ),
    (
        "Die Drehachse der Drehsymmetrie läuft nicht in Druckrichtung. Lege das Bauteil so, dass "
        "die Achse senkrecht auf dem Druckbett steht, oder entferne die Drehsymmetrie: Quer dazu "
        "gedruckt wäre jeder Abschnitt anders belastbar und anders druckbar."
    ): (
        "The axis of the cyclic symmetry does not run in the build direction. Orient the part so "
        "that the axis is perpendicular to the build plate, or remove the cyclic symmetry: "
        "printed any other way, each sector would have a different strength and printability."
    ),
    (
        "Die Drehsymmetrie passt nicht zum Bauteil: Keine Stelle wiederholt sich um die "
        "Drehachse. Prüfe, ob die Achse in der Mitte des Bauteils liegt."
    ): (
        "The cyclic symmetry does not fit the part: nothing repeats around the axis. Check that "
        "the axis is in the center of the part."
    ),
    "Anleitung, Discord-Server und Spendenseite.": "Guide, Discord server and donation page.",
    "Mitte": "Middle",
    "Senkrecht": "Perpendicular",
    "Durch Linie": "Through line",
    "Symmetrie": "Symmetry",
    "Schutzbereich": "Protected region",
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
        "Zwei Punkte anklicken: Die Symmetrieebene enthält die Verbindungslinie. Den Winkel um "
        "die Linie stellst du im Fenster ein."
    ): (
        "Click two points: the plane of symmetry contains the connecting line. You "
        "set the angle about the line in the window."
    ),
    "Symmetrieebene in der Mitte": "Symmetry plane in the middle",
    "Symmetrieebene senkrecht zur Linie": "Symmetry plane perpendicular to line",
    "Symmetrieebene durch Linie": "Symmetry plane through line",
    "Erste Fläche": "First face",
    "Zweite Fläche": "Second face",
    "Erster Punkt": "First point",
    "Zweiter Punkt": "Second point",
    "0°-Punkt": "0° point",
    "Auswählen": "Select",
    "Fläche": "Face",
    "Punkt": "Point",
    "Bohrung": "Hole",
    "Runde Außenfläche": "Round outer face",
    "Kegel": "Cone",
    "Runde Kante": "Round edge",
    "Kante": "Edge",
    "Ecke": "Corner",
    "festgelegt": "set",
    "Erste Fläche im Bild anklicken.": "Click the first face in the view.",
    "Zweite Fläche anklicken. Sie muss parallel zur ersten sein.": (
        "Click the second face. It must be parallel to the first."
    ),
    "Ersten Punkt auf dem Bauteil anklicken.": "Click the first point on the part.",
    "Zweiten Punkt auf dem Bauteil anklicken.": "Click the second point on the part.",
    "Etwas Rundes anklicken, das um die Mitte liegt: Bohrung, runde Außenfläche, Kegel oder runde "
    "Kante.": (
        "Click something round that lies around the center: a hole, round outer face, cone or "
        "round edge."
    ),
    "Hier beginnt die Teilung: Bohrung, Kante, Ecke oder Fläche neben der Achse anklicken. Es "
    "zählt ihre Mitte.": (
        "The first sector starts here: click a hole, edge, corner or face next to the axis. Its "
        "center counts."
    ),
    "Mit OK übernehmen. Ein Feld anklicken, um neu auszuwählen.": (
        "Apply with OK. Click a field to select again."
    ),
    "Die Symmetrieebene braucht einen Namen.": "The symmetry plane needs a name.",
    "Diesen Namen gibt es schon. Wähle einen anderen.": (
        "This name already exists. Choose another one."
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
    "Fest verschraubt": "Bolted tight",
    "Drehbar auf Bolzen": "Rotates on a bolt",
    "Gleitet auf der Fläche": "Slides on the face",
    "Eigene Richtungen": "Custom directions",
    "Bewegung in X": "Movement in X",
    "Bewegung in Y": "Movement in Y",
    "Bewegung in Z": "Movement in Z",
    "Bewegung quer zum Bolzen": "Movement across the bolt",
    "Bewegung entlang des Bolzens": "Movement along the bolt",
    "Drehung um den Bolzen": "Rotation about the bolt",
    ("Hält nach allen Seiten, nichts bewegt sich. Zum Beispiel eine feste Schraube."): (
        "Holds in every direction, nothing moves. For example a tight screw."
    ),
    (
        "Dreht sich frei um den Bolzen und kann nicht abrutschen. Zum Beispiel ein "
        "Gelenk. Der Bolzen drückt nur, er zieht nicht."
    ): (
        "Rotates freely about the bolt and cannot slip off. For example a hinge. The "
        "bolt only pushes, it does not pull."
    ),
    (
        "Rutscht in der Fläche frei, hebt aber nicht ab und sinkt nicht ein. Braucht "
        "ein weiteres Lager, das das Rutschen verhindert."
    ): (
        "Slides freely within the face but neither lifts off nor sinks in. Needs "
        "another fixture that prevents the sliding."
    ),
    ("Noch nichts angehakt: Das Lager hält so nichts."): (
        "Nothing ticked yet: the fixture does not hold anything."
    ),
    ("Ein Haken verhindert die Bewegung. Gemessen an der Achse der Bohrung."): (
        "A tick prevents the movement. Measured from the axis of the hole."
    ),
    ("Ein Haken verhindert die Bewegung. X, Y und Z sind die Achsen des CAD-Modells."): (
        "A tick prevents the movement. X, Y and Z are the axes of the CAD model."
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
    "Eigengewicht berücksichtigen": "Include self-weight",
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
        "Das Eigengewicht folgt der Materialverteilung im Entwurf: Wo Material "
        "entfernt wird, sinkt die Gewichtskraft. Auf Punktmassen wirkt die Schwerkraft auch; "
        "ihr Gewicht bleibt gleich. Die Richtung steht in CAD-Koordinaten."
    ): (
        "Self-weight follows the material distribution of the design: removing "
        "material reduces the gravitational load. Gravity also acts on point masses; their "
        "weight stays the same. The direction is in CAD coordinates."
    ),
    (
        "Beträge in N, im CAD-Koordinatensystem; ein Druck in MPa statt einer Kraft, eine "
        "Torsion in N mm um die Achse eines Zylinders. Die Auswahlgeometrie ändert sich "
        "hier nicht -- dafür wird neu markiert. Beim geschützten Bereich lässt sich der "
        "Offset verstellen: bei einer Bohrung die Wandstärke, beim Zapfen der Radius, bei "
        "einer Fläche die Dicke."
    ): (
        "Magnitudes in N, in the CAD coordinate system; a pressure in MPa instead of a "
        "force, a torsion in N mm about the axis of a cylinder. The selection geometry "
        "does not change here -- mark again for that. For a protected region the offset "
        "can be adjusted: the wall thickness for a hole, the radius for a boss, the "
        "thickness for a face."
    ),
    ("Experten-Modus (gemessene Werte eintragen)"): ("Expert mode (enter measured values)"),
    (
        "Aus: Nur die Datenblattwerte werden eingegeben; nu12, nu13, G13, Xc, Zc und S "
        "sind angenommen und folgen daraus. An: auch diese Werte (und die Streuungen) "
        "sind Eingaben, etwa aus eigenen Messungen."
    ): (
        "Off: only the data sheet values are entered; nu12, nu13, G13, Xc, Zc and S are "
        "assumed and follow from them. On: these values (and the scatter) are inputs too, "
        "for example from your own measurements."
    ),
    "Datenblattwerte": "Data sheet values",
    ("Weitere Datenblattwerte (ohne Rechenwirkung)"): (
        "Further data sheet values (not used in the calculation)"
    ),
    "Angenommene Werte": "Assumed values",
    "Werte aus Messung (Experten-Modus)": "Values from measurement (expert mode)",
    ("Angenommene Werte (aus den Datenblattwerten geschätzt)"): (
        "Assumed values (estimated from the data sheet values)"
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
    "Biegemodul (X-Y)": "Flexural modulus (X-Y)",
    "Biegemodul (Z)": "Flexural modulus (Z)",
    "Biegefestigkeit (X-Y)": "Flexural strength (X-Y)",
    "Biegefestigkeit (Z)": "Flexural strength (Z)",
    "Charpy-Kerbschlagzähigkeit (X-Y)": "Notched Charpy impact strength (X-Y)",
    "Charpy-Schlagzähigkeit (ungekerbt) (X-Y)": "Unnotched Charpy impact strength (X-Y)",
    "Charpy-Schlagzähigkeit (ungekerbt) (Z)": "Unnotched Charpy impact strength (Z)",
    ("Aus dem Datenblatt. Geht nicht in die Rechnung ein."): (
        "From the data sheet. Not used in the calculation."
    ),
    (
        "Aus dem Datenblatt. Geht nicht in die Rechnung ein: Sie folgt aus der "
        "Prüfmechanik und sagt nichts über Druck- oder Schubfestigkeit."
    ): (
        "From the data sheet. Not used in the calculation: it follows from the test "
        "mechanics and says nothing about compressive or shear strength."
    ),
    ("Schlagzähigkeit aus dem Datenblatt. Geht nicht in die Rechnung ein."): (
        "Impact strength from the data sheet. Not used in the calculation."
    ),
    "keine": "none",
    (
        "aus den Datenblattwerten geschätzt, nicht gemessen; damit ist das Ergebnis eine "
        "Entwurfsrechnung ohne messtechnisch abgesicherten Festigkeitsnachweis"
    ): (
        "estimated from the data sheet values, not measured; the result is therefore a "
        "design calculation without a measurement-backed strength verification"
    ),
    ("alle Werkstoffwerte sind gegeben (Datenblatt oder Messung)"): (
        "all material values are given (data sheet or measurement)"
    ),
    "&Einstellungen": "&Settings",
    "&Einstellungen ...": "&Settings ...",
    "&Speichern": "&Save",
    "&Öffnen ...": "&Open ...",
    "'Übernehmen' rechnet damit weiter.": "'Apply' uses it from now on.",
    "(alle)": "(all)",
    "(aus der Datei)": "(from the file)",
    "(keine)": "(none)",
    "(noch nicht gewählt)": "(not chosen yet)",
    "0 heißt: keine Brücken erlaubt": "0 means: no bridges allowed",
    "Gilt für die Brückenprüfung am Netz; 0 heißt: keine Brücken erlaubt": (
        "Applies to the bridge check on the mesh; 0 means: no bridges allowed"
    ),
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
    ("Einstellungen geändert. Mit „Übernehmen“ die Vorschau aktualisieren."): (
        "Settings have changed. Click Apply to update the preview."
    ),
    "Art": "Type",
    "Aufbau": "Build",
    "Aufbau fehlgeschlagen.": "Build failed.",
    "Aufgabe und Gitter": "Task and grid",
    "Aus X-Y abgeleitet": "Derived from X-Y",
    "Ausgangsmasse": "Starting mass",
    "Ausgangsmasse (Entwurfsraum)": "Starting mass (design space)",
    ("Zulässige Auslastung. Ein höherer Wert überschreitet die Festigkeitsgrenze."): (
        "Maximum allowable utilisation. A higher value exceeds the strength limit."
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
    "Neue Bauteillage": "New part orientation",
    "Die Bauteillage braucht einen Namen.": "The part orientation needs a name.",
    "Welche Bauteillage geändert wird. Mehrere braucht man nur zum Vergleichen mit „Beste Lage“.": (
        "Which part orientation is changed. You only need several to compare them with "
        "“Best orientation”."
    ),
    "Die ebene Fläche anklicken, auf der das Bauteil gedruckt wird.": (
        "Click the flat face the part is printed on."
    ),
    "Mit OK übernehmen. Ein Klick auf eine andere Fläche ersetzt die Auswahl.": (
        "Accept with OK. Clicking another face replaces the selection."
    ),
    "Diese Fläche ist nicht eben. Auf dem Druckbett liegt nur eine ebene Fläche.": (
        "This face is not flat. Only a flat face can lie on the print bed."
    ),
    "Auf dieser Fläche kann das Bauteil nicht liegen: Ein Teil davon ragt darunter hinaus.": (
        "The part cannot lie on this face: some of it extends below."
    ),
    "Modus": "Mode",
    "Anisotrop (FDM-3D-Druck)": "Anisotropic (FDM 3D printing)",
    "Wie wird das Bauteil hergestellt?": "How is the part manufactured?",
    "Isotrop (kein Druckverfahren)": "Isotropic (no printing process)",
    "Im isotropen Modus gibt es keine Bauteillage und keine Bettfläche.": (
        "In isotropic mode there is no part orientation and no build plate."
    ),
    "Modus gewechselt. 'Übernehmen' rechnet damit weiter.": (
        "Mode changed. 'Apply' uses it from now on."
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
        "hole, the radius at a boss, the thickness at a face."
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
    "Trotzdem rechnen": "Run anyway",
    "Trotzdem rechnen: Windows lagert dann auf die Festplatte aus; der Lauf kann sehr langsam "
    "werden oder abbrechen.": (
        "Run anyway: Windows then swaps to the disk; the run can become very slow or fail."
    ),
    "Der Lauf rechnet ...": "Calculation in progress ...",
    "Dezimaltrennzeichen": "Decimal separator",
    "Dichte": "Density",
    "Dicke quer zur Fläche": "thickness across the face",
    ("Die Einstellungen gelten für jedes Projekt, nicht nur für dieses."): (
        "The settings apply to every project, not just this one."
    ),
    (
        "Die Gewichtsreduktion bezieht sich auf den **Entwurfsraum ohne die "
        "geschützten Bereiche**. Gefertigt wird mehr: Die geschützten Zonen "
        "bleiben stehen."
    ): (
        "The weight reduction refers to the **design space without the "
        "protected regions**. More is manufactured: the protected regions remain."
    ),
    (
        "Die Knoten der Lagerauswahl sind in x, y und z gesperrt. Gemessen an "
        "einem Testteil: Eine starre Wandung macht das Bauteil 36 % steifer "
        "als die nachgiebige Vergleichsrechnung und zeigt am Lager ein "
        "Fünftel der Beanspruchung. Eine Schraube oder ein Bolzen stützt in "
        "Wirklichkeit weicher ab."
    ): (
        "The nodes of the fixture selection are locked in x, y and z. "
        "Measured on a test part: a rigid hole wall makes the part 36 % "
        "stiffer than the compliant reference and shows a fifth of the stress "
        "at the fixture. A screw or a bolt supports more softly in reality."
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
    "E3 (quer)": "E3 (through-thickness)",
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
    "Spannung Original": "Original stress",
    "Glättung (Schritte)": "Smoothing (steps)",
    "Stärkere Glättung macht dünne Stege dünner und verschiebt Kanten.": (
        "Stronger smoothing thins thin webs and shifts edges."
    ),
    "von Mises [MPa]": "von Mises [MPa]",
    "Tetraedernetz": "tetrahedral mesh",
    "Spitze": "peak",
    "Voxelmodell": "voxel model",
    "der größere von beiden gilt; die Druckbarkeit bindet": ("printability sets the minimum size"),
    "der größere von beiden gilt; die Rechenuntergrenze bindet": (
        "grid resolution sets the minimum size"
    ),
    "direkt eingegeben (min_durchmesser_xy_mm); Wandzahl und Wandbreite oder "
    "direkt, genau eine Quelle": (  # noqa: E501
        "entered directly (min_durchmesser_xy_mm); wall count and wall width or "
        "direct, exactly one source"  # noqa: E501
    ),
    "Haken Mindestdicke aus: keine Forderung, Messung und Hinweise entfallen": (
        "minimum thickness switched off: no requirement, measurement and notes are skipped"
    ),
    "ohne Forderung gilt die Rechenuntergrenze (kleinste Größe, die das Gitter trägt)": (
        "without a requirement the computation limit applies (smallest size the grid supports)"
    ),
    "umgeschaltet wird, sobald der Grauanteil der vorigen Iteration höchstens so groß ist [A]": (
        "switched as soon as the measure of non-discreteness of the previous "
        "iteration is at most this large [A]"
    ),
    "ob der Lauf vor der Obergrenze endet, wenn er auskonvergiert ist": (
        "whether the run ends before the limit once it has converged"
    ),
    "über so viele Iterationen müssen die Schwellen eingehalten sein": (
        "the thresholds must hold over this many iterations"
    ),
    "mittlere Änderung der Entwurfsvariablen je Iteration darunter": (
        "upper limit on the mean change in design variables per iteration"
    ),
    "relative Änderung der Nachgiebigkeit je Iteration darunter": (
        "upper limit on the relative change in compliance per iteration"
    ),
    "so viele Lastknoten (Anteil) dürfen im erodierten Entwurf ohne Material sein; ihre Last geht "
    "auf die übrigen, darüber wartet b1n": (
        "this share of load nodes may lack material in the eroded design; their load goes to the "
        "others, above it b1n waits"
    ),
    "Spannung optimiert": "Optimised stress",
    "Verformung": "Deformation",
    "Verformung [mm], in echter Größe gezeichnet": "Deformation [mm], drawn to scale",
    "Überhöhung": "Enlargement",
    "automatisch": "automatic",
    "echte Größe": "to scale",
    "eigener Wert": "own value",
    "Die Verformung dieses Lastfalls.": "The deformation of this load case.",
    (
        "Wie stark die Verformung vergrößert gezeichnet wird. Die Farben und die Skala zeigen "
        "immer die berechneten Millimeter."
    ): (
        "How much the deformation is enlarged in the drawing. The colours and the scale always "
        "show the calculated millimetres."
    ),
    "Anzahl": "Number",
    "Anhalten": "Stop",
    "Abspielen": "Play",
    "Ausschlag": "Movement",
    "Anzahl der Frequenzen, von der niedrigsten an. Mehr Frequenzen kosten mehr Zeit.": (
        "Number of frequencies, starting with the lowest. More frequencies take more time."
    ),
    (
        "Berechnet nach dem Nachweis, in welchen Frequenzen das fertige Bauteil von selbst "
        "schwingt. Lager und Punktmassen zählen mit. Danach gibt es die Ansicht "
        "„Resonanzfrequenzen“, in der du die Bewegung siehst. Braucht den Nachweis am "
        "fertigen Netz und kostet zusätzliche Zeit."
    ): (
        "After the verification, calculates the frequencies at which the finished part "
        "vibrates by itself. Fixtures and point masses are included. Afterwards there is a "
        "view “Resonance frequencies” that shows the movement. Needs the verification on the "
        "finished mesh and takes extra time."
    ),
    "Resonanzfrequenzen berechnen": "Calculate resonance frequencies",
    "Resonanzfrequenzen": "Resonance frequencies",
    "Blau bewegt sich kaum, Rot am stärksten.": "Blue hardly moves, red moves most.",
    (
        "Frequenzen, in denen das Bauteil mit seinen Lagern und Punktmassen von selbst "
        "schwingt. Klicke eine Zeile an, um die Bewegung zu sehen."
    ): (
        "Frequencies at which the part vibrates by itself with its fixtures and point "
        "masses. Click a row to see the movement."
    ),
    "Rütteln in Richtung": "Shaking direction",
    "Frequenz in Hz": "Frequency in Hz",
    "Höhe der Spitzen nur geschätzt": "Peak height is only an estimate",
    (
        "Rüttelt etwas, zum Beispiel ein Motor, nahe an einer Spitze, schwingt das Bauteil "
        "stark mit. Die Lage der Spitzen ist gerechnet. Ihre Höhe ist nur geschätzt, weil sie "
        "davon abhängt, wie stark der Werkstoff Schwingungen dämpft. Klicke eine Spitze an, um "
        "die Bewegung zu sehen."
    ): (
        "If something, such as a motor, shakes close to a peak, the part vibrates strongly. The "
        "position of the peaks is calculated. Their height is only an estimate, because it "
        "depends on how much the material dampens vibrations. Click a peak to see the movement."
    ),
    (
        "Massenanteil: So viel der Masse schwingt in dieser Richtung mit. Drehende und "
        "gegenläufige Bewegungen haben kleine Anteile."
    ): (
        "Mass share: how much of the mass moves in this direction. Twisting and opposing "
        "movements have small shares."
    ),
    (
        "Wie weit das Bauteil im Bild schwingt. Das ist nur die Darstellung: Wie weit es "
        "wirklich ausschlägt, hängt von der Anregung und der Dämpfung ab."
    ): (
        "How far the part swings in the picture. This is only the display: how far it really "
        "moves depends on the excitation and the damping."
    ),
    (
        "so viele Resonanzfrequenzen des fertigen Bauteils berechnen (0 bis 20); braucht den "
        "Nachweis am fertigen Netz"
    ): (
        "calculate this many resonance frequencies of the finished part (0 to 20); needs the "
        "verification on the finished mesh"
    ),
    (
        "Frequenzen, in denen das fertige Bauteil mit seinen Lagern und Punktmassen von "
        "selbst schwingt. Regt etwas das Bauteil nahe einer dieser Frequenzen an, kann es "
        "sich aufschaukeln; wie stark, sagt diese Rechnung nicht, dafür braucht es die "
        "Dämpfung aus eigenen Tests. Die Lager sind starr angenommen: Geben Schrauben oder "
        "Gegenstück nach, liegen die echten Frequenzen tiefer. Der Massenanteil sagt, wie viel "
        "der Masse in einer Richtung mitschwingt."
    ): (
        "Frequencies at which the finished part vibrates by itself with its fixtures and "
        "point masses. If something excites the part close to one of these frequencies, the "
        "vibration can build up; this calculation does not say how much, that needs the "
        "damping from your own tests. The fixtures are assumed to be rigid: if screws or the "
        "mating part give way, the real frequencies are lower. The mass share says how much of "
        "the mass moves in one direction."
    ),
    "500 Hz entsprechen einem Motor mit 30.000 U/min.": (
        "500 Hz correspond to a motor at 30,000 rpm."
    ),
    (
        "Berechnet nach dem Nachweis je Lastfall, beim Wievielfachen der Last das fertige "
        "Bauteil seitlich wegknickt. Das kann bei dünnen Streben unter Druck passieren, "
        "obwohl die Festigkeit reicht. Danach gibt es die Ansicht „Knicken“. Braucht den "
        "Nachweis am fertigen Netz und kostet zusätzliche Zeit je Lastfall."
    ): (
        "After the verification, calculates for each load case at how many times the load "
        "the finished part buckles sideways. This can happen to thin struts under "
        "compression although the strength is sufficient. Afterwards there is the view "
        "“Buckling”. Needs the verification on the finished mesh and takes extra time per "
        "load case."
    ),
    "Knicken prüfen": "Check buckling",
    "Knicken": "Buckling",
    "Bruchgefahr": "Failure risk",
    "Bricht hier zuerst": "Breaks here first",
    "Sicherheitsfaktor erreicht": "Target safety factor met",
    "Sicherheitsfaktor unter Zielwert": "Below target safety factor",
    "Bauteil versagt unter der angegebenen Last": "Part fails under the given load",
    "Kritische Beanspruchung": "Critical load mode",
    "Gerechnet mit Datenblattwerten. Das ersetzt keinen eigenen Test.": (
        "Calculated with data sheet values. This does not replace your own test."
    ),
    "Zug quer zu den Schichten (Z)": "Tension across layers (Z)",
    "Druck quer zu den Schichten (Z)": "Compression across layers (Z)",
    "Schub zwischen den Schichten (XZ, YZ)": "Shear between layers (XZ, YZ)",
    "Zug in der Schichtebene (XY)": "In-plane tension (XY)",
    "Druck in der Schichtebene (XY)": "In-plane compression (XY)",
    "Vergleichsspannung nach von Mises": "Von Mises stress",
    "Auslastung [%]": "Utilisation [%]",
    "Rot: Grenze erreicht": "Red: limit reached",
    "Grau: nicht bewertet, nahe an Lager oder Last": (
        "Grey: not evaluated, close to a fixture or load"
    ),
    "Die Bruchgefahr braucht je Knoten einen Wert.": (
        "The failure risk needs one value for each node."
    ),
    "alle bis": "all up to",
    "Faktor": "Factor",
    (
        "„Anzahl“: so viele, von der niedrigsten an. „alle bis“: alle bis zu dieser "
        "Frequenz, höchstens 20. Für einen Motor ist die Frequenz die Drehzahl geteilt "
        "durch 60."
    ): (
        "“Number”: this many, starting with the lowest. “all up to”: all up to this "
        "frequency, 20 at most. For a motor the frequency is the speed in rpm divided by "
        "60."
    ),
    (
        "Beim Wievielfachen der Last das Bauteil seitlich wegknickt. Klicke eine Zeile an, "
        "um zu sehen, welche Stelle dabei ausweicht."
    ): (
        "At how many times the load the part buckles sideways. Click a row to see which "
        "spot gives way."
    ),
    (
        "Das Bauteil knickt erst bei mehr als dem 100-Fachen der Last. Eine Bewegung gibt "
        "es dafür nicht."
    ): (
        "The part only buckles at more than 100 times the load. There is no movement to "
        "show for this."
    ),
    (
        "Unter 1 knickt das Bauteil schon unter der angegebenen Last. Unter 3 ist der "
        "Abstand klein, weil gedruckte Teile nie ganz gerade sind."
    ): (
        "Below 1 the part already buckles under the given load. Below 3 the margin is "
        "small, because printed parts are never perfectly straight."
    ),
    (
        "Wie weit das Bauteil im Bild ausweicht. Das ist nur die Darstellung: Die Rechnung "
        "sagt, wo und bei welcher Last es knickt, aber nicht, wie weit."
    ): (
        "How far the part moves in the picture. This is display only: the calculation says "
        "where and at which load it buckles, but not how far."
    ),
    "über 100": "over 100",
    (
        "je Lastfall berechnen, beim Wievielfachen der Last das fertige Bauteil knickt; "
        "braucht den Nachweis am fertigen Netz"
    ): (
        "calculate for each load case at how many times the load the finished part buckles;"
        " needs the verification on the finished mesh"
    ),
    (
        "statt einer Anzahl alle Resonanzfrequenzen bis zu dieser Frequenz in Hz berechnen,"
        " höchstens 20"
    ): (
        "instead of a count, calculate all resonance frequencies up to this frequency in "
        "Hz, 20 at most"
    ),
    (
        "Für die Resonanzfrequenzen gilt entweder eine Anzahl ('resonanzfrequenzen') oder "
        "eine Grenze ('resonanz_bis_Hz'), nicht beides."
    ): (
        "For the resonance frequencies use either a count ('resonanzfrequenzen') or a limit"
        " ('resonanz_bis_Hz'), not both."
    ),
    "Bis zur gewählten Grenze gibt es keine weiteren.": (
        "There are no others up to the chosen limit."
    ),
    "Bis zur gewählten Grenze gibt es keine; gezeigt ist die nächste.": (
        "There are none up to the chosen limit; the next one is shown."
    ),
    "alle gezeigt": "all shown",
    "nicht alle gezeigt": "not all shown",
    "Das Bauteil knickt schon unter der angegebenen Last.": (
        "The part already buckles under the given load."
    ),
    "Wenig Abstand: Ein nicht ganz gerades Bauteil kann schon früher knicken.": (
        "Small margin: a part that is not perfectly straight can buckle earlier."
    ),
    (
        "Der Knickfaktor sagt, beim Wievielfachen aller Lasten eines Lastfalls das fertige "
        "Bauteil seitlich wegknickt. Die Rechnung gilt für ein perfekt gerades Bauteil und "
        "kurze Belastung; gedruckte Teile sind nie ganz gerade und knicken früher, unter "
        "Dauerlast oder Wärme noch früher. Die Lager sind starr angenommen."
    ): (
        "The buckling factor says at how many times all loads of a load case the finished "
        "part buckles sideways. The calculation applies to a perfectly straight part and "
        "short loading; printed parts are never perfectly straight and buckle earlier, "
        "under permanent load or heat even earlier. The fixtures are assumed to be rigid."
    ),
    "Weicht am stärksten aus": "Moves sideways the most",
    "siehe Ansicht „Knicken“": "see the view “Buckling”",
    "kleinster Knickfaktor": "lowest buckling factor",
    "Die Knickformen brauchen je Lastfall einen Faktor und je Knoten drei Werte.": (
        "The buckling shapes need one factor per load case and three values per node."
    ),
    "Für das Knicken ist kein freier Punkt da.": (
        "There is no free point for the buckling calculation."
    ),
    "Resonanzfrequenzen bis": "Resonance frequencies up to",
    "Gezeigt sind die 20 niedrigsten; darüber gibt es bis zur Grenze noch weitere.": (
        "The 20 lowest are shown; there are more above them up to the limit."
    ),
    "Verbindet die Flächen starr": "Connects the faces rigidly",
    (
        "Für ein steifes Teil wie einen Motor, das an allen gewählten Flächen festgeschraubt "
        "ist: Es hält sie zusammen, keine kann für sich allein schwingen. Gilt nur für die "
        "Resonanzfrequenzen; Optimierung, Festigkeit und Verformung ändern sich nicht. Hängt "
        "eine Bohrung nur an einer dünnen Strebe, bleibt diese Strebe dünn."
    ): (
        "For a stiff part such as a motor that is screwed to all selected faces: it holds them "
        "together, none of them can vibrate on its own. Applies only to the resonance "
        "frequencies; optimisation, strength and deformation do not change. If a bore hangs on "
        "a thin strut only, that strut stays thin."
    ),
    "Punktmasse verbindet starr": "Point mass connects rigidly",
    (
        "Das angeschraubte Teil hält hier alle seine Flächen zusammen. Gibt es nach, liegen die "
        "echten Frequenzen tiefer. Dünne Streben im Bauteil bleiben dünn."
    ): (
        "The attached part holds all its faces together here. If it gives way, the real "
        "frequencies are lower. Thin struts in the part stay thin."
    ),
    "Punktmasse wiegt nur": "Point mass adds weight only",
    (
        "Sie versteift das Bauteil nicht. Hält das angeschraubte Teil seine Flächen starr "
        "zusammen, liegen die echten Frequenzen höher; dafür gibt es bei der Punktmasse den "
        "Haken „Verbindet die Flächen starr“."
    ): (
        "It does not stiffen the part. If the attached part holds its faces together rigidly, "
        "the real frequencies are higher; the point mass has the checkbox “Connects the faces "
        "rigidly” for this."
    ),
    (
        "Eine Punktmasse verbindet ihre Fläche starr, und dieselbe Fläche hält ein Lager in "
        "einem Teil der Richtungen. Beides zusammen lässt sich nicht rechnen. Nimm den Haken "
        "„Verbindet die Flächen starr“ weg oder trenne die Flächen."
    ): (
        "A point mass connects its face rigidly, and a fixture holds the same face in some of "
        "the directions. Both together cannot be calculated. Remove the checkbox “Connects the "
        "faces rigidly” or separate the faces."
    ),
    (
        "Für die Schwingungen hält der Bolzen auch auf Zug; mit Spiel liegen die echten "
        "Frequenzen tiefer."
    ): (
        "For the vibrations the bolt also holds in tension; with clearance the real "
        "frequencies are lower."
    ),
    "mit Lagern und Punktmassen; die weiteren stehen im ausführlichen Bericht": (
        "with fixtures and point masses; the others are in the full report"
    ),
    "Die Schwingungen brauchen je Frequenz drei Massenanteile und je Knoten drei Werte.": (
        "The vibrations need three mass shares per frequency and three values per node."
    ),
    "Der Arbeitsspeicher reicht dafür nicht.": "There is not enough memory for this.",
    (
        "Das Bauteil lässt sich mit diesen Lagern noch als Ganzes bewegen; dann gibt es "
        "keine eindeutigen Resonanzfrequenzen. Sperre an den Lagern alle Richtungen oder "
        "ergänze ein Lager."
    ): (
        "With these fixtures the part can still move as a whole; then there are no unique "
        "resonance frequencies. Lock all directions at the fixtures or add a fixture."
    ),
    "Es sind keine Resonanzfrequenzen verlangt.": "No resonance frequencies were requested.",
    "Für die Resonanzfrequenzen ist kein freier Punkt da.": (
        "There is no free point for the resonance frequencies."
    ),
    "Schwingende Masse": "Vibrating mass",
    "niedrigste Resonanzfrequenz": "lowest resonance frequency",
    "liegt ringsum an": "in contact all round",
    "Bolzenlager": "Bolt bearing",
    "Nr.": "No.",
    "Verformung und Lagerkräfte": "Deformation and fixture forces",
    "Lagerkräfte": "Fixture forces",
    "größte Verformung": "largest deformation",
    "größte Lagerkraft": "largest fixture force",
    "größte Schiefstellung einer Bohrung": "largest tilt of a hole",
    "Hinweis auf schiefe Bohrung": "Note on tilted hole",
    (
        "SCHIEF_AB_GRAD: Neigt sich eine belastete Bohrung stärker, steht im Bericht ein "
        "Hinweis. Angenommen, kein Normwert; das Urteil ändert er nicht."
    ): (
        "SCHIEF_AB_GRAD: If a loaded hole tilts further, the report shows a note. Assumed, not a "
        "standard value; it does not change the verdict."
    ),
    (
        "Klemmt dadurch der Bolzen oder trägt nur noch ein Ende, ein Moment quer zur Bohrung als "
        "eigenen Lastfall angeben oder weniger Gewicht einsparen."
    ): (
        "If this makes the bolt jam or leaves only one end carrying, add a moment across the hole "
        "as a separate load case or save less weight."
    ),
    "Moment um die Mitte der Lagerstelle": "Moment about the centre of the fixture",
    "Lagerstellen berühren sich": "Fixtures touch each other",
    (
        "Gemeinsame Punkte zählen bei der ersten Stelle. Die Summe stimmt, die Aufteilung "
        "zwischen diesen Stellen ist willkürlich."
    ): (
        "Shared points count towards the first fixture. The sum is correct, the split between "
        "these fixtures is arbitrary."
    ),
    (
        "Die Summe der Lagerkräfte ergibt nicht die Last; die Lagerkräfte werden deshalb nicht "
        "angegeben."
    ): "The fixture forces do not add up to the load; they are therefore not reported.",
    (
        "Aus dem Nachweis am fertigen Netz, in CAD-Koordinaten. Gilt für kurze Belastung bei "
        "Raumtemperatur; unter Dauerlast oder Wärme gibt Kunststoff weiter nach. Die Lager sind "
        "starr angenommen und die Vorspannung von Schrauben ist nicht enthalten: Geben Schrauben "
        "oder Gegenstück nach, ist die Verformung größer, und die Kräfte verteilen sich anders."
    ): (
        "From the verification on the finished mesh, in CAD coordinates. Valid for short loading "
        "at room temperature; under permanent load or heat, plastic keeps yielding. The fixtures "
        "are assumed rigid and the preload of screws is not included: if screws or the mating "
        "part give way, the deformation is larger and the forces are distributed differently."
    ),
    (
        "Die Verformung braucht je Lastfall und Knoten drei Werte und je Lastfall einen Höchstwert."
    ): "The deformation needs three values per load case and node and one maximum per load case.",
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
    "Bei überschrittenen Grenzen nachfragen": "Ask when limits are exceeded",
    (
        "Hält die Festigkeit oder deine Verformungsgrenze nicht, fragt das Programm nach dem "
        "Lauf, ob ab diesem Ergebnis weitergerechnet werden soll, wenn nötig mit einer "
        "geringeren Gewichtsreduktion. Die empfohlene Reduktion ist eine Schätzung; du kannst "
        "sie ändern."
    ): (
        "If the strength or your deformation limit is not met, the program asks after the run "
        "whether to continue from this result, with a lower weight reduction if necessary. The "
        "recommended reduction is an estimate; you can change it."
    ),
    "Verformung begrenzen": "Limit deformation",
    (
        "Die Optimierung verteilt das Material so, dass sich die Flächen mit Kräften oder "
        "Punktmassen höchstens so weit verschieben. Das gilt für jeden Lastfall. Geprüft wird "
        "am fertigen Bauteil, das braucht den Nachweis am fertigen Netz. Die Gewichtsreduktion "
        "bleibt, wie du sie einstellst."
    ): (
        "The optimization distributes the material so that the faces with forces or point masses "
        "move at most this far. This applies to every load case. It is checked on the finished "
        "part, which needs the verification on the finished mesh. The weight reduction stays as "
        "you set it."
    ),
    (
        "So weit dürfen sich die belasteten Flächen verschieben. Der Bericht eines Laufs nennt "
        "die Verformung deines Bauteils ohne Grenze."
    ): (
        "How far the loaded faces may move. The report of a run states the deformation of your "
        "part without a limit."
    ),
    "Verformungsgrenze überschritten": "Deformation limit exceeded",
    "Ab diesem Ergebnis weiterrechnen?": "Continue from this result?",
    "Verformungsgrenze": "Deformation limit",
    (
        " Der Unterschied ist groß, wahrscheinlich hat die Rundung dünne Streben geschwächt. "
        "Dann hilft auch eine kleinere Rundung mit „Neu fertigstellen“."
    ): (
        " The difference is large; rounding has probably weakened thin struts. In that case a "
        "smaller rounding with “Finish again” also helps."
    ),
    "eingehalten": "met",
    "nicht eingehalten": "not met",
    "Verformung an den Lastflächen": "Deformation at the loaded faces",
    "Größte Verformung": "Largest deformation",
    "Größte Verformung an den Lastflächen": "Largest deformation at the loaded faces",
    "Die Verformungsgrenze lässt sich nur mit dem Nachweis am fertigen Netz prüfen.": (
        "The deformation limit can only be checked with the verification on the finished mesh."
    ),
    "Die Verformungsgrenze braucht mindestens einen Knoten.": (
        "The deformation limit needs at least one node."
    ),
    "Die Verformungsgrenze ist eine eigene Bedingung und braucht MMA.": (
        "The deformation limit is a separate constraint and needs MMA."
    ),
    (
        "Die Verformungsgrenze gilt an den Flächen, an denen Kräfte oder Punktmassen angreifen; "
        "dieses Projekt hat keine. Lege eine Kraft oder Punktmasse fest oder schalte die "
        "Verformungsgrenze aus."
    ): (
        "The deformation limit applies to the faces with forces or point masses; this project has "
        "none. Define a force or point mass, or switch the deformation limit off."
    ),
    (
        "Die Verformungsgrenze für den Lauf ('verformung_im_lauf_mm') braucht eine Grenze "
        "('verformung_mm') und darf nicht größer sein als sie."
    ): (
        "The deformation limit for the run ('verformung_im_lauf_mm') needs a limit "
        "('verformung_mm') and must not be larger than it."
    ),
    "Festigkeit hält nicht": "Strength not sufficient",
    "Abbrechen und Eingaben überarbeiten": "Cancel and revise inputs",
    "Weiter mit neuen Werten": "Continue with new values",
    "Mit weniger Gewichtsreduktion ab diesem Ergebnis weiterrechnen?": (
        "Continue from this result with less weight reduction?"
    ),
    "empfohlene Reduktion": "recommended reduction",
    (
        "Geschätzt mit der Formel V · (1 + 0,5 · (Auslastung − 1)) aus der Auslastung dieses "
        "Laufs; nicht nachgerechnet."
    ): (
        "Estimated with the formula V · (1 + 0.5 · (utilisation − 1)) from the utilisation of "
        "this run; not recalculated."
    ),
    (
        "Die Formel verlangte mehr als den ganzen Entwurfsraum. Der volle Entwurfsraum hält, die "
        "bestellte Reduktion nicht; empfohlen ist die Mitte dazwischen. Nicht nachgerechnet."
    ): (
        "The formula asked for more than the whole design space. The full design space holds, "
        "the requested reduction does not; the midpoint between them is recommended. Not "
        "recalculated."
    ),
    (
        "  Das Ziel der Konfiguration bleibt unverändert. Zum Weiterrechnen ab diesem Ergebnis "
        "die Reduktion ändern und neu starten (im Fenster: Rückfrage nach dem Lauf)."
    ): (
        "  The target of the configuration stays unchanged. To continue from this result, change "
        "the reduction and start again (in the window: question after the run)."
    ),
    (
        ". Weiterrechnen ab einem Lauf geht nur, wenn sich außer der Gewichtsreduktion nichts "
        "geändert hat; sonst neu rechnen."
    ): (
        ". Continuing from a run is only possible if nothing but the weight reduction has "
        "changed; otherwise calculate again."
    ),
    (
        "Weiterrechnen ab einem Lauf geht nicht zugleich mit Fortsetzen oder neu Fertigstellen."
    ): "Continuing from a run cannot be combined with resuming or finishing again.",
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
        "and calculated on the tetrahedral mesh with the current fixtures and loads, without "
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
        "Calculates the fully filled part on the mesh with the current fixtures and loads, "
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
    "Öffnen": "Open",
    "Projekt oder 3D-Modell": "Project or 3D model",
    "3D-Modell, neuer Entwurf": "3D model, new draft",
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
    "Womit fängst du an?": "Where do you want to start?",
    "Bauteil öffnen (STEP oder STL) ...": "Open a part (STEP or STL) ...",
    "Projekt öffnen ...": "Open a project ...",
    "Zuletzt benutzt": "Recently used",
    "So geht es": "How it works",
    "Der Raum, in dem Material stehen darf": "The space that material may fill",
    "Wo das Teil befestigt ist": "Where the part is held",
    "Was daran zieht oder drückt": "What pulls or pushes on it",
    "Womit du druckst und auf welcher Fläche es liegt": (
        "What you print with and which face lies on the bed"
    ),
    "Ziel wählen und starten": "Choose a goal and start",
    "heute": "today",
    "gestern": "yesterday",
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
    "Ergebnis geschrieben": "Result written",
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
    "Lager": "Fixture",
    "Lager und Kräfte": "Fixtures and forces",
    "Lager und Kräfte ...": "Fixtures and forces ...",
    "Lager, Kräfte und geschützte Bereiche": "Fixtures, forces and protected regions",
    "Lagerung": "Fixtures",
    "Stützmodus": "Print support mode",
    "Ohne Stützen": "Without print supports",
    "Möglichst wenig Stützen": "Minimise print supports",
    "Stützbedarf unbeschränkt": "Unrestricted print supports",
    "Gewicht des geschätzten Stützbedarfs in der normierten Zielfunktion": (
        "Weight of the estimated support demand in the normalized objective"
    ),
    "ob eine beta-Stufe nach der Umschaltung auf b1n früher endet, sobald der Entwurf in ihr "
    "zur Ruhe gekommen ist": (
        "Whether a beta stage after the switch to b1n ends early once the design has settled in it"
    ),
    "so viele Iterationen läuft jede beta-Stufe mindestens": (
        "Every beta stage runs at least this many iterations"
    ),
    "über so viele Iterationen muss die Stufe ruhig sein": (
        "The stage must be settled over this many iterations"
    ),
    "Druckvorgabe für diesen Lauf. Stützstrukturen erzeugt der Slicer.": (
        "Print setting for this run. The slicer generates the supports."
    ),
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
        "Click a face of the part. Rotate with the pressed wheel, pan with the right mouse button."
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
    "Lager anlegen": "Create fixture",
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
    ): (
        "How far the protected region reaches beyond the face. Material inside it is not optimised."
    ),
    "Wähle zuerst eine Materialklasse.": "Choose a material class first.",
    "Xc (Druck, Ebene)": "Xc (in-plane compressive strength)",
    "Xt (Zug, Ebene)": "Xt (in-plane tensile strength)",
    "Xt / Xc (eben)": "Xt / Xc (in plane)",
    "Z aus X-Y": "Z from X-Y",
    "Zapfen": "boss",
    "Zc (Druck, quer)": "Zc (through-thickness compressive strength)",
    "Zeile löschen": "Delete row",
    "Zielmasse": "Target mass",
    "Zielmasse (Entwurfsraum)": "Target mass (design space)",
    ("Zielmasse plus geschützte Masse -- das kommt auf die Waage"): (
        "target mass plus protected mass -- this is what goes on the scales"
    ),
    "Zt (Zug, quer)": "Zt (through-thickness tensile strength)",
    "Zt / Zc (quer)": "Zt / Zc (through-thickness)",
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
    "alle so viele Iterationen steigt beta": "number of iterations between increases in beta",
    "alle so viele Iterationen steigt p": "number of iterations between increases in p",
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
    "gelagerte Knoten": "fixed nodes",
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
    "kleinster Durchmesser XY": "smallest diameter in XY",
    "kraft": "force",
    "feder": "spring fixture",
    "symmetrie": "symmetry",
    "lager": "fixture",
    "leere Elemente": "empty elements",
    "meist die schwache Richtung": "usually the weak direction",
    "mit geschützten Zonen": "including protected regions",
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
        "design space are unavailable."
    ),
    ("noch nicht gerechnet -- keine Festigkeitsprüfung übergeben"): (
        "no strength check result is available"
    ),
    ("noch nicht gerechnet -- keine Konstanten übergeben"): ("no constants were provided"),
    ("noch nicht gerechnet -- keine Messung am Netz übergeben"): (
        "no mesh measurement is available"
    ),
    ("noch nicht gerechnet -- keine Netzprüfung übergeben"): ("no mesh check result is available"),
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
        "this many element layers around fixtures and loads are excluded from "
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
    "Wirksamer Überhangwinkel": "Effective overhang angle",
    (
        "auf dem Voxelraster (Stütze über mehrere Schichten); diagonale Wände müssen steiler stehen"
    ): "on the voxel grid (support over several layers); diagonal walls must be steeper",
    (
        "von der Waagerechten gemessen wie in Bambu Studio, OrcaSlicer und PrusaSlicer: "
        "flachere Unterseiten gelten als Überhang; 0 = aus, 90 = nur senkrechte Wände"
    ): (
        "measured from the horizontal as in Bambu Studio, OrcaSlicer and PrusaSlicer: "
        "flatter undersides count as overhangs; 0 = off, 90 = vertical walls only"
    ),
    (
        "Ab welchem Winkel eine Unterseite ohne Stützen druckbar ist, gemessen von der "
        "Waagerechten wie in Bambu Studio, OrcaSlicer und PrusaSlicer (dort "
        "„Schwellenwinkel“). Flachere Unterseiten gelten als Überhang. 0 = aus, 90 = nur "
        "senkrechte Wände. Cura misst von der Senkrechten: dort 90 minus diesen Wert."
    ): (
        "From which angle an underside prints without supports, measured from the "
        "horizontal as in Bambu Studio, OrcaSlicer and PrusaSlicer (their “threshold "
        "angle”). Flatter undersides count as overhangs. 0 = off, 90 = vertical walls "
        "only. Cura measures from the vertical: there use 90 minus this value."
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
    # Nachtrag 27.11.2026: Oberfläche vollständig (Test test_uebersetzung_vollstaendig)
    (
        "Es ist keine Bauteillage markiert. Wähle 'Bettfläche' und klicke die "
        "Fläche an, auf der das Teil stehen soll; für eine Empfehlung braucht es "
        "mindestens zwei."
    ): (
        "No part orientation is marked. Choose 'Bed face' and click the face the "
        "part should stand on; a recommendation needs at least two."
    ),
    (
        "Es ist nur eine Bauteillage markiert: Dann gibt es nichts zu "
        "vergleichen, und es läuft keine Berechnung. Markiere eine zweite "
        "Bettfläche für eine Empfehlung."
    ): (
        "Only one part orientation is marked: there is nothing to compare, and "
        "no calculation runs. Mark a second bed face to get a recommendation."
    ),
    "Für die Empfehlung fehlt ein Lager: Ohne Lager lässt sich nichts berechnen.": (
        "The recommendation needs a fixture: without one nothing can be calculated."
    ),
    "Für die Empfehlung fehlt eine Kraft: Die Lage hängt davon ab, wo belastet wird.": (
        "The recommendation needs a force: the orientation depends on where the load acts."
    ),
    "Im isotropen Modus gibt es keine Bauteillage und keine Empfehlung.": (
        "In isotropic mode there is no part orientation and no recommendation."
    ),
    "Die Intensität der verdeckten Kanten": "The intensity of hidden edges",
    " Ein isotropes Profil trägt 'typ: isotrop'.": " An isotropic profile carries 'typ: isotrop'.",
    (
        "Es fehlt die Bauteillage. Wähle im Reiter VORBEREITEN 'Bettfläche' und "
        "klicke die Fläche an, auf der das Bauteil gedruckt wird -- ohne sie "
        "lässt sich die Datei nicht wieder lesen."
    ): (
        "The part orientation is missing. In the PREPARE tab choose 'Bed face' "
        "and click the face the part is printed on -- without it the file cannot "
        "be read again."
    ),
    (
        "Es fehlt ein Lager. Klicke im Fenster die Fläche an, an der das Bauteil "
        "gehalten wird -- ohne Lager ist das Gleichungssystem nicht lösbar. Ein "
        "Federlager (Abschnitt 'federn' der Datei) genügt auch."
    ): (
        "A fixture is missing. Click the face where the part is held -- without "
        "a fixture the system of equations cannot be solved. A spring fixture "
        "(section 'federn' of the file) is also enough."
    ),
    (
        "Es fehlt eine Kraft. Klicke die Fläche an, an der die Last angreift, "
        "und gib ihren Betrag in Newton an."
    ): (
        "A force is missing. Click the face where the load acts and enter its magnitude in newtons."
    ),
    "ein isotropes": "an isotropic",
    "kein isotropes": "no isotropic",
    "keine Ordner": "no folders",
    (
        "Die angeklickte Fläche ist eben: Ihre Normalen zeigen alle in dieselbe "
        "Richtung. Ein geschützter Bereich um eine Bohrung braucht eine "
        "Zylinderfläche -- klicke auf die Wandung des Lochs, nicht auf die "
        "Deckfläche daneben."
    ): (
        "The clicked face is flat: its normals all point in the same direction. "
        "A protected region around a hole needs a cylindrical face -- click the "
        "wall of the hole, not the face next to it."
    ),
    (
        "Die angeklickte Fläche ist eben: Ihre Normalen zeigen alle in dieselbe "
        "Richtung. Eine Senkung ist eine Kegelfläche -- klicke auf die Schräge, "
        "nicht auf die Deckfläche daneben."
    ): (
        "The clicked face is flat: its normals all point in the same direction. "
        "A countersink is a conical face -- click the slope, not the face next to it."
    ),
    (
        "Die angeklickte Fläche ist ein Zylinder, kein Kegel: Ihre Normalen "
        "stehen senkrecht zur Achse."
    ): ("The clicked face is a cylinder, not a cone: its normals are perpendicular to the axis."),
    (
        "Eine gewölbte Fläche lässt sich nur bei einem STEP-Bauteil als Ganzes "
        "wählen: Dort ist bekannt, wo die CAD-Fläche endet. Bei STL eine ebene "
        "Fläche, eine Bohrung oder eine Senkung anklicken."
    ): (
        "A curved face can only be selected as a whole on a STEP part: there it "
        "is known where the CAD face ends. For STL, click a flat face, a hole or "
        "a countersink."
    ),
    "Das angeklickte Flächenstück hat keine Ausdehnung; daraus entsteht keine Zone.": (
        "The clicked patch has no extent; no zone can be made from it."
    ),
    (
        "Die Normale der angeklickten Fläche ist der Nullvektor. Ein Klick ohne "
        "Flächennormale trifft keine Fläche -- in den leeren Raum geklickt?"
    ): (
        "The normal of the clicked face is the zero vector. A click without a "
        "face normal hits no face -- did you click into empty space?"
    ),
    "Eine Bettfläche braucht einen Namen; er steht später in der Datei.": (
        "A bed face needs a name; it is written to the file later."
    ),
    (
        "Unter dem Klick liegt ein kegeliger Zapfen, keine Senkung. Eine "
        "Schutzzone um einen Kegelzapfen ist nicht vorgesehen; markiere ihn mit "
        "einem Quader oder in der Konfigurationsdatei."
    ): (
        "Under the click is a conical boss, not a countersink. A protected region "
        "around a conical boss is not provided; mark it with a box or in the "
        "configuration file."
    ),
    (
        "Unter dem Klick liegt keine ebene Fläche und keine Bohrung, sondern "
        "eine gekrümmte Fläche (Verrundung, Freiform). Eine Ebene durch den "
        "Trefferpunkt würde jede Stelle des Bauteils auf dieser Ebene mitsperren "
        "oder mitbelasten. Gewölbte Flächen lassen sich als Ganzes nur bei einem "
        "STEP-Bauteil wählen; bei STL eine ebene Fläche oder die Wandung der "
        "Bohrung anklicken."
    ): (
        "Under the click is neither a flat face nor a hole, but a curved face "
        "(fillet, freeform). A plane through the hit point would also fix or "
        "load every point of the part on that plane. Curved faces can only be "
        "selected as a whole on a STEP part; for STL, click a flat face or the "
        "wall of the hole."
    ),
    "Der Punkt der Drehachse braucht drei endliche Zahlen (CAD-Koordinaten).": (
        "The point of the rotation axis needs three finite numbers (CAD coordinates)."
    ),
    "Dicke unter der gewölbten Fläche, ins Material": (
        "Thickness below the curved face, into the material"
    ),
    (
        "Die Richtung der Achse braucht drei endliche Zahlen und darf nicht null "
        "sein; sie sagt, in welche Richtung die Drehachse läuft, zum Beispiel (0, 0, 1)."
    ): (
        "The direction of the axis needs three finite numbers and must not be "
        "zero; it says which way the rotation axis runs, for example (0, 0, 1)."
    ),
    (
        "Die Richtung der Schwerkraft braucht drei endliche Zahlen und darf "
        "nicht null sein; sie sagt, wohin die Schwerkraft zeigt, zum Beispiel (0, 0, -1)."
    ): (
        "The direction of gravity needs three finite numbers and must not be "
        "zero; it says where gravity points, for example (0, 0, -1)."
    ),
    "Jede Zeile braucht einen Namen; eine ist leer.": "Every row needs a name; one is empty.",
    "Lager und Federn": "Fixtures and springs",
    "Offset radial an beiden Kreisen der Senkung": (
        "Radial offset at both circles of the countersink"
    ),
    "Dasselbe für G13. Hier die größte, weil G13 selten gemessen und meist nur geschätzt ist.": (
        "The same for G13. The largest here, because G13 is rarely measured and "
        "mostly only estimated."
    ),
    "Dasselbe für den Zwischenschichtschub.": "The same for interlayer shear.",
    (
        "Dichte des gedruckten Materials, wie im Datenblatt (PLA etwa 1,24). "
        "Intern rechnet das Programm in t/mm^3. Sie geht in die Masse ein, nicht "
        "in die Festigkeit."
    ): (
        "Density of the printed material, as in the data sheet (PLA about 1.24). "
        "Internally the program calculates in t/mm^3. It enters the mass, not the strength."
    ),
    (
        "Die zulässige Spannung ist die Festigkeit geteilt durch diesen Wert. Er "
        "gehört zum Material und nicht zur Studie -- deshalb steht er hier und "
        "nicht bei den Eingaben."
    ): (
        "The allowable stress is the strength divided by this value. It belongs "
        "to the material and not to the study -- that is why it is here and not "
        "with the inputs."
    ),
    (
        "Druckfestigkeit längs der Bahnen. Datenblätter nennen sie selten; "
        "angesetzt wird sie gleich der Zugfestigkeit, weil gedruckte Proben "
        "unter Druck knicken statt zu fließen."
    ): (
        "Compressive strength along the paths. Data sheets rarely give it; it is "
        "set equal to the tensile strength, because printed specimens buckle "
        "under compression instead of yielding."
    ),
    "Druckfestigkeit quer zu den Schichten. Angesetzt wie Zt.": (
        "Compressive strength across the layers. Set like Zt."
    ),
    (
        "Kontraktion in Druckrichtung bei Zug in der Schichtebene. Steht in "
        "keinem Datenblatt; die Klasse setzt sie an."
    ): (
        "Contraction in the print direction under tension in the layer plane. "
        "Not in any data sheet; the class sets it."
    ),
    (
        "Querkontraktion innerhalb der Schichtebene: Wie stark sich das Material "
        "quer zusammenzieht, wenn man längs daran zieht. Dimensionslos, bei "
        "Kunststoffen 0,33 bis 0,40."
    ): (
        "Poisson's ratio within the layer plane: how much the material contracts "
        "crosswise when pulled lengthwise. Dimensionless, 0.33 to 0.40 for plastics."
    ),
    (
        "Scherfestigkeit zwischen zwei Schichten. Häufig die führende "
        "Versagensart bei gedruckten Teilen."
    ): ("Shear strength between two layers. Often the leading failure mode of printed parts."),
    (
        "Schubmodul zwischen den Schichten -- der Widerstand gegen Abgleiten "
        "einer Schicht auf der nächsten. Eine **eigene** Konstante: aus E und nu "
        "nicht zu berechnen."
    ): (
        "Shear modulus between the layers -- the resistance against one layer "
        "sliding on the next. A separate constant: it cannot be calculated "
        "from E and nu."
    ),
    (
        "Wie weit Zt streut. Daraus entstehen der niedrige und der hohe "
        "Materialwert, und daraus der Auslastungsbereich im Bericht."
    ): (
        "How much Zt scatters. The low and high material values come from it, "
        "and from those the utilisation range in the report."
    ),
    (
        "Zugfestigkeit längs der Bahnen. Im Datenblatt 'Tensile strength X-Y'. "
        "Der Wert, der dort meist allein steht."
    ): (
        "Tensile strength along the paths. In the data sheet 'Tensile strength "
        "X-Y'. The value that usually stands alone there."
    ),
    (
        "Zugfestigkeit quer zu den Schichten -- meist die schwache Richtung und "
        "oft die, an der ein Bauteil bricht."
    ): (
        "Tensile strength across the layers -- usually the weak direction and "
        "often the one in which a part breaks."
    ),
    (
        "Zugmodul in der Schichtebene, also längs der gedruckten Bahnen. Es gilt "
        "E2 = E1. Im Datenblatt heißt er oft 'Young's modulus X-Y'."
    ): (
        "Tensile modulus in the layer plane, i.e. along the printed paths. E2 = "
        "E1 applies. In the data sheet it is often called 'Young's modulus X-Y'."
    ),
    (
        "Zugmodul quer zu den Schichten, also in Druckrichtung. Meist kleiner "
        "als E1, weil die Schichten aneinander hängen und nicht aus einem Stück sind."
    ): (
        "Tensile modulus across the layers, i.e. in the print direction. Usually "
        "smaller than E1, because the layers are joined to each other and not "
        "made in one piece."
    ),
    "1,7 * wirksamer Mindestdurchmesser, damit auch Wände ihn einhalten": (
        "1.7 * effective minimum diameter, so that walls also meet it"
    ),
    "; Wandzahl und Wandbreite oder direkt, genau eine Quelle": (
        "; wall count and wall width or directly, exactly one source"
    ),
    "Brücke aus: Die Prüfung am Netz lässt keine Brücke zu": (
        "Bridge off: the check on the mesh allows no bridge"
    ),
    (
        "Dichteschwelle, über der im erodierten Entwurf jede Last über "
        "Flächennachbarn an ein Lager anschließen muss; sonst wartet die "
        "Umschaltung auf b1n"
    ): (
        "Density threshold above which, in the eroded design, every load must "
        "connect to a fixture through face neighbours; otherwise the switch to b1n waits"
    ),
    "Projektionsschwelle des dilatierten Entwurfs (Volumen nach b1n, ohne Überhangfilter)": (
        "Projection threshold of the dilated design (volume under b1n, without overhang filter)"
    ),
    "Projektionsschwelle des erodierten Entwurfs (c und Festigkeit nach b1n)": (
        "Projection threshold of the eroded design (c and strength under b1n)"
    ),
    "Support aus: Der Überhangfilter entfällt, Überhänge sind erlaubt": (
        "Support off: the overhang filter is dropped, overhangs are allowed"
    ),
    "ab diesem beta kann auf b1n umgeschaltet werden": (
        "from this beta on, the switch to b1n is possible"
    ),
    "ab diesem p kann auf die reduziert robuste Formulierung b1n umgeschaltet werden": (
        "from this p on, the switch to the reduced robust formulation b1n is possible"
    ),
    "alle so viele Iterationen wird V*_dil nach Gl. 13 nachgeführt": (
        "V*_dil is updated every so many iterations according to Eq. 13"
    ),
    "der größere von beiden gilt; ": "the larger of the two applies; ",
    "die Druckbarkeit bindet": "printability governs",
    "die Rechenuntergrenze bindet": "the computational lower limit governs",
    (
        "Der Sicherheitsfaktor gibt an, welches Vielfache der angegebenen Last das Bauteil "
        "rechnerisch tragen soll. Bei Faktor 2 wird die doppelte Last angesetzt. Dieser Wert "
        "ersetzt den Sicherheitsfaktor des Werkstoffprofils."
    ): (
        "The safety factor specifies the load multiplier used in the estimate. A factor of 2 "
        "represents twice the specified load. This value replaces the safety factor in the "
        "material profile."
    ),
    "Die Analyse läuft; sie dauert je nach Bauteil ein bis fünf Minuten.": (
        "The analysis is running; depending on the part it takes one to five minutes."
    ),
    "Für diesen Faktor liegen keine Kurzläufe vor. Bitte Rechnen drücken.": (
        "There are no short runs for this factor. Please press Calculate."
    ),
    (
        "Kurze Optimierungsläufe auf einem groben Gitter schätzen die erreichbare "
        "Gewichtsreduktion unter den angegebenen Lasten. Die Spanne beruht auf angenommenen "
        "Festigkeitswerten. Für den Festigkeitsnachweis ist eine gesonderte Prüfung "
        "erforderlich."
    ): (
        "Short optimisation runs on a coarse grid estimate the achievable weight reduction "
        "under the specified loads. The range is based on assumed strength values. Verifying "
        "the strength requires a separate check."
    ),
    "Rechnen": "Calculate",
    (
        "Schnellanalyse: Wie viel Material kann weg?"
    ): "Quick analysis: how much material can be removed?",
    "Sicherheitsfaktor:": "Safety factor:",
    " (nur Auskunft)": " (information only)",
    (
        "Anteil der gesamten Bauteiloberfläche, der flacher als der eingestellte "
        "Überhangwinkel nach unten zeigt und nicht auf dem Druckbett liegt."
    ): (
        "Share of the total part surface that faces downward flatter than the "
        "set overhang angle and does not rest on the build plate."
    ),
    "Stützbedürftige Oberfläche": "Surface requiring support",
    "Beste Bauteillage berechnen": "Calculate best part orientation",
    (
        "Das wichtigste Kriterium ist die Beanspruchung zwischen den Schichten durch Zug quer "
        "zur Schicht und durch Schub. Ein kleinerer Index ist günstiger. Zum Vergleich zeigt "
        "die Tabelle auch die stützbedürftige Oberfläche und die Auflagefläche auf dem "
        "Druckbett."
    ): (
        "The primary criterion is loading between layers due to through-thickness tension and "
        "interlayer shear. A lower index is better. The table also shows the surface area "
        "requiring support and the contact area on the build plate."
    ),
    (
        "Die Berechnung läuft. Sie dauert je nach Bauteil Sekunden bis Minuten; "
        "Abbrechen wirkt nach der Lage, die gerade gerechnet wird."
    ): (
        "The calculation is running. Depending on the part it takes seconds to "
        "minutes; Cancel takes effect after the orientation currently being calculated."
    ),
    "Die Berechnung wurde abgebrochen. Es hat sich nichts geändert.": (
        "The calculation was cancelled. Nothing has changed."
    ),
    "Diese Lage übernehmen": "Use this orientation",
    "Größe der Fläche, auf der das Teil steht; je größer, desto sicherer steht es.": (
        "Size of the face the part stands on; the larger, the more securely it stands."
    ),
    "Keine Änderung": "No change",
    "Wird abgebrochen, sobald die laufende Lage fertig ist ...": (
        "Cancelling as soon as the current orientation is finished ..."
    ),
    (
        "Der Index setzt Zug quer zur Schicht und Zwischenschichtschub ins Verhältnis zur "
        "jeweiligen Festigkeit. Die Kurzrechnung bewertet den gefüllten Entwurfsraum außerhalb "
        "der Lasteinleitungszonen und fasst die Elementwerte mit dem Potenzmittel zusammen."
    ): (
        "The index compares through-thickness tension and interlayer shear with their "
        "respective strengths. The calculation uses the filled design space, excludes load "
        "introduction zones and combines the element indices using a power mean."
    ),
    "Beanspruchung zwischen den Schichten\n(Index, kleiner ist besser)": (
        "Interlayer loading\n(index, lower is better)"
    ),
    "Darstellung in der 3D-Ansicht": "Display in the 3D view",
    "Intensität der verdeckten Kanten": "Intensity of hidden edges",
    (
        "Kanten, die vom Betrachter weg zeigen, also hinten liegen. 100 % sind "
        "sie so kräftig wie die sichtbaren Kanten, 0 % sind sie nicht mehr zu "
        "sehen. Welche Kante hinten liegt, ist eine Näherung."
    ): (
        "Edges facing away from the viewer, i.e. lying at the back. At 100 % "
        "they are as strong as the visible edges, at 0 % they can no longer be "
        "seen. Which edge lies at the back is an approximation."
    ),
    "Transparenz des Bauteils": "Transparency of the part",
    "Verdeckte Kanten gestrichelt": "Hidden edges dashed",
    (
        "Wie durchsichtig das Bauteil ist, sobald etwas darin liegt (Lager, "
        "Kraft, geschützter Bereich). 0 % ist massiv, 100 % ganz durchsichtig; "
        "je höher, desto besser sieht man hinein."
    ): (
        "How transparent the part is as soon as something lies inside it "
        "(fixture, force, protected region). 0 % is solid, 100 % fully "
        "transparent; the higher, the better you can see inside."
    ),
    "&Datei": "&File",
    # Updates (ui/qt/aktualisieren.py, 06.12.2026)
    "Nach &Updates suchen ...": "Check for &updates ...",
    "Nach Updates suchen": "Check for updates",
    "Update": "Update",
    "Update verfügbar": "Update available",
    "Voxwerk {neu} ist verfügbar. Installiert ist {alt}.": (
        "Voxwerk {neu} is available. You have {alt} installed."
    ),
    "Was sich geändert hat:": "What has changed:",
    "(Keine Beschreibung im Release.)": "(No description in the release.)",
    "Alle Änderungen auf GitHub ansehen": "See all changes on GitHub",
    (
        "Diese Fassung läuft nicht aus dem Setup (zum Beispiel aus dem Quellcode). "
        "Lade das Update von der Release-Seite oder aktualisiere mit git."
    ): (
        "This copy was not installed with the setup (for example, it runs from source). "
        "Download the update from the release page or update with git."
    ),
    "Jetzt aktualisieren": "Update now",
    "Später": "Later",
    (
        "GitHub war nicht erreichbar. Prüfe die Internetverbindung und versuche es später "
        "noch einmal."
    ): "Could not reach GitHub. Check your internet connection and try again later.",
    "Du hast die neueste Fassung ({nummer}).": "You have the latest version ({nummer}).",
    "Lade Voxwerk {nummer} herunter ...": "Downloading Voxwerk {nummer} ...",
    "Download abgebrochen.": "Download cancelled.",
    "Zu diesem Release gibt es keine Prüfsumme. Lade das Update von der Release-Seite.": (
        "This release has no checksum. Download the update from the release page."
    ),
    (
        "Die Prüfsumme des Updates stimmt nicht; die Datei wurde verworfen. "
        "Versuche es noch einmal."
    ): "The checksum of the update does not match; the file was discarded. Please try again.",
    "Die Antwort von GitHub enthält kein Feld tag_name.": (
        "The response from GitHub has no tag_name field."
    ),
    "Die Antwort von GitHub ist kein Objekt.": "The response from GitHub is not an object.",
    "Das Update konnte nicht heruntergeladen werden.": "The update could not be downloaded.",
    (
        "Das Update ist heruntergeladen. Voxwerk wird jetzt geschlossen, das Update "
        "installiert und Voxwerk danach neu gestartet. Ungespeicherte Änderungen werden "
        "vorher abgefragt."
    ): (
        "The update has been downloaded. Voxwerk will now close, install the update and "
        "start again. You will be asked about unsaved changes first."
    ),
    "&Neu aus 3D-Modell ...": "&New from 3D model ...",
    "3D-Modell öffnen": "Open 3D model",
    """<h2>Voxwerk</h2>
<ol>
<li>Unter <b>Datei → Öffnen</b> ein Projekt oder eine Konfiguration laden.
Mit <b>Neu aus 3D-Modell</b> einen Entwurf aus einer STEP- oder STL-Datei anlegen.</li>
<li>Im Reiter <b>Vorbereiten</b> Lager und Kräfte am Bauteil markieren.
Für den FDM-Druck die Bettfläche wählen, auf der das Teil beim Druck aufliegt.
Soll eine Definition für mehrere Flächen gelten, die weiteren anklicken, solange
ihr Fenster offen ist.</li>
<li>Gewichtsreduktion oder Zielmasse für den Entwurfsraum einstellen.
Die erwartete Bauteilmasse enthält zusätzlich das Material der geschützten Bereiche.</li>
<li>Geänderte Einstellungen mit <b>Übernehmen</b> anwenden.
Die <b>Prüfansicht</b> zeigt Gitter, Lager, Lasten und Warnungen vor dem Lauf.</li>
<li>Die <b>Schnellanalyse</b> schätzt auf einem groben Gitter, wie viel Material sich
unter der angegebenen Last einsparen lässt. Das Diagramm zeigt die Schätzspanne je
Sicherheitsfaktor. Der hier gewählte Faktor ersetzt den Faktor des Werkstoffprofils.</li>
<li><b>Optimierung starten</b> berechnet und speichert das Ergebnis und den Bericht.
Ist <b>Nachweis am fertigen Netz</b> aktiviert, prüft Voxwerk das fertige Bauteil
auf einem Tetraedernetz. <b>Vorschau</b> überspringt diesen Nachweis.</li>
</ol>
<p>Beim erneuten Speichern einer YAML-Konfiguration gehen Kommentare in der Datei verloren.</p>
""": """<h2>Voxwerk</h2>
<ol>
<li>Use <b>File → Open</b> to load a project or configuration.
Use <b>New from 3D model</b> to start a design from a STEP or STL file.</li>
<li>On the <b>Prepare</b> tab, select the fixtures and loads on the part.
For FDM printing, select the face that rests on the build plate.
To apply one definition to several faces, click the other faces while its window is open.</li>
<li>Set the weight reduction or target mass for the design space.
The expected part mass also includes the material in protected regions.</li>
<li>Click <b>Apply</b> after changing settings.
The <b>Check view</b> shows the grid, fixtures, loads and warnings before the run.</li>
<li><b>Quick analysis</b> uses a coarse grid to estimate how much material can be removed
under the specified load. The chart shows the estimated range for each safety factor.
The factor selected here replaces the one in the material profile.</li>
<li><b>Start optimisation</b> computes and saves the result and report.
With <b>Verification on the finished mesh</b> selected, Voxwerk checks the finished part
on a tetrahedral mesh. <b>Preview</b> skips this check.</li>
</ol>
<p>Saving a YAML configuration again removes comments from the file.</p>
""",
    "Aus: Brücken zählen nicht als gestützt (Länge 0).": (
        "Off: bridges do not count as supported (length 0)."
    ),
    (
        "Aus: keine Forderung. Messung und Hinweise zur Mindestdicke entfallen; "
        "der Filter rechnet mit der kleinsten Größe, die das Gitter trägt (3 Voxel)."
    ): (
        "Off: no requirement. Measurement and notes on minimum thickness are "
        "dropped; the filter uses the smallest size the grid supports (3 voxels)."
    ),
    "Bauteil": "Part",
    "Bauteil wird geladen ...": "Loading part ...",
    "Beschriftung": "Labels",
    "Brücken berücksichtigen": "Consider bridges",
    "Das Bauteil ließ sich nicht laden.": "The part could not be loaded.",
    "Die Aufgabe ist noch nicht vollständig und wäre nicht lesbar:": (
        "The task is not complete yet and could not be read:"
    ),
    "Die Aufgabe ist noch nicht vollständig:": "The task is not complete yet:",
    (
        "Die Materialwerte weichen vom Profil ab. Sie gehören **ins Profil** -- "
        "'Profil speichern' schreibt sie dorthin; sonst wird weiter mit den "
        "Werten aus der Datei gerechnet."
    ): (
        "The material values differ from the profile. They belong **in the "
        "profile** -- 'Save profile' writes them there; otherwise the values "
        "from the file continue to be used."
    ),
    "Die Namen der Lager, Kräfte und Bereiche am Körper.": (
        "The names of the fixtures, forces and regions on the part."
    ),
    "Ein geschützter Bereich braucht einen Offset größer als null.": (
        "A protected region needs an offset greater than zero."
    ),
    (
        "Es fehlt die Bauteillage. Wähle im Reiter VORBEREITEN 'Bettfläche' und "
        "klicke die Fläche an, auf der das Bauteil gedruckt wird."
    ): (
        "The part orientation is missing. In the PREPARE tab choose 'Bed face' "
        "and click the face the part is printed on."
    ),
    "Es ist kein Bauteil geladen.": "No part is loaded.",
    (
        "Es ist keine Bauteillage gewählt. Lege eine fest: Reiter VORBEREITEN, "
        "'Bettfläche', dann die Fläche anklicken, auf der das Bauteil gedruckt "
        "wird, und im Feld 'Bauteillage' wählen. Welche Lage die günstigste ist, "
        "rechnet 'Beste Lage' aus -- das ist ein Vorschlag, entschieden wird hier."
    ): (
        "No part orientation is selected. Set one: PREPARE tab, 'Bed face', then "
        "click the face the part is printed on, and select it in the 'Part "
        "orientation' field. 'Best orientation' calculates which orientation is "
        "most favourable -- that is a suggestion, the decision is made here."
    ),
    "Fertig -- das Bauteil ist beanstandet.": "Done -- the part has findings.",
    "Fertig -- eine verlangte Prüfung fehlt, siehe Bericht.": (
        "Done -- a required check is missing, see report."
    ),
    "Fertig, alle Prüfungen bestanden.": "Done, all checks passed.",
    "Fertig.": "Done.",
    "Gemessen wird am Bauteil (Entwurfsraum oder Original), nicht am Ergebnis.": (
        "Measurement is taken on the part (design space or original), not on the result."
    ),
    "Im Ordner '{ordner}' liegt schon ein Lauf. Soll er überschrieben werden?": (
        "There is already a run in the folder '{ordner}'. Overwrite it?"
    ),
    "Lage": "Orientation",
    "Längeneinheit": "Length unit",
    "Mindestdicke berücksichtigen": "Consider minimum thickness",
    "Neu aus 3D-Modell": "New from 3D model",
    "Neustart trotz zu wenig Speicher (Windows lagert auf die Festplatte aus).": (
        "Restart despite too little memory (Windows swaps to disk)."
    ),
    (
        "Rechnet das voll gefüllte Teil am Netz, für die Ansicht „Spannung "
        "Original“. Kostet mehr Zeit als der Nachweis selbst (am Wandwinkel 13 "
        "Minuten, der Nachweis 5) und ändert keine Zahl des Nachweises. "
        "Abgewählt (Voreinstellung) fehlt die Ansicht „Spannung Original“, bis "
        "man sie mit dem Knopf darunter rechnen lässt."
    ): (
        "Calculates the completely filled part on the mesh for the view “Stress "
        "original”. Takes more time than the verification itself (13 minutes on "
        "the wall bracket, the verification 5) and changes no number of the "
        "verification. Unchecked (default), the view “Original stress” is "
        "missing until you calculate it with the button below."
    ),
    (
        "STL enthält keine Einheit -- die Datei besteht nur aus Zahlen.\n"
        "In welcher Einheit ist das Modell gezeichnet?"
    ): (
        "STL carries no unit -- the file consists only of numbers.\n"
        "In which unit is the model drawn?"
    ),
    "Schnellanalyse": "Quick analysis",
    (
        "Schätzt in Minuten, bis zu welcher Gewichtsreduktion das Teil unter der "
        "angegebenen Last noch hält (Diagramm: größte Reduktion je Sicherheitsfaktor)."
    ): (
        "Estimates in minutes up to which weight reduction the part still holds "
        "under the given load (chart: largest reduction per safety factor)."
    ),
    "Taubin-Schritte, die das Netz am Ende glätten (0 = keine). Voreinstellung 10.": (
        "Taubin steps that smooth the mesh at the end (0 = none). Default 10."
    ),
    "Unerwarteter Fehler": "Unexpected error",
    (
        "Unter dem Klick liegt weder eine Bohrung, eine Senkung noch eine ebene "
        "Fläche, aus der sich ein Bereich ableiten ließe. Gewölbte Flächen "
        "lassen sich nur bei einem STEP-Bauteil wählen."
    ): (
        "Under the click is neither a hole, a countersink nor a flat face from "
        "which a region could be derived. Curved faces can only be selected on a STEP part."
    ),
    (
        "Unter dem Klick liegt weder eine Zylinder- oder Kegelfläche noch eine "
        "ebene Fläche, aus der sich ein Bereich ableiten ließe. Klicke auf die "
        "Wandung einer Bohrung, auf eine Senkung oder auf eine ebene Fläche."
    ): (
        "Under the click is neither a cylindrical or conical face nor a flat "
        "face from which a region could be derived. Click the wall of a hole, a "
        "countersink or a flat face."
    ),
    "Wände je Seite": "Walls per side",
    "Wände je Seite; eine einzelne Wand trägt kaum (mindestens 2).": (
        "Walls per side; a single wall hardly carries (at least 2)."
    ),
    "Rechenzeit: noch nicht gemessen -- 'Kalibrieren' misst sie.": (
        "Computing time: not measured yet -- 'Calibrate' measures it."
    ),
    (
        "Baut die Aufgabe aus den Einstellungen neu auf und voxelisiert das "
        "Bauteil. Das ist der teure Schritt vor dem Lauf."
    ): (
        "Rebuilds the task from the settings and voxelises the part. This is the "
        "expensive step before the run."
    ),
    "Beste Lage": "Best orientation",
    "DATEI": "FILE",
    (
        "Die Fläche, auf der das Bauteil gedruckt wird. Sie legt die "
        "Druckrichtung fest und damit die Richtung der Anisotropie."
    ): (
        "The face the part is printed on. It sets the print direction and thus "
        "the direction of the anisotropy."
    ),
    "ERGEBNIS": "RESULT",
    "VORBEREITEN": "PREPARE",
    "Erklärt die Felder und sagt, in welcher Reihenfolge man vorgeht.": (
        "Explains the fields and says in which order to proceed."
    ),
    "Export": "Export",
    "Geschützt": "Protected",
    (
        "Hält das Bauteil fest. Nach dem Drücken die Fläche oder Bohrung "
        "anklicken (mit Strg mehrere zugleich); ohne Lager ist das "
        "Gleichungssystem nicht lösbar."
    ): (
        "Holds the part. After pressing, click the face or hole (with Ctrl "
        "several at once); without a fixture the system of equations cannot be solved."
    ),
    (
        "Legt aus einem STEP oder STL eine neue Aufgabe an. Das Bauteil "
        "erscheint sofort; Lager und Kräfte werden danach angeklickt."
    ): (
        "Creates a new task from a STEP or STL. The part appears immediately; "
        "fixtures and forces are clicked afterwards."
    ),
    (
        "Legt das fertige STL dorthin, wo du es brauchst. Es liegt im "
        "Druckkoordinatensystem, also druckfertig für den Slicer."
    ): (
        "Puts the finished STL where you need it. It lies in the print "
        "coordinate system, i.e. ready for the slicer."
    ),
    (
        "Legt eine Kraft auf eine Fläche oder in eine Bohrung, mit Strg auf "
        "mehrere zugleich (die Gesamtkraft verteilt sich). Betrag und Richtung "
        "fragt der Dialog nach dem Klick."
    ): (
        "Puts a force on a face or into a hole, with Ctrl on several at once (the "
        "total force is distributed). Magnitude and direction are asked by the "
        "dialog after the click."
    ),
    "Liste": "List",
    "MARKIEREN": "MARK",
    "DIREKTE EINWIRKUNGEN": "DIRECT LOADS",
    "ALLGEMEINE EINWIRKUNGEN": "GENERAL LOADS",
    "Direkte Einwirkungen": "Direct loads",
    "Allgemeine Einwirkungen": "General loads",
    (
        "Hält das Bauteil federnd fest, mit einer Steifigkeit je Richtung. Danach die "
        "Fläche oder Bohrung anklicken, mit Strg mehrere zugleich."
    ): (
        "Holds the part elastically, with a stiffness per direction. Then click the face or "
        "hole, with Ctrl several at once."
    ),
    (
        "Legt einen Flächendruck auf eine Fläche, mit Strg auf mehrere. Er wirkt "
        "senkrecht zur Fläche, und positiv drückt ins Bauteil."
    ): (
        "Puts a surface pressure on a face, with Ctrl on several. It acts perpendicular to the "
        "face, and positive pushes into the part."
    ),
    (
        "Legt ein Drehmoment Mx, My, Mz auf eine Fläche oder in eine Bohrung, mit Strg "
        "auf mehrere zugleich."
    ): "Puts a moment Mx, My, Mz on a face or into a hole, with Ctrl on several at once.",
    (
        "Verdreht eine Bohrung oder Welle um ihre eigene Achse. Danach genau eine "
        "Zylinderfläche anklicken."
    ): "Twists a hole or shaft about its own axis. Then click exactly one cylindrical face.",
    (
        "Das Eigengewicht des Bauteils als Last. Es wirkt auf das ganze Bauteil, "
        "angeklickt wird nichts."
    ): "The part's own weight as a load. It acts on the whole part; nothing is clicked.",
    (
        "Das Bauteil dreht sich um eine Achse. Die Fliehkraft wirkt auf das ganze "
        "Bauteil; angeklickt wird nur die Drehachse."
    ): (
        "The part rotates about an axis. The centrifugal force acts on the whole part; you only "
        "click the axis."
    ),
    "Eine Bohrung oder Welle anklicken, die sich um ihre eigene Achse verdrehen soll.": (
        "Click a hole or shaft that is to be twisted about its own axis."
    ),
    (
        "Eine Torsion braucht genau eine Bohrung oder Welle: Sie verdreht um deren Achse. "
        "Für ebene Flächen oder mehrere Stellen nimm ein Moment."
    ): (
        "A torsion needs exactly one hole or shaft: it twists about its axis. For flat faces or "
        "several places use a moment."
    ),
    (
        "Eine allgemeine Einwirkung wirkt zusammen mit einer direkten. Lege zuerst "
        "eine Kraft, einen Druck, ein Moment, eine Torsion oder eine Punktmasse fest."
    ): (
        "A general load acts together with a direct one. First define a force, a pressure, a "
        "moment, a torsion or a point mass."
    ),
    "ist festgelegt": "is set",
    "Federlager bearbeiten": "Edit spring fixture",
    "Druck bearbeiten": "Edit pressure",
    "Moment bearbeiten": "Edit moment",
    "Torsion bearbeiten": "Edit torsion",
    "ergibt zusammen": "total force",
    "eigene Werte": "custom values",
    "Bohrung oder Welle": "Hole or shaft",
    "Drehachse": "Axis of rotation",
    "Achse in Zahlen (CAD)": "Axis as numbers (CAD)",
    "Etwas Rundes im Bild anklicken, das um die Drehachse liegt: Bohrung, runde Außenfläche, Kegel "
    "oder runde Kante.": (
        "Click something round in the view that lies around the axis: a hole, round outer face, "
        "cone or round edge."
    ),
    "Das Feld anklicken, um die Drehachse neu auszuwählen.": (
        "Click the field to select the axis again."
    ),
    "Übernimmt die Achse einer Bohrung oder Welle, die schon markiert ist.": (
        "Takes the axis of a hole or shaft that is already marked."
    ),
    "Ein Lager muss mindestens eine Richtung sperren.": (
        "A fixture must lock at least one direction."
    ),
    (
        "Moment um diese Achse im CAD-Koordinatensystem, für alle gewählten "
        "Stellen zusammen. Der Drehpfeil im Bild zeigt den Drehsinn."
    ): (
        "Moment about this axis in the CAD coordinate system, for all selected places together. "
        "The curved arrow in the view shows the sense of rotation."
    ),
    (
        "Moment um die Achse der Bohrung oder Welle. Der Drehpfeil im Bild zeigt den "
        "Drehsinn; ein Minus kehrt ihn um."
    ): (
        "Moment about the axis of the hole or shaft. The curved arrow in the view shows the sense "
        "of rotation; a minus reverses it."
    ),
    (
        "Steifigkeit in dieser Richtung (CAD), für alle Stellen zusammen: so viel "
        "Kraft je mm Weg. Null heißt: in der Richtung frei beweglich."
    ): (
        "Stiffness in this direction (CAD), for all places together: that much force per mm of "
        "travel. Zero means free to move in that direction."
    ),
    (
        "Lasten mit derselben Nummer wirken gleichzeitig. Eine andere Nummer ist ein "
        "eigener Fall, zum Beispiel eine Kraft von der Seite; das Bauteil muss "
        "jeden Fall für sich aushalten."
    ): (
        "Loads with the same number act at the same time. Another number is a case of its own, "
        "for example a force from the side; the part must withstand each case by itself."
    ),
    "Die Beschleunigung muss größer als null sein.": "The acceleration must be greater than zero.",
    "Die Richtung der Beschleunigung darf nicht null sein.": (
        "The direction of the acceleration must not be zero."
    ),
    (
        "Die umgekehrte Beschleunigung wird ein eigener Fall; das Bauteil muss beide "
        "aushalten. Die Schwerkraft wird dabei nicht umgekehrt."
    ): (
        "The reversed acceleration becomes a case of its own; the part must withstand both."
        " Gravity is not reversed in it."
    ),
    "Größe": "Size",
    (
        "Sie wirkt auf das Bauteil und auf alle Punktmassen. Die Richtung sagt, wohin die "
        "Massen gedrückt werden: Steigt eine Drohne nach oben, drücken sie nach unten."
    ): (
        "It acts on the part and on all point masses. The direction says where the masses "
        "are pushed: when a drone climbs, they push downwards."
    ),
    "Wie groß die Beschleunigung in Gegenrichtung ist.": (
        "How large the acceleration in the opposite direction is."
    ),
    (
        "Wie stark beschleunigt wird. 1 g ist so viel wie die normale Schwerkraft. Die "
        "Schwerkraft selbst ist hier nicht enthalten; sie hat einen eigenen Knopf."
    ): (
        "How strong the acceleration is. 1 g equals normal gravity. Gravity itself is not "
        "included here; it has its own button."
    ),
    "Wohin die Massen gedrückt werden (CAD-Koordinaten).": (
        "Where the masses are pushed (CAD coordinates)."
    ),
    (
        "Das Bauteil und alle Punktmassen werden beschleunigt, zum Beispiel mit 10 g beim "
        "Abfangen. Angeklickt wird nichts."
    ): (
        "The part and all point masses are accelerated, for example with 10 g when pulling "
        "out of a dive. Nothing is clicked."
    ),
    (
        "Ein Teil mit Gewicht, das am Bauteil hängt, zum Beispiel ein Motor oder Akku. "
        "Danach die Fläche oder die Bohrungen anklicken, an denen es befestigt ist."
    ): (
        "Something with weight that is attached to the part, for example a motor or "
        "battery. Then click the face or the holes it is fastened to."
    ),
    "Punktmasse": "Point mass",
    "Punktmasse bearbeiten": "Edit point mass",
    "Beschleunigung bearbeiten": "Edit acceleration",
    "Abstand zur Fläche": "Distance from the face",
    "Die Masse muss größer als null sein.": "The mass must be greater than zero.",
    (
        "Gewicht des Teils, das hier befestigt ist, zum Beispiel Motor, Akku oder Kamera. "
        "Daraus wird eine Last, sobald es eine Beschleunigung oder die Schwerkraft gibt."
    ): (
        "Weight of what is fastened here, for example a motor, battery or camera. It "
        "becomes a load as soon as there is an acceleration or gravity."
    ),
    "Schwerpunkt": "Centre of mass",
    "Schwerpunkt x": "Centre of mass x",
    "Schwerpunkt y": "Centre of mass y",
    "Schwerpunkt z": "Centre of mass z",
    "alle": "all",
    (
        "Schwerpunkt der Masse im CAD-Koordinatensystem; im Bild die Kugel. Je weiter er "
        "von der Fläche weg liegt, desto stärker kippt die Masse am Bauteil."
    ): (
        "Centre of mass in the CAD coordinate system; the ball in the view. The further it "
        "is from the face, the more the mass tilts the part."
    ),
    (
        "Wie weit der Schwerpunkt vor der Fläche liegt. Bei einem Motor von 40 mm Höhe sind"
        " das etwa 20 mm."
    ): (
        "How far the centre of mass is in front of the face. For a motor 40 mm high that is"
        " about 20 mm."
    ),
    "alle Lastfälle": "all load cases",
    "wirkt in beide Richtungen": "acts in both directions",
    "Gegenrichtung": "Opposite direction",
    "Die Größe in Gegenrichtung muss größer als null sein.": (
        "The size in the opposite direction must be greater than zero."
    ),
    (
        "Für Lasten, die mal drücken und mal ziehen. Voxwerk rechnet die umgekehrte Last "
        "als eigenen Lastfall; das Bauteil muss beide aushalten. Alle anderen Lasten "
        "und das Eigengewicht bleiben darin, wie sie sind."
    ): (
        "For loads that push at times and pull at others. Voxwerk calculates the reversed load as "
        "a load case of its own; the part must withstand both. All other loads and "
        "the part's own weight stay as they are in it."
    ),
    (
        "Wie groß die Last in Gegenrichtung ist. 100 % heißt gleich groß; drückt sie "
        "zum Beispiel mit 100 N und zieht nur mit 40 N, trage 40 N ein."
    ): (
        "How large the load is in the opposite direction. 100 % means equally large; if it pushes "
        "with 100 N, for example, but pulls with only 40 N, enter 40 N."
    ),
    (
        "Der Druck auf eine ganze Bohrung hebt sich rundherum auf. Nimm für einen Bolzen "
        "oder eine Schraube eine Kraft."
    ): ("The pressure on a whole hole cancels out all around. For a bolt or a screw use a force."),
    "ist aus": "is off",
    (
        "Material, das die Optimierung nicht anfassen darf -- etwa eine "
        "Schraubenauflage, mit Strg auf mehreren Flächen zugleich. Braucht einen "
        "Offset größer als null."
    ): (
        "Material the optimisation must not touch -- for example a screw seat, "
        "with Ctrl on several faces at once. Needs an offset greater than zero."
    ),
    "Messen": "Measure",
    (
        "Misst, was du im Bild anklickst: Fläche, Kante, Ecke oder Bohrung. Zwei Stellen "
        "ergeben ihren Abstand."
    ): (
        "Measures what you click in the view: face, edge, corner or hole. Two places give "
        "the distance between them."
    ),
    "Fläche, Kante oder Ecke anklicken.": "Click a face, edge or corner.",
    "Für einen Abstand eine zweite Stelle anklicken.": "Click a second place for a distance.",
    "Jeder weitere Klick wählt B neu. Ein Klick neben das Bauteil hebt A und B auf.": (
        "Every further click selects B again. A click beside the part clears A and B."
    ),
    "Abstand zur Achse": "Distance to the axis",
    "Abstand zur Mitte": "Distance to the centre",
    "Flächeninhalt": "Area",
    "Durchmesser": "Diameter",
    "Abstand der Flächen": "Distance between the faces",
    "Abstand der Mitten": "Distance between the centres",
    "Kleinster Abstand": "Smallest distance",
    "Winkel der Achsen": "Angle between the axes",
    "Abstand der Achsen": "Distance between the axes",
    "Neu": "New",
    "PROGRAMM": "PROGRAM",
    "RECHNEN": "CALCULATE",
    (
        "Rechnet ab zwei markierten Bauteillagen, in welcher die Schichten unter "
        "deiner Last am wenigsten beansprucht werden, und fragt danach, welche "
        "gelten soll. Bei nur einer Lage gibt es nichts zu vergleichen."
    ): (
        "From two marked part orientations on, calculates in which one the layers "
        "are least loaded under your load, and then asks which one should apply. "
        "With only one orientation there is nothing to compare."
    ),
    (
        "Rechnet die Optimierung und schreibt das Netz, lässt aber den "
        "unabhängigen Nachweis am Tetraedernetz weg. Der kostet mehr als die "
        "Hälfte der Zeit; zum Ansehen einer Topologie braucht man ihn nicht. Das "
        "Ergebnis gilt dann als nicht nachgewiesen."
    ): (
        "Calculates the optimisation and writes the mesh, but leaves out the "
        "independent verification on the tetrahedral mesh. It takes more than "
        "half of the time; you do not need it to look at a topology. The result "
        "then counts as not verified."
    ),
    (
        "Schreibt die Aufgabe als YAML. Geht erst, wenn Lager und Kraft stehen "
        "-- eine unvollständige Datei ließe sich nicht wieder öffnen."
    ): (
        "Writes the task as YAML. Only possible once fixture and force are set "
        "-- an incomplete file could not be opened again."
    ),
    "Spenden": "Donate",
    (
        "Sprache und Dezimalzeichen -- sie gelten für jedes Projekt und stehen "
        "deshalb nicht in der Konfigurationsdatei."
    ): (
        "Language and decimal separator -- they apply to every project and are "
        "therefore not in the configuration file."
    ),
    "Startet die Optimierung und schreibt Netz, Bericht und Status in den Ergebnisordner.": (
        "Starts the optimisation and writes mesh, report and status to the result folder."
    ),
    "Vorschau": "Preview",
    (
        "Zeigt alle Lager und Kräfte zum Ändern und Löschen -- Richtung, Betrag "
        "und Offset lassen sich dort nachträglich verstellen."
    ): (
        "Shows all fixtures and forces for editing and deleting -- direction, "
        "magnitude and offset can be adjusted there afterwards."
    ),
    (
        "Zeigt, womit gerechnet wird: Gitter, Zonen, Lager, Lasten und die "
        "Annahmen des Modells -- vor dem Lauf, nicht danach."
    ): (
        "Shows what the calculation uses: grid, zones, fixtures, loads and the "
        "assumptions of the model -- before the run, not after."
    ),
    (
        "Öffnet den Discord-Server von Voxwerk im Browser: Fragen stellen, "
        "Ergebnisse zeigen, Fehler melden."
    ): (
        "Opens the Voxwerk Discord server in the browser: ask questions, show results, report bugs."
    ),
    (
        "Öffnet die Spendenseite im Browser. Voxwerk ist kostenlos und Open "
        "Source; eine Spende hilft der Weiterentwicklung."
    ): (
        "Opens the donation page in the browser. Voxwerk is free and open "
        "source; a donation helps further development."
    ),
    (
        "Öffnet ein Projekt mit seinen Werten. Ein STEP oder STL wird ein neuer, "
        "leerer Entwurf wie bei „Neu“."
    ): ("Opens a project with its values. A STEP or STL becomes a new, empty draft as with “New”."),
    "Senkung": "Countersink",
    "Stich": "Sag",
    "Wand senkrecht zur Senkung": "Wall perpendicular to the countersink",
    "gewölbte Fläche": "curved face",
    "Der Dialog gilt nur für isotrope Profile.": "The dialog applies only to isotropic profiles.",
    "Elastizitätsmodul E": "Young's modulus E",
    "dem Datenblatt": "the data sheet",
    "dem Material im Dialog": "the material in the dialog",
    "Für die optimierte Spannung fehlt das Netz des Ergebnisses.": (
        "The mesh of the result is missing for the optimised stress."
    ),
    "wie die Sprache": "as the language",
    # Aufbau der Aufgabe (geometry_in, 27.11.2026)
    " Ein Moment dieser Kraft stimmt dadurch nur näherungsweise.": (
        " A moment of this force is therefore only approximate."
    ),
    (
        "Die Aufgabe hat kein Lager. Ohne Lager ist das Gleichungssystem nicht "
        "lösbar -- das Bauteil könnte sich frei bewegen. Markiere die Fläche, an "
        "der es gehalten wird."
    ): (
        "The task has no fixture. Without a fixture the system of equations "
        "cannot be solved -- the part could move freely. Mark the face where it is held."
    ),
    "Die Eckpunkte eines Flächenstücks enthalten einen nicht endlichen Wert.": (
        "The corner points of a surface patch contain a non-finite value."
    ),
    "Die Dreiecke des Flächenstücks haben zusammen keine Fläche.": (
        "The triangles of the surface patch have no area together."
    ),
    (
        " Es liegen zwar Knoten nah genug, aber keiner hängt an einem "
        "materiellen Element -- die Fläche liegt im Leeren."
    ): (
        " There are nodes close enough, but none of them is attached to a "
        "material element -- the face lies in empty space."
    ),
    "Die Dreiecke eines Flächenstücks sind Eckpunktnummern und müssen ganze Zahlen sein.": (
        "The triangles of a surface patch are corner point numbers and must be integers."
    ),
    "Die drei Achsen des Quaders müssen paarweise senkrecht und auf eins normiert sein.": (
        "The three axes of the box must be pairwise perpendicular and normalised to one."
    ),
    "kein Element": "no element",
    "Die Bettfläche": "The bed face",
    "Die Drehmatrix ist nicht orthogonal.": "The rotation matrix is not orthogonal.",
    (
        "Die Drehmatrix hat nicht die Determinante 1; sie wäre eine Spiegelung "
        "und würde das Bauteil verkehrt herum legen."
    ): (
        "The rotation matrix does not have determinant 1; it would be a "
        "mirroring and would place the part the wrong way round."
    ),
    "aus der Datei gelesen": "read from the file",
    "der ersten Fläche": "the first face",
    "der zweiten Fläche": "the second face",
    "Die beiden Flächen liegen in derselben Ebene; dazwischen gibt es keine Mitte.": (
        "The two faces lie in the same plane; there is no middle between them."
    ),
    (
        "Die beiden Punkte liegen aufeinander; zwischen ihnen gibt es keine "
        "Linie und damit keine Richtung."
    ): (
        "The two points lie on top of each other; there is no line between them "
        "and thus no direction."
    ),
    "Das Netz hat keine endlichen Abmessungen.": "The mesh has no finite dimensions.",
    (
        "Das Netz ist nicht wasserdicht. Dann ist nicht festgelegt, was innen "
        "und was außen ist, und die Voxelisierung wäre Raten. Netz im CAD oder "
        "mit pymeshfix schließen."
    ): (
        "The mesh is not watertight. Then it is not defined what is inside and "
        "what is outside, and the voxelisation would be guesswork. Close the "
        "mesh in CAD or with pymeshfix."
    ),
    "Das Netz ist nicht wasserdicht. Für die Voxelisierung ist eine geschlossene"
    " Oberfläche erforderlich.": (
        "The mesh is not watertight. Voxelisation requires a closed surface."
    ),
    (
        "Kein einziges Voxel liegt im Bauteil. Prüfe die Voxelgröße -- sie ist "
        "vermutlich größer als das Bauteil."
    ): (
        "Not a single voxel lies inside the part. Check the voxel size -- it is "
        "probably larger than the part."
    ),
    (
        "Die Punkt-in-Körper-Abfrage von trimesh braucht das Paket 'rtree'. "
        "Umgebung neu einrichten: powershell -ExecutionPolicy Bypass -File "
        "scripts/umgebung_einrichten.ps1"
    ): (
        "The point-in-body query of trimesh needs the package 'rtree'. Set up "
        "the environment again: powershell -ExecutionPolicy Bypass -File "
        "scripts/umgebung_einrichten.ps1"
    ),
    # Konfiguration (config, 27.11.2026)
    "Der Name darf nicht leer sein.": "The name must not be empty.",
    "Der Ordner ist leer.": "The folder is empty.",
    (
        "Die Felder 'bruecke_aktiv', 'support_aktiv' und 'mindestdicke_aktiv' "
        "fehlen im Abschnitt 'druck'. Alle gelten als an (Brücke, Support und "
        "Mindestdicke werden beachtet, wie bisher); beim Speichern stehen sie in der Datei."
    ): (
        "The fields 'bruecke_aktiv', 'support_aktiv' and 'mindestdicke_aktiv' "
        "are missing in the section 'druck'. All count as on (bridge, support "
        "and minimum thickness are considered, as before); when saving they are "
        "written to the file."
    ),
    (
        "Die Felder 'bruecke_aktiv' und 'support_aktiv' fehlen im Abschnitt "
        "'druck'. Beide gelten als an (Brücke und Support werden beachtet, wie "
        "bisher); beim Speichern stehen sie in der Datei."
    ): (
        "The fields 'bruecke_aktiv' and 'support_aktiv' are missing in the "
        "section 'druck'. Both count as on (bridge and support are considered, "
        "as before); when saving they are written to the file."
    ),
    (
        "Das Feld 'mindestdicke_aktiv' fehlt im Abschnitt 'druck'. Es gilt als "
        "an (die Mindestdicke wird beachtet, wie bisher); beim Speichern steht "
        "es in der Datei."
    ): (
        "The field 'mindestdicke_aktiv' is missing in the section 'druck'. It "
        "counts as on (the minimum thickness is considered, as before); when "
        "saving it is written to the file."
    ),
    (
        "Support ist aus. Der Überhangfilter entfällt: Das Ergebnis darf "
        "beliebige Überhänge haben und braucht Stützen."
    ): (
        "Support is off. The overhang filter is dropped: the result may have any "
        "overhangs and needs supports."
    ),
    (
        "Der Überhangwinkel ist 0 Grad (von der Waagerechten). Der Überhangfilter ist "
        "damit aus; das Ergebnis kann Stützmaterial brauchen."
    ): (
        "The overhang angle is 0 degrees (from the horizontal). The overhang filter is "
        "therefore off; the result may need support material."
    ),
    "eine Bolzenpressung": "a bolt bearing pressure",
    "eine Torsion": "a torsion",
    "dem Materialprofil": "the material profile",
    "dem zu schreibenden Profil": "the profile to be written",
    "dem Druckerprofil": "the printer profile",
    "von voxwerk angelegt; wird ersetzt\n": "created by voxwerk; will be replaced\n",
    "dem Material im Projekt": "the material in the project",
    "Eine isotrope Konfiguration braucht 'version: 2' (das Feld 'modus' gibt es erst dort).": (
        "An isotropic configuration needs 'version: 2' (the field 'modus' only exists there)."
    ),
    # core (27.11.2026)
    (
        "Kein Element ist aktiv. Dann gibt es nichts zu optimieren -- prüfe die "
        "geschützten Bereiche und den Entwurfsraum."
    ): (
        "No element is active. Then there is nothing to optimise -- check the "
        "protected regions and the design space."
    ),
    (
        "Es ist kein Freiheitsgrad gesperrt. Ohne Lager ist das Gleichungssystem "
        "nicht lösbar -- mindestens ein Lager ist nötig."
    ): (
        "No degree of freedom is fixed. Without a fixture the system of "
        "equations cannot be solved -- at least one fixture is needed."
    ),
    (
        "Zwei Symmetrieebenen stehen senkrecht auf derselben Achse. Je Achse ist "
        "eine möglich; zwei Ebenen in verschiedenen Achsen ergeben die vierfache Symmetrie."
    ): (
        "Two symmetry planes are perpendicular to the same axis. One is possible "
        "per axis; two planes in different axes give fourfold symmetry."
    ),
    "Es ist kein Lastfall angegeben. Mindestens einer ist nötig.": (
        "No load case is given. At least one is needed."
    ),
    " (ein Strich trägt kaum).": " (a single line hardly carries).",
    "Ein Freiheitsgrad hat die Feder doppelt. Fasse die Steifigkeiten vorher zusammen.": (
        "A degree of freedom has the spring twice. Combine the stiffnesses beforehand."
    ),
    (
        "Eine Feder sitzt an einem gesperrten Freiheitsgrad. Dort hielte das "
        "Lager ohnehin fest und die Feder wäre wirkungslos; ein Freiheitsgrad "
        "ist entweder gesperrt oder gefedert."
    ): (
        "A spring sits on a fixed degree of freedom. The fixture would hold "
        "there anyway and the spring would have no effect; a degree of freedom "
        "is either fixed or sprung."
    ),
    # Feinkern (fem/feinkern.py, 19.12.2026)
    "C mit AVX2": "C with AVX2",
    "C-Feinkern gegen Numba auf diesem Rechner messen (einige Sekunden)": (
        "measure the C fine kernel against Numba on this computer (a few seconds)"
    ),
    "Produkte je Kern und Zahlentyp, Median (Voreinstellung 20)": (
        "products per kernel and number type, median (default 20)"
    ),
    "Sprache der Ausgabe (de oder en)": "output language (de or en)",
    "Messe den Feinkern, das dauert einige Sekunden ...": (
        "Measuring the fine kernel, this takes a few seconds ..."
    ),
    'Der Feinkern-Test braucht Numba. Installation: pip install "voxwerk[schnell]".': (
        'The fine kernel test needs Numba. Installation: pip install "voxwerk[schnell]".'
    ),
    "Bibliothek fehlt": "library missing",
    "Prozessor ohne AVX2/FMA": "processor without AVX2/FMA",
    "kein x86-64-Prozessor": "not an x86-64 processor",
    "Bibliothek vom System gesperrt": "library blocked by the system",
    "Bibliothek passt nicht zum Programm": "library does not match the program",
    "Numba fehlt": "Numba missing",
    "Das Ergebnisfeld y ist schreibgeschützt.": "The result array y is read-only.",
    "Die Knotenliste muss zusammenhängend in int64 sein.": (
        "The node list must be contiguous int64."
    ),
    "Die Liste der lebenden Knoten enthält Knoten außerhalb des Gitters.": (
        "The list of live nodes contains nodes outside the grid."
    ),
    "Numba (Bibliothek fehlt)": "Numba (library missing)",
    "Numba (Prozessor ohne AVX2/FMA)": "Numba (processor without AVX2/FMA)",
    "Numba (kein x86-64-Prozessor)": "Numba (not an x86-64 processor)",
    "Numba (Bibliothek vom System gesperrt)": "Numba (library blocked by the system)",
    "Numba (Bibliothek passt nicht zum Programm)": "Numba (library does not match the program)",
    "Numba (Numba fehlt)": "Numba (Numba missing)",
    "Numba (eingestellt mit VOXWERK_FEINKERN=numba)": "Numba (set with VOXWERK_FEINKERN=numba)",
    # manufacturing (27.11.2026)
    (
        "Der Rechenkern 'numba' ist verlangt, aber Numba ist nicht installiert. "
        'Installation: pip install "voxwerk[schnell]" -- oder den Rechenkern '
        '"numpy" bzw. "automatisch" wählen.'
    ): (
        "The computing kernel 'numba' is required, but Numba is not installed. "
        'Installation: pip install "voxwerk[schnell]" -- or choose the computing '
        'kernel "numpy" or "automatisch".'
    ),
    "Das Netz hat keine Dreiecke -- da ist nichts zu messen.": (
        "The mesh has no triangles -- there is nothing to measure."
    ),
    (
        "Kein Schnitt durch das Netz hat Material getroffen. Liegt die "
        "Druckrichtung wirklich auf z, und ist das Netz geschlossen?"
    ): (
        "No cut through the mesh hit material. Is the print direction really "
        "along z, and is the mesh closed?"
    ),
    "Kein Merkmal liegt über der Krümelgrenze -- das Netz besteht nur aus losen Bruchstücken.": (
        "No feature lies above the crumb limit -- the mesh consists only of loose fragments."
    ),
    (
        "Die Kurzrechnung bewertet den vollen Bauraum, nicht das optimierte "
        "Bauteil. Das Konzept hält fest, dass sich die Rangfolge nach der "
        "Optimierung ändern kann."
    ): (
        "The short calculation evaluates the full design space, not the "
        "optimised part. The concept states that the ranking can change after "
        "the optimisation."
    ),
    "Diese Lage ist mit den Eingaben nicht möglich": (
        "This orientation is not possible with the inputs"
    ),
    (
        "\n  Der Abstand sagt **nicht**, wie viel besser das Ergebnis wird: An drei"
        " Teilen gemessen entsprachen Verhältnisse von 2,4 bis 9,5 in der "
        "Kurzrechnung nach der Optimierung nur 1,004 bis 1,8. Stützbedarf und "
        "Bettfläche stehen daneben, damit du sie abwägen kannst."
    ): (
        "\n  The distance does **not** say how much better the result becomes: meas"
        "ured on three parts, ratios of 2.4 to 9.5 in the short calculation "
        "corresponded to only 1.004 to 1.8 after the optimisation. Support need "
        "and bed face are shown next to it so you can weigh them up."
    ),
    (
        "Es ist kein Element zu bewerten -- in dieser Ausrichtung liegt alles in "
        "einer Lasteinleitungszone. Dann sagt die Kurzrechnung nichts; das "
        "Bauteil ist zu klein gegenüber den Auswahlen."
    ): (
        "There is no element to evaluate -- in this orientation everything lies "
        "in a load introduction zone. Then the short calculation says nothing; "
        "the part is too small compared with the selections."
    ),
    (
        "\n  Support aus: Es gibt Stützmaterial, der Stützbedarf ist nur Auskunft u"
        "nd entscheidet nicht."
    ): (
        "\n  Support off: there is support material, the support need is informatio"
        "n only and does not decide."
    ),
    (
        "In dieser Ausrichtung liegt jedes Element in einer Lasteinleitungszone "
        "oder in einer leeren Zone. Die Kurzrechnung kann sie nicht bewerten -- "
        "das Bauteil ist zu klein gegenüber den Auswahlen."
    ): (
        "In this orientation every element lies in a load introduction zone or "
        "in an empty zone. The short calculation cannot evaluate it -- the part "
        "is too small compared with the selections."
    ),
    "Das Netz hat keine Oberfläche. Ohne sie lässt sich kein Stützbedarf bestimmen.": (
        "The mesh has no surface. Without it no support need can be determined."
    ),
    "Keine der genannten Lagen lässt sich aufbauen": "None of the given orientations can be built",
    "eps und shift dürfen nicht negativ sein.": "eps and shift must not be negative.",
    # optimize (27.11.2026)
    "Der Grauanteil eines leeren Dichtefelds ist nicht definiert.": (
        "The measure of non-discreteness of an empty density field is not defined."
    ),
    "Es wurde kein Lastfall übergeben.": "No load case was passed.",
    "Die Elementfreiheitsgrade müssen je Knoten x, y, z geordnet sein.": (
        "The element degrees of freedom must be ordered x, y, z per node."
    ),
    "Die Übertragung ohne Matrix braucht Numba.": "The matrix-free transfer needs Numba.",
    "Der Numba-Löser für MMA braucht Numba (Extra 'schnell').": (
        "The Numba solver for MMA needs Numba (extra 'schnell')."
    ),
    "Der erste Lauf hält die Festigkeit ein.": "The first run meets the strength requirement.",
    "Eine geringere Gewichtsreduktion hält die Festigkeit ein.": (
        "A smaller weight reduction meets the strength requirement."
    ),
    (
        "Der volle Entwurfsraum besteht die Festigkeitsprüfung. Unter den "
        "gewählten Einstellungen wurde keine optimierte Variante gefunden, die "
        "die Festigkeitsanforderung erfüllt."
    ): (
        "The full design space passes the strength check. Under the chosen "
        "settings no optimised variant was found that meets the strength requirement."
    ),
    (
        "Prüfen Sie eine andere Druckausrichtung oder erlauben Sie "
        "Stützstrukturen und rechnen Sie erneut."
    ): ("Check another print orientation or allow support structures and calculate again."),
    (
        "Schon der vollständig gefüllte Entwurfsraum hält die Festigkeit nicht "
        "ein. Mehr Material kann es also nicht richten -- die Last, der "
        "Werkstoff, die Lagerung oder der Entwurfsraum selbst müssen sich ändern."
    ): (
        "Even the completely filled design space does not meet the strength "
        "requirement. More material cannot fix it -- the load, the material, the "
        "fixtures or the design space itself must change."
    ),
    (
        "Eine Iterationszeit ist null oder negativ. Entweder wurde nicht "
        "gemessen, oder die Uhr hat zu grobe Schritte für diese Aufgabe."
    ): (
        "An iteration time is zero or negative. Either it was not measured, or "
        "the clock has steps too coarse for this task."
    ),
    (
        "Größen und Werte müssen positiv sein -- der Logarithmus ist sonst nicht "
        "erklärt. Eine gemessene Zeit von null bedeutet, dass die Messung zu kurz war."
    ): (
        "Sizes and values must be positive -- otherwise the logarithm is not "
        "defined. A measured time of zero means that the measurement was too short."
    ),
    (
        "Alle Messpunkte haben dieselbe Größe. Für einen Exponenten braucht es "
        "mindestens zwei verschiedene Größen."
    ): ("All measuring points have the same size. An exponent needs at least two different sizes."),
    (
        "Es wurde kein Messpunkt übergeben. Ohne Messung gibt es keine "
        "Zeitschätzung -- das Konzept verlangt sie ausdrücklich aus einem "
        "Kalibrierlauf und nicht aus Annahmen."
    ): (
        "No measuring point was passed. Without a measurement there is no time "
        "estimate -- the concept explicitly requires it from a calibration run "
        "and not from assumptions."
    ),
    (
        "Der Speicher ist nur die Systemmatrix. Der Löser kommt hinzu -- beim "
        "Mehrgitterlöser die ganze Hierarchie, beim direkten die Füllung von L "
        "und U. Gezählt wird er erst, wenn eine Faktorisierung gebaut wurde."
    ): (
        "The memory is only the system matrix. The solver comes on top -- for "
        "the multigrid solver the whole hierarchy, for the direct one the "
        "fill-in of L and U. It is only counted once a factorisation has been built."
    ),
    "Umschaltung auf b1n": "Switch to b1n",
    "Zusammenhang vor der Umschaltung": "Connectivity before the switch",
    "Nachführung V*_dil": "Update of V*_dil",
    (
        "Grauanteil der vorigen Iteration (gedruckte Dichte vor der Zonenmaske); "
        "Schwelle gestützt auf einen Messpunkt [A]"
    ): (
        "Measure of non-discreteness of the previous iteration (printed density before the zone "
        "mask); threshold based on one measuring point [A]"
    ),
    (
        "Projektionsschwellen von b1n: c und Festigkeit am erodierten, Volumen "
        "am dilatierten Entwurf ohne Überhangfilter"
    ): (
        "Projection thresholds of b1n: c and strength on the eroded, volume on "
        "the dilated design without overhang filter"
    ),
    (
        "Umgeschaltet wird erst, wenn im erodierten Entwurf jedes belastete "
        "Material über Flächennachbarn an ein Lager anschließt; sonst ist das "
        "System nicht lösbar"
    ): (
        "The switch happens only once, in the eroded design, every loaded "
        "material connects to a fixture through face neighbours; otherwise the "
        "system cannot be solved"
    ),
    (
        "Lastknoten, die im erodierten Entwurf an keinem Material hängen, geben "
        "ihre Last an die übrigen ab (Gesamtkraft gleich); darüber wartet die Umschaltung"
    ): (
        "Load nodes not attached to any material in the eroded design pass their "
        "load to the others (total force the same); above that the switch waits"
    ),
    "V*_dil = V* V_dil / V_int (Fernández u. a. 2020, Gl. 13), gesetzt bei der Umschaltung": (
        "V*_dil = V* V_dil / V_int (Fernández et al. 2020, Eq. 13), set at the switch"
    ),
    (
        "Die robuste Formulierung wurde vor der Umschaltung ausgewertet; das "
        "darf die Schleife nicht."
    ): ("The robust formulation was evaluated before the switch; the loop must not do that."),
    (
        "Die Volumenschranke V*_dil ist noch nicht gesetzt; die erste Auswertung "
        "nach der Umschaltung muss nachführen."
    ): (
        "The volume bound V*_dil is not set yet; the first evaluation after the "
        "switch must update it."
    ),
    "Der Abschluss braucht eine Auswertung nach b1n.": (
        "The completion needs an evaluation under b1n."
    ),
    (
        "Die ganze Last liegt auf Knoten ohne Material; sie lässt sich nicht auf "
        "andere Knoten verteilen."
    ): ("The whole load lies on nodes without material; it cannot be distributed to other nodes."),
    "Der Zustand der Umschaltung im Checkpoint ist unvollständig, es fehlen: ": (
        "The state of the switch in the checkpoint is incomplete, missing: "
    ),
    (
        "Die reduziert robuste Formulierung (b1n) braucht MMA: Ihre "
        "Volumenbedingung hängt am dilatierten Entwurf und an der Schranke "
        "V*_dil, die OC-Bisektion kennt nur das Volumen der Kette."
    ): (
        "The reduced robust formulation (b1n) needs MMA: its volume constraint "
        "depends on the dilated design and the bound V*_dil, the OC bisection "
        "only knows the volume of the chain."
    ),
    "Die robuste Formulierung gehört zu anderen Funktionalen als der Lauf.": (
        "The robust formulation belongs to different functionals than the run."
    ),
    (
        "Die robuste Formulierung wurde mit anderen Konstanten gebaut als der "
        "Lauf; Umschaltstufe, Schwellen und Takt müssen dieselben sein."
    ): (
        "The robust formulation was built with different constants than the run; "
        "switch stage, thresholds and update interval must be the same."
    ),
    "Das Gewicht des Stützbedarfs muss endlich und nichtnegativ sein.": (
        "The weight of the support need must be finite and non-negative."
    ),
    "Die Stufen des Strafexponenten müssen positiv sein.": (
        "The stages of the penalty exponent must be positive."
    ),
    "Die Stufen von beta müssen größer als eins sein.": (
        "The stages of beta must be greater than one."
    ),
    "Die Stütze unter geschützten Zonen ist eine eigene Bedingung und braucht MMA.": (
        "The support under protected regions is a separate constraint and needs MMA."
    ),
    "Der Stützbedarf hat Sensitivitäten beider Vorzeichen und braucht MMA.": (
        "The support need has sensitivities of both signs and needs MMA."
    ),
    " -- nicht eingehalten": " -- not met",
    "jede Iteration": "every iteration",
    "Lösertoleranz der Festigkeitsprüfung": "Solver tolerance of the strength check",
    (
        "PRUEFTOLERANZ: Die Prüfung am Voxelmodell (drei Materialwerte, voller "
        "Entwurfsraum) löst bis zu diesem Residuum; am Fontblock gemessen ändert das die "
        "Auslastung erst in der siebten Stelle [A]"
    ): (
        "PRUEFTOLERANZ: The check on the voxel model (three material values, full design space) "
        "solves to this residual; measured on the Fontblock, the utilisation changes only in "
        "the seventh digit [A]"
    ),
    "Mehr Ableitungen als Stützbewertungen -- die Aufträge passen nicht.": (
        "More derivatives than support evaluations -- the jobs do not match."
    ),
    "das Volumen": "the volume",
    "die Voxelkante": "the voxel size",
    # projekt.py (27.11.2026)
    (
        "Der Nachweis am fertigen Netz rechnet mit derselben Festigkeitsformel und "
        "demselben Werkstoff wie die Optimierung; unabhängig sind nur Diskretisierung"
        " und Geometrie. Und seine Auswertevorschrift ist **nicht geeicht**: Gemessen"
        " am Testteil mit fTetWild-Netzen misst die Auslastung bei Zonen bis etwa 8 "
        "mm den Abfall der Lasteinleitung am Zonenrand; eine Zone von 10 statt 6 mm "
        "senkt sie um 19 %. An einer Bohrung trifft die ausgewertete Spitze die "
        "wirkliche auf -1 bis +5 %; zwischen zwei Vernetzungen streut die Auslastung "
        "um 3 bis 10 %, an einer scharfen Kante um etwa ±15 %. Eine Abweichung zum "
        "Voxelmodell ist damit noch kein Urteil über das Bauteil."
    ): (
        "The verification on the finished mesh uses the same strength formula and the"
        " same material as the optimisation; only discretisation and geometry are "
        "independent. And its evaluation rule is **not calibrated**: measured on the "
        "test part with fTetWild meshes, for zones up to about 8 mm the utilisation "
        "measures the drop of the load introduction at the zone edge; a zone of 10 "
        "instead of 6 mm lowers it by 19 %. At a hole the evaluated peak matches the "
        "real one within -1 to +5 %; between two meshings the utilisation scatters by"
        " 3 to 10 %, at a sharp edge by about ±15 %. A deviation from the voxel model "
        "is therefore not yet a verdict on the part."
    ),
    " (beide Läufe)": " (both runs)",
    "Spannung am Original: aus dem Zwischenspeicher (gleiches Teil, gleiche Lasten)": (
        "Stress on the original: from the cache (same part, same loads)"
    ),
    "  Spannung am Original: nicht gerechnet (abgewählt)": (
        "  Stress on the original: not calculated (deselected)"
    ),
    "Die Mindestdicke ist gefordert, aber es liegt keine Messung am Netz vor (Programmfehler).": (
        "The minimum thickness is required, but there is no measurement on the "
        "mesh (program error)."
    ),
    "auf Wunsch uebersprungen (--kein-nachweis)": "skipped on request (--kein-nachweis)",
    (
        "Das Bauteil ist kein STEP; die geschützten Bereiche kommen aus den "
        "Voxeln zurück (Treppenkanten), nicht als exakte CAD-Körper."
    ): (
        "The part is not a STEP; the protected regions come back from the voxels "
        "(stair-step edges), not as exact CAD bodies."
    ),
    "Die Spannung am Original ließ sich am Netz nicht berechnen.": (
        "The stress on the original could not be calculated on the mesh."
    ),
    "  Spannung am Original: aus dem Zwischenspeicher (gleiches Teil, gleiche Lasten)": (
        "  Stress on the original: from the cache (same part, same loads)"
    ),
    "Ein Stützmodus kann nur für FDM gewählt werden.": "A support mode can only be chosen for FDM.",
    "Stützmodus gegenüber der Konfiguration geändert": (
        "Support mode changed compared with the configuration"
    ),
    (
        "  Hinweis:       Der Checkpoint trägt keinen Optimiererzustand (ältere "
        "Datei). Der Lauf setzt fort, aber nicht bitgenau."
    ): (
        "  Note:          The checkpoint carries no optimiser state (older "
        "file). The run continues, but not bit-exactly."
    ),
    (
        "  Hinweis:       Der Checkpoint trägt keinen Zustand der Umschaltung "
        "auf b1n (ältere Datei). Der Grauanteil der letzten Iteration ist "
        "unbekannt; umgeschaltet werden kann erst ab der zweiten Iteration der Fortsetzung."
    ): (
        "  Note:          The checkpoint carries no state of the switch to b1n "
        "(older file). The measure of non-discreteness of the last iteration is unknown; the "
        "switch can only happen from the second iteration of the continuation."
    ),
    (
        "  Der Lauf selbst ist in Ordnung; Bericht und Dateien entstehen. Ob das "
        "Ergebnis hält, ist damit aber **unbekannt**."
    ): (
        "  The run itself is fine; report and files are created. Whether the "
        "result holds, however, is **unknown**."
    ),
    "Iterationen (höchstens)": "Iterations (at most)",
    "Projektionsschärfe beta": "Projection sharpness beta",
    "Glättungsschritte (Taubin)": "Smoothing steps (Taubin)",
    (
        "Die CAD-Geometrie wurde nicht wieder eingesetzt. Bohrungen und "
        "Außenkanten stehen damit so da, wie die Isofläche sie getroffen hat."
    ): (
        "The CAD geometry was not inserted again. Holes and outer edges "
        "therefore stand as the isosurface hit them."
    ),
    ". Fortsetzen würde ein falsches Ergebnis liefern.": ". Continuing would give a wrong result.",
    "das Netz ist nicht in Ordnung": "the mesh is not in order",
    "Das fertige Teil erreicht nicht: ": "The finished part does not reach: ",
    "die Prüfung lief nicht": "the check did not run",
    "Der Checkpoint gehört nicht zu dieser Aufgabe: ": (
        "The checkpoint does not belong to this task: "
    ),
    "führende Mode": "governing failure mode",
    "Gewicht des Stützbedarfs": "Weight of the support need",
    "Stütze unter geschützten Zonen": "Support under protected regions",
    "aus der Konfiguration": "from the configuration",
    (
        "Modus „Ohne Stützen“: Die Unterseiten der geschützten Zonen brauchen "
        "eine Stütze von unten (Nebenbedingung); was schon bei vollem "
        "Entwurfsraum nicht stützbar ist, zählt nicht [A]"
    ): (
        "Mode “Without supports”: the undersides of the protected regions need "
        "support from below (constraint); what cannot be supported even with the "
        "full design space does not count [A]"
    ),
    # report (27.11.2026)
    (
        "Die Knoten der Lagerauswahl sind standardmäßig in x, y und z gesperrt; "
        "je Lager lassen sich einzelne Richtungen wählen, und ein Federlager "
        "gibt elastisch nach. Gemessen an einem Testteil: Eine starre Wandung "
        "macht das Bauteil 36 % steifer als die nachgiebige Vergleichsrechnung "
        "und zeigt am Lager ein Fünftel der Beanspruchung. Eine Schraube oder "
        "ein Bolzen stützt in Wirklichkeit weicher ab."
    ): (
        "By default the nodes of the fixture selection are fixed in x, y and z; "
        "individual directions can be chosen per fixture, and a spring fixture "
        "yields elastically. Measured on a test part: a rigid wall makes the "
        "part 36 % stiffer than the compliant comparison calculation and shows a "
        "fifth of the stress at the fixture. In reality a screw or a bolt "
        "fixtures more softly."
    ),
    (
        "Eine Streckgrenze und ein Elastizitätsmodul gelten in allen Richtungen "
        "und für das ganze Bauteil. Gussporosität, Eigenspannungen und "
        "Verfestigung sind nicht abgebildet."
    ): (
        "One yield strength and one Young's modulus apply in all directions and "
        "for the whole part. Casting porosity, residual stresses and work "
        "hardening are not modelled."
    ),
    "von Mises, eine Mode": "von Mises, one mode",
    (
        "Bewertet wird die Vergleichsspannung nach von Mises gegen die "
        "Streckgrenze, geteilt durch den Sicherheitsfaktor. Das Kriterium passt "
        "für duktile Werkstoffe (Stahl, Aluminium); für spröde Werkstoffe (Guss) "
        "ist es nicht geeignet."
    ): (
        "The von Mises equivalent stress is evaluated against the yield strength "
        "divided by the safety factor. The criterion suits ductile materials "
        "(steel, aluminium); it is not suitable for brittle materials (cast iron)."
    ),
    "Das optimierte Netz vor dem Einsetzen der CAD-Geometrie; nur wenn der Boolean lief.": (
        "The optimised mesh before inserting the CAD geometry; only if the boolean ran."
    ),
    "Das Netz hat keine Dreiecke -- es gibt nichts zu schreiben.": (
        "The mesh has no triangles -- there is nothing to write."
    ),
    (
        "Sie ist mit absolutem Pfad angegeben oder liegt nicht unterhalb des "
        "Ordners der Konfiguration."
    ): ("It is given with an absolute path or does not lie below the folder of the configuration."),
    (
        "Abstand jeder Auswahl zum fertigen Bauteil. Die Optimierung rechnet auf "
        "dem Voxelgitter; ob das geglättete Netz die Lasteinleitung noch "
        "berührt, steht dort nicht."
    ): (
        "Distance of each selection from the finished part. The optimisation "
        "calculates on the voxel grid; whether the smoothed mesh still touches "
        "the load introduction is not stated there."
    ),
    (
        "Anteil der Knoten jeder Fläche, die im fertigen Teil an Material hängen "
        "(Voxelmodell, Dichte über der Schwelle oder geschützte Zone)."
    ): (
        "Share of the nodes of each face that are attached to material in the "
        "finished part (voxel model, density above the threshold or protected region)."
    ),
    (
        "Die feste Iterationsgrenze prueft keine Nebenbedingungen. Ob sie am "
        "Laufende eingehalten waren, steht deshalb hier."
    ): (
        "The fixed iteration limit checks no constraints. Whether they were met "
        "at the end of the run is therefore stated here."
    ),
    (
        "Konzept: Interne Programmkonstanten stehen im Bericht, damit ein "
        "Ergebnis nachvollziehbar bleibt."
    ): (
        "Concept: internal program constants are listed in the report so that a "
        "result remains traceable."
    ),
    (
        "Die Festigkeitsbedingung lief in der Optimierung mit; die Prüfung hier "
        "ist der Nachweis am binarisierten Ergebnis und entscheidet. Eine "
        "vorgeschlagene Reduktion ist ein Vorschlag -- das Ziel der "
        "Konfiguration wird nie still geändert."
    ): (
        "The strength constraint was part of the optimisation; the check here is "
        "the verification on the binarised result and decides. A suggested "
        "reduction is a suggestion -- the target of the configuration is never "
        "changed silently."
    ),
    "Lager und Kräfte am Netz": "Fixtures and forces on the mesh",
    "Lager und Kräfte im Ergebnis": "Fixtures and forces in the result",
    (
        "Quadratische Tetraeder auf dem geglätteten, geschnittenen Netz -- "
        "andere Diskretisierung und andere Geometrie als die Optimierung, "
        "derselbe Werkstoff und dieselben Auswahlobjekte. "
    ): (
        "Quadratic tetrahedra on the smoothed, cut mesh -- different "
        "discretisation and different geometry from the optimisation, the same "
        "material and the same selection objects. "
    ),
    "Zulässigkeit beim Abbruch": "Feasibility at termination",
    "Mindestgröße (reduziert robuste Formulierung b1n)": (
        "Minimum size (reduced robust formulation b1n)"
    ),
    "ohne die reduziert robuste Formulierung gerechnet": (
        "calculated without the reduced robust formulation"
    ),
    "Schnellanalyse (Schätzung vor dem Lauf)": "Quick analysis (estimate before the run)",
    (
        "Es gibt keine Schnellanalyse zu dieser Aufgabe; sie wird über den Knopf "
        "Schnellanalyse oder den Befehl analysiere erzeugt."
    ): (
        "There is no quick analysis for this task; it is created with the Quick "
        "analysis button or the command analysiere."
    ),
    (
        "Die vorhandene Schnellanalyse gehört zu einer anderen Aufgabe (Form, "
        "Lager, Lasten, Material oder Voxelkante haben sich geändert) und wird "
        "nicht ausgewertet."
    ): (
        "The existing quick analysis belongs to a different task (shape, "
        "fixtures, loads, material or voxel size have changed) and is not evaluated."
    ),
    (
        "Der Unterschied fällt ungefähr linear mit der Voxelkante; er stammt aus "
        "der Treppenform der Voxelisierung, der Kantenfase der Isofläche und der Glättung."
    ): (
        "The difference falls roughly linearly with the voxel size; it comes "
        "from the staircase shape of the voxelisation, the edge chamfer of the "
        "isosurface and the smoothing."
    ),
    " -- **die Fläche liegt zum Teil frei**": " -- **the face is partly exposed**",
    (
        "das graue Optimierungsmodell mit Strafexponent -- **kein "
        "Vergleichswert**, nur zur Einordnung"
    ): (
        "the grey optimisation model with penalty exponent -- **no comparison "
        "value**, for orientation only"
    ),
    "abgewählt -- kein Mangel, aber auch keine Auskunft": (
        "deselected -- no defect, but no information either"
    ),
    "im geschätzten Bereich": "in the estimated range",
    "R = Auslastung gegen die des vollen Raums": "R = utilisation against that of the full space",
    "Diese Stellen zeigen geschätzten Stützbedarf. Stützstrukturen werden im Slicer erzeugt.": (
        "These spots show an estimated need for support. Support structures are "
        "created in the slicer."
    ),
    (
        "Grenze ist 1,0; der vollständig gefüllte Entwurfsraum ist die "
        "günstigste Auslastung, die diese Aufgabe zulässt -- mehr Material gibt "
        "es dort nicht"
    ): (
        "The limit is 1.0; the completely filled design space is the most "
        "favourable utilisation this task allows -- there is no more material there"
    ),
    "gegen das Ziel": "against the target",
    "nicht gestellt": "not set",
    "Lastweg im erodierten Entwurf gerissen; danach Kette ohne b1n": (
        "load path broken in the eroded design; afterwards chain without b1n"
    ),
    "nicht erreicht": "not reached",
    "erste Iteration mit b1n": "first iteration with b1n",
    "Grauanteil bei der Umschaltung": "Measure of non-discreteness at the switch",
    "der Iteration davor, gedruckte Dichte vor der Zonenmaske": (
        "of the previous iteration, printed density before the zone mask"
    ),
    "Ohne b1n nach der Umschaltung": "Without b1n after the switch",
    "Lastweg im erodierten Entwurf gerissen; danach jeweils neu versucht": (
        "load path broken in the eroded design; afterwards retried each time"
    ),
    "V_dil ohne Überhangfilter": "V_dil without overhang filter",
    "dilatierter Entwurf, wie in der Schleife gehalten": "dilated design, as held in the loop",
    "V_dil mit Überhangfilter": "V_dil with overhang filter",
    "genaues Volumen des dilatierten Entwurfs, nur ausgewiesen": (
        "exact volume of the dilated design, shown only"
    ),
    "Abweichung der Näherung": "Deviation of the approximation",
    "ohne gegen mit Überhangfilter [A]": "without against with overhang filter [A]",
    "Zielfunktion von b1n": "Objective of b1n",
    (
        "eine FE-Lösung am Ende der Optimierung; mit Streben unter Startinseln "
        "steht unter Vorher und nachher der Wert danach"
    ): (
        "one FE solution at the end of the optimisation; with struts under start islands, "
        "Before and after lists the value after them"
    ),
    "Geschätzte Haltegrenze": "Estimated holding limit",
    "Spanne der Schätzung": "Range of the estimate",
    "vorläufig [A]: gemessene Abweichungen an drei Teilen": (
        "provisional [A]: measured deviations on three parts"
    ),
    "in der Spanne": "within the range",
    "das Ziel der Konfiguration bleibt unverändert": (
        "the target of the configuration stays unchanged"
    ),
    "**liegt neben dem Bauteil**": "**lies next to the part**",
    " -- **nicht eingehalten**": " -- **not met**",
    "höchster Wert über die Lastfälle, Grenze 1,0": "highest value over the load cases, limit 1.0",
    "aus der Festigkeitsprüfung am fertigen Entwurf": (
        "from the strength check on the finished design"
    ),
    "positiv heißt: das fertige Netz ist weicher": "positive means: the finished mesh is softer",
    "zu dünne Fläche": "too thin area",
    "zu dünne Stellen": "too thin spots",
    "geprüfte Druckschichten": "checked print layers",
    "ungestützte Fläche": "unsupported area",
    "Auskunft, kein Urteil -- kurze Spannen werden nicht gemeldet": (
        "information, no verdict -- short spans are not reported"
    ),
    (
        "Für das Festigkeitsurteil wird das Werkstoffprofil gebraucht: Ob 'hält' "
        "etwas wert ist, hängt an der Datenqualität der Kennwerte."
    ): (
        "The strength verdict needs the material profile: whether 'holds' is "
        "worth anything depends on the data quality of the values."
    ),
    "höchste Auslastung": "highest utilisation",
    "keine Vorhersage": "no prediction",
    "Das Ziel liegt über dem untersuchten Bereich.": "The target lies above the examined range.",
    "wie oft die angegebene Last das Teil nach der Schnellanalyse hält": (
        "how many times the given load the part holds according to the quick analysis"
    ),
    "positiv heißt: die Schätzung war zu optimistisch": (
        "positive means: the estimate was too optimistic"
    ),
    "größter Innenkreis des dünnsten Merkmals": "largest inscribed circle of the thinnest feature",
    "Median der Merkmale": "median of the features",
    "nicht messbar": "not measurable",
    "kein Merkmal liegt über der Krümelgrenze": "no feature lies above the crumb limit",
    "unter der Krümelgrenze, als loses Zeug nicht mitgezählt": (
        "below the crumb limit, not counted as loose fragments"
    ),
    "dünn, aber geschützt": "thin, but protected",
    "dünn an Anfangs- und Endkanten": "thin at start and end edges",
    "  Startinseln am fertigen Netz: keine": "  Start islands on the finished mesh: none",
    "  Keine weitere Runde: die geplanten Streben ändern nichts mehr.": (
        "  No further round: the planned struts no longer change anything."
    ),
    "Stützkennwert der Optimierung": "Support value of the optimisation",
    "geschätzte Kontaktfläche relativ zur Grundfläche des Bauraums": (
        "estimated contact area relative to the base area of the design space"
    ),
    "keine Meldung": "no message",
    "mit Wechselwirkung": "with interaction",
    (
        "Querzug und Zwischenschichtschub quadratisch überlagert -- **nicht Teil "
        "des Kriteriums**. Liegt der Wert über der Auslastung darüber, wäre eine "
        "Wechselwirkung spürbar; das Konzept verlangt dafür Messungen am eigenen Werkstoff"
    ): (
        "Transverse tension and interlayer shear superposed quadratically -- "
        "**not part of the criterion**. If the value lies above the utilisation, "
        "an interaction would be noticeable; the concept requires measurements "
        "on your own material for that"
    ),
    "Vergleichsspannung gegen die Streckgrenze, geteilt durch den Sicherheitsfaktor": (
        "equivalent stress against the yield strength, divided by the safety factor"
    ),
    "danach richtet sich die Maßnahme: anders ausrichten oder mehr Material": (
        "the measure depends on it: orient differently or add material"
    ),
    "in geschützten Zonen": "in protected regions",
    (
        "Die Suche hört auf, denn das letzte Ergebnis ließ sich nicht prüfen. Ob es hält, "
        "ist damit offen; mehr Material hilft dagegen nicht."
    ): (
        "The search stops because the last result could not be checked. Whether it holds is "
        "therefore open; more material does not help with that."
    ),
    "schon im Originalteil": "already in the original part",
    "Überhänge im Originalteil": "Overhangs in the original part",
    (
        "gibt das Bauteil in dieser Lage vor; Hinweis, kein Mangel. Im Slicer prüfen, "
        "ob dort Stützen nötig sind"
    ): (
        "given by the part in this orientation; note, not a defect. Check in the slicer "
        "whether supports are needed there"
    ),
    (
        "Auskunft, kein Urteil -- geschützte Zonen sind eine Vorgabe und lösen "
        "keine Nachbesserung aus"
    ): ("information, no verdict -- protected regions are a given and trigger no rework"),
    "unter der Vorgabe": "below the requirement",
    "je Druckschicht und Zusammenhangsgebiet gezählt": (
        "counted per print layer and connected region"
    ),
    "Stützstrukturen einplanen": "Plan support structures",
    # strength (27.11.2026)
    (
        "Es wurde kein Knoten übergeben. Ohne Lager- und Kraftauswahl lässt sich "
        "die Lasteinleitungszone nicht bestimmen -- und ohne sie wäre die "
        "Auswertung nicht die des Konzepts."
    ): (
        "No node was passed. Without the fixture and force selection the load "
        "introduction zone cannot be determined -- and without it the evaluation "
        "would not be the one of the concept."
    ),
    (
        "Nach dem Ausnehmen der Lasteinleitungszone bleibt kein Element zum "
        "Bewerten übrig. Das Bauteil ist zu klein gegenüber den Auswahlen, oder "
        "Lager und Last liegen zu dicht beieinander."
    ): (
        "After excluding the load introduction zone no element is left to "
        "evaluate. The part is too small compared with the selections, or "
        "fixture and load lie too close together."
    ),
    (
        "Es ist kein Element bewertbar: Alle aktiven Elemente liegen in der "
        "Lasteinleitungszone. Dann hat die Festigkeitsbedingung keinen "
        "Gegenstand -- das Bauteil ist zu klein gegenüber den Auswahlen."
    ): (
        "No element can be evaluated: all active elements lie in the load "
        "introduction zone. Then the strength constraint has nothing to act on "
        "-- the part is too small compared with the selections."
    ),
    "Es gibt nichts zu schreiben: weder Original noch optimiert hat Werte.": (
        "There is nothing to write: neither original nor optimised has values."
    ),
    (
        "Kein Material des Ergebnisses hängt am Lager (lose Teile). Da ist "
        "nichts zu prüfen; meist ist die Gewichtsreduktion zu hoch."
    ): (
        "No material of the result is attached to the fixture (loose parts). "
        "There is nothing to check; usually the weight reduction is too high."
    ),
    "eingehalten, hängt an der Materialstreuung": "met, depends on the material scatter",
    "eingehalten, auch mit ungünstigen Werten": "met, even with unfavourable values",
    "Grenze eingehalten -- keine belastbare Festigkeitsaussage": (
        "Limit met -- no reliable strength statement"
    ),
    (
        "Die Kennwerte sind **angesetzt**, nicht gemessen -- aus einer "
        "Materialklasse abgeleitet oder geschätzt. Eine Festigkeitsaussage ist "
        "damit nicht belastbar, egal wie die Zahlen aussehen. Was fehlt, sind "
        "Zugproben aus dem eigenen Drucker mit den eigenen Einstellungen."
    ): (
        "The values are **assumed**, not measured -- derived from a material "
        "class or estimated. A strength statement is therefore not reliable, no "
        "matter what the numbers look like. What is missing are tensile "
        "specimens from your own printer with your own settings."
    ),
    (
        "Die Kennwerte sind aus Herstellerangaben **abgeleitet**: Ein Teil ist "
        "gemessen, der Rest über die Materialklasse ergänzt. Das Probenprofil im "
        "Werkstoffabschnitt sagt, welche Angaben das waren."
    ): (
        "The values are **derived** from manufacturer data: part of them is "
        "measured, the rest supplemented via the material class. The specimen "
        "profile in the material section says which data that was."
    ),
    "aus dem eigenen Drucker mit den eigenen Einstellungen": (
        "from your own printer with your own settings"
    ),
    "Zug in der Schichtebene (Xt)": "Tension in the layer plane (Xt)",
    "Druck in der Schichtebene (Xc)": "Compression in the layer plane (Xc)",
    "Vergleichsspannung nach von Mises (Streckgrenze)": (
        "Von Mises equivalent stress (yield strength)"
    ),
    # postprocess (27.11.2026)
    "Der CAD-Körper": "The CAD body",
    "das Zuschneiden auf den Bauraum": "the trimming to the design space",
    "das Aussparen der geschützten Bereiche": "the cutting out of the protected regions",
    "Der geschützte Bereich": "The protected region",
    (
        "Nach dem Schnitt mit dem CAD-Körper bleibt kein Material übrig. Liegt "
        "das Ergebnis im selben Koordinatensystem wie das CAD? Eine leere "
        "Ausgabe wird nicht stillschweigend weitergereicht."
    ): (
        "After the cut with the CAD body no material is left. Is the result in "
        "the same coordinate system as the CAD? An empty output is not passed on silently."
    ),
    "das Zuschneiden der geschützten Bereiche": "the trimming of the protected regions",
    "das Verbinden berührender Bereiche": "joining regions that touch",
    "das Einsetzen der geschützten Bereiche": "the insertion of the protected regions",
    (
        "Für exakte CAD-Körper wird OpenCASCADE gebraucht (Paket "
        'cadquery-ocp-novtk, Gruppe export): pip install -e ".[export]".'
    ): (
        "Exact CAD bodies need OpenCASCADE (package cadquery-ocp-novtk, group "
        'export): pip install -e ".[export]".'
    ),
    "kein Versuch gelaufen": "no attempt ran",
    "der Körper ist ungültig (BRepCheck)": "the body is invalid (BRepCheck)",
    "Die Form ergab beim Facettieren keine Dreiecke.": "The shape gave no triangles when faceting.",
    "Das Vernähen der Dreiecke ergab keine Schale.": "Sewing the triangles gave no shell.",
    " mit Ebenen": " with planes",
    " mit Reparatur": " with repair",
    (
        "Das Netz nach dem Einsetzen der CAD-Geometrie ist nicht wasserdicht "
        "(mindestens eine Kante gehört zu mehr als zwei Dreiecken). Der Nachweis "
        "am Netz kann damit nicht rechnen; ein Slicer meldet dort meist einen "
        "Fehler. Eine andere Voxelkante oder Glättung ändert die Lage der Kanten."
    ): (
        "The mesh after inserting the CAD geometry is not watertight (at least "
        "one edge belongs to more than two triangles). The verification on the "
        "mesh cannot calculate with it; a slicer usually reports an error there. "
        "Another voxel size or smoothing changes the position of the edges."
    ),
    (
        "Die CAD-Geometrie wurde nicht wieder eingesetzt; Bohrungen und "
        "Außenkanten stammen aus dem geglätteten Voxelmodell und können von den "
        "CAD-Maßen abweichen."
    ): (
        "The CAD geometry was not inserted again; holes and outer edges come "
        "from the smoothed voxel model and can deviate from the CAD dimensions."
    ),
    "  Nachstellen: das Einsetzen der CAD-Geometrie scheiterte; es bleibt dabei.": (
        "  Readjustment: inserting the CAD geometry failed; it stays as it is."
    ),
    "Das Netz ist nicht wasserdicht. So lässt es sich weder vernetzen noch drucken.": (
        "The mesh is not watertight. It can neither be meshed nor printed like this."
    ),
    "Das Netz hat kein positives Volumen -- seine Flächen zeigen nach innen.": (
        "The mesh has no positive volume -- its faces point inwards."
    ),
    "Das Netz ist nicht wasserdicht; es lässt sich nicht verlässlich vereinfachen.": (
        "The mesh is not watertight; it cannot be simplified reliably."
    ),
    # validation (27.11.2026)
    (
        "Abhilfe: die Fläche als geschützten Bereich markieren -- im Fenster "
        "genügt ein Offset beim Markieren."
    ): (
        "Remedy: mark the face as a protected region -- in the window an offset "
        "when marking is enough."
    ),
    (
        "Die Auswertevorschrift am Netz ist **nicht geeicht**. Bewertet wird die "
        "gemittelte Knotenspannung an der Oberfläche (Spannung an den Ecken der "
        "Tetraeder, je Knoten über die angrenzenden gemittelt). An einer Bohrung "
        "trifft sie die Kerbspitze bei 2 mm Netzkante auf -1 bis +5 % (Platte mit "
        "Loch gegen die Lösung nach Heywood, 30.11.2026); der Wert in der "
        "Elementmitte, bis dahin bewertet, lag 4 bis 13 % darunter. Über neu erzeugte"
        " Netze streut die Auslastung an Bauteilen um 3 bis 10 %, weil fTetWild nicht "
        "deterministisch ist (30.11.2026, drei Bauteile). Sitzt "
        "die Spitze an einer scharfen Kante, hängt der höchste Knotenwert von der "
        "zufälligen Lage des Netzes ab: am U-Halter über 10 Netze mit 2 mm Netzkante "
        "2,06 bis 2,70, im Mittel 2,24, am 1,5-mm-Netz 2,25 (13.12.2026). Das Mittel "
        "ist also richtig, der einzelne Wert streut dort um etwa ±15 %. "
        "Gemessen am Testteil mit fTetWild-Netzen (03.11.2026, 1 mm Voxelkante, "
        "damals mit Glättung über eine Voxelkante, mit der Knotenspannung nicht neu "
        "gemessen): Bei Zonen bis etwa 8 mm sitzt das Maximum am Zonenrand eines "
        "Lagers, die Zahl misst also den Abfall der Lasteinleitung (etwa 11 % je mm "
        "bei 3 mm Zone). Eine Zone von 10 statt 6 mm senkt sie um 19 % (0,0411 auf "
        "0,0332). Das Konzept verlangt dafür eine feste Vorschrift; unsere ist am "
        "Netz nicht an Versuchen geprüft."
    ): (
        "The evaluation rule on the mesh is **not calibrated**. Evaluated is the "
        "averaged nodal stress on the surface (stress at the corners of the "
        "tetrahedra, averaged per node over the adjacent ones). At a hole it matches "
        "the notch peak within -1 to +5 % with a 2 mm mesh edge (plate with hole "
        "against the Heywood solution, 30.11.2026); the value at the element centre, "
        "evaluated until then, was 4 to 13 % lower. Over newly generated meshes the "
        "utilisation of parts scatters by 3 to 10 %, because fTetWild is not "
        "deterministic (30.11.2026, three parts). If the peak sits "
        "at a sharp edge, the highest nodal value depends on the random position of the "
        "mesh: on the U-holder over 10 meshes with a 2 mm mesh edge 2.06 to 2.70, mean "
        "2.24, on the 1.5 mm mesh 2.25 (13.12.2026). So the mean is right, while a single"
        " value scatters there by about ±15 %. Measured on the "
        "test part with fTetWild meshes (03.11.2026, 1 mm voxel size, then with "
        "smoothing over one voxel edge, not measured again with the nodal stress): "
        "for zones up to about 8 mm the maximum sits at the zone edge of a fixture, "
        "so the number measures the drop of the load introduction (about 11 % per mm "
        "with a 3 mm zone). A zone of 10 instead of 6 mm lowers it by 19 % (0.0411 to"
        " 0.0332). The concept requires a fixed rule for it; ours is not checked "
        "against tests on the mesh."
    ),
    "kein Vergleichswert": "no comparison value",
    "Warnschwelle Lager und Kräfte am Netz": "Warning threshold fixtures and forces on the mesh",
    "Band um Lager und Last am Netz": "Band around fixture and load on the mesh",
    "Ausnahmezone um Lager und Kraft am Netz": (
        "Exclusion zone around fixture and force on the mesh"
    ),
    "Hülle des Nachweisvernetzers": "Envelope of the verification mesher",
    "Netz im leeren Raum um das Bauteil": "Mesh in the empty space around the part",
    (
        "AUSSEN_FAKTOR: fTetWild vernetzt auch den Raum um das Bauteil und verwirft ihn am "
        "Ende; dort darf das Netz so viel gröber sein. Im Bauteil gilt die Tetraederkante."
    ): (
        "AUSSEN_FAKTOR: fTetWild also meshes the space around the part and discards it at "
        "the end; the mesh may be this much coarser there. Inside the part the tetrahedron "
        "edge applies."
    ),
    "Toleranz des iterativen Nachweislösers": "Tolerance of the iterative verification solver",
    "Glätter des iterativen Nachweislösers": "Smoother of the iterative verification solver",
    "Schrittgrenze des iterativen Nachweislösers": (
        "Step limit of the iterative verification solver"
    ),
    "Das Netz hat keine Punkte; daran lässt sich nichts messen.": (
        "The mesh has no points; nothing can be measured on it."
    ),
    "kein Löser": "no solver",
    "Die Aufgabe hat kein Lager; ohne Lagerung ist nichts zu rechnen.": (
        "The task has no fixture; without fixtures there is nothing to calculate."
    ),
    "Die Aufgabe hat keine Last; ohne Last ist nichts zu rechnen.": (
        "The task has no load; without a load there is nothing to calculate."
    ),
    (
        "ANTEIL_VOXELKANTE: Liegt eine Auswahl weiter vom fertigen Netz "
        "entfernt, erreicht das fertige Teil sie nicht; der Lauf warnt und "
        "beanstandet das Ergebnis. Unabhängig vom Band des Nachweises, auch ohne Nachweis."
    ): (
        "ANTEIL_VOXELKANTE: if a selection lies further from the finished mesh, "
        "the finished part does not reach it; the run warns and flags the "
        "result. Independent of the band of the verification, also without verification."
    ),
    (
        "NACHWEIS_MINDESTKANTE_MM: Die Tetraederkante des Nachweises folgt der "
        "Voxelkante, wird aber nie feiner als dieser Wert."
    ): (
        "NACHWEIS_MINDESTKANTE_MM: the tetrahedron edge of the verification "
        "follows the voxel size, but never becomes finer than this value."
    ),
    (
        "ORDNUNG: Polynomgrad der Tetraeder im Nachweis; 2 heißt quadratisch, "
        "lineare Tetraeder sind bei Biegung zu steif."
    ): (
        "ORDNUNG: polynomial degree of the tetrahedra in the verification; 2 "
        "means quadratic, linear tetrahedra are too stiff in bending."
    ),
    (
        "RAND_TOLERANZ_MM: Eine Randfacette des Tetraedernetzes gehört zu Lager "
        "oder Last, wenn ihr Mittelpunkt höchstens so weit von der Auswahl "
        "entfernt liegt; unabhängig von der Voxelkante."
    ): (
        "RAND_TOLERANZ_MM: a boundary facet of the tetrahedral mesh belongs to a "
        "fixture or load if its centre lies at most this far from the selection; "
        "independent of the voxel size."
    ),
    (
        "NACHBARLAGEN: Tetraeder, deren Schwerpunkt höchstens so weit von einer "
        "Lager- oder Kraftauswahl liegt, bewertet der Nachweis nicht; so weit "
        "reicht die Zone des Voxelmodells (getroffene Elemente plus NACHBARLAGEN Lagen)."
    ): (
        "NACHBARLAGEN: tetrahedra whose centroid lies at most this far from a "
        "fixture or force selection are not evaluated by the verification; the "
        "zone of the voxel model reaches this far (hit elements plus NACHBARLAGEN layers)."
    ),
    (
        "HUELLE_RELATIV: fTetWild hält die Randknoten des Tetraedernetzes "
        "höchstens so weit (relativ zur Diagonale des Begrenzungsquaders) von "
        "der Oberfläche, auf der nachgewiesen wird; das Volumen stimmt deshalb "
        "nur auf diese Hülle."
    ): (
        "HUELLE_RELATIV: fTetWild keeps the boundary nodes of the tetrahedral "
        "mesh at most this far (relative to the diagonal of the bounding box) "
        "from the surface being verified; the volume is therefore only correct "
        "to this envelope."
    ),
    (
        "NACHWEIS_GLAETTUNGSGRAD: Auf dem feinsten Niveau glättet ein "
        "Jacobi-Polynom dieses Grades parallel; die Grobkorrektur ist ein "
        "V-Zyklus auf den Ecken des Netzes."
    ): (
        "NACHWEIS_GLAETTUNGSGRAD: on the finest level a Jacobi polynomial of "
        "this degree smooths in parallel; the coarse correction is a V-cycle on the mesh corners."
    ),
    (
        "ITERATIV_MAXIT: Kommt das CG bis dahin nicht an, bricht der Nachweis "
        "mit Meldung ab; es wird nicht auf SuperLU ausgewichen."
    ): (
        "ITERATIV_MAXIT: if the CG does not arrive by then, the verification "
        "stops with a message; it does not fall back to SuperLU."
    ),
    "Nach dem Ausnehmen der Lasteinleitungszonen bleibt kein Randknoten zu bewerten.": (
        "After excluding the load introduction zones no surface node is left to evaluate."
    ),
    "CalculiX (ccx) wurde nicht gefunden": "CalculiX (ccx) was not found",
    (
        "CalculiX (ccx) wurde nicht gefunden. Der Nachweis läuft über "
        "scikit-fem; CalculiX ist die zusätzliche Gegenprobe. Einrichtung "
        "prüfen: powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1"
    ): (
        "CalculiX (ccx) was not found. The verification runs via scikit-fem; "
        "CalculiX is the additional cross-check. Check the setup: powershell "
        "-ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1"
    ),
    (
        "Es ist keine Ebene angegeben. Ohne Lager und Last gibt es keine "
        "Lasteinleitungszone -- und nichts nachzurechnen."
    ): (
        "No plane is given. Without fixture and load there is no load "
        "introduction zone -- and nothing to recalculate."
    ),
    "Die Oberfläche ist leer: Ohne Knoten und Dreiecke gibt es nichts zu vernetzen.": (
        "The surface is empty: without nodes and triangles there is nothing to mesh."
    ),
    "Die Knotenkoordinaten müssen endlich sein; es stehen NaN oder ∞ darin.": (
        "The node coordinates must be finite; they contain NaN or ∞."
    ),
    "Das Paket pytetwild ist nicht installiert (pip install pytetwild)": (
        "The package pytetwild is not installed (pip install pytetwild)"
    ),
    "Nach der Binarisierung bei 0,5 ist kein Material übrig -- da ist nichts nachzurechnen.": (
        "After binarisation at 0.5 no material is left -- there is nothing to recalculate."
    ),
    (
        "Nach dem Ausnehmen der Lasteinleitungszonen bleibt kein Element übrig "
        "-- das Bauteil ist zu klein gegenüber Lager und Last."
    ): (
        "After excluding the load introduction zones no element is left -- the "
        "part is too small compared with fixture and load."
    ),
    "Die Kraft ist null -- dann gibt es nichts nachzurechnen.": (
        "The force is zero -- then there is nothing to recalculate."
    ),
    "Die Lastfläche hat keinen Inhalt. Liegt die angegebene Ebene wirklich auf dem Bauteil?": (
        "The load face has no area. Does the given plane really lie on the part?"
    ),
    "die Vergröberung hat das Netz geöffnet": "the coarsening opened the mesh",
    (
        "Zum Einlesen von STEP wird cadquery-ocp-novtk gebraucht (pip install "
        "cadquery-ocp-novtk). Es ist Teil der Gruppe 'export'; mit pip install "
        '-e ".[export]" kommt es mit.'
    ): (
        "Reading STEP needs cadquery-ocp-novtk (pip install cadquery-ocp-novtk). "
        "It is part of the group 'export'; it comes with pip install -e \".[export]\"."
    ),
    (
        "Die Freiheitsgrade der Basis liegen nicht je Punkt als x, y, z "
        "hintereinander; die Starrkörpermoden für den iterativen Löser lassen "
        "sich so nicht bilden."
    ): (
        "The degrees of freedom of the basis are not arranged per point as x, y, "
        "z in sequence; the rigid body modes for the iterative solver cannot be "
        "formed this way."
    ),
    (
        "Die Lastfläche trifft keine einzige Randfläche. Prüfe die Auswahl -- "
        "eine Last, die nirgends angreift, wird nicht stillschweigend übergangen."
    ): (
        "The load face does not hit a single boundary face. Check the selection "
        "-- a load that acts nowhere is not skipped silently."
    ),
    (
        "Es ist kein Lager gesetzt. Ohne Lagerung ist das Gleichgewicht nicht "
        "eindeutig lösbar -- das Bauteil könnte sich frei bewegen."
    ): (
        "No fixture is set. Without fixtures the equilibrium cannot be solved "
        "uniquely -- the part could move freely."
    ),
    "Es ist keine Last angegeben, es gibt nichts zu lösen.": (
        "No load is given, there is nothing to solve."
    ),
    (
        "Die Federfläche trifft keine einzige Randfläche. Eine Feder braucht "
        "eine Fläche, an der sie angreift."
    ): ("The spring face does not hit a single boundary face. A spring needs a face to act on."),
    "Die Lastfläche hat den Flächeninhalt null. Wählen Sie eine Fläche für die Lasteinleitung.": (
        "The selected load surface has zero area. Select a surface over which to "
        "distribute the load."
    ),
    "Die Achse der Fliehkraft braucht einen Punkt und eine Richtung ungleich null.": (
        "The axis of the centrifugal force needs a point and a non-zero direction."
    ),
    "Die Lastfläche trifft keine einzige Randfläche; ein Druck braucht eine Fläche.": (
        "The load face does not hit a single boundary face; a pressure needs a face."
    ),
    "Kraft und Moment brauchen je drei Werte.": "Force and moment need three values each.",
    "Weder Kraft noch Moment sind angegeben. Eine Last ohne Betrag ergibt keine Rechnung.": (
        "Neither force nor moment is given. A load without magnitude gives no calculation."
    ),
    (
        "PARDISO wurde ausgewählt, ist aber nicht installiert. Installiere "
        "`pypardiso` mit seiner MKL oder wähle `iterativ`."
    ): (
        "PARDISO was selected, but is not installed. Install `pypardiso` with "
        "its MKL or choose `iterativ`."
    ),
    "Für die Bolzenpressung wird die Bohrungsachse gebraucht; es wurde keine übergeben.": (
        "The bolt bearing pressure needs the hole axis; none was passed."
    ),
    (
        "Kein Stück der Fläche liegt auf der belasteten Hälfte der Bohrung. "
        "Zeigt die Kraft in die erwartete Richtung?"
    ): (
        "No part of the face lies on the loaded half of the hole. Does the force "
        "point in the expected direction?"
    ),
    # fem (27.11.2026)
    "Die Knotenmenge ist leer; darauf lässt sich keine Last verteilen.": (
        "The node set is empty; no load can be distributed on it."
    ),
    "Die Knotenkoordinaten enthalten einen nicht endlichen Wert.": (
        "The node coordinates contain a non-finite value."
    ),
    "Die Achse der Fliehkraft braucht einen Punkt und eine Richtung aus je drei Zahlen.": (
        "The axis of the centrifugal force needs a point and a direction of three numbers each."
    ),
    "Die Achse der Fliehkraft hat die Richtung null; sie braucht eine Richtung.": (
        "The axis of the centrifugal force has the direction zero; it needs a direction."
    ),
    "Für den Druck braucht die Auswahl Dreiecke des Bauteils; es wurde kein Dreieck getroffen.": (
        "For the pressure the selection needs triangles of the part; no triangle was hit."
    ),
    (
        "Die ausgewählten Flächen haben zusammen einen Flächeninhalt von null."
    ): "The selected faces have zero total area.",
    "Die Kraft ist null; eine Bolzenpressung ergibt dann keinen Sinn.": (
        "The force is zero; a bolt bearing pressure then makes no sense."
    ),
    "Die Bohrungsachse muss ein Vektor ungleich null mit drei Werten sein.": (
        "The hole axis must be a non-zero vector with three values."
    ),
    "Alle Knoten liegen auf der Bohrungsachse; eine Bolzenpressung ist nicht bestimmbar.": (
        "All nodes lie on the hole axis; a bolt bearing pressure cannot be determined."
    ),
    (
        "Die Kraft zeigt entlang der Bohrungsachse. Eine Bolzenpressung setzt "
        "eine Kraft quer zur Achse voraus; nimm die gleichmäßige Verteilung."
    ): (
        "The force points along the hole axis. A bolt bearing pressure requires "
        "a force across the axis; use the uniform distribution."
    ),
    (
        "Kein Knoten liegt auf der belasteten Hälfte der Bohrung. Zeigt die "
        "Kraft in die erwartete Richtung?"
    ): (
        "No node lies on the loaded half of the hole. Does the force point in "
        "the expected direction?"
    ),
    (
        "Alle Knoten liegen auf der Momentenachse. Ein Moment lässt sich darauf "
        "nicht als Kräftepaar verteilen -- die Auswahl braucht Ausdehnung quer zur Achse."
    ): (
        "All nodes lie on the moment axis. A moment cannot be distributed on "
        "them as a force couple -- the selection needs extent across the axis."
    ),
    "Für die Torsion wird die Achse der Zylinderauswahl gebraucht.": (
        "The torsion needs the axis of the cylinder selection."
    ),
    "Die Gewichte summieren sich zu null; darauf lässt sich nichts verteilen.": (
        "The weights add up to zero; nothing can be distributed on them."
    ),
    "AMG braucht die Knotenkoordinaten für die Starrkörpermoden; es wurden keine übergeben.": (
        "AMG needs the node coordinates for the rigid body modes; none were passed."
    ),
    (
        "Das Mehrgitter braucht das Gitter und die Skalierung, aus der die "
        "Matrix entstand; es wurden keine übergeben. Aufruf über "
        "FEOperator.faktorisieren(k, 'mehrgitter', skalierung=...)."
    ): (
        "The multigrid needs the grid and the scaling from which the matrix was "
        "made; none were passed. Call via FEOperator.faktorisieren(k, "
        "'mehrgitter', skalierung=...)."
    ),
    (
        "Ein Knoten ohne Element hat einen freien Freiheitsgrad; er müsste tot "
        "sein. Das Produkt über die lebenden Knoten allein wäre dann falsch."
    ): (
        "A node without an element has a free degree of freedom; it should be "
        "dead. The product over the living nodes alone would then be wrong."
    ),
    "Ein Freiheitsgrad hat die Feder doppelt.": "A degree of freedom has the spring twice.",
    "Die Federsteifigkeit muss endlich und größer als null sein.": (
        "The spring stiffness must be finite and greater than zero."
    ),
    "Eine Feder sitzt an einem gesperrten Freiheitsgrad; dort hielte das Lager ohnehin fest.": (
        "A spring sits on a fixed degree of freedom; the fixture would hold there anyway."
    ),
    "Im Nichtnullmuster fehlt ein Diagonalplatz; die Feder hat keinen Platz.": (
        "A diagonal slot is missing in the non-zero pattern; the spring has no place."
    ),
    (
        "Das FE-Modell braucht mindestens einen gesperrten Freiheitsgrad. Ohne "
        "Lager ist die Steifigkeitsmatrix singulär."
    ): (
        "The FE model needs at least one fixed degree of freedom. Without a "
        "fixture the stiffness matrix is singular."
    ),
    (
        "Kein aktives Element hängt an einem Lager oder einer Feder. Das "
        "FE-System wäre leer; prüfe die Lager und die leeren Zonen."
    ): (
        "No active element is attached to a fixture or a spring. The FE system "
        "would be empty; check the fixtures and the empty zones."
    ),
    "Die Skalierung enthält einen nicht endlichen Wert.": (
        "The scaling contains a non-finite value."
    ),
    (
        "Die Skalierung enthält Werte kleiner oder gleich null. Leere Elemente "
        "brauchen E_min (etwa 1e-9), sonst wird die Matrix singulär."
    ): (
        "The scaling contains values less than or equal to zero. Empty elements "
        "need E_min (about 1e-9), otherwise the matrix becomes singular."
    ),
    (
        "Das Mehrgitter braucht die Skalierung, aus der die Matrix "
        "zusammengebaut wurde; es wurde keine übergeben."
    ): ("The multigrid needs the scaling from which the matrix was assembled; none was passed."),
    "Die Elementmatrix hat Diagonalwerte, die nicht positiv sind.": (
        "The element matrix has diagonal values that are not positive."
    ),
    (
        "Die Grobstufe hat keine ungemaskte Prolongation mehr; die gemaskten stehen in "
        "`MehrgitterStruktur.prolongationen`."
    ): (
        "The coarse level no longer holds its unmasked prolongation; the masked ones are in "
        "`MehrgitterStruktur.prolongationen`."
    ),
    (
        "Eine Last greift an einem losen Teil an, das an keinem Lager und keiner "
        "Feder hängt. Das Gleichungssystem wäre dort singulär; meist ist der "
        "Entwurfsraum durch eine leere Zone oder die Lager getrennt."
    ): (
        "A load acts on a loose part that is attached to no fixture and no "
        "spring. The system of equations would be singular there; usually the "
        "design space is separated by an empty zone or the fixtures."
    ),
    (
        "Eine Last greift an einem Knoten ohne Material an: Alle Elemente um ihn "
        "sind leer. Prüfe die Lastfläche und die leeren Zonen."
    ): (
        "A load acts on a node without material: all elements around it are "
        "empty. Check the load face and the empty zones."
    ),
    (
        "Es greifen Kräfte an gesperrten Freiheitsgraden an. Dort laufen sie "
        "unmittelbar ins Lager und bleiben wirkungslos."
    ): (
        "Forces act on fixed degrees of freedom. There they go directly into the "
        "fixture and have no effect."
    ),
    "Die gesperrten Freiheitsgrade müssen eine eindimensionale Liste ganzer Zahlen sein.": (
        "The fixed degrees of freedom must be a one-dimensional list of integers."
    ),
    (
        "Der Zusammenbau mit Lagern braucht mindestens einen gesperrten "
        "Freiheitsgrad; die Liste ist leer."
    ): ("Assembly with fixtures needs at least one fixed degree of freedom; the list is empty."),
    "Die gesperrten Freiheitsgrade müssen streng aufsteigend sortiert sein (ohne Doppelte).": (
        "The fixed degrees of freedom must be sorted strictly ascending (without duplicates)."
    ),
    "Die Maske hat kein aktives Element; das FE-System wäre leer.": (
        "The mask has no active element; the FE system would be empty."
    ),
    "Die Blockgrößen müssen mindestens 1 sein.": "The block sizes must be at least 1.",
    "Die Zuordnung der Freiheitsgrade hat nicht die Form 3·Knoten + Richtung je Elementknoten.": (
        "The mapping of the degrees of freedom does not have the form 3·node + "
        "direction per element node."
    ),
    (
        "Die Zuordnung der Freiheitsgrade verbindet Knoten, die nicht benachbart "
        "sind; sie passt nicht zum Gitter."
    ): (
        "The mapping of the degrees of freedom connects nodes that are not "
        "neighbours; it does not fit the grid."
    ),
    # analyse, material, design, Kommandozeile und Einzeldateien (27.11.2026)
    "Die Schnellanalyse braucht mindestens zwei Reduktionen für die Kurve.": (
        "The quick analysis needs at least two reductions for the curve."
    ),
    "Die Reduktionen der Kurzläufe dürfen sich nicht wiederholen.": (
        "The reductions of the short runs must not repeat."
    ),
    "Sicherheitsfaktor [–]": "Safety factor [–]",
    "größte Gewichtsreduktion in %": "largest weight reduction in %",
    "Maximale Gewichtsreduktion (%)": "Maximum weight reduction (%)",
    "Schnellanalyse zur Gewichtsreduktion": "Weight reduction estimate",
    "Untergrenze": "Lower bound",
    "Gestrichelt ist die höchste untersuchte Reduktion mit tragfähigem Entwurf.": (
        "Dashes mark the highest reduction for which a load-bearing design was found."
    ),
    "geschätzte Grenze": "estimated limit",
    "konservativ: kein Druckbonus, Schub am unteren Rand": (
        "conservative assumptions: compressive strength set equal to tensile "
        "strength, low shear strength"
    ),
    "konservativ wie PLA; nur vier Einträge": "conservative like PLA; only four entries",
    "konservativ wie ABS; nur vier Einträge": "conservative like ABS; only four entries",
    "konservativ wie PLA": "conservative like PLA",
    (
        "Annahme: nur zwei Nylons mit Z-Werten in der Datenbank; Werte hängen "
        "stark an Feuchte und Trocknung"
    ): (
        "Assumption: only two nylons with Z values in the database; values "
        "depend strongly on moisture and drying"
    ),
    (
        "Nicht gemessen, als Annahme geschätzt: nu12 = nu13 nach dem Modul "
        "(DuPont: 0,40 unter 1500 MPa, sonst 0,35), G13 nach Huber aus E1, E3 "
        "und nu13 (Scapin et al. 2021), Xc = Xt und Zc = Zt (Druck gleich Zug, "
        "nicht als konservativ belegt), S = 0,5 * Zt (Ticona, Spritzguss). "
        "Entwurfsrechnung mit angenommenen Werten, kein messtechnisch "
        "abgesicherter Festigkeitsnachweis."
    ): (
        "Not measured, estimated as an assumption: nu12 = nu13 by modulus "
        "(DuPont: 0.40 below 1500 MPa, otherwise 0.35), G13 by Huber from E1, E3 "
        "and nu13 (Scapin et al. 2021), Xc = Xt and Zc = Zt (compression equal "
        "to tension, not shown to be conservative), S = 0.5 * Zt (Ticona, "
        "injection moulding). Design calculation with assumed values, not a "
        "strength verification backed by measurement."
    ),
    "Der Filterkern ist leer.": "The filter kernel is empty.",
    "Die Umkehrung ist nur für Werte zwischen 0 und 1 definiert.": (
        "The inverse is only defined for values between 0 and 1."
    ),
    "Eine Entwurfskette braucht mindestens eine Stufe.": "A design chain needs at least one stage.",
    (
        "Vor `backward` muss `forward` gelaufen sein -- die Ableitung gilt an "
        "der Stelle, an der vorwärts ausgewertet wurde."
    ): (
        "`forward` must have run before `backward` -- the derivative applies at "
        "the point where the forward evaluation took place."
    ),
    (
        "Vor `backward_many` muss `forward` gelaufen sein -- die Ableitung gilt "
        "an der Stelle, an der vorwärts ausgewertet wurde."
    ): (
        "`forward` must have run before `backward_many` -- the derivative "
        "applies at the point where the forward evaluation took place."
    ),
    "Es ist noch kein `forward` gelaufen.": "No `forward` has run yet.",
    "Die Entwurfsvariablen der Ableitung": "The design variables of the derivative",
    "stimmt mit dem Bibliothekseintrag überein": "matches the library entry",
    "fehlt in der Bibliothek": "missing in the library",
    "\nGerechnet wurde nichts -- dafür ist 'rechne' da.": (
        "\nNothing was calculated -- that is what 'rechne' is for."
    ),
    "Entwurf zerfällt": "design falls apart",
    "\n  Größte Reduktion je Sicherheitsfaktor:": "\n  Largest reduction per safety factor:",
    "Topologieoptimierung für FDM-Bauteile und isotrope Werkstoffe.": (
        "Topology optimisation for FDM parts and isotropic materials."
    ),
    (
        "Konfigurationsdatei (.yaml) oder Projektdatei (.sopt)"
    ): "configuration file (.yaml) or project file (.sopt)",
    "Name der Bauteillage aus der Konfiguration; ohne Angabe gilt 'richtung_wahl'": (
        "name of the part orientation from the configuration; without it 'richtung_wahl' applies"
    ),
    "Konfiguration und Aufbau prüfen, ohne zu rechnen": (
        "check configuration and setup without calculating"
    ),
    "Druckausrichtungen vergleichen und eine Ausrichtung empfehlen": (
        "compare build orientations and recommend one"
    ),
    "das Ergebnis eines Laufs als STEP schreiben (exakte Zonen und Außenflächen)": (
        "write the result of a run as STEP (exact zones and outer faces)"
    ),
    "der Ordner eines abgeschlossenen Laufs": "the folder of a completed run",
    "die STEP-Datei; ohne Angabe 'ergebnis.step' im Ergebnisordner": (
        "the STEP file; without it 'ergebnis.step' in the result folder"
    ),
    "Dreiecke in einer Ebene nicht zu einer CAD-Fläche zusammenfassen": (
        "do not merge triangles in a plane into one CAD face"
    ),
    "eine Konfiguration als Projektdatei (.sopt) speichern: Bauteil und Werte eingebettet": (
        "save a configuration as a project file (.sopt): part and values embedded"
    ),
    "YAML-Konfiguration für das neue Projekt": "YAML configuration for the new project",
    "die Projektdatei (.sopt)": "the project file (.sopt)",
    "Projektname; ohne Angabe der Dateiname": "project name; without it the file name",
    (
        "maximale Iterationszahl für Läufe dieses Projekts"
    ): "maximum number of iterations for runs in this project",
    "Nachweis am fertigen Netz überspringen": "skip verification on the final mesh",
    "Spannung am Netz des Originalbauteils berechnen": (
        "calculate stress on the mesh of the original part"
    ),
    "Spannungsberechnung am Originalbauteil überspringen (Voreinstellung)": (
        "skip the stress calculation on the original part (default)"
    ),
    (
        "im Fenster nach einem Lauf, dessen Festigkeit nicht hält, nicht nach einer geringeren "
        "Gewichtsreduktion fragen"
    ): "in the window, do not ask for a lower weight reduction after a run whose strength fails",
    "Inhalt einer Projektdatei und Vergleich mit den Bibliotheken": (
        "contents of a project file and comparison with the libraries"
    ),
    "die Läufe eines Projekts auflisten": "list the runs of a project",
    "Projekt (und Ergebnisse) in ein ZIP zum Weitergeben packen": (
        "pack project (and results) into a ZIP for passing on"
    ),
    "das Archiv (.zip)": "the archive (.zip)",
    "nur die Projektdatei, ohne Ergebnisse": "only the project file, without results",
    "Schätzen, bis zu welcher Gewichtsreduktion das Teil hält (Kurzläufe, Minuten)": (
        "estimate up to which weight reduction the part holds (short runs, minutes)"
    ),
    "das Diagramm (größte Reduktion je Sicherheitsfaktor) als PNG schreiben": (
        "write the chart (largest reduction per safety factor) as PNG"
    ),
    "grafische Oberfläche öffnen": "open the graphical user interface",
    "Projekt- oder Konfigurationsdatei beim Start öffnen": (
        "project or configuration file to open at startup"
    ),
    "Doppelklick auf eine .sopt öffnet das Projekt (Windows, nur dieses Benutzerkonto)": (
        "double-clicking a .sopt opens the project (Windows, only this user account)"
    ),
    "Dateizuordnung entfernen": "remove the file association",
    "aktuelle Dateizuordnung anzeigen": ("show the current file association"),
    (
        "Optimierung ausführen und Ergebnisbericht erstellen"
    ): "run the optimisation and generate the results report",
    "Ordner für die Ergebnisse; ohne Angabe 'ergebnis' neben der Konfiguration": (
        "folder for the results; without it 'ergebnis' next to the configuration"
    ),
    "Obergrenze der Iterationen statt der Voreinstellung": (
        "upper limit of the iterations instead of the default"
    ),
    "keine Zeile je Iteration ausgeben": "do not print a line per iteration",
    (
        "den unabhängigen Nachweis am fertigen Netz überspringen (spart "
        "Vernetzen und eine zweite FE-Rechnung)"
    ): (
        "skip the independent verification on the finished mesh (saves meshing "
        "and a second FE calculation)"
    ),
    (
        "die Spannung am Original (zweite Rechnung am Netz, nur für die Ansicht) "
        "mitrechnen; kostet mehr Zeit als der Nachweis selbst (am Wandwinkel 13 "
        "gegen 5 Minuten)"
    ): (
        "also calculate the stress on the original (second calculation on the "
        "mesh, only for the view); takes more time than the verification itself "
        "(13 against 5 minutes on the wall bracket)"
    ),
    (
        "die Spannung am Original nicht rechnen (gilt ohnehin; im Projekt "
        "überstimmt der Schalter die Einstellung 'original_spannung')"
    ): (
        "do not calculate the stress on the original (applies anyway; in the "
        "project the switch overrides the setting 'original_spannung')"
    ),
    (
        "bei überschrittener Festigkeit keine geringere Reduktion vorschlagen "
        "(spart bis zu drei weitere Läufe)"
    ): (
        "do not suggest a smaller reduction when the strength is exceeded (saves "
        "up to three further runs)"
    ),
    "einen vorhandenen Lauf im Zielordner überschreiben (sonst bricht der Lauf ab)": (
        "overwrite an existing run in the target folder (otherwise the run stops)"
    ),
    "FDM: ohne Stützen, möglichst wenig Stützen oder unbeschränkter Stützbedarf": (
        "FDM: without supports, as few supports as possible or unrestricted support need"
    ),
    "trotz zu wenig freiem Speicher rechnen (der Rechner lagert dann aus)": (
        "calculate despite too little free memory (the computer then swaps to disk)"
    ),
    "einen abgebrochenen Lauf aus dem Checkpoint fortsetzen": (
        "continue an interrupted run from the checkpoint"
    ),
    "Ordner mit dem Checkpoint; ohne Angabe 'ergebnis' neben der Konfiguration": (
        "folder with the checkpoint; without it 'ergebnis' next to the configuration"
    ),
    "maximale Gesamtzahl der Iterationen einschließlich bereits abgeschlossener Iterationen": (
        "maximum total number of iterations, including completed iterations"
    ),
    "denselben Stützmodus wie beim Start angeben, wenn dort der Schalter benutzt wurde": (
        "give the same support mode as at the start if the switch was used there"
    ),
    "  Es gibt noch keinen Lauf.": "  There is no run yet.",
    (
        "Die Oberfläche braucht PySide6 und pyvistaqt. Nachinstallieren mit pip "
        'install -e ".[gui]" -- die übrigen Befehle laufen ohne.'
    ): (
        "The user interface needs PySide6 and pyvistaqt. Install them with pip "
        'install -e ".[gui]" -- the other commands run without them.'
    ),
    "Ein Schritt braucht einen Namen; er ist der Schlüssel in der Datei.": (
        "A step needs a name; it is the key in the file."
    ),
    "Ein Urteil ohne Schritte sagt nichts; das wäre keine Auskunft.": (
        "A verdict without steps says nothing; that would be no information."
    ),
    "Diese Prüfungen fehlen, das Urteil ist damit unvollständig:\n": (
        "These checks are missing, the verdict is therefore incomplete:\n"
    ),
    "Das Bauteil ist beanstandet:\n": "The part has findings:\n",
    "das optimierte Netz": "the optimised mesh",
    "die Angaben zum Export": "the export data",
    "Die Dateizuordnung gibt es nur unter Windows.": (
        "The file association only exists under Windows."
    ),
    # Werte, die in Sätzen landen (27.11.2026)
    "konvergiert": "converged",
    "iterationsgrenze": "iteration limit",
    "Warnung:": "Warning:",
    "Fertig": "Done",
    # Nachtrag aus dem Protokoll (27.11.2026)
    "iterativ": "iterative",
    "direkt": "direct",
    # Feldglättung (28.11.2026)
    "Glättung des Dichtefelds": "Smoothing of the density field",
    # Feldglättung, Auflage (28.11.2026)
    "Auflageband der Feldglättung": "Bed band of the field smoothing",
    (
        "AUFLAGE_BAND: Die unterste Materialschicht bleibt ungeglättet, darüber "
        "wird die Glättung über so viele Filterbreiten eingeblendet; sonst hebt "
        "sich die Auflage vom Bett und die ersten Schichten werden Überhang [A]"
    ): (
        "AUFLAGE_BAND: The lowest material layer stays unsmoothed; above it the "
        "smoothing is blended in over this many filter widths; otherwise the "
        "contact face lifts off the bed and the first layers become overhang [A]"
    ),
    # Rundung einstellbar (28.11.2026)
    (
        "Wie stark das Bauteil vor dem Netz gerundet wird. Mehr Rundung wirkt "
        "organischer, kann aber kleine Überhänge an Kanten erzeugen. "
        "Voreinstellung 1,5 Voxelkanten."
    ): (
        "How strongly the part is rounded before the mesh. More rounding looks "
        "more organic but can create small overhangs at edges. Default 1.5 voxel edges."
    ),
    "aus (Netz direkt aus den Voxeln)": "off (mesh straight from the voxels)",
    (
        "FELDGLAETTUNG_VOXEL: Vor der Isofläche wird das Dichtefeld geglättet; "
        "das rundet Stufen und Übergänge. Die Schwelle trifft danach weiter das "
        "Zielvolumen; Bohrungen und geschützte Zonen kommen exakt aus dem CAD. "
        "Einstellbar (experte.feldglaettung_voxel); die Voreinstellung ist nach "
        "Bildern gewählt, nicht gemessen [A]"
    ): (
        "FELDGLAETTUNG_VOXEL: Before the isosurface the density field is "
        "smoothed; this rounds steps and transitions. The threshold still meets "
        "the target volume afterwards; holes and protected regions come exactly "
        "from the CAD. Adjustable (experte.feldglaettung_voxel); the default is "
        "chosen from pictures, not measured [A]"
    ),
    "Örtliche Schwelle der Feldglättung": "Local threshold of the field smoothing",
    (
        "ORTSSCHWELLE_AB_VOXEL: Bei stärkerer Glättung wandert die Schwelle örtlich mit, damit "
        "die Oberfläche im Mittel liegen bleibt; sonst fallen dünne Arme unter die "
        "Schwelle und verschwinden"
    ): (
        "ORTSSCHWELLE_AB_VOXEL: With stronger smoothing the threshold adapts locally so that "
        "the surface stays in place on average; otherwise thin arms fall below the threshold "
        "and disappear"
    ),
    "Rundung": "Rounding",
    "Feldglättung": "Field smoothing",
    # Neu fertigstellen (28.11.2026)
    (
        "Dieser Lauf trägt keinen gespeicherten Entwurf (Läufe von vor dem "
        "28.11.2026). Er lässt sich nur neu rechnen."
    ): (
        "This run carries no saved design (runs from before 28.11.2026). It can "
        "only be recalculated."
    ),
    (
        "Macht aus dem gezeigten Lauf einen neuen mit der eingestellten Rundung "
        "und Glättung, ohne neu zu optimieren: Netz, Prüfungen und Bericht "
        "werden neu erstellt."
    ): (
        "Makes a new run from the shown run with the set rounding and smoothing, "
        "without optimising again: mesh, checks and report are created anew."
    ),
    (
        "Der Arbeitsspeicher reichte für den Nachweis am Netz nicht. Schließe andere Programme "
        "und stelle den Lauf neu fertig; die Optimierung bleibt erhalten."
    ): (
        "There was not enough memory for the verification on the mesh. Close other programs and "
        "finish the run again; the optimisation is kept."
    ),
    "Neu fertigstellen": "Finish again",
    "Zum Abschließen eines fertigen Laufs fehlt sein Entwurf (Startentwurf x).": (
        "To finish a completed run, its design (start design x) is missing."
    ),
    "Fortsetzen und neu fertigstellen gehen nicht zugleich.": (
        "Continuing and finishing again cannot be done at the same time."
    ),
    "Neu fertiggestellt aus": "Finished again from",
    # b1n erst drucken (28.11.2026)
    ", erodiert nach dem Druck": ", eroded after printing",
    (
        "b1n_gedruckt_erodieren: Der mittlere Entwurf geht durch den "
        "Überhangfilter, das gedruckte Teil dann durch Dichtefilter und "
        "erodierende Projektion. So prüft die Erosion die Mindestdicke des "
        "gedruckten Teils; erodiert und danach gefiltert riss am Fontblock der "
        "Lastweg (Kaskade über die Schichten) und b1n schaltete nie ein"
    ): (
        "b1n_gedruckt_erodieren: The intermediate design passes through the "
        "overhang filter, the printed part then through density filter and "
        "eroding projection. So the erosion checks the minimum thickness of the "
        "printed part; eroded and then filtered, the load path broke on the "
        "Fontblock (cascade across the layers) and b1n never switched on"
    ),
    "Erodierter Entwurf": "Eroded design",
    "gedrucktes Teil erodiert": "printed part eroded",
    "erodiert, dann gefiltert": "eroded, then filtered",
    "beta nach der Umschaltung": "beta after the switch",
    (
        "Nach der Umschaltung springt beta zur nächsten Stufe des Plans, sobald die "
        "laufende steht; vorher gilt der feste Plan. Schwellen angenommen [A]"
    ): (
        "After the switch, beta jumps to the next step of the schedule as soon as the current "
        "one has settled; before that the fixed schedule applies. Thresholds assumed [A]"
    ),
    # b1n erst drucken, Prüfansicht (28.11.2026)
    (
        "ob b1n das gedruckte Teil erodiert (erst Überhangfilter, dann Erosion); "
        "sonst erodiert und danach gefiltert, was am Fontblock den Lastweg riss"
    ): (
        "whether b1n erodes the printed part (overhang filter first, then "
        "erosion); otherwise eroded and then filtered, which broke the load path "
        "on the Fontblock"
    ),
    # Bolzenlager (12.12.2026)
    "Unerwartete Nummerierung der Freiheitsgrade: je Punkt x, y, z hintereinander erwartet.": (
        "Unexpected numbering of the degrees of freedom: x, y, z per point in a row expected."
    ),
    (
        "Drehung des Quaders um seine Dickenrichtung, gemessen von der CAD-x-Achse (steht die "
        "Dicke in x: von der y-Achse). 0 stellt ihn gerade; Mitte, Kanten und Dicke bleiben."
    ): (
        "Rotation of the box about its thickness direction, measured from the CAD x axis (if "
        "the thickness points along x: from the y axis). 0 makes it straight; centre, edges and "
        "thickness stay."
    ),
    (
        "Der Vorrat des iterativen Lösers passt nicht zu diesem Aufruf: Die "
        "Reaktionspunkte haben sich geändert."
    ): (
        "The stored setup of the iterative solver does not fit this call: the reaction "
        "points have changed."
    ),
    (
        "Der Vorrat des iterativen Lösers passt nicht zu diesem Aufruf: Die Sperren "
        "haben sich geändert. Der Aufrufer muss ihn vorher leeren."
    ): (
        "The stored setup of the iterative solver does not fit this call: the constraints "
        "have changed. The caller must clear it first."
    ),
    "Ein Punkt des Netzes ist zugleich in einem Lager und im Bolzenlager.": (
        "A point of the mesh is both in a fixture and in the pin fixture."
    ),
    "Schräge Sperren und ihre Diagonalblöcke gehören zusammen.": (
        "Oblique constraints and their diagonal blocks belong together."
    ),
    "Ein schräg gesperrter Knoten hat einen gesperrten Freiheitsgrad.": (
        "An obliquely constrained node has a fixed degree of freedom."
    ),
    "Ein Knoten des Bolzenlagers hat kein Material; alle Elemente um ihn sind leer.": (
        "A node of the pin fixture has no material; all elements around it are empty."
    ),
    (
        "Eine Feder sitzt an einem schräg gesperrten Knoten (Bolzenlager); ein Knoten ist "
        "gefedert oder gesperrt, nicht beides."
    ): (
        "A spring sits on an obliquely constrained node (pin fixture); a node is sprung or "
        "fixed, not both."
    ),
    (
        "Es greifen Kräfte am Bolzenlager in gesperrter Richtung an. Dort laufen sie unmittelbar "
        "in den Bolzen und bleiben wirkungslos."
    ): (
        "Forces act on the pin fixture in a fixed direction. There they go straight into the "
        "pin and have no effect."
    ),
    "Die Achse des Bolzenlagers hat die Länge null.": (
        "The axis of the pin fixture has zero length."
    ),
    (
        "Ein Knoten des Bolzenlagers liegt auf der Achse der Bohrung; dort gibt es keine radiale "
        "Richtung. Die Auswahl muss die Wand der Bohrung treffen."
    ): (
        "A node of the pin fixture lies on the axis of the hole; there is no radial "
        "direction there. The selection must hit the wall of the hole."
    ),
    "Ein Knoten hat zwei schräge Sperren; sie gehören in einen Projektor.": (
        "A node has two oblique constraints; they belong in one projector."
    ),
    (
        "Ein Knoten ist zugleich in einem Lager und schräg gesperrt (Bolzenlager); ein Knoten "
        "gehört zu einem von beiden."
    ): (
        "A node is both in a fixture and obliquely constrained (pin fixture); a node belongs "
        "to one of them."
    ),
    "Ein schräg gesperrter Knoten hat keine Steifigkeit.": (
        "An obliquely constrained node has no stiffness."
    ),
    "Eine schräge Sperre hat einen nicht endlichen Wert.": (
        "An oblique constraint has a non-finite value."
    ),
    (
        "Eine schräge Sperre ist kein Projektor (symmetrisch und Q Q = Q); sie muss aus "
        "Einheitsrichtungen e e^T gebildet sein, die senkrecht aufeinander stehen."
    ): (
        "An oblique constraint is not a projector (symmetric and Q Q = Q); it must be built "
        "from unit directions e e^T that are perpendicular to each other."
    ),
    "Eine schräge Sperre sperrt keine Richtung.": "An oblique constraint fixes no direction.",
    "entlang der Richtung": "along the direction",
    "um die Achse": "about the axis",
    "Die Knoten des Bolzenkontakts müssen aufsteigend und einzeln sein.": (
        "The nodes of the pin contact must be ascending and unique."
    ),
    "Die radiale Richtung ist im Projektor des Knotens nicht gesperrt.": (
        "The radial direction is not fixed in the node's projector."
    ),
    "Die radiale Richtung ist je Knoten ein Einheitsvektor oder null.": (
        "The radial direction must be a unit vector or zero for each node."
    ),
    (
        "Der Bolzenkontakt passt nicht zu den schrägen Sperren: Er braucht dieselben Knoten mit "
        "denselben Projektoren."
    ): (
        "The pin contact does not match the oblique constraints: it needs the same nodes with"
        " the same projectors."
    ),
    (
        "Die neuen schrägen Sperren liegen an Knoten, die dieser Operator nicht schräg sperrt; "
        "nur eine Teilmenge ist erlaubt."
    ): (
        "The new oblique constraints lie at nodes that this operator does not constrain "
        "obliquely; only a subset is allowed."
    ),
    "Ohne Lager, Feder und anliegenden Bolzen ist die Steifigkeitsmatrix singulär.": (
        "Without fixtures, springs and a pin in contact, the stiffness matrix is singular."
    ),
    "Mit einem Operator je Lastfall müssen die Lösungen angegeben sein.": (
        "With one operator per load case, the solutions must be given."
    ),
    "Die Freiheitsgrade eines Knotens liegen nicht hintereinander (x, y, z).": (
        "The degrees of freedom of a node are not consecutive (x, y, z)."
    ),
    "Die Werkstoffachsen müssen orthonormal sein.": ("The material axes must be orthonormal."),
    "Ein Kontaktknoten gehört zu keinem Element.": (
        "A contact node does not belong to any element."
    ),
    "Schwer- und Fliehkraft brauchen die Dichte des Modells.": (
        "Gravity and centrifugal force need the density of the model."
    ),
    (
        "Bricht die laufende Optimierung ab und behält das leichteste Ergebnis, das bisher "
        "gehalten hat. Läuft gerade der Nachweis, wird er noch fertig."
    ): (
        "Stops the current optimisation and keeps the lightest result that has held so far. If "
        "the verification is running, it is completed first."
    ),
    "Das leichteste Ergebnis wird gezeigt.": "The lightest result is shown.",
    "Die Suche wird beendet ...": "Ending the search ...",
    "Die Verformung des voll gefüllten Bauteils wird gerechnet ...": (
        "Calculating the deformation of the completely filled part ..."
    ),
    "Gewichtsreduktion festlegen": "Set the weight reduction",
    "So leicht wie möglich": "As light as possible",
    "Ziel": "Goal",
    "Suche beenden": "End search",
    "So leicht wie möglich: {n} %, Ergebnis": "As light as possible: {n} %, result",
    "Suche: {n} %, hält": "Search: {n} %, holds",
    "Suche: {n} %, hält nicht": "Search: {n} %, does not hold",
    "So leicht wie möglich: Runde {n} von höchstens {max} rechnet ...": (
        "As light as possible: calculating round {n} of at most {max} ..."
    ),
    "Trage ein, wie weit sich die belasteten Flächen höchstens verschieben dürfen.": (
        "Enter how far the loaded faces may move at most."
    ),
    "Eingehalten wird Sicherheitsfaktor {faktor} (links unter „Material“).": (
        "Safety factor {faktor} is kept (on the left under “Material”)."
    ),
    (
        "Gerechnet wird mit Sicherheitsfaktor {faktor}. Der geänderte Wert {neu} gilt erst "
        "nach „Profil speichern“ (links unter „Material“)."
    ): (
        "The calculation uses safety factor {faktor}. The changed value {neu} only applies after "
        "“Save profile” (on the left under “Material”)."
    ),
    "Voll gefüllt verformt sich das Bauteil um etwa {laenge}. Deine Grenze muss darüber liegen.": (
        "Completely filled, the part deforms by about {laenge}. Your limit must be above that."
    ),
    (
        "Voll gefüllt verformt sich das Bauteil schon um etwa {laenge}. Deine Grenze ist damit "
        "wahrscheinlich nicht erreichbar."
    ): (
        "Even completely filled, the part deforms by about {laenge}. Your limit is therefore "
        "probably out of reach."
    ),
    (
        "„So leicht wie möglich“: Das Programm sucht die größte Gewichtsreduktion, bei der das "
        "Bauteil die Festigkeit mit Sicherheitsfaktor und deine Verformungsgrenze einhält. "
        "Dafür rechnet es bis zu vier ganze Läufe hintereinander, das dauert entsprechend "
        "länger. Jede Runde bleibt als eigener Lauf erhalten."
    ): (
        "“As light as possible”: The program searches for the largest weight reduction at "
        "which the part meets the strength requirement with the safety factor and your "
        "deformation limit. To do so it calculates up to four complete runs one after the "
        "other, which takes correspondingly longer. Every round is kept as a run of its own."
    ),
    (
        "Das ist mehr Gewichtsreduktion als im letzten Lauf. Das Programm rechnet dann von "
        "vorn, denn ab dem letzten Ergebnis könnte das Bauteil zerfallen."
    ): (
        "This is more weight reduction than in the last run. The program then starts from the "
        "beginning, because continuing from the last result could make the part fall apart."
    ),
    (
        "ab dem Optimiererstand dieses Laufs weiterrechnen, etwa mit der empfohlenen "
        "geringeren Gewichtsreduktion; geändert haben darf sich nur die Reduktion. Mit mehr "
        "Reduktion besser ohne diesen Schalter rechnen: Der Entwurf kann sonst zerfallen"
    ): (
        "continue from the optimiser state of this run, for example with the recommended lower "
        "weight reduction; only the reduction may have changed. With more reduction it is "
        "better to calculate without this switch: the design may otherwise fall apart"
    ),
    (
        "die größte Gewichtsreduktion suchen, die alle Grenzen einhält (höchstens vier ganze "
        "Läufe); braucht 'verformung_mm' im Abschnitt 'ziel' und den Nachweis. Die Reduktion "
        "der Datei wird nicht benutzt; je Runde entsteht ein Unterordner runde_N, im Projekt "
        "ein Lauf"
    ): (
        "search for the largest weight reduction that meets all limits (at most four complete "
        "runs); needs 'verformung_mm' in the section 'ziel' and the verification. The "
        "reduction in the file is not used; each round creates a subfolder runde_N, in a "
        "project a run"
    ),
    (
        "„So leicht wie möglich“ und '--weiter-ab' gehen nicht zusammen: Die Suche wählt "
        "selbst, ab welcher Runde sie weiterrechnet."
    ): (
        "“As light as possible” and '--weiter-ab' cannot be combined: the search itself "
        "chooses the round from which it continues."
    ),
    (
        "Die Auslastung sinkt mit mehr Material kaum. Eine einzelne Stelle bestimmt die "
        "Festigkeit: Schau in der Ansicht „Bruchgefahr“ nach, wo sie liegt, und "
        "verstärke das Bauteil dort oder verteile Last und Lager auf eine größere Fläche."
    ): (
        "The utilisation hardly drops with more material. A single spot governs the strength: "
        "use the view “Failure risk” to see where it is, and reinforce the part there or "
        "spread the load and fixtures over a larger area."
    ),
    "Du hast die Suche beendet.": "You ended the search.",
    (
        "Genauer lässt sich die Grenze nicht eingrenzen, denn die Prüfungen streuen selbst um "
        "einige Prozent."
    ): (
        "The limit cannot be narrowed down further, because the checks themselves scatter by a "
        "few percent."
    ),
    "Deshalb startet die Suche nicht.": "The search therefore does not start.",
    "Nicht rechnen": "Do not run",
    "Es wurde nicht gerechnet.": "Nothing was calculated.",
    "  Hält das Bauteil ohne Gewichtsreduktion?": "  Does the part hold without weight reduction?",
    "  Das prüft eine Rechnung am fertigen Netz ...": (
        "  A calculation on the finished mesh is checking this ..."
    ),
    "Kein Ergebnis hält alle Grenzen ein.": "No result meets all limits.",
    "Das Bauteil hält auch ohne Gewichtsreduktion nicht.": (
        "The part does not hold even without weight reduction."
    ),
    "Das Bauteil ist schon ohne Gewichtsreduktion an der Grenze.": (
        "The part is already at its limit without weight reduction."
    ),
    (
        "Ändern kannst du die Last, den Werkstoff, den Sicherheitsfaktor, die Lager oder das "
        "Bauteil selbst."
    ): (
        "You can change the load, the material, the safety factor, the fixtures or the part itself."
    ),
    "Die Ansicht „Spannung Original“ zeigt, wo die Spannung hoch ist.": (
        "The view “Original stress” shows where the stress is high."
    ),
    "Mehr Gewichtsreduktion ist nicht einstellbar.": "No higher weight reduction can be set.",
    (
        "Weniger Gewichtsreduktion ist nicht einstellbar. Ändere Last, Werkstoff, Lager oder "
        "Entwurfsraum."
    ): (
        "No lower weight reduction can be set. Change the load, material, fixtures or design space."
    ),
    "Die Suche hört nach vier Runden auf.": "The search stops after four rounds.",
    "Die Suche braucht mindestens eine Runde, bevor sie die nächste wählt.": (
        "The search needs at least one round before it chooses the next one."
    ),
    "Für die erste Runde braucht es mindestens einen gültigen Kurzlauf.": (
        "The first round needs at least one valid short run."
    ),
    (
        "„So leicht wie möglich“ braucht den Nachweis am fertigen Netz: Er entscheidet, ob das "
        "Bauteil hält."
    ): (
        "“As light as possible” needs the verification on the finished mesh: it decides "
        "whether the part holds."
    ),
    (
        "„So leicht wie möglich“ braucht eine Verformungsgrenze. Ohne sie nähme die Suche "
        "Material weg, bis das Bauteil zerfällt. Setze „Verformung begrenzen“ und trage ein, "
        "wie weit sich das Bauteil unter Last bewegen darf, oder gib einer Kraft eine eigene "
        "Grenze."
    ): (
        "“As light as possible” needs a deformation limit. Without it, the search would remove "
        "material until the part falls apart. Tick “Limit deformation” and enter how far the "
        "part may move under load, or give a force its own limit."
    ),
    "So leicht wie möglich: Die Schnellanalyse schätzt die erste Gewichtsreduktion ...": (
        "As light as possible: the quick analysis estimates the first weight reduction ..."
    ),
    "In alle Richtungen": "In all directions",
    "In Kraftrichtung": "Along the force",
    "in allen Richtungen": "in all directions",
    "in Kraftrichtung": "along the force",
    "in X-Richtung": "in the X direction",
    "in Y-Richtung": "in the Y direction",
    "in Z-Richtung": "in the Z direction",
    (
        "So weit darf sich diese Fläche unter Last höchstens verschieben, in jedem "
        "Lastfall. Die Optimierung verteilt das Material danach, geprüft wird am fertigen "
        "Bauteil. Ohne Haken gilt „Verformung begrenzen“, wenn es gesetzt ist."
    ): (
        "How far this face may move at most under load, in every load case. The "
        "optimization distributes the material accordingly; the finished part is checked. "
        "Without the tick, “Limit deformation” applies if it is set."
    ),
    (
        "So weit darf sich diese Fläche unter Last höchstens verdrehen oder schief "
        "stellen, um jede Achse. Mehrere Flächen zählen zusammen: bei einem Motor an vier "
        "Bohrungen also, wie schief der Motor steht. 1° sind etwa 1,7 mm auf 100 mm Länge."
    ): (
        "How far this face may rotate or tilt at most under load, about any axis. Several "
        "faces count together: for a motor on four holes, this is how much the motor "
        "tilts. 1° is about 1.7 mm over a length of 100 mm."
    ),
    "Zählt jede Bewegung der Fläche, egal wohin. Das ist die strengste Wahl.": (
        "Counts every movement of the face, no matter where to. This is the strictest choice."
    ),
    (
        "Zählt nur die Bewegung in der Richtung, in die die Kraft wirkt, und nur in den "
        "Lastfällen, in denen sie wirkt."
    ): (
        "Counts only the movement in the direction in which the force acts, and only in "
        "the load cases in which it acts."
    ),
    "Zählt nur die Bewegung entlang dieser Achse (CAD-Koordinaten), vor und zurück.": (
        "Counts only the movement along this axis (CAD coordinates), back and forth."
    ),
    "Die Punkte liegen auf einer Linie oder in einem Punkt; ihre Verdrehung ist nicht messbar.": (
        "The points lie on one line or in one point; their rotation cannot be measured."
    ),
    "Es gibt keine Grenze für Verschiebung oder Verdrehung.": (
        "There is no limit for displacement or rotation."
    ),
    "Winkelbereich": "Angle range",
    "Eine Richtung": "One direction",
    "Gleiche Nummer: wirkt gleichzeitig. Andere Nummer: wirkt allein.": (
        "Same number: acts at the same time. Different number: acts on its own."
    ),
    "Beide Richtungen": "Both directions",
    "Richtung der Kraft": "Direction of the force",
    "Richtung der Last": "Direction of the load",
    "Seite 1": "Side 1",
    "Seite 2": "Side 2",
    "Kraft im Bild drehen": "Rotate force in the view",
    (
        "Zeigt Ringe um den Pfeil im Bild; daran ziehen dreht die Kraft, Fx, Fy und Fz "
        "laufen mit. Der Ring des geschützten Bereichs ist so lange weg."
    ): (
        "Shows rings around the arrow in the view; dragging them rotates the force, and"
        " Fx, Fy and Fz follow. The ring of the protected region is hidden meanwhile."
    ),
    "Wandstärke": "Wall thickness",
    "Bereich drehen": "Rotate region",
    "Erlaubte Verformung": "Allowed deformation",
    "keine Grenze": "no limit",
    "Verschiebung höchstens": "Displacement at most",
    "Verdrehung höchstens": "Rotation at most",
    (
        "Material, das immer stehen bleibt. 0 heißt: kein eigener Bereich."
    ): "Material that always stays. 0 means: no region of its own.",
    (
        "Blick entgegen der Drehachse. Der kräftige Pfeil ist die Richtung, die oben "
        "bei der Kraft steht."
    ): (
        "View against the rotation axis. The bold arrow is the direction entered above "
        "for the force."
    ),
    "eine Richtung": "one direction",
    "Bearbeiten ...": "Edit ...",
    "Offset des geschützten Bereichs, der zu dieser Zeile angelegt wurde.": (
        "Offset of the protected region that was created with this row."
    ),
    (
        "Übernimmt die Tabelle und öffnet das Fenster der gewählten Zeile, dasselbe wie"
        " beim Anlegen. Danach geht die Tabelle wieder auf."
    ): (
        "Applies the table and opens the window of the selected row, the same as when "
        "creating it. The table opens again afterwards."
    ),
    "von": "from",
    "Winkel": "Angle",
    "Bohrung oder Fläche": "Hole or face",
    (
        "Für Kräfte, deren Richtung sich verstellt, zum Beispiel am Gelenk einer Lampe. "
        "Die Richtung oben ist 0°. Voxwerk rechnet Stellungen im Abstand von höchstens "
        "30°, jede als eigenen Lastfall; das Bauteil muss alle aushalten. Mehr Stellungen "
        "brauchen mehr Rechenzeit."
    ): (
        "For forces whose direction can be adjusted, for example at the joint of a lamp. "
        "The direction above is 0°. Voxwerk calculates positions at most 30° apart, each "
        "as its own load case; the part must withstand all of them. More positions take "
        "more computing time."
    ),
    (
        "Winkel ab der eingegebenen Kraftrichtung (0°). Die blassen Pfeile am Bauteil "
        "zeigen die gerechneten Stellungen."
    ): (
        "Angles from the entered force direction (0°). The pale arrows at the part show "
        "the calculated positions."
    ),
    "Dreht um die Achse der Bohrung oder um die Senkrechte der Fläche.": (
        "Rotates about the axis of the hole or the normal of the face."
    ),
    "Dreht um diese Achse (CAD-Koordinaten).": "Rotates about this axis (CAD coordinates).",
    "Die Winkel des Drehbereichs müssen endliche Zahlen sein.": (
        "The angles of the rotation range must be finite numbers."
    ),
}


def sprache() -> str:
    """Das Kürzel der eingestellten Sprache."""
    return _aktuell


@functools.lru_cache(maxsize=1)
def _rueckwaerts_tabelle() -> dict[str, str]:
    # "OK" steht auch im deutschen Fenster; sonst stand auf dem Knopf "in Ordnung" (27.12.2026).
    tabelle: dict[str, str] = {"OK": "OK"}
    for deutsch, englisch in KATALOG.items():
        tabelle.setdefault(englisch, deutsch)  # der erste Eintrag gewinnt
    return tabelle


def urtext_von(text: str) -> str:
    """Der deutsche Urtext zu einem angezeigten Text: ein englischer Katalogtext wird zurück
    übersetzt, alles andere bleibt, wie es ist.

    Gebraucht, wenn ein Bedienteil erst im englischen Fenster entsteht (`Uebersetzer.nachtragen`):
    Sonst merkte er sich den englischen Text als Urtext, und zurück auf Deutsch bliebe er englisch
    (Audit 3.3, 05.12.2026).
    """
    return _rueckwaerts_tabelle().get(text, text)


def fassungen(urtext: str) -> set[str]:
    """Der Urtext und seine Fassung in jeder Sprache: So sieht der Text aus, solange ihn der Code
    nicht selbst neu gesetzt hat."""
    return {urtext, _uebersetze_en(urtext)} if urtext else {urtext}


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
    _uebersetze_en.cache_clear()  # Katalog oder Vorlagen könnten sich geändert haben (Tests)
    _rueckwaerts_tabelle.cache_clear()
    global _KATALOG_OHNE_RAND
    _KATALOG_OHNE_RAND = None


def uebersetze(text: str) -> str:
    """Den Text in der eingestellten Sprache.

    Der Reihe nach: ein fester Eintrag im Katalog; sonst eine Vorlage mit Lücken (`VORLAGEN`, ein
    Satz mit Werten), deren Werte selbst wieder übersetzt werden; sonst bei mehrzeiligem Text jede
    Zeile für sich.

    **Ohne Eintrag bleibt der deutsche Text stehen.** Ein Platzhalter oder
    eine leere Zeichenkette wäre schlimmer: Der Leser sähe dann gar nichts
    statt wenigstens etwas, das er nachschlagen kann.
    """
    if _aktuell == "de" or not text:
        return text
    return _uebersetze_en(text)


@functools.lru_cache(maxsize=20000)
def _uebersetze_en(text: str) -> str:
    """Englisch der Reihe nach: Katalog, Vorlage, Zeilen, Einrückung abgetrennt, Sätze einzeln.

    Die letzten drei Wege kommen vom Protokoll (27.11.2026): Es rückt Meldungen ein, setzt eine
    Kennung davor („- netzpruefung: …“) oder hängt zwei Meldungen als Sätze aneinander. Jeder Weg
    zerlegt in kürzere Stücke, die Rekursion endet also.
    """
    fest = KATALOG.get(text)
    if fest is not None:
        return fest
    ausnahme = _AUSNAHME.match(text)
    if ausnahme is not None:
        # "ValueError: Es fehlt ein Lager." aus den Rechenfäden: Der Name der Ausnahme bleibt, der
        # Satz dahinter wird übersetzt (Audit 3.3, 05.12.2026; vorher blieb alles deutsch).
        return ausnahme.group(1) + _uebersetze_en(ausnahme.group(2))
    rand = _RAND.match(text)
    if rand is not None and rand.group(2) and (rand.group(1) or rand.group(3)):
        # **Erst den Rand abtrennen**, dann suchen: Sonst schluckt eine Vorlage, die mit einer Lücke
        # beginnt („{0} {1} gegen {2}“), eine eingerückte Zeile ganz (Protokoll, 27.11.2026).
        neu = _uebersetze_en(rand.group(2))
        if neu != rand.group(2):
            return rand.group(1) + neu + rand.group(3)
    direkt = _direkt(text)
    if direkt is not None:
        return direkt
    if "\n" in text:
        return "\n".join(_uebersetze_en(z) if z.strip() else z for z in text.split("\n"))
    if "; " in text:
        # Eine Aufzählung ("…: gewölbte Fläche …; Ebene durch …"): jedes Stück für sich (Audit
        # 3.3, 05.12.2026; vorher blieb der ganze Satz deutsch, sobald ein Stück nicht passte).
        stuecke = text.split("; ")
        neu = [_uebersetze_en(s) for s in stuecke]
        if neu != stuecke:
            return "; ".join(neu)
    for rand in (_RAND.match(text), _KLAMMER.match(text)):
        if rand is None:
            continue
        vorn, kern, hinten = rand.groups()
        if kern and (vorn or hinten):
            neu = _uebersetze_en(kern)
            if neu != kern:
                return vorn + neu + hinten
    satzweise = _satzweise(text)
    if satzweise != text:
        return satzweise
    kopf, doppelpunkt, rest = text.partition(": ")
    if doppelpunkt and rest:
        # Ein Kopf mit Doppelpunkt vor kleingeschriebenem Text ("…: gewölbte Fläche …", "…:
        # keine Ordner"): Die Satzgrenze sucht einen Großbuchstaben und fand hier keine (Audit 3.3).
        neuer_kopf = _direkt(kopf + doppelpunkt)
        if neuer_kopf is not None:
            return neuer_kopf + _uebersetze_en(rest)
    # Zuletzt ein Satzpunkt, den die Vorlage nicht kennt; früher zerlegte er Einträge aus mehreren
    # Sätzen, deren letzter Punkt zum Eintrag gehört.
    punkt = _PUNKT.match(text)
    if punkt is not None and punkt.group(2):
        neu = _uebersetze_en(punkt.group(2))
        if neu != punkt.group(2):
            return neu + punkt.group(3)
    return text


def _direkt(text: str) -> str | None:
    """Ein fester Eintrag (auch ohne Leerraum am Rand) oder eine Vorlage, sonst None."""
    fest = KATALOG.get(text)
    if fest is not None:
        return fest
    fest = _katalog_ohne_rand().get(text)
    if fest is not None:
        return fest
    return _nach_vorlage(text)


def _satzweise(text: str) -> str:
    """Sätze einzeln, aber zuerst die längste Folge von Sätzen, die als Ganzes einen Eintrag hat.

    Ein Katalogeintrag kann aus mehreren Sätzen bestehen; Satz für Satz fände er sich nie.
    """
    stuecke = _SATZENDE.split(text)
    if len(stuecke) == 1:
        return text
    saetze, trenner = stuecke[0::2], stuecke[1::2]
    aus: list[str] = []
    i = 0
    while i < len(saetze):
        for j in range(len(saetze), i, -1):
            folge = "".join(
                s + t for s, t in zip(saetze[i:j], [*trenner[i : j - 1], ""], strict=True)
            )
            neu = _direkt(folge) if j - i > 1 else _uebersetze_en(folge)
            if neu is not None and (neu != folge or j - i == 1):
                aus.append(neu)
                if j < len(saetze):
                    aus.append(trenner[j - 1])
                i = j
                break
    return "".join(aus)


_AUSNAHME = re.compile(r"([A-Z]\w*(?:Error|Exception|Warning): )(.+)\Z", re.DOTALL)
"""Ein Ausnahmename vor der Meldung, wie ihn die Rechenfäden schreiben (`Typ: Meldung`)."""

_RAND = re.compile(r"(\s*(?:-\s+[\w.-]+:\s+)?)(.*?)(\s*)\Z", re.DOTALL)
"""Einrückung (samt Aufzählungskennung „- schritt: “) vorn und Leerraum hinten."""

_KLAMMER = re.compile(r"(\s*\()([^()]*)(\)\s*)\Z", re.DOTALL)
"""Ein Wert in Klammern, etwa „ (die Vergröberung hat das Netz geöffnet)“."""

_PUNKT = re.compile(r"()(.*?)(\.\s*)\Z", re.DOTALL)
"""Ein Satzpunkt, den die Vorlage nicht kennt (ein Wert am Satzende, danach der Punkt)."""

_SATZENDE = re.compile(r"((?<=[.!?:;])\s+(?=[A-ZÄÖÜ*„\"'(]))")
"""Grenze zwischen zwei Sätzen; die Klammer behält den Leerraum beim Zerlegen."""

_KATALOG_OHNE_RAND: dict[str, str] | None = None
"""Katalogeinträge mit Leerraum am Rand (etwa „…:\\n“), ohne ihn gesucht."""


def _katalog_ohne_rand() -> dict[str, str]:
    global _KATALOG_OHNE_RAND
    if _KATALOG_OHNE_RAND is None:
        _KATALOG_OHNE_RAND = {k.strip(): v.strip() for k, v in KATALOG.items() if k != k.strip()}
    return _KATALOG_OHNE_RAND


_LUECKE = re.compile(r"{(\d+)}")

VORLAGEN: dict[str, str] = _VORLAGEN_DATEI
"""Deutsche Vorlage mit Lücken auf englische, siehe `sprache_vorlagen.py`."""

_Muster = tuple[int, list[re.Pattern[str]], list[int], str]
"""Länge des festen Textes, Fassungen des Musters, Lückennummern in Reihenfolge, Englisch."""

_VORLAGEN_GEBAUT: dict[str, list[_Muster]] | None = None
"""Die Vorlagen als Muster, nach dem Anfang ihres festen Textes vorsortiert (einmal gebaut)."""

_ANFANG = 4
"""So viele Zeichen des festen Anfangs sortieren vor; kürzere Anfänge zählen mit."""


def _baue_vorlagen() -> dict[str, list[_Muster]]:
    """Jede Vorlage als Muster, dazu ohne Leerraum am Rand.

    Das Protokoll rückt anders ein als die Stelle, die den Satz schreibt; ohne Rand findet die
    Einrückungsregel in `_uebersetze_en` die Vorlage trotzdem.
    """
    paare = dict(VORLAGEN)
    for deutsch, englisch in VORLAGEN.items():
        paare.setdefault(deutsch.strip(), englisch.strip())
    gruppen: dict[str, list[_Muster]] = {}
    for deutsch, englisch in paare.items():
        teile = _LUECKE.split(deutsch)
        nummern = [int(t) for t in teile[1::2]]
        fest = sum(len(t) for t in teile[0::2])
        varianten = [_muster(teile, gierig_vorn=False)]
        if teile[0] == "" and len(teile) > 3:
            varianten.append(_muster(teile, gierig_vorn=True))
        gruppen.setdefault(teile[0][:_ANFANG], []).append((fest, varianten, nummern, englisch))
    return gruppen


def _muster(teile: list[str], *, gierig_vorn: bool) -> re.Pattern[str]:
    """Das Muster einer Vorlage. Lücken sind knapp, außer in zwei Fällen.

    Folgen zwei Lücken ohne Text dazwischen aufeinander („Löser {0}{1}“), reicht die erste bis vor
    das nächste Komma oder die nächste Klammer -- knapp wäre sie leer. Beginnt die Vorlage mit einer
    Lücke, gibt es eine zweite Fassung, in der sie so weit wie möglich reicht: In „{0}, {1}. …“ ist
    {0} oft selbst ein Satz mit Kommas (gefunden an der Speichermeldung, 27.11.2026).
    """
    stuecke = []
    for i, t in enumerate(teile):
        if i % 2 == 0:
            stuecke.append(re.escape(t))
        elif i == 1 and gierig_vorn:
            stuecke.append("(.*)")
        elif i + 2 < len(teile) and teile[i + 1] == "":
            stuecke.append("([^,(]*)")
        else:
            stuecke.append("(.*?)")
    return re.compile("".join(stuecke) + r"\Z", re.DOTALL)


def _setze_ein(englisch: str, werte: dict[int, str]) -> str:
    return _LUECKE.sub(lambda m: werte.get(int(m.group(1)), m.group(0)), englisch)


def _nach_vorlage(text: str) -> str | None:
    """Die Vorlage mit dem längsten festen Text, die passt; ihre Werte selbst übersetzt."""
    global _VORLAGEN_GEBAUT
    if _VORLAGEN_GEBAUT is None:
        _VORLAGEN_GEBAUT = _baue_vorlagen()
        _uebersetze_en.cache_clear()
    anfaenge = dict.fromkeys(text[:k] for k in range(_ANFANG, -1, -1))
    kandidaten = [m for a in anfaenge for m in _VORLAGEN_GEBAUT.get(a, [])]
    kandidaten.sort(key=lambda m: -m[0])
    for _fest, varianten, nummern, englisch in kandidaten:
        bestes: tuple[int, dict[int, str]] | None = None
        for muster in varianten:
            treffer = muster.match(text)
            if treffer is None:
                continue
            werte = dict.fromkeys(range(len(nummern)), "")
            gelungen = 0
            for nummer, wert in zip(nummern, treffer.groups(), strict=True):
                werte[nummer] = _uebersetze_en(wert)
                gelungen += werte[nummer] != wert or not _WORT.search(wert)
            if bestes is None or gelungen > bestes[0]:
                bestes = (gelungen, werte)
        if bestes is not None:
            return _setze_ein(englisch, bestes[1])
    return None


_WORT = re.compile(r"[A-Za-zÄÖÜäöüß]{3,}")
"""Ein Wert mit einem Wort darin sollte übersetzt herauskommen; Zahlen und Namen bleiben ohnehin."""


def vorlage(text: str, **werte: object) -> str:
    """Ein Satz mit eingesetzten Werten, in der eingestellten Sprache.

    Sätze mit Zahlen oder Namen haben keinen festen Text und standen deshalb nie im Katalog (siehe
    oben, „Was hier nicht übersetzt wird“). Mit einer Vorlage schon: Im Katalog steht der Satz mit
    benannten Lücken (`"{n} Elemente"` → `"{n} elements"`), eingesetzt wird erst danach. Die Werte
    kommen fertig formatiert (Dezimalzeichen, Einheit); die Vorlage ordnet nur.

    Raises:
        KeyError: wenn die Vorlage eine Lücke nennt, die nicht übergeben wird -- ein Tippfehler in
            der Übersetzung soll auffallen und nicht still einen halben Satz zeigen.
    """
    return uebersetze(text).format(**werte)
