# Was andere Programme haben und Voxwerk noch fehlt: Arbeitsplan (30.12.2026)

Auftrag des Nutzers (30.12.2026): die Liste der Reihe nach abarbeiten. Je Punkt gilt: kurzer Vorschlag, Zusage des Nutzers, Tests,
Code, Messung, Durchsicht. Reihenfolge ist mein Vorschlag. Neue Prüfungen nur mit Datenblattwerten.

| Nr. | Punkt | Schon da | Es fehlt | Stand |
|---|---|---|---|---|
| 1 | So leicht wie möglich | Schnellanalyse, Empfehlung nach dem Lauf, Weiterrechnen ab einem Ergebnis | Suche der kleinsten Masse | gebaut, Handtest bestanden (30.12.2026) |
| 2 | Verformungsgrenze je Kraft und Richtung | eine Grenze für alle belasteten Flächen | Verschieben und Verdrehen je Kraft | gebaut, Handtest bestanden (30.12.2026) |
| 2b | Verstellbare Kraft (Wunsch des Nutzers, 30.12.2026) | mehrere Lastfälle von Hand, beide Richtungen | Winkelbereich je Kraft | gebaut, Handtest offen |
| 2c | Schutz um Senkungen, Bohrung verlängern, Kraftpfeile sichtbar (Wunsch des Nutzers, 30.12.2026) | ein Bereich je Fläche | ein gemeinsamer Bereich, Verlängerung | gebaut, Handtest offen |
| 3 | Varianten nacheinander | mehrere Läufe je Projekt | Liste von Reduktionen oder Werkstoffen in einem Auftrag, Vergleichstabelle | vom Nutzer verworfen (31.12.2026) |
| 4 | 3MF für den Slicer | STL, „Öffnen in“ | 3MF mit Drucklage; Einstellungen je Slicer prüfen | übersprungen (Nutzer, 31.12.2026): Bambu Studio meldet laut Forum jede fremde 3MF und übernimmt nur Form und Farbe; Vorteil nur die Dateigröße (2,6 statt 10,4 MB) |
| 5 | Eigenfrequenz in der Optimierung | Prüfung am fertigen Teil | Knopf „Frequenzbereich“: Bereiche, in denen das Bauteil nicht mitschwingen soll | erledigt 31.12.2026 |
| 6 | Symmetrie um eine Achse | halb, viertel, achtel | Drehsymmetrie auf dem Voxelgitter | erledigt 01.01.2027, auch an Teilen ohne Bohrung |
| 7 | Maximale Wandstärke | Mindestdicke | Bedingung für die größte Dicke | übersprungen (Nutzer, 01.01.2027): macht weicher, hilft beim Drucken mit vollem Infill kaum |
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

## Punkt 1: So leicht wie möglich (gebaut 30.12.2026)

**Bedienung.** Beim Ziel gibt es zwei Möglichkeiten: „Gewichtsreduktion festlegen“ (wie heute, bleibt Vorgabe) und „So leicht wie
möglich“. Bei der zweiten zeigt das Fenster vor dem Start, was eingehalten wird (Sicherheitsfaktor, Verformungsgrenze, falls gesetzt) und wie
lange es höchstens dauert.

**Ablauf** (nach der Messung unten geändert: von leicht nach schwer).
1. Startwert aus der Schnellanalyse, am leichten Ende ihrer Spanne.
2. Ganze Optimierung mit dieser Reduktion, dann prüfen: Festigkeit, Verformungsgrenze, ein zusammenhängendes Teil mit allen Lagern und Lasten.
3. Hält es nicht: weniger Reduktion, weiter ab dem letzten Ergebnis. Hält schon der erste Lauf: ein **frischer** Lauf mit mehr Reduktion.
4. Schluss, wenn die Grenze auf 2 Prozentpunkte eingeschachtelt ist, nach höchstens vier Runden [A] oder auf Knopfdruck. Geliefert
   wird das leichteste Ergebnis, das gehalten hat, nie eines, das nicht hält.
5. Der Nachweis am Netz entscheidet, nicht das Voxelmodell.

**Warum nicht direkt im Optimierer.** Die Festigkeitsbedingung ist aus, weil sie bei scharfer Form kaum wirkte (0 bis 5 % weniger Auslastung) und 50 bis 60 % Laufzeit kostete.
Sie als einzige Grenze zu nutzen, wäre unsicher. Die Suche von außen nutzt nur geprüfte Teile.

**Grenzen.** Der Nachweis streut zwischen zwei Vernetzungen um 3 bis 10 %; genauer als 2 Prozentpunkte lohnt sich daher nicht.

**Gemessen (30.12.2026, ganze Läufe mit Nachweis, nacheinander, je ein Lauf).**

| Teil | Reduktion | Weg | Dauer | Nachgiebigkeit am Netz | Auslastung am Netz | Verformung |
|---|---|---|---|---|---|---|
| Halter1 0,7 mm | 60 % | frisch | 345 s | 45,4 N mm | 1,28 | 0,20 mm |
| | 60 % | weiter ab 50 % | 258 s | **58,7 N mm** | 1,15 | 0,35 mm, 3 lose Teile |
| | 50 % | frisch (neben einem anderen Lauf) | 354 s | 43,8 N mm | 1,15 | 0,19 mm |
| | 50 % | weiter ab 60 % | 213 s | 43,8 N mm | 1,27 | 0,20 mm |
| Motorhalter 1 mm | 55 % | frisch | 123 s | 1,28 N mm | 0,30 | 0,43 mm |
| | 55 % | weiter ab 40 % | 112 s | 1,30 N mm | 0,28 | 0,46 mm |
| | 40 % | frisch | 110 s | 1,24 N mm | 0,26 | 0,41 mm |
| | 40 % | weiter ab 55 % | 108 s | 1,20 N mm | 0,31 | 0,36 mm |

- **Material wegnehmen ab einem fertigen Ergebnis ist unbrauchbar** (Halter1 29 % weicher, ein Lager abgerissen). **Material dazugeben geht** (gleich
  gut oder besser). Der Knopf „Weiter mit neuen Werten“ geht mit seiner Empfehlung immer in die gute Richtung; wer dort selbst mehr Reduktion
  einstellt, landet in der schlechten.
- **Die Festigkeit bestimmt die Masse hier kaum.** Halter1 hat am Voxelmodell 0,81 voll, 0,83 bei 50 und bei 60 %; Motorhalter liegt am Netz bei
  0,26 bis 0,31. Ohne Verformungsgrenze liefe die Suche bis zum Zerfall des Teils.
- Zwei Teile, je ein Lauf je Fall [A].

**Suche gemessen (30.12.2026, Verformungsgrenze 0,5 mm, je ein Lauf [A]).** „Nein“ heißt: hielt nicht. Prozent in Klammern: höchste Auslastung.

| Teil, Fassung | Dauer | Runden | Ergebnis |
|---|---|---|---|
| Motorhalter, strenge Laufgrenze, weiter ab dem zu dünnen Entwurf | 11:50 min | 70 nein (463), 41 ja (36), 54 ja (36), 61 ja (46) | 61 % |
| Motorhalter, ohne strenge Laufgrenze, weiter ab dem zu dünnen Entwurf | 11:16 min | 70 nein, 41 ja (80), 48 nein (109), 45 nein (102) | 41 % |
| Motorhalter, ohne strenge Laufgrenze, frisch nach dem zu dünnen Entwurf | 13:56 min | 70 nein (434), 42 ja (96), 49 ja (71), 54 ja (77) | 54 % |
| **Motorhalter, strenge Laufgrenze, frisch (eingebaut)** | 13:43 min | 70 nein (458), 42 ja (28), 56 ja (29), 63 nein (119) | **56 %** |
| Halter1 | 23:19 min | 85 nein (Festigkeit 119), 55 nein (122) | keines; „Auslastung sinkt mit mehr Material kaum“ |

Die erste und die eingebaute Fassung liegen 5 Prozentpunkte auseinander; mit je einem Lauf ist das kein Beleg für die erste. Eingebaut ist die
Fassung, die nie ab einem Entwurf mit bekannter Schwachstelle weiterrechnet und die strenge Laufgrenze behält. Ein Teil der Läufe lief
neben Tests, die Dauern sind deshalb eher zu hoch.

## Punkt 2: Verschieben und Verdrehen je Kraft (gebaut 30.12.2026)

**Bedienung.** Im Fenster einer Kraft oder Punktmasse gibt es im Bereich „Erlaubte Verformung“ zwei Haken: „Verschiebung höchstens“ (mm) mit den Knöpfen „In alle Richtungen“ (Vorgabe),
„In Kraftrichtung“, X, Y, Z, und „Verdrehung höchstens“ (Grad). Ohne Haken ändert sich nichts. „Verformung begrenzen“ gilt weiter für alle Kräfte
ohne eigene Grenze. Der Bericht nennt je Kraft Grenze, Wert und ob sie eingehalten ist. Weggelassen (Nutzer): Grenzen an Lagern und an Flächen ohne Kraft.

**Wirkung in der Optimierung** (Testmodell mit zwei Lastfällen, gleiche Masse, Voxelmodell):

| Grenze, bezogen auf den Wert ohne Grenze | erreicht | eingehalten |
|---|---|---|
| 95 % | 95 % | ja |
| 90 % | 90 % | ja |
| 80 % | 80 % | ja |
| 70 % | 72 % | nein, mehr geht bei dieser Masse nicht |

**Ganze Läufe (1 mm Voxel, je ein Lauf [A]).**

| Teil | Grenze | voll gefüllt (Voxel) | im Lauf | fertiges Netz | Dauer |
|---|---|---|---|---|---|
| Motorhalter, 50 % | ohne | 0,114° | -- | 0,50° | 151 s |
| Motorhalter, 50 % | 0,35° | 0,114° | 0,12° | 0,44° | 189 s (neben einem anderen Lauf) |
| Halter1, 40 % | ohne | 0,512° | -- | 0,59° | 238 s |
| Halter1, 40 % | 0,54° | 0,512° | 0,52° | 0,59° | 291 s |

- **Die Grenze kostet an Halter1 22 % mehr Zeit** (Optimierung 1,7 statt 1,1 min, eine zusätzliche Lösung je Lastfall und Iteration), nacheinander gemessen.
- **An beiden Teilen war im Lauf nichts zu gewinnen:** Sie liegen dort schon fast beim Wert des vollen Teils. Die Verdrehung am fertigen Teil
  kommt am Motorhalter aus der Rundung: Eine der vier Motorbohrungen hängt danach an zu dünnen Streben und kippt allein um 1°, die anderen
  drei um 0,12°. Das Programm meldet das und nennt mehr Material und eine kleinere Rundung.
