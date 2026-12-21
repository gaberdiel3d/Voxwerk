# Voxwerk 0.11.0

## Deutsch

**Schneller**
Die Optimierung rechnet auf den meisten Prozessoren deutlich schneller. Gemessen von Knopfdruck bis Ergebnis:
Fontblock von 63 auf 40 Minuten, Halter von 20 auf 17 Minuten. Ältere Prozessoren ohne AVX2 rechnen wie bisher.

**Neu: Jede Last hat ihren eigenen Knopf**
- **Direkte Einwirkungen** wirken auf eine Fläche oder Bohrung: Kraft, Druck, Moment, Torsion.
- **Allgemeine Einwirkungen** wirken auf das ganze Bauteil: Schwerkraft und Fliehkraft. Die Drehachse der Fliehkraft
  übernimmst du aus einer markierten Bohrung.
- Auch das Federlager hat einen eigenen Knopf.
- Druck erscheint im Bild als Pfeil, Moment und Torsion als Drehpfeil, schon beim Eintippen. Beim Druck steht die
  Gesamtkraft daneben.
- Lastfall und gesperrte Lagerrichtungen stellst du direkt im Dialog ein. Ein Klick auf eine vorhandene Last öffnet
  denselben Dialog wieder.
- Neue Einheiten: kN für Kräfte, N·m und lbf·in für Momente.

**Neu: Drehen direkt im Bild**
Beim Festlegen einer Kraft oder eines Offsets erscheinen Ringe, an denen du die Kraft oder den Bereich drehst. Ein
Doppelklick auf den Griff öffnet ein Feld für den genauen Winkel. Die Kraft kannst du auch als Fx, Fy und Fz eingeben.

**Neu: Ergebnis direkt im Slicer oder CAD öffnen**
Im Reiter **Ergebnis** trägst du mit **Programm hinzufügen** deinen Slicer oder dein CAD-Programm ein. Es bekommt
einen Knopf mit seinem Logo, der das Ergebnis direkt darin öffnet, als STL oder STEP. STEP braucht ein Bauteil, das
als STEP geladen wurde, und dauert beim ersten Klick etwas länger.

**Behoben**
- Bei gekippter Bauteillage schlug der Dialog eine falsche Kraftrichtung vor.
- Nach einem Doppelklick ins Bild ließ sich die Ansicht nicht mehr wie gewohnt drehen.
- Ein reines Moment konnte nach dem Übernehmen als Pfeil in zufälliger Richtung erscheinen.
- Druck auf eine ganze Bohrung scheiterte erst beim Übernehmen. Voxwerk erklärt es jetzt beim Anklicken.
- Linux: Voxwerk prüft vor dem Start, ob der Arbeitsspeicher reicht, wie unter Windows.

**Hilf mit: Wie schnell ist dein Prozessor?**
Die Beschleunigung ist erst auf einem Prozessor (AMD Zen 2) gemessen. Der Test dauert wenige Sekunden. Schick uns die
letzte Zeile der Ausgabe ins Forum #meldungen-reports.
- Windows (PowerShell): `& "$env:LOCALAPPDATA\Programs\Voxwerk\umgebung\python.exe" -m voxwerk feinkern-test`
- Linux: `~/.local/share/voxwerk/umgebung/bin/python -m voxwerk feinkern-test`

## English

**Faster**
The optimisation is much faster on most processors. Measured from pressing the button to the result: font block from
63 to 40 minutes, bracket from 20 to 17 minutes. Older processors without AVX2 calculate as before.

**New: every load has its own button**
- **Direct loads** act on a face or hole: force, pressure, moment, torsion.
- **General loads** act on the whole part: gravity and centrifugal force. The axis of rotation of the centrifugal force
  can be taken from a marked hole.
- The spring fixture has its own button as well.
- Pressure is shown as an arrow, moment and torsion as a curved arrow, already while typing. For pressure the total
  force is shown next to it.
- The load case and the locked directions of a fixture are set directly in the dialog. Clicking an existing load opens
  the same dialog again.
- New units: kN for forces, N·m and lbf·in for moments.

**New: rotate directly in the view**
When you define a force or an offset, rings appear that let you rotate the force or the region. Double-click the handle
to type the exact angle. You can also enter the force as Fx, Fy and Fz.

**New: open the result directly in your slicer or CAD**
In the **Result** tab, use **Add program** to add your slicer or CAD program. It gets a button with its logo that opens
the result directly in it, as STL or STEP. STEP needs a part that was loaded as STEP and takes a little longer on the
first click.

**Fixed**
- With a tilted part orientation the dialog suggested a wrong force direction.
- After a double-click in the view, it could no longer be rotated as usual.
- A pure moment could appear as an arrow in a random direction after applying.
- Pressure on a whole hole only failed when applying. Voxwerk now explains it when you click the hole.
- Linux: Voxwerk checks before the start whether there is enough memory, as on Windows.

**Help us: how fast is your processor?**
So far the speed-up has been measured on one processor only (AMD Zen 2). The test takes a few seconds. Please post the
last line of the output in the #meldungen-reports forum.
- Windows (PowerShell): `& "$env:LOCALAPPDATA\Programs\Voxwerk\umgebung\python.exe" -m voxwerk feinkern-test --sprache en`
- Linux: `~/.local/share/voxwerk/umgebung/bin/python -m voxwerk feinkern-test --sprache en`
