# Was andere Programme haben und Voxwerk noch fehlt: Arbeitsplan (30.12.2026)

Auftrag des Nutzers (30.12.2026): die Liste der Reihe nach abarbeiten. Je Punkt gilt: kurzer Vorschlag, Zusage des Nutzers, Tests,
Code, Messung, Durchsicht. Reihenfolge ist mein Vorschlag. Neue Prüfungen nur mit Datenblattwerten.

| Nr. | Punkt | Schon da | Es fehlt | Stand |
|---|---|---|---|---|
| 1 | So leicht wie möglich | Schnellanalyse, Empfehlung nach dem Lauf, Weiterrechnen ab einem Ergebnis | Suche der kleinsten Masse | Vorschlag unten |
| 2 | Verformungsgrenze je Fläche und Richtung | eine Grenze für alle belasteten Flächen | mehrere Grenzen mit Fläche und Richtung | offen |
| 3 | Varianten nacheinander | mehrere Läufe je Projekt | Liste von Reduktionen oder Werkstoffen in einem Auftrag, Vergleichstabelle | offen |
| 4 | 3MF für den Slicer | STL, „Öffnen in“ | 3MF mit Drucklage; Einstellungen je Slicer prüfen | offen |
| 5 | Eigenfrequenz in der Optimierung | Prüfung am fertigen Teil | Bedingung mit Ableitung | offen |
| 6 | Symmetrie um eine Achse | halb, viertel, achtel | Drehsymmetrie auf dem Voxelgitter | offen |
| 7 | Maximale Wandstärke | Mindestdicke | Bedingung für die größte Dicke | offen |
| 8 | Knicken in der Optimierung | Prüfung am fertigen Teil | Bedingung mit Ableitung | offen |
| 9 | Schwerpunkt begrenzen | -- | Bedingung (linear in der Dichte) | offen |
| 10 | Wände und Infill | Teil rechnet als voll | Machbarkeit zuerst: Geht es ohne eigene Messwerte? | offen |
| 11 | Glatte CAD-Flächen | exakte Bohrungen und Ebenen im STEP | Freiformflächen (Stufe C, `v2.md` Punkt 2) | offen |

Reihenfolge: zuerst, was auf Vorhandenem aufbaut (1 bis 4), dann neue Bedingungen im Optimierer (5 bis 9), zuletzt die zwei großen
Umbauten (10, 11).

**Gestrichen: Sperrbereiche** (Nutzer, 30.12.2026). Voxwerk nimmt nur Material weg und hat kein CAD; was frei bleiben soll, schneidet man
vorher im CAD aus. Vorgemerkt für das generative Design (`v3.md` Punkt 1), wo Material frei wächst und Sperrbereiche nötig sind.

**Berichtigung zum Marktvergleich:** Die Festigkeit ist zurzeit **keine** aktive Bedingung der Optimierung
(`FESTIGKEIT_IN_SCHLEIFE = False` seit 19.11.2026). Sie wird am Ergebnis geprüft. Aktiv sind Volumen und Verformungsgrenze.

## Punkt 1: So leicht wie möglich (Vorschlag, nicht gebaut)

**Bedienung.** Beim Ziel gibt es zwei Möglichkeiten: „Gewichtsreduktion festlegen“ (wie heute, bleibt Vorgabe) und „So leicht wie
möglich“. Bei der zweiten zeigt das Fenster vor dem Start, was eingehalten wird (Sicherheitsfaktor, Verformungsgrenze, falls gesetzt) und wie
lange es höchstens dauert.

**Ablauf.**
1. Startwert aus der Schnellanalyse.
2. Ganze Optimierung mit dieser Reduktion, dann Festigkeit und Verformung prüfen.
3. Hält das Teil: mehr Reduktion versuchen. Hält es nicht: weniger. Jede weitere Runde rechnet ab dem letzten Ergebnis weiter.
4. Schluss, wenn die Grenze auf 2 Prozentpunkte eingeschachtelt ist, nach höchstens vier Runden [A] oder auf Knopfdruck. Geliefert
   wird das leichteste Ergebnis, das gehalten hat, nie eines, das nicht hält.
5. Der Nachweis am Netz läuft am Ergebnis. Hält er nicht, folgt eine weitere Runde mit weniger Reduktion innerhalb der vier.

**Warum nicht direkt im Optimierer.** Die Festigkeitsbedingung ist aus, weil sie bei scharfer Form kaum wirkte (0 bis 5 % weniger Auslastung) und 50 bis 60 % Laufzeit kostete.
Sie als einzige Grenze zu nutzen, wäre unsicher. Die Suche von außen nutzt nur geprüfte Teile.

**Grenzen.** Bestimmt eine schlanke Stelle die Festigkeit (Kopfhalter), ändert die Reduktion wenig; die Suche hört dann auf und
sagt es. Der Nachweis streut zwischen zwei Vernetzungen um 3 bis 10 %, genauer als 2 Prozentpunkte lohnt sich daher nicht.

**Zuerst messen (ohne Einbau).** Mit `--weiter-ab` am Wandwinkel und am Motorhalter je drei Runden: Wie lange dauert eine weitere Runde, und
ist das Ergebnis so gut wie ein frischer Lauf mit derselben Reduktion? Ist es mehr als 2 % weicher, rechnet die letzte Runde frisch.
