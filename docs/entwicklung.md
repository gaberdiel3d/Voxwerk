# Voxwerk: Entwicklung und Stand (deutsch)

Die englische Startseite für Nutzer ist das [README](../README.md). Diese Seite ist die ausführliche deutsche Dokumentation für die Entwicklung.

3D-Topologieoptimierung (SIMP) für FDM-Bauteile mit anisotropem Material.
Eigenstaendiges Python-Programm, kein CAD-Plugin.

**Verbindliche Quelle ist [docs/konzept.md](konzept.md).**
Die Regeln für den Code stehen in [CONTRIBUTING.md](../CONTRIBUTING.md).

## Stand

**M7 abgeschlossen.** Der Weg von der Konfigurationsdatei bis zum STL und
zum Bericht läuft durch, und es gibt Kommandozeilenbefehle dafür (siehe
"Ein Bauteil rechnen").

Die Festigkeit ist **Teil der Optimierung**: Je Lastfall eine Bedingung aus
der geglätteten P-Norm des Versagensindex, mit adjungierter Lösung und
adaptiver Normierung, und MMA rechnet mit Volumen- und
Festigkeitsbedingungen. Danach der Nachweis am binarisierten Ergebnis mit
niedrigem, mittlerem und hohem Materialwert; er entscheidet. Haelt er nicht,
rechnet das Programm bis zu dreimal mit geringerer Gewichtsreduktion neu und
**schlaegt** die hoechste vor, die haelt -- das Ziel der Konfiguration wird
nie still geändert.

Die Voxel-Festigkeitsprüfung prüft nach der Binarisierung die Lastanbindung.
Liegt ein belasteter Knoten ohne angrenzendes Material, meldet sie den Fall
und bricht diese Prüfung ab, statt die Kraft still zu verändern. Der Nachweis
am fertigen Netz kann trotzdem separat laufen; die Voxelprüfung bleibt offen.
Gespeicherte Schnellanalysen im bisherigen Format werden wegen der zuvor
fehlenden Kontrolle nicht weiterverwendet und müssen neu gerechnet werden.

Gemessen an einem Kragarm mit 11 532 Elementen senkt die Bedingung den
Nachweisindex von 1,036 auf 0,966 -- von "haelt nicht" auf "haelt" -- und
kostet 2,4 Prozent Steifigkeit.

**Die Druckausrichtung schlaegt das Programm vor** (Befehl `ausrichtung`):
Es rechnet die vom Nutzer genannten Richtungen kurz durch -- je eine lineare
Lösung am vollen Bauraum -- und ordnet sie nach dem Versagensindex zwischen
den Schichten. Gewaehlt wird nie eine Richtung, die der Nutzer nicht genannt
hat, und die Konfiguration wird nicht umgeschrieben. An drei Teilen
nachgerechnet traf die Vorhersage dreimal von dreimal; **der Abstand sagt
dabei nichts darüber, wie viel besser das Ergebnis wird**, und die Ausgabe
sagt das dazu.

Was fehlt, fehlt sichtbar. Derselbe Satz steht in der Kommandozeile und wird
am Ende jedes Laufs ausgegeben; ein Test haelt beide Stellen zusammen:

> Der Nachweis am fertigen Netz rechnet mit derselben Festigkeitsformel und
> demselben Werkstoff wie die Optimierung; unabhängig sind nur
> Diskretisierung und Geometrie. Und seine Auswertevorschrift ist **nicht
> geeicht**: Gemessen am Testteil mit fTetWild-Netzen misst die Auslastung
> bei Zonen bis etwa 8 mm den Abfall der Lasteinleitung am Zonenrand; eine
> Zone von 10 statt 6 mm senkt sie um 19 %. An einer Bohrung trifft die
> ausgewertete Spitze die wirkliche auf -1 bis +5 %; zwischen zwei
> Vernetzungen streut die Auslastung um 3 bis 10 %, an einer scharfen Kante
> um etwa ±15 %. Eine Abweichung zum
> Voxelmodell ist damit noch kein Urteil über das Bauteil.

Kein Meilenstein beansprucht diese Arbeit; sie steht als Luecke in
`docs/arbeitsstand.md`, wo auch der genaue Stand gefuehrt wird.

| Spike aus M0 | Stand |
|---|---|
| A Loeser | **gelaufen**: AMG mit Starrkörpermoden gewinnt, 18 s bei 153.600 Elementen |
| C CalculiX und orthotropes Material | **bestanden**, Abweichung 0,0000 % (Grenze 1 %) |
| D Netz | **bestanden**, Netz wasserdicht, Bohrung nach Boolean 6,0042 mm bei 6,000 mm Soll |
| E pyMOTO als Geruest | **bestanden**, feste und leere Zonen gehen, Gradiententest 0/178 ausserhalb der Toleranz |

Messwerte und offene Punkte: [docs/befunde.md](befunde.md).

| Meilenstein | Stand |
|---|---|
| M0 Spikes | **abgeschlossen** |
| M1 isotroper 3D-Kern | **abgeschlossen** |
| M2 Filter, Projektion, Optimierer | **abgeschlossen** |
| M3 Netz und Nachweis | **abgeschlossen** |
| M4 orthotrope Steifigkeit | **abgeschlossen** |
| M5 Ueberhang- und Brueckenfilter | **abgeschlossen** |
| M6 Festigkeit | **abgeschlossen** |
| M7 Druckausrichtung | **abgeschlossen** |
| M8 Oberfläche | im Kern gebaut, Abnahme offen |

Mit M1 läuft der Weg von der Konfigurationsdatei bis zur geloesten
Verschiebung: Geometrie einlesen, ins Druckkoordinatensystem drehen,
voxelisieren, Auswahlobjekte in Zonen, Lager und Lasten uebersetzen, lösen.

Mit M2 kommt die Optimierung dazu: anisotroper Dichtefilter, Heaviside-Projektion
mit Fortsetzung, MMA und OC unter der Volumenbedingung, Protokoll und
Checkpoints. Der Dichtefilter läuft als Faltung statt als Matrix und braucht
damit 28 MB statt 255 MB bei 153.600 Elementen.

Mit M3 wird aus dem Dichtefeld ein druckbares Teil: Schwellenkorrektur
auf das Zielvolumen, Isofläche, Glättung, Boolean mit dem CAD, STL. Die
Masse im Bericht kommt aus dem **fertigen Netz**, wie das Konzept es
verlangt -- vor dem 24.10.2026 stand dort die Masse des Voxelmodells,
und an einem Testlauf lagen die beiden 18,6 Prozent auseinander. Dazu der Nachweis auf einem
Tetraedernetz mit scikit-fem, der die Steifigkeit des fertigen Netzes gegen
das Voxelmodell stellt, die Prüfung des Mindestdurchmessers je Schicht und
der Bericht.

Mit M4 rechnet der Kern mit transversal isotropem Material um die
Druckrichtung, mit M5 kommen der Ueberhangfilter nach Langelaar samt einem
eigenen Brückenterm und die Prüfung am fertigen Netz hinzu. Der Filter ist
gegen den Volltext der Quelle und bitgenau gegen pyMOTO geprueft.

**Kein Gmsh im Produkt.** Gmsh steht unter GPL und passt nicht zu einer permissiven Projektlizenz (das Programm steht unter Apache-2.0, siehe „Lizenz“). Seit
dem 01.11.2026 vernetzt fTetWild (MPL-2.0) den Nachweis, und STEP liest OCP
(`cadquery-ocp-novtk`, OpenCASCADE, Apache-2.0 / LGPL-2.1 mit Ausnahme) --
ohne Rückfall: Fehlt OCP, bricht das STEP-Einlesen mit einer Meldung ab. Ein
Test prüft am Syntaxbaum, dass kein Modul unter `src/` Gmsh einbindet. Die
Spikes vergleichen weiter gegen Gmsh (`spikes/gmsh_adapter.py`); dafür gibt
es das Extra `vergleich` (`pip install -e ".[vergleich]"`), das nicht
ausgeliefert wird.

Arbeitsstand und offene Punkte: [docs/arbeitsstand.md](arbeitsstand.md).

## Ein Bauteil rechnen

Eine Aufgabe steht in einer YAML-Datei; ein Beispiel mit Erklaerungen ist
[examples/beispiel_konfiguration.yaml](../examples/beispiel_konfiguration.yaml).
Danach zwei Befehle:

```powershell
# Konfiguration und Aufbau pruefen, ohne zu rechnen -- Sekunden statt Minuten.
python -m voxwerk pruefe examples/test1_kragarm.yaml

# Den ganzen Weg: rechnen, STL schreiben, Bericht schreiben.
python -m voxwerk rechne examples/test1_kragarm.yaml
```

`pruefe` zeigt Gitter, Zonen, Zielmasse und die Abweichung des Voxelmodells
vom CAD-Volumen. Es faengt Tippfehler, bevor sie Rechenzeit kosten -- und es
rechnet nichts.

`analysiere` schaetzt in ein bis zwei Minuten, bis zu welcher Gewichtsreduktion das Teil
haelt (Kurzlaeufe auf grobem Gitter, ohne Festigkeitsbedingung). Der Sicherheitsfaktor
ist Pflicht und hat keine Voreinstellung:

```powershell
python -m voxwerk analysiere examples/test1_kragarm.yaml --sicherheit 1.5
```

Das Ergebnis ist eine **Schaetzung mit Spanne**, keine Pruefung; die Festigkeitskennwerte
sind angesetzt (Entwurf: `docs/schnellanalyse_entwurf.md`).

`rechne` rechnet den Lauf, erzeugt das Netz, prueft Brücken, Mindestdicke
und Festigkeit und legt im Ordner `ergebnis` neben der Konfiguration ab:
`bericht.html`, `ergebnis.stl`, `dichtefeld.npz`, `status.json`,
`verlauf.jsonl` (waehrend des Laufs geschrieben) und eine Kopie der
Konfiguration. Nuetzliche Schalter:
`--lage NAME` wählt die Bauteillage, `--iterationen N` setzt die Obergrenze,
`--ausgabe ORDNER` das Ziel, `--still` schaltet die Zeile je Iteration ab.

**Der Einstieg ohne Konfigurationsdatei.** In der Oberfläche legt
`Datei → Neu aus 3D-Modell …` aus einem STEP oder STL einen Entwurf an:
Das Teil erscheint in der 3D-Ansicht, Bettfläche und Voxelgröße sind aus
dem Modell abgelesen, Drucker- und Werkstoffwerte stehen in ihren
Feldern. Lager und Kräfte bleiben leer -- sie werden angeklickt, und
eines zu erfinden wäre ein stiller Vorgabewert bei der Angabe, die über
das ganze Ergebnis entscheidet. Bei einem STL fragt das Programm nach
der Längeneinheit; das Format trägt keine.

Markiert wird über das Menü **Markieren** über der Ansicht (Lager,
Kraft, Bettfläche, geschützter Bereich) und einen Klick auf die Fläche.
Was markiert ist, erscheint sofort: Lager blau, Kräfte rot mit Pfeil in
Kraftrichtung, geschützte Bereiche grün. **Gedreht wird mit gedrücktem
Mausrad, verschoben mit der rechten Maustaste**, gezoomt mit dem Rad; die
linke Taste markiert nur (die Belegung ist in den Einstellungen änderbar).
Mit **Strg+Klick** lassen sich mehrere Flächen oder Bohrungen sammeln, dabei
bleibt die Ansicht bedienbar; **Strg loslassen** öffnet das Fenster, das die
Definition (Lager, Kraft, Offset) auf alle gesammelten Stellen legt.
**Ein Klick auf ein vorhandenes Lager, eine Kraft oder einen geschützten Bereich**
(wenn kein Markiermodus an ist) öffnet dasselbe Fenster zum Ändern, mit den
gespeicherten Werten.

**Die Werkstoffprofile bringt das Programm mit.** Eigene gehören nach
`%APPDATA%\voxwerk\materials` (unter Linux und macOS
`~/.config/voxwerk/materials`); ein `materials/` neben der
Konfigurationsdatei gilt nur für dieses Projekt. Bei gleichem Namen
gewinnt der nähere Ordner, und der Bericht nennt, woher das Profil kam.

**Fertig gerechnet ist nicht geprüft.** Der Rückgabewert ist abgestuft:
`0` heißt, alle verlangten Prüfungen sind gelaufen und haben nichts
gefunden; `2` heißt, der Lauf ist fertig, aber am Bauteil ist etwas zu
beanstanden; `3` heißt, der Lauf ist fertig, aber eine verlangte Prüfung
fehlt oder ist gescheitert; `1` ist ein Programmfehler. Je Schritt steht
der Zustand in `status.json` und ganz oben im Bericht. Dateien und
Bericht entstehen in allen Fällen -- nach einem langen Lauf wäre alles
andere die schlechteste Antwort.

**Ein Lauf überschreibt den vorigen nicht.** Liegt im Zielordner schon
ein Ergebnis, bricht `rechne` mit einer Meldung ab; `--ueberschreiben`
erlaubt es ausdrücklich, `--ausgabe` weicht aus. `fortsetze` ist
ausgenommen -- es soll in denselben Ordner schreiben.

**Das STL liegt im Druckkoordinatensystem**, also mit z als Druckrichtung
und dem Bauteil auf dem Bett -- nicht in der Lage der CAD-Datei. Für den
Slicer ist das der nützliche Stand: Das Teil liegt so, wie es gedruckt
werden soll. Wer es zurück ins CAD bringen will, muss die Bauteillage
rückgängig machen; der Bericht nennt sie unter "Bauteillage". Das weicht
bewusst von der Konvention ab, nach der beim Export zurückgedreht wird --
die Abweichung stand bis zum 24.10.2026 nirgends.

**Die Wechselwirkung der Versagensmoden steht als Auskunft dabei.** Das
Kriterium bleibt das Maximum der fünf Moden (so verlangt es das Konzept,
solange keine Messungen vorliegen); der Bericht zeigt daneben, was Querzug
und Zwischenschichtschub **quadratisch überlagert** ergeben. Liegt diese
Zahl über der Auslastung, lohnen sich Versuche am eigenen Werkstoff.

**Die Festigkeit wird geprueft und mitoptimiert.** Der Bericht nennt die
Auslastung als Bereich über die drei Materialwerte, den Ort der höchsten
Auslastung und die führende Mode. In der Schleife läuft je Lastfall eine
Festigkeitsbedingung mit; ist sie beim bestellten Volumen nicht einzuhalten,
wird der Lauf **verworfen** und ohne Bedingung neu gerechnet -- ein Entwurf
unter einer unerfuellbaren Bedingung ist gemessen schlechter als gar keine
(Nachweisindex 14,655 gegen 1,224). Bei einer Überschreitung schlaegt das
Programm danach eine geringere Gewichtsreduktion vor, rechnet sie mit
Warmstart nach und legt sie als **Vorschlag** vor; das Ziel des Nutzers wird
nicht still geändert. `--keine-nachrechnung` schaltet das ab.

**Stützmodus für den FDM-Druck.** Im Druckerbereich oder in der
Konfiguration unter `druck.stuetzmodus` wählen. Auf der Kommandozeile
überschreibt `rechne --stuetzmodus MODUS` die Wahl für diesen Lauf.

| Wert | Druckmodus | Verhalten |
|---|---|---|
| `ohne` | Ohne Stützen | Überhangfilter und eingestellte Brückenbewertung wirken auf die Form. Überschreitungen werden beanstandet. |
| `minimieren` | Möglichst wenig Stützen | Die Maschinengrenzen gehen in den geschätzten Stützbedarf ein. Überschreitungen dürfen stehen bleiben. Der Bericht nennt Stellen für Stützen im Slicer. |
| `unbeschraenkt` | Stützbedarf unbeschränkt | Der Stützbedarf beeinflusst die Optimierung nicht. |

Festigkeit und die angeforderte Mindestdicke werden in allen drei Modi
weiterhin geprüft. Stützen erzeugt der Slicer. Bei älteren Dateien bleibt
die Wirkung der bisherigen Überhang- und Brückenschalter erhalten.

**Der unabhängige Nachweis läuft mit.** Nach dem Lauf vernetzt fTetWild das
fertige STL mit Tetraedern, und dieselbe Aufgabe wird ein zweites Mal
gerechnet -- quadratische Tetraeder statt linearer Hexaeder, geglättete
Geometrie statt Voxelmodell, derselbe Werkstoff und dieselben
Auswahlobjekte. Der Bericht stellt Nachgiebigkeit und Auslastung beider
Rechnungen nebeneinander. `--kein-nachweis` überspringt ihn; am Testteil
kostete er mit Gmsh 0,5 s Vernetzen und 2,1 s Rechnen gegen 19,4 s Lauf
(mit fTetWild dort nicht neu gemessen). Die **Spannung am Original** (eine
zweite Rechnung am Netz, nur für die Ansicht „Spannung Original“) kostet
noch einmal etwa so viel wie der Nachweis selbst (isotropes Beispiel:
255 bis 270 von 801 s); sie wird seit dem 24.11.2026 **nicht** mehr von selbst
gerechnet (Fenster und Kommandozeile gleich); `--mit-original` schaltet sie ein, im Fenster ist es
der Schalter „Spannung am Original rechnen“. Die Zahlen des Nachweises
ändern sich dadurch nicht. **Die Ansicht „Spannung Original“ gibt es nur, wenn
das Original am Netz gerechnet ist.** Der Knopf „Spannung am Original jetzt
rechnen ...“ rechnet es nach Rückfrage direkt, vor oder nach der Optimierung;
das Ergebnis liegt im Zwischenspeicher und gilt, solange Bauteil, Lager,
Lasten und Werkstoff gleich bleiben.

**Die Auswertevorschrift am Netz ist nicht geeicht.** Ausgenommen ist,
was höchstens (NACHBARLAGEN + 2) Voxelkanten von Lager oder Kraft liegt (bei
1 mm also 4 mm, so weit wie die Zone des Voxelmodells). Gemessen mit
fTetWild-Netzen sitzt das Maximum bei Zonen bis etwa 8 mm am Zonenrand eines
Lagers; eine Zone von 10 statt 6 mm senkt die Auslastung um 19 %. Jede Zahl
aus dem Nachweis trägt diesen Hinweis.

Den Vergleich mit CalculiX gibt es weiterhin in `validation/`; er wird
eigens gerechnet.

## Die Oberfläche

```powershell
python -m voxwerk oberflaeche
```

Links stehen die zum Arbeitsbereich passenden Einstellungen, in der Mitte das
Modell und rechts die Projektübersicht mit den Eigenschaften der ausgewählten
Definition.
**Vorbereiten**, **Rechnen** und **Ergebnis** wechseln die Einstellungen und Befehle
gemeinsam. Ein Klick oder Doppelklick auf ein Lager, eine Kraft oder einen Bereich
zeigt rechts die direkt bearbeitbaren Eigenschaften. Dazu gehören Name,
Lagerrichtungen, Kraftkomponenten, Lastfall, Druck, Torsion, Momente,
Federsteifigkeiten und verfügbare Offsets. „Eigenschaften übernehmen“ wendet die
Änderungen an. Rechts öffnet „Alle Definitionen bearbeiten …“ die Gesamtliste.
Das Protokoll lässt sich einblenden.
Ausgewählte Definitionen lassen sich in der Projektübersicht mit **Entf** oder per
Rechtsklick löschen. Bei Lagern und Kräften werden ihre automatisch zugeordneten
Schutzzonen mit entfernt; eigenständige geschützte Bereiche bleiben erhalten.

Unter **Ergebnis** lassen sich gespeicherte Läufe öffnen und das angezeigte
Ergebnis als STL oder STEP exportieren. Das Dateimenü enthält den Export
des gesamten Projekts als Archiv.

**Markieren durch Anklicken.** Das Programm wertet die ganze Fläche
unter dem Klick aus, nicht nur den Punkt: Eine **Zylinderfläche** gibt
Achse, Mittelpunkt, Radius und Länge her (am Testteil auf 0,000 mm
genau, `spikes/m8_zylinderfit.py`), eine **ebene Fläche** ihre
Ausdehnung und Lage. Ein Lager an einer Bohrung wird damit zum
Zylinder und nicht zu einer Ebene durch den Trefferpunkt.

**Die Liste.** „Alle Definitionen bearbeiten …“ unter der Projektübersicht zeigt alles,
was angelegt ist, in einer Tabelle: Name, Lastfall, die drei
Kraftkomponenten in N und die Auswahlgeometrie zum Wiedererkennen.
Kategorie-Reiter und eine Suche grenzen die Liste ein. Je Kategorie erscheinen nur
die passenden Spalten, etwa die gesperrten Richtungen bei Lagern oder die
Kraftkomponenten bei Kräften. Ausgewählte Zeilen lassen sich auch mit Entf löschen.
Ändern und löschen geht dort; verbindlich wird es mit OK. Was die
Tabelle nicht zeigt -- Moment, Verteilung, die Geometrie selbst --,
bleibt dabei erhalten.

**Der Offset.** Jede Markierung kann einen Offset tragen; das Material
darin wird nicht optimiert. An einer Bohrung entsteht daraus die
Wandung -- ein 4-mm-Loch mit 1 mm Offset ergibt einen geschützten Ring
bis 6 mm Durchmesser. An einer ebenen Fläche entsteht ein Quader, die
Fläche um den Offset herausgezogen, beidseitig oder auf eine Seite.
Offset 0 heißt: keine Zone. Wie viel Material stehen bleiben soll,
steht in keiner Geometrie -- die Zahl kommt vom Nutzer.

**Die Bauteillage** steht als Auswahlmenü im Bereich "Drucker". Nennt
die Konfiguration `richtung_wahl: kurzsimulation`, wird nichts geraten:
Das Menü steht auf "(noch nicht gewählt)", und erst nach der Wahl wird
voxelisiert. Einen Vorschlag rechnet `voxwerk ausrichtung`.

**Die Materialwerte** lassen sich über "Werte ändern ..." (Menü mit den drei
Punkten neben dem Profil) vollständig überschreiben. Gerechnet wird weiter mit dem Profil aus der Datei, bis
"Profil speichern" die Werte dorthin schreibt -- ein Materialprofil
gehört nicht in die Studie.

Die **Prüfansicht** zeigt vor dem Start alles, was aus den Eingaben
folgt. Nach dem Lauf stehen im Bericht Masse, Steifigkeit und
Auslastung **vorher und nachher**; "Datei -> Ergebnis exportieren ..."
legt das STL dorthin, wo man es braucht.

Die **Einstellungen** sind in die scrollbaren Seiten **Allgemein**, **Darstellung**
und **Bedienung** gegliedert. Ein Zahlenbeispiel zeigt Sprache, Trennzeichen und
Längeneinheit vor dem Bestätigen. Änderungen an Transparenz und verdeckten Kanten
werden direkt am Modell angezeigt. **Übernehmen** speichert die Auswahl bei
geöffnetem Dialog, **OK** speichert und schließt ihn. **Abbrechen** verwirft die
Änderungen seit dem letzten Übernehmen. Der Standardwerte-Button betrifft die
jeweils geöffnete Seite. Programmkürzel wie Strg+S stehen für die 3D-Aktionen
nicht zur Verfügung.

Unter **Einstellungen** stehen die Angaben, die zum Nutzer gehören und
nicht zum Bauteil: die **Sprache** (Deutsch oder Englisch) und das
**Dezimaltrennzeichen** (wie die Sprache, Komma oder Punkt). Beide
gelten für jedes Projekt. Das Trennzeichen ist absichtlich von der
Sprache getrennt einstellbar -- wer englische Datenblätter abtippt,
will vielleicht trotzdem deutsche Zahlen lesen. "1.234" heißt hier
tausendzweihundertvierunddreißig und dort eins Komma zwei drei vier;
wer das verwechselt, liegt um den Faktor tausend daneben.

Die Spracheinstellung gilt auch für die Meldungen im Laufprotokoll und für die Berichte.

## Werkstoffe

Unter `materials/` liegen 39 Profile: das handgepflegte `pla_basic`, 13,
die aus technischen Datenblättern von Bambu und Polymaker entstanden
sind (`scripts/filamente_importieren.py`, Quelle in
`daten/filamente_datenblaetter.csv`), sieben zusätzlich aus den bereitgestellten
Bambu-Datenblättern (ABS-GF, PA6-GF, PA6-CF, PAHT-CF, PET-CF, PETG-CF, PLA-CF),
ein vorläufiges PPA-CF-Profil mit ausdrücklich angenommenen Querkontraktionszahlen,
zehn weitere Profile aus Polymaker-Datenblättern (Fiberon und G-Flex PETG)
und 7 generische (`generisch_*`:
ABS, ASA, Nylon, PETG, PLA, Aluminium 6061-T6, Stahl S235).

Die sieben zusätzlichen Bambu-Profile und die zehn neuen Polymaker-Profile
verwenden den Datenblatt-Modus: Gemessene Dichte,
Zugmoduln und Zugfestigkeiten stehen getrennt von den sechs beim Laden ergänzten
Annahmen (`material/schaetzung.py`, als `angenommen` markiert). Biegewerte,
Bruchdehnungen und Charpy-Werte stehen in eigenen Informationsfeldern und ersetzen
keine Zug-, Druck- oder Schubkennwerte. Herkunft und Prüfbedingungen stehen im
jeweiligen `probenprofil`. Bei PLA-CF bleibt der ungekerbte Charpy-Wert in Z offen,
weil das gelieferte Datenblatt die letzte Tabellenzeile nochmals als X-Y bezeichnet.
PPA-CF ist ausdrücklich vorläufig: ν12 = ν13 = 0,35 wurden auf Nutzerwunsch als
Expertenannahmen eingetragen. E1 = 11800 MPa liegt außerhalb der bestehenden
automatischen Poisson-Regel. Profilname und Herkunftstext kennzeichnen diese
Annahmen; die automatische Schätzregel wurde nicht erweitert.

**Datenblätter nennen fünf der elf Zahlen**, die ein Profil braucht:
Dichte, beide E-Moduln und beide Zugfestigkeiten. Es fehlen nu12, nu13,
G13, Xc, Zc und S -- und **ausrechnen lassen sie sich nicht**. Ein
transversal isotroper Werkstoff hat fünf unabhängige
Steifigkeitskonstanten; G13 steckt in keiner Kombination der anderen,
und `G = E/(2(1+nu))` gilt nur für isotrope Werkstoffe. Auch die
Biegewerte helfen nicht: Dass die Biegefestigkeit über der
Zugfestigkeit liegt, kommt aus der Prüfmechanik, nicht aus einer
Materialgröße.

Also werden sie **angesetzt, nicht geschätzt** (`material/klassen.py`):
kein Druckbonus (Xc = Xt, Zc = Zt), Schub am unteren Rand
(S = 0,6 · Zt), G13 isotrop mit 30 % Streuung. Die veröffentlichten
Werte streuen stark und hängen an den Druckeinstellungen; gedruckte
Druckproben liegen teils unter der Zugfestigkeit. Ein günstiger Ansatz
wäre nicht einmal durch die Literatur gedeckt. Jedes Profil sagt in
`probenprofil`, welche Zahl gemessen und welche angesetzt ist, und
trägt `datenqualitaet: 1`; beides steht im Bericht.

Im Fenster gibt es dafür unter "Werte ändern ..." eine
**Materialklasse** (ABS, ASA, PETG, PLA, PET-CF) und zwei Knöpfe:

* **"Z aus X-Y"** -- für Datenblätter, die nur **einen** Zugmodul und
  **eine** Zugfestigkeit nennen. Daraus werden E3 und Zt. Die
  Verhältnisse dafür sind nicht geschätzt, sondern an 13 echten
  Filamenten gemessen (`spikes/anisotropie_aus_der_tabelle.py`): beim
  Modul der Median je Klasse, bei der Festigkeit der **niedrigste**
  gemessene Wert, weil ein zu hohes Zt unsicher macht und ein zu
  niedriges nur schwerer.
* **"Fehlende ansetzen"** -- die sechs Werte, die in keinem Datenblatt
  stehen.

Beide schreiben **in die Felder**, wo die Zahlen zu sehen und zu ändern
sind. Jedes Feld trägt seine Einheit hinter sich und erklärt sich, wenn
die Maus darüber steht.

Im Materialbereich zeigt **Aktives Profil** den verwendeten Werkstoff in einem
aufklappbaren Auswahlfeld. Das Menü gruppiert die Profile nach Hersteller.
Klammerzusätze zu Prüfzustand und Annahmen lassen sich per Mauszeiger anzeigen.
Das mitgelieferte Beispielprofil PLA Basic steht unter **Generisch**.
Ein anderes Material wird durch die Auswahl eines Profils übernommen.
**Material hinzufügen ...** (Menü mit den drei Punkten daneben) erstellt ein eigenes Profil auf Basis der aktuell
angezeigten Werte. Nach der Namenswahl lassen sich die Kennwerte bearbeiten.
Das neue Profil steht anschließend in allen Projekten zur Auswahl.
Im Menü **Aktives Profil** speichert **Aktives Profil exportieren ...** die aktuell
angezeigten Materialwerte als YAML-Datei zum Teilen. Empfänger können die Datei im
selben Menü mit **Materialprofil importieren ...** in ihre Materialbibliothek
aufnehmen. Bei einem belegten Namen fragt Voxwerk nach einem neuen Namen.

Wer es genauer braucht, misst: Das ist der einzige Weg zu
`datenqualitaet: 3`, und das Feld `probenprofil` ist dafür da zu sagen,
wie die Proben gedruckt wurden.

## Umgebung einrichten

**Voraussetzungen.**

- **Windows 11 (64 Bit).** Nur dort ist das Programm geprüft; andere Systeme sind nicht getestet.
- **Python 3.11 oder 3.12** (nicht 3.13). Die Umgebung unten bringt 3.12 mit, eine eigene Installation ist dafür nicht nötig.
- **Den Quellcode** als Ordner auf dem Rechner, zum Beispiel als ZIP von der Projektseite oder mit `git clone`. Das Skript unten
  wird in diesem Ordner ausgeführt und installiert das Programm von dort.
- **Arbeitsspeicher:** Je feiner die Voxelkante, desto mehr. Das Programm schätzt Speicher und Zeit vor jedem Lauf und warnt, wenn
  es nicht reicht; dann lagert es auf die Festplatte aus und wird deutlich langsamer.
- **Smart App Control:** Auf Windows 11 mit dieser Funktion blockiert Windows einen Teil der Pakete aus conda-forge. Das Skript
  tauscht sie deshalb gegen die PyPI-Fassung. Ob der Tausch ohne Smart App Control nötig ist, ist nicht geprüft; das Skript macht
  ihn in jedem Fall.

Einmalig, falls noch nicht vorhanden:

```powershell
winget install --id CondaForge.Miniforge3 -e
```

Dann:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/umgebung_einrichten.ps1
conda activate so
```

Das Skript legt die conda-Umgebung `so` an, tauscht drei Pakete gegen ihre
PyPI-Fassung und prueft anschliessend jeden Baustein einzeln.

Grundregel der Umgebung: **Was Binaerdateien mitbringt, kommt aus PyPI.**
Dieselben Pakete aus conda-forge werden von Smart App Control blockiert.

**Der Tausch ist kein Schoenheitsfehler, sondern nötig:** Auf dem Zielrechner
läuft Smart App Control und blockiert mehrere von conda-forge gebaute
Binaerdateien, darunter die, an der numpy, scipy und `ccx.exe` haengen.
Ursache, Messungen und Abhilfe stehen in [docs/umgebung.md](umgebung.md).
Vor dem Aufnehmen neuer Abhaengigkeiten dort nachlesen.

Umgebung jederzeit nachpruefen:

```powershell
python spikes/umgebung_pruefen.py
```

## Tests

```powershell
python -m pytest
```

## Unterstützen

Voxwerk ist kostenlos und Open Source. Wenn es dir hilft und du die Weiterentwicklung unterstützen willst,
kannst du freiwillig spenden. Eine Spende ist **eine Schenkung ohne Gegenleistung**: Sie gibt dir keinen Anspruch
auf Funktionen, Support oder Termine.

- Ko-fi (mit Karte oder PayPal, ohne Konto möglich): <https://ko-fi.com/professorhunter>
- Discord (Fragen, Ergebnisse zeigen, Fehler melden): <https://discord.gg/9cjPA6vcUB>

## Hinweis zur Sicherheit und Haftung

Voxwerk liefert **Rechenergebnisse, keine Freigabe**. Die Festigkeitswerte der Werkstoffprofile sind angesetzt
(aus Datenblättern oder Materialklassen), nicht an deinem Drucker gemessen; die Auswertung der Spannungen am
fertigen Netz ist nicht an Versuchen geeicht. Die Berichte sagen das an den betroffenen Stellen ausdrücklich.
**Verwende die Ergebnisse nicht für sicherheitskritische Bauteile**, ohne sie durch eigene Versuche und
Fachleute zu prüfen. Wie in der Apache License 2.0 festgelegt, wird das Programm ohne Gewährleistung und ohne
Haftung bereitgestellt.

## Lizenz

Voxwerk ist Open Source unter der **Apache License 2.0** (`LICENSE`). Der Name "Voxwerk" und das Logo gehören
dem Inhaber und sind ausgenommen (`LICENSE-BRAND`, `NOTICE`): Das Programm darf unter seinem Namen weitergegeben
werden, ein veränderter Fork braucht einen anderen Namen und ein anderes Logo.

Die Pakete, die das Programm benutzt, stehen unter ihren eigenen Lizenzen (`docs/stueckliste.md`,
`THIRD-PARTY-LICENSES.txt`; die Datei erzeugt `python scripts/drittanbieter_lizenzen.py`). Qt (PySide6),
OpenCASCADE und mpir stehen unter der LGPL, fTetWild unter MPL-2.0; sie werden unverändert und dynamisch
gelinkt benutzt. Der Ordner `spikes/` besteht aus Entwicklungswerkzeugen und gehört nicht zum Programm
(`spikes/README.md`).

## Mitarbeiten

Beiträge sind willkommen; die Regeln stehen in `CONTRIBUTING.md`.
