# Voxwerk 0.12.0

## Deutsch

**Neu: Mehr Antworten zum fertigen Bauteil**
- **Verformung und Lagerkräfte:** Du siehst, wie weit sich das Bauteil unter Last verformt und welche Kraft jedes Lager
  aufnimmt. Die Ansicht **Verformung** zeigt es auf Wunsch vergrößert.
- **Verformung begrenzen:** Gib vor, wie weit sich die belasteten Flächen höchstens verschieben dürfen. Die Optimierung
  richtet sich danach, und das fertige Bauteil wird darauf geprüft.
- **Resonanzfrequenzen berechnen:** zeigt, bei welchen Frequenzen das Bauteil von selbst schwingt, mit Bewegung im Bild.
- **Knicken prüfen:** zeigt, beim Wievielfachen der Last das Bauteil seitlich wegknickt.

**Neu: Lasten für Drohnen, Halter und bewegte Teile**
- **Punktmasse:** Ein Motor oder Akku zählt mit Gewicht und Schwerpunkt, ohne dass du ihn zeichnen musst.
- **Beschleunigung** in g oder m/s², zum Beispiel 10 g bei einer harten Landung.
- **Wirkt in beide Richtungen:** Ein Haken genügt für Lasten, die hin und her wirken. Die Größe zurück ist einstellbar.

**Übersichtlichere Oberfläche**
- Startseite mit den zuletzt benutzten Dateien und den fünf Schritten bis zum Ergebnis.
- Lager wählst du in Worten: **Fest verschraubt**, **Drehbar auf Bolzen**, **Gleitet auf der Fläche** oder
  **Eigene Richtungen**.
- Die Projektübersicht zeigt lesbare Namen mit Werten. Ein Klick öffnet dasselbe Fenster wie beim Festlegen.
- Der Reiter **Ergebnis** beginnt mit Urteil und wichtigsten Werten. Alle Läufe stehen in der Übersicht und lassen sich
  vergleichen und umbenennen.
- Kürzere Befehlsleiste und Zahlenfelder neben den Schiebern.

**Verbessert**
- Streben, die Voxwerk unter frei beginnende Stellen setzt, sind unten dicker (höchstens 5 mm) und oben dünner.
- Mit Schwerkraft, Fliehkraft oder Beschleunigung startet die Optimierung schneller.
- Bei einem unerwarteten Fehler speichert Voxwerk ein Protokoll, das du uns schicken kannst.
- Künftige Updates werden vor der Installation auf Übertragungsfehler geprüft.

**Behoben**
- Bei manchen Bauteilen mit Bohrungen war das fertige Netz undicht, und die Prüfung am fertigen Bauteil fiel aus.
- Dicht über dem Druckbett fehlten manchmal Streben.
- Voxwerk meldete an Bohrungen manchmal eine frei in der Luft beginnende Stelle, obwohl dort Material war.
- Einige Fehlermeldungen erschienen auf Englisch noch deutsch.

**Gut zu wissen**
- Die neuen Prüfungen gelten für kurze Belastung und nehmen starre Lager an. Dauerlast, Ermüdung und Wärme sind nicht
  enthalten. Teste wichtige Teile immer selbst.
- Ältere Läufe haben die neuen Ansichten nicht. Rechne sie dafür neu.

## English

**New: more answers about the finished part**
- **Deformation and fixture forces:** see how far the part deforms under load and how much force each fixture takes. The
  **Deformation** view can show it enlarged.
- **Limit deformation:** set how far the loaded faces may move at most. The optimization takes it into account, and the
  finished part is checked against it.
- **Calculate resonance frequencies:** shows at which frequencies the part vibrates by itself, with the movement in the
  view.
- **Check buckling:** shows at what multiple of the load the part buckles sideways.

**New: loads for drones, brackets and moving parts**
- **Point mass:** a motor or battery counts with its weight and centre of mass, without you having to draw it.
- **Acceleration** in g or m/s², for example 10 g for a hard landing.
- **Acts in both directions:** one checkbox is enough for loads that act back and forth. The size of the reverse load can
  be set.

**Clearer user interface**
- Start page with your recently used files and the five steps to a result.
- Choose fixtures in words: **Bolted tight**, **Rotates on a bolt**, **Slides on the face** or **Custom directions**.
- The project overview shows readable names with values. One click opens the same window you used to define the entry.
- The **Result** tab starts with the verdict and the most important values. All runs are listed in the overview and can be
  compared and renamed.
- Shorter toolbar, and number fields next to the sliders.

**Improved**
- Struts that Voxwerk places under areas starting in mid-air are thicker at the bottom (5 mm at most) and thinner at the
  top.
- With gravity, centrifugal force or acceleration, the optimization starts faster.
- After an unexpected error, Voxwerk saves a log file that you can send us.
- Future updates are checked for transfer errors before they are installed.

**Fixed**
- For some parts with holes the finished mesh was not watertight, and the check of the finished part was skipped.
- Struts were sometimes missing just above the print bed.
- Voxwerk sometimes reported an area starting in mid-air at a hole although there was material.
- Some error messages were still shown in German when the program was set to English.

**Good to know**
- The new checks apply to short-term loads and assume rigid fixtures. Long-term load, fatigue and heat are not included.
  Always test important parts yourself.
- Older runs do not have the new views. Run them again to get them.
